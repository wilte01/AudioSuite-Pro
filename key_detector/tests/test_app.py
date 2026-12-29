"""
Tests for key_detector.app — CLI argument application, run dispatch, the
completion report and Auto End.

Uses the object.__new__ + MagicMock shell pattern so no real display or
bootstrap is needed.  The shell this window composes is covered once, in
``tests/test_suite_app_contract.py``; what is asserted here is Key Detector's
own wiring: its literals, its file_processor call, its per-tick stats line,
and the Auto End condition, which is this window's own even though the marker
and the close are the shell's (D56).

Changed in 1.4.0: the worker-slot pool expectations are derived from
``default_max_workers()`` instead of a literal pool of four (PLAN D56).

Changed in 2.9.0: an autouse fixture points the shared ``suite_config`` at
``tmp_path``.  Starting a run persists the last directory - a
read-modify-write of the whole document - so the start-processing cases were
rewriting the developer's real ``audio_suite_config.json``.

Changed in 2.9.0: the window composes ``SuiteApp`` (C1 stage 3), so the drives
name the shell's widgets and poller.  The Auto End and skipped-label cases go
through the ``on_complete`` the run hands to ``run_analysis`` rather than
calling a handler directly, so the same test holds across the migration and
fails if the port drops either behaviour.

Changed in 2.9.0: ``start_processing`` is the shell's (D56), so the two
validation cases patch ``messagebox`` where the shell reads it; the
``os.path.isdir`` case needs no move because both modules see one ``os``.

Changed in 3.2.0: the window's scope snapshot, save, mirror and report
header are asserted (REC-2).
Changed in 4.1.0: W3-6 adds real-window isolated-config lifecycle tests for
the shared saved settings, folder-only launches, run-only CLI overrides,
error-free deferred auto-start and user-edit traces, and the scope snapshot
no longer saves at run start.  The saved-config snapshot covers the whole
shared file minus geometry and last directory, and the run mode applies only
when the handshake gave it.
"""

import json
import sys
import tkinter as tk
from collections.abc import Callable
from queue import Queue, SimpleQueue
from tkinter import ttk
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_ANALYSIS_SECONDS, default_max_workers
from audio_suite_shared.suite_app import SuiteApp
from key_detector.app import KeyDetectorApp


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    """Keep every ``suite_config`` save out of the developer's real file.

    Starting a run persists the last directory, and that save rewrites the
    whole shared document - last directory, palette, font sizes, window
    geometry - so a test that left ``CONFIG_PATH`` alone replaced the
    developer's preferences.
    """
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    try:
        yield config_file
    finally:
        suite_config._invalidate_cache()


def _make_parsed(**overrides) -> MagicMock:
    defaults: dict = {
        "folder_path": "C:/music",
        "live_mode": False,
        "auto_start": False,
        "auto_end": False,
        "clear_logs": False,
        "parallel_run": False,
        "analysis_duration": 90,
        "parallel_mode": True,
        "max_workers": 6,
    }
    defaults.update(overrides)
    return MagicMock(**defaults)


def _make_cli_app() -> KeyDetectorApp:
    root = MagicMock()
    scheduled: list = []
    root.after.side_effect = lambda delay, fn, *a, **kw: scheduled.append((fn, a))
    app = object.__new__(KeyDetectorApp)
    app.root = root
    app._scheduled = scheduled
    app.folder_path = MagicMock()
    app.run_mode = MagicMock()
    app.analysis_duration = MagicMock()
    app.parallel_mode = MagicMock()
    app.max_workers = MagicMock()
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.auto_end = False
    app.recursive = MagicMock()
    app.start_processing = MagicMock()
    return app


