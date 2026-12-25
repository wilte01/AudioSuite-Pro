"""ReplayGain Analyzer card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, above the LUFS slider, which
is the card's own discrete row: the chosen reference prints above the track,
the permitted preset span to its right, and the track is the one width every
card slider uses.

Changed in 3.8.0: adds the Tag format selector below the LUFS reference with
Auto, ReplayGain and R128 labels while the state keeps the lowercase CLI
values (plan WP-11).
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.replaygain_tags import (
    TAG_MODE_LABELS,
    tag_mode_argument,
    tag_mode_label,
)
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

        tag_row = tk.Frame(body, bg=styles.BG_WHITE)
        tag_row.pack(fill="x", pady=(4, 1))
        tk.Label(
            tag_row,
            text="Tag format:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=18,
            anchor="w",
        ).pack(side=tk.LEFT)
        display_var = tk.StringVar(
            master=body, value=tag_mode_label(state.rg_tag_mode.get())
        )

        def _sync_display(*_args: object) -> None:
            label = tag_mode_label(state.rg_tag_mode.get())
            if display_var.get() != label:
                display_var.set(label)

        def _commit_selection(_event: object = None) -> None:
            state.rg_tag_mode.set(tag_mode_argument(display_var.get()))

        state.rg_tag_mode.trace_add("write", _sync_display)
        combo = ttk.Combobox(
            tag_row,
            textvariable=display_var,
            values=list(TAG_MODE_LABELS),
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
        )
        combo.pack(side=tk.LEFT, padx=6)
        combo.bind("<<ComboboxSelected>>", _commit_selection)

    build_card_shell(
        parent,
        title="ReplayGain Analyzer",
        toggle_var=state.module_toggles["replaygain"],
        body_builder=_body,
    )
