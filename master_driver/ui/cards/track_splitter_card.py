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
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_card_message,
    add_folder_row,
    add_slider_row,
    build_card_shell,
)
from track_splitter.core.models import BOUNDARY_RULES
from track_splitter.core.naming import pattern_error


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
            "Output folder (optional):",
            "track_splitter_output_dir",
            title="Select Track Splitter Output Folder",
            label_width=24,
        )

        add_slider_row(
            body,
            state,
            "Minimum silence (ms):",
            "track_splitter_min_silence",
            from_=50,
            to=5000,
            resolution=10,
            label_width=24,
        )
        add_slider_row(
            body,
            state,
            "Silence threshold (dBFS):",
            "track_splitter_silence_db",
            from_=-120,
            to=-1,
            resolution=1,
            label_width=24,
        )
        add_slider_row(
            body,
            state,
            "Minimum track (ms):",
            "track_splitter_min_track",
            from_=500,
            to=60000,
            resolution=100,
            label_width=24,
        )

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Boundary:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=24,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            row,
            textvariable=state.track_splitter_boundary,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=BOUNDARY_RULES,
        ).pack(side=tk.LEFT, padx=6)

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Naming pattern:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=24,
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
            lambda: pattern_error(state.track_splitter_naming.get()),
            [state.track_splitter_naming],
        )

        tk.Checkbutton(
            body,
            text="Write a CUE sheet beside the tracks",
            variable=state.track_splitter_cue,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

    build_card_shell(
        parent,
        title="Track Splitter",
        toggle_var=state.track_splitter_toggle,
        body_builder=_body,
    )
