"""
tests/test_app.py
Tests for app.py — TempoAnalyzerApp orchestration logic.

Run with:
    pytest tests/test_app.py -v

Coverage
--------
_on_complete
  * Writes log file with header, entries, and summary
  * Summary format includes total/analysed/skipped/errors/time
  * UI update scheduled via root.after
  * OSError during log write does not crash
  * auto_end schedules root.destroy
  * Records the tracks with no BPM tag as a run note (Changed in 1.2.0)

_collect_settings
  * Returns dict with tempo_scheme and run_mode

_apply_preset
  * Sets both variables from preset dict
  * Partial preset only sets provided keys

_on_scheme_change
  * Updates _active_markings from TEMPO_SCHEMES
  * Does not save directly; the preference write trace saves it
  * Refreshes reference table
  * Ignores unknown scheme names
Changed in 2.0.0: adds ``TestCompletionSeam``, which drives
``run_analysis`` into the bound handler and replaces the capture-only
payload case this module used to rely on (PLAN D117).

Changed in 2.9.0: the _open_folder tests patch the shared helper (A1).
Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2), so the completion
renders through the shell's results frame, the error handler is the shell's,
and the run's inputs are the snapshot ``start_processing`` takes on the main
thread.
Changed in 2.9.0: covers the shell's Auto End close - the marker it writes,
the status sentence it shows, and a checkbox-only launch (D60).
Changed in 3.0.0: the input-validation cases answer the folder claim.  A
stubbed worker never reaches the release, so a real claim would hold the
case's literal folder and refuse the next case in this process.

Changed in 3.2.0: the run's snapshotted scope, its save, the preset
restore and the driver mirror are asserted (REC-2).
Changed in 4.1.0: W3-9 seeds the scheme and scope from the shared store, saves
them on user edit after the CLI is applied, removes the run-start scope save,
and covers the isolated-config real-window lifecycle.
"""

from __future__ import annotations

