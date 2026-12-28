"""
cd_ripper/ui/setup_tab.py — Setup tab container (decomposed).

Changed in 1.0.1: pre-fills the setup widgets from argv and filters the rip list by
``--tracks``.
Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.4.0: the CLI pre-fill also sets the quality level and the
verification mode, so a Master Driver launch rips with the values its card
shows.

Changed in 3.5.1: Phase 4 replaces the Setup info panel with a Guide link to
Setup & Lookup.

Changed in 3.8.0: pre-fills and returns the read mode, read attempts and
test-and-copy settings (WP-9).

Changed in 4.1.0: the missing-folder prompt uses the shared Browse dialog
title, so both surfaces name it the same way; the top padding is trimmed so
the bottom Guide link still fits the 900x950 figure after the shared row
grouping added rows (W2-3).
Changed in 4.1.0: CLI pre-fill suspends preference saves, so launcher values
reach the rip without being persisted as user choices.
"""

import os
import sys
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, ttk
from typing import Any

from audio_suite_shared import styles, ui_common
from audio_suite_shared.suite_paths import package_path
from cd_ripper.core import parameters
from cd_ripper.core.cd_ripper_config import set_output_dir
from cd_ripper.core.disc import DiscInfo

from .drive_config_panel import DriveConfigPanel
from .format_config_panel import FormatConfigPanel
from .metadata_config_panel import MetadataConfigPanel


def _parse_attempts(raw: str) -> int:
    """Return a valid paranoid read-attempt count (minimum 3, default 4)."""
    text = raw.strip()
    if text.isdigit() and int(text) >= 3:
        return int(text)
    return 4


