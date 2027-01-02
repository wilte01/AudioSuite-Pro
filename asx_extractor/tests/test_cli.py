"""Tests for asx_extractor CLI commands.

Changed in 2.9.0: this file's first change in the window that opened at
c50e533; the per-file note lock names that window 2.9.0, and the 2.9.1
note below records what changed.

Changed in 2.9.1: the empty-folder cases expect status 1 and the reason,
and ``run_cli_extraction`` reports the abort instead of completing with
zeroes.

Changed in 3.8.0: remove_asx_file mocks return an (ok, reason) pair, and a
refusal reason reaches the failure log (WP-12).

Changed in 4.1.0: W4-14 makes an omitted --recursive use the shared saved scope
while an explicit flag still overrides it for that run.
"""
# Changed in 3.3.1: the stop test for this tool's own loop.

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

# Import the CLI module so @cli.command() decorators register on the group.
import asx_extractor.cli  # noqa: F401
import audio_suite_shared.suite_config as suite_config
from asx_extractor import cli as asx_cli
from asx_extractor.core import asx_parser, file_ops
from audio_suite_shared.batch_undo import list_recent_batches, revert_batch_by_id
from audio_suite_shared.cli_base import cli
from audio_suite_shared.run_stop import clear_stop, request_stop


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every command away from the developer's real suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def audio_dir(tmp_path: Path) -> Path:
    d = tmp_path / "playlists"
    d.mkdir()
    return d


class TestAsxExtractHelp:
    def test_help_output_includes_all_options(self, runner: CliRunner):
        result = runner.invoke(cli, ["asx-extract", "--help"])
        assert result.exit_code == 0
        assert "DIRECTORY" in result.output
        assert "--dry" in result.output
        assert "--json" in result.output
        assert "--recursive / --no-recursive" in result.output
        assert "Omitting the flag uses the saved setting" in result.output
        assert "[default:" not in result.output


class TestAsxExtractValidation:
    def test_nonexistent_directory_returns_error(
        self, runner: CliRunner, tmp_path: Path
    ):
        result = runner.invoke(cli, ["asx-extract", str(tmp_path / "missing")])
        assert result.exit_code != 0

    def test_file_path_not_directory_returns_error(
        self, runner: CliRunner, tmp_path: Path
    ):
        f = tmp_path / "file.txt"
        f.write_text("x")
        result = runner.invoke(cli, ["asx-extract", str(f)])
        assert result.exit_code != 0


class TestAsxExtractRun:
    def test_dry_run_on_empty_dir(self, runner: CliRunner, audio_dir: Path):
        result = runner.invoke(cli, ["asx-extract", str(audio_dir), "--dry"])
        # A folder with no playlist is a run that could not start, so it
        # reports one failed item instead of a clean zero.
        assert result.exit_code == 1
        assert "No ASX playlists found" in result.output

    def test_json_flag(self, runner: CliRunner, audio_dir: Path):
        import json as _json

        result = runner.invoke(cli, ["asx-extract", str(audio_dir), "--dry", "--json"])
        assert result.exit_code == 1
        payload = _json.loads(result.stdout)
        assert payload["errors"] == 1
        assert "No ASX playlists found" in payload["error"]


