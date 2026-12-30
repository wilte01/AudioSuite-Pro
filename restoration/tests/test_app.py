# Changed in 3.2.0: the recursive scope's snapshot and report line (REC-2).
"""Tests for the Restoration window.

The window is a ``SuiteApp``, so what is checked here is what is this tool's
own: the validation a run must pass, the driver's pre-fill routes, the preset
round trip, the queue-only callbacks, and -- ``TestCompletionSeam`` -- the real
declip batch driven into the completion handler, asserting the report it writes
and the summary it renders.  The shell's own contract (tabs, title, report
pointer, worker hand-off) is ``tests/test_suite_app_contract.py``.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.
Changed in 2.9.0: the window adopts ``SuiteApp`` (C1 stage 2, D34); the seam is
the bound ``_finish_run`` rather than a local closure, and the report it writes
is read back from disk instead of inferred from a mocked writer.
Changed in 3.0.0: the mode-aware validation, the driver's de-crackle options,
the preset round trip and the completion label (F-M4 order #6).
Changed in 3.6.0: stage-list editing, chain presets and diagnosis confirmation
(WP-3).
Changed in 4.1.0: W4-1 locks the shared preferences, run-only CLI overrides
and real-window/card lifecycle.
"""

from __future__ import annotations

import json
import sys
import threading
import tkinter as tk
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from queue import SimpleQueue
from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from restoration.core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from restoration.core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from restoration.core.dereverb import DEFAULT_RT60_S
from restoration.core.file_processor import run_declipping
from restoration.core.wow_flutter import DEFAULT_DRIFT_CENTS
from restoration.ui.app import DRY_RUN, LIVE_UPDATE, RUN_REPORT_DRY_RUN, RestorationApp

from .conftest import sine, to_segment


def shell(mode: str = DRY_RUN) -> RestorationApp:
    """Return a window object without building any widgets.

    Args:
        mode: The value the Mode combobox holds.

    Returns:
        The shell, ready for a handler call.
    """
    app = object.__new__(RestorationApp)
    app.root = MagicMock()
    app.run_mode = MagicMock()
    app.run_mode.get.return_value = mode
    app.threshold = MagicMock()
    app.threshold.get.return_value = DEFAULT_THRESHOLD
    app.max_run = MagicMock()
    app.max_run.get.return_value = DEFAULT_MAX_RUN_MS
    app.mode_var = MagicMock()
    app.mode_var.get.return_value = "declip"
    app.crackle_ratio = MagicMock()
    app.crackle_ratio.get.return_value = DEFAULT_RATIO
    app.crackle_max = MagicMock()
    app.crackle_max.get.return_value = DEFAULT_MAX_WIDTH_MS
    app.wow_drift = MagicMock()
    app.wow_drift.get.return_value = DEFAULT_DRIFT_CENTS
    app.dereverb_rt60 = MagicMock()
    app.dereverb_rt60.get.return_value = DEFAULT_RT60_S
    app.recursive = MagicMock()
    app.recursive.get.return_value = False
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.auto_end_var.get.return_value = False
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.progress = MagicMock()
    app.stats_label = MagicMock()
    app.overall_status = MagicMock()
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.completion_label = MagicMock()
    app.notebook = MagicMock()
    app.start_btn = MagicMock()
    app._ui_updates = SimpleQueue()
    app._run_mode = mode
    app._run_folder = ""
    app._run_was_dry_run = mode == DRY_RUN
    app._audition_original = None
    app._audition_result = None
    app.set_audition_state = MagicMock()
    app._chain_stages = []
    app._selected_stage = 0
    return app


class TestToolIdentity:
    """The ids and labels the driver, the Help button and the report use."""

    def test_the_tool_id_is_the_manifest_id(self) -> None:
        from audio_suite_shared.tool_plugin import get_registry

        assert RestorationApp.TOOL_ID in {m.id for m in get_registry().all}

    def test_the_help_guide_is_the_registered_name(self) -> None:
        assert RestorationApp.HELP_GUIDE == "Restoration_User_Guide.docx"

    def test_the_result_label_names_the_repair(self) -> None:
        assert RestorationApp.TAGGED_LABEL == "Repaired"

    def test_the_completion_text_names_the_repair(self) -> None:
        assert RestorationApp.completion_text == "Declip Complete!"

    def test_the_window_plays_the_before_and_after_row(self) -> None:
        assert RestorationApp.audition_row is True

    def test_the_completion_label_names_the_mode_that_ran(self) -> None:
        app = shell()

        assert RestorationApp._completion_text(app, "declip") == "Declip Complete!"
        assert (
            RestorationApp._completion_text(app, "decrackle") == "De-crackle Complete!"
        )
        assert (
            RestorationApp._completion_text(app, "wowflutter")
            == "Wow/Flutter Complete!"
        )
        assert RestorationApp._completion_text(app, "dereverb") == "De-reverb Complete!"


