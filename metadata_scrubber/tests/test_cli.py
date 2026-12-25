"""Tests for metadata_scrubber.cli.

Changed in 3.8.0: ``--keep-tags`` overrides the saved kept-tag preference for
one run (empty keeps none) without changing the stored checklist (WP-12).

Changed in 3.2.0: the sub-folder pair reaches ``run_scrubbing`` (REC-4).

Changed in 3.1.0: new file.  ``audiosuite scrub`` built its preserve list from
``--preserve-lyrics`` / ``--preserve-album-artist`` / ``--preserve-embedded-art``
alone, so every custom tag the window's checklist had saved under
``metadata_scrubber_kept_tags`` was cleared by a headless run.  The lock drives
the real command over a real MP3 and reads the tag block back from disk.
"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from mutagen.id3 import ID3, TXXX
from mutagen.mp3 import MP3
from pydub import AudioSegment

# Importing the app registers every first-party command on the shared group.
import audio_suite_shared.cli_app  # noqa: F401
import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.cli_base import cli
from metadata_scrubber.utils import tag_prefs

_KEY = "metadata_scrubber_kept_tags"


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Keep the command away from the real suite config and legacy prefs file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        tag_prefs, "LEGACY_PREFS_PATH", tmp_path / "legacy" / "tag_prefs.json"
    )
    # A live run records an undo snapshot, which would write into the real
    # ~/.audiosuite/undo_log.db; this test is about the tag block on disk.
    monkeypatch.setattr(
        "metadata_scrubber.core.scrubber.record_tag_edit_snapshot",
        lambda path, operation: False,
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _make_mp3(path) -> None:
    """Write a real MP3 carrying two kept custom tags and one junk tag."""
    AudioSegment.silent(duration=100).export(str(path), format="mp3")
    audio = MP3(str(path), ID3=ID3)
    if audio.tags is None:
        audio.add_tags()
    audio.tags.add(TXXX(encoding=3, desc="ARTISTGENRE", text="Metal"))
    audio.tags.add(TXXX(encoding=3, desc="TITLEGENRE", text="Thrash"))
    audio.tags.add(TXXX(encoding=3, desc="JUNK", text="delete me"))
    audio.save()


def _custom_descriptions(path) -> set[str]:
    audio = MP3(str(path), ID3=ID3)
    return {frame.desc for frame in audio.tags.values() if isinstance(frame, TXXX)}


class TestScrubKeepsSavedCustomTags:
    def test_live_run_keeps_the_saved_preferences(self, tmp_path, isolated_config):
        isolated_config.write_text(
            json.dumps({_KEY: ["ARTISTGENRE", "TITLEGENRE"]}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(cli, ["scrub", str(tmp_path), "--live"])

        assert result.exit_code == 0, result.output
        assert _custom_descriptions(track) == {"ARTISTGENRE", "TITLEGENRE"}

    def test_an_unticked_custom_tag_is_still_removed(self, tmp_path, isolated_config):
        isolated_config.write_text(
            json.dumps({_KEY: ["ARTISTGENRE"]}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(cli, ["scrub", str(tmp_path), "--live"])

        assert result.exit_code == 0, result.output
        assert _custom_descriptions(track) == {"ARTISTGENRE"}

    def test_dry_run_preserves_the_saved_preferences_without_writing(
        self, tmp_path, isolated_config
    ):
        isolated_config.write_text(
            json.dumps({_KEY: ["ARTISTGENRE", "TITLEGENRE"]}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)
        before = track.read_bytes()

        result = CliRunner().invoke(cli, ["scrub", str(tmp_path), "--dry"])

        assert result.exit_code == 0, result.output
        assert track.read_bytes() == before


class TestKeepTagsOption:
    """--keep-tags states the kept custom tags for one run."""

    def test_the_flag_overrides_the_saved_preferences(self, tmp_path, isolated_config):
        isolated_config.write_text(
            json.dumps({_KEY: ["ARTISTGENRE", "TITLEGENRE"]}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(
            cli,
            ["scrub", str(tmp_path), "--live", "--keep-tags", "TITLEGENRE,JUNK"],
        )

        assert result.exit_code == 0, result.output
        assert _custom_descriptions(track) == {"TITLEGENRE", "JUNK"}

    def test_an_empty_value_keeps_no_custom_tags(self, tmp_path, isolated_config):
        isolated_config.write_text(
            json.dumps({_KEY: ["ARTISTGENRE", "TITLEGENRE"]}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(
            cli, ["scrub", str(tmp_path), "--live", "--keep-tags", ""]
        )

        assert result.exit_code == 0, result.output
        assert _custom_descriptions(track) == set()

    def test_spaces_and_empty_entries_are_ignored(self, tmp_path, isolated_config):
        isolated_config.write_text(json.dumps({_KEY: []}), encoding="utf-8")
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(
            cli,
            ["scrub", str(tmp_path), "--live", "--keep-tags", " ARTISTGENRE , , "],
        )

        assert result.exit_code == 0, result.output
        assert _custom_descriptions(track) == {"ARTISTGENRE"}

    def test_the_saved_preference_is_not_changed(self, tmp_path, isolated_config):
        saved = ["ARTISTGENRE", "TITLEGENRE"]
        isolated_config.write_text(json.dumps({_KEY: saved}), encoding="utf-8")
        suite_config._invalidate_cache()
        track = tmp_path / "track.mp3"
        _make_mp3(track)

        result = CliRunner().invoke(
            cli, ["scrub", str(tmp_path), "--live", "--keep-tags", "JUNK"]
        )

        assert result.exit_code == 0, result.output
        assert json.loads(isolated_config.read_text(encoding="utf-8"))[_KEY] == saved


class TestRecursiveScopeOption:
    """The pair is the tool's own: off by default, and it reaches the run."""

    @staticmethod
    def _delivered(tmp_path, *extra: str) -> dict:
        from metadata_scrubber.core import scrubber

        with patch.object(scrubber, "run_scrubbing") as fake_run:
            result = CliRunner().invoke(cli, ["scrub", str(tmp_path), "--dry", *extra])
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs

    def test_the_default_run_is_flat(self, tmp_path) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert self._delivered(tmp_path)["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_is_forwarded(self, tmp_path) -> None:
        assert self._delivered(tmp_path, "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, tmp_path) -> None:
        assert self._delivered(tmp_path, "--no-recursive")["recursive"] is False


# Changed in 3.4.0: the command help names all supported containers, not only MP3.
def test_help_names_supported_audio_and_video_files():
    from click.testing import CliRunner

    from metadata_scrubber import cli

    out = CliRunner().invoke(cli.scrub, ["--help"]).output
    assert "supported audio and video files" in out
    assert "from MP3 files" not in out
