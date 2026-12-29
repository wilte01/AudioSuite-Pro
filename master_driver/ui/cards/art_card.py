# Changed in 2.3.1: the widget's text colours follow the suite theme instead of
# Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).
# Changed in 3.3.0: the card carries *Include subfolders*, bound to
# ``AppState.art_sync_recursive`` and appended to the card's argv as a pair;
# the scope switch leads the body.
# Changed in 3.3.0: the three numeric drop-downs are sliders over the same
# stops, read from the shared choice lists the tool's own tab offers.
# Changed in 4.1.0: all five controls come from Album Art Sync's shared
# parameter definitions and row builders, use the window's labels and order,
# and save through the shared preference store when the user changes them
# (PLAN_2026-12-26_parameter_consistency.md W3-4).  Rebuilding the card does
# not stack duplicate preference traces.
"""Album Art Sync card for Master Driver UI."""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from album_art_sync.core import parameters
from album_art_sync.ui import rows as album_art_rows
from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_slider_row,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-4).

    Args:
        state: The Master Driver state holding the card variables.
    """
    album_art_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_album_art_sync_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        scope = add_scope_row(body, state, "art_sync_recursive")
        scope.configure(text=parameters.RECURSIVE.label)

        add_spec_choice_slider_row(
            body,
            state,
            parameters.EMBED_SIZE,
            parameters.STATE_VARIABLES["embed_size"],
            range_text=parameters.EMBED_SIZE_RANGE_TEXT,
        )
        add_spec_choice_slider_row(
            body,
            state,
            parameters.MIN_DIMENSION,
            parameters.STATE_VARIABLES["min_dimension"],
        )
        add_spec_choice_slider_row(
            body,
            state,
            parameters.MATCH_THRESHOLD,
            parameters.STATE_VARIABLES["match_threshold"],
        )
        album_art_rows.switch_button(
            body,
            parameters.PURGE,
            getattr(state, parameters.STATE_VARIABLES["purge"]),
            font=styles.FONT_CAPTION,
        ).pack(anchor="w", pady=(4, 1))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Album Art Sync",
        toggle_var=state.module_toggles["art"],
        body_builder=_body,
    )
