"""Lyrics Manager card for Master Driver UI.

Changed in 4.1.0: all seven controls come from Lyrics Manager's shared
parameter definitions and row builders, use the window's labels and order,
offer the same provider combobox as the window, and save through the shared
preference store when the user changes them
(PLAN_2026-12-26_parameter_consistency.md W3-8).  Rebuilding the card does not
stack duplicate preference traces.  The scope switch takes its label straight
from the shared spec.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-2), built from the shared default.

Changed in 2.3.1: the card's three option Checkbuttons carry the full palette
(``fg``/``activeforeground``/``selectcolor``/``disabledforeground``), not just a
themed background, so their text follows a Dark or System(Dark) theme instead
of staying Tk's black default (PLAN_restoration_2026-10-31.md T-01).

Changed in 3.3.0: the scope switch leads the body, and the request timeout and
worker count are sliders drawn from the shared card controls, each showing its
current value above the track and its range to the right.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from lyrics_manager.core import parameters
from lyrics_manager.ui import rows as lyrics_rows
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_row,
    add_spec_slider_row,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W3-8).

    Args:
        state: The Master Driver state holding the card variables.
    """
    lyrics_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_lyrics_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "lyrics_recursive", text=parameters.RECURSIVE.label)

        GuideLink(
            body,
            "lyrics_manager.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        provider_var = getattr(state, parameters.STATE_VARIABLES["provider"])
        add_spec_choice_row(
            body,
            state,
            parameters.provider_spec(str(provider_var.get())),
            parameters.STATE_VARIABLES["provider"],
            label_width=26,
            combo_width=16,
            pady=1,
        )

        add_spec_slider_row(
            body,
            state,
            parameters.TIMEOUT,
            parameters.STATE_VARIABLES["request_timeout"],
            label_width=26,
        )

        tk.Checkbutton(
            body,
            variable=state.lyrics_skip_existing,
            text=parameters.SKIP_EXISTING.label,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
        ).pack(anchor="w", pady=1)

        tk.Checkbutton(
            body,
            variable=state.lyrics_plain_fallback,
            text=parameters.PLAIN_FALLBACK.label,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
        ).pack(anchor="w", pady=1)

        lyrics_rows.parallel_row(
            body,
            getattr(state, parameters.STATE_VARIABLES["parallel_mode"]),
            getattr(state, parameters.STATE_VARIABLES["max_workers"]),
            font=styles.FONT_CAPTION,
            length=150,
            pady=4,
        )
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Lyrics Manager",
        toggle_var=state.module_toggles["lyrics_manager"],
        body_builder=_body,
    )
