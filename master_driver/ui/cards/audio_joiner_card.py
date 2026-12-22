"""Audio Joiner card for the Master Driver UI.

Changed in 2.5.0: new tool (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E5).

Changed in 3.3.0: the gap and crossfade lengths are sliders, so the two numeric
settings are set the same way as every other card's.

Changed in 3.4.0: the output file row is the shared file control, so its Browse
button picks the file the joiner writes instead of leaving the path typed.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: the Output file row follows the segment order and precedes
the gap and crossfade sliders, mirroring the window (D43).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_file_row,
    add_slider_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "audio_joiner.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Segments (comma names):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=24,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=state.audio_joiner_order,
            width=22,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.7.0: the output file follows the segments and precedes
        # the gap and crossfade sliders, mirroring the window (D43).
        add_file_row(
            body,
            state,
            "Output file (optional):",
            "audio_joiner_output",
            title="Select Joined Output File",
            defaultextension=".wav",
            filetypes=[("WAV files", "*.wav"), ("All files", "*.*")],
        )

        add_slider_row(
            body,
            state,
            "Gap (ms):",
            "audio_joiner_gap_ms",
            from_=0,
            to=10000,
            resolution=100,
            label_width=24,
        )
        add_slider_row(
            body,
            state,
            "Crossfade (ms):",
            "audio_joiner_crossfade_ms",
            from_=0,
            to=10000,
            resolution=100,
            label_width=24,
        )

        tk.Checkbutton(
            body,
            text="Stream-copy when every segment already matches",
            variable=state.audio_joiner_copy,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

    build_card_shell(
        parent,
        title="Audio Joiner",
        toggle_var=state.module_toggles["audio_joiner"],
        body_builder=_body,
    )
