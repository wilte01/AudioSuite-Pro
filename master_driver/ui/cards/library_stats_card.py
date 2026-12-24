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
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from library_stats.utils.cli_args import SCAN_MODES
from master_driver.ui.cards._card_base import add_file_row, build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "library_stats.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        r0 = tk.Frame(body, bg=styles.BG_WHITE)
        r0.pack(fill="x", pady=1)
        tk.Label(
            r0,
            text="Scan Mode:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r0,
            textvariable=state.library_stats_incremental,
            state="readonly",
            width=16,
            font=styles.FONT_BODY,
            values=SCAN_MODES,
        ).pack(side=tk.LEFT, padx=6)

        add_file_row(
            body,
            state,
            "Export CSV (optional):",
            "library_stats_export_csv",
            title="Export Library Statistics as CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        add_file_row(
            body,
            state,
            "Export JSON (optional):",
            "library_stats_export_json",
            title="Export Library Statistics as JSON",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        add_file_row(
            body,
            state,
            "Export M3U (optional):",
            "library_stats_export_m3u",
            title="Export the library as an M3U playlist",
            defaultextension=".m3u",
            filetypes=[("M3U playlists", "*.m3u")],
        )
        add_file_row(
            body,
            state,
            "Export HTML (optional):",
            "library_stats_export_html",
            title="Export Library Statistics as HTML",
            defaultextension=".html",
            filetypes=[("HTML files", "*.html")],
        )
        # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
        add_file_row(
            body,
            state,
            "Export Rekordbox XML (optional):",
            "library_stats_export_rekordbox",
            title="Export the library as a Rekordbox XML collection",
            defaultextension=".xml",
            filetypes=[("Rekordbox XML files", "*.xml")],
        )

        # Changed in 3.7.0: the Camelot column tick follows the export file
        # rows it belongs to, mirroring the window (D43).
        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=1)
        tk.Checkbutton(
            r1,
            text="Camelot column in the CSV export",
            variable=state.library_stats_camelot,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

    build_card_shell(
        parent,
        title="Library Statistics Dashboard",
        toggle_var=state.library_stats_toggle,
        body_builder=_body,
    )
