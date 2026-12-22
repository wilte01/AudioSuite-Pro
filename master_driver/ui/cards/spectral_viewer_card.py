"""Spectral Viewer card for Master Driver UI.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1).

Changed in 3.3.0: the export folder offers the shared Browse button, and the
FFT size and colour range are sliders bounded by the viewer's own accepted
ranges.

Changed in 3.4.0: the card offers the colour map the window offers, from the
viewer's own list, so a batch renders the image the window would.

Changed in 3.4.0: the card also has the window's Time window start and end and
its Max frequency, so a batch renders the slice the card shows.

Changed in 3.4.0: the FFT and colour-range bounds come from the tool's parser
module, the typed window and frequency are checked against the viewer's own
rule, and a batch with an export folder runs the headless export path.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: field order mirrors the window (D43): the time window and
Max frequency come before Colour range, FFT size and Colour map.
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
from spectral_viewer.core.spectrogram import CMAP_CHOICES
from spectral_viewer.utils.cli_args import (
    MAX_DB_RANGE,
    MAX_N_FFT,
    MIN_DB_RANGE,
    MIN_N_FFT,
    window_error,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Spectral Viewer card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "spectral_viewer.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        add_folder_row(
            body,
            state,
            "Export folder (optional):",
            "spectral_output_dir",
            title="Select Spectrogram Export Folder",
        )

        # Changed in 3.4.0: the two typed fields the window offers. A time and
        # a frequency depend on the file, so the window types them in and the
        # card does the same; 0 keeps the whole file and the full range.
        def _typed_row(label: str, var_attr: str) -> None:
            """Pack one typed number row bound to *var_attr*."""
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
                textvariable=getattr(state, var_attr),
                width=10,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                insertbackground=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=6)

        _typed_row("Time window start (s):", "spectral_start_s")
        _typed_row("Time window end (s):", "spectral_end_s")
        _typed_row("Max frequency (Hz):", "spectral_max_freq")
        add_card_message(
            body,
            lambda: window_error(
                state.spectral_start_s.get(),
                state.spectral_end_s.get(),
                state.spectral_max_freq.get(),
            ),
            [
                state.spectral_start_s,
                state.spectral_end_s,
                state.spectral_max_freq,
            ],
        )

        # Changed in 3.7.0: the sliders follow the window's field order (D43).
        add_slider_row(
            body,
            state,
            "Colour range (dB):",
            "spectral_db_range",
            from_=MIN_DB_RANGE,
            to=MAX_DB_RANGE,
            resolution=5,
        )
        add_slider_row(
            body,
            state,
            "FFT size (samples):",
            "spectral_n_fft",
            from_=MIN_N_FFT,
            to=MAX_N_FFT,
            resolution=256,
        )

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Colour map:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            row,
            textvariable=state.spectral_cmap,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=CMAP_CHOICES,
        ).pack(side=tk.LEFT, padx=6)

    build_card_shell(
        parent,
        title="Spectral Viewer",
        toggle_var=state.module_toggles["spectral_viewer"],
        body_builder=_body,
    )
