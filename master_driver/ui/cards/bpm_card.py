# Changed in 2.3.1: the widget's text colours follow the suite theme instead of
# Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).
# Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
# built from the shared default (REC-2).
# Changed in 3.3.0: the scope switch leads the body, and the numeric settings are
# sliders drawn from the shared card controls.  The range's two thumbs cannot
# cross, every slider is bounded by the tool's own accepted range, and each one
# prints its current value above the track and its range to the right.  The BPM
# and duration bounds are the shared constants the standalone window validates
# and draws its own sliders from.
# Changed in 4.1.0: all six controls come from BPM Analyzer's shared parameter
# definitions and row builders, use the window's labels and order, and save
# through the shared preference store when the user changes them
# (PLAN_2026-12-26_parameter_consistency.md W3-5).  Rebuilding the card does
# not stack duplicate preference traces.
"""BPM Analyzer card for Master Driver UI."""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from bpm_analyzer.core import parameters
from bpm_analyzer.ui import rows as bpm_rows
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_slider_row,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-5).

    Args:
        state: The Master Driver state holding the card variables.
    """
    bpm_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_bpm_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        scope = add_scope_row(body, state, "bpm_recursive")
        scope.configure(text=parameters.RECURSIVE.label)

        bpm_rows.range_pair_row(
            body,
            parameters.BPM_MIN,
            parameters.BPM_MAX,
            getattr(state, parameters.STATE_VARIABLES["bpm_min"]),
            getattr(state, parameters.STATE_VARIABLES["bpm_max"]),
            font=styles.FONT_CAPTION,
            label_width=24,
            length=150,
            pady=1,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.DURATION,
            parameters.STATE_VARIABLES["duration"],
            label_width=24,
        )
        bpm_rows.parallel_row(
            body,
            getattr(state, parameters.STATE_VARIABLES["parallel_mode"]),
            getattr(state, parameters.STATE_VARIABLES["max_workers"]),
            font=styles.FONT_CAPTION,
            length=150,
            pady=4,
        )
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="BPM Analyzer",
        toggle_var=state.module_toggles["bpm"],
        body_builder=_body,
    )