import json
import re
import sys
import tkinter as tk
from pathlib import Path
from queue import Queue
from unittest.mock import MagicMock, patch

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared import suite_app
from audio_suite_shared.run_outcome import read_outcome
from tempo_analyzer.app import TempoAnalyzerApp
from tempo_analyzer.core.tempo_schemes import TEMPO_SCHEMES
from tempo_analyzer.utils.cli_args import TempoAnalyzerArgs


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    """Keep every ``suite_config`` save out of the developer's real file.

    A run that starts persists the last directory, and a user edit saves the
    shared preferences; both rewrite the whole shared document.  The real
    window lifecycle tests read and write this tmp path.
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


class TestOnComplete:
    """_on_complete() writes log files and schedules UI updates."""

    @staticmethod
    @pytest.fixture
    def app(tmp_path: Path) -> TempoAnalyzerApp:
        root = MagicMock()
        scheduled: list = []
        root.after.side_effect = lambda delay, fn, *a, **kw: scheduled.append((fn, a))

        app = object.__new__(TempoAnalyzerApp)
        app.root = root
        app._log_path = str(tmp_path / "tempo_log.txt")
        app._scheduled = scheduled
        app.progress = MagicMock()
        app.overall_status = MagicMock()
        app.time_label = MagicMock()
        app.summary_label = MagicMock()
        app.completion_label = MagicMock()
        app.notebook = MagicMock()
        app.start_btn = MagicMock()
        app.results_frame = MagicMock()
        app._run_mode = "Dry Run"
        app._run_path = str(tmp_path)
        app._run_recursive = False
        app.recursive = MagicMock(**{"get.return_value": False})
        app.auto_end = False
        app.auto_end_var = MagicMock(**{"get.return_value": False})
        return app

    def _run(self, app: TempoAnalyzerApp, **kwargs: object) -> None:
        defaults: dict[str, object] = {
            "header": ["TEMPO ANALYSIS REPORT\n", "Scheme: Italian\n"],
            "total": 0,
            "processed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_secs": 0.0,
            "log_entries": [],
        }
        defaults.update(kwargs)
        app._on_complete(**defaults)  # type: ignore[arg-type]
        # Drain the queue: the completion schedules the render, which in turn
        # schedules the shell's widget write.
        while app._scheduled:
            fn, args = app._scheduled.pop(0)
            fn(*args)

    def test_log_file_created(self, app: TempoAnalyzerApp) -> None:
        self._run(app, total=1, processed=1, log_entries=["line1\n"])
        assert Path(app._log_path).exists()

    def test_log_contains_header(self, app: TempoAnalyzerApp) -> None:
        self._run(app)
        content = Path(app._log_path).read_text(encoding="utf-8")
        assert "TEMPO ANALYSIS REPORT" in content
        assert "Scheme: Italian" in content

    def test_log_contains_entries(self, app: TempoAnalyzerApp) -> None:
        self._run(app, log_entries=["track_a.txt\n", "track_b.txt\n"])
        content = Path(app._log_path).read_text(encoding="utf-8")
        assert "track_a.txt" in content
        assert "track_b.txt" in content

    def test_summary_format(self, app: TempoAnalyzerApp) -> None:
        self._run(app, total=10, processed=8, skipped=1, errors=1, duration_secs=65.0)
        content = Path(app._log_path).read_text(encoding="utf-8")
        assert "Total files: 10" in content
        assert "Tagged/Analyzed: 6" in content
        assert "Skipped (no BPM): 1" in content
        assert "Errors: 1" in content
        assert "Time: 01:05" in content

    def test_summary_zero_duration(self, app: TempoAnalyzerApp) -> None:
        self._run(app, total=1, processed=1, skipped=0, errors=0, duration_secs=0.0)
        content = Path(app._log_path).read_text(encoding="utf-8")
        assert "Time: 00:00" in content

    def test_schedules_ui_update(self, app: TempoAnalyzerApp) -> None:
        self._run(app, total=3, processed=3, skipped=0, errors=0, duration_secs=10.0)
        app.time_label.config.assert_called()
        app.summary_label.config.assert_called()
        app.completion_label.config.assert_called()
        app.notebook.select.assert_called_with(app.results_frame)
        app.start_btn.config.assert_called_with(state="normal")

    def test_oserror_during_log_write_does_not_crash(
        self, app: TempoAnalyzerApp
    ) -> None:
        with patch("builtins.open", side_effect=OSError(13, "denied")):
            self._run(app, total=1, processed=1)

    def test_auto_end_schedules_root_destroy(self, app: TempoAnalyzerApp) -> None:
        app.auto_end = True
        app._scheduled.clear()
        self._run(app, total=1, processed=1)
        destroy_calls = [
            c
            for c in app.root.after.call_args_list
            if len(c[0]) >= 2 and c[0][1] == app.root.destroy
        ]
        assert len(destroy_calls) == 1

    def test_auto_end_checkbox_alone_schedules_root_destroy(
        self, app: TempoAnalyzerApp
    ) -> None:
        """A standalone launch arms Auto End from the Setup checkbox (D60)."""
        app.auto_end = False
        app.auto_end_var = MagicMock(**{"get.return_value": True})
        app._scheduled.clear()
        self._run(app, total=1, processed=1)
        destroy_calls = [
            c
            for c in app.root.after.call_args_list
            if len(c[0]) >= 2 and c[0][1] == app.root.destroy
        ]
        assert len(destroy_calls) == 1

    def test_ui_label_dry_run(self, app: TempoAnalyzerApp) -> None:
        app._run_mode = "Dry Run"
        self._run(app, total=1, processed=1)
        app.completion_label.config.assert_called_with(text="Analysis Complete!")

    def test_ui_label_live_update(self, app: TempoAnalyzerApp) -> None:
        app._run_mode = "Live Update"
        self._run(app, total=1, processed=1)
        app.completion_label.config.assert_called_with(text="Tempo Tagging Complete!")


class TestCollectSettings:
    """_collect_settings() reads Tk variable values into a dict."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        app = object.__new__(TempoAnalyzerApp)
        app.tempo_scheme = MagicMock()
        app.tempo_scheme.get.return_value = "Italian"
        app.run_mode = MagicMock()
        app.run_mode.get.return_value = "Dry Run"
        app.recursive = MagicMock(**{"get.return_value": False})
        return app

    def test_returns_all_settings(self, app: TempoAnalyzerApp) -> None:
        settings = app._collect_settings()
        assert settings == {
            "tempo_scheme": "Italian",
            "run_mode": "Dry Run",
            "recursive": False,
        }

    def test_reflects_english_scheme(self, app: TempoAnalyzerApp) -> None:
        app.tempo_scheme.get.return_value = "English"
        settings = app._collect_settings()
        assert settings["tempo_scheme"] == "English"

    def test_reflects_live_mode(self, app: TempoAnalyzerApp) -> None:
        app.run_mode.get.return_value = "Live Update"
        settings = app._collect_settings()
        assert settings["run_mode"] == "Live Update"


