# Changed in 3.3.1: the real-app good stops the geometry write to the real config.
# Changed in 2.7.0: the EQ rack's preset seam is locked (F-S1).
"""Tests for audio_refinery.app — driver-mirror variable presence and audition.
Changed in 3.2.0: the window's scan scope is locked - saved, snapshotted, the
pre-check reads it, and the report states it (REC-3).
Changed in 1.1.0: added effect-field settings collect/apply coverage.
Changed in 2.0.0: adds the ``TestCompletionSeam`` cases driving
``run_pipeline`` into the completion handler (PLAN D117).

Changed in 2.4.1: the slot-var scheduling contract now runs against the
shared ``ThreadSafeSlotVar``; the app's local clone is gone (WP-3).

Changed in 2.8.0: the neural broadband engine's three app-side seams are
locked - the start-time install offer, the Driver/panel re-sync, and the run
report line the Results tab opens (noise-reduction amalgamation).
Changed in 2.9.0: the progress tick is the shared mixin helper (C1).
Changed in 2.9.0: the window composes ``SuiteApp`` (C1 stage 3).  The three
callbacks queue their payload for the shell's poller, so a run reaches its
widgets through ``_dispatch_ui_message`` and ``start_processing`` hands the
work to ``_start_worker``; the Processing and Results widgets are the shell's.
Changed in 3.3.0: the window it builds is torn down through
``tests.tk_cleanup.destroy_tk_tree`` - one Tcl call instead of one per widget -
so suite teardown is shorter and nothing a test asserts changes.

Changed in 3.6.0: locks the explicit broadband engine picker and DPDFNet.
Changed in 4.1.0: locks standalone Clear Logs removing the previous
``refinery_log.txt`` before the run starts, leaving other files alone, and
logging a delete failure without blocking the run.
"""

from __future__ import annotations

import logging
import sys
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from queue import Queue, SimpleQueue
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import audio_refinery.app as ar_mod
from audio_refinery.app import AudioRefineryApp
from audio_refinery.core.models import StageConfig
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.thread_safe_slot_var import ThreadSafeSlotVar
from noise_reduction.core.models import NoiseReductionParams
from tests.tk_cleanup import destroy_tk_tree


def _make_app_stub() -> object:
    """Build a minimal AudioRefineryApp-like stub for testing."""
    app = object.__new__(type("Stub", (), {}))
    app.root = MagicMock(spec=tk.Tk)
    app.source_path = tk.StringVar()
    app.output_path = tk.StringVar()
    app.run_mode = tk.StringVar(value="Dry Run")
    app.auto_start_var = tk.BooleanVar(value=False)
    app.auto_end_var = tk.BooleanVar(value=False)
    app.clear_logs_var = tk.BooleanVar(value=False)
    app.parallel_var = tk.BooleanVar(value=False)
    app._launched_from_driver = False
    return app


@pytest.mark.gui  # builds real tk.Variable objects: needs a Tk root
class TestDriverMirrorVars:
    """Tests that the app exposes driver-mirror BooleanVars."""

    def test_has_auto_start_var(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "auto_start_var")
        assert isinstance(app.auto_start_var, tk.BooleanVar)
        assert app.auto_start_var.get() is False

    def test_has_auto_end_var(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "auto_end_var")
        assert isinstance(app.auto_end_var, tk.BooleanVar)
        assert app.auto_end_var.get() is False

    def test_has_clear_logs_var(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "clear_logs_var")
        assert isinstance(app.clear_logs_var, tk.BooleanVar)
        assert app.clear_logs_var.get() is False

    def test_has_parallel_var(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "parallel_var")
        assert isinstance(app.parallel_var, tk.BooleanVar)
        assert app.parallel_var.get() is False

    def test_has_run_mode(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "run_mode")
        assert isinstance(app.run_mode, tk.StringVar)
        assert app.run_mode.get() == "Dry Run"

    def test_has_launched_from_driver(self) -> None:
        app = _make_app_stub()
        assert hasattr(app, "_launched_from_driver")
        assert app._launched_from_driver is False

    def test_auto_end_var_settable(self) -> None:
        app = _make_app_stub()
        app.auto_end_var.set(True)
        assert app.auto_end_var.get() is True

    def test_clear_logs_var_settable(self) -> None:
        app = _make_app_stub()
        app.clear_logs_var.set(True)
        assert app.clear_logs_var.get() is True

    def test_parallel_var_settable(self) -> None:
        app = _make_app_stub()
        app.parallel_var.set(True)
        assert app.parallel_var.get() is True

    def test_run_mode_settable(self) -> None:
        app = _make_app_stub()
        app.run_mode.set("Live Update")
        assert app.run_mode.get() == "Live Update"


class TestEntryPoint:
    """The `python main.py` entry point must stay importable."""

    def test_entry_point_importable(self) -> None:
        import audio_refinery.main

        assert callable(audio_refinery.main.main)


def _audition_caption(root: Any) -> str:
    """Latest caption scheduled by _on_complete through root.after."""
    for call in root.after.call_args_list:
        args = call[0]
        if len(args) == 3 and args[0] == 0 and isinstance(args[2], str):
            return args[2]
    return ""


@pytest.mark.gui  # builds real tk.Variable objects: needs a Tk root
class TestAuditionOnComplete:
    """_on_complete() drives the shared audition state machine."""

    @staticmethod
    @pytest.fixture(autouse=True)
    def _patch_messagebox() -> None:
        with patch("audio_refinery.app.messagebox"):
            yield

    @staticmethod
    @pytest.fixture
    def app(tmp_path: Path) -> AudioRefineryApp:
        root = MagicMock()
        app = object.__new__(AudioRefineryApp)
        app.root = root
        app._log_path = str(tmp_path / "refinery_log.txt")
        app._out_dir = str(tmp_path)
        app._ui_updates = SimpleQueue()
        app.completion_label = MagicMock()
        app.time_label = MagicMock()
        app._album_frame = MagicMock()
        app._album_tree = MagicMock()
        app._album_tree.get_children.return_value = ()
        app.notebook = MagicMock()
        app.results_frame = MagicMock()
        app.start_btn = MagicMock()
        app.progress = MagicMock()
        app.file_listbox = MagicMock()
        app.stats_label = MagicMock()
        app.overall_status = MagicMock()
        app.auto_end_var = tk.BooleanVar(value=False)
        app._run_was_dry_run = False
        app._run_recursive = False
        app._audition_original = None
        app._audition_result = None
        return app

    def _complete(self, app: AudioRefineryApp) -> None:
        """Finish a run through the handler and the shell's dispatch."""
        app._on_complete(
            total=1,
            processed=1,
            succeeded=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
            album_rows=(),
        )
        app._dispatch_ui_message(app._ui_updates.get_nowait())

    def test_dry_run_schedules_result_disabled(self, app: AudioRefineryApp) -> None:
        app._run_was_dry_run = True
        app._audition_original = Path("track_orig.mp3")
        self._complete(app)
        assert app._audition_result is None
        assert "Dry Run" in _audition_caption(app.root)

    def test_live_pair_schedules_ready_caption(self, app: AudioRefineryApp) -> None:
        app._audition_original = Path("track_orig.mp3")
        app._audition_result = Path("track.mp3")
        self._complete(app)
        assert (
            _audition_caption(app.root)
            == "Audition ready — track.mp3 (original vs result)"
        )

    def test_no_source_schedules_message(self, app: AudioRefineryApp) -> None:
        self._complete(app)
        assert (
            _audition_caption(app.root) == "No supported audio file found for audition."
        )


