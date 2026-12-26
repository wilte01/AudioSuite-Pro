# Changed in 4.1.0: the card rows come from Track Splitter's one parameter
# definition, matching the window's labels, order, choices, required caption,
# Browse title and shared saved store (PLAN_2026-12-26_parameter_consistency.md
# W2-1).
"""Track Splitter card for the Master Driver UI.

Changed in 2.5.0: new tool (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E4).

Changed in 3.3.0: the gap settings are sliders, and the optional output folder
offers the shared Browse button.

Changed in 3.4.0: the card offers the naming pattern its window offers, and the
two length sliders step at the window's own values (10 ms, 100 ms) so a drag
lands on the same settings either way.

Changed in 3.4.0: the boundary list and the naming-pattern rule come from the
tool's core, and a bad pattern shows the tool's reason on the card.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: the Output folder row leads the body, mirroring the window
and putting the destination before the options it belongs to (D43).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_card_message,
    add_folder_row,
    add_spec_choice_row,
    add_spec_slider_row,
    add_wrapping_caption,
    build_card_shell,
)
from track_splitter.core import parameters
from track_splitter.utils import config as track_preferences


def _persist_preferences(state: "AppState") -> None:
    """Save each shared value when the card changes it (D3).

    The seven values live in the tool's own shared store, not in the driver's
    nested ``card_settings`` copy, so a fresh window opens on what the card
    last showed.

    Args:
        state: The Master Driver state holding the card variables.
    """
    state.track_splitter_output_dir.trace_add(
        "write",
        lambda *_: track_preferences.save_output_dir(
            str(state.track_splitter_output_dir.get())
        ),
    )
    state.track_splitter_min_silence.trace_add(
        "write",
        lambda *_: track_preferences.save_min_silence(
            str(state.track_splitter_min_silence.get())
        ),
    )
    state.track_splitter_silence_db.trace_add(
        "write",
        lambda *_: track_preferences.save_silence_db(
            str(state.track_splitter_silence_db.get())
        ),
    )
    state.track_splitter_min_track.trace_add(
        "write",
        lambda *_: track_preferences.save_min_track(
            str(state.track_splitter_min_track.get())
        ),
    )
    state.track_splitter_boundary.trace_add(
        "write",
        lambda *_: track_preferences.save_boundary(
            str(state.track_splitter_boundary.get())
        ),
    )
    state.track_splitter_naming.trace_add(
        "write",
        lambda *_: track_preferences.save_naming(
            str(state.track_splitter_naming.get())
        ),
    )
    state.track_splitter_cue.trace_add(
        "write",
        lambda *_: track_preferences.save_cue(bool(state.track_splitter_cue.get())),
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "track_splitter.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        # Changed in 3.7.0: the destination leads the body, as in the window
        # (D43).
        add_folder_row(
            body,
            state,
            parameters.OUTPUT_DIR.label,
            parameters.STATE_VARIABLES["output_dir"],
            title=parameters.OUTPUT_DIR_DIALOG_TITLE,
            label_width=22,
        )
        add_wrapping_caption(body, parameters.OUTPUT_DIR_HINT, pady=(0, 4))

        add_spec_slider_row(
            body,
            state,
            parameters.MIN_SILENCE,
            parameters.STATE_VARIABLES["min_silence"],
            label_width=22,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.SILENCE_DB,
            parameters.STATE_VARIABLES["silence_db"],
            label_width=22,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.MIN_TRACK,
            parameters.STATE_VARIABLES["min_track"],
            label_width=22,
        )
        add_spec_choice_row(
            body,
            state,
            parameters.BOUNDARY,
            parameters.STATE_VARIABLES["boundary"],
            label_width=22,
            combo_width=30,
        )

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text=parameters.NAMING.label,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=22,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=state.track_splitter_naming,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, fill="x", expand=True, padx=6)
        add_card_message(
            body,
            lambda: parameters.naming_caption(state.track_splitter_naming.get()),
            [state.track_splitter_naming],
        )

        tk.Checkbutton(
            body,
            text=parameters.CUE.label,
            variable=state.track_splitter_cue,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Track Splitter",
        toggle_var=state.module_toggles["track_splitter"],
        body_builder=_body,
    )
