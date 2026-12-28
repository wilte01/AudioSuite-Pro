"""
scrubber_card.py — Metadata Scrubber module card.
Collapsible panel matching the REFINE section style.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-4).

Changed in 3.3.0: the scope switch leads the body, above the preservation
choices.
Changed in 4.1.0: the four switches come from the shared parameter definitions
and row builder, save to the shared store when the user changes them, and a
card note names the window-only custom-tag checklist
(PLAN_2026-12-26_parameter_consistency.md W3-1).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_wrapping_caption,
    build_card_shell,
)
from metadata_scrubber.core import parameters
from metadata_scrubber.ui import rows as scrubber_rows


def _persist_preferences(state: "AppState") -> None:
    """Save each shared switch when the card changes it (D3, W3-1).

    Args:
        state: The Master Driver state holding the card variables.
    """
    scrubber_rows.trace_switch_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()}
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "scrubber_recursive")

        for spec in parameters.PRESERVE_SWITCHES:
            var_attr = parameters.STATE_VARIABLES[spec.key]
            scrubber_rows.switch_button(
                body,
                spec,
                getattr(state, var_attr),
                font=styles.FONT_BODY,
            ).pack(anchor="w")

        add_wrapping_caption(body, parameters.CUSTOM_TAGS_CARD_NOTE, pady=(6, 0))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Metadata Scrubber",
        toggle_var=state.module_toggles["scrubber"],
        body_builder=_body,
    )
