# Changed in 2.6.0: adds the Exact matching control (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""duplicate_finder_card.py — Duplicate Finder module card.

Changed in 2.3.0: Duplicate Finder's Master Driver card (F-02).

Changed in 3.3.0: the similarity is a slider and the quarantine folder offers
the shared Browse button.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from duplicate_finder.core.disposition import DISPOSITIONS
from duplicate_finder.core.models import EXACT_MODES
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_slider_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_slider_row(
            body,
            state,
            "Similarity (0.01\u20131.00):",
            "duplicate_threshold",
            from_=0.01,
            to=1.0,
            resolution=0.01,
        )

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=(4, 1))
        tk.Label(
            r2,
            text="On duplicate:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r2,
            textvariable=state.duplicate_disposition,
            state="readonly",
            width=18,
            font=styles.FONT_BODY,
            values=DISPOSITIONS,
        ).pack(side=tk.LEFT, padx=6)

        r3 = tk.Frame(body, bg=styles.BG_WHITE)
        r3.pack(fill="x", pady=(4, 1))
        tk.Label(
            r3,
            text="Exact matching:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r3,
            textvariable=state.duplicate_exact_mode,
            state="readonly",
            width=18,
            font=styles.FONT_BODY,
            values=EXACT_MODES,
        ).pack(side=tk.LEFT, padx=6)

        add_folder_row(
            body,
            state,
            "Quarantine folder (blank: default):",
            "duplicate_quarantine_dir",
            title="Select Quarantine Folder",
        )

    build_card_shell(
        parent,
        title="Duplicate Finder",
        toggle_var=state.module_toggles["duplicate_finder"],
        body_builder=_body,
    )
