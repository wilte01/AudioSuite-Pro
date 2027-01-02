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

Changed in 4.1.0: W4-12 uses the shared parameter rows and preference trace
from ``pitch_time.ui.rows`` so the card matches the window (D1, D3, D6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import _SLIDER_LENGTH, build_card_shell
from pitch_time.ui import rows as pitch_rows


def build(parent: tk.Frame, state: "AppState") -> None:
    """Render the Pitch / Time toggle, choices, sliders and guide link.

    Args:
        parent: The card cell the window supplies.
        state: The driver's shared state.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "pitch_time.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        pitch_rows.mode_row(body, state.pitch_time_mode)
        pitch_rows.slider_rows(
            body,
            {
                "rate": state.pitch_time_rate,
                "semitones": state.pitch_time_semitones,
            },
            length=_SLIDER_LENGTH,
        )
        pitch_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Pitch / Time",
        toggle_var=state.module_toggles["pitch_time"],
        body_builder=_body,
    )