@pytest.mark.gui  # builds real tk.Variable objects: needs a Tk root
class TestStartProcessingStageValidation:
    """Regression: reduce_noise alone must satisfy the no-stage check."""

    @staticmethod
    @pytest.fixture
    def app(tmp_path: Path) -> AudioRefineryApp:
        app = object.__new__(AudioRefineryApp)
        app.root = MagicMock()
        app.source_path = tk.StringVar(value=str(tmp_path))
        app.output_path = tk.StringVar(value="")
        app.run_mode = tk.StringVar(value="Dry Run")
        app._registry = MagicMock()
        app._last_source_dir = str(tmp_path)
        app.start_btn = MagicMock()
        app.file_listbox = MagicMock()
        app.progress = MagicMock()
        app.notebook = MagicMock()
        app.processing_frame = MagicMock()
        app.overall_status = MagicMock()
        app.recursive = tk.BooleanVar()
        app._run_recursive = False
        app.clear_logs_var = tk.BooleanVar(value=False)
        app._launched_from_driver = False
        return app

    @staticmethod
    @pytest.fixture
    def audio_dir(tmp_path: Path) -> Path:
        (tmp_path / "song.mp3").write_bytes(b"")
        return tmp_path

    def _start(self, app: AudioRefineryApp, config: StageConfig) -> MagicMock:
        app.config = config
        with (
            patch("audio_refinery.app.messagebox") as mb,
            patch("audio_refinery.app.save_settings"),
            patch("audio_refinery.app.suite_config.save_last_directory"),
            patch("audio_refinery.app.suite_config.save_value"),
            patch.object(AudioRefineryApp, "prepare_in_place_audition"),
            patch.object(AudioRefineryApp, "_start_worker") as start_worker,
        ):
            app.start_processing()
        mb._start_worker = start_worker
        return mb

    def test_reduce_noise_only_passes_stage_validation(
        self, app: AudioRefineryApp, audio_dir: Path
    ) -> None:
        mb = self._start(
            app,
            StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
            ),
        )
        titles = [c.args[0] for c in mb.showerror.call_args_list]
        assert "No Stages Selected" not in titles
        mb._start_worker.assert_called_once()

    def test_all_stages_disabled_shows_no_stages_selected(
        self, app: AudioRefineryApp, audio_dir: Path
    ) -> None:
        mb = self._start(
            app,
            StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=False,
            ),
        )
        titles = [c.args[0] for c in mb.showerror.call_args_list]
        assert "No Stages Selected" in titles
        mb._start_worker.assert_not_called()

    def test_a_missing_model_offers_the_install_instead_of_starting(
        self,
        app: AudioRefineryApp,
        audio_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A neural run asks for its model once, before the first file (2.8.0).

        Starting anyway is how the retired standalone tool failed every file
        with the same message.  Here the run does not start, and the offer is
        the install prompt whose ``on_ready`` is this same entry point, so the
        run that starts after installing is the run the panel shows.
        """
        from audio_suite_shared import optional_deps
        from noise_reduction.core.models import RNNOISE_ENGINE, NoiseReductionParams

        monkeypatch.setitem(sys.modules, "pyrnnoise", None)
        app.config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_broadband=True, broadband_engine=RNNOISE_ENGINE
            ),
        )

        with (
            patch("audio_refinery.app.messagebox") as mb,
            patch("audio_refinery.app.save_settings"),
            patch("audio_refinery.app.suite_config.save_last_directory"),
            patch("audio_refinery.app.ui_common.install_optional_dependency") as offer,
            patch.object(AudioRefineryApp, "_start_worker") as start_worker,
        ):
            app.start_processing()

        offer.assert_called_once()
        parent, requirement = offer.call_args.args
        assert parent is app.root
        assert requirement is optional_deps.RNNOISE
        assert offer.call_args.kwargs["on_ready"] == app.start_processing
        start_worker.assert_not_called()
        assert [c.args[0] for c in mb.showerror.call_args_list] == []

    def test_a_missing_dpdfnet_offers_its_own_install(
        self,
        app: AudioRefineryApp,
        audio_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The DPDFNet engine asks for the DPDFNet extra, not RNNoise's."""
        from audio_suite_shared import optional_deps
        from noise_reduction.core.models import DPDFNET_ENGINE, NoiseReductionParams

        monkeypatch.setitem(sys.modules, "dpdfnet", None)
        app.config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_broadband=True, broadband_engine=DPDFNET_ENGINE
            ),
        )

        with (
            patch("audio_refinery.app.messagebox") as mb,
            patch("audio_refinery.app.save_settings"),
            patch("audio_refinery.app.suite_config.save_last_directory"),
            patch("audio_refinery.app.ui_common.install_optional_dependency") as offer,
            patch.object(AudioRefineryApp, "_start_worker") as start_worker,
        ):
            app.start_processing()

        offer.assert_called_once()
        parent, requirement = offer.call_args.args
        assert parent is app.root
        assert requirement is optional_deps.DPDFNET
        assert offer.call_args.kwargs["on_ready"] == app.start_processing
        start_worker.assert_not_called()
        assert [c.args[0] for c in mb.showerror.call_args_list] == []

    def test_an_unknown_engine_shows_an_error_not_an_install(
        self,
        app: AudioRefineryApp,
        audio_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """An unknown engine is refused by name, never silently installed or run."""
        from noise_reduction.core.models import NoiseReductionParams

        app.config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_broadband=True, broadband_engine="magic"
            ),
        )

        with (
            patch("audio_refinery.app.messagebox") as mb,
            patch("audio_refinery.app.save_settings"),
            patch("audio_refinery.app.suite_config.save_last_directory"),
            patch("audio_refinery.app.ui_common.install_optional_dependency") as offer,
            patch.object(AudioRefineryApp, "_start_worker") as start_worker,
        ):
            app.start_processing()

        offer.assert_not_called()
        start_worker.assert_not_called()
        mb.showerror.assert_called_once()
        assert mb.showerror.call_args.args[0] == "Invalid Engine"
        assert "broadband_engine" in mb.showerror.call_args.args[1]

    def test_eq_only_passes_stage_validation(
        self, app: AudioRefineryApp, audio_dir: Path
    ) -> None:
        """F-S1 follow-up: EQ alone is a run, not "no stages selected"."""
        mb = self._start(
            app,
            StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=False,
                eq=True,
            ),
        )
        titles = [c.args[0] for c in mb.showerror.call_args_list]
        assert "No Stages Selected" not in titles
        mb._start_worker.assert_called_once()


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture()
def real_app(app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(
        "audio_refinery.app.suite_config.load_last_directory", lambda: ""
    )
    # The window's <Configure> handler saves its geometry through the shared
    # config, which the suite's guard refuses to let a test write for real
    # (2026-12-10, phase 2b).
    monkeypatch.setattr(
        "audio_suite_shared.suite_config.save_value", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(sys, "argv", ["audio_refinery"])
    # Fresh settings so no stale stage config leaks into the assertions.
    from audio_refinery.core.models import StageConfig

    monkeypatch.setattr("audio_refinery.app.load_settings", lambda: StageConfig())
    return AudioRefineryApp(app_root)


class TestRealAppConstructionD3:
    def test_full_ui_builds_and_wires_vars(self, real_app: Any) -> None:
        app = real_app
        assert app.start_btn is not None
        assert app.source_path.get() == ""
        assert app.run_mode.get() in {"Dry Run", "Live Update"}
        assert app.config is not None
        assert len(app.slot_vars) == ar_mod.DEFAULT_MAX_WORKERS
        assert app._registry is None

    def test_thread_safe_slot_var_routes_set_to_main_thread(
        self, app_root: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The wrapper schedules on a *dedicated* toplevel, never the session
        shared root: a bare ``root.after = MagicMock()`` on the shared root
        once leaked for the rest of the session and disabled every later
        tkinter timer dispatched inside another test's modal wait_window
        (TestShowMessage then blocked forever)."""
        t_var = tk.StringVar(app_root, value="IDLE")
        wrapper = ThreadSafeSlotVar(app_root, t_var)
        after_mock = MagicMock()
        monkeypatch.setattr(app_root, "after", after_mock)

        wrapper.set("Busy")

        call = after_mock.call_args
        assert call is not None
        assert call.args[0] == 0
        assert call.args[1] == t_var.set  # scheduled with the plain var setter
        assert call.args[2] == "Busy"
        assert t_var.get() == "IDLE"  # not applied until the main loop runs it

    def test_a_preset_carries_the_dynamics_pair_onto_the_panel(
        self, real_app: Any
    ) -> None:
        """A restored pair must also be what the panel shows (F-S2).

        The stage is the run's, but the panel is the only place a user can see
        which compressor and limiter that run will use, so a preset load that
        left the previous values on screen would hide the restored pair.
        """
        app = real_app
        app._apply_preset(
            {
                "dynamics": True,
                "compressor_params": {
                    "threshold_db": -30.0,
                    "ratio": 3.0,
                    "attack_ms": 8.0,
                    "release_ms": 150.0,
                    "makeup_db": 1.5,
                },
                "limiter_params": {
                    "ceiling_dbtp": -2.0,
                    "lookahead_ms": 4.0,
                    "release_ms": 120.0,
                },
            }
        )

        assert app.config.dynamics is True
        assert app.config.compressor_params.threshold_db == -30.0
        assert app.config.limiter_params.ceiling_dbtp == -2.0
        entries = app._setup_state["dynamics_entries"]
        assert entries["threshold_db"].get() == "-30"
        assert entries["ratio"].get() == "3"
        assert entries["ceiling_dbtp"].get() == "-2"

    def test_a_driver_launch_shows_the_neural_engine_on_the_panel(
        self, real_app: Any
    ) -> None:
        """The engine and blend a Driver run passes are what the panel shows.

        ``--broadband-engine``/``--denoise-amount`` assign the params and then
        re-sync through the panel's own variables, so the engine selector, the
        amount control and the visible control group all follow the run rather
        than the panel's construction-time defaults.
        """
        app = real_app
        app.config.noise_reduction_params.reduce_broadband = True
        app.config.noise_reduction_params.broadband_engine = "rnnoise"
        app.config.noise_reduction_params.neural_amount = 0.55
        app.config.noise_reduction_params.allow_16bit_output = True

        app._sync_noise_panel()

        widgets = app._setup_state["noise_widgets"]
        assert widgets["engine"].get() == "rnnoise"
        assert widgets["amount"].get() == 55
        assert widgets["allow_wide"].get() is True
        assert widgets["neural_frame"].winfo_manager() == "pack"
        assert widgets["allow_row"].winfo_manager() == "pack"
        assert widgets["spectral_frame"].winfo_manager() == ""
        assert app.config.noise_reduction_params.neural_amount == pytest.approx(0.55)
        assert app.config.noise_reduction_params.allow_16bit_output is True

    def test_a_driver_launch_shows_dpdfnet_and_hides_the_rnnoise_opt_in(
        self, real_app: Any
    ) -> None:
        app = real_app
        app.config.noise_reduction_params.reduce_broadband = True
        app.config.noise_reduction_params.broadband_engine = "dpdfnet"
        app._sync_noise_panel()

        widgets = app._setup_state["noise_widgets"]
        assert widgets["engine"].get() == "dpdfnet"
        assert widgets["neural_frame"].winfo_manager() == "pack"
        assert widgets["allow_row"].winfo_manager() == ""
        assert widgets["dpdfnet_note"].winfo_manager() == "pack"
        assert widgets["spectral_frame"].winfo_manager() == ""

    def test_the_launch_flags_reach_the_panel_through_one_update(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A Driver launch configures the stage and the panel the same way.

        The Driver passes ``--broadband-engine``/``--denoise-amount``/
        ``--allow-16bit-output`` to this GUI, so ``_apply_cli_args`` is a
        pre-fill route of its own: it assigns the params and re-syncs through the
        panel's variables, which is the one update function the edit handler
        also runs.  A launch that skipped the sync showed the construction-time
        spectral engine while the run used the model (2.8.0).
        """
        app = real_app
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "refine",
                "--stages",
                "reduce_noise",
                "--reduce-broadband",
                "--broadband-engine",
                "rnnoise",
                "--denoise-amount",
                "55",
                "--allow-16bit-output",
            ],
        )

        app._apply_cli_args()

        params = app.config.noise_reduction_params
        assert params.broadband_engine == "rnnoise"
        assert params.neural_amount == pytest.approx(0.55)
        assert params.allow_16bit_output is True
        widgets = app._setup_state["noise_widgets"]
        assert widgets["engine"].get() == "rnnoise"
        assert widgets["amount"].get() == 55
        assert widgets["allow_wide"].get() is True
        assert widgets["broadband"].get() is True
        stage_vars = app._setup_state["stage_vars"]
        assert stage_vars["reduce_noise"].get() is True
        assert stage_vars["declick"].get() is False
        assert stage_vars["trim"].get() is False
        assert stage_vars["enhance"].get() is False
        assert stage_vars["normalise"].get() is False

    def test_a_bare_launch_keeps_the_restored_stages_and_noise_switches(
        self, app_root: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A window opened with no flags must run the settings it restored.

        ``_apply_cli_args`` used to write every parser default into the config
        after the panel was built from the saved file: the boxes showed the
        saved Noise Reduction stage while the run executed declick, trim and
        normalise with broadband off.
        """
        restored = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
        )
        restored.noise_reduction_params = NoiseReductionParams(
            reduce_hum=False,
            reduce_broadband=True,
            broadband_engine="dpdfnet",
            neural_amount=1.0,
        )
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.save_value", lambda *args, **kwargs: None
        )
        monkeypatch.setattr(sys, "argv", ["audio_refinery"])
        monkeypatch.setattr("audio_refinery.app.load_settings", lambda: restored)

        app = AudioRefineryApp(app_root)
        app._apply_cli_args()

        assert app.config.declick is False
        assert app.config.trim is False
        assert app.config.enhance is False
        assert app.config.normalise is False
        assert app.config.reduce_noise is True
        params = app.config.noise_reduction_params
        assert params.reduce_hum is False
        assert params.reduce_broadband is True
        assert params.broadband_engine == "dpdfnet"
        assert params.neural_amount == pytest.approx(1.0)
        stage_vars = app._setup_state["stage_vars"]
        assert stage_vars["declick"].get() is False
        assert stage_vars["trim"].get() is False
        assert stage_vars["enhance"].get() is False
        assert stage_vars["normalise"].get() is False
        assert stage_vars["reduce_noise"].get() is True
        widgets = app._setup_state["noise_widgets"]
        assert widgets["hum_enabled"].get() is False
        assert widgets["broadband"].get() is True
        assert widgets["engine"].get() == "dpdfnet"
        assert widgets["amount"].get() == 100

    def test_named_cli_flags_override_only_what_they_name(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A launch with --source --stages must not reset unrelated settings."""
        app = real_app
        app.config.trim_params.threshold = -42
        app.config.normalise_params.target_lufs = -16.0
        app.config.noise_reduction_params.neural_amount = 0.7
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "refine",
                "--stages",
                "reduce_noise",
                "--reduce-broadband",
                "--broadband-engine",
                "dpdfnet",
            ],
        )

        app._apply_cli_args()

        assert app.config.declick is False
        assert app.config.trim is False
        assert app.config.enhance is False
        assert app.config.normalise is False
        assert app.config.reduce_noise is True
        assert app.config.trim_params.threshold == -42
        assert app.config.normalise_params.target_lufs == -16.0
        params = app.config.noise_reduction_params
        assert params.reduce_hum is False
        assert params.reduce_broadband is True
        assert params.broadband_engine == "dpdfnet"
        assert params.neural_amount == pytest.approx(0.7)
        widgets = app._setup_state["noise_widgets"]
        assert widgets["broadband"].get() is True
        assert widgets["engine"].get() == "dpdfnet"
        assert widgets["amount"].get() == 70
        assert app._setup_state["stage_vars"]["reduce_noise"].get() is True

    def test_stages_flag_clears_saved_eq_and_dynamics(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = real_app
        app.config.eq = True
        app.config.dynamics = True
        monkeypatch.setattr(sys, "argv", ["refine", "--stages", "declick"])

        app._apply_cli_args()

        assert app.config.declick is True
        assert app.config.eq is False
        assert app.config.dynamics is False
        stage_vars = app._setup_state["stage_vars"]
        assert stage_vars["declick"].get() is True
        assert stage_vars["eq"].get() is False
        assert stage_vars["dynamics"].get() is False

    def test_a_noise_override_keeps_unnamed_saved_values(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--no-hum-auto and --noise-start must not reset saved neighbours."""
        app = real_app
        params = app.config.noise_reduction_params
        params.hum_auto = True
        params.hum_frequency = 50
        params.profile_auto = True
        params.noise_start_ms = 0
        params.noise_end_ms = 750
        monkeypatch.setattr(
            sys, "argv", ["refine", "--no-hum-auto", "--noise-start", "300"]
        )

        app._apply_cli_args()

        assert params.hum_auto is False
        assert params.hum_frequency == 50
        assert params.profile_auto is False
        assert params.noise_start_ms == 300
        assert params.noise_end_ms == 750

    def test_profile_auto_flag_keeps_saved_bounds(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = real_app
        params = app.config.noise_reduction_params
        params.profile_auto = False
        params.noise_start_ms = 100
        params.noise_end_ms = 600
        monkeypatch.setattr(sys, "argv", ["refine", "--profile-auto"])

        app._apply_cli_args()

        assert params.profile_auto is True
        assert params.noise_start_ms == 100
        assert params.noise_end_ms == 600

    def test_a_dynamics_flag_implies_the_stage_and_keeps_saved_values(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = real_app
        app.config.dynamics = False
        app.config.compressor_params = replace(
            app.config.compressor_params, threshold_db=-25.0
        )
        monkeypatch.setattr(sys, "argv", ["refine", "--comp-ratio", "3"])

        app._apply_cli_args()

        assert app.config.dynamics is True
        assert app.config.compressor_params.ratio == pytest.approx(3.0)
        assert app.config.compressor_params.threshold_db == pytest.approx(-25.0)

    def test_eq_band_implies_the_stage_after_stages_and_keeps_the_rest(
        self, real_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = real_app
        app.config.eq = False
        app.config.trim_params.threshold = -42
        monkeypatch.setattr(
            sys,
            "argv",
            ["refine", "--stages", "declick", "--eq-band", "peaking,1000,3,1"],
        )

        app._apply_cli_args()

        assert app.config.declick is True
        assert app.config.eq is True
        assert len(app.config.eq_params.bands) == 1
        assert app.config.trim_params.threshold == -42

    def test_a_preset_pre_fill_shows_the_16_bit_opt_in(self, real_app: Any) -> None:
        """A stored opt-in reaches the panel through the panel's own variable.

        The preset writes the params directly, so the pre-fill has to carry the
        value back into the widget the edit handler owns - otherwise a saved
        neural run opens with the downmix looking forbidden while the run allows
        it.
        """
        app = real_app
        app._apply_preset({"allow_16bit_output": True})

        app._sync_noise_panel()

        widgets = app._setup_state["noise_widgets"]
        assert widgets["allow_wide"].get() is True
        assert app.config.noise_reduction_params.allow_16bit_output is True

    def test_a_legacy_neural_preset_reads_and_saves_as_rnnoise(
        self, real_app: Any
    ) -> None:
        """A stored legacy engine is normalised in the config and the payload."""
        app = real_app

        app._apply_preset({"broadband_engine": "neural"})

        assert app.config.noise_reduction_params.broadband_engine == "rnnoise"
        assert app._collect_settings()["broadband_engine"] == "rnnoise"

    def test_a_driver_hum_override_shows_on_the_panel(self, real_app: Any) -> None:
        """A Driver's --hum-frequency must show as the override, not as Auto."""
        app = real_app
        app.config.noise_reduction_params.hum_auto = False
        app.config.noise_reduction_params.hum_frequency = 50

        app._sync_noise_panel()

        widgets = app._setup_state["noise_widgets"]
        assert widgets["hum"].get() == "50"
        assert app.config.noise_reduction_params.hum_auto is False
        assert app.config.noise_reduction_params.hum_frequency == 50

    def test_a_driver_manual_region_shows_on_the_profile_panel(
        self, real_app: Any
    ) -> None:
        """A Driver's --noise-start must show as the override, not as Auto."""
        app = real_app
        app.config.noise_reduction_params.profile_auto = False

        app._sync_noise_panel()

        widgets = app._setup_state["noise_widgets"]
        assert widgets["profile"].get() is False

        app.config.noise_reduction_params.profile_auto = True
        app._sync_noise_panel()
        assert widgets["profile"].get() is True

    def test_preset_collect_and_apply_roundtrip(self, real_app: Any) -> None:
        app = real_app
        app._apply_preset(
            {
                "declick": True,
                "enhance": True,
                "threshold": -45,
                "target_lufs": -14,
                "reverse": True,
                "karaoke": True,
                "karaoke_strength": 0.4,
                "phaser": True,
                "flanger": True,
                "chorus": True,
            }
        )
        assert app.config.declick is True
        assert app.config.enhance is True
        assert app.config.trim_params.threshold == -45
        assert app.config.normalise_params.target_lufs == -14
        assert app.config.enhance_params.reverse is True
        assert app.config.enhance_params.karaoke is True
        assert app.config.enhance_params.karaoke_strength == 0.4
        assert app.config.enhance_params.phaser is True
        assert app.config.enhance_params.flanger is True
        assert app.config.enhance_params.chorus is True

    def test_collect_settings_includes_effect_fields(self, real_app: Any) -> None:
        """Sprint 1: the saved-preset payload must round-trip the effects."""
        app = real_app
        ep = app.config.enhance_params
        ep.reverse = True
        ep.karaoke = True
        ep.karaoke_strength = 0.3
        ep.phaser = True
        ep.flanger = True
        ep.chorus = True

        settings = app._collect_settings()

        assert settings["reverse"] is True
        assert settings["karaoke"] is True
        assert settings["karaoke_strength"] == 0.3
        assert settings["phaser"] is True
        assert settings["flanger"] is True
        assert settings["chorus"] is True


class TestApplyPresetRefreshesEnhancerEditor:
    """A loaded preset must move the Custom DSP editor's live controls.

    The editor's values are the source for every later edit, so a stale copy
    would rewrite the loaded preset back into the config on the next slider
    move — and the visible controls would disagree with what the pipeline runs.
    """

    def test_editor_controls_follow_a_loaded_preset(self, real_app: Any) -> None:
        app = real_app
        panel = app._setup_state["dsp_panel"]
        panel.open()
        try:
            app._apply_preset({"preset": "Custom", "compressor_ratio": 8.25})

            var = panel.variable("compressor_ratio")
            assert var is not None
            assert var.get() == pytest.approx(8.25)
            assert app._setup_state["preset_var"].get() == "Custom"
            assert app.config.enhance_params.compressor_ratio == 8.25
        finally:
            panel.close()


class TestStartGuardsD3:
    def _shell(self) -> Any:
        app = object.__new__(AudioRefineryApp)
        app.root = MagicMock()
        app.source_path = MagicMock()
        app.output_path = MagicMock()
        app.run_mode = MagicMock()
        app.overall_status = MagicMock()
        app.notebook = MagicMock()
        app.start_btn = MagicMock()
        app.processing_frame = MagicMock()
        app.file_listbox = MagicMock()
        app.progress = MagicMock()
        app._registry = None
        app._last_source_dir = ""
        app._in_place = False
        app.recursive = MagicMock()
        app.recursive.get.return_value = False
        app._run_recursive = False
        app.clear_logs_var = MagicMock()
        app.clear_logs_var.get.return_value = False
        app._launched_from_driver = False
        return app

    def test_missing_source_shows_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        app = self._shell()
        dialogs = MagicMock()
        monkeypatch.setattr("audio_refinery.app.messagebox", dialogs)
        app.source_path.get.return_value = ""
        app.config = StageConfig(
            declick=True, trim=True, enhance=True, normalise=True, reduce_noise=True
        )

        app.start_processing()

        dialogs.showerror.assert_called_once()

    def test_the_dry_run_mode_reaches_the_config_the_pipeline_runs(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A window in Dry Run must hand the pipeline a dry-run config.

        The mode only reached ``_run_was_dry_run``, so every standalone Dry Run
        rewrote the files it promised to preview (a Master Driver launch is the
        same defect through the CLI).
        """
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.registry import CompletionRegistry

        start_worker = MagicMock()
        monkeypatch.setattr(AudioRefineryApp, "_start_worker", start_worker)
        monkeypatch.setattr("audio_refinery.app.messagebox", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.suite_config.save_last_directory", MagicMock()
        )
        monkeypatch.setattr("audio_refinery.app.suite_config.save_value", MagicMock())
        monkeypatch.setattr("audio_refinery.app.save_settings", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.audio_playback.peek_first_audio", lambda *_a: None
        )
        monkeypatch.setattr("audio_refinery.app.run_pipeline", MagicMock())
        app = self._shell()
        app.clear_audition = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        (tmp_path / "a.wav").write_bytes(b"\x00" * 8)
        app.source_path.get.return_value = str(tmp_path)
        app.output_path.get.return_value = str(out_dir)
        app.run_mode.get.return_value = "Dry Run"
        app.config = StageConfig(
            declick=True, trim=False, enhance=False, normalise=False, dry_run=False
        )
        app._registry = CompletionRegistry(tmp_path)

        app.start_processing()

        assert app._run_was_dry_run is True
        assert app.config.dry_run is True
        start_worker.assert_called_once_with(app._run, (tmp_path, out_dir))

    def test_nonexistent_source_shows_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = self._shell()
        dialogs = MagicMock()
        monkeypatch.setattr("audio_refinery.app.messagebox", dialogs)
        app.source_path.get.return_value = "D:/definitely_not_a_dir"
        app.config = StageConfig(
            declick=True, trim=True, enhance=True, normalise=True, reduce_noise=True
        )

        app.start_processing()

        dialogs.showerror.assert_called_once()

    def test_no_stage_selected_shows_error(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Every stage off is refused before any folder work starts.

        The config is the dataclass the window really holds: a ``MagicMock``
        answers the unset ``eq``/``dynamics`` fields with truthy children, so
        ``has_active_stage`` returned ``True`` and the test passed on whichever
        dialog came next instead of this one.
        """
        app = self._shell()
        dialogs = MagicMock()
        monkeypatch.setattr("audio_refinery.app.messagebox", dialogs)
        app.source_path.get.return_value = str(tmp_path)
        (tmp_path / "a.wav").write_bytes(b"\x00" * 8)
        app.config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=False,
            eq=False,
            dynamics=False,
        )

        app.start_processing()

        dialogs.showerror.assert_called_once()
        assert dialogs.showerror.call_args.args[0] == "No Stages Selected"

    def test_invalid_output_dir_shows_error(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A non-existent output folder is refused by name.

        The config is real: a ``MagicMock`` answers ``neural_selected()`` with
        truthy, so a host without the model was asked to install it first and
        the output guard never ran.
        """
        app = self._shell()
        dialogs = MagicMock()
        monkeypatch.setattr("audio_refinery.app.messagebox", dialogs)
        app.source_path.get.return_value = str(tmp_path)
        (tmp_path / "a.wav").write_bytes(b"\x00" * 8)
        app.config = StageConfig(
            declick=True, trim=True, enhance=True, normalise=True, reduce_noise=True
        )
        app.output_path.get.return_value = "D:/no_such_output_dir"

        app.start_processing()

        dialogs.showerror.assert_called_once()
        assert dialogs.showerror.call_args.args[0] == "Output Not Found"

    def test_valid_start_threads_pipeline_with_audition(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        start_worker = MagicMock()
        monkeypatch.setattr(AudioRefineryApp, "_start_worker", start_worker)
        monkeypatch.setattr("audio_refinery.app.messagebox", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.suite_config.save_last_directory", MagicMock()
        )
        monkeypatch.setattr("audio_refinery.app.suite_config.save_value", MagicMock())
        monkeypatch.setattr("audio_refinery.app.save_settings", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.audio_playback.peek_first_audio",
            lambda *_a: None,
        )
        monkeypatch.setattr("audio_refinery.app.run_pipeline", lambda **_k: None)
        app = self._shell()
        app.clear_audition = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app.folder_path = app.source_path
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        (tmp_path / "a.wav").write_bytes(b"\x00" * 8)
        app.source_path.get.return_value = str(tmp_path)
        app.output_path.get.return_value = str(out_dir)
        app.run_mode.get.return_value = "Dry Run"
        app.config = StageConfig(
            declick=True, trim=True, enhance=True, normalise=True, reduce_noise=True
        )
        from audio_refinery.core.registry import CompletionRegistry

        app._registry = CompletionRegistry(tmp_path)

        app.start_processing()

        args, _kwargs = start_worker.call_args
        assert args[0].__name__ == "_run"
        assert app._run_was_dry_run is True
        assert app._in_place is False, "output dir is a separate folder"
        app.clear_audition.assert_called_once_with()


class TestClearLogsStandalone:
    """Changed in 4.1.0: the standalone Clear Logs option removes the old report."""

    def _ready_app(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        *,
        clear_logs: bool,
    ) -> tuple[Any, Path, Path, MagicMock]:
        from audio_refinery.core.registry import CompletionRegistry

        start_worker = MagicMock()
        monkeypatch.setattr(AudioRefineryApp, "_start_worker", start_worker)
        monkeypatch.setattr("audio_refinery.app.messagebox", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.suite_config.save_last_directory", MagicMock()
        )
        monkeypatch.setattr("audio_refinery.app.suite_config.save_value", MagicMock())
        monkeypatch.setattr("audio_refinery.app.save_settings", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.audio_playback.peek_first_audio", lambda *_a: None
        )
        app = TestStartGuardsD3()._shell()
        clear_var = MagicMock()
        clear_var.get.return_value = clear_logs
        app.clear_logs_var = clear_var
        app.clear_audition = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app.folder_path = app.source_path
        source = tmp_path / "src"
        source.mkdir(exist_ok=True)
        (source / "a.wav").write_bytes(b"\x00" * 8)
        out = tmp_path / "out"
        out.mkdir(exist_ok=True)
        app.source_path.get.return_value = str(source)
        app.output_path.get.return_value = str(out)
        app.run_mode.get.return_value = "Dry Run"
        app.config = StageConfig(
            declick=True, trim=False, enhance=False, normalise=False
        )
        app._registry = CompletionRegistry(source)
        app._last_source_dir = str(source)
        return app, out, source, start_worker

    def test_clear_logs_deletes_the_previous_report_and_keeps_other_files(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        app, out, _source, start_worker = self._ready_app(
            monkeypatch, tmp_path, clear_logs=True
        )
        old_report = out / "refinery_log.txt"
        old_report.write_text("stale report", encoding="utf-8")
        notes = out / "notes.txt"
        notes.write_text("keep me", encoding="utf-8")

        app.start_processing()

        assert not old_report.exists()
        assert notes.read_text(encoding="utf-8") == "keep me"
        assert app._log_path == str(out / "refinery_log.txt")
        start_worker.assert_called_once()

    def test_unticked_clear_logs_keeps_the_previous_report(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        app, out, _source, start_worker = self._ready_app(
            monkeypatch, tmp_path, clear_logs=False
        )
        old_report = out / "refinery_log.txt"
        old_report.write_text("keep this report", encoding="utf-8")

        app.start_processing()

        assert old_report.read_text(encoding="utf-8") == "keep this report"
        start_worker.assert_called_once()

    def test_a_driver_launched_child_leaves_the_report_to_the_driver(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        app, out, _source, start_worker = self._ready_app(
            monkeypatch, tmp_path, clear_logs=True
        )
        app._launched_from_driver = True
        old_report = out / "refinery_log.txt"
        old_report.write_text("driver owns this report", encoding="utf-8")

        app.start_processing()

        assert old_report.read_text(encoding="utf-8") == "driver owns this report"
        start_worker.assert_called_once()

    def test_a_failed_delete_is_logged_and_not_raised(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        def refuse(self: Path, missing_ok: bool = False) -> None:
            raise PermissionError("file is in use")

        monkeypatch.setattr(Path, "unlink", refuse)
        with caplog.at_level(logging.WARNING, logger="audio_refinery.app"):
            ar_mod._clear_run_log(tmp_path)

        assert "could not delete" in caplog.text


class TestRunThreadD3:
    def test_run_thread_passes_registry_and_config(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        app = object.__new__(AudioRefineryApp)
        app.root = MagicMock()
        calls: dict[str, Any] = {}

        def fake_run_pipeline(**kwargs: Any) -> None:
            calls.update(kwargs)

        import audio_refinery.core.file_processor as core  # noqa: F401

        # run_pipeline is imported into app.py at module level, so the
        # importing module's binding is the one to patch (AGENTS.md rule).
        monkeypatch.setattr("audio_refinery.app.run_pipeline", fake_run_pipeline)
        from audio_refinery.core.registry import CompletionRegistry

        registry = CompletionRegistry(tmp_path)
        app._registry = registry
        app.config = MagicMock()
        app._safe_slot_vars = [MagicMock()]
        app.slot_queue = MagicMock()
        app._run_recursive = False

        app._run(tmp_path, tmp_path)

        assert calls["source_dir"] == tmp_path
        assert calls["output_dir"] == tmp_path
        assert calls["registry"] is registry
        assert calls["config"] is app.config
        assert calls["recursive"] is False


class TestProgressD3:
    def test_on_progress_queues_its_tick(self) -> None:
        app = object.__new__(AudioRefineryApp)
        app.root = MagicMock()
        app._ui_updates = SimpleQueue()
        app.progress = MagicMock()
        app.file_listbox = MagicMock()
        app.stats_label = MagicMock()
        app.overall_status = MagicMock()

        app._on_progress(3, 10, 2, 1, 1, "song.wav", "log")

        app.root.after.assert_not_called()
        app._dispatch_ui_message(app._ui_updates.get_nowait())
        assert app.progress.__setitem__("value", 3)
        assert app.file_listbox.insert.call_args.args[1] == "song.wav"
        app.overall_status.set.assert_called_once_with("Processing… 3/10  ✓2  ⊘1  ✗1")


# ---------------------------------------------------------------------------
# Completion seam: the processor payload must reach the handler _run binds and
# land in the report the run writes.
# ---------------------------------------------------------------------------


def _completion_shell(tmp_path: Path) -> Any:
    """Shell with only what the completion path touches."""
    app = object.__new__(AudioRefineryApp)
    app.root = MagicMock()
    app._log_path = str(tmp_path / "refinery_log.txt")
    app._out_dir = str(tmp_path)
    app._run_was_dry_run = True
    app._run_recursive = False
    app._audition_original = None
    app._audition_result = None
    app.completion_label = MagicMock()
    app.time_label = MagicMock()
    app._album_frame = MagicMock()
    app._album_tree = MagicMock()
    app._album_tree.get_children.return_value = ()
    app.overall_status = MagicMock()
    app.notebook = MagicMock()
    app.results_frame = MagicMock()
    app.start_btn = MagicMock()
    app.progress = MagicMock()
    app.file_listbox = MagicMock()
    app.stats_label = MagicMock()
    app.config = StageConfig()
    app._ui_updates = SimpleQueue()
    app.auto_end_var = MagicMock()
    app.auto_end_var.get.return_value = False
    return app


class TestCompletionSeam:
    """``run_pipeline`` publishes into the handler ``_run`` binds."""

    @staticmethod
    def _fake_worker_process(path: Path, **kwargs: Any) -> None:
        """Stand in for one pipeline file, one outcome per file."""
        from audio_refinery.core.models import FileResult, FileStatus

        outcomes = {
            "a.wav": FileStatus.DONE,
            "b.wav": FileStatus.SKIPPED,
            "c.wav": FileStatus.ERROR,
        }
        status = outcomes[path.name]
        kwargs["on_file_done"](
            FileResult(
                path=path,
                status=status,
                error="already in completion registry"
                if status == FileStatus.SKIPPED
                else "boom"
                if status == FileStatus.ERROR
                else None,
            )
        )

    def test_the_real_payload_is_written(self, tmp_path: Path) -> None:
        """Every published count reaches the report the handler writes."""
        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry

        for name in ("a.wav", "b.wav", "c.wav"):
            (tmp_path / name).write_bytes(b"")
        app = _completion_shell(tmp_path)

        with patch.object(
            file_processor,
            "_worker_process",
            side_effect=self._fake_worker_process,
        ):
            file_processor.run_pipeline(
                source_dir=tmp_path,
                output_dir=tmp_path / "out",
                config=StageConfig(dry_run=True),
                registry=CompletionRegistry(tmp_path),
                slot_vars=[MagicMock()],
                slot_queue=Queue(),
                on_progress=MagicMock(),
                on_complete=app._on_complete,
                on_error=MagicMock(),
            )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "Total: 3  Processed: 3  Succeeded: 1  Skipped: 1  Errors: 1" in report

    def test_the_report_states_a_neural_run_and_its_depth(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The report the Results tab opens carries the stage's own lines.

        The run is real: a 16-bit source goes through ``run_pipeline``, the
        model is stood in for where it would read samples, and the written
        ``refinery_log.txt`` is read back.  Reading the stage result instead
        would prove the message exists, not that it reaches the report.
        """
        import types

        import numpy as np
        from pydub import AudioSegment

        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry
        from noise_reduction.core.models import RNNOISE_ENGINE, NoiseReductionParams

        def _halve(chunk: Any, sample_rate: int) -> Any:
            return np.rint(np.asarray(chunk, dtype=np.float64) * 0.5).astype(np.int16)

        monkeypatch.setitem(sys.modules, "pyrnnoise", types.ModuleType("pyrnnoise"))
        monkeypatch.setattr("noise_reduction.core.rnnoise_engine._model_output", _halve)

        rate = 44_100
        time_axis = np.linspace(0.0, 0.4, int(rate * 0.4), endpoint=False)
        pcm = (0.4 * np.sin(2 * np.pi * 220 * time_axis) * 32767).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        app = _completion_shell(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)  # one worker slot, as the window primes it on Start

        file_processor.run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path / "out",
            config=StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
                noise_reduction_params=NoiseReductionParams(
                    reduce_broadband=True, broadband_engine=RNNOISE_ENGINE
                ),
            ),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=slot_queue,
            on_progress=MagicMock(),
            on_complete=app._on_complete,
            on_error=MagicMock(),
        )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "broadband=rnnoise" in report
        assert "16-bit output" in report

    def test_the_report_states_the_measured_mains_hum(self, tmp_path: Path) -> None:
        """What the detector measured reaches the file the Results tab opens.

        The run is real: a 60 Hz hum is exported, ``run_pipeline`` processes it
        with detection on, and the written ``refinery_log.txt`` is read back, so
        the claim is about the artefact rather than the stage message.
        """
        import numpy as np
        from pydub import AudioSegment

        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry
        from noise_reduction.core.models import NoiseReductionParams

        rate = 44_100
        time_axis = np.linspace(0.0, 2.0, rate * 2, endpoint=False)
        pcm = (0.3 * np.sin(2 * np.pi * 60 * time_axis) * 32767).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        app = _completion_shell(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)

        file_processor.run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path / "out",
            config=StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
                noise_reduction_params=NoiseReductionParams(reduce_hum=True),
            ),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=slot_queue,
            on_progress=MagicMock(),
            on_complete=app._on_complete,
            on_error=MagicMock(),
        )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "hum=on 60 Hz auto" in report

    def test_the_report_states_the_profile_window_it_measured(
        self, tmp_path: Path
    ) -> None:
        """The window the gate used reaches the file the Results tab opens."""
        import numpy as np
        from pydub import AudioSegment

        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry
        from noise_reduction.core.models import NoiseReductionParams

        rate = 44_100
        rng = np.random.default_rng(3)
        pcm = (rng.standard_normal(rate * 2) * 0.2 * 32767).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        app = _completion_shell(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)

        file_processor.run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path / "out",
            config=StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
                noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
            ),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=slot_queue,
            on_progress=MagicMock(),
            on_complete=app._on_complete,
            on_error=MagicMock(),
        )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "profile=auto" in report

    def test_the_report_states_the_hum_level_and_the_gate_measurement(
        self, tmp_path: Path
    ) -> None:
        """The written report line carries all three measurements.

        Read back from ``refinery_log.txt`` rather than from the stage's return
        value, because that file is what the Results tab opens: a measurement
        that only exists in the message never reaches the user.
        """
        import numpy as np
        from pydub import AudioSegment

        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry
        from noise_reduction.core.models import NoiseReductionParams

        rate = 44_100
        window = np.linspace(0.0, 2.0, rate * 2, endpoint=False)
        rng = np.random.default_rng(3)
        pcm = (
            (
                0.25 * np.sin(2 * np.pi * 60 * window)
                + 0.02 * rng.standard_normal(rate * 2)
            )
            * 32767
        ).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        app = _completion_shell(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)

        file_processor.run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path / "out",
            config=StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
                noise_reduction_params=NoiseReductionParams(
                    reduce_hum=True, reduce_broadband=True
                ),
            ),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=slot_queue,
            on_progress=MagicMock(),
            on_complete=app._on_complete,
            on_error=MagicMock(),
        )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "dB above floor" in report  # the hum level it measured
        assert "gate=" in report  # what the gate removed on its own
        assert "bins=" in report  # the share of bins it suppressed

    def test_the_report_warns_when_the_stage_removed_almost_nothing(
        self, tmp_path: Path
    ) -> None:
        """A written-but-unchanged file must not read as a clean one."""
        import numpy as np
        from pydub import AudioSegment

        from audio_refinery.core import file_processor
        from audio_refinery.core.registry import CompletionRegistry
        from noise_reduction.core.models import NoiseReductionParams

        rate = 44_100
        window = np.linspace(0.0, 2.0, rate * 2, endpoint=False)
        rng = np.random.default_rng(5)
        samples = np.zeros(rate * 2)
        samples[:rate] = 0.9 * np.sin(2 * np.pi * 1000 * window[:rate])
        samples[rate:] = 0.0005 * rng.standard_normal(rate)
        pcm = (samples * 32767).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        app = _completion_shell(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)

        file_processor.run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path / "out",
            config=StageConfig(
                declick=False,
                trim=False,
                enhance=False,
                normalise=False,
                reduce_noise=True,
                noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
            ),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=slot_queue,
            on_progress=MagicMock(),
            on_complete=app._on_complete,
            on_error=MagicMock(),
        )

        report = (tmp_path / "refinery_log.txt").read_text(encoding="utf-8")
        assert "WARNING: removed under 0.5 dB" in report

    @pytest.mark.parametrize(
        "field",
        [
            "total",
            "processed",
            "succeeded",
            "skipped",
            "errors",
            "duration_secs",
            "log_entries",
            "album_rows",
        ],
    )
    def test_a_missing_field_raises_and_writes_no_report(
        self, tmp_path: Path, field: str
    ) -> None:
        """A dropped field names itself and leaves no report behind."""
        app = _completion_shell(tmp_path)
        payload: dict[str, Any] = {
            "total": 3,
            "processed": 3,
            "succeeded": 1,
            "skipped": 1,
            "errors": 1,
            "duration_secs": 1.0,
            "log_entries": ["line\n"],
            "album_rows": (),
        }
        payload.pop(field)

        with pytest.raises(TypeError) as caught:
            app._on_complete(**payload)

        assert field in str(caught.value)
        assert not (tmp_path / "refinery_log.txt").exists()