def _make_batch_app(tmp_path, run_mode="Dry Run") -> KeyDetectorApp:
    """Shell holding every field the run/completion path reads."""
    is_dry_run = run_mode == "Dry Run"
    app = object.__new__(KeyDetectorApp)
    app.root = MagicMock()
    app.folder_path = MagicMock(**{"get.return_value": str(tmp_path)})
    app.run_mode = MagicMock(**{"get.return_value": run_mode})
    app.analysis_duration = MagicMock(**{"get.return_value": 45})
    app.parallel_mode = MagicMock(**{"get.return_value": True})
    app.max_workers = MagicMock(**{"get.return_value": 6})
    app.recursive = MagicMock(**{"get.return_value": False})
    app._recursive = False
    app.slot_queue = MagicMock()
    app._safe_slot_vars = [MagicMock() for _ in range(6)]
    app.progress = {}
    app.auto_end = False
    app.auto_end_var = MagicMock(**{"get.return_value": False})
    app.start_btn = MagicMock()
    app.file_listbox = MagicMock()
    app.notebook = MagicMock()
    app.overall_status = MagicMock()
    app.stats_label = MagicMock()
    app.processing_frame = MagicMock()
    app.results_frame = MagicMock()
    app.completion_label = MagicMock()
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app._dir_path = str(tmp_path)
    app._is_dry_run = is_dry_run
    app._analysis_seconds = 45
    app._parallel = True
    app._workers = 6
    app._ui_updates = SimpleQueue()
    return app


def _run_and_capture_completion(app):
    """Drive the real ``_run`` and return the ``on_complete`` it handed over."""
    with patch("key_detector.app.active_batch"):
        with patch("key_detector.core.file_processor.run_analysis") as mock_run:
            app._run()
    return mock_run.call_args.kwargs["on_complete"]


class TestApplyCliArgsDriven:
    """Driver launch: run controls mirrored onto the Setup tab panel."""

    def test_mirrors_all_run_controls(self):
        parsed = _make_parsed(
            live_mode=True,
            auto_start=True,
            auto_end=True,
            clear_logs=True,
            parallel_run=True,
        )
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        app.folder_path.set.assert_called_once_with("C:/music")
        app.run_mode.set.assert_called_once_with("Live Update")
        app.auto_start_var.set.assert_called_once_with(True)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)

        silent = _make_parsed(live_mode=False, mode_given=False)
        other = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=silent):
            other._apply_cli_args()
        other.run_mode.set.assert_not_called()

    def test_auto_start_schedules_processing(self):
        parsed = _make_parsed(auto_start=True)
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        fn, args = app._scheduled[-1]
        assert fn == app.start_processing
        assert args == ()

    def test_auto_end_bool_still_synced(self):
        parsed = _make_parsed(auto_end=True)
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        assert app.auto_end is True

    def test_tool_specific_settings_applied(self):
        parsed = _make_parsed(analysis_duration=45, parallel_mode=False, max_workers=2)
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        app.analysis_duration.set.assert_called_once_with(45)
        app.parallel_mode.set.assert_called_once_with(False)
        app.max_workers.set.assert_called_once_with(2)


class TestApplyCliArgsStandalone:
    """Standalone launch: no folder arg leaves everything untouched."""

    def test_no_folder_path_returns_before_mirroring(self):
        parsed = MagicMock(folder_path="", live_mode=True)
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
            app.run_mode.set.assert_not_called()
            app.clear_logs_var.set.assert_not_called()
            parsed.folder_path = "C:/music"
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Live Update")

    def test_dry_run_mode_string(self):
        parsed = _make_parsed()
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Dry Run")

    def test_no_auto_start_no_scheduling(self):
        parsed = _make_parsed(auto_start=False)
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Dry Run")
        app.root.after.assert_not_called()


