"""
cd_ripper/ui/format_config_panel.py — Output format/quality configuration.
Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.3.0: the quality selector is a slider that snaps only to the
current format's own options, rebuilt when the output format changes; the
variable still carries the same option label the ripper reads.

Changed in 3.4.0: the panel can show a level and a verification mode a Master
Driver launch names, so the card's two choices reach the rip.

Changed in 3.4.0: the format combo reads the core's format list and the quality
slider is updated in place, following a write trace on the format variable.
"""

import os
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.ui_common import choice_slider_row, update_choice_slider
from cd_ripper.core.cd_ripper_config import get_output_dir, set_output_dir
from cd_ripper.core.metadata_resolver import FORMAT_OPTIONS


class FormatConfigPanel:
    """Output format and directory configuration sub-panel."""

    def __init__(self, parent: tk.Widget) -> None:
        self.frame = tk.Frame(parent, bg=styles.BG_WHITE)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        # Output folder
        tk.Label(
            self.frame,
            text="Output Directory:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        out_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        out_row.pack(fill="x", pady=3)
        self.out_var = tk.StringVar(value=get_output_dir())
        out_entry = tk.Entry(
            out_row,
            textvariable=self.out_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        )
        out_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        out_entry.bind("<FocusOut>", self.on_out_dir_changed)
        out_entry.bind("<Return>", self.on_out_dir_changed)
        tk.Button(
            out_row,
            text="Browse",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=self.browse_out,
        ).pack(side="right")

        # Format + quality
        fmt_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        fmt_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            fmt_row,
            text="Output Format:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side="left")
        self.fmt_var = tk.StringVar(value="FLAC")
        fmt_combo = ttk.Combobox(
            fmt_row,
            textvariable=self.fmt_var,
            values=list(FORMAT_OPTIONS),
            font=styles.FONT_BODY,
            state="readonly",
            width=10,
        )
        fmt_combo.pack(side="left", padx=(5, 20))

        # The quality options are a range of levels that changes with the
        # format, so they get their own row and one slider updated in place
        # from the current format's list.
        self.quality_var = tk.StringVar()
        self._quality_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        self._quality_row.pack(fill="x", pady=(4, 0))
        self.quality_slider: tk.Scale | None = None
        self.update_quality_combo()
        self.fmt_var.trace_add("write", lambda *_args: self.update_quality_combo())

        # Verification mode
        verify_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        verify_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            verify_row,
            text="Verify Rips:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side="left")
        self.verify_var = tk.StringVar(value="twice")
        ttk.Combobox(
            verify_row,
            textvariable=self.verify_var,
            values=["twice", "off", "accuraterip"],
            font=styles.FONT_BODY,
            state="readonly",
            width=14,
        ).pack(side="left", padx=(5, 0))
        tk.Label(
            verify_row,
            text=(
                "Twice (re-read, no internet) · AccurateRip (DB cross-check) · "
                "Off (no check)"
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
        ).pack(side="left", padx=(8, 0))

        # CUE sheet option
        self.cue_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            self.frame,
            text="Write CUE sheet alongside ripped tracks",
            variable=self.cue_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
            anchor="w",
        ).pack(anchor="w", pady=(8, 0))

    # ── Output / Format ───────────────────────────────────────────────────────

    def on_out_dir_changed(self, _event: Any = None) -> None:
        path = self.out_var.get().strip()
        if path and os.path.isdir(path):
            set_output_dir(path)

    def browse_out(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.out_var.set(folder)
            set_output_dir(folder)

    def on_fmt_changed(self, _event: Any = None) -> None:
        self.update_quality_combo()

    def update_quality_combo(self, preferred: str | None = None) -> None:
        """Point the quality slider at the current format's own options."""
        self._rebuild_quality(preferred)

    def apply_quality(self, label: str) -> None:
        """Select *label* when the current format offers it.

        A Master Driver launch names the level its card shows. A level the
        chosen format does not offer falls back to that format's first one,
        the same way the slider opens by itself.

        Args:
            label: The quality label from ``--quality``.
        """
        self._rebuild_quality(label)

    def apply_verify(self, label: str) -> None:
        """Select the verification mode *label* when the ripper accepts it.

        Args:
            label: The mode from ``--verify`` (``twice``, ``off`` or
                ``accuraterip``).
        """
        from cd_ripper.core.metadata_resolver import VERIFY_MODES

        if label in VERIFY_MODES:
            self.verify_var.set(label)

    def _rebuild_quality(self, preferred: str | None) -> None:
        """Update the slider in place, landing on *preferred* when offered."""
        from cd_ripper.core.metadata_resolver import quality_options_for_format

        # Changed in 3.4.0: one lookup shared with the CLI and the Master
        # Driver card.
        opts = quality_options_for_format(self.fmt_var.get())
        choices = list(opts.keys()) if opts else ["Default"]
        range_text = f"{len(choices)} quality option" + (
            "s" if len(choices) != 1 else ""
        )
        if self.quality_slider is None:
            self.quality_var.set(preferred if preferred in choices else choices[0])
            self.quality_slider = choice_slider_row(
                self._quality_row,
                "Quality",
                self.quality_var,
                choices,
                range_text=range_text,
                length=180,
            )
            return
        if preferred is not None and preferred in choices:
            self.quality_var.set(preferred)
        update_choice_slider(self.quality_slider, choices, range_text=range_text)