class TestRecursiveScanOption:
    """W4-14: the scope defaults to the saved setting; flags override it."""

    @staticmethod
    def _delivered(audio_dir: Path, *extra: str) -> bool:
        with patch.object(file_ops, "discover_asx_files", return_value=[]) as discover:
            CliRunner().invoke(cli, ["asx-extract", str(audio_dir), "--dry", *extra])
        discover.assert_called_once()
        return bool(discover.call_args.args[1])

    def test_the_default_run_is_flat(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir) is False

    def test_the_positive_flag_is_forwarded(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir, "--recursive") is True

    def test_the_negative_flag_is_forwarded(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir, "--no-recursive") is False

    def test_the_saved_scope_is_the_default(
        self, audio_dir: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text('{"asx_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        assert self._delivered(audio_dir) is True

    def test_an_explicit_scope_beats_the_saved_one_without_changing_it(
        self, audio_dir: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text('{"asx_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        assert self._delivered(audio_dir, "--no-recursive") is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is True

    def test_an_old_nested_card_value_is_read_as_the_default(
        self, audio_dir: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            '{"card_settings": {"asx_recursive": true}}', encoding="utf-8"
        )
        suite_config._invalidate_cache()

        assert self._delivered(audio_dir) is True


class TestNoOpCallbacks:
    """The headless fallback callbacks must be harmless no-ops."""

    def test_no_op_accepts_any_kwargs(self) -> None:
        from asx_extractor.cli import _no_op

        _no_op(anything="value", processed=0, total=1)

    def test_no_op_error_accepts_message(self) -> None:
        from asx_extractor.cli import _no_op_error

        _no_op_error("silently ignored")


# ---------------------------------------------------------------------------
# Moved from test_cli_run.py (iteration-9 G5.1): tests for
# asx_extractor/cli.py::run_cli_extraction — the orchestration layer that
# walks a directory of .asx playlists, parses each one, copies the resolved
# audio files, removes the ASX files, and writes a log.
#
# Core helpers are patched at their source modules because they are
# imported lazily inside run_cli_extraction.  (The asx_extractor.cli
# module is bound as `asx_cli` here: this file's `cli` name is the
# shared click group from audio_suite_shared.cli_base.)
# ---------------------------------------------------------------------------

_SUCCESS = {
    "success": True,
    "asx_fn": "a.asx",
    "asx_path": None,  # type: ignore[assignment]
    "audio_path": Path("song.mp3"),
}
_FAILURE = {
    "success": False,
    "asx_fn": "bad.asx",
    "audio_path": "N/A",
    "reason": "could not resolve audio",
}


def _fill(tgt: dict, **kw) -> dict:
    tgt.update(kw)
    return tgt


class TestRunCliExtraction:
    def _make_asx(self, tmp_path: Path, *names: str) -> None:
        for n in names:
            (tmp_path / n).write_text("<ASX/>")

    def test_a_stop_leaves_the_rest_unparsed_and_uncopied(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx", "b.asx")
        parsed: list[str] = []
        completions: list[dict] = []
        progress: list[dict] = []

        def _parse(asx_file: Path, source_dir: Path) -> dict:
            parsed.append(asx_file.name)
            request_stop()
            return _fill(dict(_SUCCESS), asx_fn=asx_file.name, asx_path=asx_file)

        try:
            with (
                patch.object(asx_parser, "process_asx_file", side_effect=_parse),
                patch.object(file_ops, "copy_audio_file") as copy,
                patch.object(file_ops, "remove_asx_file") as remove,
                patch.object(file_ops, "write_extraction_log"),
            ):
                asx_cli.run_cli_extraction(
                    str(tmp_path),
                    on_progress=lambda **kw: progress.append(kw),
                    on_complete=lambda **kw: completions.append(kw),
                )
        finally:
            clear_stop()

        assert parsed == ["a.asx"], "a playlist after the stop was parsed"
        copy.assert_not_called()
        remove.assert_not_called()
        assert completions[0]["total"] == 2
        assert completions[0]["successes"] == 1
        texts = [call.get("display_text", "") for call in progress]
        assert any("STOPPED: 1 file(s) not started" in text for text in texts)

    def test_empty_dir_reports_why(self, tmp_path: Path) -> None:
        completions: list = []
        errors: list = []
        asx_cli.run_cli_extraction(
            str(tmp_path),
            on_complete=completions.append,
            on_error=errors.append,
        )

        # No completion: the runner turns the reported error into the
        # single failed item the exit contract counts.
        assert not completions
        assert errors == ["No ASX playlists found in the selected directory."]

    def test_default_callbacks_are_noops(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        with (
            patch.object(asx_parser, "process_asx_file", return_value=_SUCCESS),
            patch.object(file_ops, "copy_audio_file", return_value=True),
            patch.object(file_ops, "remove_asx_file", return_value=(True, "")),
            patch.object(file_ops, "write_extraction_log"),
        ):
            asx_cli.run_cli_extraction(str(tmp_path))  # no callbacks -> must not raise

    def test_success_path_copies_and_removes(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        asx_path = tmp_path / "a.asx"
        calls: dict = {}
        progress: list[dict] = []
        with (
            patch.object(
                asx_parser,
                "process_asx_file",
                return_value=_fill(dict(_SUCCESS), asx_path=asx_path),
            ),
            patch.object(file_ops, "copy_audio_file", return_value=True) as copy,
            patch.object(
                file_ops, "remove_asx_file", return_value=(True, "")
            ) as remove,
            patch.object(file_ops, "write_extraction_log") as write_log,
        ):
            asx_cli.run_cli_extraction(
                str(tmp_path),
                on_progress=lambda **kw: progress.append(kw),
                on_complete=lambda **kw: calls.update(kw),
            )
        copy.assert_called_with(Path("song.mp3"), tmp_path)
        remove.assert_called_with(asx_path)
        write_log.assert_called_once()
        assert calls["processed"] == 1
        assert calls["failures"] == 0
        assert calls["errors"] == 0
        assert any("[OK]" in p["display_text"] for p in progress)

    def test_copy_failure_records_copy_failed(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        asx_path = tmp_path / "a.asx"
        calls: dict = {}
        with (
            patch.object(
                asx_parser,
                "process_asx_file",
                return_value=_fill(dict(_SUCCESS), asx_path=asx_path),
            ),
            patch.object(file_ops, "copy_audio_file", return_value=False),
            patch.object(file_ops, "remove_asx_file") as remove,
            patch.object(file_ops, "write_extraction_log"),
        ):
            asx_cli.run_cli_extraction(
                str(tmp_path), on_complete=lambda **kw: calls.update(kw)
            )
        remove.assert_not_called()
        assert calls["processed"] == 0
        assert calls["errors"] == 1
        assert calls["failures"] == 1

    def test_remove_failure_records_removal_failed(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        asx_path = tmp_path / "a.asx"
        calls: dict = {}
        with (
            patch.object(
                asx_parser,
                "process_asx_file",
                return_value=_fill(dict(_SUCCESS), asx_path=asx_path),
            ),
            patch.object(file_ops, "copy_audio_file", return_value=True),
            patch.object(
                file_ops, "remove_asx_file", return_value=(False, "trash denied")
            ),
            patch.object(file_ops, "write_extraction_log") as write_log,
        ):
            asx_cli.run_cli_extraction(
                str(tmp_path), on_complete=lambda **kw: calls.update(kw)
            )
        assert calls["processed"] == 0
        assert calls["errors"] == 1
        assert calls["failures"] == 1
        failure = write_log.call_args.kwargs["failures"][0]
        assert failure["reason"] == (
            "AUDIO COPIED BUT ASX REMOVAL FAILED: trash denied"
        )

    def test_parse_failure_is_logged_as_fail(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "bad.asx")
        calls: dict = {}
        progress: list[dict] = []
        with (
            patch.object(asx_parser, "process_asx_file", return_value=_FAILURE),
            patch.object(file_ops, "copy_audio_file"),
            patch.object(file_ops, "remove_asx_file"),
            patch.object(file_ops, "write_extraction_log"),
        ):
            asx_cli.run_cli_extraction(
                str(tmp_path),
                on_progress=lambda **kw: progress.append(kw),
                on_complete=lambda **kw: calls.update(kw),
            )
        assert calls["errors"] == 1
        assert calls["failures"] == 1
        assert any("[FAIL]" in p["display_text"] for p in progress)

    def test_dry_run_skips_copy_and_remove(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        with (
            patch.object(
                asx_parser,
                "process_asx_file",
                return_value=_SUCCESS,
            ),
            patch.object(file_ops, "copy_audio_file") as copy,
            patch.object(file_ops, "remove_asx_file") as remove,
            patch.object(file_ops, "write_extraction_log") as write_log,
        ):
            asx_cli.run_cli_extraction(str(tmp_path), is_dry_run=True)
        copy.assert_not_called()
        remove.assert_not_called()
        mode = write_log.call_args.kwargs["mode_label"]
        assert "Dry Run" in mode

    def test_oserror_or_value_error_triggers_fatal(self, tmp_path: Path) -> None:
        self._make_asx(tmp_path, "a.asx")
        calls: dict = {}
        with (
            patch.object(
                asx_parser,
                "process_asx_file",
                side_effect=ValueError("boom"),
            ),
            patch.object(file_ops, "write_extraction_log"),
        ):
            asx_cli.run_cli_extraction(
                str(tmp_path), on_complete=lambda **kw: calls.update(kw)
            )
        assert calls["errors"] == 1
        assert calls["total"] == 0

    def test_permanent_run_and_undo_restores_the_playlist_and_removes_the_copy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        library = tmp_path / "Library"
        library.mkdir()
        audio = library / "song.mp3"
        audio.write_bytes(b"audio-bytes")
        source = tmp_path / "Playlists"
        source.mkdir()
        playlist = source / "mix.asx"
        original = (
            f'<ASX><Entry><ref href="{audio.resolve()}"/></Entry></ASX>'
        ).encode()
        playlist.write_bytes(original)
        db = tmp_path / "undo.db"
        monkeypatch.setenv("AUDIOSUITE_UNDO_DB", str(db))
        calls: dict = {}
        errors: list[str] = []

        with patch.object(file_ops, "SEND2TRASH_AVAILABLE", False):
            asx_cli.run_cli_extraction(
                str(source),
                on_complete=lambda **kw: calls.update(kw),
                on_error=errors.append,
            )

        copied = source / "song.mp3"
        assert errors == []
        assert calls["successes"] == 1
        assert copied.read_bytes() == b"audio-bytes"
        assert not playlist.exists()

        batches = list_recent_batches(db_path=db)
        assert len(batches) == 1
        result = revert_batch_by_id(batches[0].batch_id, db_path=db)

        assert result.failed == 0
        assert playlist.read_bytes() == original
        assert not copied.exists()
