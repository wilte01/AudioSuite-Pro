"""
Tests for asx_extractor.app.ASXExtractorTool GUI-level methods.

Covers preset CRUD, user actions (_open_log, _open_folder,
start_extraction), auto-end behaviour, the log-write-failure
branch inside _run(), and the full _run() orchestration
(moved here from the former test_app_run.py, iteration-9 G5.1).

ASXExtractorTool requires a live tk.Tk() + bootstrap_tool_app() to
construct normally.  We bypass __init__ via __new__ and stub only
the attributes each method under test reads.

Changed in 2.9.0: the window composes ``SuiteApp``, so the shell's widget
names and its completion replace the six-stage checklist and the hand-enabled
log button, and ``_run`` takes the folder, mode and subfolder choice as
arguments (C1 stage 2).

Changed in 3.8.0: the live-run tests open a real undo batch and remove mocks
return an (ok, reason) pair, because a playlist removal is now refused unless
its delete snapshot is recorded (WP-12).

Changed in 4.1.0: W4-14 shares the saved scope between the window, card and
command line, and locks run-only launcher overrides.
"""

from __future__ import annotations

import json
import sys
import tkinter as tk
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import audio_suite_shared.suite_config as suite_config
from asx_extractor.app import TOOL_ID, ASXExtractorTool
from asx_extractor.utils import cli_args as asx_cli_args


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every test away from the developer's real suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(tool: ASXExtractorTool) -> None:
    """Drive the worker with the folder and mode the tool was built with."""
    tool._run(tool._test_folder, tool._test_mode, tool._test_recursive)


def _make_tool(
    folder: str = "",
    mode: str = "Dry Run (Simulated)",
    auto_end: bool = False,
) -> ASXExtractorTool:
    """Build an ASXExtractorTool instance with only the attributes
    the GUI-level methods depend on, bypassing __init__."""
    tool = ASXExtractorTool.__new__(ASXExtractorTool)

    tool.current_folder = MagicMock()
    tool.current_folder.get.return_value = folder

    tool.asx_action_mode = MagicMock()
    tool.asx_action_mode.get.return_value = mode

    # root.after must run its callback synchronously, forwarding the arguments
    # the window passed, so no real Tk event loop is needed.
    tool.root = MagicMock()
    tool.root.after.side_effect = lambda _delay, callback=None, *args: (
        callback(*args) if callable(callback) else None
    )

    # The shell's Processing and Results widgets.
    tool.processing_frame = MagicMock()
    tool.results_frame = MagicMock()
    tool.progress = MagicMock()
    tool.stats_label = MagicMock()
    tool.file_listbox = MagicMock()
    tool.overall_status = MagicMock()
    tool.summary_label = MagicMock()
    tool.completion_label = MagicMock()
    tool.time_label = MagicMock()
    tool.start_btn = MagicMock()
    tool.notebook = MagicMock()

    tool.auto_end_var = MagicMock()
    tool.auto_end_var.get.return_value = auto_end
    tool.recursive_var = MagicMock()
    tool.recursive_var.get.return_value = False

    tool._run_mode = "Dry Run"
    tool._dir_path = ""
    tool._log_path = ""
    tool._refresh_preset_list = MagicMock()
    tool._preset_combo = MagicMock()
    tool._out_dir = ""

    # What ``_run(tool)`` hands the worker.
    tool._test_folder = Path(folder)
    tool._test_mode = mode
    tool._test_recursive = False

    return tool


# ---------------------------------------------------------------------------
# Preset CRUD
# ---------------------------------------------------------------------------


class TestCollectSettings:
    def test_returns_run_mode_from_widget(self) -> None:
        tool = _make_tool(mode="Execute Extraction (Permanent)")
        result = tool._collect_settings()
        assert result == {
            "run_mode": "Execute Extraction (Permanent)",
            "recursive": False,
        }
        tool.asx_action_mode.get.assert_called_once()

    def test_returns_dry_run_mode(self) -> None:
        tool = _make_tool(mode="Dry Run (Simulated)")
        result = tool._collect_settings()
        assert result == {"run_mode": "Dry Run (Simulated)", "recursive": False}


