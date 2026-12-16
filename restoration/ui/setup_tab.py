# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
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
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame

from ..core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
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
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_target="restoration.setup.recursive",
            scrollable_options=True,
            **kwargs,
        )

    def _build_options(self) -> None:
        """Emit the mode selector and each mode's settings."""
        chooser = self.add_config_group("Repair mode")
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
        tk.Label(
            chooser,
            text=(
                "One run applies one mode. `declip` rebuilds flat-topped peaks "
                "lost to a limiter; `decrackle` removes impulse clicks; "
                "`wowflutter` corrects pitch drift; `dereverb` removes a room's "
                "tail. The settings of the mode not chosen are ignored, so a "
                "file that needs several is several runs, each undoable on its "
                "own."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(2, 4))

        declip = self.add_config_group("Declip settings")
        ui_common.slider_row(
            declip, "Clipping threshold", self._threshold, 0.50, 1.00, 0.01
        )
        ui_common.slider_row(declip, "Max plateau width (ms)", self._max_run, 1, 100, 1)
        tk.Label(
            declip,
            text=(
                "A plateau is only repaired when the samples either side are "
                "cleaner than it, and only when the reconstruction can rise above "
                "it without exceeding full scale. Everything else is reported as "
                "skipped and left byte-identical, so a file with no clipping is "
                "never rewritten."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(4, 4))

        crackle = self.add_config_group("De-crackle settings")
        ui_common.slider_row(
            crackle, "Click ratio over median", self._crackle_ratio, 2.0, 10.0, 0.1
        )
        ui_common.slider_row(
            crackle, "Max click width (ms)", self._crackle_max, 1.0, 20.0, 0.5
        )
        tk.Label(
            crackle,
            text=(
                "A click is a sample that stands 4x above the local median "
                "(+12 dB), ends within the width shown, and is louder than the "
                "audio either side of it — which is why a drum hit is not a "
                "click. The run reports the impulse count and the peak residual "
                "it measured before and after, and a repair that does not beat "
                "the source is not written."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(4, 4))

        wow = self.add_config_group("Wow/flutter settings")
        ui_common.slider_row(
            wow, "Minimum drift (cents)", self._wow_drift, 0.5, 20.0, 0.5
        )
        tk.Label(
            wow,
            text=(
                "Wow and flutter are pitch modulation, so the repair time-warps "
                "the audio to a steady speed and reports the pitch drift it "
                "measured before and after. A file whose drift is below the "
                "value shown is left untouched: there is nothing to correct, and "
                "resampling it would only cost quality."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(4, 4))

        # Changed in 3.0.0: the de-reverb's reverberation-time setting (order #8).
        reverb = self.add_config_group("De-reverb settings")
        ui_common.slider_row(
            reverb, "Reverb time (s)", self._dereverb_rt60, 0.2, 2.0, 0.1
        )
        tk.Label(
            reverb,
            text=(
                "The room's decay, as the time its tail takes to fall 60 dB. The "
                "repair subtracts the tail it predicts from that decay and reports "
                "the late/early ratio, the tilt and the pre-echo it measured. A "
                "file with no decaying tail - a dry recording, or a sustained "
                "pad - is left untouched."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(4, 4))

        tk.Label(
            self,
            text=(
                f"Defaults: threshold {DEFAULT_THRESHOLD:.2f} of the file's own "
                f"peak, plateau width {DEFAULT_MAX_RUN_MS} ms, click ratio "
                f"{DEFAULT_RATIO:.1f}, click width {DEFAULT_MAX_WIDTH_MS:.1f} ms, "
                f"drift {DEFAULT_DRIFT_CENTS:.1f} cents, reverb time "
                f"{DEFAULT_RT60_S:.1f} s."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify=tk.LEFT,
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(6, 4))
