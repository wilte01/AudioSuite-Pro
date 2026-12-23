"""master_driver/ui/cards/cd_ripper_card.py

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.3.0: the output directory gains the shared Browse button, so the
destination is picked rather than typed.

Changed in 3.4.0: the card offers the level and the verification the standalone
window offers. The quality row is rebuilt from the chosen format's own
presets, the Verify Rips row lists the modes the ripper accepts, and both reach
the ripper as ``--quality`` and ``--verify``.

Changed in 3.4.0: the format combo reads the ripper's own format list, and one
quality slider follows a write trace on the format variable; its choices are
updated in place instead of rebuilding the row on every change.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).

Changed in 3.8.0: adds Read Mode, Read Attempts and Test & Copy controls
(WP-9).
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import choice_slider_row, update_choice_slider
from cd_ripper.core.metadata_resolver import (
    CD_RIPPER_FORMATS,
    READ_MODES,
    VERIFY_MODES,
    quality_options_for_format,
)
from master_driver.ui.cards._card_base import add_folder_row, build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        # Changed in 3.4.0: every field row carries the same padding, so the
        # taller quality row is spaced like the rest instead of squeezed
        # between Format and Tracks.
        row_pady = 3

        GuideLink(
            body,
            "cd_ripper.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, row_pady))

        add_folder_row(
            body,
            state,
            "Output Directory:",
            "cd_ripper_output_dir",
            title="Select CD Ripper Output Directory",
            pady=row_pady,
        )

        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=row_pady)
        tk.Label(
            r1,
            text="Format:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r1,
            textvariable=state.cd_ripper_format,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=CD_RIPPER_FORMATS,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.4.0: one quality slider the standalone window has. A
        # format's levels change with the format, so its choices are updated
        # in place from the chosen format's own presets (WAV has none, so it
        # offers the one Default the ripper then ignores).
        quality_row = tk.Frame(body, bg=styles.BG_WHITE)
        quality_row.pack(fill="x", pady=row_pady)
        initial_options = quality_options_for_format(state.cd_ripper_format.get())
        initial_choices = list(initial_options) if initial_options else ["Default"]
        if state.cd_ripper_quality.get() not in initial_choices:
            state.cd_ripper_quality.set(initial_choices[0])
        quality_scale = choice_slider_row(
            quality_row,
            "Quality",
            state.cd_ripper_quality,
            initial_choices,
            range_text=f"{len(initial_choices)} quality option"
            + ("s" if len(initial_choices) != 1 else ""),
            label_width=26,
            length=180,
        )

        def _sync_quality(*_args: object) -> None:
            """Update the quality slider from the chosen format's presets."""
            options = quality_options_for_format(state.cd_ripper_format.get())
            choices = list(options) if options else ["Default"]
            update_choice_slider(
                quality_scale,
                choices,
                range_text=f"{len(choices)} quality option"
                + ("s" if len(choices) != 1 else ""),
            )

        state.cd_ripper_format.trace_add("write", _sync_quality)

        # Changed in 3.4.0: the Verify Rips row the standalone window has.
        r_verify = tk.Frame(body, bg=styles.BG_WHITE)
        r_verify.pack(fill="x", pady=row_pady)
        tk.Label(
            r_verify,
            text="Verify Rips:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r_verify,
            textvariable=state.cd_ripper_verify,
            state="readonly",
            width=14,
            font=styles.FONT_BODY,
            values=VERIFY_MODES,
        ).pack(side=tk.LEFT, padx=6)

        r_read = tk.Frame(body, bg=styles.BG_WHITE)
        r_read.pack(fill="x", pady=row_pady)
        tk.Label(
            r_read,
            text="Read Mode:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r_read,
            textvariable=state.cd_ripper_read_mode,
            state="readonly",
            width=12,
            font=styles.FONT_BODY,
            values=READ_MODES,
        ).pack(side=tk.LEFT, padx=6)
        tk.Label(
            r_read,
            text="Attempts:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(8, 0))
        tk.Entry(
            r_read,
            textvariable=state.cd_ripper_read_attempts,
            width=4,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=4)

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=row_pady)
        tk.Label(
            r2,
            text="Tracks (optional):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r2,
            textvariable=state.cd_ripper_tracks,
            width=20,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r3 = tk.Frame(body, bg=styles.BG_WHITE)
        r3.pack(fill="x", pady=row_pady)
        tk.Checkbutton(
            r3,
            text="Generate CUE sheet",
            variable=state.cd_ripper_cue,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        tk.Checkbutton(
            r3,
            text="Test & Copy",
            variable=state.cd_ripper_test_and_copy,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(12, 0))

        tk.Label(
            body,
            text="Note: Uses its own mode setting, not the Master Driver Mode option",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.AMBER,
        ).pack(anchor="w", pady=(row_pady, 0))

    build_card_shell(
        parent,
        title="CD Ripper",
        toggle_var=state.cd_ripper_toggle,
        body_builder=_body,
    )
