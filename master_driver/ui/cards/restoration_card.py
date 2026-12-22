"""restoration_card.py — Restoration module card.

The card carries the mode and both modes' settings, because one run applies one
mode and the driver passes all of them to the tool's parser: switching mode in
the card never leaves a stale value from the other mode behind.  The card keeps
the tool's shipped name ("Restoration (Declip)") so presets, the guide registry
and the undo history keep referring to the same tool.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-2).

Changed in 2.3.0: Restoration (Declip)'s Master Driver card (F-08a).

Changed in 3.3.0: the scope switch leads the body, and every numeric setting is
a slider bounded by the range the tool's own parser accepts.

Changed in 3.4.0: every slider is bounded and stepped exactly as the window's
is, and the mode list is the tool's own ``MODES``, so a batch and a hand run
can select the same repair.

Changed in 3.6.0: an optional ordered Stages field carries ``--stages`` (WP-3).

Changed in 3.7.0: Stages precedes Repair mode, because a stage list decides
which repair runs (D43).
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_slider_row,
    build_card_shell,
)
from restoration.core.file_processor import MODES


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "restoration_recursive")

        # Changed in 3.7.0: Stages comes before Repair mode because a stage
        # list decides which repair runs (D43).
        stages_row = tk.Frame(body, bg=styles.BG_WHITE)
        stages_row.pack(fill="x", pady=1)
        tk.Label(
            stages_row,
            text="Stages (optional):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            stages_row,
            textvariable=state.restore_stages,
            width=22,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)
        tk.Label(
            stages_row,
            text="e.g. declip,decrackle",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
        ).pack(side=tk.LEFT)

        r0 = tk.Frame(body, bg=styles.BG_WHITE)
        r0.pack(fill="x", pady=1)
        tk.Label(
            r0,
            text="Repair mode:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r0,
            textvariable=state.restore_mode,
            values=list(MODES),
            state="readonly",
            width=10,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)

        add_slider_row(
            body,
            state,
            "Clipping Threshold:",
            "restore_threshold",
            from_=0.50,
            to=1.00,
            resolution=0.01,
        )
        add_slider_row(
            body,
            state,
            "Max Plateau Width (ms):",
            "restore_max_run",
            from_=1,
            to=100,
            resolution=1,
        )

        # Changed in 3.0.0: the de-crackle settings (F-M4 order #6).
        add_slider_row(
            body,
            state,
            "Click Ratio over Median (> 1):",
            "restore_crackle_ratio",
            from_=2.0,
            to=10.0,
            resolution=0.1,
        )
        add_slider_row(
            body,
            state,
            "Max Click Width (ms):",
            "restore_crackle_max_ms",
            from_=1.0,
            to=20.0,
            resolution=0.5,
        )

        # Changed in 3.0.0: the wow/flutter threshold (F-M4 order #7).
        add_slider_row(
            body,
            state,
            "Min Pitch Drift (cents):",
            "restore_wow_drift",
            from_=0.5,
            to=20.0,
            resolution=0.5,
        )

        # Changed in 3.0.0: the de-reverb's reverb time (F-M4 order #8).
        add_slider_row(
            body,
            state,
            "Reverb Time (s):",
            "restore_dereverb_rt60",
            from_=0.2,
            to=2.0,
            resolution=0.1,
        )

    build_card_shell(
        parent,
        title="Restoration (Declip)",
        toggle_var=state.module_toggles["restoration"],
        body_builder=_body,
    )