class TestToolIdentity:
    """The literals the shell and the report read back per tool."""

    def test_tool_id_unchanged(self):
        assert KeyDetectorApp.TOOL_ID == "key_detector"

    def test_window_and_help_unchanged(self):
        assert KeyDetectorApp.window_key == "key_detector_window"
        assert KeyDetectorApp.title == "Key Detector & Tagger"
        assert KeyDetectorApp.program_name == "key_detector"
        assert KeyDetectorApp.HELP_GUIDE == "Key_Detector_User_Guide.docx"
        assert KeyDetectorApp.guide_name == KeyDetectorApp.HELP_GUIDE

    def test_config_keys_stay_in_the_key_namespace(self):
        app = _make_cli_app()
        assert app._setting_key("parallel_mode") == "key_parallel_mode"
        assert app._setting_key("max_workers") == "key_max_workers"

    def test_user_visible_strings_are_key_specific(self):
        assert KeyDetectorApp.STARTING_STATUS == "Detecting musical keys..."
        assert KeyDetectorApp.REPORT_HEADER == "KEY DETECTION REPORT"
        assert KeyDetectorApp.SKIPPED_LABEL == "Skipped (already tagged)"
        assert KeyDetectorApp.TAGGED_LABEL == "Tagged/Analyzed"
        assert KeyDetectorApp.LIVE_COMPLETION_TEXT == "Key Tagging Complete!"

    def test_the_window_composes_the_shared_shell(self):
        assert issubclass(KeyDetectorApp, SuiteApp)


class TestRunDispatch:
    """The one call that is Key Detector's own: file_processor.run_analysis."""

    def test_forwards_every_argument_to_run_analysis(self, tmp_path):
        app = _make_batch_app(tmp_path)
        with patch("key_detector.app.active_batch"):
            with patch("key_detector.core.file_processor.run_analysis") as mock_run:
                app._run()

        kwargs = mock_run.call_args.kwargs
        assert kwargs["dir_path"] == str(tmp_path)
        assert kwargs["is_dry_run"] is True
        assert kwargs["analysis_duration"] == 45
        assert kwargs["parallel_mode"] is True
        assert kwargs["max_workers"] == 6
        assert kwargs["slot_vars"] == app._safe_slot_vars
        assert kwargs["slot_queue"] is app.slot_queue
        assert kwargs["on_progress"] == app._on_progress
        assert kwargs["on_error"] == app._on_error

    def test_tag_writes_are_undoable_under_the_key_detector_batch(self, tmp_path):
        app = _make_batch_app(tmp_path)
        with patch("key_detector.app.active_batch") as mock_batch:
            with patch("key_detector.core.file_processor.run_analysis"):
                app._run()

        mock_batch.assert_called_once_with("key_detector", "tag_edit")

    def test_log_file_keeps_the_key_detector_names(self, tmp_path):
        app = _make_batch_app(tmp_path)
        with patch("key_detector.app.active_batch"):
            with patch("key_detector.core.file_processor.run_analysis"):
                app._run()
        assert app._log_path == str(tmp_path / "key_dry_run_log.txt")

    def test_live_run_uses_the_sync_log_name(self, tmp_path):
        app = _make_batch_app(tmp_path, run_mode="Live Update")
        with patch("key_detector.app.active_batch"):
            with patch("key_detector.core.file_processor.run_analysis") as mock_run:
                app._run()

        assert app._log_path == str(tmp_path / "key_sync_log.txt")
        assert mock_run.call_args.kwargs["is_dry_run"] is False

    def test_run_swallows_errors_from_the_analysis(self, tmp_path):
        """The context is ``reraise=False``: a failure must not kill the thread
        with an unhandled exception, and must be logged instead."""
        app = _make_batch_app(tmp_path)
        with patch("key_detector.app.active_batch"):
            with patch(
                "key_detector.core.file_processor.run_analysis",
                side_effect=RuntimeError("analysis blew up"),
            ):
                app._run()


