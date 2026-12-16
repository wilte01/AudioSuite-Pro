# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
"""
setup_tab.py
Builds the Setup tab widgets for BPM Analyzer.
Receives parent frame and tk variables; returns a dict of widgets.

Changed in 3.2.0: the tab offers the *Include subfolders* switch, bound to the
window's own variable so the choice is restored, preset and mirrored (REC-2).

Changed in 3.3.0: the switch packs above the BPM range and duration settings,
in the shared global-options stage every Setup tab opens with.  The BPM range
and analysis duration are sliders: the range's two thumbs cannot cross, and
each slider prints its value above the track and its span to the right.  Their
bounds come from the shared constants the window validates against.

Changed in 3.5.1: Phase 4 replaces the stale BPM range and analysis duration
captions with Guide links to the matching guide sections.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.constants import (
    BPM_DURATION_CEILING,
    BPM_DURATION_FLOOR,
    BPM_MAX_CEILING,
    BPM_MAX_FLOOR,
    BPM_MIN_CEILING,
    BPM_MIN_FLOOR,
)
from audio_suite_shared.ui_common import BaseSetupFrame, load_preset_names


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    bpm_range_min: tk.IntVar,
    bpm_range_max: tk.IntVar,
    analysis_duration: tk.IntVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    driver_locked: bool = False,
    parallel_mode: tk.BooleanVar | None = None,
    max_workers: tk.IntVar | None = None,
    recursive: tk.BooleanVar | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
       Populate the Setup tab.

    Args:
           parent:              The tab Frame to populate.
           folder_path:         StringVar bound to folder entry.
           run_mode:            StringVar for Dry Run / Live Update combobox.
           bpm_range_min:       IntVar for minimum BPM entry.
           bpm_range_max:       IntVar for maximum BPM entry.
           analysis_duration:   IntVar for analysis duration entry.
           auto_start_var:      BooleanVar bound to the Auto Start checkbox.
           auto_end_var:        BooleanVar bound to the Auto End checkbox.
           clear_logs_var:      Tk variable mirroring the driver's Clear Logs
                                state (checkbox stays inert).
           parallel_var:        Tk variable mirroring the driver's Parallel
                                state (checkbox stays inert).
           on_browse:           Callback for Browse button.
           on_start:            Callback for Begin button.
           driver_locked:       True when launched via the Master Driver; locks
                                the Run Controls panel to inherited values.
           parallel_mode:       BooleanVar for the tool-specific parallel
                                processing toggle (functional worker setting).
           max_workers:         IntVar for worker count.
           recursive:           BooleanVar for the *Include subfolders*
                                switch (``None`` renders none).
           on_preset_selected:  Name-taking callback for preset selection.
           on_save_preset:      Name-taking callback for Save Preset button.
           on_delete_preset:    Name-taking callback for Delete Preset button.

       Returns:
           Dict with keys: start_btn (tk.Button), preset_combo (ttk.Combobox),
           refresh_preset_list (Callable[[], None]), controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="BPM Analyzer & Tagger",
        start_text="BEGIN BPM ANALYSIS",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        preset_loader=lambda: load_preset_names("bpm_presets_list"),
        on_preset_selected=on_preset_selected,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        bpm_range_min=bpm_range_min,
        bpm_range_max=bpm_range_max,
        analysis_duration=analysis_duration,
        parallel_mode=parallel_mode,
        max_workers=max_workers,
        recursive=recursive,
    )
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """BPM Analyzer Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        bpm_range_min: tk.IntVar,
        bpm_range_max: tk.IntVar,
        analysis_duration: tk.IntVar,
        parallel_mode: tk.BooleanVar | None = None,
        max_workers: tk.IntVar | None = None,
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        # Tool-specific option state must be bound before super().__init__,
        # which calls _layout() -> _build_options() during construction.
        self._bpm_range_min = bpm_range_min
        self._bpm_range_max = bpm_range_max
        self._analysis_duration = analysis_duration
        self._parallel_mode = parallel_mode
        self._max_workers = max_workers
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_target="bpm_analyzer.setup.recursive",
            **kwargs,
        )

    def _build_options(self) -> None:
        # --- BPM Range ---
        ui_common.slider_pair_row(
            self,
            "BPM Range (Min - Max)",
            self._bpm_range_min,
            self._bpm_range_max,
            BPM_MIN_FLOOR,
            BPM_MAX_CEILING,
            1,
            label_width=24,
            low_to=BPM_MIN_CEILING,
            high_from=BPM_MAX_FLOOR,
        )
        ui_common.GuideLink(
            self,
            "bpm_analyzer.setup.bpm_range",
            text="Guide: BPM Range",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Analysis duration ---
        ui_common.slider_row(
            self,
            "Analysis Duration (s)",
            self._analysis_duration,
            BPM_DURATION_FLOOR,
            BPM_DURATION_CEILING,
            10,
            label_width=24,
        )
        ui_common.GuideLink(
            self,
            "bpm_analyzer.setup.analysis_duration",
            text="Guide: Analysis Duration",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Parallel processing (tool-specific worker setting) ---
        if self._parallel_mode is not None and self._max_workers is not None:
            self.add_parallel_row(
                self._parallel_mode,
                self._max_workers,
                "(ProcessPoolExecutor bypasses GIL for CPU-bound FFT)",
            )
