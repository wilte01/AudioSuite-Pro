"""restoration_card.py — Restoration module card.

The card carries the mode and both modes' settings, because one run applies one
mode and the driver passes all of them to the tool's parser: switching mode in
the card never leaves a stale value from the other mode behind.  The card keeps
the tool's shipped name ("Restoration (Declip)") so presets, the guide registry
and the undo history keep referring to the same tool.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-2).

Changed in 2.3.0: Restoration (Declip)'s Master Driver card (F-08a).
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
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
            values=["declip", "decrackle", "wowflutter", "dereverb"],
            state="readonly",
            width=10,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=6)

        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=1)
        tk.Label(
            r1,
            text="Clipping Threshold (0.01\u20131.00):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r1,
            textvariable=state.restore_threshold,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=1)
        tk.Label(
            r2,
            text="Max Plateau Width (ms):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r2,
            textvariable=state.restore_max_run,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.0.0: the de-crackle settings (F-M4 order #6).
        r3 = tk.Frame(body, bg=styles.BG_WHITE)
        r3.pack(fill="x", pady=1)
        tk.Label(
            r3,
            text="Click Ratio over Median (> 1):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r3,
            textvariable=state.restore_crackle_ratio,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r4 = tk.Frame(body, bg=styles.BG_WHITE)
        r4.pack(fill="x", pady=1)
        tk.Label(
            r4,
            text="Max Click Width (ms):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r4,
            textvariable=state.restore_crackle_max_ms,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.0.0: the wow/flutter threshold (F-M4 order #7).
        r5 = tk.Frame(body, bg=styles.BG_WHITE)
        r5.pack(fill="x", pady=1)
        tk.Label(
            r5,
            text="Min Pitch Drift (cents):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r5,
            textvariable=state.restore_wow_drift,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.0.0: the de-reverb's reverb time (F-M4 order #8).
        r6 = tk.Frame(body, bg=styles.BG_WHITE)
        r6.pack(fill="x", pady=1)
        tk.Label(
            r6,
            text="Reverb Time (s):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r6,
            textvariable=state.restore_dereverb_rt60,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        tk.Checkbutton(
            body,
            text="Include subfolders",
            variable=state.restoration_recursive,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
        ).pack(anchor="w", pady=1)

    build_card_shell(
        parent,
        title="Restoration (Declip)",
        toggle_var=state.module_toggles["restoration"],
        body_builder=_body,
    )
