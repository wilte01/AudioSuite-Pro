"""CUE Sheet Generator card for Master Driver UI.

Changed in 2.6.0: new card (PLAN_2026-11-03_2.6.0_feature_wave_2.md F-E8).

Changed in 3.4.0: the card offers the three fields the window offers — the
sheet file, the album title and the album artist — so a batch writes the same
sheet a hand run does.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).

Changed in 4.1.0: W4-11 uses the shared parameter rows and preference trace
from ``cue_sheet.ui.rows`` so the card matches the window (D1, D3, D6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from cue_sheet.ui import rows
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    """Render the CUE Sheet Generator's toggle, fields and caption.

    Args:
        parent: The card cell the window supplies.
        state: The driver's shared state.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "cue_sheet.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=2)

        variables = {
            "sheet_file": state.cue_sheet_output,
            "album_title": state.cue_sheet_album_title,
            "album_artist": state.cue_sheet_album_artist,
        }
        rows.sheet_file_row(body, variables["sheet_file"])
        rows.album_rows(body, variables)
        rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="CUE Sheet Generator",
        toggle_var=state.module_toggles["cue_sheet"],
        body_builder=_body,
    )
