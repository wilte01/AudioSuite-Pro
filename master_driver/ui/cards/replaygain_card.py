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

Changed in 4.1.0: the four controls come from the shared parameter definitions
and row builders.  The LUFS row uses the window's Target LUFS Level label and
span, the Tag format row binds its display labels to the stored id, the
lossless MP3 gain switch matches the window, and user changes save through the
shared preference store (PLAN_2026-12-26_parameter_consistency.md W3-2).  The
scope label is taken from the shared spec, and rebuilding the card does not
stack duplicate preference traces.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_row,
    add_spec_choice_slider_row,
    build_card_shell,
)
from replaygain_analyzer.core import parameters
from replaygain_analyzer.ui import rows as replaygain_rows


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-2).

    Args:
        state: The Master Driver state holding the card variables.
    """
    if getattr(state, "_replaygain_preferences_traced", False) is True:
        return
    setattr(state, "_replaygain_preferences_traced", True)
    replaygain_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()}
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        scope = add_scope_row(body, state, "rg_recursive")
        scope.configure(text=parameters.RECURSIVE.label)

        add_spec_choice_slider_row(
            body,
            state,
            parameters.TARGET_LUFS,
            parameters.STATE_VARIABLES["target_lufs"],
            range_text=parameters.TARGET_LUFS_RANGE_TEXT,
            label_width=22,
        )

        add_spec_choice_row(
            body,
            state,
            parameters.TAG_MODE,
            parameters.STATE_VARIABLES["tag_mode"],
            label_width=22,
        )

        replaygain_rows.switch_button(
            body,
            parameters.APPLY_GAIN,
            getattr(state, parameters.STATE_VARIABLES["apply_lossless_gain"]),
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=(4, 1))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="ReplayGain Analyzer",
        toggle_var=state.module_toggles["replaygain"],
        body_builder=_body,
    )
