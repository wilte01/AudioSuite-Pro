"""Key Detector card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, and the analysis duration
and worker count are sliders drawn from the shared card controls.
Changed in 4.1.0: all four controls come from Key Detector's shared parameter
definitions and row builders, use the window's labels and order, and save
through the shared preference store when the user changes them
(PLAN_2026-12-26_parameter_consistency.md W3-6).  Rebuilding the card does not
stack duplicate preference traces.  The scope switch takes its label straight
from the shared spec.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from key_detector.core import parameters
from key_detector.ui import rows as key_rows
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_slider_row,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-6).

    Args:
        state: The Master Driver state holding the card variables.
    """
    key_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_key_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "key_recursive", text=parameters.RECURSIVE.label)

        add_spec_slider_row(
            body,
            state,
            parameters.DURATION,
            parameters.STATE_VARIABLES["duration"],
            label_width=24,
        )
        key_rows.parallel_row(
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
        title="Key Detector",
        toggle_var=state.module_toggles["key"],
        body_builder=_body,
    )