class TestApplyPreset:
    """_apply_preset() writes preset values back to Tk variables."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        app = object.__new__(TempoAnalyzerApp)
        app.tempo_scheme = MagicMock()
        app.run_mode = MagicMock()
        app.recursive = MagicMock()
        return app

    def test_sets_both(self, app: TempoAnalyzerApp) -> None:
        app._apply_preset(
            {
                "tempo_scheme": "English",
                "run_mode": "Live Update",
            }
        )
        app.tempo_scheme.set.assert_called_once_with("English")
        app.run_mode.set.assert_called_once_with("Live Update")

    def test_partial_preset_only_sets_provided(self, app: TempoAnalyzerApp) -> None:
        app._apply_preset({"run_mode": "Dry Run"})
        app.tempo_scheme.set.assert_not_called()
        app.run_mode.set.assert_called_once_with("Dry Run")

    def test_empty_preset_does_nothing(self, app: TempoAnalyzerApp) -> None:
        app._apply_preset({})
        app.tempo_scheme.set.assert_not_called()
        app.run_mode.set.assert_not_called()

        app._apply_preset({"run_mode": "Dry Run"})

        app.run_mode.set.assert_called_once_with("Dry Run")


class TestOnSchemeChange:
    """_on_scheme_change() updates markings and refreshes the reference."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        root = MagicMock()
        app = object.__new__(TempoAnalyzerApp)
        app.root = root
        app.tempo_scheme = MagicMock()
        app.tempo_scheme.get.return_value = "English"
        app._active_markings = TEMPO_SCHEMES["Italian"]
        app._update_reference = MagicMock()
        return app

    def test_updates_active_markings(self, app: TempoAnalyzerApp) -> None:
        with patch("tempo_analyzer.app.suite_config"):
            app._on_scheme_change()
        assert app._active_markings == TEMPO_SCHEMES["English"]

    def test_does_not_save_the_preference_directly(self, app: TempoAnalyzerApp) -> None:
        with patch("tempo_analyzer.app.suite_config") as mock_cfg:
            app._on_scheme_change()
        mock_cfg.save_value.assert_not_called()

    def test_refreshes_reference_table(self, app: TempoAnalyzerApp) -> None:
        with patch("tempo_analyzer.app.suite_config"):
            app._on_scheme_change()
        app._update_reference.assert_called_once_with(TEMPO_SCHEMES["English"])

    def test_ignores_unknown_scheme(self, app: TempoAnalyzerApp) -> None:
        app.tempo_scheme.get.return_value = "Nonexistent"
        original = app._active_markings
        with patch("tempo_analyzer.app.suite_config") as mock_cfg:
            app._on_scheme_change()
        assert app._active_markings is original
        mock_cfg.save_value.assert_not_called()
        app._update_reference.assert_not_called()

    def test_scheme_change_to_dance(self, app: TempoAnalyzerApp) -> None:
        app.tempo_scheme.get.return_value = "Dance"
        with patch("tempo_analyzer.app.suite_config"):
            app._on_scheme_change()
        assert app._active_markings == TEMPO_SCHEMES["Dance"]
        app._update_reference.assert_called_once_with(TEMPO_SCHEMES["Dance"])


# ---------------------------------------------------------------------------
# _apply_cli_args — driver mirroring before the early return
# ---------------------------------------------------------------------------


def _make_cli_app(parsed) -> TempoAnalyzerApp:
    """Shell app with MagicMock Tk vars for CLI-mirroring tests."""
    root = MagicMock()
    scheduled: list = []
    root.after.side_effect = lambda delay, fn, *a, **kw: scheduled.append((fn, a))
    app = object.__new__(TempoAnalyzerApp)
    app.root = root
    app._scheduled = scheduled
    app.folder_path = MagicMock()
    app.run_mode = MagicMock()
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.tempo_scheme = MagicMock()
    app.recursive = MagicMock()
    app.start_processing = MagicMock()
    return app


def _parsed(**overrides: object) -> TempoAnalyzerArgs:
    """Return a parsed handshake record with only the requested overrides."""
    defaults: dict[str, object] = {
        "folder_path": "C:/music",
        "live_mode": False,
        "auto_start": False,
        "auto_end": False,
        "clear_logs": False,
        "parallel_run": False,
        "scheme": None,
        "recursive": False,
        "mode_given": True,
    }
    defaults.update(overrides)
    return TempoAnalyzerArgs(**defaults)  # type: ignore[arg-type]


class TestApplyCliArgsDriven:
    """Driver launch: run controls mirrored and given settings applied."""

    def test_mirrors_run_controls_when_a_folder_is_given(self):
        parsed = _parsed(
            live_mode=True,
            auto_start=True,
            auto_end=True,
            clear_logs=True,
            parallel_run=True,
        )
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.folder_path.set.assert_called_once_with("C:/music")
        app.run_mode.set.assert_called_once_with("Live Update")
        app.auto_start_var.set.assert_called_once_with(True)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)
        assert app.auto_end is True

    def test_auto_start_schedules_processing(self):
        parsed = _parsed(auto_start=True, auto_end=True)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        fn, args = app._scheduled[-1]
        assert fn == app.start_processing
        assert args == ()

    def test_scheme_applied_when_given(self):
        parsed = _parsed(scheme="English", scheme_given=True)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.tempo_scheme.set.assert_called_once_with("English")

    def test_scheme_not_given_keeps_the_saved_value(self):
        parsed = _parsed(scheme=None, scheme_given=False)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.tempo_scheme.set.assert_not_called()

    def test_scope_applied_when_given(self):
        parsed = _parsed(recursive=True, recursive_given=True)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.recursive.set.assert_called_once_with(True)

    def test_scope_not_given_keeps_the_saved_value(self):
        parsed = _parsed(recursive=False, recursive_given=False)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.recursive.set.assert_not_called()

    def test_mode_not_given_keeps_the_window_default(self):
        parsed = _parsed(live_mode=True, mode_given=False)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_not_called()