class TestAlbumTable:
    """The Results tab lists the album's tracks, not just the CSV beside the log.

    The table is a widget, so this drives the real completion handler on a real
    window and reads the rows back off the tree instead of trusting the code
    that filled it.
    """

    ROWS = (
        {
            "file": "01 - Alpha.flac",
            "album_lufs": "-20.00",
            "track_lufs": "-21.00",
            "track_tp": "-8.00",
            "applied_gain_db": "-3.00",
            "limited": "no",
            "deviation_lu": "-1.00",
        },
        {
            "file": "02 - Beta.flac",
            "album_lufs": "-20.00",
            "track_lufs": "-19.50",
            "track_tp": "-0.40",
            "applied_gain_db": "-0.60",
            "limited": "yes",
            "deviation_lu": "3.00",
        },
    )

    @staticmethod
    def _complete(app: AudioRefineryApp, rows: Any, tmp_path: Path) -> None:
        """Run the real completion handler into the window's own widgets."""
        app._log_path = str(tmp_path / "refinery_log.txt")
        app._ui_updates = SimpleQueue()
        app._on_complete(
            total=2,
            processed=2,
            succeeded=2,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
            album_rows=rows,
        )
        app._poll_ui_updates()

    def test_the_album_table_shows_the_runs_tracks(
        self, real_app: Any, app_root: tk.Toplevel, tmp_path: Path
    ) -> None:
        self._complete(real_app, self.ROWS, tmp_path)
        app_root.update()

        tree = real_app._album_tree
        shown = [tree.item(item, "values") for item in tree.get_children()]
        assert [row[0] for row in shown] == ["01 - Alpha.flac", "02 - Beta.flac"]
        assert shown[1][5] == "yes"
        # The panel is in the tab's layout, not merely built: `pack` is the
        # manager a packed child reports, and an empty string means the frame is
        # not managed by any of them.
        assert real_app._album_frame.winfo_manager() == "pack"

    def test_a_multi_album_run_adds_the_folder_column(
        self, real_app: Any, app_root: tk.Toplevel, tmp_path: Path
    ) -> None:
        rows = [
            {"folder": "a", **self.ROWS[0]},
            {"folder": "b", **self.ROWS[1]},
        ]
        self._complete(real_app, rows, tmp_path)
        app_root.update()

        tree = real_app._album_tree
        assert tree["columns"][0] == "folder"
        shown = [tree.item(item, "values") for item in tree.get_children()]
        assert [row[0] for row in shown] == ["a", "b"]

    def test_a_run_without_album_mode_leaves_the_table_hidden(
        self, real_app: Any, app_root: tk.Toplevel, tmp_path: Path
    ) -> None:
        self._complete(real_app, (), tmp_path)
        app_root.update()

        assert real_app._album_tree.get_children() == ()
        assert real_app._album_frame.winfo_manager() == ""


