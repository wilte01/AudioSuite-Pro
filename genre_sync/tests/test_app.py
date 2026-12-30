"""
Tests for genre_sync.app — GenreSetterApp orchestrator.

Strategy: mock all tkinter / shared-library dependencies so we
exercise the wiring and callback logic without a real GUI.
Changed in 1.4.0: the slot grid is sized from DEFAULT_MAX_WORKERS.
Changed in 2.0.0: adds the ``TestCompletionSeam`` cases driving
``run_processing`` into the completion handler (PLAN D117).

Changed in 2.9.0: the _open_folder tests patch the shared helper (A1).
Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2), so the progress and
completion handlers are asserted through the Tk-thread writes they schedule,
the error handler is the shell's, and the completion shell carries the shell's
results frame.
Changed in 2.9.0: ``start_processing`` snapshots the run's folder and mode on
the main thread, so the worker reads those instead of the Tk variables.
Changed in 2.9.0: covers the shell's Auto End close - the marker it writes,
the status sentence it shows, and a checkbox-only launch (D60).

Changed in 3.2.0: the scope switch is snapshotted, saved, mirrored and
stated in the report header.
Changed in 4.1.0: W3-10 seeds the scope from the shared store, saves it on user
edit after the CLI is applied, removes the run-start scope save, and covers the
isolated-config real-window lifecycle.
"""