class TestApplyPreset:
    def test_sets_mode_when_run_mode_present(self) -> None:
        tool = _make_tool()
        tool._apply_preset({"run_mode": "Execute Extraction (Permanent)"})
        tool.asx_action_mode.set.assert_called_once_with(
            "Execute Extraction (Permanent)"
        )

    def test_sets_scope_when_recursive_present(self) -> None:
        tool = _make_tool()
        tool._apply_preset({"recursive": True})
        tool.recursive_var.set.assert_called_once_with(True)
        tool.asx_action_mode.set.assert_not_called()

    def test_old_preset_without_scope_keeps_current_scope(self) -> None:
        tool = _make_tool()
        tool._apply_preset({"run_mode": "Execute Extraction (Permanent)"})
        tool.recursive_var.set.assert_not_called()

    def test_does_nothing_when_run_mode_absent(self) -> None:
        tool = _make_tool()
        tool._apply_preset({"other_key": "value"})
        tool.asx_action_mode.set.assert_not_called()

        tool._apply_preset({"run_mode": "Execute Extraction (Permanent)"})

        tool.asx_action_mode.set.assert_called_once_with(
            "Execute Extraction (Permanent)"
        )

    def test_empty_dict_is_a_noop(self) -> None:
        tool = _make_tool()
        tool._apply_preset({})
        tool.asx_action_mode.set.assert_not_called()

        tool._apply_preset({"run_mode": "Execute Extraction (Permanent)"})

        tool.asx_action_mode.set.assert_called_once_with(
            "Execute Extraction (Permanent)"
        )


class TestOnPresetSelected:
    @patch("audio_suite_shared.suite_app.suite_config")
    def test_loads_and_applies_when_settings_nonempty(self, mock_sc: MagicMock) -> None:
        mock_sc.load_preset.return_value = {
            "run_mode": "Execute Extraction (Permanent)"
        }
        tool = _make_tool()
        tool.use_preset("my_preset")

        mock_sc.load_preset.assert_called_once_with(TOOL_ID, "my_preset")
        tool.asx_action_mode.set.assert_called_once_with(
            "Execute Extraction (Permanent)"
        )
        tool.recursive_var.set.assert_not_called()

    @patch("audio_suite_shared.suite_app.suite_config")
    def test_restores_scope_from_preset(self, mock_sc: MagicMock) -> None:
        mock_sc.load_preset.return_value = {
            "run_mode": "Dry Run (Simulated)",
            "recursive": True,
        }
        tool = _make_tool()
        tool.use_preset("scope_preset")

        tool.recursive_var.set.assert_called_once_with(True)

    @patch("audio_suite_shared.suite_app.suite_config")
    def test_does_not_apply_when_settings_empty(self, mock_sc: MagicMock) -> None:
        mock_sc.load_preset.return_value = {}
        tool = _make_tool()
        tool.use_preset("empty_preset")

        mock_sc.load_preset.assert_called_once_with(TOOL_ID, "empty_preset")
        tool.asx_action_mode.set.assert_not_called()

    @patch("audio_suite_shared.suite_app.suite_config")
    def test_does_not_apply_when_settings_none(self, mock_sc: MagicMock) -> None:
        mock_sc.load_preset.return_value = None
        tool = _make_tool()
        tool.use_preset("missing_preset")

        mock_sc.load_preset.assert_called_once_with(TOOL_ID, "missing_preset")
        tool.asx_action_mode.set.assert_not_called()


class TestSaveCurrentAsPreset:
    @patch("audio_suite_shared.suite_app.suite_config")
    def test_saves_collected_settings_and_refreshes(self, mock_sc: MagicMock) -> None:
        mock_sc.list_presets.return_value = ["a", "b"]
        tool = _make_tool(mode="Dry Run (Simulated)")
        tool.store_preset("my_preset")

        mock_sc.save_preset.assert_called_once_with(
            TOOL_ID,
            "my_preset",
            {"run_mode": "Dry Run (Simulated)", "recursive": False},
        )
        mock_sc.list_presets.assert_called_once_with(TOOL_ID)
        tool._refresh_preset_list.assert_called_once_with(["a", "b"])


