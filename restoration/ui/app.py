# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
"""Tkinter window for the Restoration (declip) tool.

Built on ``SuiteApp`` — the suite's one window shell — so the notebook, the
Processing and Results tabs, the run report and the worker hand-off are the
shell's, and this module supplies the declip settings panel, the run and its
wording.  The before/after audition row is the shell's ``audition_row``: the
run rewrites its sources in place, so Play Original keeps the snapshot the
mixin takes before the batch starts.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.
Changed in 2.9.0: the window adopts ``SuiteApp`` (C1 stage 2, D34).  Its two
one-line tab delegates are gone, the run writes a report View Log can open, and
the worker publishes through the shell's queue instead of marshalling with
``root.after``; the run's settings are snapshotted on the Tk thread so the
worker reads no Tk variable.
Changed in 2.9.0: the preset trio (select, save, delete) is the shell's,
so this window keeps only its own settings mapping (D58).
Changed in 3.0.0: the Repair mode selector and the de-crackle settings
join the preset and the driver handshake, and the run dispatches through
``run_restoration`` (F-M4 order #6).
Changed in 3.2.0: the saved sub-folder scope and its report line (REC-2).
Changed in 3.6.0: the window edits an ordered stage chain, keeps named chain
presets, and runs a pure diagnosis whose recommendations wait for
confirmation (WP-3).  The folder scan runs on the shell's worker thread and
its result returns through the shell's queue and poller, so the window stays
responsive while it scans.  The diagnosis controller and renderer live in
``restoration.ui.diagnosis`` and reach the window through the typed
``DiagnosisHost`` protocol.

Changed in 4.1.0: all nine settings read from the shared preference store and
save on user edit; driver flags are run-only overrides (W4-1).  The Setup tab
uses the flat, shared controls and the ordered stage editor, chain presets are
removed, and a fresh window starts with an empty stage list (Mode only).
"""
# Changed in 3.3.1: the Setup tab says what a run does.

from __future__ import annotations

import logging
import os
import tkinter as tk
from collections.abc import Sequence
from dataclasses import replace
from queue import Queue
from tkinter import messagebox
from typing import Any, ClassVar

from audio_suite_shared import suite_config as _suite_config
from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS

# Changed in 3.4.0: the GUI run opens the undo batch Undo This Run reverts.
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.constants import (
    DEFAULT_MAX_WORKERS,
    DEFAULT_RECURSIVE_SCAN,
)
from audio_suite_shared.exceptions import AudioConfigurationError
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.styles import bootstrap_theme
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.thread_safe_slot_var import make_safe_slot_vars

from ..core import parameters
from ..core.chain import (
    Stage,
    stage_from_dict,
    stages_from_names,
    validate_chain,
)
from ..core.file_processor import (
    CHAIN_OPERATION,
    DECRACKLE_OPERATION,
    DEREVERB_OPERATION,
    TAG_OPERATION,
    WOW_OPERATION,
    run_restoration,
)
from ..utils import cli_args
from ..utils import config as restoration_config
from . import rows as restoration_rows
from . import setup_tab
from .diagnosis import DiagnosisController

logger = logging.getLogger(__name__)

DRY_RUN = "Dry Run"
LIVE_UPDATE = "Live Update"
DRIVER_TOOL_ID = "restoration"

#: The report a run leaves beside the folder it repaired; View Log opens it.
RUN_REPORT_DRY_RUN = "restoration_dry_run_log.txt"
RUN_REPORT_LIVE = "restoration_sync_log.txt"


def _spec_error(pairs: Sequence[tuple[ParameterSpec, object]]) -> str | None:
    """Return the first shared-slider error for *pairs*, or None."""
    for spec, value in pairs:
        error = parameters.slider_value_error(spec, value)
        if error:
            return error
    return None


def _stage_spec_checks(stage: Stage) -> tuple[tuple[ParameterSpec, object], ...]:
    """Return the shared slider specs and stored values the stage mode uses."""
    if stage.mode == "declip":
        return (
            (parameters.THRESHOLD, stage.threshold),
            (parameters.MAX_RUN, stage.max_run_ms),
        )
    if stage.mode == "decrackle":
        return (
            (parameters.CRACKLE_RATIO, stage.crackle_ratio),
            (parameters.CRACKLE_MAX_MS, stage.crackle_max_ms),
        )
    if stage.mode == "wowflutter":
        return ((parameters.WOW_DRIFT, stage.wow_drift_cents),)
    return ((parameters.DEREVERB_RT60, stage.dereverb_rt60),)


