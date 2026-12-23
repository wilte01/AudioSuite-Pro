"""Read-mode, HTOA and CUE archival tests for track_processor (WP-9).

Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
"""

from __future__ import annotations

import ctypes

import pytest

from audio_suite_shared.exceptions import AudioConfigurationError, AudioIOError
from cd_ripper.core.ctdb import (
    CtdbEntry,
    CtdbFound,
    CtdbStatus,
    CtdbTrackOutcome,
    compute_disc_crc,
)
from cd_ripper.core.drive_handler import SECTOR_SIZE
from cd_ripper.core.track_processor import (
    ReadMode,
    ReadStatistics,
    RipVerificationConfig,
    TrackVerification,
    UnresolvedSectorError,
    VerificationMethod,
    VerificationPlan,
    VerificationStatus,
    _bytes_per_sector,
    _ctdb_outcome_for_track,
    _read_verified_chunk,
    _with_ctdb,
    extract_htoa,
    read_wav_pcm,
)

CHUNK = 2


def _audio(byte: int, sectors: int = CHUNK) -> bytes:
    return bytes([byte]) * (sectors * SECTOR_SIZE)


def _raw_with_c2(audio: bytes, c2_flag: bool) -> bytes:
    out = bytearray()
    for index in range(CHUNK):
        out += audio[index * SECTOR_SIZE : (index + 1) * SECTOR_SIZE]
        c2 = bytearray(_bytes_per_sector(True) - SECTOR_SIZE)
        if c2_flag:
            c2[0] = 0x01
        out += c2
    return bytes(out)


def _run_chunk(config, responses, stats=None):
    """Run _read_verified_chunk with a fake SCSI read sequence."""
    calls: list[dict[str, object]] = []

    def fake_read(handle, lba, count, buf, log_cb, request_c2=False, relative=False):
        calls.append({"lba": lba, "count": count, "c2": request_c2})
        response = responses[min(len(calls) - 1, len(responses) - 1)]
        ctypes.memmove(buf, response, len(response))
        return len(response)

    buf = ctypes.create_string_buffer(CHUNK * _bytes_per_sector(True))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "cd_ripper.core.track_processor._read_cd_scsi",
            fake_read,
        )
        result = _read_verified_chunk(
            1, 100, CHUNK, buf, lambda _m: None, 1, config, stats
        )
    return result, calls


def test_burst_read_mode_reads_chunk_once_without_c2() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(read_mode="burst")
    result, calls = _run_chunk(config, [_audio(0x11)], stats)
    assert result == _audio(0x11)
    assert len(calls) == 1
    assert calls[0]["c2"] is False
    assert stats.reads == 1
    assert stats.retries == 0


def test_secure_read_mode_two_agreeing_reads() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(read_mode="secure", max_read_attempts=3)
    result, calls = _run_chunk(config, [_audio(0x11)], stats)
    assert result == _audio(0x11)
    assert len(calls) == 2
    assert stats.reads == 2
    assert stats.retries == 1


def test_secure_read_mode_rereads_to_max_attempts_on_disagreement() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(read_mode="secure", max_read_attempts=3)
    responses = [_audio(0x11), _audio(0x22), _audio(0x11)]
    result, calls = _run_chunk(config, responses, stats)
    assert result == _audio(0x11)
    assert len(calls) == 3
    assert stats.reads == 3
    assert stats.retries == 2


def test_paranoid_mode_rejects_c2_flag_then_requires_three_clean_reads() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(
        read_mode="paranoid", read_attempts=3, max_read_attempts=2
    )
    responses = [
        _raw_with_c2(_audio(0x11), True),
        _raw_with_c2(_audio(0x11), False),
        _raw_with_c2(_audio(0x11), False),
        _raw_with_c2(_audio(0x11), False),
    ]
    result, calls = _run_chunk(config, responses, stats)
    assert result == _audio(0x11)
    assert len(calls) == 4
    assert all(call["c2"] is True for call in calls)
    assert stats.reads == 4
    assert stats.c2_errors == CHUNK
    assert stats.retries == 3


def test_paranoid_mode_restarts_agreement_on_disagreement() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(
        read_mode="paranoid", read_attempts=3, max_read_attempts=3
    )
    responses = [
        _raw_with_c2(_audio(0x11), False),
        _raw_with_c2(_audio(0x22), False),
        _raw_with_c2(_audio(0x22), False),
        _raw_with_c2(_audio(0x22), False),
    ]
    result, calls = _run_chunk(config, responses, stats)
    assert result == _audio(0x22)
    assert len(calls) == 4


def test_paranoid_mode_gives_up_after_bounded_attempts() -> None:
    stats = ReadStatistics()
    config = RipVerificationConfig(
        read_mode="paranoid", read_attempts=3, max_read_attempts=2
    )
    flagged = _raw_with_c2(_audio(0x11), True)
    with pytest.raises(UnresolvedSectorError):
        _run_chunk(config, [flagged], stats)
    assert stats.reads == 5
    assert stats.c2_errors == 5 * CHUNK