class TestDeletePreset:
    @patch("audio_suite_shared.suite_app.suite_config")
    def test_deletes_and_refreshes(self, mock_sc: MagicMock) -> None:
        mock_sc.list_presets.return_value = ["remaining"]
        tool = _make_tool()
        tool.remove_preset("old_preset")

        mock_sc.delete_preset.assert_called_once_with(TOOL_ID, "old_preset")
        mock_sc.list_presets.assert_called_once_with(TOOL_ID)
        tool._refresh_preset_list.assert_called_once_with(["remaining"])

    @patch("audio_suite_shared.suite_app.suite_config")
    def test_refresh_shows_empty_list_after_last_delete(
        self, mock_sc: MagicMock
    ) -> None:
        mock_sc.list_presets.return_value = []
        tool = _make_tool()
        tool.remove_preset("only_preset")

        tool._refresh_preset_list.assert_called_once_with([])


# ---------------------------------------------------------------------------
# User actions
# ---------------------------------------------------------------------------


class TestStartExtraction:
    @patch("asx_extractor.app.threading.Thread")
    def test_resets_progress_selects_tab_starts_thread(
        self, mock_thread_cls: MagicMock
    ) -> None:
        mock_thread = MagicMock()
        mock_thread_cls.return_value = mock_thread

        tool = _make_tool(folder="/some/folder")
        tool.start_extraction()

        tool.start_btn.config.assert_called_once_with(state="disabled")
        tool.file_listbox.delete.assert_called_once_with(0, "end")
        tool.notebook.select.assert_called_once_with(tool.processing_frame)
        mock_thread_cls.assert_called_once_with(
            target=tool._run,
            args=(Path("/some/folder"), "Dry Run (Simulated)", False),
            daemon=True,
        )
        mock_thread.start.assert_called_once()

    @patch("asx_extractor.app.threading.Thread")
    @patch("asx_extractor.app.messagebox")
    def test_shows_warning_when_no_folder(
        self,
        mock_mb: MagicMock,
        mock_thread_cls: MagicMock,
    ) -> None:
        tool = _make_tool(folder="")
        tool.start_extraction()

        mock_mb.showwarning.assert_called_once_with(
            "No Directory", "Please select a target directory first."
        )
        mock_thread_cls.assert_not_called()
        tool.notebook.select.assert_not_called()


# ---------------------------------------------------------------------------
# Auto-end in _run
# ---------------------------------------------------------------------------


class TestRunAutoEnd:
    """When auto_end_var.get() is truthy, the completion schedules
    root.destroy() after 2000 ms so the Master Driver handshake closes the
    window."""

    def test_auto_end_schedules_destroy(self, tmp_path: Path) -> None:
        tool = _make_tool(folder=str(tmp_path), auto_end=True)

        _run(tool)

        # root.after must have been called with (2000, root.destroy)
        destroy_calls = [c for c in tool.root.after.call_args_list if c.args[0] == 2000]
        assert len(destroy_calls) == 1
        assert destroy_calls[0].args[1] == tool.root.destroy

    def test_no_auto_end_does_not_schedule_destroy(self, tmp_path: Path) -> None:
        tool = _make_tool(folder=str(tmp_path), auto_end=False)

        _run(tool)

        destroy_calls = [c for c in tool.root.after.call_args_list if c.args[0] == 2000]
        assert len(destroy_calls) == 0


# ---------------------------------------------------------------------------
# Log-write failure in _run (lines 319-325)
# ---------------------------------------------------------------------------


class TestRunLogWriteSuccess:
    """A written log leaves the run quiet; the failure branch is covered
    end-to-end by ``TestRunLogWriteFailureEndToEnd`` below."""

    def test_log_write_success_does_not_show_error(self, tmp_path: Path) -> None:
        tool = _make_tool(folder=str(tmp_path))

        with (
            patch(
                "asx_extractor.app.file_ops.write_extraction_log",
                return_value=True,
            ) as mock_log,
            patch("asx_extractor.app.messagebox") as mock_mb,
        ):
            _run(tool)

        mock_log.assert_called_once()
        mock_mb.showerror.assert_not_called()


# ---------------------------------------------------------------------------
# _run log-write failure end-to-end (real file, no ASX files → zero/zero)
# ---------------------------------------------------------------------------


class TestRunLogWriteFailureEndToEnd:
    """Integration: the log-write-failure branch fires on an empty
    directory (zero ASX files) when write_extraction_log is mocked
    to return False.  Verifies the messagebox is reached without
    crashing the rest of _run()."""

    def test_log_failure_on_empty_dir_shows_error(self, tmp_path: Path) -> None:
        tool = _make_tool(folder=str(tmp_path))

        with (
            patch(
                "asx_extractor.app.file_ops.write_extraction_log",
                return_value=False,
            ),
            patch("asx_extractor.app.messagebox") as mock_mb,
        ):
            _run(tool)

        mock_mb.showerror.assert_called_once_with(
            "Log Error", "Could not write the extraction log."
        )
        # The run still finishes: the button comes back and Results is shown.
        tool.start_btn.config.assert_called_once_with(state="normal")
        tool.notebook.select.assert_called_once_with(tool.results_frame)


