"""BPM Analyzer card for Master Driver UI.

Changed in 2.3.1: the "Parallel Processing" Checkbutton carries the full
palette (``fg``/``activeforeground``/``selectcolor``/``disabledforeground``),
not just a themed background, so its text follows a Dark or System(Dark) theme
instead of staying Tk's black default (PLAN_restoration_2026-10-31.md T-01).

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, and the numeric settings are
sliders drawn from the shared card controls.  The range's two thumbs cannot
cross, every slider is bounded by the tool's own accepted range, and each one
prints its current value above the track and its range to the right.  The BPM
and duration bounds are the shared constants the standalone window validates
and draws its own sliders from.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared.constants import (
    BPM_DURATION_CEILING,
    BPM_DURATION_FLOOR,
    BPM_MAX_CEILING,
    BPM_MAX_FLOOR,
    BPM_MIN_CEILING,
    BPM_MIN_FLOOR,
    MAX_WORKERS_CEILING,
)
from master_driver.ui.cards._card_base import (
    add_check_slider_row,
    add_scope_row,
    add_slider_pair,
    add_slider_row,
    build_card_shell,
)

#: The duration slider's step, in seconds.
_DURATION_STEP = 10


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "bpm_recursive")
        add_slider_pair(
            body,
            state,
            "BPM Range:",
            "bpm_range_min",
            "bpm_range_max",
            from_=BPM_MIN_FLOOR,
            to=BPM_MAX_CEILING,
            low_to=BPM_MIN_CEILING,
            high_from=BPM_MAX_FLOOR,
        )
        add_slider_row(
            body,
            state,
            "Analysis Duration (s):",
            "bpm_duration",
            from_=BPM_DURATION_FLOOR,
            to=BPM_DURATION_CEILING,
            resolution=_DURATION_STEP,
        )

        add_check_slider_row(
            body,
            state,
            "Parallel Processing",
            "bpm_parallel",
            "Workers:",
            "bpm_workers",
            from_=1,
            to=MAX_WORKERS_CEILING,
        )

    build_card_shell(
        parent,
        title="BPM Analyzer",
        toggle_var=state.module_toggles["bpm"],
        body_builder=_body,
    )
