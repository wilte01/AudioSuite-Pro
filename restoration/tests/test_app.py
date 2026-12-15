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
"""

from __future__ import annotations

from pathlib import Path
from queue import SimpleQueue
from unittest.mock import MagicMock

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
    """The scope is saved, snapshotted and stated in the report (REC-2)."""

    def test_the_choice_is_saved_and_handed_to_the_worker(self, tmp_path: Path) -> None:
        from unittest.mock import call, patch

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

        assert call("restoration_recursive", True) in save.call_args_list
        args = app._start_worker.call_args.args[1]
        assert args[-1] is True, "the worker lost the scope"
        assert any(line.startswith("Sub-folders:") for line in args[-2])


# Changed in 3.4.0: the GUI run records its undo batch for Undo This Run.
class TestUndoThisRun:
    """The window runs inside a restoration batch and remembers the baseline."""

    def test_worker_opens_and_closes_a_restoration_batch(
        self, tmp_path, monkeypatch
    ) -> None:
        from unittest.mock import patch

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
        from unittest.mock import patch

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
