"""ReplayGain Analyzer card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, above the LUFS slider, which
is the card's own discrete row: the chosen reference prints above the track,
the permitted preset span to its right, and the track is the one width every
card slider uses.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from master_driver.ui.cards._card_base import (
    add_discrete_slider_row,
    add_scope_row,
    build_card_shell,
)

LUFS_OPTIONS: tuple[float, ...] = (-12.0, -14.0, -16.0, -18.0, -23.0)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "rg_recursive")

        # The five permitted LUFS references are unevenly spaced, so the card's
        # discrete row snaps across preset index rather than the raw value; it
        # prints the resolved LUFS above the track and the span to its right.
        add_discrete_slider_row(
            body,
            state,
            "Reference LUFS",
            "rg_lufs",
            list(LUFS_OPTIONS),
            value_format="{:.1f}",
        )

    build_card_shell(
        parent,
        title="ReplayGain Analyzer",
        toggle_var=state.module_toggles["replaygain"],
        body_builder=_body,
    )