class TestCompletionSeam:
    """``run_analysis`` publishes into the handler the window binds to it.

    The publisher is real: its analysis workflow is stood in for where it would
    decode audio, and the payload it emits is handed to the window's own
    handler, so the report is read back from disk instead of from the fields a
    writer just set.
    """

    @staticmethod
    def _fake_workflow(
        _processor: object,
        _dir_path: str,
        _slot_vars: object,
        _slot_queue: object,
        _on_progress: object,
        on_complete: Callable[..., None],
        _on_error: object,
        **_kwargs: object,
    ) -> None:
        """Stand in for the batch and publish the completion it would emit."""
        on_complete(
            total=3,
            processed=3,
            skipped=1,
            errors=0,
            duration_secs=61.0,
            log_entries=["song.mp3 -> C\n"],
        )

    def test_the_published_payload_reaches_the_written_report(self, tmp_path):
        from key_detector.core import file_processor

        app = _make_batch_app(tmp_path)
        app._log_path = str(tmp_path / "key_dry_run_log.txt")

        with patch.object(file_processor, "warm_analysis_stack"):
            with patch.object(
                file_processor,
                "run_analysis_workflow",
                side_effect=self._fake_workflow,
            ):
                file_processor.run_analysis(
                    dir_path=str(tmp_path),
                    is_dry_run=True,
                    analysis_duration=45,
                    slot_vars=[MagicMock()],
                    slot_queue=Queue(),
                    on_progress=app._on_progress,
                    # The window's own binding: the header is the run's, so a
                    # direct call would not prove the payload reaches it.
                    on_complete=lambda **kw: app._on_complete(
                        header=["KEY DETECTION REPORT\n"], **kw
                    ),
                    on_error=app._on_error,
                )
        app._poll_ui_updates()

        with open(app._log_path, encoding="utf-8") as handle:
            report = handle.read()
        assert "SUMMARY:" in report
        assert "Tagged/Analyzed: 2" in report
        assert "Skipped (already tagged): 1" in report
        assert "Time: 01:01" in report
        assert app.summary_label.config.call_args.kwargs["text"].startswith("Total: 3")


class TestOnCompleteReport:
    def _complete(self, app, **overrides) -> None:
        kwargs = {
            "header": ["H\n"],
            "total": 3,
            "processed": 3,
            "skipped": 1,
            "errors": 0,
            "duration_secs": 61.0,
            "log_entries": ["song.mp3 -> C\n"],
        }
        kwargs.update(overrides)
        app._on_complete(**kwargs)
        app._poll_ui_updates()

    def _shell(self, tmp_path, run_mode="Dry Run"):
        app = _make_batch_app(tmp_path, run_mode=run_mode)
        app._log_path = str(tmp_path / "key_dry_run_log.txt")
        return app

    def test_skipped_count_is_labelled_as_already_tagged(self, tmp_path):
        app = self._shell(tmp_path)
        self._complete(app)

        with open(app._log_path, encoding="utf-8") as handle:
            assert "Skipped (already tagged): 1" in handle.read()

    def test_summary_line_names_all_four_counts(self, tmp_path):
        app = self._shell(tmp_path)
        self._complete(app)

        text = app.summary_label.config.call_args.kwargs["text"]
        assert text == ("Total: 3 files\nTagged/Analyzed: 2\nSkipped: 1\nErrors: 0")

    def test_dry_run_completion_label(self, tmp_path):
        app = self._shell(tmp_path)
        self._complete(app)
        app._render_completion(61.0)

        assert (
            app.completion_label.config.call_args.kwargs["text"] == "Analysis Complete!"
        )

    def test_live_completion_label_is_key_specific(self, tmp_path):
        app = self._shell(tmp_path, run_mode="Live Update")
        self._complete(app)
        app._render_completion(61.0)

        assert (
            app.completion_label.config.call_args.kwargs["text"]
            == "Key Tagging Complete!"
        )

    def test_results_tab_is_shown_when_the_run_finishes(self, tmp_path):
        app = self._shell(tmp_path)
        self._complete(app)
        app._render_completion(61.0)

        app.notebook.select.assert_called_once_with(app.results_frame)

    def test_start_button_is_re_enabled_for_the_next_run(self, tmp_path):
        app = self._shell(tmp_path)
        self._complete(app)
        app._render_completion(61.0)

        app.start_btn.config.assert_called_once_with(state="normal")

    def test_the_progress_tick_writes_the_counters_and_the_line(self, tmp_path):
        app = self._shell(tmp_path)
        app._ui_updates.put(("progress", 3, 10, 1, 1, "song.mp3 -> C"))
        app._poll_ui_updates()

        assert app.stats_label.config.call_args.kwargs["text"] == (
            "Processed: 3 | Skipped: 1 | Errors: 1"
        )
        app.file_listbox.insert.assert_called_once()


