"""Waveform Editor card for Master Driver UI.

Changed in 3.6.0: new card — edit-script, output folder, format and in-place
controls for the Waveform Editor (PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 3.7.0: the in-place switch precedes the output folder and format
fields it overrides (D43).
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
    build_card_shell,
)
from waveform_editor.core.file_processor import FORMAT_CHOICES
from waveform_editor.utils.cli_args import options_error


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Waveform Editor card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "waveform_editor.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=1)
        tk.Label(
            row,
            text="Edits (comma-separated):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=state.waveform_edits,
            width=22,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.7.0: the in-place switch comes before the output folder
        # and format fields it overrides (D43).
        tk.Checkbutton(
            body,
            text="Rewrite source files in place",
            variable=state.waveform_in_place,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

        add_folder_row(
            body,
            state,
            "Output folder (optional):",
            "waveform_output_dir",
            title="Select Waveform Output Folder",
        )

        format_row = tk.Frame(body, bg=styles.BG_WHITE)
        format_row.pack(fill="x", pady=1)
        tk.Label(
            format_row,
            text="Output format:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            format_row,
            textvariable=state.waveform_format,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=FORMAT_CHOICES,
        ).pack(side=tk.LEFT, padx=6)

        add_card_message(
            body,
            lambda: options_error(
                state.waveform_edits.get(),
                state.waveform_output_dir.get(),
                state.waveform_format.get(),
                bool(state.waveform_in_place.get()),
            ),
            [
                state.waveform_edits,
                state.waveform_output_dir,
                state.waveform_format,
                state.waveform_in_place,
            ],
        )

    build_card_shell(
        parent,
        title="Waveform Editor",
        toggle_var=state.module_toggles["waveform_editor"],
        body_builder=_body,
    )