import json
import sys
import tkinter as tk
from pathlib import Path
from queue import Queue
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import audio_suite_shared.suite_config as suite_config
from genre_sync.app import GenreSetterApp


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    """Keep every ``suite_config`` save out of the developer's real file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestGenreSetterAppInit:
    def test_constructor_sets_default_state(self, mock_tk_app):
        assert mock_tk_app._log_path == ""
        assert mock_tk_app._dir_path == ""
        assert mock_tk_app.auto_end is False

    def test_constructor_creates_slot_pool(self, mock_tk_app):
        from audio_suite_shared.constants import DEFAULT_MAX_WORKERS

        assert len(mock_tk_app.slot_vars) == DEFAULT_MAX_WORKERS
        assert mock_tk_app.slot_queue.qsize() == DEFAULT_MAX_WORKERS

    def test_constructor_initializes_tk_vars(self, mock_tk_app):
        assert mock_tk_app.run_mode.get() == "Dry Run"

    def test_constructor_loads_last_directory(self, make_mocked_app):
        """A window opened with no folder restores the last one from config."""
        with make_mocked_app(last_directory="/previous/dir") as app:
            assert app.folder_path.get() == "/previous/dir"


class TestGenreSetterAppStartProcessing:
    def test_start_processing_without_folder_shows_warning(self, mock_tk_app):
        mock_tk_app.folder_path.set("")
        with patch("genre_sync.app.messagebox") as mock_msg:
            mock_tk_app.start_processing()
            mock_msg.showwarning.assert_called_once()

    def test_start_processing_with_invalid_folder_shows_error(self, mock_tk_app):
        mock_tk_app.folder_path.set("/nonexistent/path/xyz123")
        with patch("genre_sync.app.messagebox") as mock_msg:
            mock_tk_app.start_processing()
            mock_msg.showerror.assert_called_once()

    def test_start_processing_valid_folder_starts_thread(self, mock_tk_app, tmp_path):
        d = tmp_path / "music"
        d.mkdir()
        mock_tk_app.folder_path.set(str(d))
        with patch("genre_sync.app.threading.Thread") as mock_thread:
            mock_tk_app.start_processing()
            mock_thread.assert_called_once()
            mock_thread.return_value.start.assert_called_once()

    def test_start_processing_disables_start_button(self, mock_tk_app, tmp_path):
        d = tmp_path / "music"
        d.mkdir()
        mock_tk_app.folder_path.set(str(d))
        with patch("genre_sync.app.threading.Thread"):
            mock_tk_app.start_processing()
            mock_tk_app.start_btn.config.assert_called()


class TestRunInputsAreSnapshotted:
    """The worker reads what ``start_processing`` took, not the Tk variables."""

    def test_start_processing_snapshots_the_folder_and_mode(
        self, mock_tk_app, tmp_path
    ):
        d = tmp_path / "music"
        d.mkdir()
        mock_tk_app.folder_path.set(str(d))
        mock_tk_app.run_mode.set("Live Update")

        with patch("genre_sync.app.threading.Thread"):
            mock_tk_app.start_processing()

        assert mock_tk_app._run_path == str(d)
        assert mock_tk_app._run_mode == "Live Update"

    def test_the_worker_reads_the_snapshot_not_the_widgets(self, mock_tk_app, tmp_path):
        """A Tk variable read off the Tk thread is what this locks out."""
        from genre_sync.app import GenreSetterApp

        d = tmp_path / "music"
        d.mkdir()
        mock_tk_app.folder_path.set(str(d))
        mock_tk_app.run_mode.set("Dry Run")
        with patch("genre_sync.app.threading.Thread"):
            mock_tk_app.start_processing()

        # A late read would see these; the run must ignore both.
        mock_tk_app.folder_path = MagicMock()
        mock_tk_app.folder_path.get.return_value = "/somewhere/else"
        mock_tk_app.run_mode = MagicMock()
        mock_tk_app.run_mode.get.return_value = "Live Update"

        with (
            patch("genre_sync.app.active_batch"),
            patch("genre_sync.app.file_processor.run_processing") as mock_run,
        ):
            GenreSetterApp._run(mock_tk_app)

        assert mock_run.call_args.kwargs["dir_path"] == str(d)
        assert mock_run.call_args.kwargs["is_dry_run"] is True


class TestGenreSetterAppCallbackSignatures:
    """Verify every callback signature matches between app.py and
    core/file_processor.py to prevent kwarg mismatch bugs."""

    def test_on_complete_accepts_processed_kwarg(self, mock_tk_app, tmp_path):
        """_on_complete must accept 'processed' which run_processing() passes."""
        mock_tk_app._dir_path = str(tmp_path)
        mock_tk_app._log_path = str(tmp_path / "genre_sync_log.txt")
        mock_tk_app.run_mode.set("Dry Run")
        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = []
            mock_tk_app._on_complete(
                total=10,
                processed=10,  # extra kwarg from file_processor.run_processing()
                updated=5,
                skipped=3,
                no_genre=2,
                errors=0,
                duration_secs=30.0,
                log_entries=[],  # extra kwarg from file_processor.run_processing()
                log_updated=[],
                log_skipped=[],
                log_no_genre=[],
                log_errors=[],
            )

    def test_on_complete_rejects_nothing(self, mock_tk_app, tmp_path):
        """_on_complete must tolerate any extra kwargs via **kwargs."""
        mock_tk_app._dir_path = str(tmp_path)
        mock_tk_app._log_path = str(tmp_path / "genre_sync_log.txt")
        mock_tk_app.run_mode.set("Dry Run")
        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = []
            mock_tk_app._on_complete(
                total=1,
                updated=1,
                skipped=0,
                no_genre=0,
                errors=0,
                duration_secs=1.0,
                log_updated=[],
                log_skipped=[],
                log_no_genre=[],
                log_errors=[],
                processed=1,  # must be tolerated
                log_entries=[],  # must be tolerated
                unexpected_extra="should not crash",  # must be tolerated
            )


class TestGenreSetterAppCallbacks:
    def test_on_progress_updates_progress_bar(self, mock_tk_app):
        mock_tk_app._on_progress(
            processed=5,
            total=10,
            updated=3,
            skipped=1,
            no_genre=1,
            errors=0,
            display_text="[DRY_RUN] track.mp3 \u2192 Would set: Rock",
        )
        assert mock_tk_app.progress.__setitem__.called

    def test_on_progress_inserts_display_text(self, mock_tk_app):
        mock_tk_app._on_progress(
            processed=1,
            total=1,
            updated=1,
            skipped=0,
            no_genre=0,
            errors=0,
            display_text="[UPDATED] track.mp3 \u2192 Set to: Rock",
        )
        mock_tk_app.file_listbox.insert.assert_called_once()

    def test_on_progress_updates_stats_label(self, mock_tk_app):
        mock_tk_app._on_progress(
            processed=3,
            total=5,
            updated=2,
            skipped=1,
            no_genre=0,
            errors=0,
            display_text="test",
        )
        mock_tk_app.stats_label.config.assert_called()

    def test_progress_writes_are_scheduled_on_the_tk_thread(self, mock_tk_app):
        """The runner calls this handler from its pool, never on the Tk thread."""
        mock_tk_app.root.after.side_effect = None  # record, do not execute
        mock_tk_app._on_progress(
            processed=1,
            total=4,
            updated=1,
            skipped=0,
            no_genre=0,
            errors=0,
            display_text="[DRY_RUN] a.mp3",
        )
        assert mock_tk_app.root.after.call_args.args == (
            0,
            mock_tk_app._update_progress_ui,
            1,
            4,
            1,
            0,
            0,
            0,
            "[DRY_RUN] a.mp3",
        )
        # Nothing was written straight from the worker thread.
        mock_tk_app.stats_label.config.assert_not_called()
        mock_tk_app.file_listbox.insert.assert_not_called()

    def test_on_complete_writes_log_and_updates_ui(self, mock_tk_app, tmp_path):
        mock_tk_app._dir_path = str(tmp_path)
        mock_tk_app._log_path = str(tmp_path / "genre_sync_log.txt")
        mock_tk_app.run_mode.set("Dry Run")

        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = ["line1\n", "line2\n"]
            mock_tk_app._on_complete(
                total=10,
                updated=5,
                skipped=3,
                no_genre=2,
                errors=0,
                duration_secs=30.0,
                log_updated=[],
                log_skipped=[],
                log_no_genre=[],
                log_errors=[],
            )
            log_content = (tmp_path / "genre_sync_log.txt").read_text(encoding="utf-8")
            assert log_content == "line1\nline2\n"
            mock_tk_app.completion_label.config.assert_called()

    def test_on_complete_with_auto_end_logs_append_and_schedules_close(
        self, mock_tk_app, tmp_path
    ):
        mock_tk_app._dir_path = str(tmp_path)
        mock_tk_app._log_path = str(tmp_path / "genre_sync_log.txt")
        mock_tk_app.run_mode.set("Dry Run")
        mock_tk_app.auto_end = True

        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = ["line1\n"]
            mock_tk_app._on_complete(
                total=1,
                updated=1,
                skipped=0,
                no_genre=0,
                errors=0,
                duration_secs=1.0,
                log_updated=[],
                log_skipped=[],
                log_no_genre=[],
                log_errors=[],
            )
            log_content = (tmp_path / "genre_sync_log.txt").read_text(encoding="utf-8")
            assert "Auto End" in log_content
            mock_tk_app.root.after.assert_called()

    def test_auto_end_checkbox_alone_marks_and_closes(self, mock_tk_app, tmp_path):
        """A standalone launch arms Auto End from the Setup checkbox (D60)."""
        mock_tk_app._dir_path = str(tmp_path)
        mock_tk_app._log_path = str(tmp_path / "genre_sync_log.txt")
        mock_tk_app.run_mode.set("Dry Run")
        mock_tk_app.auto_end = False
        mock_tk_app.auto_end_var = MagicMock()
        mock_tk_app.auto_end_var.get.return_value = True

        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = ["line1\n"]
            mock_tk_app._on_complete(
                total=1,
                updated=1,
                skipped=0,
                no_genre=0,
                errors=0,
                duration_secs=1.0,
                log_updated=[],
                log_skipped=[],
                log_no_genre=[],
                log_errors=[],
            )
            log_content = (tmp_path / "genre_sync_log.txt").read_text(encoding="utf-8")
            assert "[Auto End enabled - closing in 2 seconds...]" in log_content
            mock_tk_app.root.after.assert_any_call(2000, mock_tk_app.root.destroy)

    def test_completion_writes_the_report_then_schedules_the_render(self, tmp_path):
        """The report is written on the worker; the widgets are Tk-thread writes."""
        app = _completion_shell(tmp_path)
        app.root.after.side_effect = None  # record, do not execute

        app._on_complete(
            total=2,
            updated=1,
            skipped=1,
            no_genre=0,
            errors=0,
            duration_secs=1.0,
            log_updated=["a.mp3 | Would set: Rock\n"],
            log_skipped=["b.mp3 | Already set: Rock\n"],
            log_no_genre=[],
            log_errors=[],
        )

        report = (tmp_path / "genre_dry_run_log.txt").read_text(encoding="utf-8")
        assert "SUMMARY:" in report
        assert "Would update: 1" in report
        callbacks = [call_.args[1] for call_ in app.root.after.call_args_list]
        assert app._render_completion_ui in callbacks
        app.summary_label.config.assert_not_called()
        app.completion_label.config.assert_not_called()
        app.notebook.select.assert_not_called()

    def test_on_complete_handles_log_write_error(self, mock_tk_app):
        mock_tk_app._log_path = "/nonexistent/folder/log.txt"
        mock_tk_app.run_mode.set("Dry Run")

        with patch("genre_sync.app.log_builder.build_log_lines") as mock_build:
            mock_build.return_value = ["line1\n"]
            with patch("genre_sync.app.messagebox") as mock_msg:
                mock_tk_app._on_complete(
                    total=1,
                    updated=1,
                    skipped=0,
                    no_genre=0,
                    errors=0,
                    duration_secs=1.0,
                    log_updated=[],
                    log_skipped=[],
                    log_no_genre=[],
                    log_errors=[],
                )
                mock_msg.showerror.assert_called_once()

    def test_on_error_shows_error_and_reenables_button(self, mock_tk_app):
        """The shell's error handler is the one this window inherits."""
        with patch("audio_suite_shared.suite_app.messagebox") as mock_msg:
            mock_tk_app._on_error("Something went wrong")
            mock_msg.showerror.assert_called_once()
            mock_tk_app.start_btn.config.assert_called()