class TestApplyCliArgsStandalone:
    """Standalone launch: no folder arg leaves everything untouched."""

    def test_no_folder_path_returns_before_mirroring(self):
        parsed = _parsed(folder_path="", live_mode=True, mode_given=True)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
            app.run_mode.set.assert_not_called()
            app.clear_logs_var.set.assert_not_called()
            parsed.folder_path = "C:/music"
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Live Update")

    def test_dry_run_mode_string(self):
        parsed = _parsed(live_mode=False, mode_given=True)
        app = _make_cli_app(parsed)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()
        app.run_mode.set.assert_called_once_with("Dry Run")


# ---------------------------------------------------------------------------
# Preset CRUD
# ---------------------------------------------------------------------------


class TestPresetCRUD:
    """The shell preset trio, driven through this window."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        app = object.__new__(TempoAnalyzerApp)
        app.tempo_scheme = MagicMock()
        app.run_mode = MagicMock()
        app._preset_combo = MagicMock()
        app._refresh_preset_list = MagicMock()
        app.recursive = MagicMock(**{"get.return_value": False})
        return app

    def test_on_preset_selected_applies_settings(self, app: TempoAnalyzerApp) -> None:
        preset = {"tempo_scheme": "English", "run_mode": "Live Update"}
        with patch("audio_suite_shared.suite_app.suite_config") as mock_cfg:
            mock_cfg.load_preset.return_value = preset
            app.use_preset("my_preset")
        app.tempo_scheme.set.assert_called_once_with("English")
        app.run_mode.set.assert_called_once_with("Live Update")

    def test_on_preset_selected_empty_preset_does_nothing(
        self, app: TempoAnalyzerApp
    ) -> None:
        with patch("audio_suite_shared.suite_app.suite_config") as mock_cfg:
            mock_cfg.load_preset.return_value = {}
            app.use_preset("empty_preset")
        mock_cfg.load_preset.assert_called_once_with("tempo_analyzer", "empty_preset")
        app.tempo_scheme.set.assert_not_called()
        app.run_mode.set.assert_not_called()

    def test_on_preset_selected_none_does_nothing(self, app: TempoAnalyzerApp) -> None:
        with patch("audio_suite_shared.suite_app.suite_config") as mock_cfg:
            mock_cfg.load_preset.return_value = None
            app.use_preset("missing")
        mock_cfg.load_preset.assert_called_once_with("tempo_analyzer", "missing")
        app.tempo_scheme.set.assert_not_called()

    def test_save_current_as_preset_calls_suite_config(
        self, app: TempoAnalyzerApp
    ) -> None:
        app.tempo_scheme.get.return_value = "Italian"
        app.run_mode.get.return_value = "Dry Run"
        with patch("audio_suite_shared.suite_app.suite_config") as mock_cfg:
            mock_cfg.list_presets.return_value = ["old", "new_preset"]
            app.store_preset("new_preset")
        mock_cfg.save_preset.assert_called_once_with(
            "tempo_analyzer",
            "new_preset",
            {"tempo_scheme": "Italian", "run_mode": "Dry Run", "recursive": False},
        )
        mock_cfg.list_presets.assert_called_once_with("tempo_analyzer")
        app._refresh_preset_list.assert_called_once_with(["old", "new_preset"])

    def test_delete_preset_calls_suite_config(self, app: TempoAnalyzerApp) -> None:
        with patch("audio_suite_shared.suite_app.suite_config") as mock_cfg:
            mock_cfg.list_presets.return_value = ["remaining"]
            app.remove_preset("to_delete")
        mock_cfg.delete_preset.assert_called_once_with("tempo_analyzer", "to_delete")
        mock_cfg.list_presets.assert_called_once_with("tempo_analyzer")
        app._refresh_preset_list.assert_called_once_with(["remaining"])


# ---------------------------------------------------------------------------
# _open_folder
# ---------------------------------------------------------------------------


class TestOpenFolder:
    """_open_folder() opens the folder if it exists, else shows info dialog."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        app = object.__new__(TempoAnalyzerApp)
        app.folder_path = MagicMock()
        return app

    def test_opens_existing_folder(self, app: TempoAnalyzerApp) -> None:
        app.folder_path.get.return_value = "/music"
        with (
            patch("audio_suite_shared.ui_helpers.os.path.exists", return_value=True),
            patch("audio_suite_shared.ui_helpers.platform_utils") as mock_pu,
            patch("audio_suite_shared.ui_helpers.messagebox") as mock_mb,
        ):
            app._open_folder()
        mock_pu.open_path.assert_called_once_with("/music")
        mock_mb.showinfo.assert_not_called()

    def test_shows_info_when_folder_empty(self, app: TempoAnalyzerApp) -> None:
        app.folder_path.get.return_value = ""
        with (
            patch("audio_suite_shared.ui_helpers.os.path.exists", return_value=False),
            patch("audio_suite_shared.ui_helpers.platform_utils") as mock_pu,
            patch("audio_suite_shared.ui_helpers.messagebox") as mock_mb,
        ):
            app._open_folder()
        mock_pu.open_path.assert_not_called()
        mock_mb.showinfo.assert_called_once_with(
            "Folder", "Source folder not available."
        )

    def test_shows_info_when_folder_does_not_exist(self, app: TempoAnalyzerApp) -> None:
        app.folder_path.get.return_value = "/no/such/path"
        with (
            patch("audio_suite_shared.ui_helpers.os.path.exists", return_value=False),
            patch("audio_suite_shared.ui_helpers.platform_utils") as mock_pu,
            patch("audio_suite_shared.ui_helpers.messagebox") as mock_mb,
        ):
            app._open_folder()
        mock_pu.open_path.assert_not_called()
        mock_mb.showinfo.assert_called_once()


