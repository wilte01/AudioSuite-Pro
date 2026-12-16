# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1); *Include subfolders* also links to its Setup section.
"""
setup_tab.py - Setup tab for Mood Analyzer.

Changed in 2.9.0: the heading is the window's title (``Mood Analyzer & Tagger``),
so the shared shell's "title shown once" lock reads it like every other
adopter's (C1 stage 3, D54).

Changed in 3.2.0: the tab offers the *Include subfolders* switch, bound to the
window's own variable so the choice is restored, preset and mirrored (REC-2).
"""

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared.ui_common import AnalysisSetupFrame

_HELP_TEXT = (
    "Mood is determined from the audio signal itself: tempo, spectral flux, "
    "zero-crossing rate and RMS energy estimate arousal; musical mode "
    "(major/minor), spectral brightness and low-band energy estimate valence. "
    "The valence\u2013arousal point selects the 3 most-fitted mood words "
    "(e.g. \u201cEnergetic;Bright;Confident\u201d) plus a 0\u20131 confidence "
    "score and a 1\u20136 energy band. Files that cannot be decoded or are "
    "near-silent are skipped; the rest are analysed in full."
)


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
    frame = AnalysisSetupFrame(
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
        duration_target="mood_analyzer.setup.duration",
        parallel_mode=parallel_mode,
        max_workers=max_workers,
        recursive_var=recursive,
        recursive_target="mood_analyzer.setup.recursive",
        parallel_caption="(ProcessPoolExecutor bypasses GIL for CQT / FFT)",
        help_heading="How Mood Is Determined:",
        help_text=_HELP_TEXT,
    )
    return frame.get_widgets()