class TestShellIdentity:
    """What this window tells the shared shell about itself."""

    def test_the_stats_line_keeps_this_tools_counters(self):
        from genre_sync.app import GenreSetterApp

        assert (
            GenreSetterApp.processing_stats_text
            == "Processed: 0 | Updated: 0 | Skipped: 0 | Errors: 0"
        )

    def test_the_completion_heading_is_the_one_the_tab_opened_with(self):
        from genre_sync.app import GenreSetterApp

        assert GenreSetterApp.completion_text == "Processing Complete!"


class TestGenreSetterAppApplyCliArgs:
    def test_apply_cli_args_sets_the_folder(self, mock_tk_app):
        from genre_sync.utils.cli_args import GenreSyncArgs

        parsed = GenreSyncArgs(folder_path="/cli/music")
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            mock_tk_app._apply_cli_args()
        assert mock_tk_app.folder_path.get() == "/cli/music"

    def test_apply_cli_args_triggers_auto_start(self, mock_tk_app):
        from genre_sync.utils.cli_args import GenreSyncArgs

        parsed = GenreSyncArgs(
            folder_path="/cli/music", auto_start=True, mode_given=True
        )
        with (
            patch("genre_sync.app.cli_args.parse", return_value=parsed),
            patch.object(mock_tk_app.root, "after") as mock_after,
        ):
            mock_tk_app._apply_cli_args()
        mock_after.assert_called_once_with(1500, mock_tk_app.start_processing)