class TestOnCompleteAutoEnd:
    """The driver's Auto End flag must close the window and mark the report.

    Key Detector used to consult only ``self.auto_end`` — the bool mirrored
    from the driver's CLI.  On a standalone launch the checkbox the user ticks
    in the Setup tab set ``auto_end_var`` alone, so the window never closed.
    Both halves are honoured now, and both are driven through the completion
    the processor publishes, so the port onto the shell cannot drop either.
    """

    def _shell(self, tmp_path, auto_end, checkbox):
        app = _make_batch_app(tmp_path)
        app._log_path = str(tmp_path / "key_dry_run_log.txt")
        app.auto_end = auto_end
        app.auto_end_var = MagicMock(**{"get.return_value": checkbox})
        return app

    def _complete(self, app) -> None:
        on_complete = _run_and_capture_completion(app)
        on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
        )
        app._poll_ui_updates()

    @staticmethod
    def _closes(app) -> bool:
        return any(call_.args[0] == 2000 for call_ in app.root.after.call_args_list)

    def test_checkbox_alone_closes(self, tmp_path):
        app = self._shell(tmp_path, auto_end=False, checkbox=True)
        self._complete(app)
        assert self._closes(app)

    def test_cli_bool_alone_closes(self, tmp_path):
        app = self._shell(tmp_path, auto_end=True, checkbox=False)
        self._complete(app)
        assert self._closes(app)

    def test_neither_leaves_the_window_open(self, tmp_path):
        app = self._shell(tmp_path, auto_end=False, checkbox=False)
        self._complete(app)
        assert not self._closes(app)

    def test_marker_reaches_the_report(self, tmp_path):
        app = self._shell(tmp_path, auto_end=False, checkbox=True)
        self._complete(app)

        with open(app._log_path, encoding="utf-8") as handle:
            assert "Auto End enabled" in handle.read()

    def test_the_driver_flag_writes_the_marker_too(self, tmp_path):
        """A driver launch never ticks the checkbox; its flag must mark the run."""
        app = self._shell(tmp_path, auto_end=True, checkbox=False)
        self._complete(app)

        with open(app._log_path, encoding="utf-8") as handle:
            report = handle.read()
        assert report.startswith("KEY DETECTION REPORT")
        assert "Auto End enabled" in report


class TestStartProcessingValidation:
    def test_no_folder_warns(self):
        app = object.__new__(KeyDetectorApp)
        app.folder_path = MagicMock(**{"get.return_value": ""})
        with patch("audio_suite_shared.suite_app.messagebox") as mock_box:
            app.start_processing()
        mock_box.showwarning.assert_called_once()

    def test_invalid_path_errors(self):
        app = object.__new__(KeyDetectorApp)
        app.folder_path = MagicMock(**{"get.return_value": "C:/nope"})
        with patch("audio_suite_shared.suite_app.os.path.isdir", return_value=False):
            with patch("audio_suite_shared.suite_app.messagebox") as mock_box:
                app.start_processing()
        mock_box.showerror.assert_called_once()

    def test_valid_folder_starts_the_shell_worker(self, tmp_path):
        app = _make_batch_app(tmp_path)
        with patch.object(KeyDetectorApp, "_start_worker") as start:
            app.start_processing()

        start.assert_called_once_with(app._run, ())

    def test_status_line_is_the_key_detection_one(self, tmp_path):
        app = _make_batch_app(tmp_path)
        with patch.object(KeyDetectorApp, "_start_worker"):
            app.start_processing()

        app.overall_status.set.assert_called_once_with("Detecting musical keys...")

    def test_the_run_settings_are_snapshotted_on_the_tk_thread(self, tmp_path):
        app = _make_batch_app(tmp_path, run_mode="Live Update")
        with patch.object(KeyDetectorApp, "_start_worker"):
            app.start_processing()

        assert app._dir_path == str(tmp_path)
        assert app._is_dry_run is False
        assert app._analysis_seconds == 45
        assert app._parallel is True
        assert app._workers == 6


