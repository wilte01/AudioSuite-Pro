"""Genre Sync card for Master Driver UI.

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

from master_driver.ui.cards._card_base import (
    CardGuideLink,
    SimpleCardSpec,
    build_simple_card,
)

_GENRE_SYNC_SPEC = SimpleCardSpec(
    toggle="module_toggles:genre_sync",
    title="Genre Sync",
    scope_attr="genre_sync_recursive",
    rows=(
        CardGuideLink(
            target_key="genre_sync.setup.rules",
            text="Guide: Resolution rules",
        ),
    ),
)


def build(parent: tk.Frame, state: "AppState") -> None:
    build_simple_card(parent, state, _GENRE_SYNC_SPEC)