class TestGenreSetterAppActions:
    def test_browse_folder_calls_helper(self, mock_tk_app):
        mock_tk_app._browse_folder()
        mock_tk_app._browse_folder_standard.assert_called_once_with(
            title="Select Music Directory",
            path_variable=mock_tk_app.folder_path,
            save_last_dir=True,
        )

    def test_open_folder_with_valid_path(self, mock_tk_app):
        mock_tk_app.folder_path.set("/some/valid/path")
        with patch("audio_suite_shared.ui_helpers.os.path.exists", return_value=True):
            with patch(
                "audio_suite_shared.ui_helpers.platform_utils.open_path"
            ) as mock_open:
                mock_tk_app._open_folder()
                mock_open.assert_called_once_with("/some/valid/path")

    def test_open_folder_with_invalid_path_shows_info(self, mock_tk_app):
        mock_tk_app.folder_path.set("/invalid/path")
        with patch("audio_suite_shared.ui_helpers.os.path.exists", return_value=False):
            with patch("audio_suite_shared.ui_helpers.messagebox") as mock_msg:
                mock_tk_app._open_folder()
                mock_msg.showinfo.assert_called_once()

    def test_open_help_calls_helper(self, mock_tk_app):
        mock_tk_app._open_help()
        mock_tk_app._open_help_standard.assert_called_once_with(
            "Genre_Sync_User_Guide.docx"
        )

    def test_open_log_calls_helper(self, mock_tk_app):
        mock_tk_app._open_log()
        mock_tk_app._open_log_standard.assert_called_once()

    def test_reset_ui_clears_list_and_resets_progress(self, mock_tk_app):
        mock_tk_app._reset_ui()
        mock_tk_app.file_listbox.delete.assert_called_with(0, "end")


