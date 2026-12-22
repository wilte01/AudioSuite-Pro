"""Pitch / Time card for the Master Driver UI.

The card emits one mode, never both: the tool's command refuses a launch that
sets two modes at once, so the choice here is the choice the run makes.

Changed in 2.7.0: new tool (PLAN_2026-11-03_2.7.0_feature_wave_3.md F-S4).
Changed in 2.7.0: the Tempo / Pitch row is labelled "Change:", the same name
the window uses and the one the driver's run-mode row does not already take.
Changed in 3.3.0: the rate and pitch shift are sliders over the shared DSP
limits, so neither can be dragged outside what the tool accepts.

Changed in 3.4.0: the pitch slider steps by 0.1 semitone, the window's own
step, so a drag can land on the same shift either way.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: the Change mode row precedes both sliders, because the mode
decides which slider takes part (D43).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.dsp_time_pitch import (
    MAX_RATE,
    MAX_SEMITONES,
    MIN_RATE,
    MIN_SEMITONES,
)
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import add_slider_row, build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "pitch_time.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        # Changed in 3.7.0: the mode row comes first because it decides which
        # slider takes part (D43).
        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(4, 0))
        tk.Label(
            row,
            text="Change:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=24,
            anchor="w",
        ).pack(side=tk.LEFT)
        for value, text in (("tempo", "Tempo (rate)"), ("pitch", "Pitch (semitones)")):
            tk.Radiobutton(
                row,
                text=text,
                variable=state.pitch_time_mode,
                value=value,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=(0, 10))

        add_slider_row(
            body,
            state,
            "Tempo rate (factor):",
            "pitch_time_rate",
            from_=MIN_RATE,
            to=MAX_RATE,
            resolution=0.05,
            label_width=24,
        )
        add_slider_row(
            body,
            state,
            "Pitch shift (semitones):",
            "pitch_time_semitones",
            from_=MIN_SEMITONES,
            to=MAX_SEMITONES,
            resolution=0.1,
            label_width=24,
        )

    build_card_shell(
        parent,
        title="Pitch / Time",
        toggle_var=state.module_toggles["pitch_time"],
        body_builder=_body,
    )
