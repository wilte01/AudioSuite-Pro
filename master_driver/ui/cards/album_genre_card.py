"""Album Genre Tagger card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (Q-2's album-grouping follow-up).

Changed in 3.3.0: the scope switch leads the body, above the description, and
the minimum coverage is a slider.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_slider_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "album_genre_recursive")

        tk.Label(
            body,
            text="Consolidates TITLEGENRE tags into ALBUMGENRE & ALBUMDERIVED",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
        ).pack(anchor="w", pady=(0, 6))

        add_slider_row(
            body,
            state,
            "Min. Coverage %:",
            "album_genre_coverage",
            from_=0,
            to=100,
        )
        tk.Label(
            body,
            text="(min % of files with TITLEGENRE)",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(anchor="w", fill="x")

    build_card_shell(
        parent,
        title="Album Genre Tagger",
        toggle_var=state.module_toggles["album_genre"],
        body_builder=_body,
    )