@pytest.mark.gui
class TestSharedPreferencesAndRunOnlyOverrides:
    """W3-6: real-window isolated-config lifecycle for Key Detector."""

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
        try:
            app = KeyDetectorApp(top)
        except Exception:
            top.destroy()
            raise
        return top, app, scheduled

    @staticmethod
    def _saved_snapshot() -> dict[str, object]:
        suite_config._invalidate_cache()
        if not suite_config.CONFIG_PATH.exists():
            return {}
        data: dict[str, object] = json.loads(
            suite_config.CONFIG_PATH.read_text(encoding="utf-8")
        )
        for key in ("last_directory", "key_detector_window"):
            data.pop(key, None)
        return data

    def test_fresh_window_defaults_and_saved_values_are_isolated(
        self, root, monkeypatch
    ) -> None:
        top, app, _ = self._build(root, monkeypatch, ["key_detector"])
        try:
            assert app.analysis_duration.get() == DEFAULT_ANALYSIS_SECONDS
            assert app.parallel_mode.get() is False
            assert app.max_workers.get() == default_max_workers()
            assert app.recursive.get() is False
        finally:
            top.destroy()

    def test_user_edits_save_all_four_settings_and_card_opens_on_them(
        self, root, monkeypatch
    ) -> None:
        from key_detector.utils import config as key_config
        from master_driver.state.app_state import AppState

        top, app, _ = self._build(root, monkeypatch, ["key_detector"])
        try:
            app.analysis_duration.set(150)
            app.parallel_mode.set(True)
            app.max_workers.set(2)
            app.recursive.set(True)
            suite_config._invalidate_cache()

            assert key_config.load_duration() == "150"
            assert key_config.load_parallel() is True
            assert key_config.load_workers() == "2"
            assert key_config.load_recursive() is True
            data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
            assert data["key_duration"] == "150"
            assert data["key_parallel_mode"] is True
            assert data["key_max_workers"] == "2"
            assert data["key_recursive"] is True

            state = AppState(master=top)
            assert state.key_duration.get() == "150"
            assert state.key_parallel.get() is True
            assert state.key_workers.get() == "2"
            assert state.key_recursive.get() is True
        finally:
            top.destroy()

    def test_folder_only_launch_keeps_saved_settings(
        self, root, monkeypatch, tmp_path
    ) -> None:
        from key_detector.utils import config as key_config

        key_config.save_duration("120")
        key_config.save_parallel(True)
        key_config.save_workers(2)
        key_config.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        argv = [
            "Key_Detector.pyw",
            str(tmp_path),
            "0",
            "--dry",
            "--no-start",
            "--no-end",
        ]
        top, app, _ = self._build(root, monkeypatch, argv)
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.analysis_duration.get() == 120
            assert app.parallel_mode.get() is True
            assert app.max_workers.get() == 2
            assert app.recursive.get() is True
            assert self._saved_snapshot() == before
        finally:
            top.destroy()

    def test_cli_override_applies_given_values_for_the_run_only(
        self, root, monkeypatch, tmp_path
    ) -> None:
        from key_detector.utils import config as key_config

        key_config.save_duration("120")
        key_config.save_parallel(True)
        key_config.save_workers(2)
        key_config.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        argv = [
            "Key_Detector.pyw",
            str(tmp_path),
            "0",
            "--dry",
            "--no-start",
            "--no-end",
            "--duration",
            "300",
            "--no-parallel",
            "--workers",
            "1",
            "--no-recursive",
        ]
        top, app, _ = self._build(root, monkeypatch, argv)
        try:
            assert app.analysis_duration.get() == 300
            assert app.parallel_mode.get() is False
            assert app.max_workers.get() == 1
            assert app.recursive.get() is False
            assert self._saved_snapshot() == before
        finally:
            top.destroy()

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self, root, monkeypatch, tmp_path
    ) -> None:
        before = self._saved_snapshot()
        argv = [
            "Key_Detector.pyw",
            str(tmp_path),
            "0",
            "--dry",
            "--start",
            "--end",
            "--duration",
            "300",
            "--parallel",
            "--workers",
            "1",
            "--recursive",
        ]
        monkeypatch.setattr(
            KeyDetectorApp, "claim_folder_run", lambda self, *a, **k: True
        )
        monkeypatch.setattr(KeyDetectorApp, "_start_worker", lambda self, *a, **k: None)
        top, app, scheduled = self._build(root, monkeypatch, argv)
        try:
            assert app.start_processing in scheduled
            scheduled[-1]()
            assert app._analysis_seconds == 300
            assert app._parallel is True
            assert app._workers == 1
            assert app._recursive is True
            assert self._saved_snapshot() == before
        finally:
            top.destroy()