# ---------------------------------------------------------------------------
# _browse_folder and _open_help (delegation methods)
# ---------------------------------------------------------------------------


class TestBrowseFolder:
    def test_delegates_to_browse_folder_standard(self) -> None:
        tool = _make_tool(folder="/some/folder")
        tool._browse_folder_standard = MagicMock()
        tool._browse_folder()
        tool._browse_folder_standard.assert_called_once_with(
            title="Select Music Directory",
            path_variable=tool.current_folder,
            save_last_dir=True,
        )


# ---------------------------------------------------------------------------
# Moved from test_app_run.py (iteration-9 G5.1): tests for
# asx_extractor.app.ASXExtractorTool._run().
#
# Covers the orchestration fix for the silent-swallow bug in file_ops:
# a copy_audio_file() / remove_asx_file() failure must now be reflected
# in the extraction log as a failure, and a copy failure must prevent
# the corresponding ASX playlist from being removed.
#
# ASXExtractorTool requires a live tk.Tk() + bootstrap_tool_app() to
# construct normally, which pulls in window geometry, styles, and other
# display-dependent machinery unrelated to _run()'s pure orchestration
# logic. To keep these tests fast, deterministic, and free of a real Tk
# event loop, we bypass __init__ via __new__ and stub only the
# attributes _run() actually touches.
# ---------------------------------------------------------------------------


def _write_asx(path: Path, href: str) -> Path:
    path.write_text(f'<ASX><Entry><ref href="{href}"/></Entry></ASX>', encoding="utf-8")
    return path


