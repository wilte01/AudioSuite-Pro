"""Spectral Repair card for the Master Driver UI.

Changed in 3.0.0: initial version (F-M2 order #5).

Changed in 3.3.0: the operation is a fixed-choice combobox instead of a typed
field, and the attenuation is a slider over the negative gain the operation
accepts.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import add_slider_row, build_card_shell
from spectral_repair.core.file_processor import OPERATIONS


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

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Operation:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            row,
            textvariable=state.spectral_repair_op,
            values=OPERATIONS,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Band (Hz):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=state.spectral_repair_band,
            width=12,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        add_slider_row(
            body,
            state,
            "Attenuation (dB):",
            "spectral_repair_db",
            from_=-60,
            to=-1,
            resolution=1,
        )

    build_card_shell(
        parent,
        title="Spectral Repair",
        toggle_var=state.module_toggles["spectral_repair"],
        body_builder=_body,
    )
