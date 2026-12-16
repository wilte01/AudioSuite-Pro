"""Tag Editor card for Master Driver UI.

Changed in 3.5.1: the description becomes a Guide link to the Overview (Phase 6).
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

_TAG_EDITOR_SPEC = SimpleCardSpec(
    toggle="module_toggles:tag_editor",
    title="Tag Editor",
    rows=(
        CardGuideLink(
            target_key="tag_editor.overview",
            text="Guide: Overview",
        ),
    ),
)


def build(parent: tk.Frame, state: "AppState") -> None:
    build_simple_card(parent, state, _TAG_EDITOR_SPEC)