class SetupTab:
    """Setup tab UI container for CD Ripper."""

    def __init__(
        self,
        notebook: Any,
        state: dict[str, Any],
        ready_cb: Callable[[], None],
    ) -> None:
        self.state = state
        self.ready_cb = ready_cb
        self.frame = tk.Frame(notebook, bg=styles.BG_WHITE)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        self._proceed_btn = tk.Button(
            self.frame,
            text="PROCEED TO RIP  ▶",
            bg=styles.get_main(),
            fg="white",
            disabledforeground=styles.FG_ON_ACCENT_LOCKED,
            font=styles.FONT_BUTTON,
            height=2,
            command=self._proceed,
            state="disabled",
        )
        self._proceed_btn.pack(side="bottom", fill="x", padx=30, pady=(4, 15))

        canvas = tk.Canvas(self.frame, bg=styles.BG_WHITE, highlightthickness=0)
        vsb = ttk.Scrollbar(self.frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        outer = tk.Frame(canvas, padx=30, pady=6, bg=styles.BG_WHITE)
        win = canvas.create_window((0, 0), window=outer, anchor="nw")

        outer.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        canvas.bind_all(
            "<MouseWheel>",
            lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
        )

        tk.Label(
            outer,
            text="CD Ripper",
            font=styles.FONT_TITLE,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(pady=(0, 6))

        self._drive_panel = DriveConfigPanel(
            outer,
            self.state,
            on_disc_read_cb=self._on_disc_read,
            on_release_applied_cb=self._on_release_applied,
            set_proceed_enabled=lambda enabled: self._proceed_btn.configure(
                state="normal" if enabled else "disabled"
            ),
        )
        self._drive_panel.frame.pack(fill="x")

        self._meta_panel = MetadataConfigPanel(outer)
        self._meta_panel.frame.pack(fill="x")

        self._fmt_panel = FormatConfigPanel(outer)
        self._fmt_panel.frame.pack(fill="x")

        ui_common.GuideLink(
            outer,
            "cd_ripper.setup.lookup",
            text="Guide: Setup & Lookup",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 2))

        self._drive_panel.refresh_drives()

    # ── Callbacks from sub-panels ─────────────────────────────────────────────

    def _on_disc_read(self, info: DiscInfo) -> None:
        if info.tracks:
            self._meta_panel.populate_album_fields(info.tracks)
        self._meta_panel.populate_tracks(info.tracks)
        self.state["cdtext_summary"] = getattr(info, "cdtext_summary", "none")

    def _on_release_applied(self) -> None:
        if self._drive_panel._disc_info:
            self._meta_panel.populate_album_fields(self._drive_panel._disc_info.tracks)
            self._meta_panel.populate_tracks(self._drive_panel._disc_info.tracks)

    # ── Proceed ───────────────────────────────────────────────────────────────

    def apply_cli_settings(
        self,
        *,
        output_dir: str = "",
        format_label: str = "",
        cue: bool = False,
        quality: str = "",
        verify: str = "",
        read_mode: str = "",
        read_attempts: str = "",
        test_and_copy: bool = False,
    ) -> None:
        """Pre-fill the format panel from the Master Driver / CLI arguments.

        The update path for each widget mirrors what the user's interaction
        triggers, satisfying the project AGENTS pre-fill rule.

        Args:
            output_dir: Output directory from ``--output-dir``.
            format_label: GUI display name (e.g. ``"FLAC"``) from ``--format``.
            cue: Whether to write a CUE sheet (``--cue``).
            quality: The format's quality label from ``--quality``.
            verify: The verification mode from ``--verify``.
        """
        panel = self._fmt_panel
        panel.suspend_persistence()
        try:
            if output_dir:
                panel.out_var.set(output_dir)
                panel.on_out_dir_changed()
            if format_label:
                panel.fmt_var.set(format_label)
            if cue:
                panel.cue_var.set(True)
            # Changed in 3.4.0: the level follows the format, because each
            # format owns its own preset list; the mode is one of the
            # ripper's own.
            if quality:
                panel.apply_quality(quality)
            if verify:
                panel.apply_verify(verify)
            if read_mode:
                panel.apply_read_mode(read_mode)
            if read_attempts:
                panel.apply_read_attempts(read_attempts)
            if test_and_copy:
                panel.apply_test_and_copy(True)
        finally:
            panel.resume_persistence()

    def _proceed(self) -> None:
        self._fmt_panel.commit_read_attempts()
        tracks = self.state.get("tracks", [])
        cli_filter = self.state.get("cli_track_filter")
        if cli_filter:
            tracks = [t for t in tracks if t["number"] in cli_filter]
            self.state["tracks"] = tracks
        if not tracks:
            ui_common.show_message(
                self.frame,
                "No Tracks",
                "Please read a disc first.",
                icon="⚠",
                icon_color="#d97706",
            )
            return

        out_dir = self._fmt_panel.out_var.get().strip()
        if not out_dir:
            ui_common.show_message(
                self.frame,
                "Output Folder Required",
                "Please choose an output folder before proceeding.",
            )
            current = self._fmt_panel.out_var.get().strip()
            folder = filedialog.askdirectory(
                title=parameters.OUTPUT_DIR_DIALOG_TITLE,
                initialdir=(current if current and os.path.isdir(current) else ""),
            )
            if not folder:
                return
            self._fmt_panel.out_var.set(folder)
            out_dir = folder

        set_output_dir(out_dir)

        from cd_ripper.core.ripper import FORMAT_OPTIONS, get_quality_options

        fmt = self._fmt_panel.fmt_var.get()
        quality_label = self._fmt_panel.quality_var.get()
        opts = get_quality_options(fmt)
        quality_args = (
            opts.get(quality_label) if opts else FORMAT_OPTIONS[fmt]["codec_args"]
        )

        # Changed in 2.5.0: the sibling package comes from the shared helper.
        _core = package_path(__file__, "..", "core")
        _local_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
        ffmpeg = os.path.join(_core, _local_name)
        ffmpeg = ffmpeg if os.path.exists(ffmpeg) else "ffmpeg"

        self.state.update(
            {
                "out_dir": out_dir,
                "fmt": fmt,
                "quality_args": quality_args,
                "ffmpeg_path": ffmpeg,
                "write_cue": bool(self._fmt_panel.cue_var.get()),
                "verify_mode": self._fmt_panel.verify_var.get(),
                "read_mode": self._fmt_panel.read_mode_var.get(),
                "read_attempts": _parse_attempts(
                    self._fmt_panel.read_attempts_var.get()
                ),
                "test_and_copy": bool(self._fmt_panel.test_copy_var.get()),
            }
        )
        self.ready_cb()
