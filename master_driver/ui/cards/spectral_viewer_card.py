"""Spectral Viewer card for Master Driver UI.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1).

Changed in 3.3.0: the export folder offers the shared Browse button, and the
FFT size and colour range are sliders bounded by the viewer's own accepted
ranges.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_slider_row,
    build_card_shell,
)

#: ``spectral_viewer.utils.cli_args`` refuses values outside these bounds.
_MIN_N_FFT = 256
_MAX_N_FFT = 16384
_MIN_DB_RANGE = 10
_MAX_DB_RANGE = 140


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Spectral Viewer card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        tk.Label(
            body,
            text="Renders an FFT spectrogram for each audio file. In a batch the\n"
            "window opens on the folder's first file; run `audiosuite spectrogram`\n"
            "to export a whole folder without the GUI.",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(0, 6))

        add_folder_row(
            body,
            state,
            "Export folder (optional):",
            "spectral_output_dir",
            title="Select Spectrogram Export Folder",
        )
        add_slider_row(
            body,
            state,
            "FFT size (samples):",
            "spectral_n_fft",
            from_=_MIN_N_FFT,
            to=_MAX_N_FFT,
            resolution=256,
        )
        add_slider_row(
            body,
            state,
            "Colour range (dB):",
            "spectral_db_range",
            from_=_MIN_DB_RANGE,
            to=_MAX_DB_RANGE,
            resolution=5,
        )

    build_card_shell(
        parent,
        title="Spectral Viewer",
        toggle_var=state.module_toggles["spectral_viewer"],
        body_builder=_body,
    )
