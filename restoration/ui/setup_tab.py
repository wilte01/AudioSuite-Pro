# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
# Changed in 3.5.1: the mode, declip, de-crackle, wow/flutter, de-reverb and
# defaults explanations become Guide links (Phase 5).
"""Setup tab for the Restoration tool.

The mode selector picks the repair; each mode's settings sit under it, and the
run applies only the ones belonging to the chosen mode.  Both modes are
measured on their own terms: declip against the peak it restores, de-crackle
against the impulse count and residual peak it leaves behind.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.
Changed in 3.3.0: the tab scrolls its settings.  Four mode groups, each with
its sliders and its explanation, need 1331 pixels at a 1.33 display scale, more
than a 1152-pixel desktop can show, so the settings sit in the skeleton's
scrolling column; the start button stays at the bottom and the scope switch
sits above the column, in the shared global-options stage.

Changed in 3.2.0: the tab offers *Include subfolders* when the window passes
its own variable (REC-2).

Changed in 3.0.0: the Repair mode selector and the de-crackle settings (F-M4
order #6).
Changed in 3.6.0: optional stage-list, chain-preset and Diagnose controls sit
inside the Repair mode group when the window asks for them (WP-3).

Changed in 3.7.0: with the stage chain shown, the stage list and its controls
sit above the Mode selector, because selecting a stage loads its mode and
settings into the controls below (D42).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame

from ..core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from ..core.dereverb import DEFAULT_RT60_S
from ..core.file_processor import MODES
from ..core.wow_flutter import DEFAULT_DRIFT_CENTS


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    threshold: tk.DoubleVar,
    max_run: tk.IntVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    preset_names: list[str] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
    clear_logs_var: tk.BooleanVar | None = None,
    parallel_var: tk.BooleanVar | None = None,
    driver_locked: bool = False,
    mode: tk.StringVar | None = None,
    crackle_ratio: tk.DoubleVar | None = None,
    crackle_max: tk.DoubleVar | None = None,
    wow_drift: tk.DoubleVar | None = None,
    dereverb_rt60: tk.DoubleVar | None = None,
    recursive: tk.BooleanVar | None = None,
    chain_ui: bool = False,
    on_stage_add: Callable[[], None] | None = None,
    on_stage_remove: Callable[[], None] | None = None,
    on_stage_up: Callable[[], None] | None = None,
    on_stage_down: Callable[[], None] | None = None,
    on_stage_selected: Callable[[int], None] | None = None,
    on_diagnose: Callable[[], None] | None = None,
    chain_preset_names: list[str] | None = None,
    on_save_chain_preset: Callable[[str], None] | None = None,
    on_load_chain_preset: Callable[[str], None] | None = None,
    on_delete_chain_preset: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Populate the Setup tab and return the widgets the window drives.

    Args:
        parent: The notebook frame to build into.
        folder_path: Bound to the source directory entry in the strip.
        run_mode: Bound to the strip's Mode combobox.
        threshold: Bound to the clipping-threshold slider (0.50-1.00).
        max_run: Bound to the maximum plateau width slider (1-100 ms).
        on_browse: Callback for the strip's Browse button.
        on_start: Callback for the start button.
        auto_start_var: Mirror of the driver's Auto Start.
        auto_end_var: Mirror of the driver's Auto End.
        preset_names: Saved preset names for the combobox.
        on_save_preset: Callback to save the current settings as a preset.
        on_delete_preset: Callback to delete a named preset.
        on_preset_selected: Callback when a preset is picked.
        clear_logs_var: Mirror of Clear Logs (display only).
        parallel_var: Mirror of Parallel (display only).
        driver_locked: True when the Master Driver launched this window.
        mode: Bound to the repair selector (``declip`` or ``decrackle``).
        crackle_ratio: Bound to the click ratio over the local median.
        crackle_max: Bound to the maximum click width in ms.
        wow_drift: Bound to the pitch drift below which a file is left alone.
        dereverb_rt60: Bound to the reverberation time de-reverb assumes.
        recursive: The window's *Include subfolders* variable; ``None``
            leaves the switch out.

    Returns:
        The widget dict from ``BaseSetupFrame.get_widgets`` plus ``setup_frame``.
    """
    frame = _SetupFrame(
        parent,
        title="Restoration (Declip)",
        start_text="BEGIN RESTORATION",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        preset_names=preset_names,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        on_preset_selected=on_preset_selected,
        threshold=threshold,
        max_run=max_run,
        mode=mode if mode is not None else tk.StringVar(value="declip"),
        crackle_ratio=crackle_ratio
        if crackle_ratio is not None
        else tk.DoubleVar(value=DEFAULT_RATIO),
        crackle_max=crackle_max
        if crackle_max is not None
        else tk.DoubleVar(value=DEFAULT_MAX_WIDTH_MS),
        wow_drift=wow_drift
        if wow_drift is not None
        else tk.DoubleVar(value=DEFAULT_DRIFT_CENTS),
        dereverb_rt60=dereverb_rt60
        if dereverb_rt60 is not None
        else tk.DoubleVar(value=DEFAULT_RT60_S),
        recursive=recursive,
        chain_ui=chain_ui,
        on_stage_add=on_stage_add,
        on_stage_remove=on_stage_remove,
        on_stage_up=on_stage_up,
        on_stage_down=on_stage_down,
        on_stage_selected=on_stage_selected,
        on_diagnose=on_diagnose,
        chain_preset_names=chain_preset_names,
        on_save_chain_preset=on_save_chain_preset,
        on_load_chain_preset=on_load_chain_preset,
        on_delete_chain_preset=on_delete_chain_preset,
    )
    widgets = frame.get_widgets()
    widgets["setup_frame"] = frame
    return widgets