class TestStartValidation:
    """A run that cannot work never starts."""

    def test_the_shipped_defaults_pass(self) -> None:
        assert RestorationApp._validate_start(shell()) is None

    def test_a_threshold_outside_the_unit_range_is_refused(self) -> None:
        app = shell()
        app.threshold.get.return_value = 1.5

        message = RestorationApp._validate_start(app)

        assert message is not None and "threshold" in message.lower()

    def test_a_zero_width_limit_is_refused(self) -> None:
        app = shell()
        app.max_run.get.return_value = 0

        message = RestorationApp._validate_start(app)

        assert message is not None and "width" in message.lower()

    def test_the_de_crackle_defaults_pass(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "decrackle"

        assert RestorationApp._validate_start(app) is None

    def test_a_click_ratio_at_one_is_refused(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "decrackle"
        app.crackle_ratio.get.return_value = 1.0

        message = RestorationApp._validate_start(app)

        assert message is not None and "ratio" in message.lower()

    def test_a_zero_click_width_is_refused(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "decrackle"
        app.crackle_max.get.return_value = 0.0

        message = RestorationApp._validate_start(app)

        assert message is not None and "width" in message.lower()

    def test_the_wow_defaults_pass(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "wowflutter"

        assert RestorationApp._validate_start(app) is None

    def test_a_zero_wow_threshold_is_refused(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "wowflutter"
        app.wow_drift.get.return_value = 0.0

        message = RestorationApp._validate_start(app)

        assert message is not None and "drift" in message.lower()

    def test_the_dereverb_defaults_pass(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "dereverb"

        assert RestorationApp._validate_start(app) is None

    def test_a_zero_reverb_time_is_refused(self) -> None:
        app = shell()
        app.mode_var.get.return_value = "dereverb"
        app.dereverb_rt60.get.return_value = 0.0

        message = RestorationApp._validate_start(app)

        assert message is not None and "reverb" in message.lower()


class TestDriverOptions:
    """Every pre-fill route writes the control the user would have edited."""

    def test_the_threshold_and_width_are_mirrored(self) -> None:
        app = shell()

        app._apply_tool_cli_options(
            MagicMock(
                live_mode=True,
                threshold=0.8,
                run_ms=12,
                auto_end=True,
                mode="decrackle",
                crackle_ratio=5.0,
                crackle_max_ms=3.0,
                wow_drift_cents=4.0,
                dereverb_rt60=0.9,
                threshold_given=True,
                run_ms_given=True,
                mode_given=True,
                crackle_ratio_given=True,
                crackle_max_ms_given=True,
                wow_drift_cents_given=True,
                dereverb_rt60_given=True,
                stages_given=False,
                recursive_given=False,
            )
        )

        app.threshold.set.assert_called_once_with(0.8)
        app.max_run.set.assert_called_once_with(12)
        app.mode_var.set.assert_called_once_with("decrackle")
        app.crackle_ratio.set.assert_called_once_with(5.0)
        app.crackle_max.set.assert_called_once_with(3.0)
        app.wow_drift.set.assert_called_once_with(4.0)
        app.dereverb_rt60.set.assert_called_once_with(0.9)

    def test_the_mode_and_the_orchestration_flags_are_mirrored(self) -> None:
        app = shell()

        app._apply_cli_args(
            MagicMock(
                folder_path="",
                live_mode=True,
                live_mode_given=True,
                auto_start=False,
                auto_end=True,
                clear_logs=True,
                parallel_run=True,
                threshold=0.0,
                run_ms=0,
                mode="",
                crackle_ratio=0.0,
                crackle_max_ms=0.0,
                wow_drift_cents=0.0,
                dereverb_rt60=0.0,
            )
        )

        app.run_mode.set.assert_called_once_with(LIVE_UPDATE)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)

    def test_no_mode_in_argv_leaves_the_mode_alone(self) -> None:
        app = shell()

        app._apply_tool_cli_options(
            MagicMock(
                live_mode=None,
                threshold=0.0,
                run_ms=0,
                auto_end=False,
                mode="",
                crackle_ratio=0.0,
                crackle_max_ms=0.0,
                wow_drift_cents=0.0,
                dereverb_rt60=0.0,
            )
        )

        app.run_mode.set.assert_not_called()
        app.threshold.set.assert_not_called()
        app.max_run.set.assert_not_called()
        app.mode_var.set.assert_not_called()
        app.crackle_ratio.set.assert_not_called()
        app.crackle_max.set.assert_not_called()
        app.wow_drift.set.assert_not_called()

    def test_a_dry_mode_argv_selects_dry_run(self) -> None:
        app = shell(mode=LIVE_UPDATE)

        app._apply_cli_args(
            MagicMock(
                folder_path="",
                live_mode=False,
                live_mode_given=True,
                auto_start=False,
                auto_end=False,
                clear_logs=False,
                parallel_run=False,
                threshold=0.0,
                run_ms=0,
                mode="",
                crackle_ratio=0.0,
                crackle_max_ms=0.0,
                wow_drift_cents=0.0,
                dereverb_rt60=0.0,
            )
        )

        app.run_mode.set.assert_called_once_with(DRY_RUN)


class TestPresets:
    """A saved preset round-trips the settings the tool owns."""

    def test_collect_and_apply_round_trip(self) -> None:
        app = shell(mode=LIVE_UPDATE)

        app.mode_var.get.return_value = "wowflutter"
        app.crackle_ratio.get.return_value = 5.0
        app.crackle_max.get.return_value = 3.0
        app.wow_drift.get.return_value = 4.5
        app.dereverb_rt60.get.return_value = 1.2

        settings = RestorationApp._collect_settings(app)
        for variable in (
            app.mode_var,
            app.threshold,
            app.max_run,
            app.crackle_ratio,
            app.crackle_max,
            app.wow_drift,
            app.dereverb_rt60,
            app.run_mode,
        ):
            variable.set.reset_mock()
        RestorationApp._apply_preset(app, settings)

        app.mode_var.set.assert_called_once_with("wowflutter")
        app.threshold.set.assert_called_once_with(DEFAULT_THRESHOLD)
        app.max_run.set.assert_called_once_with(DEFAULT_MAX_RUN_MS)
        app.crackle_ratio.set.assert_called_once_with(5.0)
        app.crackle_max.set.assert_called_once_with(3.0)
        app.wow_drift.set.assert_called_once_with(4.5)
        app.dereverb_rt60.set.assert_called_once_with(1.2)
        app.run_mode.set.assert_called_once_with(LIVE_UPDATE)


class TestStageChainEditing:
    """The stage list adds, removes, reorders and edits each stage (WP-3)."""

    @staticmethod
    def _chain_app() -> RestorationApp:
        from restoration.core.chain import Stage

        app = shell()
        app._chain_stages = [Stage(mode="declip"), Stage(mode="decrackle")]
        app._selected_stage = 0
        return app

    def test_selecting_a_stage_loads_its_settings(self) -> None:
        app = self._chain_app()

        app._select_stage(1)

        assert app._selected_stage == 1
        app.mode_var.set.assert_called_with("decrackle")
        app.crackle_ratio.set.assert_called_with(DEFAULT_RATIO)

    def test_add_appends_a_copy_and_selects_it(self) -> None:
        app = self._chain_app()

        app._add_stage()

        assert len(app._chain_stages) == 3
        assert app._selected_stage == 2
        assert app._chain_stages[-1].mode == "declip"

    def test_remove_allows_an_empty_stage_list(self) -> None:
        app = self._chain_app()
        app._selected_stage = 1
        app._remove_stage()
        assert [stage.mode for stage in app._chain_stages] == ["declip"]
        app._remove_stage()
        assert app._chain_stages == []
        assert app._current_chain()[0].mode == "declip"

    def test_move_down_and_up_reorder_the_chain(self) -> None:
        app = self._chain_app()

        app._move_stage_down()
        assert [stage.mode for stage in app._chain_stages] == [
            "decrackle",
            "declip",
        ]
        assert app._selected_stage == 1
        app._move_stage_up()
        assert [stage.mode for stage in app._chain_stages] == [
            "declip",
            "decrackle",
        ]

    def test_presets_collect_and_apply_the_whole_chain(self) -> None:
        from restoration.core.chain import Stage

        app = self._chain_app()
        app._selected_stage = 1
        app.mode_var.get.return_value = "decrackle"
        app.crackle_ratio.get.return_value = 5.5
        app.crackle_max.get.return_value = 3.5
        settings = RestorationApp._collect_settings(app)
        assert [item["mode"] for item in settings["stages"]] == [
            "declip",
            "decrackle",
        ]

        target = shell()
        target._chain_stages = [Stage(mode="declip")]
        target._selected_stage = 0
        RestorationApp._apply_preset(target, settings)

        assert [stage.mode for stage in target._chain_stages] == [
            "declip",
            "decrackle",
        ]
        assert target._chain_stages[1].crackle_ratio == pytest.approx(5.5)

    def test_invalid_control_edit_is_refused_instead_of_using_stale_stage(
        self,
    ) -> None:
        app = self._chain_app()
        app.mode_var.get.return_value = "declip"
        app.threshold.get.return_value = 0.0

        message = RestorationApp._validate_start(app)

        assert message is not None
        assert "threshold" in message

    def test_preset_with_a_malformed_stage_is_not_partially_applied(self) -> None:
        app = self._chain_app()
        app._selected_stage = 1
        settings = {
            "mode": "decrackle",
            "threshold": DEFAULT_THRESHOLD,
            "max_run": DEFAULT_MAX_RUN_MS,
            "crackle_ratio": DEFAULT_RATIO,
            "crackle_max": DEFAULT_MAX_WIDTH_MS,
            "wow_drift": DEFAULT_DRIFT_CENTS,
            "dereverb_rt60": DEFAULT_RT60_S,
            "stages": [{"mode": "decrackle"}, "broken"],
        }

        RestorationApp._apply_preset(app, settings)

        assert [stage.mode for stage in app._chain_stages] == [
            "declip",
            "decrackle",
        ]

    def test_chain_presets_are_not_offered_in_the_window(self) -> None:
        assert not hasattr(RestorationApp, "_save_chain_preset")
        assert not hasattr(RestorationApp, "_load_chain_preset")
        assert not hasattr(RestorationApp, "_delete_chain_preset")


class TestDiagnosisConfirmation:
    """Diagnosis reports measured values and waits for confirmation (WP-3)."""

    @staticmethod
    def _batch() -> object:
        from restoration.core.chain import Diagnosis, Stage
        from restoration.core.file_processor import DiagnosisBatch, FileDiagnosis

        diagnosis = Diagnosis(
            findings=(),
            recommended_stages=(Stage(mode="decrackle"), Stage(mode="declip")),
        )
        return DiagnosisBatch(
            entries=(FileDiagnosis(name="damaged.flac", diagnosis=diagnosis),),
            duration_secs=0.1,
        )

    def _app(self, tmp_path: Path) -> RestorationApp:
        from restoration.core.chain import Stage

        app = shell()
        app.folder_path = MagicMock()
        app.folder_path.get.return_value = str(tmp_path)
        app.recursive.get.return_value = False
        app._chain_stages = [Stage(mode="wowflutter")]
        app._selected_stage = 0
        return app

    @staticmethod
    @contextmanager
    def _blocked_scan(
        app: RestorationApp,
    ) -> Iterator[tuple[threading.Event, MagicMock]]:
        """Run a scan whose worker blocks until the yielded event is set."""
        started = threading.Event()
        release = threading.Event()

        def _slow_scan(*_args: Any, **_kwargs: Any) -> object:
            started.set()
            assert release.wait(5), "the scan was never released"
            return TestDiagnosisConfirmation._batch()

        with patch(
            "restoration.ui.diagnosis.diagnose_directory",
            side_effect=_slow_scan,
        ) as diagnose:
            try:
                app._diagnose_folder()
                assert started.wait(5), "the scan never started"
                yield release, diagnose
            finally:
                release.set()
                thread = getattr(app, "_run_thread", None)
                if thread is not None:
                    thread.join(5)

    @staticmethod
    def _finish_diagnosis(app: RestorationApp) -> None:
        """Start the scan, let the worker end and drain its result."""
        app._diagnose_folder()
        thread = getattr(app, "_run_thread", None)
        assert thread is not None
        thread.join(5)
        app._poll_ui_updates()

    def test_confirmed_recommendations_replace_the_chain_without_running(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        with (
            patch(
                "restoration.ui.diagnosis.diagnose_directory",
                return_value=self._batch(),
            ) as diagnose,
            patch(
                "restoration.ui.diagnosis.messagebox.askyesno",
                return_value=True,
            ) as ask,
            patch("restoration.ui.app.run_restoration") as run,
        ):
            self._finish_diagnosis(app)

        assert [stage.mode for stage in app._chain_stages] == [
            "decrackle",
            "declip",
        ]
        prompt = ask.call_args.args[1]
        assert "damaged.flac" in prompt
        assert "decrackle, declip" in prompt
        run.assert_not_called()
        assert app.run_mode.get.return_value == DRY_RUN
        diagnose.assert_called_once()
        assert app._diagnosis_running is False

    def test_declining_recommendations_leaves_the_chain_alone(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        with (
            patch(
                "restoration.ui.diagnosis.diagnose_directory",
                return_value=self._batch(),
            ),
            patch(
                "restoration.ui.diagnosis.messagebox.askyesno",
                return_value=False,
            ),
        ):
            self._finish_diagnosis(app)

        assert [stage.mode for stage in app._chain_stages] == ["wowflutter"]

    def test_a_batch_error_is_shown_without_confirming(self, tmp_path: Path) -> None:
        from restoration.core.file_processor import DiagnosisBatch

        app = self._app(tmp_path)
        batch = DiagnosisBatch(entries=(), duration_secs=0.0, error="folder unreadable")
        with (
            patch(
                "restoration.ui.diagnosis.diagnose_directory",
                return_value=batch,
            ),
            patch("restoration.ui.diagnosis.messagebox") as box,
        ):
            self._finish_diagnosis(app)
        box.showerror.assert_called_once()
        assert box.showerror.call_args.args[1] == "folder unreadable"
        box.askyesno.assert_not_called()
        assert [stage.mode for stage in app._chain_stages] == ["wowflutter"]

    def test_no_recommendations_are_reported_without_replacing_the_chain(
        self, tmp_path: Path
    ) -> None:
        from restoration.core.chain import Diagnosis
        from restoration.core.file_processor import DiagnosisBatch, FileDiagnosis

        app = self._app(tmp_path)
        batch = DiagnosisBatch(
            entries=(
                FileDiagnosis(
                    name="clean.flac",
                    diagnosis=Diagnosis(findings=(), recommended_stages=()),
                ),
            ),
            duration_secs=0.1,
        )
        with (
            patch(
                "restoration.ui.diagnosis.diagnose_directory",
                return_value=batch,
            ),
            patch("restoration.ui.diagnosis.messagebox") as box,
        ):
            self._finish_diagnosis(app)
        box.showinfo.assert_called_once()
        text = box.showinfo.call_args.args[1]
        assert "clean.flac" in text
        assert "No repairs recommended." in text
        box.askyesno.assert_not_called()
        assert [stage.mode for stage in app._chain_stages] == ["wowflutter"]

    def test_the_scan_runs_off_thread_and_confirmation_waits_for_the_result(
        self, tmp_path: Path, root: Any
    ) -> None:
        import time

        app = self._app(tmp_path)
        app.root = root
        with patch(
            "restoration.ui.diagnosis.messagebox.askyesno",
            return_value=True,
        ) as ask:
            with self._blocked_scan(app) as (release, diagnose):
                thread = app._run_thread
                assert thread is not None and thread.is_alive()
                # The Tk event loop still answers while the scan is blocked.
                responsive = threading.Event()
                root.after(0, responsive.set)
                root.update()
                assert responsive.is_set(), "the Tk event loop stopped responding"
                ask.assert_not_called()
                assert [stage.mode for stage in app._chain_stages] == ["wowflutter"]
                release.set()
                thread.join(5)
                deadline = time.monotonic() + 5.0
                while not ask.called and time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.01)
                assert ask.called, "the poller never delivered the diagnosis"
        diagnose.assert_called_once()
        prompt = ask.call_args.args[1]
        assert "damaged.flac" in prompt
        assert "decrackle, declip" in prompt
        assert [stage.mode for stage in app._chain_stages] == [
            "decrackle",
            "declip",
        ]

    def test_a_second_scan_and_start_are_refused_while_a_diagnosis_runs(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        app.diagnose_btn = MagicMock()
        with (
            patch("restoration.ui.diagnosis.messagebox") as diagnosis_box,
            patch("restoration.ui.app.messagebox") as app_box,
        ):
            diagnosis_box.askyesno.return_value = False
            with self._blocked_scan(app):
                app._diagnose_folder()
                diagnosis_box.showinfo.assert_called_once()
                assert "progress" in diagnosis_box.showinfo.call_args.args[1].lower()
                app.start_processing()
                app_box.showwarning.assert_called_once()
                assert "diagnosis" in app_box.showwarning.call_args.args[1].lower()
                app.diagnose_btn.config.assert_called_with(state=tk.DISABLED)
                assert app._diagnosis_running is True
            app._poll_ui_updates()
            assert app._diagnosis_running is False
            app.diagnose_btn.config.assert_called_with(state=tk.NORMAL)
        assert [stage.mode for stage in app._chain_stages] == ["wowflutter"]

    def test_closing_while_a_diagnosis_runs_asks_first(self, tmp_path: Path) -> None:
        app = self._app(tmp_path)
        with patch("restoration.ui.app.messagebox") as box:
            box.askyesno.return_value = False
            with self._blocked_scan(app):
                app._on_close_requested()
                box.askyesno.assert_called_once()
                assert "diagnosis" in box.askyesno.call_args.args[1].lower()
                app.root.audiosuite_close.assert_not_called()
                box.askyesno.return_value = True
                app._on_close_requested()
                app.root.audiosuite_close.assert_called_once()

    def test_closing_during_a_batch_run_delegates_to_the_run_prompt(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        thread = MagicMock()
        thread.is_alive.return_value = True
        app._run_thread = thread
        with patch("audio_suite_shared.suite_app.messagebox") as box:
            box.askyesno.return_value = False
            app._on_close_requested()
        box.askyesno.assert_called_once()
        assert box.askyesno.call_args.args[0] == "Run In Progress"
        app.root.audiosuite_close.assert_not_called()

    def test_diagnose_and_start_are_refused_while_a_batch_run_is_active(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        thread = MagicMock()
        thread.is_alive.return_value = True
        app._run_thread = thread
        app._start_worker = MagicMock()
        with (
            patch("restoration.ui.diagnosis.messagebox") as diagnosis_box,
            patch("restoration.ui.app.messagebox") as app_box,
        ):
            app._diagnose_folder()
            diagnosis_box.showinfo.assert_called_once()
            assert (
                "run or diagnosis" in diagnosis_box.showinfo.call_args.args[1].lower()
            )
            app._start_worker.assert_not_called()
            app.start_processing()
            app_box.showwarning.assert_called_once()
            assert (
                "run is already in progress"
                in app_box.showwarning.call_args.args[1].lower()
            )
            app._start_worker.assert_not_called()

    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (RuntimeError("disk unreadable"), "disk unreadable"),
            (RuntimeError(), "RuntimeError"),
        ],
    )
    def test_a_scan_failure_shows_an_error_and_resets_the_button(
        self, tmp_path: Path, error: Exception, expected: str
    ) -> None:
        app = self._app(tmp_path)
        app.diagnose_btn = MagicMock()
        with (
            patch(
                "restoration.ui.diagnosis.diagnose_directory",
                side_effect=error,
            ),
            patch("restoration.ui.diagnosis.messagebox") as box,
        ):
            self._finish_diagnosis(app)
        box.showerror.assert_called_once()
        assert box.showerror.call_args.args[1] == expected
        assert app._diagnosis_running is False
        app.diagnose_btn.config.assert_called_with(state=tk.NORMAL)

    def test_a_worker_start_failure_resets_the_diagnosis_state(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        app.diagnose_btn = MagicMock()
        app._start_worker = MagicMock(
            side_effect=RuntimeError("can't start new thread")
        )
        with patch("restoration.ui.diagnosis.messagebox") as box:
            app._diagnose_folder()
        box.showerror.assert_called_once()
        assert "Could not start the diagnosis" in box.showerror.call_args.args[1]
        assert app._diagnosis_running is False
        app.diagnose_btn.config.assert_called_with(state=tk.NORMAL)

    def test_the_busy_state_tolerates_a_destroyed_diagnose_button(
        self, tmp_path: Path
    ) -> None:
        app = self._app(tmp_path)
        app.diagnose_btn = MagicMock()
        app.diagnose_btn.config.side_effect = tk.TclError("button is gone")

        app._set_diagnosis_busy(True)
        assert app._diagnosis_running is True

        app._set_diagnosis_busy(False)
        assert app._diagnosis_running is False


class TestChainRunSnapshot:
    """A chain run snapshots the stages and reports order and progress."""

    def test_start_snapshots_the_chain_in_the_report_and_worker(
        self, tmp_path: Path
    ) -> None:
        from restoration.core.chain import Stage

        app = shell()
        app.mode_var.get.return_value = "decrackle"
        app._chain_stages = [Stage(mode="decrackle"), Stage(mode="declip")]
        app._selected_stage = 0
        app.folder_path = MagicMock()
        app.folder_path.get.return_value = str(tmp_path)
        app._start_worker = MagicMock()
        app.processing_frame = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app._reset_progress_ui = MagicMock()
        app._record_undo_baseline = MagicMock()
        app.completion_text = ""
        with (
            patch("restoration.ui.app._suite_config.save_value"),
            patch("restoration.ui.app._suite_config.save_last_directory"),
            patch("restoration.ui.app.messagebox"),
        ):
            app.start_processing()

        assert [stage.mode for stage in app._run_chain_stages] == [
            "decrackle",
            "declip",
        ]
        args = app._start_worker.call_args.args[1]
        header = args[-2]
        assert "Repair: decrackle -> declip" in "".join(header)
        assert "Stage 1 of 2: decrackle" in "".join(header)
        assert args[-1] is False
        assert app.completion_text == "Restoration Complete!"

    def test_worker_passes_the_snapshot_as_stages(self, tmp_path: Path) -> None:
        from restoration.core.chain import Stage

        app = shell(LIVE_UPDATE)
        app._safe_slot_vars = MagicMock()
        app.slot_queue = MagicMock()
        app._on_progress = MagicMock()
        app._on_error = MagicMock()
        app._run_chain_stages = (Stage(mode="decrackle"), Stage(mode="declip"))
        seen: dict[str, object] = {}

        def _capture(*_args, **kwargs):
            seen.update(kwargs)

        with patch("restoration.ui.app.run_restoration", side_effect=_capture):
            app._run_batch(
                str(tmp_path),
                False,
                "declip",
                0.9,
                5,
                2.0,
                3.0,
                10.0,
                0.5,
                ["header"],
                False,
            )
        assert [stage.mode for stage in seen["stages"]] == [
            "decrackle",
            "declip",
        ]


class TestDriverParity:
    """Every CLI option is mirrored by a GUI control or action (WP-3)."""

    def test_cli_options_have_gui_counterparts(self) -> None:
        from dataclasses import fields

        from restoration.utils.cli_args import RestorationArgs

        shared = {
            "folder_path",
            "live_mode",
            "auto_start",
            "auto_end",
            "clear_logs",
            "parallel_run",
        }
        cli_options = {field.name for field in fields(RestorationArgs)} - shared
        given_flags = {name for name in cli_options if name.endswith("_given")}
        assert cli_options - given_flags == {
            "recursive",
            "mode",
            "threshold",
            "run_ms",
            "crackle_ratio",
            "crackle_max_ms",
            "wow_drift_cents",
            "dereverb_rt60",
            "stages",
            "diagnose",
        }
        assert given_flags == {
            "threshold_given",
            "run_ms_given",
            "mode_given",
            "crackle_ratio_given",
            "crackle_max_ms_given",
            "wow_drift_cents_given",
            "dereverb_rt60_given",
            "stages_given",
            "recursive_given",
            "diagnose_given",
            "live_mode_given",
        }

        class _Var:
            def __init__(self, value: Any) -> None:
                self.value = value

            def get(self) -> Any:
                return self.value

            def set(self, value: Any) -> None:
                self.value = value

        app = shell()
        app._chain_stages = []
        app._selected_stage = 0
        app.threshold = _Var(DEFAULT_THRESHOLD)
        app.max_run = _Var(DEFAULT_MAX_RUN_MS)
        app.mode_var = _Var("declip")
        app.crackle_ratio = _Var(DEFAULT_RATIO)
        app.crackle_max = _Var(DEFAULT_MAX_WIDTH_MS)
        app.wow_drift = _Var(DEFAULT_DRIFT_CENTS)
        app.dereverb_rt60 = _Var(DEFAULT_RT60_S)
        app.recursive = _Var(False)
        parsed = RestorationArgs(
            threshold=0.9,
            run_ms=12,
            mode="declip",
            crackle_ratio=5.0,
            crackle_max_ms=3.0,
            wow_drift_cents=4.0,
            dereverb_rt60=0.8,
            stages="decrackle,declip",
            diagnose=True,
            recursive=True,
            threshold_given=True,
            run_ms_given=True,
            mode_given=True,
            crackle_ratio_given=True,
            crackle_max_ms_given=True,
            wow_drift_cents_given=True,
            dereverb_rt60_given=True,
            stages_given=True,
            diagnose_given=True,
            recursive_given=True,
        )
        app._apply_tool_cli_options(parsed)
        assert [stage.mode for stage in app._chain_stages] == [
            "decrackle",
            "declip",
        ]
        assert app._chain_stages[1].threshold == pytest.approx(0.9)
        assert app._chain_stages[1].max_run_ms == 12
        assert app._chain_stages[0].crackle_ratio == pytest.approx(5.0)
        assert app._chain_stages[1].dereverb_rt60 == pytest.approx(0.8)
        assert app.mode_var.get() == "decrackle"
        assert app.recursive.get() is True
        assert hasattr(RestorationApp, "_diagnose_folder")
        for variable in (
            "threshold",
            "max_run",
            "mode_var",
            "crackle_ratio",
            "crackle_max",
            "wow_drift",
            "dereverb_rt60",
            "recursive",
            "_chain_stages",
        ):
            assert variable in app.__dict__


class TestQueuedUiUpdates:
    """The processor's threads queue; only the Tk poller writes widgets."""

    def test_a_progress_tick_is_queued_not_rendered(self) -> None:
        app = shell()

        app._on_progress(1, 2, 1, 0, 0, "[REPAIRED] a.flac")

        assert app._ui_updates.get_nowait() == (
            "progress",
            1,
            2,
            1,
            0,
            0,
            "[REPAIRED] a.flac",
        )
        app.stats_label.config.assert_not_called()

    def test_a_fatal_error_is_queued_not_shown(self) -> None:
        app = shell()

        app._on_error("the temp folder is not writable")

        assert app._ui_updates.get_nowait() == (
            "error",
            "the temp folder is not writable",
        )


@pytest.mark.integration
class TestCompletionSeam:
    """The real batch into the handler the window binds."""

    def test_the_report_and_summary_carry_the_counts_the_run_published(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        clipped = np.clip(sine(0.9886), -0.8, 0.8)
        to_segment(clipped).export(str(folder / "clipped.flac"), format="flac")
        to_segment(sine(0.95)).export(str(folder / "clean.flac"), format="flac")
        app = shell()
        app._log_path = str(folder / RUN_REPORT_DRY_RUN)
        app._run_folder = str(folder)
        app._ui_updates = SimpleQueue()
        # The shell's writer needs the report path; everything else the batch
        # publishes is real.
        monkeypatch.setattr(app, "_render_audition", lambda: None)

        run_declipping(
            str(folder),
            True,
            on_complete=(
                lambda **payload: app._finish_run(
                    header=["RESTORATION (DECLIP) REPORT\n"], **payload
                )
            ),
        )
        app._poll_ui_updates()

        report = (folder / RUN_REPORT_DRY_RUN).read_text(encoding="utf-8")
        assert "SUMMARY:" in report
        assert "Repaired: 1" in report
        assert "Skipped: 1" in report
        assert "Errors: 0" in report
        rendered = app.summary_label.config.call_args.kwargs["text"]
        assert "Total: 2 files" in rendered
        assert f"{RestorationApp.TAGGED_LABEL}: 1" in rendered
        assert "Skipped: 1" in rendered

    def test_a_dry_run_leaves_the_result_half_unplayable(self) -> None:
        app = shell()

        app._dispatch_ui_message(("complete", 2, 1, 1, 0, 1.0))

        assert app.set_audition_state.call_args[0][1] is None
        assert "Dry Run" in app.set_audition_state.call_args[0][2]

    def test_a_live_run_offers_the_snapshot_against_the_repaired_file(self) -> None:
        app = shell(mode=LIVE_UPDATE)
        app._audition_original = Path("before.flac")
        app._audition_result = Path("after.flac")

        app._dispatch_ui_message(("complete", 1, 1, 0, 0, 1.0))

        original, result, caption = app.set_audition_state.call_args[0]
        assert (original, result) == (Path("before.flac"), Path("after.flac"))
        assert "Audition ready" in caption


class TestRecursiveScope:
    """The scope is snapshotted and stated in the report (REC-2)."""

    def test_the_choice_is_saved_and_handed_to_the_worker(self, tmp_path: Path) -> None:
        from unittest.mock import patch

        app = shell()
        app.folder_path = MagicMock()
        app.folder_path.get.return_value = str(tmp_path)
        app.recursive = MagicMock()
        app.recursive.get.return_value = True
        app._start_worker = MagicMock()
        app.processing_frame = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app._reset_progress_ui = MagicMock()
        app.completion_text = ""
        save = MagicMock()

        with (
            patch("restoration.ui.app._suite_config.save_value", save),
            patch("restoration.ui.app._suite_config.save_last_directory"),
            patch("restoration.ui.app.messagebox"),
        ):
            app.start_processing()

        save.assert_not_called()
        args = app._start_worker.call_args.args[1]
        assert args[-1] is True, "the worker lost the scope"
        assert any(line.startswith("Sub-folders:") for line in args[-2])


@pytest.fixture()
def isolated_restoration_prefs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Keep preference reads and writes away from the developer's config."""
    from audio_suite_shared import suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestSharedPreferencesAndRunOnlyOverrides:
    """W4-1: edits save, and CLI overrides never rewrite the saved store."""

    @pytest.fixture(autouse=True)
    def _isolate(self, isolated_restoration_prefs: Path) -> None:
        """Give every lifecycle test its own config file."""

    @staticmethod
    def _build(root: tk.Tk, monkeypatch: pytest.MonkeyPatch, argv: list[str]):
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
                "restoration.ui.app._suite_config.load_last_directory",
                return_value="",
            ),
        ):
            try:
                app = RestorationApp(top)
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
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        if not suite_config.CONFIG_PATH.exists():
            return {}
        return json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))

    def test_fresh_window_opens_on_the_saved_default(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app, top, _ = self._build(root, monkeypatch, ["Restoration.pyw"])
        try:
            assert app.recursive.get() is False
            assert app.mode_var.get() == "declip"
            assert app.stages_var.get() == ""
            assert app._chain_stages == []
        finally:
            self._close_window(top)

    def test_a_mode_edit_renames_the_selected_stage_and_saves_it(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from restoration.utils import config as prefs

        app, top, _ = self._build(root, monkeypatch, ["Restoration.pyw"])
        try:
            app._add_stage()
            assert app.stage_list is not None
            assert app.stages_var.get() == "declip"

            app.mode_var.set("decrackle")

            assert [stage.mode for stage in app._chain_stages] == ["decrackle"]
            assert app.stages_var.get() == "decrackle"
            assert app.stage_list.get(0) == "decrackle"
            assert prefs.load_stages() == "decrackle"
        finally:
            self._close_window(top)

    def test_standalone_launch_restores_saved_values_without_saving(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        prefs.save_recursive(True)
        prefs.save_threshold(0.75)
        prefs.save_max_run(12)
        prefs.save_mode("decrackle")
        prefs.save_stages("declip,decrackle")
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(root, monkeypatch, ["Restoration.pyw"])
        try:
            assert app.recursive.get() is True
            assert app.threshold.get() == pytest.approx(0.75)
            assert app.max_run.get() == 12
            assert app.mode_var.get() == "decrackle"
            assert app.stages_var.get() == "declip,decrackle"
            assert [stage.mode for stage in app._chain_stages] == [
                "declip",
                "decrackle",
            ]
            assert app.stage_list is not None
            assert app.stage_list.size() == 2
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_user_edits_save_for_the_card(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from master_driver.ui.cards import restoration_card
        from restoration.core.chain import Stage
        from restoration.utils import config as prefs

        app, top, _ = self._build(root, monkeypatch, ["Restoration.pyw"])
        try:
            app._set_chain([Stage(mode="declip"), Stage(mode="decrackle")])
            app.recursive.set(True)
            app.threshold.set(0.75)

            assert prefs.load_recursive() is True
            assert prefs.load_threshold() == "0.75"
            assert prefs.load_stages() == "declip,decrackle"

            state = AppState(master=top)
            assert state.restoration_recursive.get() is True
            assert state.restore_threshold.get() == "0.75"
            assert state.restore_stages.get() == "declip,decrackle"
            frame = tk.Frame(top)
            try:
                restoration_card.build(frame, state)
                assert any(
                    isinstance(widget, tk.Listbox)
                    for widget in self._descendants(frame)
                )
            finally:
                frame.destroy()
        finally:
            self._close_window(top)

    @staticmethod
    def _descendants(widget: tk.Misc) -> Iterator[tk.Misc]:
        for child in widget.winfo_children():
            yield child
            yield from TestSharedPreferencesAndRunOnlyOverrides._descendants(child)

    def test_card_edits_save_for_a_fresh_window(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from master_driver.ui.cards import restoration_card
        from restoration.utils import config as prefs

        top = tk.Toplevel(root)
        top.withdraw()
        frame = tk.Frame(top)
        try:
            state = AppState(master=top)
            restoration_card.build(frame, state)
            state.restoration_recursive.set(True)
            state.restore_mode.set("decrackle")
            state.restore_threshold.set("0.75")
            add_button = next(
                widget
                for widget in self._descendants(frame)
                if isinstance(widget, tk.Button)
                and str(widget.cget("text")) == "Add Stage"
            )
            add_button.invoke()
            assert state.restore_stages.get() == "decrackle"
            assert prefs.load_recursive() is True
            assert prefs.load_mode() == "decrackle"
            assert prefs.load_threshold() == "0.75"
            assert prefs.load_stages() == "decrackle"
            frame.destroy()

            app, window, _ = self._build(root, monkeypatch, ["Restoration.pyw"])
            try:
                assert app.recursive.get() is True
                assert app.mode_var.get() == "decrackle"
                assert app.threshold.get() == pytest.approx(0.75)
                assert app.stages_var.get() == "decrackle"
                assert [stage.mode for stage in app._chain_stages] == ["decrackle"]
            finally:
                self._close_window(window)
        finally:
            top.destroy()

    def test_card_rebuild_does_not_stack_preference_traces(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from master_driver.ui.cards import restoration_card

        top = tk.Toplevel(root)
        top.withdraw()
        try:
            state = AppState(master=top)
            frame = tk.Frame(top)
            restoration_card.build(frame, state)
            frame.destroy()
            frame = tk.Frame(top)
            restoration_card.build(frame, state)
            calls: list[tuple[object, object]] = []
            with patch(
                "audio_suite_shared.suite_config.save_value",
                side_effect=lambda key, value: calls.append((key, value)),
            ):
                state.restore_threshold.set("0.8")
            frame.destroy()
            assert calls.count(("restore_threshold", "0.8")) == 1
        finally:
            top.destroy()

    def test_folder_only_launch_keeps_saved_values(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        prefs.save_recursive(True)
        prefs.save_threshold(0.75)
        prefs.save_mode("decrackle")
        prefs.save_stages("declip,decrackle")
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            ["Restoration.pyw", str(tmp_path)],
        )
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.recursive.get() is True
            assert app.threshold.get() == pytest.approx(0.75)
            assert app.mode_var.get() == "decrackle"
            assert app.stages_var.get() == "declip,decrackle"
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        prefs.save_recursive(True)
        prefs.save_threshold(0.75)
        prefs.save_mode("decrackle")
        prefs.save_stages("declip,decrackle")
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Restoration.pyw",
                str(tmp_path),
                "--live",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--threshold",
                "0.9",
                "--max-run-ms",
                "12",
                "--crackle-ratio",
                "5.0",
                "--crackle-max-ms",
                "3.0",
                "--wow-drift-cents",
                "4.0",
                "--dereverb-rt60",
                "0.8",
                "--stages",
                "decrackle,declip",
                "--no-recursive",
            ],
        )
        try:
            assert app.folder_path.get() == str(tmp_path)
            assert app.run_mode.get() == "Live Update"
            assert app.recursive.get() is False
            assert app.threshold.get() == pytest.approx(0.9)
            assert app.max_run.get() == 12
            assert app.mode_var.get() == "decrackle"
            assert [stage.mode for stage in app._chain_stages] == [
                "decrackle",
                "declip",
            ]
            assert app._chain_stages[1].threshold == pytest.approx(0.9)
            assert app._chain_stages[1].max_run_ms == 12
            assert app._chain_stages[0].crackle_ratio == pytest.approx(5.0)
            assert app._chain_stages[1].dereverb_rt60 == pytest.approx(0.8)
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_mode_overrides_for_the_run_only(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        prefs.save_mode("decrackle")
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Restoration.pyw",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--mode",
                "declip",
            ],
        )
        try:
            assert app.mode_var.get() == "declip"
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_given_mode_ignores_a_saved_chain_for_the_run_only(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        prefs.save_mode("decrackle")
        prefs.save_stages("declip,decrackle")
        prefs.save_threshold(0.75)
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, _ = self._build(
            root,
            monkeypatch,
            [
                "Restoration.pyw",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--mode",
                "declip",
            ],
        )
        try:
            assert app.mode_var.get() == "declip"
            assert app.threshold.get() == pytest.approx(0.75)
            assert app._chain_stages == []
            assert app.stages_var.get() == ""
            effective = app._current_chain()
            assert [stage.mode for stage in effective] == ["declip"]
            assert effective[0].threshold == pytest.approx(0.75)
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self,
        root: tk.Tk,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from restoration.utils import config as prefs

        (tmp_path / "track.flac").touch()
        prefs.save_recursive(True)
        prefs.save_threshold(0.75)
        prefs.save_stages("declip")
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        before = self._saved_snapshot()

        app, top, scheduled = self._build(
            root,
            monkeypatch,
            [
                "Restoration.pyw",
                str(tmp_path),
                "--dry",
                "--start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
                "--threshold",
                "0.9",
                "--stages",
                "decrackle,declip",
                "--no-recursive",
            ],
        )
        try:
            assert app.start_processing in scheduled
            app._start_worker = MagicMock()
            app.prepare_in_place_audition = MagicMock()
            app._record_undo_baseline = MagicMock()
            with patch("restoration.ui.app._suite_config.save_last_directory"):
                scheduled[-1]()

            assert app.threshold.get() == pytest.approx(0.9)
            assert app.recursive.get() is False
            args = app._start_worker.call_args.args[1]
            assert args[3] == pytest.approx(0.9)
            assert args[-1] is False
            assert "Repair: decrackle -> declip" in "".join(args[-2])
            assert self._saved_snapshot() == before
        finally:
            self._close_window(top)


# Changed in 3.4.0: the GUI run records its undo batch for Undo This Run.
class TestUndoThisRun:
    """The window runs inside a restoration batch and remembers the baseline."""

    def test_worker_opens_and_closes_a_restoration_batch(
        self, tmp_path, monkeypatch
    ) -> None:
        from audio_suite_shared.batch_undo import get_active_batch_id

        app = shell(LIVE_UPDATE)
        app._safe_slot_vars = MagicMock()
        app.slot_queue = MagicMock()
        app._on_progress = MagicMock()
        app._on_error = MagicMock()
        seen = {}

        def _capture(*args, **kwargs):
            seen["batch"] = get_active_batch_id()

        with patch("restoration.ui.app.run_restoration", side_effect=_capture):
            app._run_batch(
                str(tmp_path),
                False,
                "decrackle",
                0.9,
                5,
                2.0,
                3.0,
                10.0,
                0.5,
                ["header"],
                False,
            )
        assert seen["batch"]
        assert get_active_batch_id() is None

    def test_start_records_the_undo_baseline(self, tmp_path) -> None:
        app = shell()
        app.folder_path = MagicMock()
        app.folder_path.get.return_value = str(tmp_path)
        app._start_worker = MagicMock()
        app.processing_frame = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app._reset_progress_ui = MagicMock()
        app.completion_text = ""
        app._record_undo_baseline = MagicMock()

        with (
            patch("restoration.ui.app._suite_config.save_value"),
            patch("restoration.ui.app._suite_config.save_last_directory"),
            patch("restoration.ui.app.messagebox"),
        ):
            app.start_processing()

        app._record_undo_baseline.assert_called_once()
        assert app._undo_batch_id is None
