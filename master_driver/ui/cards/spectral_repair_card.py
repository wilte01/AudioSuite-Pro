"""Spectral Repair card for the Master Driver UI.

Changed in 3.0.0: initial version (F-M2 order #5).

Changed in 3.3.0: the operation is a fixed-choice combobox instead of a typed
field, and the attenuation is a slider over the negative gain the operation
accepts.

Changed in 3.4.0: the card offers the same choices the window offers.  The
operation list is the window's (:data:`EDITOR_OPERATIONS`), which leaves out
``replace`` because it needs a donor file the card cannot name; the selection's
start and end, the heal method and the FFT size are rows of their own, so a
batch repeats exactly the edit the window shows.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).

Changed in 4.1.0: every row comes from the shared Spectral Repair parameter
definition (W4-2).  The selection is one ``Time (s):`` row with inline start
and end fields and the shared ``0 = to end`` rule, matching the window; the
Regions editor is declared window-only in a card note.  Every setting saves
through the shared preference store when the user changes it, and rebuilding
the card does not stack duplicate preference traces.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_spec_choice_row,
    add_spec_slider_row,
    add_wrapping_caption,
    build_card_shell,
)
from spectral_repair.core import parameters
from spectral_repair.ui import rows as spectral_rows


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W4-2).

    Args:
        state: The Master Driver state holding the card variables.
    """
    spectral_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_spectral_repair_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Spectral Repair card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "spectral_repair.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        add_spec_choice_row(
            body,
            state,
            parameters.OPERATION,
            "spectral_repair_op",
            label_width=26,
            combo_width=12,
        )
        spectral_rows.spec_text_row(
            body,
            parameters.BAND,
            state.spectral_repair_band,
            label_width=26,
            entry_width=12,
        )
        spectral_rows.time_range_row(
            body,
            state.spectral_repair_start,
            state.spectral_repair_end,
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.ATTENUATION,
            "spectral_repair_db",
            label_width=26,
        )
        add_spec_choice_row(
            body,
            state,
            parameters.METHOD,
            "spectral_repair_method",
            label_width=26,
            combo_width=12,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.N_FFT,
            "spectral_repair_n_fft",
            label_width=26,
        )
        add_wrapping_caption(body, parameters.REGIONS_CARD_NOTE, pady=(2, 4))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Spectral Repair",
        toggle_var=state.module_toggles["spectral_repair"],
        body_builder=_body,
    )
