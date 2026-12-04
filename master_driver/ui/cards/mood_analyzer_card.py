"""Mood Analyzer card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the state variable the shared default seeds (REC-2).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from master_driver.ui.cards._card_base import (
    CardCheckEntryRow,
    CardCheckRow,
    CardEntryRow,
    SimpleCardSpec,
    build_simple_card,
)

_MOOD_SPEC = SimpleCardSpec(
    toggle="module_toggles:mood_analyzer",
    title="Mood Analyzer",
    rows=(
        CardEntryRow(
            label="Analysis Duration (s):", var_attr="mood_duration", label_width=26
        ),
        CardCheckRow(text="Include subfolders", var_attr="mood_recursive"),
        CardCheckEntryRow(check_attr="mood_parallel", var_attr="mood_workers"),
    ),
)


def build(parent: tk.Frame, state: "AppState") -> None:
    build_simple_card(parent, state, _MOOD_SPEC)
