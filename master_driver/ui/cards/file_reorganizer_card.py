"""Tag-Based File Reorganizer card for Master Driver UI.

Changed in 3.3.0: the output directory gains the shared Browse button, so the
destination is picked rather than typed.

Changed in 3.4.0: the card marks the output directory as required, the way the
Stem Separator card marks its own required fields, and the batch builder returns
an empty list for a blank folder, so the launch gate reports the step instead
of opening a window that stops with "No Destination".

Changed in 3.4.0: the required hint uses the shared self-wrapping caption and
hides once the output directory is filled.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_required_caption,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        tk.Label(
            body,
            text="Moves or copies audio files into a folder hierarchy based on\n"
            "their metadata tags using foobar2000-style pattern language.",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(0, 6))

        add_folder_row(
            body,
            state,
            "Output Directory:",
            "file_reorg_output_dir",
            title="Select File Reorganizer Output Directory",
        )

        add_required_caption(
            body,
            (
                "Required \u2014 a run copies or moves files into this folder. "
                "Choose a destination before you start the batch."
            ),
            lambda: not state.file_reorg_output_dir.get().strip(),
            [state.file_reorg_output_dir],
        )

        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=1)
        tk.Label(
            r1,
            text="Action:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r1,
            textvariable=state.file_reorg_action,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=("copy", "move"),
        ).pack(side=tk.LEFT, padx=6)

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=1)
        tk.Label(
            r2,
            text="Specific Artist Pattern:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r2,
            textvariable=state.file_reorg_specific_pattern,
            width=24,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r3 = tk.Frame(body, bg=styles.BG_WHITE)
        r3.pack(fill="x", pady=1)
        tk.Label(
            r3,
            text="Various Artists Pattern:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r3,
            textvariable=state.file_reorg_various_pattern,
            width=24,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

    build_card_shell(
        parent,
        title="Tag-Based File Reorganizer",
        toggle_var=state.module_toggles["file_reorganizer"],
        body_builder=_body,
    )