# ---------------------------------------------------------------------------
# start_processing validation
# ---------------------------------------------------------------------------


def _make_processing_app() -> TempoAnalyzerApp:
    """Build a minimal app for start_processing tests."""
    root = MagicMock()
    app = object.__new__(TempoAnalyzerApp)
    app.root = root
    app.folder_path = MagicMock()
    app.start_btn = MagicMock()
    app.file_listbox = MagicMock()
    app.notebook = MagicMock()
    app.overall_status = MagicMock()
    app.progress = MagicMock()
    app.processing_frame = MagicMock()
    app.run_mode = MagicMock()
    app.run_mode.get.return_value = "Dry Run"
    app.tempo_scheme = MagicMock()
    app.tempo_scheme.get.return_value = "Italian"
    app._active_markings = TEMPO_SCHEMES["Italian"]
    app.recursive = MagicMock(**{"get.return_value": False})
    return app


class TestStartProcessingValidation:
    """start_processing() validates folder before launching thread."""

    @pytest.fixture(autouse=True)
    def _answer_the_folder_claim(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """These cases validate input; the folder lock is another suite's subject.

        The worker is stubbed here, so nothing would reach the release that
        gives a claimed folder back: the real claim would hold ``/music`` for
        the rest of this process and refuse the next case in this class.
        """
        monkeypatch.setattr(
            suite_app.SuiteApp, "claim_folder_run", MagicMock(return_value=True)
        )

    def test_empty_folder_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "   "
        with patch("tempo_analyzer.app.messagebox") as mock_mb:
            app.start_processing()
        mock_mb.showerror.assert_called_once_with(
            "No Directory Selected",
            "Please select a music directory containing audio files.",
        )
        app.start_btn.config.assert_not_called()

    def test_nonexistent_folder_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/no/such/dir"
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=False),
            patch("tempo_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "does not exist" in mock_mb.showerror.call_args[0][1]

    def test_not_a_directory_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/some/file.mp3"
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=False),
            patch("tempo_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "not a valid directory" in mock_mb.showerror.call_args[0][1]

    def test_no_audio_files_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/empty/dir"
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["readme.txt"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=False),
            patch("tempo_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "No supported audio files" in mock_mb.showerror.call_args[0][1]

    def test_success_disables_btn_clears_listbox_switches_tab_spawns_thread(
        self,
    ) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["song.mp3"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=True),
            patch("tempo_analyzer.app.threading.Thread") as mock_thread,
            patch("tempo_analyzer.app.suite_config.save_value"),
        ):
            app.start_processing()
        app.start_btn.config.assert_called_once_with(state="disabled")
        app.file_listbox.delete.assert_called_once_with(0, "end")
        app.notebook.select.assert_called_once_with(app.processing_frame)
        app.overall_status.set.assert_called_once_with("Analyzing tempo markings...")
        mock_thread.assert_called_once()
        thread_kwargs = mock_thread.call_args
        assert thread_kwargs[1]["daemon"] is True

    def test_success_snapshots_the_run_inputs(self) -> None:
        """The worker must never call .get() on a Tk variable."""
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        app.run_mode.get.return_value = "Live Update"
        app.tempo_scheme.get.return_value = "English"
        app._active_markings = TEMPO_SCHEMES["English"]
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["song.mp3"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=True),
            patch("tempo_analyzer.app.threading.Thread"),
            patch("tempo_analyzer.app.suite_config.save_value"),
        ):
            app.start_processing()
        assert app._run_path == "/music"
        assert app._run_mode == "Live Update"
        assert app._run_scheme == "English"
        assert app._run_markings == TEMPO_SCHEMES["English"]

    def test_success_starts_thread_with_target_run(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["a.flac", "b.ogg"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=True),
            patch("tempo_analyzer.app.threading.Thread") as mock_thread,
            patch("tempo_analyzer.app.suite_config.save_value"),
        ):
            app.start_processing()
        thread_call = mock_thread.call_args
        assert thread_call[1]["target"] == app._run

    def test_exception_during_processing_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        app.file_listbox.delete.side_effect = RuntimeError("boom")
        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["song.mp3"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=True),
            patch("tempo_analyzer.app.messagebox") as mock_mb,
            patch("tempo_analyzer.app.map_to_audio_error") as mock_map,
            patch("tempo_analyzer.app.user_message_for", return_value="boom"),
            patch("tempo_analyzer.app.logger"),
        ):
            mock_map.return_value = RuntimeError("boom")
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "Processing Error" in mock_mb.showerror.call_args[0][0]


# ---------------------------------------------------------------------------
# _on_error / _show_error
# ---------------------------------------------------------------------------


