"""Tests for the verify-only CTDB client, CRC formulas and XML outcomes (WP-9).

Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
"""

from __future__ import annotations

import zlib
from unittest.mock import MagicMock

import pytest
import requests

from cd_ripper.core.ctdb import (
    CTDB_FRONT_FRAMES,
    CTDB_LOOKUP_URL,
    CtdbClient,
    CtdbEntry,
    CtdbFound,
    CtdbNotFound,
    CtdbOffline,
    CtdbStatus,
    build_ctdb_toc,
    compute_disc_crc,
    compute_track_crc,
    compute_track_crcs,
    ctdb_back_frames,
    ctdb_last_stride,
    evaluate_track,
    lookup_ctdb,
    parse_ctdb_xml,
)

# Large enough that the front and back guard bands leave hashed audio.
TOTAL_FRAMES = 50_000


def _pcm(frames: int) -> bytes:
    # Deterministic, non-repeating bytes with valid 4-byte stereo frames.
    return bytes((i * 31 + (i >> 8) * 17) & 0xFF for i in range(frames * 4))


def test_build_ctdb_toc_is_relative_to_track_one() -> None:
    toc = [
        {"number": 1, "start_lba": 0, "sectors": 100},
        {"number": 2, "start_lba": 100, "sectors": 200},
        {"number": 3, "start_lba": 300, "sectors": 50},
    ]
    assert build_ctdb_toc(toc) == "0:100:300:350"


def test_build_ctdb_toc_rejects_empty_toc() -> None:
    with pytest.raises(ValueError):
        build_ctdb_toc([])


def test_ctdb_guard_band_formula() -> None:
    assert ctdb_last_stride(TOTAL_FRAMES) == 11760 + (2 * TOTAL_FRAMES) % 11760
    assert ctdb_back_frames(TOTAL_FRAMES) == ctdb_last_stride(TOTAL_FRAMES) // 2


def test_compute_disc_crc_matches_zlib_over_trimmed_window() -> None:
    pcm = _pcm(TOTAL_FRAMES)
    back = ctdb_back_frames(TOTAL_FRAMES)
    expected = zlib.crc32(pcm[CTDB_FRONT_FRAMES * 4 : len(pcm) - back * 4]) & 0xFFFFFFFF
    assert compute_disc_crc(pcm, TOTAL_FRAMES) == expected


def test_track_crc_trims_first_and_last_tracks_only() -> None:
    first = _pcm(10_000)
    middle = _pcm(8_000)
    last = _pcm(10_000)
    back = ctdb_back_frames(TOTAL_FRAMES)
    assert (
        compute_track_crc(first, 1, 3, TOTAL_FRAMES)
        == zlib.crc32(first[CTDB_FRONT_FRAMES * 4 :]) & 0xFFFFFFFF
    )
    assert compute_track_crc(middle, 2, 3, TOTAL_FRAMES) == zlib.crc32(middle)
    assert (
        compute_track_crc(last, 3, 3, TOTAL_FRAMES)
        == zlib.crc32(last[: len(last) - back * 4]) & 0xFFFFFFFF
    )


def test_single_track_crc_applies_both_trims() -> None:
    pcm = _pcm(TOTAL_FRAMES)
    back = ctdb_back_frames(TOTAL_FRAMES)
    expected = zlib.crc32(pcm[CTDB_FRONT_FRAMES * 4 : len(pcm) - back * 4]) & 0xFFFFFFFF
    assert compute_track_crc(pcm, 1, 1, TOTAL_FRAMES) == expected
    assert compute_track_crcs([pcm], TOTAL_FRAMES) == (expected,)


