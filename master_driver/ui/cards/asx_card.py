# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""ASX Playlist Extractor card for Master Driver UI.

Changed in 3.3.0: the scope switch is built by the shared card control, so it
leads the body like every other card's.
Changed in 3.5.1: the sub-folder caption becomes a Guide link to the Setup
Include subfolders section (Phase 6).
Changed in 4.1.0: W4-14 builds the scope from the shared parameter definition,
uses the window's canonical Guide link and saves through the shared store.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from asx_extractor.core import parameters
from asx_extractor.ui import rows as asx_rows
from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import add_scope_row, build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(
            body,
            state,
            parameters.STATE_VARIABLES[parameters.RECURSIVE.key],
            text=parameters.RECURSIVE.label,
            pady=(0, 2),
        )
        GuideLink(
            body,
            "asx_extractor.setup.recursive",
            text="Guide: Include Subfolders",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")
        asx_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="ASX Playlist Extractor",
        toggle_var=state.asx_extractor_toggle,
        body_builder=_body,
    )
