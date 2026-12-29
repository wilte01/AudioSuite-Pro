# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1); *Include subfolders* also links to its Setup section.
"""
setup_tab.py - Setup tab for Mood Analyzer.

Changed in 2.9.0: the heading is the window's title (``Mood Analyzer & Tagger``),
so the shared shell's "title shown once" lock reads it like every other
adopter's (C1 stage 3, D54).

Changed in 3.2.0: the tab offers the *Include subfolders* switch, bound to the
window's own variable so the choice is restored, preset and mirrored (REC-2).

Changed in 3.5.1: Phase 4 replaces the mood help paragraph and parallel
caption with Guide links to Mood Model and Setup > Parallel Processing.
Changed in 4.1.0: the duration and worker controls come from the shared
parameter definitions, both are sliders with the same labels and bounds as the
card, and the ProcessPoolExecutor caption stays gone (W3-7).
"""

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame
from audio_suite_shared.ui_rows import spec_slider_row

from ..core import parameters
from . import rows as mood_rows


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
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
    preset_names: list[str] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Populate the Setup tab.

    recursive: Bound to the *Include subfolders* switch; ``None`` renders no
        switch at all, which is what a caller that cannot scan sub-folders wants.

    Returns:
        Dict with keys: start_btn, refresh_preset_list, preset_combo,
        controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="Mood Analyzer & Tagger",
        start_text="BEGIN MOOD DETECTION",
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
        analysis_duration=analysis_duration,
        parallel_mode=parallel_mode,
        max_workers=max_workers,
        recursive=recursive,
    )
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """Mood Analyzer Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        analysis_duration: tk.IntVar,
        parallel_mode: tk.BooleanVar | None = None,
        max_workers: tk.IntVar | None = None,
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        # Tool-specific option state must be bound before super().__init__,
        # which calls _layout() -> _build_options() during construction.
        self._analysis_duration = analysis_duration
        self._parallel_mode = parallel_mode
        self._max_workers = max_workers
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_label=parameters.RECURSIVE.label,
            recursive_target="mood_analyzer.setup.recursive",
            **kwargs,
        )

    def _build_options(self) -> None:
        # --- Analysis duration ---
        spec_slider_row(
            self.options_target,
            parameters.DURATION,
            self._analysis_duration,
            label_width=24,
            length=220,
        )
        ui_common.GuideLink(
            self.options_target,
            "mood_analyzer.setup.duration",
            text="Guide: Analysis Duration",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Parallel processing (shared worker controls) ---
        if self._parallel_mode is not None and self._max_workers is not None:
            mood_rows.parallel_row(
                self.options_target,
                self._parallel_mode,
                self._max_workers,
                font=styles.FONT_BODY,
                length=220,
                pady=(10, 0),
            )
            ui_common.GuideLink(
                self.options_target,
                "mood_analyzer.setup.parallel",
                text="Guide: Parallel Processing",
                bg=styles.BG_WHITE,
            ).pack(anchor="w")

        # --- Mood model explanation ---
        ui_common.GuideLink(
            self.options_target,
            "mood_analyzer.model",
            text="Guide: Mood Model",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")
