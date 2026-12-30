# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
# Changed in 3.5.1: the mode, declip, de-crackle, wow/flutter, de-reverb and
# defaults explanations become Guide links (Phase 5).
"""Setup tab for the Restoration tool.

The mode selector picks the default repair; each mode's settings sit below it,
and a run applies only the settings belonging to the chosen mode.  The stage
list runs an ordered chain instead of the mode selector when it is non-empty.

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

Changed in 4.1.0: every control comes from the shared parameter definition
(W4-1).  The five non-dependency group headings are gone (D6); the stage list
is the card's ordered editor with its caption, hint and Add/Remove/Up/Down
buttons.  Chain presets are removed from the window; Diagnose stays window-only.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame

from ..core import parameters
from . import rows as restoration_rows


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
) -> dict[str, Any]:
    """Populate the Setup tab and return the widgets the window drives.

    Args:
        parent: The notebook frame to build into.
        folder_path: Bound to the source directory entry in the strip.
        run_mode: Bound to the strip's Mode combobox.
        threshold: Bound to the clipping-threshold slider.
        max_run: Bound to the maximum plateau width slider.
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
        mode: Bound to the repair selector.
        crackle_ratio: Bound to the click ratio over the local median.
        crackle_max: Bound to the maximum click width in ms.
        wow_drift: Bound to the pitch drift below which a file is left alone.
        dereverb_rt60: Bound to the reverberation time de-reverb assumes.
        recursive: The window's *Include subfolders* variable; ``None``
            leaves the switch out.
        chain_ui: Whether to show the ordered stage-list editor.
        on_stage_add: Callback for the Add Stage button.
        on_stage_remove: Callback for the Remove button.
        on_stage_up: Callback for the Up button.
        on_stage_down: Callback for the Down button.
        on_stage_selected: Callback when the user selects a stage.
        on_diagnose: Callback for the Diagnose button.

    Returns:
        The widget dict from ``BaseSetupFrame.get_widgets`` plus ``setup_frame``.
    """
    if mode is None:
        mode = tk.StringVar(value=str(parameters.MODE.default))
    if crackle_ratio is None:
        crackle_ratio = tk.DoubleVar(value=float(parameters.CRACKLE_RATIO.default))
    if crackle_max is None:
        crackle_max = tk.DoubleVar(value=float(parameters.CRACKLE_MAX_MS.default))
    if wow_drift is None:
        wow_drift = tk.DoubleVar(value=float(parameters.WOW_DRIFT.default))
    if dereverb_rt60 is None:
        dereverb_rt60 = tk.DoubleVar(value=float(parameters.DEREVERB_RT60.default))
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
        mode=mode,
        crackle_ratio=crackle_ratio,
        crackle_max=crackle_max,
        wow_drift=wow_drift,
        dereverb_rt60=dereverb_rt60,
        recursive=recursive,
        chain_ui=chain_ui,
        on_stage_add=on_stage_add,
        on_stage_remove=on_stage_remove,
        on_stage_up=on_stage_up,
        on_stage_down=on_stage_down,
        on_stage_selected=on_stage_selected,
        on_diagnose=on_diagnose,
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
        self.stage_list: tk.Listbox | None = None
        self.diagnose_btn: tk.Button | None = None
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_label=parameters.RECURSIVE.label,
            recursive_target="restoration.setup.recursive",
            scrollable_options=True,
            **kwargs,
        )

    def _build_options(self) -> None:
        """Emit the flat stage editor, mode selector and six settings sliders."""
        target = self.options_target
        if self._chain_ui:
            self._build_stage_editor(target)

        restoration_rows.spec_choice_row(
            target,
            parameters.MODE,
            self._mode,
            label_width=26,
            combo_width=14,
            pady=(2, 4),
        )
        ui_common.GuideLink(
            target,
            "restoration.overview.modes",
            text="Guide: Repair modes",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 4))

        restoration_rows.spec_slider_row(
            target, parameters.THRESHOLD, self._threshold, label_width=26
        )
        restoration_rows.spec_slider_row(
            target, parameters.MAX_RUN, self._max_run, label_width=26
        )
        ui_common.GuideLink(
            target,
            "restoration.declip.plateau",
            text="Guide: Plateau rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        restoration_rows.spec_slider_row(
            target, parameters.CRACKLE_RATIO, self._crackle_ratio, label_width=26
        )
        restoration_rows.spec_slider_row(
            target, parameters.CRACKLE_MAX_MS, self._crackle_max, label_width=26
        )
        ui_common.GuideLink(
            target,
            "restoration.decrackle",
            text="Guide: De-crackle",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        restoration_rows.spec_slider_row(
            target, parameters.WOW_DRIFT, self._wow_drift, label_width=26
        )
        ui_common.GuideLink(
            target,
            "restoration.wow_flutter",
            text="Guide: Wow and flutter",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        restoration_rows.spec_slider_row(
            target, parameters.DEREVERB_RT60, self._dereverb_rt60, label_width=26
        )
        ui_common.GuideLink(
            target,
            "restoration.dereverb",
            text="Guide: De-reverb",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 4))

        ui_common.GuideLink(
            target,
            "restoration.setup.defaults",
            text="Guide: Defaults",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(6, 4))

    def _build_stage_editor(self, target: tk.Misc) -> None:
        """Add the shared ordered stage list, its buttons and its hint."""
        _row, listbox = restoration_rows.ordered_list_row(
            target,
            parameters.STAGES.label,
            label_width=26,
            height=4,
            font=styles.FONT_BODY,
            label_font=styles.FONT_BODY,
        )
        self.stage_list = listbox
        if self._on_stage_selected is not None:

            def _selected(_event: Any) -> None:
                selection = self.stage_list.curselection() if self.stage_list else ()
                if selection and self._on_stage_selected is not None:
                    self._on_stage_selected(int(selection[0]))

            listbox.bind("<<ListboxSelect>>", _selected)
        buttons = restoration_rows.button_row(
            target,
            (
                ("Add Stage", self._on_stage_add),
                ("Remove", self._on_stage_remove),
                ("Up", self._on_stage_up),
                ("Down", self._on_stage_down),
                ("Diagnose", self._on_diagnose),
            ),
        )
        self.diagnose_btn = buttons.get("Diagnose")
        tk.Label(
            target,
            text=parameters.STAGES_HINT,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

    def get_widgets(self) -> dict[str, Any]:
        """Return the shared widget map plus the stage editor widgets."""
        widgets = super().get_widgets()
        if self._chain_ui:
            widgets["stage_list"] = self.stage_list
            widgets["diagnose_btn"] = self.diagnose_btn
        return widgets
