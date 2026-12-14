"""Spectral Repair card for the Master Driver UI.

Changed in 3.0.0: initial version (F-M2 order #5).

Changed in 3.3.0: the operation is a fixed-choice combobox instead of a typed
field, and the attenuation is a slider over the negative gain the operation
accepts.

Changed in 3.3.1: the card offers the same choices the window offers.  The
operation list is the window's (:data:`EDITOR_OPERATIONS`), which leaves out
``replace`` because it needs a donor file the card cannot name; the selection's
start and end, the heal method and the FFT size are rows of their own, so a
batch repeats exactly the edit the window shows.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import add_slider_row, build_card_shell
from spectral_repair.ui.setup_tab import EDITOR_METHODS, EDITOR_OPERATIONS
from spectral_repair.utils.cli_args import MAX_N_FFT, MIN_N_FFT


def _labeled_row(body: tk.Frame, text: str) -> tk.Frame:
    """Pack a caption row and return it for the control beside the caption."""
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)
    tk.Label(
        row,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    return row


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

        ttk.Combobox(
            _labeled_row(body, "Operation:"),
            textvariable=state.spectral_repair_op,
            values=EDITOR_OPERATIONS,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)

        tk.Entry(
            _labeled_row(body, "Band (Hz):"),
            textvariable=state.spectral_repair_band,
            width=12,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        for label, attr in (
            ("Start (s):", "spectral_repair_start"),
            ("End (s, 0 = to end):", "spectral_repair_end"),
        ):
            tk.Entry(
                _labeled_row(body, label),
                textvariable=getattr(state, attr),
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

        ttk.Combobox(
            _labeled_row(body, "Heal method:"),
            textvariable=state.spectral_repair_method,
            values=EDITOR_METHODS,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)

        add_slider_row(
            body,
            state,
            "FFT size (samples):",
            "spectral_repair_n_fft",
            from_=MIN_N_FFT,
            to=MAX_N_FFT,
            resolution=256,
        )

    build_card_shell(
        parent,
        title="Spectral Repair",
        toggle_var=state.module_toggles["spectral_repair"],
        body_builder=_body,
    )