class TestRunCopyFailureHandling:
    """Covers the fix: a failed copy must not be reported as a success,
    and must prevent removal of the corresponding ASX file."""

    def test_successful_copy_and_removal_reports_success(self, tmp_path):
        """Models the realistic case: the ASX playlist lives in
        source_dir, but its referenced audio lives elsewhere (e.g. a
        separate music library folder) — extraction pulls it in."""
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        audio = library_dir / "track.mp3"
        audio.write_bytes(b"x")

        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        asx = _write_asx(source_dir / "track.asx", str(audio.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Execute Extraction (Permanent)")

        with (
            patch("asx_extractor.core.file_ops.SEND2TRASH_AVAILABLE", False),
        ):
            _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (1)" in log_text
        assert "FAILURES (0)" in log_text
        assert not asx.exists()  # removed
        assert (source_dir / "track.mp3").exists()  # copied in

    def test_audio_already_colocated_with_asx_is_a_same_file_edge_case(self, tmp_path):
        """Edge case only — not a real-world scenario for this tool.
        Confirmed intended use: every .asx always points to a real
        audio file living OUTSIDE source_dir; extraction pulls it in,
        then the .asx is deleted. The audio and its .asx never
        legitimately share a directory.

        This test exists only to document behaviour if a malformed or
        mistaken ASX happens to reference a file already inside
        source_dir: copy_audio_file hits shutil.SameFileError (copying
        a file onto itself). This is now correctly surfaced as a
        failure rather than the old behaviour of silently swallowing
        it and deleting the ASX regardless."""
        audio = tmp_path / "track.mp3"
        audio.write_bytes(b"x")
        asx = _write_asx(tmp_path / "track.asx", str(audio.resolve()))

        tool = _make_tool(folder=str(tmp_path), mode="Execute Extraction (Permanent)")

        with (
            patch("asx_extractor.core.file_ops.SEND2TRASH_AVAILABLE", False),
        ):
            _run(tool)

        log_text = (tmp_path / "Extraction_Log.txt").read_text()
        assert "FAILURES (1)" in log_text
        assert "COPY FAILED" in log_text
        assert asx.exists()  # not removed — copy never succeeded

    def test_copy_failure_prevents_asx_removal_and_is_logged_as_failure(self, tmp_path):
        """Reproduces the silent-swallow bug scenario: copy_audio_file
        fails (destination directory vanishes mid-run). Before the fix,
        this was reported as a success and the ASX was deleted anyway,
        permanently losing the playlist with nothing copied. After the
        fix, it must be a logged failure and the ASX must survive."""
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        audio = library_dir / "track.mp3"
        audio.write_bytes(b"x")

        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        asx = _write_asx(source_dir / "track.asx", str(audio.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Execute Extraction (Permanent)")

        with (
            patch("asx_extractor.app.file_ops.copy_audio_file", return_value=False),
            patch("asx_extractor.app.file_ops.remove_asx_file") as mock_remove,
        ):
            _run(tool)
            mock_remove.assert_not_called()

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (0)" in log_text
        assert "FAILURES (1)" in log_text
        assert "COPY FAILED" in log_text
        assert asx.exists()  # never removed — the bug this guards against

    def test_asx_removal_failure_is_logged_as_failure_not_success(self, tmp_path):
        """If the copy succeeds but the ASX removal fails (e.g. file
        locked), the item must be logged as a failure, not silently
        counted as a success."""
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        audio = library_dir / "track.mp3"
        audio.write_bytes(b"x")

        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        _write_asx(source_dir / "track.asx", str(audio.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Execute Extraction (Permanent)")

        with (
            patch("asx_extractor.app.file_ops.copy_audio_file", return_value=True),
            patch(
                "asx_extractor.app.file_ops.remove_asx_file",
                return_value=(False, "trash denied"),
            ),
        ):
            _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (0)" in log_text
        assert "FAILURES (1)" in log_text
        assert "ASX REMOVAL FAILED" in log_text


class TestRunDirectoryScan:
    """Covers gaps in the Step 1 scan logic: extension case-insensitivity,
    non-.asx files being ignored, empty directories, and multi-file
    aggregation — none of which were previously exercised end-to-end."""

    def test_uppercase_asx_extension_is_detected(self, tmp_path):
        # app.py filters with f.suffix.lower() == ".asx" — an uppercase
        # .ASX file (plausible on Windows) was never actually tested.
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        audio = library_dir / "track.mp3"
        audio.write_bytes(b"x")

        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        _write_asx(source_dir / "TRACK.ASX", str(audio.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Dry Run (Simulated)")
        _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (1)" in log_text

    def test_non_asx_files_are_ignored(self, tmp_path):
        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        (source_dir / "notes.txt").write_text("not an asx file")
        (source_dir / "cover.jpg").write_bytes(b"\xff\xd8")

        tool = _make_tool(folder=str(source_dir), mode="Dry Run (Simulated)")
        _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (0)" in log_text
        assert "FAILURES (0)" in log_text

    def test_empty_directory_writes_zero_zero_log(self, tmp_path):
        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()

        tool = _make_tool(folder=str(source_dir), mode="Dry Run (Simulated)")
        _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (0)" in log_text
        assert "FAILURES (0)" in log_text
        assert "No successful extractions" in log_text
        assert "No failures detected" in log_text

    def test_multiple_asx_files_all_aggregated(self, tmp_path):
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()

        # Two that will succeed, one that will fail (missing audio).
        for name in ("a", "b"):
            audio = library_dir / f"{name}.mp3"
            audio.write_bytes(b"x")
            _write_asx(source_dir / f"{name}.asx", str(audio.resolve()))
        missing = library_dir / "ghost.mp3"
        _write_asx(source_dir / "c.asx", str(missing.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Dry Run (Simulated)")
        _run(tool)

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (2)" in log_text
        assert "FAILURES (1)" in log_text
        assert "c.asx" in log_text
        assert "FILE NOT FOUND" in log_text

    def test_dry_run_never_calls_copy_or_remove(self, tmp_path):
        library_dir = tmp_path / "Library"
        library_dir.mkdir()
        audio = library_dir / "track.mp3"
        audio.write_bytes(b"x")

        source_dir = tmp_path / "Playlists"
        source_dir.mkdir()
        _write_asx(source_dir / "track.asx", str(audio.resolve()))

        tool = _make_tool(folder=str(source_dir), mode="Dry Run (Simulated)")

        with (
            patch("asx_extractor.app.file_ops.copy_audio_file") as mock_copy,
            patch("asx_extractor.app.file_ops.remove_asx_file") as mock_remove,
        ):
            _run(tool)
            mock_copy.assert_not_called()
            mock_remove.assert_not_called()

        log_text = (source_dir / "Extraction_Log.txt").read_text()
        assert "SUCCESSFUL EXTRACTIONS (1)" in log_text


class TestSharedPreferencesAndRunOnlyOverrides:
    """W4-14: edits save, and launcher overrides never rewrite the saved store."""

    @staticmethod
    def _build(root, monkeypatch, argv):
        top = tk.Toplevel(root)
        top.withdraw()
        scheduled = []
        monkeypatch.setattr(
            top,
            "after",
            lambda delay, fn, *args, **kwargs: scheduled.append(fn) or "after#0",
        )
        monkeypatch.setattr(sys, "argv", argv)
        parsed = asx_cli_args.parse() if len(argv) > 1 else None
        kwargs = (
            {
                "initial_directory": parsed.directory,
                "initial_mode": parsed.mode,
                "recursive": parsed.recursive if parsed.recursive_given else None,
                "auto_start": parsed.auto_start,
                "auto_end": parsed.auto_end,
                "clear_logs": parsed.clear_logs,
                "parallel_run": parsed.parallel_run,
            }
            if parsed is not None
            else {}
        )
        with (
            patch(
                "audio_suite_shared.suite_app.bootstrap_tool_app",
                return_value=(MagicMock(), None),
            ),
            patch(
                "asx_extractor.app.suite_config.load_last_directory",
                return_value="",
            ),
        ):
            try:
                app = ASXExtractorTool(top, **kwargs)
            except Exception:
                top.destroy()
                raise
        root.update()
        return app, top, scheduled

    @staticmethod
    def _close_window(top):
        for timer_id in top.tk.call("after", "info"):
            top.after_cancel(str(timer_id))
        top.destroy()

    @staticmethod
    def _saved_snapshot():
        suite_config._invalidate_cache()
        if not suite_config.CONFIG_PATH.exists():
            return {}
        data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
        for key in ("asx_extractor_window", "last_directory"):
            data.pop(key, None)
        return data

    def test_fresh_window_opens_on_the_saved_default(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app, top, _ = self._build(root, monkeypatch, ["ASX_Playlist_Extractor.pyw"])
        try:
            assert app.recursive_var.get() is False
            assert app.asx_action_mode.get() == "Dry Run (Simulated)"
        finally:
            self._close_window(top)

    def test_standalone_launch_restores_saved_value_without_saving(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from asx_extractor.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(root, monkeypatch, ["ASX_Playlist_Extractor.pyw"])
        try:
            assert app.recursive_var.get() is True
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_user_edits_save_the_scope_for_the_card(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from asx_extractor.utils import config as prefs
        from master_driver.state.app_state import AppState

        app, top, _ = self._build(root, monkeypatch, ["ASX_Playlist_Extractor.pyw"])
        try:
            app.recursive_var.set(True)

            assert prefs.load_recursive() is True
            data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
            assert data["asx_recursive"] is True

            card = AppState(master=top)
            assert card.asx_recursive.get() is True
        finally:
            self._close_window(top)

    def test_folder_only_launch_keeps_saved_scope(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from asx_extractor.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "ASX_Playlist_Extractor.pyw",
                str(tmp_path),
                "--mode",
                "Dry Run (Simulated)",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
            ],
        )
        try:
            assert app.current_folder.get() == str(tmp_path)
            assert app.recursive_var.get() is True
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from asx_extractor.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "ASX_Playlist_Extractor.pyw",
                str(tmp_path),
                "--mode",
                "Dry Run (Simulated)",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--parallel-run",
                "--no-recursive",
            ],
        )
        try:
            assert app.current_folder.get() == str(tmp_path)
            assert app.asx_action_mode.get() == "Dry Run (Simulated)"
            assert app.recursive_var.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from asx_extractor.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, scheduled = self._build(
            root,
            monkeypatch,
            [
                "ASX_Playlist_Extractor.pyw",
                str(tmp_path),
                "--mode",
                "Dry Run (Simulated)",
                "--start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--no-recursive",
            ],
        )
        try:
            assert app.start_extraction in scheduled
            with patch("asx_extractor.app.threading.Thread") as thread_cls:
                scheduled[-1]()

            args = thread_cls.call_args.kwargs["args"]
            assert args == (tmp_path, "Dry Run (Simulated)", False)
            assert app._run_mode == "Dry Run"
            assert app.recursive_var.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)
