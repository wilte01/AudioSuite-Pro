"""Spectral Repair card for the Master Driver UI.

Changed in 3.0.0: initial version (F-M2 order #5).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Spectral Repair card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        tk.Label(
            body,
            text="Opens the file's spectrogram. Drag a region, apply a measured\n"
            "repair and save it; `audiosuite spectral` repeats one saved\n"
            "selection across a whole folder.",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(0, 6))

        for label, variable in (
            ("Operation:", state.spectral_repair_op),
            ("Band (Hz):", state.spectral_repair_band),
            ("Attenuation (dB):", state.spectral_repair_db),
        ):
            row = tk.Frame(body, bg=styles.BG_WHITE)
            row.pack(fill="x", pady=1)
            tk.Label(
                row,
                text=label,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                width=26,
                anchor="w",
            ).pack(side=tk.LEFT)
            tk.Entry(
                row,
                textvariable=variable,
                width=12,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                insertbackground=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=6)

    build_card_shell(
        parent,
        title="Spectral Repair",
        toggle_var=state.module_toggles["spectral_repair"],
        body_builder=_body,
    )