class TestEqPresetSeam:
    """A saved preset carries the EQ rack and restores it through the engine."""

    def test_the_rack_survives_a_save_and_load(self) -> None:
        from audio_refinery.app import AudioRefineryApp
        from audio_refinery.core.models import StageConfig
        from audio_suite_shared.dsp_eq import EqBand, EqSettings

        app = object.__new__(AudioRefineryApp)
        app.config = StageConfig(
            eq=True,
            eq_params=EqSettings(bands=(EqBand("peaking", 500.0, 4.0, 1.2),)),
        )
        app._setup_state = {}

        settings = app._collect_settings()
        app.config.eq = False
        app.config.eq_params = EqSettings()
        app._apply_preset(settings)

        assert app.config.eq is True
        assert app.config.eq_params.bands == (EqBand("peaking", 500.0, 4.0, 1.2),)


class TestAnalyseNoise:
    """The panel's Analyse action reports the measurement and writes nothing."""

    @staticmethod
    def _app(tmp_path: Path, source: str) -> Any:
        app = object.__new__(AudioRefineryApp)
        app.config = StageConfig()
        app.source_path = MagicMock()
        app.source_path.get.return_value = source
        result = MagicMock()

        class _Runner:
            """The panel's runner, driven synchronously for the test."""

            def start(self, work: Any) -> None:
                result.set(work(lambda *_args: None))

        app._setup_state = {
            "noise_widgets": {"analyse_result": result},
            "noise_runner": _Runner(),
        }
        return app

    @staticmethod
    def _report(app: Any) -> str:
        return app._setup_state["noise_widgets"]["analyse_result"].set.call_args.args[0]

    def test_it_reports_the_measurement_and_writes_nothing(
        self, tmp_path: Path
    ) -> None:
        """The report is the output: no export, no new file, no registry."""
        import numpy as np
        from pydub import AudioSegment

        rate = 44_100
        window = np.linspace(0.0, 2.0, rate * 2, endpoint=False)
        rng = np.random.default_rng(3)
        pcm = (
            (
                0.3 * np.sin(2 * np.pi * 50 * window)
                + 0.01 * rng.standard_normal(rate * 2)
            )
            * 32767
        ).astype("<i2")
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(
            str(tmp_path / "song.wav"),
            format="wav",
            parameters=["-c:a", "pcm_s16le"],
        )
        before = {path.name: path.stat().st_mtime_ns for path in tmp_path.iterdir()}
        app = self._app(tmp_path, str(tmp_path))

        app._analyse_noise()

        after = {path.name: path.stat().st_mtime_ns for path in tmp_path.iterdir()}
        assert after == before
        report = self._report(app)
        assert "song.wav" in report
        assert "Hum: 50 Hz auto" in report
        assert "Noise floor:" in report
        assert "Recommended profile region:" in report
        assert "nothing was processed or written" in report

    def test_without_a_source_folder_it_asks_for_one(self, tmp_path: Path) -> None:
        app = self._app(tmp_path, "")

        app._analyse_noise()

        assert self._report(app) == "Choose a source folder first."

    def test_a_folder_with_no_audio_says_so(self, tmp_path: Path) -> None:
        app = self._app(tmp_path, str(tmp_path))

        app._analyse_noise()

        assert "No supported audio files" in self._report(app)


