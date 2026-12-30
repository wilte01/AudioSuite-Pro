"""Genre Sync card for Master Driver UI.

Changed in 4.1.0: the scope control comes from Genre Sync's shared parameter
definition and row builder, uses the window's Include subfolders label, and
saves through the shared preference store when the user changes it
(PLAN_2026-12-26_parameter_consistency.md W3-10).  Rebuilding the card does not
stack duplicate preference traces.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default.

Changed in 3.3.0: the scope switch leads the body, above the description.
Changed in 3.5.1: the priority-rule description becomes a Guide link to Genre
Resolution Rules (Phase 6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from genre_sync.core import parameters
from genre_sync.ui import rows as genre_sync_rows
from master_driver.ui.cards._card_base import add_scope_row, build_card_shell


def _persist_preferences(state: "AppState") -> None:
    """Save the shared parameter when the card changes it (D3, W3-10).

    Args:
        state: The Master Driver state holding the card variables.
    """
    genre_sync_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_genre_sync_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(
            body,
            state,
            "genre_sync_recursive",
            text=parameters.RECURSIVE.label,
        )
        GuideLink(
            body,
            "genre_sync.setup.rules",
            text="Guide: Resolution rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Genre Sync",
        toggle_var=state.module_toggles["genre_sync"],
        body_builder=_body,
    )