def test_parse_ctdb_xml_reads_entries_and_sums_confidence() -> None:
    xml = (
        '<lookup version="3">'
        '<entry confidence="4" trackcrcs="deadbeef 12345678" crc32="aabbccdd"/>'
        '<entry confidence="6" trackcrcs="deadBEEF 00000000" crc32="00112233"/>'
        "</lookup>"
    )
    result = parse_ctdb_xml(xml, "https://db.cue.tools/lookup2.php?x=1")
    assert isinstance(result, CtdbFound)
    assert len(result.entries) == 2
    assert result.entries[0].track_crcs == (0xDEADBEEF, 0x12345678)
    assert result.url.endswith("x=1")
    outcome = evaluate_track(result, 0xDEADBEEF, 0)
    assert outcome.status is CtdbStatus.MATCH
    assert outcome.confidence == 10
    assert "confidence 10" in outcome.label
    mismatch = evaluate_track(result, 0xCAFEBABE, 0)
    assert mismatch.status is CtdbStatus.MISMATCH


def test_ctdb_not_found_and_offline_outcomes() -> None:
    assert isinstance(parse_ctdb_xml(b"<lookup></lookup>"), CtdbNotFound)
    assert isinstance(parse_ctdb_xml(b""), CtdbNotFound)
    assert isinstance(parse_ctdb_xml(b"<lookup"), CtdbOffline)
    assert isinstance(lookup_ctdb([]), CtdbOffline)
    not_found = CtdbNotFound("no entry")
    offline = CtdbOffline("network down")
    assert evaluate_track(not_found, 1, 0).status is CtdbStatus.NOT_FOUND
    assert evaluate_track(offline, 1, 0).status is CtdbStatus.OFFLINE
    assert evaluate_track(None, 1, 0).status is CtdbStatus.OFFLINE


def _response(status: int, content: bytes = b"") -> MagicMock:
    response = MagicMock()
    response.status_code = status
    response.content = content
    response.text = content.decode("utf-8", errors="replace")
    return response


def test_ctdb_client_builds_required_url_and_parses_xml() -> None:
    session = MagicMock()
    session.get.return_value = _response(
        200,
        b'<lookup><entry confidence="2" trackcrcs="DEADBEEF" crc32="0"/></lookup>',
    )
    client = CtdbClient(session=session)
    result = client.lookup("0:100:200")
    assert isinstance(result, CtdbFound)
    url = session.get.call_args.args[0]
    assert url == f"{CTDB_LOOKUP_URL}?version=3&ctdb=1&fuzzy=1&toc=0:100:200"


@pytest.mark.parametrize(
    ("status", "content", "kind"),
    [
        (404, b"", CtdbNotFound),
        (500, b"", CtdbOffline),
        (200, b"", CtdbNotFound),
        (200, b"not xml", CtdbOffline),
    ],
)
def test_ctdb_client_maps_http_and_parse_failures(
    status: int, content: bytes, kind: type
) -> None:
    session = MagicMock()
    session.get.return_value = _response(status, content)
    result = CtdbClient(session=session).lookup("0:100")
    assert isinstance(result, kind)


def test_ctdb_client_network_error_is_offline() -> None:
    session = MagicMock()
    session.get.side_effect = requests.ConnectionError("offline")
    result = CtdbClient(session=session).lookup("0:100")
    assert isinstance(result, CtdbOffline)


def test_lookup_ctdb_uses_toc_string_and_injected_client() -> None:
    client = MagicMock()
    client.lookup.return_value = CtdbFound((CtdbEntry(1, (1,), 0),), "u")
    toc = [{"number": 1, "start_lba": 0, "sectors": 100}]
    assert isinstance(lookup_ctdb(toc, client), CtdbFound)
    client.lookup.assert_called_once_with("0:100")


def test_evaluate_track_accepts_disc_id_fallback() -> None:
    found = CtdbFound(
        (CtdbEntry(3, (0xAAAA0001,), 0xBBBB0002),),
        "https://x",
    )
    by_track = evaluate_track(found, 0xAAAA0001, 0)
    assert by_track.status is CtdbStatus.MATCH
    assert by_track.confidence == 3
    by_disc = evaluate_track(
        found,
        0x11111111,
        0,
        local_disc_crc=0xBBBB0002,
    )
    assert by_disc.status is CtdbStatus.MATCH
    assert "disc ID" in by_disc.detail
    assert "confidence 3" in by_disc.detail