def test_read_mode_config_validation() -> None:
    config = RipVerificationConfig(read_mode="paranoid", read_attempts=3)
    assert config.read_mode is ReadMode.PARANOID
    with pytest.raises(AudioConfigurationError):
        RipVerificationConfig(read_attempts=2)
    with pytest.raises(AudioConfigurationError):
        RipVerificationConfig(read_mode="turbo")


def _fixture_pcm() -> bytes:
    return bytes(((i * 7) % 251) + 1 for i in range(150 * SECTOR_SIZE))


def test_extract_htoa_writes_wav_from_fixture_pcm(tmp_path) -> None:
    pcm = _fixture_pcm()
    logs: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "cd_ripper.core.track_processor.read_htoa_pcm",
            lambda *_a, **_k: pcm,
        )
        result = extract_htoa("D", str(tmp_path), logs.append)
    assert result.status == "present"
    assert result.sectors == 150
    assert result.path == str(tmp_path / "HTOA.wav")
    assert read_wav_pcm(result.path) == pcm
    assert any("150 sectors" in line and "2.00 s" in line for line in logs)


def test_extract_htoa_silent_pregap_reports_none(tmp_path) -> None:
    pcm = b"\x00" * (150 * SECTOR_SIZE)
    logs: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "cd_ripper.core.track_processor.read_htoa_pcm",
            lambda *_a, **_k: pcm,
        )
        result = extract_htoa("D", str(tmp_path), logs.append)
    assert result.status == "none"
    assert result.pcm == b""
    assert not (tmp_path / "HTOA.wav").exists()
    assert any("HTOA none" in line for line in logs)


def test_ctdb_match_upgrades_accuraterip_no_entry_or_offline() -> None:
    outcome = CtdbTrackOutcome(CtdbStatus.MATCH, 7, "matched CTDB")
    for status in (VerificationStatus.NO_ENTRY, VerificationStatus.OFFLINE):
        base = TrackVerification(status, "AccurateRip miss")
        merged = _with_ctdb(base, outcome)
        assert merged.status is VerificationStatus.VERIFIED
        assert merged.method is VerificationMethod.CTDB
        assert merged.confidence == 7
        assert merged.ctdb is outcome
        assert "CTDB" in merged.label


def test_ctdb_mismatch_blocks_even_an_accuraterip_verified_track() -> None:
    base = TrackVerification(
        VerificationStatus.VERIFIED,
        "matched AccurateRip",
        confidence=10,
        method=VerificationMethod.ACCURATERIP_TRACK,
    )
    outcome = CtdbTrackOutcome(CtdbStatus.MISMATCH, 0, "CTDB cross-check failed")
    merged = _with_ctdb(base, outcome)
    assert merged.status is VerificationStatus.MISMATCH
    assert merged.is_mismatch
    assert merged.method is VerificationMethod.CTDB
    assert merged.ctdb is outcome


def test_ctdb_not_found_and_offline_keep_local_outcome() -> None:
    base = TrackVerification(VerificationStatus.VERIFIED, "agrees")
    assert _with_ctdb(base, None) is base
    for status in (CtdbStatus.NOT_FOUND, CtdbStatus.OFFLINE):
        outcome = CtdbTrackOutcome(status, 0, "x")
        merged = _with_ctdb(base, outcome)
        assert merged.status is VerificationStatus.VERIFIED
        assert merged.ctdb is outcome


def test_ctdb_outcome_accepts_whole_disc_crc_for_single_track_disc() -> None:
    sectors = 100
    pcm = _fixture_pcm()[: sectors * SECTOR_SIZE]
    toc = [{"number": 1, "start_lba": 0, "sectors": sectors}]
    total_frames = sectors * 588
    disc_crc = compute_disc_crc(pcm, total_frames)
    plan = VerificationPlan(
        ctdb_lookup=CtdbFound((CtdbEntry(2, (0xDEADBEEF,), disc_crc),), "u")
    )
    outcome = _ctdb_outcome_for_track(plan, pcm, toc, 1, 1, 0)
    assert outcome is not None
    assert outcome.status is CtdbStatus.MATCH
    assert outcome.confidence == 2
    assert "disc ID" in outcome.detail


def test_extract_htoa_refused_read_is_non_fatal(tmp_path) -> None:
    logs: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "cd_ripper.core.track_processor.read_htoa_pcm",
            lambda *_a, **_k: (_ for _ in ()).throw(AudioIOError("illegal request")),
        )
        result = extract_htoa("D", str(tmp_path), logs.append)
    assert result.status == "unreadable"
    assert not (tmp_path / "HTOA.wav").exists()
    assert any("HTOA unreadable" in line for line in logs)
