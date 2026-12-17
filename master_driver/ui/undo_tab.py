"""The Master Driver's UNDO tab.

Changed in 3.5.1: the Undo Tag Edits card leaves the UTIL grid for its own
tab, after UTIL.  It opens the standalone Undo Tag Edits window on demand and
is not a batch step, so this tab has no folder bar, control strip or LAUNCH
button.  The card is the same implementation the UTIL tab used.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink

from .cards import undo_tag_edits_card

if TYPE_CHECKING:
    from ..state.app_state import AppState


def build(parent: tk.Frame, state: "AppState", on_open: "Callable[[], None]") -> None:
    """Build the UNDO tab: one open Undo Tag Edits card and its guide link.

    Args:
        parent: The parent frame to pack into.
        state: The shared driver app state.
        on_open: Callback that opens the Undo Tag Edits window.
    """
    GuideLink(
        parent,
        "master_driver.undo",
        text="Guide: Undo Tag Edits",
        bg=styles.BG_APP,
    ).pack(anchor="w", padx=20, pady=(12, 0))

    card_host = tk.Frame(parent, bg=styles.BG_APP)
    card_host.pack(fill="x", padx=20, pady=(8, 12))
    undo_tag_edits_card.build(card_host, state, on_open, start_expanded=True)
