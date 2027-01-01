"""Library Statistics card for Master Driver UI.

Changed in 1.0.1: removes the dead completeness/detail widgets from the card.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.3.0: each optional export path offers the shared Browse button, so
the user picks the file instead of typing it, and the two fields stay optional.

Changed in 3.4.0: the card offers the window's three scan modes — Incremental
Scan, Full Scan and Direct Scan — instead of a two-value field beside a refresh
tick that duplicated one of them, and its Camelot tick reaches the export.

Changed in 3.4.0: the card offers the window's M3U and HTML exports beside CSV
and JSON, so a batch writes every file its own Export dialog can write.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: the Camelot column tick follows the export file rows it
belongs to, mirroring the window (D43).

Changed in 4.1.0: W4-9 uses the shared parameter rows, canonical labels and
export dialogs from ``library_stats.ui.rows`` so the card matches the window
(D1, D3, D6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from library_stats.core import parameters
from library_stats.ui import rows
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "library_stats.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        rows.scan_mode_row(
            body,
            state.library_stats_incremental,
            label_width=26,
            combo_width=16,
            pady=1,
        )

        export_variables = {
            spec.key: getattr(state, parameters.STATE_VARIABLES[spec.key])
            for spec in parameters.PARAMETERS
            if spec.kind == "folder"
        }
        rows.export_rows(body, export_variables, label_width=26)

        rows.camelot_row(body, state.library_stats_camelot, pady=(4, 0))
        rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Library Statistics Dashboard",
        toggle_var=state.library_stats_toggle,
        body_builder=_body,
    )