class TestRecursiveScope:
    """The window's scan scope is saved, snapshotted and reported (REC-3)."""

    @staticmethod
    def _shell(recursive: bool) -> Any:
        app = object.__new__(AudioRefineryApp)
        app.root = MagicMock()
        app.source_path = MagicMock()
        app.output_path = MagicMock()
        app.run_mode = MagicMock()
        app.overall_status = MagicMock()
        app.notebook = MagicMock()
        app.start_btn = MagicMock()
        app.processing_frame = MagicMock()
        app.file_listbox = MagicMock()
        app.progress = MagicMock()
        app.recursive = MagicMock()
        app.recursive.get.return_value = recursive
        app._registry = None
        app._last_source_dir = ""
        app._in_place = False
        app._run_recursive = False
        app.clear_logs_var = MagicMock()
        app.clear_logs_var.get.return_value = False
        app._launched_from_driver = False
        return app

    @staticmethod
    def _start_ready_app(
        monkeypatch: pytest.MonkeyPatch, app: Any, source: Path
    ) -> MagicMock:
        """Make start_processing reach the scan with one real audio file."""
        from audio_refinery.core.registry import CompletionRegistry

        dialogs = MagicMock()
        monkeypatch.setattr("audio_refinery.app.messagebox", dialogs)
        monkeypatch.setattr(AudioRefineryApp, "_start_worker", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.suite_config.save_last_directory", MagicMock()
        )
        monkeypatch.setattr("audio_refinery.app.suite_config.save_value", MagicMock())
        monkeypatch.setattr("audio_refinery.app.save_settings", MagicMock())
        monkeypatch.setattr(
            "audio_refinery.app.audio_playback.peek_first_audio", lambda *_a: None
        )
        app.clear_audition = MagicMock()
        app.prepare_in_place_audition = MagicMock()
        app.source_path.get.return_value = str(source)
        app.output_path.get.return_value = ""
        app.run_mode.get.return_value = "Dry Run"
        app.config = StageConfig(
            declick=True, trim=False, enhance=False, normalise=False
        )
        app._registry = CompletionRegistry(source)
        app._last_source_dir = str(source)
        return dialogs

    def test_a_root_of_album_folders_is_accepted_when_the_scope_is_on(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A flat os.listdir refused a run the scan would have completed."""
        album = tmp_path / "Album A"
        album.mkdir()
        (album / "a.wav").write_bytes(b"\x00" * 8)
        app = self._shell(True)
        dialogs = self._start_ready_app(monkeypatch, app, tmp_path)

        app.start_processing()

        dialogs.showerror.assert_not_called()
        assert app._run_recursive is True

    def test_the_saved_choice_and_the_snapshot_agree(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        (tmp_path / "a.wav").write_bytes(b"\x00" * 8)
        app = self._shell(True)
        self._start_ready_app(monkeypatch, app, tmp_path)

        app.start_processing()

        from audio_refinery import app as app_module

        app_module.suite_config.save_value.assert_called_once_with(
            "refinery_recursive", True
        )

    def test_the_flat_pre_check_still_refuses_a_folder_with_no_audio_of_its_own(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        album = tmp_path / "Album A"
        album.mkdir()
        (album / "a.wav").write_bytes(b"\x00" * 8)
        app = self._shell(False)
        dialogs = self._start_ready_app(monkeypatch, app, tmp_path)

        app.start_processing()

        dialogs.showerror.assert_called_once()
        _title, message = dialogs.showerror.call_args.args
        assert "this folder:" in message

    def test_the_report_states_the_scope_only_when_it_is_on(
        self, tmp_path: Path
    ) -> None:
        for recursive in (True, False):
            app = object.__new__(AudioRefineryApp)
            app._log_path = str(tmp_path / f"report_{recursive}.txt")
            app._run_recursive = recursive
            app._run_was_dry_run = False
            app.config = StageConfig()
            app._ui_updates = MagicMock()

            app._on_complete(
                total=0,
                processed=0,
                succeeded=0,
                skipped=0,
                errors=0,
                duration_secs=0.1,
                log_entries=[],
                album_rows=(),
            )

            text = Path(app._log_path).read_text(encoding="utf-8")
            assert ("Sub-folders: yes" in text) is recursive


class TestReadOnlyActions:
    """The window's two read-only actions are the shared core measurements.

    Changed in 3.4.0: the preview goes through the panel's runner (off the Tk
    thread, report in its own window) and the noise analysis through the shared
    report, so the Master Driver's embedded tab behaves the same way.
    """

    def test_the_preview_measures_the_windows_folder(
        self, parent: tk.Frame, tmp_path: Path
    ) -> None:
        from pydub import AudioSegment

        AudioSegment.silent(duration=1000).export(
            str(tmp_path / "01 - Track.wav"), format="wav"
        )
        app = object.__new__(AudioRefineryApp)
        app.source_path = tk.StringVar(master=parent, value=str(tmp_path))
        app.recursive = tk.BooleanVar(master=parent, value=DEFAULT_RECURSIVE_SCAN)
        app.config = StageConfig()
        app.config.trim = True
        app.config.auto_stages = ("trim",)
        reports: list[str] = []

        class _Runner:
            def start(self, work: Any) -> None:
                reports.append(work(lambda *_args: None))

        app._setup_state = {"preview_runner": _Runner()}

        app._preview_best_audio()

        assert reports and "01 - Track.wav (measured " in reports[0]
