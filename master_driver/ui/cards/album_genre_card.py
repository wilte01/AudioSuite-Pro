"""Album Genre Tagger card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (Q-2's album-grouping follow-up).

Changed in 3.3.0: the scope switch leads the body, above the description, and
the minimum coverage is a slider.
Changed in 3.5.1: the description and coverage caption become one Guide link
to the Overview (Phase 6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_slider_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "album_genre_recursive")

        GuideLink(
            body,
            "album_genre_tagger.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        add_slider_row(
            body,
            state,
            "Min. Coverage %:",
            "album_genre_coverage",
            from_=0,
            to=100,
        )

    build_card_shell(
        parent,
        title="Album Genre Tagger",
        toggle_var=state.module_toggles["album_genre"],
        body_builder=_body,
    )