class TestErrorCallbacks:
    """The shell's error handler is the one this window inherits."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        app = object.__new__(TempoAnalyzerApp)
        app.start_btn = MagicMock()
        return app

    def test_on_error_shows_error_and_reenables_button(
        self, app: TempoAnalyzerApp
    ) -> None:
        with patch("audio_suite_shared.suite_app.messagebox") as mock_mb:
            app._on_error("something broke")
        mock_mb.showerror.assert_called_once_with("Error", "something broke")
        app.start_btn.config.assert_called_once_with(state="normal")


# ---------------------------------------------------------------------------
# _on_progress / _update_progress_ui
# ---------------------------------------------------------------------------


class TestProgressCallbacks:
    """_on_progress schedules UI update; _update_progress_ui modifies widgets."""

    @staticmethod
    @pytest.fixture
    def app() -> TempoAnalyzerApp:
        root = MagicMock()
        scheduled: list = []
        root.after.side_effect = lambda delay, fn, *a, **kw: scheduled.append((fn, a))
        app = object.__new__(TempoAnalyzerApp)
        app.root = root
        app._scheduled = scheduled
        app.progress = MagicMock()
        app.stats_label = MagicMock()
        app.file_listbox = MagicMock()
        return app

    def test_on_progress_schedules_update(self, app: TempoAnalyzerApp) -> None:
        app._on_progress(3, 10, 1, 0, "song.mp3 — 120 BPM")
        assert len(app._scheduled) == 1
        fn, args = app._scheduled[0]
        assert fn == app._update_progress_ui
        assert args == (3, 10, 1, 0, "song.mp3 — 120 BPM")

    def test_update_progress_ui_sets_bar_maximum(self, app: TempoAnalyzerApp) -> None:
        app._update_progress_ui(5, 20, 0, 0, "track.flac")
        assert app.progress.__setitem__.call_args_list[0] == (("maximum", 20),)

    def test_update_progress_ui_sets_bar_value(self, app: TempoAnalyzerApp) -> None:
        app._update_progress_ui(5, 20, 0, 0, "track.flac")
        assert app.progress.__setitem__.call_args_list[1] == (("value", 5),)

    def test_update_progress_ui_updates_stats_label(
        self, app: TempoAnalyzerApp
    ) -> None:
        app._update_progress_ui(7, 10, 2, 1, "song.ogg")
        app.stats_label.config.assert_called_once_with(
            text="Processed: 7 | Skipped: 2 | Errors: 1"
        )

    def test_update_progress_ui_inserts_into_listbox(
        self, app: TempoAnalyzerApp
    ) -> None:
        app._update_progress_ui(1, 1, 0, 0, "done.mp3")
        app.file_listbox.insert.assert_called_once_with("end", "done.mp3")
        app.file_listbox.see.assert_called_once_with("end")


# ---------------------------------------------------------------------------
# Run note: the batch report's Tempo step says how many tracks had nothing to
# derive a marking from, instead of leaving that only in the tool's own log.
# ---------------------------------------------------------------------------


def _make_run_note_app(log_path: Path) -> TempoAnalyzerApp:
    """Shell with only what the completion path touches."""
    app = object.__new__(TempoAnalyzerApp)
    app.root = MagicMock()
    app._log_path = str(log_path)
    app.auto_end = False
    return app


def _complete(
    app: TempoAnalyzerApp, *, total: int, skipped: int = 0, errors: int = 0
) -> None:
    """Drive the completion callback the analysis actually hands over."""
    app._on_complete(
        header=["TEMPO ANALYSIS REPORT\n"],
        total=total,
        processed=total,
        skipped=skipped,
        errors=errors,
        duration_secs=1.0,
        log_entries=["line\n"],
    )


class TestRunNote:
    """``_on_complete`` records the tracks with no BPM tag."""

    def test_tracks_without_a_bpm_tag_are_reported(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = _make_run_note_app(tmp_path / "tempo_log.txt")

        _complete(app, total=40, skipped=12)

        assert (
            read_outcome("tempo")
            == "12 of 40 tracks had no BPM tag to derive a tempo from"
        )

    def test_errors_are_reported_alongside_the_skips(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = _make_run_note_app(tmp_path / "tempo_log.txt")

        _complete(app, total=40, skipped=12, errors=2)

        assert read_outcome("tempo") == (
            "12 of 40 tracks had no BPM tag to derive a tempo from; "
            "2 of 40 tracks could not be analyzed"
        )

    def test_a_clean_run_reports_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = _make_run_note_app(tmp_path / "tempo_log.txt")

        _complete(app, total=40)

        assert read_outcome("tempo") == ""

    def test_a_later_clean_run_clears_an_earlier_note(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = _make_run_note_app(tmp_path / "tempo_log.txt")
        _complete(app, total=40, skipped=1)
        assert (
            read_outcome("tempo")
            == "1 of 40 tracks had no BPM tag to derive a tempo from"
        )

        _complete(app, total=40)

        assert read_outcome("tempo") == ""

    def test_the_note_lands_under_the_manifest_id(self, tmp_path, monkeypatch):
        """The window key is not the key the driver reads back."""
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = _make_run_note_app(tmp_path / "tempo_log.txt")

        _complete(app, total=4, skipped=1)

        assert (
            read_outcome("tempo")
            == "1 of 4 tracks had no BPM tag to derive a tempo from"
        )
        assert read_outcome("tempo_analyzer") == ""


# ---------------------------------------------------------------------------
# Completion seam: the processor payload must reach the handler app.py binds
# and land in the report the run writes.
# ---------------------------------------------------------------------------

_HEADER = ["TEMPO ANALYSIS REPORT\n"]


class TestCompletionSeam:
    """``run_analysis`` publishes into the handler ``_run`` actually binds."""

    @staticmethod
    def _wire(app: TempoAnalyzerApp):
        """Return the completion callable ``_run`` hands to the processor."""
        return lambda **kw: app._on_complete(header=_HEADER, **kw)

    @staticmethod
    def _fake_process_single_file(**kwargs):
        """Stand in for the per-file analyser, reporting one of three outcomes."""
        outcomes = {
            "a.wav": {"n_skipped": 0, "n_errors": 0},
            "b.wav": {"n_skipped": 1, "n_errors": 0},
            "c.wav": {"n_skipped": 0, "n_errors": 1},
        }
        progress = kwargs["on_progress"]
        outcome = outcomes[kwargs["name"]]
        progress(
            n_skipped=outcome["n_skipped"],
            n_errors=outcome["n_errors"],
            display_text=kwargs["name"],
            log_text=f"{kwargs['name']}\n",
        )

    def _run(self, app: TempoAnalyzerApp, tmp_path: Path) -> None:
        """Drive the real entry point through the wiring ``_run`` builds."""
        from tempo_analyzer.core import file_processor

        for name in ("a.wav", "b.wav", "c.wav"):
            (tmp_path / name).write_bytes(b"")

        slot_queue: Queue = Queue()
        slot_queue.put(0)
        with patch.object(
            file_processor,
            "process_single_file",
            side_effect=self._fake_process_single_file,
        ):
            file_processor.run_analysis(
                dir_path=str(tmp_path),
                is_dry_run=True,
                markings=TEMPO_SCHEMES["Italian"],
                scheme_name="Italian",
                slot_vars=[MagicMock()],
                slot_queue=slot_queue,
                on_progress=MagicMock(),
                on_complete=self._wire(app),
                on_error=MagicMock(),
            )

    def test_the_real_payload_is_written(self, tmp_path: Path) -> None:
        """Every published count reaches the report the handler writes."""
        app = _make_run_note_app(tmp_path / "tempo_log.txt")

        self._run(app, tmp_path)

        report = (tmp_path / "tempo_log.txt").read_text(encoding="utf-8")
        assert "Total files: 3" in report
        assert "Tagged/Analyzed: 1" in report
        assert "Skipped (no BPM): 1" in report
        assert "Errors: 1" in report
        assert re.search(r"Time: \d{2}:\d{2}\n", report)

    @pytest.mark.parametrize(
        "field",
        ["total", "processed", "skipped", "errors", "duration_secs", "log_entries"],
    )
    def test_a_missing_field_raises_and_writes_no_report(
        self, tmp_path: Path, field: str
    ) -> None:
        """A dropped field names itself and leaves no artefact behind."""
        log_path = tmp_path / "tempo_log.txt"
        app = _make_run_note_app(log_path)
        payload = {
            "total": 3,
            "processed": 3,
            "skipped": 1,
            "errors": 1,
            "duration_secs": 1.0,
            "log_entries": ["line\n"],
        }
        payload.pop(field)

        with pytest.raises(TypeError) as caught:
            self._wire(app)(**payload)

        assert field in str(caught.value)
        assert not log_path.exists()


class TestRecursiveScope:
    """The scope switch is snapshotted, mirrored and reported (REC-2)."""

    def test_the_run_forwards_the_snapshotted_scope(self, tmp_path) -> None:
        app = object.__new__(TempoAnalyzerApp)
        app._run_path = str(tmp_path)
        app._run_mode = "Dry Run"
        app._run_scheme = "Italian"
        app._run_markings = TEMPO_SCHEMES["Italian"]
        app._run_recursive = True
        app._safe_slot_vars = [MagicMock()]
        app.slot_queue = MagicMock()
        app._on_progress = MagicMock()
        app._on_error = MagicMock()
        app._on_complete = MagicMock()
        app._log_path = str(tmp_path / "tempo_dry_run_log.txt")
        with (
            patch("tempo_analyzer.app.active_batch"),
            patch("tempo_analyzer.core.file_processor.run_analysis") as mock_run,
        ):
            app._run()

        assert mock_run.call_args.kwargs["recursive"] is True

    def test_start_processing_snapshots_without_saving_the_scope(
        self, tmp_path
    ) -> None:
        app = object.__new__(TempoAnalyzerApp)
        app.folder_path = MagicMock(**{"get.return_value": str(tmp_path)})
        app.run_mode = MagicMock(**{"get.return_value": "Dry Run"})
        app.tempo_scheme = MagicMock(**{"get.return_value": "Italian"})
        app._active_markings = TEMPO_SCHEMES["Italian"]
        app.recursive = MagicMock(**{"get.return_value": True})
        app.start_btn = MagicMock()
        app.file_listbox = MagicMock()
        app.progress = MagicMock()
        app.notebook = MagicMock()
        app.processing_frame = MagicMock()
        app.overall_status = MagicMock()
        app.claim_folder_run = MagicMock(return_value=True)

        with (
            patch("tempo_analyzer.app.os.path.exists", return_value=True),
            patch("tempo_analyzer.app.os.path.isdir", return_value=True),
            patch("tempo_analyzer.app.os.listdir", return_value=["song.mp3"]),
            patch("tempo_analyzer.app.is_supported_format", return_value=True),
            patch("tempo_analyzer.app.threading.Thread"),
            patch("tempo_analyzer.app.suite_config.save_value") as mock_save,
        ):
            app.start_processing()

        assert app._run_recursive is True
        mock_save.assert_not_called()

    def test_a_preset_restores_the_scope(self) -> None:
        app = object.__new__(TempoAnalyzerApp)
        app.tempo_scheme = MagicMock()
        app.run_mode = MagicMock()
        app.recursive = MagicMock()
        app._apply_preset({"recursive": True})
        app.recursive.set.assert_called_once_with(True)

    def test_a_driver_launch_mirrors_the_scope(self) -> None:
        app = _make_cli_app(_parsed(recursive=True, recursive_given=True))
        parsed = _parsed(recursive=True, recursive_given=True)
        with patch("tempo_analyzer.utils.cli_args.parse", return_value=parsed):
            app._apply_cli_args()

        app.recursive.set.assert_called_once_with(True)


@pytest.mark.gui
class TestSharedPreferencesAndRunOnlyOverrides:
    """W3-9: edits save, and CLI overrides never rewrite the saved store."""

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
                "tempo_analyzer.app.suite_config.load_last_directory",
                return_value="",
            ),
        ):
            try:
                app = TempoAnalyzerApp(top)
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
        for key in ("tempo_analyzer_window", "last_directory"):
            data.pop(key, None)
        return data

    def test_fresh_window_opens_on_the_saved_defaults(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app, top, _ = self._build(root, monkeypatch, ["tempo_analyzer"])
        try:
            assert app.tempo_scheme.get() == "Italian"
            assert app.recursive.get() is False
        finally:
            self._close_window(top)

    def test_standalone_launch_restores_saved_values_without_saving(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tempo_analyzer.utils import config as prefs

        prefs.save_scheme("English")
        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(root, monkeypatch, ["Tempo_Analyzer.pyw"])
        try:
            assert app.tempo_scheme.get() == "English"
            assert app.recursive.get() is True
            assert app._active_markings == TEMPO_SCHEMES["English"]
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_user_edits_save_both_settings_for_the_card(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from tempo_analyzer.utils import config as prefs

        app, top, _ = self._build(root, monkeypatch, ["tempo_analyzer"])
        try:
            app.tempo_scheme.set("English")
            app.recursive.set(True)

            assert prefs.load_scheme() == "English"
            assert prefs.load_recursive() is True
            data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
            assert data["tempo_scheme"] == "English"
            assert data["tempo_recursive"] is True

            card = AppState(master=top)
            assert card.tempo_scheme.get() == "English"
            assert card.tempo_recursive.get() is True
        finally:
            self._close_window(top)

    def test_folder_only_launch_keeps_saved_settings(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tempo_analyzer.utils import config as prefs

        prefs.save_scheme("English")
        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Tempo_Analyzer.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--no-start",
                "--no-end",
            ],
        )
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.tempo_scheme.get() == "English"
            assert app.recursive.get() is True
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tempo_analyzer.utils import config as prefs

        prefs.save_scheme("Dance")
        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Tempo_Analyzer.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--no-start",
                "--no-end",
                "--scheme",
                "English",
                "--no-recursive",
            ],
        )
        try:
            assert app.tempo_scheme.get() == "English"
            assert app._active_markings == TEMPO_SCHEMES["English"]
            assert app.recursive.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tempo_analyzer.utils import config as prefs

        (tmp_path / "track.mp3").touch()
        prefs.save_scheme("Dance")
        prefs.save_recursive(True)
        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, scheduled = self._build(
            root,
            monkeypatch,
            [
                "Tempo_Analyzer.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--start",
                "--no-end",
                "--scheme",
                "English",
                "--no-recursive",
            ],
        )
        try:
            assert app.start_processing in scheduled
            with (
                patch.object(app, "claim_folder_run", return_value=True),
                patch("tempo_analyzer.app.threading.Thread"),
            ):
                scheduled[-1]()

            assert app._run_scheme == "English"
            assert app._run_recursive is False
            assert app._run_mode == "Dry Run"
            assert app.tempo_scheme.get() == "English"
            assert app.recursive.get() is False
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)
