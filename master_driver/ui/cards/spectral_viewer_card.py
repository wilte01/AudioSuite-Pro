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
Changed in 4.1.0: every row comes from the shared Spectral Viewer parameter
definition and rows, including the one-row Time (s): window and the shared
validation caption, and every edit saves through the shared preference store
when the user changes it (PLAN_2026-12-26_parameter_consistency.md W4-7).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import build_card_shell
from spectral_viewer.core import parameters
from spectral_viewer.ui import rows as spectral_rows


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

        spectral_rows.output_row(
            body,
            state.spectral_output_dir,
            lambda: spectral_rows.browse_export_folder(state.spectral_output_dir),
            label_width=26,
            pady=1,
        )
        spectral_rows.time_range_row(
            body,
            state.spectral_start_s,
            state.spectral_end_s,
            label_width=26,
            pady=1,
        )
        spectral_rows.max_freq_row(
            body,
            state.spectral_max_freq,
            label_width=26,
            pady=1,
        )
        spectral_rows.validation_caption(
            body,
            start_var=state.spectral_start_s,
            end_var=state.spectral_end_s,
            max_freq_var=state.spectral_max_freq,
        )
        spectral_rows.slider_row(
            body,
            parameters.DB_RANGE,
            state.spectral_db_range,
            label_width=26,
            length=150,
        )
        spectral_rows.slider_row(
            body,
            parameters.N_FFT,
            state.spectral_n_fft,
            label_width=26,
            length=150,
        )
        spectral_rows.choice_row(
            body,
            parameters.CMAP,
            state.spectral_cmap,
            label_width=26,
            combo_width=12,
            pady=1,
        )
        spectral_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Spectral Viewer",
        toggle_var=state.module_toggles["spectral_viewer"],
        body_builder=_body,
    )