def test_module_exports_the_app_under_its_historical_name():
    """The launcher and the driver both import ``key_detector.KeyDetectorApp``."""
    import key_detector

    assert key_detector.KeyDetectorApp is KeyDetectorApp


@pytest.fixture
def real_app(root):
    """Factory building the real app on the live root, config/CLI stubbed.

    The shell parents the Help bar and the notebook on the shared root, so the
    fixture destroys exactly those two after each test.
    """
    baseline = set(root.winfo_children())

    def _make(parsed=None, last_directory="", saved=None) -> KeyDetectorApp:
        if parsed is None:
            parsed = _make_parsed(folder_path="")
        for saved_key, saved_value in (saved or {}).items():
            suite_config.save_value(saved_key, saved_value)
            suite_config._invalidate_cache()
        with patch("audio_suite_shared.suite_app.bootstrap_tool_app") as bootstrap:
            bootstrap.return_value = (MagicMock(), None)
            with patch("key_detector.app.suite_config") as config:
                config.load_last_directory.return_value = last_directory
                config.list_presets.return_value = []
                with patch("key_detector.app.parse_cli", return_value=parsed):
                    with patch(
                        "key_detector.app.was_launched_from_driver",
                        return_value=bool(parsed.folder_path),
                    ):
                        return KeyDetectorApp(root)

    yield _make

    for child in set(root.winfo_children()) - baseline:
        child.destroy()


