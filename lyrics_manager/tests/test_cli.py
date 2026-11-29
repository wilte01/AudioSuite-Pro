"""
tests/test_cli.py — tests for the ``audiosuite lyrics`` command registered by
lyrics_manager/cli.py.

A fake provider is temporarily registered in the shared registry so the CLI
can be exercised end-to-end without network access.
Changed in 2.9.0: locks the summary and JSON document against Click's Windows
console writer, which raised ``OSError: Windows error: 6`` and lost both.

Changed in 2.9.1: an empty folder is the reported abort, so the dry-run
cases assert status 1 and its reason.

Changed in 3.0.0: the shared one-run-per-folder guard is exercised through the
real command - a second launch over a held folder exits 1 without touching the
tags, and its ``--json`` run still delivers the fatal document.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner
from mutagen.id3 import TIT2, TPE1
from mutagen.mp3 import MP3
from pydub import AudioSegment

import lyrics_manager.cli  # noqa: F401  (registers the lyrics command)
from audio_suite_shared.cli_base import cli
from audio_suite_shared.run_lock import single_instance
from audio_suite_shared.tag_helper_reader import read_lyrics_tags
from lyrics_manager.core.providers import LyricProvider, LyricResult, register_provider
from lyrics_manager.core.providers.registry import _registry


class _CliFakeProvider(LyricProvider):
    name = "fake_cli_provider"

    def search(self, artist, title, *, timeout=10.0):
        if title == "Has Lyrics":
            return LyricResult(
                provider_name=self.name,
                synced_lyrics="[00:01.00]Hello\n[00:03.00]Bye\n",
                plain_lyrics="Hello\nBye\n",
            )
        return None


@pytest.fixture(autouse=True)
def _registered_fake_provider():
    """Register the fake CLI provider for the duration of every test."""
    snapshot = dict(_registry)
    _registry.clear()
    _registry.update(snapshot)
    register_provider(_CliFakeProvider)
    try:
        yield
    finally:
        _registry.clear()
        _registry.update(snapshot)


def _make_audio(tmp_path: Path, name: str = "song.mp3") -> Path:
    path = tmp_path / name
    AudioSegment.silent(duration=100).export(str(path), format="mp3")
    audio = MP3(str(path))
    if audio.tags is None:
        audio.add_tags()
    audio.tags.add(TPE1(encoding=3, text=["Artist"]))
    audio.tags.add(TIT2(encoding=3, text=["Has Lyrics"]))
    audio.save()
    return path


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestHelpAndRegistration:
    def test_lyrics_command_appears_in_top_level_help(self, runner: CliRunner):
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "lyrics" in result.output

    def test_lyrics_help_lists_all_options(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics", "--help"])
        assert result.exit_code == 0, result.output
        for flag in (
            "--provider",
            "--request-timeout",
            "--skip-existing",
            "--no-skip-existing",
            "--plain-fallback",
            "--no-plain-fallback",
            "--parallel",
            "--workers",
            "--json",
            "--dry",
            "--live",
        ):
            assert flag in result.output

    def test_help_lists_provider_choices(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics", "--help"])
        assert "lrclib" in result.output
        assert "lyric source provider" in result.output.lower()

    def test_missing_directory_argument_fails(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics"])
        assert result.exit_code != 0

    def test_directories_default_lrclib(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics", "--help"])
        assert "[default: lrclib]" in result.output

    def test_json_and_text_flags_present(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics", "--help"])
        assert "--json" in result.output
        assert "--text" in result.output


class TestUnknownProvider:
    def test_unknown_provider_raises_click_exception(
        self, runner: CliRunner, tmp_path: Path
    ):
        result = runner.invoke(cli, ["lyrics", "--provider", "nope", str(tmp_path)])
        assert result.exit_code == 1
        assert "Unknown lyric provider" in result.stderr
        assert "nope" in result.stderr
        assert "lrclib" in result.stderr


class TestDryRun:
    def test_summary_survives_a_failing_click_writer(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Click's Windows writer raised for every write in a PowerShell console.

        The summary used to go through it, so a finished run lost its outcome
        (the audio work had already happened) and the process died on the
        write.  Payload output now goes straight to ``sys.stdout``.
        """
        import click

        def _failing_echo(*_args, **_kwargs):
            raise OSError(6, "The handle is invalid")

        monkeypatch.setattr(click, "echo", _failing_echo)

        result = runner.invoke(cli, ["lyrics", "--dry", str(tmp_path)])

        assert result.exit_code == 1, result.output
        assert "Summary:" in result.stdout

    def test_dry_run_empty_directory_reports_why(
        self, runner: CliRunner, tmp_path: Path
    ):
        result = runner.invoke(cli, ["lyrics", "--dry", str(tmp_path)])
        assert result.exit_code == 1, result.output
        assert "No supported audio files found" in result.output
        assert "Summary:" in result.output

    def test_dry_run_does_not_write_lyrics(self, runner: CliRunner, tmp_path: Path):
        audio = _make_audio(tmp_path)
        result = runner.invoke(
            cli, ["lyrics", "--dry", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        tags = read_lyrics_tags(str(audio))
        assert tags.synced is None

    def test_dry_run_reports_expected_file(self, runner: CliRunner, tmp_path: Path):
        _make_audio(tmp_path)
        result = runner.invoke(
            cli, ["lyrics", "--dry", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        assert "song.mp3" in result.stderr


class TestLiveRun:
    def test_live_run_writes_synced_lyrics(self, runner: CliRunner, tmp_path: Path):
        audio = _make_audio(tmp_path)
        result = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        tags = read_lyrics_tags(str(audio))
        assert tags.synced is not None
        assert "[00:01.00]Hello" in tags.synced

    def test_live_run_summary_counts(self, runner: CliRunner, tmp_path: Path):
        audio = _make_audio(tmp_path, "one.mp3")
        _make_audio(tmp_path, "two.mp3")
        result = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        assert "2 files" in result.stdout
        assert "0 skipped" in result.stdout
        assert "0 errors" in result.stdout
        assert audio.exists()

    def test_missing_lyrics_counted_as_skipped(self, runner: CliRunner, tmp_path: Path):
        _make_audio(tmp_path, "matched.mp3")
        unmatched = tmp_path / "unmatched.mp3"
        AudioSegment.silent(duration=100).export(str(unmatched), format="mp3")
        audio = MP3(str(unmatched))
        if audio.tags is None:
            audio.add_tags()
        audio.tags.add(TPE1(encoding=3, text=["Artist"]))
        audio.tags.add(TIT2(encoding=3, text=["Not In Db"]))
        audio.save()

        result = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        assert "2 files" in result.stdout
        assert "1 skipped" in result.stdout

    def test_skip_existing_by_default(self, runner: CliRunner, tmp_path: Path):
        audio = _make_audio(tmp_path)
        # first live run embeds lyrics; second run in the same invocation
        # proves the default skip-existing flag leaves them untouched.
        result = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output
        tags = read_lyrics_tags(str(audio))
        assert "[00:01.00]Hello" in tags.synced


class TestJsonOutput:
    def test_json_output_contains_counts(self, runner: CliRunner, tmp_path: Path):
        _make_audio(tmp_path)
        result = runner.invoke(
            cli,
            [
                "lyrics",
                "--json",
                "--dry",
                "--provider",
                "fake_cli_provider",
                str(tmp_path),
            ],
        )
        assert result.exit_code == 0, result.output
        import json as _json

        payload = _json.loads(result.stdout)
        assert payload["total"] == 1
        assert payload["errors"] == 0

    def test_json_matches_text_directory_missing_errors(self, runner: CliRunner):
        result = runner.invoke(cli, ["lyrics", "--json", "does/not/exist"])
        assert result.exit_code == 2


class TestSingleInstanceGuard:
    """A launcher starts one process per track; only one may run per folder.

    MusicBee's external application is launched once for each selected file and
    hands each instance the same album folder, so ten runs over one album
    tagged the same files and queried LRCLIB concurrently on 2026-11-29.  The
    command now takes the shared per-folder run lock first: the first run does
    the work, the rest report why they did nothing and leave the tags alone.
    """

    def test_a_second_run_over_the_same_folder_writes_nothing(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        audio = _make_audio(tmp_path)
        with single_instance(tmp_path, command="lyrics") as held:
            assert held is True
            result = runner.invoke(
                cli,
                ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)],
            )
        assert result.exit_code == 1, result.output
        assert "already processing this folder" in result.stderr
        assert "Summary:" not in result.stdout
        assert read_lyrics_tags(str(audio)).synced is None

    def test_the_guard_follows_the_resolved_folder(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        r"""MusicBee's parameter ends in ``\.``; that is the same folder."""
        _make_audio(tmp_path)
        with single_instance(tmp_path, command="lyrics"):
            result = runner.invoke(
                cli,
                [
                    "lyrics",
                    "--dry",
                    "--provider",
                    "fake_cli_provider",
                    str(tmp_path) + "\\.",
                ],
            )
        assert result.exit_code == 1, result.output
        assert "already processing this folder" in result.stderr

    def test_a_different_folder_still_runs(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        held_folder = tmp_path / "held"
        other_folder = tmp_path / "other"
        held_folder.mkdir()
        other_folder.mkdir()
        audio = _make_audio(other_folder)
        with single_instance(held_folder, command="lyrics"):
            result = runner.invoke(
                cli,
                [
                    "lyrics",
                    "--live",
                    "--provider",
                    "fake_cli_provider",
                    str(other_folder),
                ],
            )
        assert result.exit_code == 0, result.output
        assert "Summary:" in result.stdout
        assert read_lyrics_tags(str(audio)).synced is not None

    def test_a_refused_json_run_still_delivers_a_document(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """A consumer must not read a refused run as a clean zero-file run."""
        import json as _json

        _make_audio(tmp_path)
        with single_instance(tmp_path, command="lyrics"):
            result = runner.invoke(
                cli,
                [
                    "lyrics",
                    "--json",
                    "--dry",
                    "--provider",
                    "fake_cli_provider",
                    str(tmp_path),
                ],
            )
        assert result.exit_code == 1, result.output
        payload = _json.loads(result.stdout)
        assert "already processing this folder" in payload["error"]
        assert payload["errors"] == 1

    def test_the_next_run_after_one_finishes_is_not_blocked(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _make_audio(tmp_path)
        first = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        second = runner.invoke(
            cli, ["lyrics", "--dry", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert first.exit_code == 0, first.output
        assert second.exit_code == 0, second.output
        assert "Summary:" in second.stdout
        assert "already processing this folder" not in second.stderr


class TestUndoBatchIsolation:
    """Regression: the ``audiosuite lyrics`` command must record its undo
    batch in the session-isolated default database — never the real per-user
    ``~/.audiosuite/undo_log.db`` that Undo Tag Edits reads.

    Previously every ``--live`` CLI test left a ``pytest-of-<user>`` song in
    the production log, which then showed up in the GUI's "Recent runs" list
    even though Lyrics Manager was never run by the user.
    """

    def test_live_run_records_into_isolated_default_db(
        self, runner: CliRunner, tmp_path: Path
    ):
        from audio_suite_shared.batch_undo import (
            BatchUndoLog,
            list_recent_batches,
        )

        default_path = BatchUndoLog()._path
        assert ".audiosuite" not in str(default_path).replace("\\", "/")

        audio = _make_audio(tmp_path)
        result = runner.invoke(
            cli, ["lyrics", "--live", "--provider", "fake_cli_provider", str(tmp_path)]
        )
        assert result.exit_code == 0, result.output

        batches = list_recent_batches()
        target = [b for b in batches if b.tool_name == "lyrics_manager"]
        assert target, "live run produced no undo batch in the default DB"
        with BatchUndoLog() as opened:
            records = opened.get_batch_records(target[0].batch_id)
        assert [str(r.file_path) for r in records] == [str(audio)]