class _SetupFrame(BaseSetupFrame):
    """Restoration Setup tab on the shared ``BaseSetupFrame``."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        threshold: tk.DoubleVar,
        max_run: tk.IntVar,
        mode: tk.StringVar,
        crackle_ratio: tk.DoubleVar,
        crackle_max: tk.DoubleVar,
        wow_drift: tk.DoubleVar,
        dereverb_rt60: tk.DoubleVar,
        recursive: tk.BooleanVar | None = None,
        chain_ui: bool = False,
        on_stage_add: Callable[[], None] | None = None,
        on_stage_remove: Callable[[], None] | None = None,
        on_stage_up: Callable[[], None] | None = None,
        on_stage_down: Callable[[], None] | None = None,
        on_stage_selected: Callable[[int], None] | None = None,
        on_diagnose: Callable[[], None] | None = None,
        chain_preset_names: list[str] | None = None,
        on_save_chain_preset: Callable[[str], None] | None = None,
        on_load_chain_preset: Callable[[str], None] | None = None,
        on_delete_chain_preset: Callable[[str], None] | None = None,
        **kwargs: Any,
    ) -> None:
        # Bound before super().__init__, which calls _layout() -> _build_options().
        self._threshold = threshold
        self._max_run = max_run
        self._mode = mode
        self._crackle_ratio = crackle_ratio
        self._crackle_max = crackle_max
        self._wow_drift = wow_drift
        self._dereverb_rt60 = dereverb_rt60
        self._chain_ui = chain_ui
        self._on_stage_add = on_stage_add
        self._on_stage_remove = on_stage_remove
        self._on_stage_up = on_stage_up
        self._on_stage_down = on_stage_down
        self._on_stage_selected = on_stage_selected
        self._on_diagnose = on_diagnose
        self._chain_preset_names = list(chain_preset_names or [])
        self._on_save_chain_preset = on_save_chain_preset
        self._on_load_chain_preset = on_load_chain_preset
        self._on_delete_chain_preset = on_delete_chain_preset
        self.diagnose_btn: tk.Button | None = None
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_target="restoration.setup.recursive",
            scrollable_options=True,
            **kwargs,
        )

    def _build_options(self) -> None:
        """Emit the chain, the mode selector and each mode's settings."""
        chooser = self.add_config_group("Repair mode")
        # Changed in 3.7.0: the stage list comes before the Mode selector,
        # because selecting a stage loads its mode and settings below (D42).
        if self._chain_ui:
            self._build_chain_controls(chooser)
        row = tk.Frame(chooser, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(2, 4))
        tk.Label(
            row,
            text="Mode:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            row,
            textvariable=self._mode,
            values=list(MODES),
            state="readonly",
            width=14,
        ).pack(side=tk.LEFT, padx=6)
        ui_common.GuideLink(
            chooser,
            "restoration.overview.modes",
            text="Guide: Repair modes",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 4))

        declip = self.add_config_group("Declip settings")
        ui_common.slider_row(
            declip, "Clipping threshold", self._threshold, 0.50, 1.00, 0.01
        )
        ui_common.slider_row(declip, "Max plateau width (ms)", self._max_run, 1, 100, 1)
        ui_common.GuideLink(
            declip,
            "restoration.declip.plateau",
            text="Guide: Plateau rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        crackle = self.add_config_group("De-crackle settings")
        ui_common.slider_row(
            crackle, "Click ratio over median", self._crackle_ratio, 2.0, 10.0, 0.1
        )
        ui_common.slider_row(
            crackle, "Max click width (ms)", self._crackle_max, 1.0, 20.0, 0.5
        )
        ui_common.GuideLink(
            crackle,
            "restoration.decrackle",
            text="Guide: De-crackle",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        wow = self.add_config_group("Wow/flutter settings")
        ui_common.slider_row(
            wow, "Minimum drift (cents)", self._wow_drift, 0.5, 20.0, 0.5
        )
        ui_common.GuideLink(
            wow,
            "restoration.wow_flutter",
            text="Guide: Wow and flutter",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        # Changed in 3.0.0: the de-reverb's reverberation-time setting (order #8).
        reverb = self.add_config_group("De-reverb settings")
        ui_common.slider_row(
            reverb, "Reverb time (s)", self._dereverb_rt60, 0.2, 2.0, 0.1
        )
        ui_common.GuideLink(
            reverb,
            "restoration.dereverb",
            text="Guide: De-reverb",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        ui_common.GuideLink(
            self,
            "restoration.setup.defaults",
            text="Guide: Defaults",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(6, 4))

    def _build_chain_controls(self, chooser: tk.LabelFrame) -> None:
        """Add the ordered stage list, chain presets and Diagnose button."""
        row = tk.Frame(chooser, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(2, 4))
        tk.Label(
            row,
            text="Stages:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            width=26,
            anchor="nw",
        ).pack(side=tk.LEFT)
        list_frame = tk.Frame(row, bg=styles.BG_WHITE)
        list_frame.pack(side=tk.LEFT, fill="x", expand=True)
        self.stage_list = tk.Listbox(
            list_frame,
            height=4,
            exportselection=False,
            font=styles.FONT_BODY,
            activestyle="dotbox",
        )
        self.stage_list.pack(fill="x", expand=True)
        if self._on_stage_selected is not None:

            def _selected(_event: Any) -> None:
                selection = self.stage_list.curselection()
                if selection and self._on_stage_selected is not None:
                    self._on_stage_selected(int(selection[0]))

            self.stage_list.bind("<<ListboxSelect>>", _selected)
        buttons = tk.Frame(chooser, bg=styles.BG_WHITE)
        buttons.pack(fill="x", pady=(0, 4))
        for text, callback in (
            ("Add Stage", self._on_stage_add),
            ("Remove", self._on_stage_remove),
            ("Up", self._on_stage_up),
            ("Down", self._on_stage_down),
            ("Diagnose", self._on_diagnose),
        ):
            if callback is None:
                continue
            button = tk.Button(
                buttons,
                text=text,
                command=callback,
                font=styles.FONT_CAPTION,
                padx=6,
            )
            button.pack(side=tk.LEFT, padx=(0, 4))
            if text == "Diagnose":
                self.diagnose_btn = button
        tk.Label(
            chooser,
            text="Select a stage to edit its settings; stages run in order.",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(fill="x", pady=(0, 4))
        tk.Label(
            chooser,
            text="Chain presets:",
            font=styles.FONT_CAPTION,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))
        preset_row = tk.Frame(chooser, bg=styles.BG_WHITE)
        preset_row.pack(fill="x", pady=(2, 4))
        self.chain_preset_combo = ttk.Combobox(
            preset_row,
            values=self._chain_preset_names,
            state="readonly",
            width=20,
        )
        self.chain_preset_combo.pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(
            preset_row,
            text="Save",
            command=lambda: ui_common.save_preset_dialog(
                self.chain_preset_combo, self._on_save_chain_preset
            ),
            font=styles.FONT_CAPTION,
            padx=6,
        ).pack(side=tk.LEFT, padx=(0, 3))
        tk.Button(
            preset_row,
            text="Load",
            command=lambda: (
                self._on_load_chain_preset(str(self.chain_preset_combo.get()))
                if self._on_load_chain_preset is not None
                else None
            ),
            font=styles.FONT_CAPTION,
            padx=6,
        ).pack(side=tk.LEFT, padx=(0, 3))
        tk.Button(
            preset_row,
            text="Delete",
            command=lambda: ui_common.delete_preset_action(
                self.chain_preset_combo, self._on_delete_chain_preset
            ),
            font=styles.FONT_CAPTION,
            padx=6,
        ).pack(side=tk.LEFT)

    def get_widgets(self) -> dict[str, Any]:
        """Return the shared widget map plus the chain controls."""
        widgets = super().get_widgets()
        if self._chain_ui:
            widgets["stage_list"] = self.stage_list
            widgets["chain_preset_combo"] = self.chain_preset_combo
            widgets["diagnose_btn"] = self.diagnose_btn
            widgets["refresh_chain_presets"] = lambda names: (
                self.chain_preset_combo.configure(values=list(names))
            )
        return widgets
