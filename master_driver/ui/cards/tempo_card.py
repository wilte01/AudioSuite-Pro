"""Tempo Analyzer card for Master Driver UI.

Changed in 4.1.0: both controls come from Tempo Analyzer's shared parameter
definitions and row builders, use the window's labels and order, and save
through the shared preference store when the user changes them
(PLAN_2026-12-26_parameter_consistency.md W3-9).  Rebuilding the card does not
stack duplicate preference traces.  The scope switch takes its label straight
from the shared spec.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, above the naming scheme.

Changed in 3.4.0: the scheme list reads the tool's own ``TEMPO_SCHEMES``
instead of keeping a copy.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_row,
    build_card_shell,
)
from tempo_analyzer.core import parameters
from tempo_analyzer.ui import rows as tempo_rows


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-9).

    Args:
        state: The Master Driver state holding the card variables.
    """
    tempo_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_tempo_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(
            body,
            state,
            "tempo_recursive",
            text=parameters.RECURSIVE.label,
        )
        add_spec_choice_row(
            body,
            state,
            parameters.SCHEME,
            parameters.STATE_VARIABLES["scheme"],
            label_width=26,
            combo_width=15,
            pady=1,
        )
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Tempo Analyzer",
        toggle_var=state.module_toggles["tempo"],
        body_builder=_body,
    )
