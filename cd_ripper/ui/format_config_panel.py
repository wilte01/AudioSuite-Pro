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

Changed in 3.5.1: Phase 4 replaces the verification hint with a Guide link to
Rip Verification.

Changed in 3.8.0: adds read mode, read attempts and test-and-copy controls
(WP-9), puts output, verification and read controls in the order the user works
in, and keeps dependent controls in step: Read Attempts is enabled only in
Paranoid mode and Test and Copy switches verification from Off to Twice.

Changed in 4.1.0: the rows are built from the shared parameter definitions, so
the labels, choices, order and row grouping match the Master Driver card; the
output folder is one row with the shared Browse title, and each setting is
loaded from and saved to the shared store (W2-3).
"""

import os
import tkinter as tk
from tkinter import filedialog
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.ui_common import (
    GuideLink,
    choice_slider_row,
    update_choice_slider,
)
from audio_suite_shared.ui_rows import (
    folder_entry_row,
    spec_choice_row,
    spec_text_row,
)
from cd_ripper.core import parameters
from cd_ripper.core.cd_ripper_config import (
    get_output_dir,
    load_cue,
    load_format,
    load_quality,
    load_read_attempts,
    load_read_mode,
    load_test_and_copy,
    load_verify,
    save_cue,
    save_format,
    save_quality,
    save_read_attempts,
    save_read_mode,
    save_test_and_copy,
    save_verify,
    set_output_dir,
)
from cd_ripper.core.metadata_resolver import (
    READ_MODES,
    VERIFY_MODES,
    copy_enabled_for_verify_mode,
    read_attempts_enabled,
    verify_mode_for_test_and_copy,
)

#: Label column width shared with the Master Driver card rows.
_LABEL_WIDTH = 22


class FormatConfigPanel:
    """Output format and directory configuration sub-panel."""

    def __init__(self, parent: tk.Widget) -> None:
        self.frame = tk.Frame(parent, bg=styles.BG_WHITE)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        # Output folder — one row with the shared Browse title, matching the
        # Master Driver card.
        self.out_var = tk.StringVar(value=get_output_dir())
        out_entry, _browse, _caption = folder_entry_row(
            self.frame,
            parameters.OUTPUT_DIR.label,
            self.out_var,
            self.browse_out,
            label_width=_LABEL_WIDTH,
            pady=(1, 0),
        )
        out_entry.bind("<FocusOut>", self.on_out_dir_changed)
        out_entry.bind("<Return>", self.on_out_dir_changed)

        # Format + quality
        self.fmt_var = tk.StringVar(
            value=parameters.OUTPUT_FORMAT.display_for_stored(load_format())
        )
        spec_choice_row(
            self.frame,
            parameters.OUTPUT_FORMAT,
            self.fmt_var,
            label_width=_LABEL_WIDTH,
            combo_width=10,
            pady=1,
        )

        # The quality options are a range of levels that changes with the
        # format, so they get their own row and one slider updated in place
        # from the current format's list.
        self.quality_var = tk.StringVar(value=load_quality())
        self._quality_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        self._quality_row.pack(fill="x", pady=(1, 0))
        self.quality_slider: tk.Scale | None = None
        self.update_quality_combo()
        self.fmt_var.trace_add("write", lambda *_args: self.update_quality_combo())

        # Output option: the CUE sheet belongs with the output settings,
        # after the format and quality it is written alongside.
        cue_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        cue_row.pack(fill="x", pady=(1, 0))
        self.cue_var = tk.BooleanVar(value=load_cue())
        tk.Checkbutton(
            cue_row,
            text=parameters.CUE.label,
            variable=self.cue_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
            anchor="w",
        ).pack(side="left")

        # Verification precedes Test and Copy, which needs verification.
        self.verify_var = tk.StringVar(value=load_verify())
        verify_combo = spec_choice_row(
            self.frame,
            parameters.VERIFY,
            self.verify_var,
            label_width=_LABEL_WIDTH,
            combo_width=14,
            pady=1,
        )
        GuideLink(
            verify_combo.master,
            "cd_ripper.setup.verification",
            text="Guide: Rip Verification",
            bg=styles.BG_WHITE,
        ).pack(side="left", padx=(8, 0))

        test_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        test_row.pack(fill="x", pady=(1, 0))
        self.test_copy_var = tk.BooleanVar(value=load_test_and_copy())
        tk.Checkbutton(
            test_row,
            text=parameters.TEST_AND_COPY.label,
            variable=self.test_copy_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
            anchor="w",
        ).pack(side="left")

        # Read Mode controls Read Attempts, which only Paranoid uses; it
        # comes first and the attempts entry is disabled in the other modes.
        self.read_mode_var = tk.StringVar(value=load_read_mode())
        read_combo = spec_choice_row(
            self.frame,
            parameters.READ_MODE,
            self.read_mode_var,
            label_width=_LABEL_WIDTH,
            combo_width=12,
            pady=1,
        )
        GuideLink(
            read_combo.master,
            "cd_ripper.setup.read_mode",
            text="Guide: Read Mode",
            bg=styles.BG_WHITE,
        ).pack(side="left", padx=(8, 0))

        self.read_attempts_var = tk.StringVar(value=load_read_attempts())
        self._attempts_entry = spec_text_row(
            self.frame,
            parameters.READ_ATTEMPTS,
            self.read_attempts_var,
            label_width=_LABEL_WIDTH,
            entry_width=4,
            pady=1,
        )

        self.test_copy_var.trace_add("write", lambda *_args: self._sync_test_and_copy())
        self.verify_var.trace_add("write", lambda *_args: self._sync_verify_mode())
        self.read_mode_var.trace_add("write", lambda *_args: self._sync_read_attempts())
        self._sync_test_and_copy()
        self._sync_read_attempts()

        # One shared store: any change is the value the other surface opens
        # with (D3, W2-3).  Added after the initial sync so loading a saved
        # value never writes it straight back.
        self.fmt_var.trace_add("write", lambda *_args: self._save_format())
        self.quality_var.trace_add(
            "write", lambda *_args: save_quality(self.quality_var.get())
        )
        self.cue_var.trace_add(
            "write", lambda *_args: save_cue(bool(self.cue_var.get()))
        )
        self.verify_var.trace_add(
            "write", lambda *_args: save_verify(self.verify_var.get())
        )
        self.test_copy_var.trace_add(
            "write", lambda *_args: save_test_and_copy(bool(self.test_copy_var.get()))
        )
        self.read_mode_var.trace_add(
            "write", lambda *_args: save_read_mode(self.read_mode_var.get())
        )
        self.read_attempts_var.trace_add(
            "write", lambda *_args: save_read_attempts(self.read_attempts_var.get())
        )

    def _save_format(self) -> None:
        """Persist the format the user picked as its stored lowercase id."""
        stored = parameters.OUTPUT_FORMAT.to_stored(self.fmt_var.get())
        save_format(stored or str(parameters.OUTPUT_FORMAT.default))

    # ── Dependent-control state ───────────────────────────────────────────────

    def _sync_test_and_copy(self) -> None:
        """Test and Copy needs verification; tick it as Twice when Off."""
        mode = self.verify_var.get()
        wanted = verify_mode_for_test_and_copy(bool(self.test_copy_var.get()), mode)
        if wanted != mode:
            self.verify_var.set(wanted)

    def _sync_verify_mode(self) -> None:
        """Choosing verification Off clears Test and Copy, which needs it."""
        current = bool(self.test_copy_var.get())
        wanted = copy_enabled_for_verify_mode(self.verify_var.get(), current)
        if wanted != current:
            self.test_copy_var.set(wanted)

    def _sync_read_attempts(self) -> None:
        """Enable Read Attempts only in Paranoid mode, which uses it."""
        enabled = read_attempts_enabled(self.read_mode_var.get())
        self._attempts_entry.configure(state="normal" if enabled else "disabled")

    # ── Output / Format ───────────────────────────────────────────────────────

    def on_out_dir_changed(self, _event: Any = None) -> None:
        path = self.out_var.get().strip()
        if path and os.path.isdir(path):
            set_output_dir(path)

    def browse_out(self) -> None:
        folder = filedialog.askdirectory(title=parameters.OUTPUT_DIR_DIALOG_TITLE)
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
            label: The mode from ``--verify`` (``twice``, ``accuraterip`` or
                ``off``).
        """
        if label in VERIFY_MODES:
            self.verify_var.set(label)

    def apply_read_mode(self, label: str) -> None:
        """Select the read mode *label* when the ripper accepts it."""
        if label in READ_MODES:
            self.read_mode_var.set(label)

    def apply_read_attempts(self, value: str) -> None:
        """Set the paranoid read-attempt count, refusing values below 3."""
        text = str(value).strip()
        if text.isdigit() and int(text) >= 3:
            self.read_attempts_var.set(str(int(text)))

    def apply_test_and_copy(self, enabled: bool) -> None:
        """Set the test-and-copy checkbox from a launcher flag."""
        if enabled:
            self.test_copy_var.set(True)

    def _rebuild_quality(self, preferred: str | None) -> None:
        """Update the slider in place, landing on *preferred* when offered."""
        choices = parameters.quality_choices(self.fmt_var.get())
        range_text = parameters.quality_range_text(choices)
        if self.quality_slider is None:
            if preferred in choices:
                self.quality_var.set(preferred)
            self.quality_slider = choice_slider_row(
                self._quality_row,
                parameters.QUALITY_LABEL,
                self.quality_var,
                choices,
                range_text=range_text,
                label_width=_LABEL_WIDTH,
                length=180,
            )
            return
        if preferred is not None and preferred in choices:
            self.quality_var.set(preferred)
        update_choice_slider(self.quality_slider, choices, range_text=range_text)
