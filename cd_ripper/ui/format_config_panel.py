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
Changed in 4.1.0: launcher pre-fill suspends trace-driven saves, so CLI values
never persist and later user edits keep saving normally.
"""

import os
import tkinter as tk
from tkinter import filedialog
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink, update_choice_slider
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
    normalize_read_attempts,
    save_cue,
    save_format,
    save_quality,
    save_read_attempts,
    save_read_mode,
    save_test_and_copy,
    save_verify,
    set_output_dir,
)
from cd_ripper.core.metadata_resolver import READ_MODES, VERIFY_MODES
from cd_ripper.ui.rows import (
    bind_dependency_rows,
    bind_read_attempts_commit,
    quality_slider_row,
)

#: Label column width shared with the Master Driver card rows.
_LABEL_WIDTH = 22


class FormatConfigPanel:
    """Output format and directory configuration sub-panel."""

    def __init__(self, parent: tk.Widget) -> None:
        self.frame = tk.Frame(parent, bg=styles.BG_WHITE)
        self._persist_suspended = 0
        self._build()

    def suspend_persistence(self) -> None:
        """Hold trace-driven saves while launcher values are applied."""
        self._persist_suspended += 1

    def resume_persistence(self) -> None:
        """Release trace-driven saves after launcher pre-fill."""
        self._persist_suspended = max(0, self._persist_suspended - 1)

    def _save_if_enabled(self, saver: Any, value: Any) -> None:
        """Call *saver* unless launcher pre-fill currently holds saves."""
        if self._persist_suspended == 0:
            saver(value)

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
        self._quality_row, self.quality_slider = quality_slider_row(
            self.frame,
            self.fmt_var,
            self.quality_var,
            label_width=_LABEL_WIDTH,
            length=180,
            pady=(1, 0),
        )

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

        bind_dependency_rows(
            self.verify_var,
            self.test_copy_var,
            self.read_mode_var,
            self._attempts_entry,
        )
        bind_read_attempts_commit(self._attempts_entry, self.read_attempts_var)

        # One shared store: any change is the value the other surface opens
        # with (D3, W2-3).  Added after the initial sync so loading a saved
        # value never writes it straight back.
        self.out_var.trace_add("write", lambda *_args: self.on_out_dir_changed())
        self.fmt_var.trace_add("write", lambda *_args: self._save_format())
        self.quality_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(save_quality, self.quality_var.get()),
        )
        self.cue_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(save_cue, bool(self.cue_var.get())),
        )
        self.verify_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(save_verify, self.verify_var.get()),
        )
        self.test_copy_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(
                save_test_and_copy, bool(self.test_copy_var.get())
            ),
        )
        self.read_mode_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(
                save_read_mode, self.read_mode_var.get()
            ),
        )
        self.read_attempts_var.trace_add(
            "write",
            lambda *_args: self._save_if_enabled(
                save_read_attempts, self.read_attempts_var.get()
            ),
        )

    def _save_format(self) -> None:
        """Persist the format the user picked as its stored lowercase id."""
        if self._persist_suspended:
            return
        stored = parameters.OUTPUT_FORMAT.to_stored(self.fmt_var.get())
        save_format(stored or str(parameters.OUTPUT_FORMAT.default))

    # ── Output / Format ───────────────────────────────────────────────────────

    def on_out_dir_changed(self, _event: Any = None) -> None:
        if self._persist_suspended == 0:
            set_output_dir(self.out_var.get())

    def browse_out(self) -> None:
        current = self.out_var.get().strip()
        folder = filedialog.askdirectory(
            title=parameters.OUTPUT_DIR_DIALOG_TITLE,
            initialdir=(current if current and os.path.isdir(current) else ""),
        )
        if folder:
            self.out_var.set(folder)
            set_output_dir(folder)

    def commit_read_attempts(self) -> None:
        """Write the canonical read-attempt count back into the entry."""
        normalized = normalize_read_attempts(self.read_attempts_var.get())
        if self.read_attempts_var.get() != normalized:
            self.read_attempts_var.set(normalized)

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
        if preferred is not None and preferred in choices:
            self.quality_var.set(preferred)
        update_choice_slider(
            self.quality_slider,
            choices,
            range_text=parameters.quality_range_text(choices),
        )
