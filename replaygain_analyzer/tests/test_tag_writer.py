"""Tests for ``replaygain_analyzer.core.tag_writer`` tag modes (plan WP-11).

``auto`` writes RFC 7845 R128 gain comments for Opus and the four ReplayGain
fields for every other format; ``replaygain`` keeps the old Opus comments;
``r128`` refuses non-Opus files with a named message.  The Opus cases encode a
real file with FFmpeg's libopus so the reader and writer meet on disk.

Changed in 3.8.0: new module - tag-mode and Opus R128 writer tests (WP-11).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydub import AudioSegment

from replaygain_analyzer.core.tag_writer import write_replaygain_tags

TAGS = ("+2.34 dB", "0.912345", "-1.50 dB", "0.956789")


@pytest.fixture()
def opus_file(tmp_path: Path) -> str:
    path = tmp_path / "track.opus"
    AudioSegment.silent(duration=200).export(
        str(path), format="opus", parameters=["-c:a", "libopus"]
    )
    return str(path)


@pytest.fixture()
def flac_file(tmp_path: Path) -> str:
    path = tmp_path / "track.flac"
    AudioSegment.silent(duration=200).export(str(path), format="flac")
    return str(path)


@pytest.fixture()
def mp3_file(tmp_path: Path) -> str:
    path = tmp_path / "track.mp3"
    AudioSegment.silent(duration=200).export(str(path), format="mp3")
    return str(path)


def _comments(path: str) -> dict[str, str]:
    import mutagen

    audio = mutagen.File(path)
    assert audio is not None and audio.tags is not None
    return {str(key).lower(): str(values[0]) for key, values in audio.tags.items()}


class TestOpusTagModes:
    def test_auto_writes_r128_gains_and_keeps_peaks(self, opus_file: str) -> None:
        from audio_suite_shared.tag_helper import read_replaygain

        ok, msg = write_replaygain_tags(opus_file, *TAGS)

        assert (ok, msg) == (True, "TAGGED")
        comments = _comments(opus_file)
        assert comments["r128_track_gain"] == "-681"
        assert comments["r128_album_gain"] == "-1664"
        assert comments["replaygain_track_peak"] == "0.912345"
        assert comments["replaygain_album_peak"] == "0.956789"
        assert "replaygain_track_gain" not in comments
        assert "replaygain_album_gain" not in comments
        assert read_replaygain(opus_file) == ("+2.34 dB", "-1.50 dB")

    def test_replaygain_mode_writes_legacy_four_fields(self, opus_file: str) -> None:
        ok, msg = write_replaygain_tags(opus_file, *TAGS, tag_mode="replaygain")

        assert (ok, msg) == (True, "TAGGED")
        comments = _comments(opus_file)
        assert comments["replaygain_track_gain"] == "+2.34 dB"
        assert comments["replaygain_album_gain"] == "-1.50 dB"
        assert comments["replaygain_track_peak"] == "0.912345"
        assert comments["replaygain_album_peak"] == "0.956789"
        assert "r128_track_gain" not in comments
        assert "r128_album_gain" not in comments

    def test_r128_mode_tags_opus(self, opus_file: str) -> None:
        ok, msg = write_replaygain_tags(opus_file, *TAGS, tag_mode="r128")

        assert (ok, msg) == (True, "TAGGED")
        comments = _comments(opus_file)
        assert comments["r128_track_gain"] == "-681"
        assert comments["r128_album_gain"] == "-1664"

    def test_auto_removes_stale_legacy_gains(self, opus_file: str) -> None:
        write_replaygain_tags(opus_file, *TAGS, tag_mode="replaygain")

        ok, _msg = write_replaygain_tags(opus_file, *TAGS)

        assert ok is True
        comments = _comments(opus_file)
        assert "replaygain_track_gain" not in comments
        assert "replaygain_album_gain" not in comments
        assert comments["r128_track_gain"] == "-681"


class TestOtherFormatsAndRefusals:
    def test_flac_still_writes_four_replaygain_fields(self, flac_file: str) -> None:
        from audio_suite_shared.tag_helper import read_replaygain

        ok, msg = write_replaygain_tags(flac_file, *TAGS)

        assert (ok, msg) == (True, "TAGGED")
        comments = _comments(flac_file)
        assert comments["replaygain_track_gain"] == "+2.34 dB"
        assert comments["replaygain_album_gain"] == "-1.50 dB"
        assert comments["replaygain_track_peak"] == "0.912345"
        assert comments["replaygain_album_peak"] == "0.956789"
        assert not any(key.startswith("r128_") for key in comments)
        assert read_replaygain(flac_file) == ("+2.34 dB", "-1.50 dB")

    def test_mp3_still_writes_its_original_tags(self, mp3_file: str) -> None:
        from audio_suite_shared.tag_helper import read_replaygain

        ok, msg = write_replaygain_tags(mp3_file, *TAGS)

        assert (ok, msg) == (True, "TAGGED")
        assert read_replaygain(mp3_file) == ("+2.34 dB", "-1.50 dB")

    def test_r128_mode_refuses_flac_with_a_named_message(self, flac_file: str) -> None:
        ok, msg = write_replaygain_tags(flac_file, *TAGS, tag_mode="r128")

        assert ok is False
        assert msg == "R128 tag mode applies to Opus files only: track.flac"
        assert not any(
            "replaygain" in key or "r128" in key for key in _comments(flac_file)
        )

    def test_r128_mode_refuses_mp3_with_a_named_message(self, mp3_file: str) -> None:
        ok, msg = write_replaygain_tags(mp3_file, *TAGS, tag_mode="r128")

        assert ok is False
        assert "track.mp3" in msg
        assert "Opus files only" in msg

    def test_unknown_mode_returns_named_error(self, opus_file: str) -> None:
        ok, msg = write_replaygain_tags(opus_file, *TAGS, tag_mode="bogus")

        assert ok is False
        assert "Unknown ReplayGain tag mode" in msg
