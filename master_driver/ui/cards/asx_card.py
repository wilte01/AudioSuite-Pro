# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""ASX Playlist Extractor card for Master Driver UI.

Changed in 3.3.0: the scope switch is built by the shared card control, so it
leads the body like every other card's.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import add_scope_row, build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "asx_recursive", pady=(0, 2))
        tk.Label(
            body,
            text="Finds .asx playlists in sub-folders too.",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
        ).pack(fill="x")

    build_card_shell(
        parent,
        title="ASX Playlist Extractor",
        toggle_var=state.asx_extractor_toggle,
        body_builder=_body,
    )