@pytest.mark.gui
class TestRealConstruction:
    """The real window still builds on the shell, with its own panel."""

    def test_builds_all_three_tabs(self, real_app, root) -> None:
        app = real_app()
        assert [app.notebook.tab(i, "text") for i in range(3)] == list(app.tab_labels)

    def test_wires_the_widgets_the_run_path_uses(self, real_app, root) -> None:
        app = real_app()
        assert isinstance(app.start_btn, tk.Button)
        assert isinstance(app.progress, ttk.Progressbar)
        assert isinstance(app.file_listbox, tk.Listbox)
        assert isinstance(app.overall_status, tk.StringVar)
        assert isinstance(app.stats_label, tk.Label)
        assert isinstance(app.completion_label, tk.Label)
        assert isinstance(app.summary_label, tk.Label)
        assert app.controls_panel is not None

    def test_worker_slot_pool_starts_idle_and_full(self, real_app, root) -> None:
        app = real_app()
        workers = default_max_workers()
        assert [v.get() for v in app.slot_vars] == ["IDLE"] * workers
        assert sorted(app.slot_queue.queue) == list(range(workers))

    def test_the_duration_widget_starts_at_the_shared_value(self, real_app, root):
        app = real_app()
        assert app.analysis_duration.get() == DEFAULT_ANALYSIS_SECONDS

    def test_slot_updates_are_marshalled_to_the_main_thread(
        self, real_app, root
    ) -> None:
        """The worker pool must never touch a Tk variable off-thread."""
        app = real_app()
        app._safe_slot_vars[0].set("worker 0")
        root.update()
        assert app.slot_vars[0].get() == "worker 0"

    def test_last_used_directory_is_restored_on_a_standalone_launch(
        self, real_app, root
    ) -> None:
        app = real_app(last_directory="C:/last")
        assert app.folder_path.get() == "C:/last"

    def test_a_cli_folder_wins_over_the_saved_directory(self, real_app, root) -> None:
        app = real_app(
            parsed=_make_parsed(folder_path="C:/cli"),
            last_directory="C:/last",
        )
        assert app.folder_path.get() == "C:/cli"

    def test_saved_parallel_settings_are_reloaded(self, real_app, root) -> None:
        """The worker settings survive a restart via the shared config."""
        app = real_app(
            saved={
                "key_parallel_mode": True,
                "key_max_workers": "8",
                "key_duration": "120",
                "key_recursive": True,
            }
        )
        assert app.parallel_mode.get() is True
        assert app.max_workers.get() == 8
        assert app.analysis_duration.get() == 120
        assert app.recursive.get() is True


def test_no_widget_is_touched_from_the_worker_thread() -> None:
    """The three callbacks queue; the run writes no widget and no Tk variable.

    The port replaced ``root.after`` in every callback with a queue put, so a
    scan for a widget write in those bodies is what keeps it that way.
    """
    import inspect

    for name in ("_on_progress", "_on_complete", "_on_error"):
        source = inspect.getsource(getattr(KeyDetectorApp, name))
        assert "root.after" not in source, name
        assert ".config(" not in source, name
        assert ".set(" not in source, name


class TestRecursiveScope:
    """The scope switch is snapshotted, saved, mirrored and reported (REC-2)."""

    def test_the_scope_is_snapshotted_without_saving(self, tmp_path) -> None:
        app = _make_batch_app(tmp_path)
        app.recursive = MagicMock(**{"get.return_value": True})
        app._start_worker = MagicMock()
        saves: list[tuple[str, object]] = []
        with patch(
            "key_detector.app.suite_config.save_value",
            lambda key, value: saves.append((key, value)),
        ):
            app._start_run()

        assert app._recursive is True
        assert saves == []
        app._start_worker.assert_called_once()

    def test_the_report_header_states_the_scope(self, tmp_path) -> None:
        app = _make_batch_app(tmp_path)
        app._recursive = True
        app._write_run_report_standard = MagicMock()
        on_complete = _run_and_capture_completion(app)
        on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.0,
            log_entries=[],
        )

        header = app._write_run_report_standard.call_args.kwargs["header"]
        assert "Sub-folders: yes\n" in header

    def test_a_flat_run_says_so(self, tmp_path) -> None:
        app = _make_batch_app(tmp_path)
        app._recursive = False
        app._write_run_report_standard = MagicMock()
        on_complete = _run_and_capture_completion(app)
        on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.0,
            log_entries=[],
        )

        header = app._write_run_report_standard.call_args.kwargs["header"]
        assert "Sub-folders: no\n" in header

    def test_a_driver_launch_mirrors_the_scope(self) -> None:
        parsed = _make_parsed()
        parsed.recursive = True
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()

        app.recursive.set.assert_called_once_with(True)

    def test_a_standalone_launch_keeps_the_remembered_choice(self) -> None:
        parsed = _make_parsed(folder_path="")
        app = _make_cli_app()
        with patch("key_detector.app.parse_cli", return_value=parsed):
            app._apply_cli_args()

        app.recursive.set.assert_not_called()

    def test_a_preset_carries_the_scope(self) -> None:
        app = _make_cli_app()
        app.recursive.get.return_value = True
        assert app._collect_settings()["recursive"] is True