def _make_shell_app():
    """Build a GenreSetterApp shell with mock attributes."""
    app = object.__new__(GenreSetterApp)
    app.root = MagicMock()
    app.folder_path = MagicMock()
    app.run_mode = MagicMock()
    app.auto_end = False
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.recursive = MagicMock()
    return app


class TestApplyCliArgsDriven:
    """A driver launch applies the inherited values the handshake gave."""

    def _run(self, parsed):
        app = _make_shell_app()
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        return app

    def test_inherited_values_applied_to_panel_vars(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        parsed = GenreSyncArgs(
            folder_path="D:/Music",
            live_mode=True,
            mode_given=True,
            auto_start=True,
            auto_end=True,
            clear_logs=True,
            parallel_run=True,
        )
        app = self._run(parsed)
        app.folder_path.set.assert_called_once_with("D:/Music")
        app.run_mode.set.assert_called_once_with("Live Update")
        app.auto_start_var.set.assert_called_once_with(True)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)
        assert app.auto_end is True

    def test_auto_start_schedules_processing(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = self._run(
            GenreSyncArgs(folder_path="D:/Music", auto_start=True, mode_given=True)
        )
        app.root.after.assert_called_once_with(1500, app.start_processing)


class TestApplyCliArgsStandalone:
    """A launch without a folder leaves every value untouched."""

    def test_no_folder_path_returns_before_mirroring(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(folder_path="", live_mode=True, mode_given=True)
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_not_called()
        app.clear_logs_var.set.assert_not_called()
        app.root.after.assert_not_called()

    def test_given_scope_applies(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(
            folder_path="D:/Music", recursive=True, recursive_given=True
        )
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.recursive.set.assert_called_once_with(True)

    def test_scope_not_given_keeps_the_saved_value(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(
            folder_path="D:/Music", recursive=False, recursive_given=False
        )
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.recursive.set.assert_not_called()

    def test_mode_not_given_keeps_the_window_default(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(folder_path="D:/Music", live_mode=True, mode_given=False)
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_not_called()

    def test_dry_run_mode_string(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(folder_path="D:/Music", live_mode=False, mode_given=True)
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Dry Run")


# ---------------------------------------------------------------------------
# Completion seam: the processor payload must reach the handler _run binds and
# land in the report the run writes.
# ---------------------------------------------------------------------------


def _completion_shell(tmp_path: Path) -> Any:
    """Shell with only what the completion path touches."""
    from genre_sync.app import GenreSetterApp

    app = object.__new__(GenreSetterApp)
    app.root = MagicMock()
    # The completion schedules its widget writes onto the Tk thread; run them
    # inline so the assertions below read the render the user would see.
    app.root.after.side_effect = lambda delay, func, *args: func(*args)
    app._log_path = str(tmp_path / "genre_dry_run_log.txt")
    app._dir_path = str(tmp_path)
    app.run_mode = MagicMock()
    app.run_mode.get.return_value = "Dry Run"
    app._run_mode = "Dry Run"
    app._run_recursive = False
    app.auto_end = False
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.completion_label = MagicMock()
    app.notebook = MagicMock()
    app.results_frame = MagicMock()
    app.start_btn = MagicMock()
    return app


class TestCompletionSeam:
    """``run_processing`` publishes into the handler ``_run`` binds."""

    @staticmethod
    def _fake_process_single_file(
        name: str,
        dir_path: str,
        is_dry_run: bool,
        slot_vars: Any,
        slot_queue: Any,
        lock: Any,
        on_progress: Any,
    ) -> None:
        """Stand in for the per-file pass, one outcome per file."""
        outcomes = {
            "a.mp3": {"updated": 1, "skipped": 0, "no_genre": 0, "errors": 0},
            "b.mp3": {"updated": 0, "skipped": 1, "no_genre": 0, "errors": 0},
            "c.mp3": {"updated": 0, "skipped": 0, "no_genre": 1, "errors": 0},
            "d.mp3": {"updated": 0, "skipped": 0, "no_genre": 0, "errors": 1},
        }
        outcome = outcomes[name]
        on_progress(
            n_updated=outcome["updated"],
            n_skipped=outcome["skipped"],
            n_no_genre=outcome["no_genre"],
            n_errors=outcome["errors"],
            display_text=name,
            log_updated=f"{name}\n" if outcome["updated"] else "",
            log_skipped=f"{name}\n" if outcome["skipped"] else "",
            log_no_genre=f"{name}\n" if outcome["no_genre"] else "",
            log_errors=f"{name}\n" if outcome["errors"] else "",
        )

    def test_the_real_payload_is_written(self, tmp_path: Path) -> None:
        """Every published count reaches the report the handler writes."""
        from genre_sync.core import file_processor

        for name in ("a.mp3", "b.mp3", "c.mp3", "d.mp3"):
            (tmp_path / name).write_bytes(b"")
        app = _completion_shell(tmp_path)

        with patch.object(
            file_processor,
            "process_single_file",
            side_effect=self._fake_process_single_file,
        ):
            file_processor.run_processing(
                dir_path=str(tmp_path),
                is_dry_run=True,
                slot_vars=[MagicMock()],
                slot_queue=Queue(),
                on_progress=MagicMock(),
                on_complete=app._on_complete,
                on_error=MagicMock(),
            )

        report = (tmp_path / "genre_dry_run_log.txt").read_text(encoding="utf-8")
        assert "Total files: 4" in report
        assert "Would update: 1" in report
        assert "Skipped (already correct): 1" in report
        assert "No genre fields: 1" in report
        assert "Errors: 1" in report

    @pytest.mark.parametrize(
        "field",
        [
            "total",
            "updated",
            "skipped",
            "no_genre",
            "errors",
            "duration_secs",
            "log_updated",
            "log_skipped",
            "log_no_genre",
            "log_errors",
        ],
    )
    def test_a_missing_field_raises_and_writes_no_report(
        self, tmp_path: Path, field: str
    ) -> None:
        """A dropped field names itself and leaves no report behind."""
        app = _completion_shell(tmp_path)
        payload: dict[str, Any] = {
            "total": 4,
            "updated": 1,
            "skipped": 1,
            "no_genre": 1,
            "errors": 1,
            "duration_secs": 1.0,
            "log_updated": ["a.mp3\n"],
            "log_skipped": ["b.mp3\n"],
            "log_no_genre": ["c.mp3\n"],
            "log_errors": ["d.mp3\n"],
        }
        payload.pop(field)

        with pytest.raises(TypeError) as caught:
            app._on_complete(**payload)

        assert field in str(caught.value)
        assert not (tmp_path / "genre_dry_run_log.txt").exists()


class TestRecursiveScope:
    """The scope switch is snapshotted, saved, mirrored and reported."""

    def test_the_report_header_states_the_scope(self, tmp_path):
        app = _completion_shell(tmp_path)
        app._run_recursive = True
        app._on_complete(
            total=1,
            updated=1,
            skipped=0,
            no_genre=0,
            errors=0,
            duration_secs=0.0,
            log_updated=["a.mp3 | Set to: Rock\n"],
            log_skipped=[],
            log_no_genre=[],
            log_errors=[],
        )

        report = (tmp_path / "genre_dry_run_log.txt").read_text(encoding="utf-8")
        assert "Sub-folders: yes\n" in report

    def test_start_processing_snapshots_the_scope_without_saving(self, tmp_path):
        app = object.__new__(GenreSetterApp)
        app.folder_path = MagicMock(**{"get.return_value": str(tmp_path)})
        app.run_mode = MagicMock(**{"get.return_value": "Dry Run"})
        app.recursive = MagicMock(**{"get.return_value": True})
        app.start_btn = MagicMock()
        app.file_listbox = MagicMock()
        app.progress = MagicMock()
        app.stats_label = MagicMock()
        app.notebook = MagicMock()
        app.overall_status = MagicMock()
        app.processing_frame = MagicMock()
        app.claim_folder_run = MagicMock(return_value=True)

        with (
            patch("genre_sync.app.os.path.isdir", return_value=True),
            patch("genre_sync.app.threading.Thread") as thread,
            patch("genre_sync.app.suite_config.save_value") as save_value,
        ):
            app.start_processing()

        save_value.assert_not_called()
        assert app._run_recursive is True
        assert thread.call_args.kwargs["target"] == app._run

    def test_a_given_driver_scope_overrides_the_window_value(self):
        from genre_sync.utils.cli_args import GenreSyncArgs

        app = _make_shell_app()
        parsed = GenreSyncArgs(
            folder_path="D:/Music", recursive=True, recursive_given=True
        )
        with patch("genre_sync.app.cli_args.parse", return_value=parsed):
            app._apply_cli_args()

        app.recursive.set.assert_called_once_with(True)


class TestSharedPreferencesAndRunOnlyOverrides:
    """W3-10: edits save, and CLI overrides never rewrite the saved store."""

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
        with (
            patch(
                "audio_suite_shared.suite_app.bootstrap_tool_app",
                return_value=(MagicMock(), None),
            ),
            patch(
                "genre_sync.app.suite_config.load_last_directory",
                return_value="",
            ),
        ):
            try:
                app = GenreSetterApp(top)
            except Exception:
                top.destroy()
                raise
        root.update()
        return app, top, scheduled

    @staticmethod
    def _close_window(top: tk.Toplevel) -> None:
        for timer_id in top.tk.call("after", "info"):
            top.after_cancel(str(timer_id))
        top.destroy()

    @staticmethod
    def _saved_snapshot() -> dict[str, object]:
        suite_config._invalidate_cache()
        if not suite_config.CONFIG_PATH.exists():
            return {}
        data: dict[str, object] = json.loads(
            suite_config.CONFIG_PATH.read_text(encoding="utf-8")
        )
        for key in ("genre_sync_window", "last_directory"):
            data.pop(key, None)
        return data

    def test_fresh_window_opens_on_the_saved_default(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app, top, _ = self._build(root, monkeypatch, ["genre_sync"])
        try:
            assert app.recursive.get() is False
            assert app.run_mode.get() == "Dry Run"
        finally:
            self._close_window(top)

    def test_standalone_launch_restores_saved_value_without_saving(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from genre_sync.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(root, monkeypatch, ["Genre_Sync.pyw"])
        try:
            assert app.recursive.get() is True
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_user_edits_save_the_scope_for_the_card(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from genre_sync.utils import config as prefs
        from master_driver.state.app_state import AppState

        app, top, _ = self._build(root, monkeypatch, ["genre_sync"])
        try:
            app.recursive.set(True)

            assert prefs.load_recursive() is True
            data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
            assert data["genre_sync_recursive"] is True

            card = AppState(master=top)
            assert card.genre_sync_recursive.get() is True
        finally:
            self._close_window(top)

    def test_folder_only_launch_keeps_saved_scope(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from genre_sync.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Genre_Sync.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
            ],
        )
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.recursive.get() is True
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from genre_sync.utils import config as prefs

        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Genre_Sync.pyw",
                str(tmp_path),
                "0",
                "--live",
                "--no-start",
                "--no-end",
                "--clear-logs",
                "--parallel-run",
                "--no-recursive",
            ],
        )
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.run_mode.get() == "Live Update"
            assert app.recursive.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from genre_sync.utils import config as prefs

        (tmp_path / "track.mp3").touch()
        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, scheduled = self._build(
            root,
            monkeypatch,
            [
                "Genre_Sync.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--no-recursive",
            ],
        )
        try:
            assert app.start_processing in scheduled
            with (
                patch.object(app, "claim_folder_run", return_value=True),
                patch("genre_sync.app.threading.Thread"),
            ):
                scheduled[-1]()

            assert app._run_path == str(tmp_path)
            assert app._run_mode == "Dry Run"
            assert app._run_recursive is False
            assert app.run_mode.get() == "Dry Run"
            assert app.recursive.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)