class RestorationApp(SuiteApp):
    """Restoration (declip) application window."""

    title = "Restoration (Declip)"
    window_key = "restoration_window"
    program_name = DRIVER_TOOL_ID
    #: Kept for the guide registry's scan; the shell reads ``guide_name``.
    HELP_GUIDE = "Restoration_User_Guide.docx"
    guide_name = HELP_GUIDE
    completion_text = "Declip Complete!"
    #: Every file the run visits is attempted and the ones it rewrote are
    #: "repaired"; the report and the stats line both use that word.
    TAGGED_LABEL = "Repaired"
    processing_stats_text = "Processed: 0 | Repaired: 0 | Skipped: 0 | Errors: 0"
    #: The batch overwrites its sources, so the shared audition row can play
    #: the snapshot taken before the batch against the repaired file.
    audition_row = True

    #: Config-key prefix for the shared preset methods.  A ``ClassVar`` on the
    #: old base, so it must stay one here: an instance annotation is an
    #: incompatible override and mypy rejects it.
    PRESET_KEY_PREFIX: ClassVar[str] = DRIVER_TOOL_ID

    #: The manifest id the window has always declared; ``program_name`` above
    #: is the shell's copy of the same value.
    TOOL_ID: str = DRIVER_TOOL_ID

    #: Edits save through the preference traces; a run start saves nothing,
    #: so a driver override stays for this run only (D3, W4-1).
    SAVE_RUN_SETTINGS_ON_START: ClassVar[bool] = False

    #: Set from argv in ``__init__``.  The default keeps an ``object.__new__``
    #: test shell on the interactive (modal-warning) path.
    _launched_from_driver: bool = False
    #: Built by the shell from the Setup panel.
    _setup_frame: Any = None
    #: The run's folder and wording, snapshotted on the Tk thread by
    #: ``start_processing`` so the completion reads no Tk variable.
    _run_mode: str = ""
    _run_folder: str = ""
    _run_was_dry_run: bool = False
    #: True while the worker runs a folder scan, so a batch waits for it.
    _diagnosis_running: bool = False
    #: The Diagnose button, published by the Setup builder and disabled while a
    #: scan runs.
    diagnose_btn: tk.Button | None = None

    def __init__(self, root: tk.Tk, *, apply_argv: bool = True) -> None:
        """Build the window, its variables and its worker pool.

        Args:
            root: The Tk root the window is built in.
            apply_argv: Whether to apply the Master-Driver handshake from
                ``sys.argv``.  A direct caller passes False.
        """
        self.folder_path: tk.StringVar = tk.StringVar()
        self.run_mode: tk.StringVar = tk.StringVar(value=DRY_RUN)
        self.threshold: tk.DoubleVar = tk.DoubleVar(
            value=float(restoration_config.load_threshold())
        )
        self.max_run: tk.IntVar = tk.IntVar(
            value=int(float(restoration_config.load_max_run()))
        )
        #: The repair the run applies when the stage list is empty.
        self.mode_var: tk.StringVar = tk.StringVar(value=restoration_config.load_mode())
        self.crackle_ratio: tk.DoubleVar = tk.DoubleVar(
            value=float(restoration_config.load_crackle_ratio())
        )
        self.crackle_max: tk.DoubleVar = tk.DoubleVar(
            value=float(restoration_config.load_crackle_max_ms())
        )
        self.wow_drift: tk.DoubleVar = tk.DoubleVar(
            value=float(restoration_config.load_wow_drift())
        )
        self.dereverb_rt60: tk.DoubleVar = tk.DoubleVar(
            value=float(restoration_config.load_dereverb_rt60())
        )
        # Changed in 4.1.0: the saved stage list seeds the chain; empty means
        # Mode only and is the default on a fresh profile (W4-1).
        self.stages_var: tk.StringVar = tk.StringVar(
            value=restoration_config.load_stages()
        )
        self._chain_stages: list[Stage] = []
        saved_stages = restoration_config.load_stages()
        if saved_stages:
            try:
                self._chain_stages = list(
                    stages_from_names(
                        saved_stages,
                        threshold=float(self.threshold.get()),
                        max_run_ms=int(self.max_run.get()),
                        crackle_ratio=float(self.crackle_ratio.get()),
                        crackle_max_ms=float(self.crackle_max.get()),
                        wow_drift_cents=float(self.wow_drift.get()),
                        dereverb_rt60=float(self.dereverb_rt60.get()),
                    )
                )
            except (AudioConfigurationError, TypeError, ValueError):
                logger.warning("Ignoring unusable saved restoration stages")
        self._selected_stage: int = 0
        self.stage_list: tk.Listbox | None = None
        self.recursive: tk.BooleanVar = tk.BooleanVar(
            value=restoration_config.load_recursive()
        )

        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        # Snapshotted by start_processing on the Tk thread.
        self._run_recursive: bool = DEFAULT_RECURSIVE_SCAN

        #: The worker grid's labels.  The processor writes the thread-safe
        #: wrappers; the Tk thread draws the plain variables.
        self.slot_vars = [
            tk.StringVar(value="IDLE") for _ in range(DEFAULT_MAX_WORKERS)
        ]
        self._safe_slot_vars = make_safe_slot_vars(root, self.slot_vars)
        self.slot_queue: Queue[Any] = Queue()
        for worker in range(DEFAULT_MAX_WORKERS):
            self.slot_queue.put(worker)

        #: Where the run's report goes; blank until a run starts, which makes
        #: View Log say so instead of opening the suite log.
        self._log_path: str = ""

        self._refresh_preset_list: Any = None

        self._launched_from_driver = apply_argv and cli_args.looks_like_driver_argv()

        super().__init__(root)
        if apply_argv:
            self._apply_cli_args(cli_args.parse())

        # Installed after the CLI override, so a driver flag never saves.
        self._persist_preferences()

        self.root.update_idletasks()

        if not self.folder_path.get():
            last: str = _suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)

    # ── Shell tabs ───────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the folder, the declip settings, the presets and the start."""
        widgets: dict[str, Any] = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            run_mode=self.run_mode,
            threshold=self.threshold,
            max_run=self.max_run,
            mode=self.mode_var,
            crackle_ratio=self.crackle_ratio,
            crackle_max=self.crackle_max,
            wow_drift=self.wow_drift,
            dereverb_rt60=self.dereverb_rt60,
            recursive=self.recursive,
            chain_ui=True,
            on_stage_add=self._add_stage,
            on_stage_remove=self._remove_stage,
            on_stage_up=self._move_stage_up,
            on_stage_down=self._move_stage_down,
            on_stage_selected=self._select_stage,
            on_diagnose=self._diagnose_folder,
            on_browse=self._browse_folder,
            on_start=self.start_processing,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            preset_names=self._preset_names(),
            on_save_preset=self.store_preset,
            on_delete_preset=self.remove_preset,
            on_preset_selected=self.use_preset,
            driver_locked=self._launched_from_driver,
        )
        self._setup_frame = widgets["setup_frame"]
        self.start_btn = widgets["start_btn"]
        self._refresh_preset_list = widgets.get("refresh_preset_list")
        self.stage_list = widgets.get("stage_list")
        self.diagnose_btn = widgets.get("diagnose_btn")
        self.controls_panel = widgets["controls_panel"]
        self._refresh_stage_list()

    # ── Preferences and CLI handling ─────────────────────────────────────────

    def _persist_preferences(self) -> None:
        """Save each shared parameter when the user changes it (D3, W4-1)."""
        restoration_rows.trace_preferences(
            {
                key: getattr(self, attr)
                for key, attr in parameters.WINDOW_VARIABLES.items()
            },
            owner=self,
            flag="_restoration_preferences_traced",
        )
        if not self.__dict__.get("_mode_stage_traced"):
            self.mode_var.trace_add("write", self._sync_stage_mode)
            self._mode_stage_traced = True

    def _apply_cli_args(self, parsed: Any) -> None:
        """Apply only the settings the Master Driver's handshake gave.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the preference traces are installed
        after this method, and a run start saves nothing (D3, W4-1).

        Args:
            parsed: The per-tool ``cli_args.parse()`` dataclass.
        """
        if getattr(parsed, "live_mode_given", False) is True:
            self.run_mode.set(LIVE_UPDATE if parsed.live_mode else DRY_RUN)
        self.auto_start_var.set(bool(parsed.auto_start))
        self.auto_end_var.set(bool(parsed.auto_end))
        self.clear_logs_var.set(bool(parsed.clear_logs))
        self.parallel_var.set(bool(parsed.parallel_run))

        if not parsed.folder_path:
            return

        self.folder_path.set(parsed.folder_path)
        self._apply_tool_cli_options(parsed)
        if parsed.auto_start:
            self.root.after(1500, self.start_processing)

    def _apply_tool_cli_options(self, parsed: Any) -> None:
        """Mirror the driver flags the argv actually gave onto the controls.

        Args:
            parsed: The per-tool ``cli_args.parse()`` dataclass.
        """
        applied_controls = False
        if getattr(parsed, "threshold_given", False) is True:
            self.threshold.set(float(parsed.threshold))
            applied_controls = True
        if getattr(parsed, "run_ms_given", False) is True:
            self.max_run.set(int(round(float(parsed.run_ms))))
            applied_controls = True
        if getattr(parsed, "mode_given", False) is True:
            self.mode_var.set(parameters.normalize_mode(parsed.mode))
            applied_controls = True
        if getattr(parsed, "crackle_ratio_given", False) is True:
            self.crackle_ratio.set(float(parsed.crackle_ratio))
            applied_controls = True
        if getattr(parsed, "crackle_max_ms_given", False) is True:
            self.crackle_max.set(float(parsed.crackle_max_ms))
            applied_controls = True
        if getattr(parsed, "wow_drift_cents_given", False) is True:
            self.wow_drift.set(float(parsed.wow_drift_cents))
            applied_controls = True
        if getattr(parsed, "dereverb_rt60_given", False) is True:
            self.dereverb_rt60.set(float(parsed.dereverb_rt60))
            applied_controls = True
        if getattr(parsed, "recursive_given", False) is True:
            self.recursive.set(bool(parsed.recursive))
        stages_given = getattr(parsed, "stages_given", False) is True
        mode_given = getattr(parsed, "mode_given", False) is True
        parsed_stages = getattr(parsed, "stages", "")
        if stages_given and isinstance(parsed_stages, str):
            if parsed_stages.strip():
                try:
                    chain = stages_from_names(
                        parsed_stages,
                        threshold=float(self.threshold.get()),
                        max_run_ms=int(self.max_run.get()),
                        crackle_ratio=float(self.crackle_ratio.get()),
                        crackle_max_ms=float(self.crackle_max.get()),
                        wow_drift_cents=float(self.wow_drift.get()),
                        dereverb_rt60=float(self.dereverb_rt60.get()),
                    )
                except AudioConfigurationError as exc:
                    logger.warning("Ignoring invalid --stages: %s", exc)
                else:
                    self._set_chain(chain)
            return
        if mode_given:
            # Changed in 4.1.0: an explicit --mode without --stages runs that
            # mode alone; the saved chain is ignored for this run only and is
            # not persisted (W4-1).
            self._chain_stages = []
            self._selected_stage = 0
            self._refresh_stage_list()
            return
        if applied_controls and self.__dict__.get("_chain_stages"):
            names = [stage.mode for stage in self._chain_stages]
            try:
                rebuilt = stages_from_names(
                    names,
                    threshold=float(self.threshold.get()),
                    max_run_ms=int(self.max_run.get()),
                    crackle_ratio=float(self.crackle_ratio.get()),
                    crackle_max_ms=float(self.crackle_max.get()),
                    wow_drift_cents=float(self.wow_drift.get()),
                    dereverb_rt60=float(self.dereverb_rt60.get()),
                )
            except AudioConfigurationError as exc:
                logger.warning("Ignoring unusable saved stages: %s", exc)
            else:
                self._chain_stages = list(rebuilt)
                self._selected_stage = 0
                self._sync_controls_from_stage(rebuilt[0])
                self._refresh_stage_list()

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse_folder(self) -> None:
        """Browse for a music directory, remembering the choice."""
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )

    # ── Chain model and stage list ──────────────────────────────────────────

    def _control_stage(self) -> Stage:
        """Build a stage from the current mode and settings controls."""
        return Stage(
            mode=str(self.mode_var.get()),
            threshold=float(self.threshold.get()),
            max_run_ms=int(self.max_run.get()),
            crackle_ratio=float(self.crackle_ratio.get()),
            crackle_max_ms=float(self.crackle_max.get()),
            wow_drift_cents=float(self.wow_drift.get()),
            dereverb_rt60=float(self.dereverb_rt60.get()),
        )

    def _current_chain(self) -> list[Stage]:
        """Return the chain, or the control stage when the list is empty."""
        stages = self.__dict__.get("_chain_stages") or []
        if not stages:
            return [self._control_stage()]
        self._commit_current_stage()
        return list(stages)

    def _commit_current_stage(self) -> None:
        """Write the edited settings back to the selected stage."""
        stages = self.__dict__.get("_chain_stages")
        if not stages:
            return
        index = int(self.__dict__.get("_selected_stage", 0))
        if not 0 <= index < len(stages):
            return
        try:
            stages[index] = self._control_stage()
        except (AudioConfigurationError, TypeError, ValueError) as exc:
            logger.debug("Stage edit not yet valid: %s", exc)
        self._refresh_stage_list()

    def _sync_controls_from_stage(self, stage: Stage) -> None:
        """Load *stage* into the shared mode and settings controls."""
        self.mode_var.set(stage.mode)
        self.threshold.set(stage.threshold)
        self.max_run.set(stage.max_run_ms)
        self.crackle_ratio.set(stage.crackle_ratio)
        self.crackle_max.set(stage.crackle_max_ms)
        self.wow_drift.set(stage.wow_drift_cents)
        self.dereverb_rt60.set(stage.dereverb_rt60)

    def _sync_stage_mode(self, *_args: object) -> None:
        """Rename the selected stage when Mode changes, then redraw (W4-1)."""
        stages = self.__dict__.get("_chain_stages") or []
        index = int(self.__dict__.get("_selected_stage", 0))
        if not 0 <= index < len(stages):
            return
        mode = str(self.mode_var.get())
        if mode not in parameters.MODES or stages[index].mode == mode:
            return
        try:
            stages[index] = replace(stages[index], mode=mode)
        except AudioConfigurationError:
            return
        self._refresh_stage_list()

    def _sync_stages_var(self) -> None:
        """Mirror the chain's mode names into the saved stages text."""
        variable = self.__dict__.get("stages_var")
        if variable is None:
            return
        text = ",".join(
            stage.mode for stage in (self.__dict__.get("_chain_stages") or [])
        )
        if variable.get() != text:
            variable.set(text)

    def _refresh_stage_list(self) -> None:
        """Redraw the stage listbox from the chain model."""
        self._sync_stages_var()
        listbox = self.__dict__.get("stage_list")
        stages = self.__dict__.get("_chain_stages") or []
        if listbox is None:
            return
        try:
            restoration_rows.sync_listbox(listbox, [stage.mode for stage in stages])
            selected = int(self.__dict__.get("_selected_stage", 0))
            if 0 <= selected < len(stages):
                listbox.selection_set(selected)
                listbox.see(selected)
        except tk.TclError:
            logger.debug("Stage list unavailable while redrawing")

    def _set_chain(self, stages: Any) -> None:
        """Replace the chain model, select the first stage and redraw."""
        chain = list(stages)
        self._chain_stages = chain
        self._selected_stage = 0
        if chain:
            self._sync_controls_from_stage(chain[0])
        self._refresh_stage_list()

    def _select_stage(self, index: int) -> None:
        """Switch the settings editor to the clicked stage."""
        stages = self.__dict__.get("_chain_stages") or []
        if not 0 <= index < len(stages):
            return
        if index == self.__dict__.get("_selected_stage", 0):
            return
        self._commit_current_stage()
        self._selected_stage = index
        stages = self.__dict__.get("_chain_stages") or []
        if 0 <= index < len(stages):
            self._sync_controls_from_stage(stages[index])
        self._refresh_stage_list()

    def _add_stage(self) -> None:
        """Append a copy of the current stage and select it."""
        try:
            stage = self._control_stage()
        except (AudioConfigurationError, TypeError, ValueError) as exc:
            messagebox.showwarning(self.title, str(exc))
            return
        stages = self.__dict__.get("_chain_stages")
        if stages is None:
            return
        self._commit_current_stage()
        stages.append(stage)
        self._selected_stage = len(stages) - 1
        self._refresh_stage_list()

    def _remove_stage(self) -> None:
        """Remove the selected stage; an empty list means Mode only."""
        stages = self.__dict__.get("_chain_stages") or []
        if not stages:
            return
        index = int(self.__dict__.get("_selected_stage", 0))
        if not 0 <= index < len(stages):
            return
        stages.pop(index)
        if stages:
            self._selected_stage = min(index, len(stages) - 1)
            self._sync_controls_from_stage(stages[self._selected_stage])
        else:
            self._selected_stage = 0
        self._refresh_stage_list()

    def _move_stage_up(self) -> None:
        """Move the selected stage one place earlier in the chain."""
        self._move_stage(-1)

    def _move_stage_down(self) -> None:
        """Move the selected stage one place later in the chain."""
        self._move_stage(1)

    def _move_stage(self, delta: int) -> None:
        """Swap the selected stage with its neighbour."""
        stages = self.__dict__.get("_chain_stages") or []
        index = int(self.__dict__.get("_selected_stage", 0))
        target = index + delta
        if not (0 <= index < len(stages) and 0 <= target < len(stages)):
            return
        self._commit_current_stage()
        stages[index], stages[target] = stages[target], stages[index]
        self._selected_stage = target
        self._refresh_stage_list()

    def _worker_busy(self) -> bool:
        """Return whether a batch run or a diagnosis scan owns the worker."""
        thread = self.__dict__.get("_run_thread")
        return bool(self.__dict__.get("_diagnosis_running", False)) or (
            thread is not None and thread.is_alive()
        )

    def _diagnosis(self) -> DiagnosisController:
        """Return a diagnosis controller bound to this window."""
        return DiagnosisController(self, self._start_worker)

    def _set_diagnosis_busy(self, busy: bool) -> None:
        """Record whether a scan is running and update the Diagnose button."""
        self._diagnosis().set_busy(busy)

    def _diagnose_folder(self) -> None:
        """Start a folder scan on the worker and leave the window responsive."""
        self._diagnosis().diagnose_folder()

    def _on_close_requested(self) -> None:
        """Close the window, asking first while a diagnosis is still scanning."""
        if not self._worker_busy():
            self._close_window()
            return
        if self._diagnosis_running:
            if messagebox.askyesno(
                self.title,
                "A diagnosis is still running.\n\nClose the window anyway?",
            ):
                self._close_window()
            return
        super()._on_close_requested()

    # ── Run ───────────────────────────────────────────────────────────────────

    def _reset_progress_ui(self) -> None:
        """Reset the bar and the counters (must be called on the Tk thread)."""
        self.progress["value"] = 0
        self.stats_label.config(text=self.processing_stats_text)

    def _validate_start(self) -> str | None:
        """Reject a setting outside its shared bounds or off its step.

        Returns:
            A message to show instead of starting, or None.
        """
        mode = str(self.mode_var.get())
        if mode not in parameters.MODES:
            return f"unknown restoration mode {mode!r}"
        error = _spec_error(self._control_spec_checks(mode))
        if error:
            return error
        try:
            self._control_stage()
            chain = self._current_chain()
            validate_chain(chain)
        except (AudioConfigurationError, TypeError, ValueError) as exc:
            return str(exc)
        for stage in chain:
            error = _spec_error(_stage_spec_checks(stage))
            if error:
                return error
        return None

    def _control_spec_checks(
        self, mode: str
    ) -> tuple[tuple[ParameterSpec, object], ...]:
        """Return the slider spec and live control value for *mode*."""
        if mode == "declip":
            return (
                (parameters.THRESHOLD, self.threshold.get()),
                (parameters.MAX_RUN, self.max_run.get()),
            )
        if mode == "decrackle":
            return (
                (parameters.CRACKLE_RATIO, self.crackle_ratio.get()),
                (parameters.CRACKLE_MAX_MS, self.crackle_max.get()),
            )
        if mode == "wowflutter":
            return ((parameters.WOW_DRIFT, self.wow_drift.get()),)
        return ((parameters.DEREVERB_RT60, self.dereverb_rt60.get()),)

    def start_processing(self) -> None:
        """Validate the inputs, then launch the declip batch on a worker."""
        if self._worker_busy():
            if self._diagnosis_running:
                messagebox.showwarning(
                    self.title,
                    "A diagnosis is still running.\n\n"
                    "Wait for it to finish before starting a run.",
                )
            else:
                messagebox.showwarning(
                    self.title,
                    "A run is already in progress.\n\n"
                    "Wait for it to finish before starting another run.",
                )
            return
        folder = self.folder_path.get().strip()
        if not folder:
            messagebox.showerror(
                "No Directory Selected",
                "Please select a music folder containing audio files.",
            )
            return
        if not os.path.isdir(folder):
            messagebox.showerror(
                "Directory Not Found",
                f"The selected folder does not exist:\n{folder}",
            )
            return
        message = self._validate_start()
        if message is not None:
            messagebox.showwarning(self.title, message)
            return
        # Changed in 3.4.0: ask before a live run rewrites files.
        if not self._live_write_confirmed():
            return
        # Changed in 3.4.0: remember the undo batches that predate this run.
        self._undo_batch_id = None
        self._record_undo_baseline()

        threshold = float(self.threshold.get())
        max_run = int(self.max_run.get())
        mode = self.mode_var.get()
        crackle_ratio = float(self.crackle_ratio.get())
        crackle_max = float(self.crackle_max.get())
        wow_drift = float(self.wow_drift.get())
        dereverb_rt60 = float(self.dereverb_rt60.get())
        chain = self._current_chain()
        self._run_chain_stages = tuple(chain)
        chain_mode = " -> ".join(stage.mode for stage in chain)
        mode_label = chain_mode if len(chain) > 1 else chain[0].mode
        is_dry_run = self.run_mode.get() == DRY_RUN
        self._run_mode = DRY_RUN if is_dry_run else LIVE_UPDATE
        self._run_was_dry_run = is_dry_run
        self._run_folder = folder
        self.completion_text = self._completion_text(mode_label)
        self._log_path = os.path.join(
            folder, RUN_REPORT_DRY_RUN if is_dry_run else RUN_REPORT_LIVE
        )
        header = [
            "RESTORATION REPORT\n",
            f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
            f"Directory: {folder}\n",
            f"Repair: {chain_mode}\n",
            f"Sub-folders: {'yes' if self.recursive.get() else 'no'}\n",
        ]
        if len(chain) > 1:
            header += [
                f"  Stage {index} of {len(chain)}: {stage.label}\n"
                for index, stage in enumerate(chain, start=1)
            ]
        elif mode == "dereverb":
            header += [f"Reverb time: {dereverb_rt60:.1f} s\n"]
        elif mode == "wowflutter":
            header += [f"Minimum pitch drift: {wow_drift:.1f} cents\n"]
        elif mode == "decrackle":
            header += [
                f"Click ratio over local median: {crackle_ratio:.1f}\n",
                f"Max click width: {crackle_max:.1f} ms\n",
            ]
        else:
            header += [
                f"Clipping threshold: {threshold:.2f} of the file's own peak\n",
                f"Max plateau width: {max_run} ms\n",
            ]
        header.append("=" * 60 + "\n")

        _suite_config.save_last_directory(folder)
        self._run_recursive = bool(self.recursive.get())
        self.start_btn.config(state=tk.DISABLED)
        self.notebook.select(self.processing_frame)
        self._reset_progress_ui()
        self.overall_status.set("Running...")
        self.prepare_in_place_audition(folder, SUPPORTED_EXTENSIONS)
        self._start_worker(
            self._run_batch,
            (
                folder,
                is_dry_run,
                mode,
                threshold,
                max_run,
                crackle_ratio,
                crackle_max,
                wow_drift,
                dereverb_rt60,
                header,
                self._run_recursive,
            ),
        )

    def _completion_text(self, mode: str) -> str:
        """Return the completion label for the mode a run applied.

        Args:
            mode: A mode name, or an arrow-joined chain label.

        Returns:
            The label the Results tab shows when the run finishes.
        """
        if "->" in mode:
            return "Restoration Complete!"
        if mode == "wowflutter":
            return "Wow/Flutter Complete!"
        if mode == "dereverb":
            return "De-reverb Complete!"
        return "De-crackle Complete!" if mode == "decrackle" else "Declip Complete!"

    def _run_batch(
        self,
        folder: str,
        is_dry_run: bool,
        mode: str,
        threshold: float,
        max_run: int,
        crackle_ratio: float,
        crackle_max: float,
        wow_drift: float,
        dereverb_rt60: float,
        header: list[str],
        recursive: bool,
    ) -> None:
        """Run the chosen repair on the worker thread the shell started.

        Args:
            folder: The directory the run repairs in place.
            is_dry_run: Whether the run writes nothing.
            mode: The repair to apply, snapshotted on the Tk thread.
            threshold: The clipping threshold, snapshotted likewise.
            max_run: The maximum plateau width in ms, likewise.
            crackle_ratio: The click ratio over the local median.
            crackle_max: The maximum click width in ms.
            wow_drift: The minimum drift to correct, in cents.
            dereverb_rt60: The reverberation time the de-reverb assumes.
            header: The report header this run started with.
        """
        # Changed in 3.4.0: a live run records byte snapshots in this batch.
        snapshot = self.__dict__.get("_run_chain_stages")
        if snapshot:
            stages = tuple(snapshot)
        else:
            stages = (
                Stage(
                    mode=mode,
                    threshold=threshold,
                    max_run_ms=max_run,
                    crackle_ratio=crackle_ratio,
                    crackle_max_ms=crackle_max,
                    wow_drift_cents=wow_drift,
                    dereverb_rt60=dereverb_rt60,
                ),
            )
        if len(stages) > 1:
            operation = CHAIN_OPERATION
        else:
            operation = {
                "decrackle": DECRACKLE_OPERATION,
                "wowflutter": WOW_OPERATION,
                "dereverb": DEREVERB_OPERATION,
            }.get(stages[0].mode, TAG_OPERATION)
        with active_batch(DRIVER_TOOL_ID, operation):
            run_restoration(
                folder,
                is_dry_run,
                mode=stages[0].mode,
                stages=stages,
                threshold=threshold,
                max_run_ms=max_run,
                crackle_ratio=crackle_ratio,
                crackle_max_ms=crackle_max,
                wow_drift_cents=wow_drift,
                dereverb_rt60=dereverb_rt60,
                recursive=recursive,
                slot_vars=self._safe_slot_vars,
                slot_queue=self.slot_queue,
                on_progress=self._on_progress,
                on_complete=lambda **payload: self._finish_run(
                    header=header, **payload
                ),
                on_error=self._on_error,
            )

    # ── Callbacks (queued from the batch's thread — no widget writes) ──

    def _on_progress(
        self,
        processed: int,
        total: int,
        succeeded: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        """Queue one progress tick for the Tk thread's poller.

        Called from the batch's own thread, so it only queues; the tick is
        written by ``_dispatch_ui_message`` (AGENTS.md).

        Args:
            processed: Files finished so far.
            total: Files the run will attempt.
            succeeded: Files repaired (or would be, in a dry run) so far.
            skipped: Files left alone so far.
            errors: Files that could not be processed so far.
            display_text: The per-file line the processor published.
            **_extra: The other progress fields the processor publishes.
        """
        self._ui_updates.put(
            (
                "progress",
                processed,
                total,
                succeeded,
                skipped,
                errors,
                display_text,
            )
        )

    def _on_error(self, message: str) -> None:
        """Queue a fatal run error for the Tk thread's poller.

        The processor publishes this from the batch's thread and the shell's
        handler raises a dialog, so it must run on the Tk thread only.

        Args:
            message: The user-facing message the processor published.
        """
        self._ui_updates.put(("error", message))

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        """Render one queued message on the Tk thread."""
        kind = message[0]
        if kind == "progress":
            _, processed, total, succeeded, skipped, errors, display_text = message
            self._render_progress_standard(processed, total, display_text)
            self.stats_label.config(
                text=(
                    f"Processed: {processed} | {self.TAGGED_LABEL}: {succeeded} "
                    f"| Skipped: {skipped} | Errors: {errors}"
                )
            )
        elif kind == "error":
            _, text = message
            super()._on_error(text)
        elif kind == "diagnosis":
            _, batch = message
            self._set_diagnosis_busy(False)
            self._diagnosis().show_diagnosis(batch)
        elif kind == "diagnosis_error":
            _, text = message
            self._set_diagnosis_busy(False)
            self._diagnosis().show_diagnosis_error(text)
        elif kind == "complete":
            _, total, succeeded, skipped, errors, duration_secs = message
            self._render_finish(total, succeeded, skipped, errors, duration_secs)

    def _finish_run(
        self,
        header: list[str],
        total: int,
        succeeded: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        **_extra: Any,
    ) -> None:
        """Write this run's report, then queue the Results update.

        Runs on the batch's own thread: the report is written here, and every
        widget write is queued for the Tk poller.  The six declared fields are
        required, so a payload that drops one raises with its name rather than
        rendering a plausible zero; ``**_extra`` absorbs the fields this render
        does not read (the batch also publishes ``processed``).

        Args:
            header: Report header lines for this run.
            total: Files the run visited.
            succeeded: Files repaired (or would be, in a dry run).
            skipped: Files left alone.
            errors: Files that could not be processed.
            duration_secs: Wall-clock run time.
            log_entries: The per-file report lines.
            **_extra: The other completion fields the processor publishes; a
                handler that rejected one would abort the completion, so the
                report would never be written.
        """
        self._write_run_report_standard(
            header=header,
            log_entries=log_entries,
            rows=(),
            total=total,
            tagged=succeeded,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
        )
        self._ui_updates.put(
            ("complete", total, succeeded, skipped, errors, duration_secs)
        )

    def _render_finish(
        self,
        total: int,
        succeeded: int,
        skipped: int,
        errors: int,
        duration_secs: float,
    ) -> None:
        """Render the finished run (must run on the main thread).

        Args:
            total: Files the run visited.
            succeeded: Files repaired (or would be, in a dry run).
            skipped: Files left alone.
            errors: Files that could not be processed.
            duration_secs: Wall-clock run time.
        """
        self.summary_label.config(
            text=(
                f"Total: {total} files\n"
                f"{self.TAGGED_LABEL}: {succeeded}\n"
                f"Skipped: {skipped}\n"
                f"Errors: {errors}"
            )
        )
        self._render_audition()
        self.render_completion(duration_secs=duration_secs, output_dir=self._run_folder)
        if self.auto_end_var.get():
            self.root.after(2000, self.root.destroy)

    def _render_audition(self) -> None:
        """Point the audition row at the half of the run it can play.

        A dry run writes nothing, so Play Result has nothing to open; a live
        run overwrote the source, so the snapshot captured at the start is the
        "original" half and the source path is the result.
        """
        if self._run_was_dry_run:
            self.set_audition_state(
                self._audition_original,
                None,
                "Dry Run — nothing written. Play Result is unavailable.",
            )
        elif self._audition_original is not None and self._audition_result is not None:
            self.set_audition_state(
                self._audition_original,
                self._audition_result,
                f"Audition ready — {self._audition_result.name} (original vs result)",
            )

    # ── Presets ───────────────────────────────────────────────────────────────

    def _collect_settings(self) -> dict[str, Any]:
        """Read the settings a preset stores.

        Returns:
            The settings, keyed as this tool's presets have always been, plus
            the ordered ``stages`` when the window has the chain model.
        """
        settings: dict[str, Any] = {
            "mode": self.mode_var.get(),
            "threshold": float(self.threshold.get()),
            "max_run": int(self.max_run.get()),
            "crackle_ratio": float(self.crackle_ratio.get()),
            "crackle_max": float(self.crackle_max.get()),
            "wow_drift": float(self.wow_drift.get()),
            "dereverb_rt60": float(self.dereverb_rt60.get()),
            "run_mode": self.run_mode.get(),
        }
        self._commit_current_stage()
        settings["stages"] = [
            stage.to_dict() for stage in (self.__dict__.get("_chain_stages") or [])
        ]
        return settings

    def _apply_preset(self, settings: dict[str, Any]) -> None:
        """Apply a stored preset onto the controls.

        Args:
            settings: The dict ``_collect_settings`` produced.
        """
        if "mode" in settings:
            self.mode_var.set(str(settings["mode"]))
        if "threshold" in settings:
            self.threshold.set(float(settings["threshold"]))
        if "max_run" in settings:
            self.max_run.set(int(settings["max_run"]))
        if "crackle_ratio" in settings:
            self.crackle_ratio.set(float(settings["crackle_ratio"]))
        if "crackle_max" in settings:
            self.crackle_max.set(float(settings["crackle_max"]))
        if "wow_drift" in settings:
            self.wow_drift.set(float(settings["wow_drift"]))
        if "dereverb_rt60" in settings:
            self.dereverb_rt60.set(float(settings["dereverb_rt60"]))
        if "run_mode" in settings:
            self.run_mode.set(str(settings["run_mode"]))
        raw_stages = settings.get("stages")
        if isinstance(raw_stages, list):
            if not raw_stages:
                self._set_chain([])
            else:
                try:
                    chain = validate_chain(
                        tuple(stage_from_dict(item) for item in raw_stages)
                    )
                except (AudioConfigurationError, TypeError, ValueError) as exc:
                    logger.warning("Stored chain could not be applied: %s", exc)
                else:
                    self._set_chain(chain)
        else:
            try:
                self._chain_stages = [self._control_stage()]
                self._selected_stage = 0
                self._refresh_stage_list()
            except (AudioConfigurationError, TypeError, ValueError):
                logger.debug("Preset mode could not update the chain")


def main() -> None:
    """Standalone entry point: create the Tk root and run the window."""
    root = tk.Tk()
    bootstrap_theme()
    app = RestorationApp(root)
    app.root.mainloop()
