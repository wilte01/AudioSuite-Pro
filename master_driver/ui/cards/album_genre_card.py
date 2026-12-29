"""Album Genre Tagger card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (Q-2's album-grouping follow-up).

Changed in 3.3.0: the scope switch leads the body, above the description, and
the minimum coverage is a slider.
Changed in 3.5.1: the description and coverage caption become one Guide link
to the Overview (Phase 6).
Changed in 4.1.0: both controls come from Album Genre Tagger's shared
parameter definitions and row builders.  The coverage slider uses the window's
Minimum Coverage (%): label and bounds, and both settings save through the
shared preference store when the user changes them
(PLAN_2026-12-26_parameter_consistency.md W3-3).  Rebuilding the card does not
stack duplicate preference traces.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from album_genre_tagger.core import parameters
from album_genre_tagger.ui import rows as album_genre_rows
from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_slider_row,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-3).

    Args:
        state: The Master Driver state holding the card variables.
    """
    if getattr(state, "_album_genre_preferences_traced", False) is True:
        return
    setattr(state, "_album_genre_preferences_traced", True)
    album_genre_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()}
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        scope = add_scope_row(body, state, "album_genre_recursive")
        scope.configure(text=parameters.RECURSIVE.label)

        GuideLink(
            body,
            "album_genre_tagger.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        add_spec_slider_row(
            body,
            state,
            parameters.MIN_COVERAGE,
            parameters.STATE_VARIABLES["min_coverage"],
            label_width=28,
        )
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Album Genre Tagger",
        toggle_var=state.module_toggles["album_genre"],
        body_builder=_body,
    )
