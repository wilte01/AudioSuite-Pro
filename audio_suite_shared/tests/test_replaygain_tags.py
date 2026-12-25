"""Tests for ``audio_suite_shared.replaygain_tags`` and Opus R128 tagging.

The pure conversion tests pin the Q7.8 formula, the five-decibel offset and
the int16 clamp.  The integration tests encode real Opus with FFmpeg's
``libopus``, write and read the comments through the shared tag layer, and
patch the OpusHead output gain with a recomputed Ogg page checksum to pin that
tagging leaves the header gain alone.

Changed in 3.8.0: new module - R128 conversion and Opus integration tests
(plan WP-11).
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import pytest

from audio_suite_shared import audio_probe, replaygain_tags
from audio_suite_shared.exceptions import AudioTagError
from audio_suite_shared.ffmpeg import FFMPEG_PATH
from audio_suite_shared.secure_subprocess import run_secure_subprocess
from audio_suite_shared.tag_helper import read_replaygain, write_replaygain

#: Ogg's CRC-32 uses polynomial 0x04C11DB7, most significant bit first,
#: initial value 0 and no final inversion.
_OGG_CRC_POLYNOMIAL = 0x04C11DB7


def _ogg_crc(page: bytes) -> int:
    """Return the Ogg page checksum of *page*, whose CRC field is zero."""
    crc = 0
    for byte in page:
        crc ^= byte << 24
        for _ in range(8):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ _OGG_CRC_POLYNOMIAL) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
    return crc


def _opus_head_bounds(data: bytes) -> tuple[int, int]:
    """Return the payload start and end offsets of the first Ogg page."""
    assert data[:4] == b"OggS", "not an Ogg stream"
    segment_count = data[26]
    table = data[27 : 27 + segment_count]
    payload_offset = 27 + segment_count
    page_end = payload_offset + sum(table)
    return payload_offset, page_end


def opus_head_output_gain(path: str | Path) -> int:
    """Return the signed Q7.8 OpusHead output gain."""
    data = Path(path).read_bytes()
    payload_offset, _page_end = _opus_head_bounds(data)
    assert data[payload_offset : payload_offset + 8] == b"OpusHead"
    return int.from_bytes(
        data[payload_offset + 16 : payload_offset + 18], "little", signed=True
    )


def patch_opus_head_output_gain(path: str | Path, gain_q78: int) -> None:
    """Set the OpusHead output gain and recompute the first Ogg page CRC."""
    file_path = Path(path)
    data = file_path.read_bytes()
    payload_offset, page_end = _opus_head_bounds(data)
    assert data[payload_offset : payload_offset + 8] == b"OpusHead"

    page = bytearray(data[:page_end])
    page[22:26] = b"\x00\x00\x00\x00"
    page[payload_offset + 16 : payload_offset + 18] = int(gain_q78).to_bytes(
        2, "little", signed=True
    )
    page[22:26] = _ogg_crc(bytes(page)).to_bytes(4, "little")
    file_path.write_bytes(bytes(page) + data[page_end:])


def _write_wav(path: Path, *, seconds: float = 1.0) -> Path:
    """Write a real 440 Hz mono PCM WAV for encoding."""
    sample_rate = 48000
    frames = int(sample_rate * seconds)
    payload = bytearray()
    for index in range(frames):
        sample = int(12000 * math.sin(2 * math.pi * 440.0 * index / sample_rate))
        payload += sample.to_bytes(2, "little", signed=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(bytes(payload))
    return path


def _encode_opus(tmp_path: Path, name: str = "tone.opus") -> str:
    """Encode a real Opus file with FFmpeg's libopus encoder."""
    wav = _write_wav(tmp_path / f"{Path(name).stem}.wav")
    opus = tmp_path / name
    result = run_secure_subprocess(
        FFMPEG_PATH,
        [
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(wav),
            "-c:a",
            "libopus",
            "-b:a",
            "96k",
            str(opus),
        ],
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return str(opus)


def _comments(path: str) -> dict[str, str]:
    """Return a lower-cased comment mapping from an Ogg Opus file."""
    import mutagen

    audio = mutagen.File(path)
    assert audio is not None and audio.tags is not None
    return {str(key).lower(): str(values[0]) for key, values in audio.tags.items()}


class TestR128Conversion:
    """The Q7.8 formula, offset, clamp and parse errors."""

    @pytest.mark.parametrize(
        ("gain_db", "expected"),
        [
            (5.0, 0),
            (0.0, -1280),
            (2.34, -681),
            (-1.50, -1664),
            (-18.0, -5888),
        ],
    )
    def test_formats_replaygain_gain_as_q78(
        self, gain_db: float, expected: int
    ) -> None:
        assert replaygain_tags.format_r128_gain(f"{gain_db:+.2f} dB") == str(expected)

    def test_clamps_to_int16(self) -> None:
        assert replaygain_tags.format_r128_gain("+500.00 dB") == "32767"
        assert replaygain_tags.format_r128_gain("-500.00 dB") == "-32768"

    @pytest.mark.parametrize(
        ("tag", "expected"),
        [
            ("-1280", "+0.00 dB"),
            ("-681", "+2.34 dB"),
            ("0", "+5.00 dB"),
            ("-1664", "-1.50 dB"),
        ],
    )
    def test_reads_q78_as_replaygain_gain(self, tag: str, expected: str) -> None:
        assert replaygain_tags.format_replaygain_gain_from_r128(tag) == expected

    @pytest.mark.parametrize("tag", ["+6.00", "not an int", "40000", "-40000"])
    def test_malformed_r128_tag_is_ignored(self, tag: str) -> None:
        assert replaygain_tags.replaygain_gain_from_r128(tag) is None

    @pytest.mark.parametrize("value", ["nan dB", "inf dB", "loud"])
    def test_invalid_gain_value_raises(self, value: str) -> None:
        with pytest.raises(ValueError):
            replaygain_tags.format_r128_gain(value)

    def test_opus_fields_keep_peaks_and_drop_old_gains(self) -> None:
        fields, removals = replaygain_tags.opus_replaygain_fields(
            {
                "REPLAYGAIN_TRACK_GAIN": "+2.34 dB",
                "REPLAYGAIN_ALBUM_GAIN": "-1.50 dB",
                "REPLAYGAIN_TRACK_PEAK": "0.912345",
                "REPLAYGAIN_ALBUM_PEAK": "0.956789",
            },
            "auto",
        )
        assert fields == {
            "R128_TRACK_GAIN": "-681",
            "R128_ALBUM_GAIN": "-1664",
            "REPLAYGAIN_TRACK_PEAK": "0.912345",
            "REPLAYGAIN_ALBUM_PEAK": "0.956789",
        }
        assert "replaygain_track_gain" in removals
        assert "replaygain_album_gain" in removals
        assert not any("peak" in name for name in removals)

    def test_replaygain_mode_removes_stale_r128(self) -> None:
        fields, removals = replaygain_tags.opus_replaygain_fields(
            {"REPLAYGAIN_TRACK_GAIN": "+1.00 dB"},
            "replaygain",
        )
        assert fields == {"REPLAYGAIN_TRACK_GAIN": "+1.00 dB"}
        assert removals == ("r128_track_gain",)

    def test_unknown_mode_raises(self) -> None:
        with pytest.raises(ValueError):
            replaygain_tags.opus_replaygain_fields({}, "bogus")

    def test_tag_mode_preflight_names_errors(self) -> None:
        assert replaygain_tags.tag_mode_error("track.opus", "r128") is None
        assert replaygain_tags.tag_mode_error("track.flac", "r128") == (
            "R128 tag mode applies to Opus files only: track.flac"
        )
        assert "Unknown ReplayGain tag mode" in (
            replaygain_tags.tag_mode_error("track.opus", "bogus") or ""
        )

    def test_tag_mode_labels_map_to_cli_values(self) -> None:
        assert replaygain_tags.TAG_MODE_LABELS == ("Auto", "ReplayGain", "R128")
        for mode in replaygain_tags.TAG_MODES:
            assert (
                replaygain_tags.tag_mode_argument(replaygain_tags.tag_mode_label(mode))
                == mode
            )
        assert replaygain_tags.tag_mode_argument("unknown") == "auto"
        assert replaygain_tags.tag_mode_label("unknown") == "Auto"


@pytest.mark.integration
class TestOpusR128RoundTrip:
    """Real FFmpeg libopus files through the shared writer and reader."""

    TAGS = {
        "REPLAYGAIN_TRACK_GAIN": "+2.34 dB",
        "REPLAYGAIN_ALBUM_GAIN": "-1.50 dB",
        "REPLAYGAIN_TRACK_PEAK": "0.912345",
        "REPLAYGAIN_ALBUM_PEAK": "0.956789",
    }

    def test_real_opus_writes_r128_gains_and_keeps_peaks(self, tmp_path: Path) -> None:
        opus = _encode_opus(tmp_path)

        write_replaygain(opus, self.TAGS)

        comments = _comments(opus)
        assert comments["r128_track_gain"] == "-681"
        assert comments["r128_album_gain"] == "-1664"
        assert comments["replaygain_track_peak"] == "0.912345"
        assert comments["replaygain_album_peak"] == "0.956789"
        assert "replaygain_track_gain" not in comments
        assert "replaygain_album_gain" not in comments
        assert not any("r128" in name and "peak" in name for name in comments)
        assert not any("r128" in name and "lra" in name for name in comments)
        assert read_replaygain(opus) == ("+2.34 dB", "-1.50 dB")

    def test_auto_replaces_old_replaygain_gains(self, tmp_path: Path) -> None:
        opus = _encode_opus(tmp_path)
        write_replaygain(opus, self.TAGS, tag_mode="replaygain")

        write_replaygain(opus, self.TAGS)

        comments = _comments(opus)
        assert "replaygain_track_gain" not in comments
        assert "replaygain_album_gain" not in comments
        assert comments["r128_track_gain"] == "-681"
        assert comments["replaygain_track_peak"] == "0.912345"

    def test_legacy_file_with_replaygain_gains_reads_via_fallback(
        self, tmp_path: Path
    ) -> None:
        opus = _encode_opus(tmp_path)

        write_replaygain(opus, self.TAGS, tag_mode="replaygain")

        comments = _comments(opus)
        assert comments["replaygain_track_gain"] == "+2.34 dB"
        assert "r128_track_gain" not in comments
        assert read_replaygain(opus) == ("+2.34 dB", "-1.50 dB")

    def test_compatibility_mode_removes_stale_r128_gains(self, tmp_path: Path) -> None:
        opus = _encode_opus(tmp_path)
        write_replaygain(opus, self.TAGS)

        write_replaygain(opus, self.TAGS, tag_mode="replaygain")

        comments = _comments(opus)
        assert "r128_track_gain" not in comments
        assert "r128_album_gain" not in comments
        assert comments["replaygain_track_gain"] == "+2.34 dB"
        assert read_replaygain(opus) == ("+2.34 dB", "-1.50 dB")

    def test_r128_mode_refuses_flac_with_a_named_message(self, tmp_path: Path) -> None:
        from pydub import AudioSegment

        flac = tmp_path / "track.flac"
        AudioSegment.silent(duration=100).export(str(flac), format="flac")

        with pytest.raises(AudioTagError, match="Opus files only") as excinfo:
            write_replaygain(str(flac), self.TAGS, tag_mode="r128")
        assert "track.flac" in str(excinfo.value)

    def test_nonzero_opus_head_gain_is_preserved_and_not_added_to_the_tag(
        self, tmp_path: Path
    ) -> None:
        """FFmpeg applies OpusHead gain on decode; tagging leaves it alone.

        The measured loudness already includes the header gain, so the
        ReplayGain gain and its R128 conversion stay the same arithmetic.  The
        test patches the header by -6 dB, pins the decode shift and checks the
        header, decoded loudness and read-back gain after writing the tags.
        """
        opus = _encode_opus(tmp_path)
        raw_lufs = audio_probe.measure_loudness(opus).integrated_lufs
        patch_opus_head_output_gain(opus, -1536)
        assert opus_head_output_gain(opus) == -1536

        patched_lufs = audio_probe.measure_loudness(opus).integrated_lufs
        assert patched_lufs == pytest.approx(raw_lufs - 6.0, abs=0.15)

        target_lufs = -16.0
        gain_db = target_lufs - patched_lufs
        gain_str = f"{gain_db:+.2f} dB"
        tags = {
            "REPLAYGAIN_TRACK_GAIN": gain_str,
            "REPLAYGAIN_ALBUM_GAIN": gain_str,
            "REPLAYGAIN_TRACK_PEAK": "0.500000",
            "REPLAYGAIN_ALBUM_PEAK": "0.500000",
        }
        write_replaygain(opus, tags)

        comments = _comments(opus)
        assert comments["r128_track_gain"] == replaygain_tags.format_r128_gain(gain_str)
        assert comments["r128_album_gain"] == replaygain_tags.format_r128_gain(gain_str)
        assert opus_head_output_gain(opus) == -1536
        assert read_replaygain(opus) == (gain_str, gain_str)
        assert audio_probe.measure_loudness(opus).integrated_lufs == pytest.approx(
            patched_lufs, abs=0.05
        )
