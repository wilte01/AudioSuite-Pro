# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
# Changed in 3.0.0: the run claims the folder, so no other run tags that album.
"""
app.py
TempoAnalyzerApp — thin orchestrator.
Wires UI, core logic, and utilities together. No business logic here.

The scheme-change chain lives here because it touches the core and UI layers:
  1. Update self._active_markings  (core)
  2. Redraw reference table        (ui — via injected callable)
  Saving the user's choice is the shared preference trace's job (utils).

Changed in 1.2.0: records tracks with no BPM tag to derive a marking from as
a run note, so a batch report says so instead of only the tool's own log.
Changed in 1.4.0: the worker slot grid is sized from ``DEFAULT_MAX_WORKERS``
instead of a literal 4 (PLAN D56).

Changed in 1.4.1: ``_on_complete`` and ``_on_progress`` accept ``**_extra: Any``,
so a payload field the processor adds (D112) is ignored instead of aborting an
otherwise-finished run; ``tests/test_callback_payload_contract.py`` locks the
completion, progress and error seams.

Changed in 2.7.0: the blind-``except`` boundary is named for the BLE001 triage
(WP-7 of ``PLAN_2026-11-03_2.4.1_stop_the_drift.md``, section 10).

Changed in 2.9.0: the source-folder opener is the shared mixin helper (A1).
Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2, the third window of
D8's wave 2), so the shell owns the Help bar and the Processing and Results
tabs; this tool keeps its Setup panel and its per-run completion wording. The
run's folder, mode, scheme and markings are snapshotted on the main thread in
``start_processing``, so the worker and the completion never read a Tk variable
off the Tk thread.

Changed in 2.9.0: the run report's ``SUMMARY:`` footer is
``audio_suite_shared.run_report.summary_lines``, the one implementation
every window writes with (D36).
Changed in 2.9.0: the preset trio (select, save, delete) is the shell's,
so this window declares the settings a preset carries and keeps only that (D58).
Changed in 2.9.0: Auto End is the shell's marker, status sentence and close,
armed by either the driver's flag or the Setup tab's checkbox (D60).

Changed in 3.2.0: the window carries the sub-folder switch, snapshots it
into the run, saves it, and states the scope in the report header (REC-2).
Changed in 4.1.0: W3-9 seeds the scheme and scope from the shared store,
installs preference write traces after the CLI is applied so user edits save
while launcher overrides stay run-only, and removes the run-start scope save.
"""
# Changed in 3.3.1: the Setup tab says what a run does.

import logging
import os
import threading
import tkinter as tk
from queue import Queue
from tkinter import messagebox
from typing import Any, Callable

from audio_suite_shared import suite_config
from audio_suite_shared.audio_formats import is_supported_format
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.constants import DEFAULT_MAX_WORKERS, DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.exceptions import (
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.run_outcome import record_caveats, shortfall
from audio_suite_shared.run_report import summary_lines
from audio_suite_shared.suite_app import SuiteApp, releases_folder_run
from audio_suite_shared.thread_safe_slot_var import make_safe_slot_vars

from .core import file_processor, parameters
from .core.tempo_schemes import TEMPO_SCHEMES, MarkingList
from .ui import rows as tempo_rows
from .ui import setup_tab
from .utils import cli_args
from .utils import config as tempo_config

logger = logging.getLogger(__name__)
TOOL_ID = "tempo_analyzer"

#: The Master Driver keys this tool's batch step — and therefore its run note
#: — by the manifest id, which is shorter than the window key above.
DRIVER_TOOL_ID = "tempo"


class TempoAnalyzerApp(SuiteApp):
    """Tempo Analyzer application GUI."""

    title = "Tempo Analyzer & Tagger"
    window_key = "tempo_analyzer_window"
    program_name = TOOL_ID
    #: Kept for the guide registry's scan; the shell reads ``guide_name``.
    HELP_GUIDE = "Tempo_Analyzer_User_Guide.docx"
    guide_name = HELP_GUIDE
    # The heading the Results tab opens with; a finished run sets its own.
    completion_text = "Tempo Analysis Complete!"

    #: The key these presets live under in the shared store.
    TOOL_ID = TOOL_ID
    #: The settings a preset carries, in the order it has always stored them.
    PRESET_FIELDS = ("tempo_scheme", "run_mode", "recursive")
    #: Preferences save on user edit; a run start (including a CLI override)
    #: changes no saved value (W3-9).
    SAVE_RUN_SETTINGS_ON_START = False

    def __init__(self, root: tk.Tk):
        # ── Tk variables ──────────────────────────────────────────────────────
        self.folder_path = tk.StringVar()
        self.run_mode = tk.StringVar(value="Dry Run")
        # Changed in 4.1.0: W3-9 seeds both settings from the shared saved
        # store, so a fresh window opens on what the card or last run left.
        saved_scheme = tempo_config.load_scheme()
        self.tempo_scheme = tk.StringVar(value=saved_scheme)
        #: Level B: this machine's remembered scope choice (REC-2).
        self.recursive = tk.BooleanVar(value=tempo_config.load_recursive())

        # Driver-mirrored run controls (Clear Logs / Parallel are display-only)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        self._launched_from_driver = cli_args.was_launched_from_driver()

        # ── Scheme state ──────────────────────────────────────────────────────
        self._active_markings = TEMPO_SCHEMES[saved_scheme]

        # ── State ─────────────────────────────────────────────────────────────
        self._log_path: str = ""
        self.auto_end: bool = False
        # The run's inputs, snapshotted by start_processing on the Tk thread.
        self._run_path: str = ""
        self._run_mode: str = ""
        self._run_scheme: str = ""
        self._run_recursive: bool = DEFAULT_RECURSIVE_SCAN
        self._run_markings: MarkingList = self._active_markings

        # ── Worker slot pool ──────────────────────────────────────────────────
        # Built before super().__init__: the shell renders the grid from it.
        self.slot_vars = [
            tk.StringVar(value="IDLE") for _ in range(DEFAULT_MAX_WORKERS)
        ]
        self._safe_slot_vars = make_safe_slot_vars(root, self.slot_vars)
        self.slot_queue: Queue[Any] = Queue()
        for i in range(DEFAULT_MAX_WORKERS):
            self.slot_queue.put(i)

        # The Setup tab replaces this while the shell builds it.
        self._update_reference: Callable[..., Any] = lambda _: None

        super().__init__(root)

        # Populate reference table with initial scheme
        self._update_reference(self._active_markings)

        # ── CLI arguments (run-only), then trace user edits ───────────────────
        self._apply_cli_args()
        self._persist_preferences()

        # ── Restore last-used directory (if not set by CLI) ───────────────────
        if not self.folder_path.get():
            last = suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)

    # ── Shell tabs ────────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the run controls, the scheme selector and the reference table."""
        widgets = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            run_mode=self.run_mode,
            tempo_scheme=self.tempo_scheme,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            on_browse=self._browse_folder,
            on_start=self.start_processing,
            driver_locked=self._launched_from_driver,
            recursive=self.recursive,
            on_scheme_change=self._on_scheme_change,
            on_preset_select=self.use_preset,
            on_save_preset=self.store_preset,
            on_delete_preset=self.remove_preset,
        )
        self.start_btn: tk.Button = widgets["start_btn"]
        self._update_reference = widgets["update_reference"]
        self._refresh_preset_list = widgets["refresh_preset_list"]
        self.controls_panel = widgets["controls_panel"]

    # ── Scheme change ─────────────────────────────────────────────────────────

    def _on_scheme_change(self) -> None:
        """Update markings and refresh the reference table."""
        scheme = self.tempo_scheme.get()
        if scheme not in TEMPO_SCHEMES:
            return
        self._active_markings = TEMPO_SCHEMES[scheme]
        self._update_reference(self._active_markings)

    # ── CLI handling ──────────────────────────────────────────────────────────

    def _persist_preferences(self) -> None:
        """Save each shared parameter when the user edits it (D3, W3-9)."""
        if getattr(self, "_tempo_preferences_traced", False) is True:
            return
        tempo_rows.trace_preferences(
            {
                key: getattr(self, attr)
                for key, attr in parameters.WINDOW_VARIABLES.items()
            },
            owner=self,
            flag="_tempo_preferences_traced",
        )

    def _apply_cli_args(self) -> None:
        """Apply only the settings the Master Driver's handshake gave.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the edit traces are installed after
        this method, and a run start saves nothing.
        """
        parsed = cli_args.parse()
        if not parsed.folder_path:
            return
        self.folder_path.set(parsed.folder_path)
        if parsed.mode_given:
            self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)
        self.auto_end = parsed.auto_end
        if parsed.recursive_given:
            self.recursive.set(bool(parsed.recursive))
        if parsed.scheme_given:
            scheme = parsed.scheme
            if scheme in parameters.SCHEME.stored_values():
                self.tempo_scheme.set(scheme)
        if parsed.auto_start:
            self.root.after(1500, self.start_processing)

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse_folder(self) -> None:
        """Browse for folder with enhanced error handling."""
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )

    def _open_folder(self) -> None:
        """Open the source folder since Tempo Analyzer processes files in-place."""
        self._open_source_folder_standard()

    def start_processing(self) -> None:
        """Start processing with enhanced validation and error handling."""
        try:
            folder = self.folder_path.get().strip()

            # Enhanced validation with specific error types
            if not folder:
                messagebox.showerror(
                    "No Directory Selected",
                    "Please select a music directory containing audio files.",
                )
                return

            if not os.path.exists(folder):
                messagebox.showerror(
                    "Directory Not Found",
                    f"The selected directory does not exist:\n{folder}",
                )
                return

            if not os.path.isdir(folder):
                messagebox.showerror(
                    "Invalid Directory",
                    f"The selected path is not a valid directory:\n{folder}",
                )
                return

            # Check for audio files
            has_audio = any(is_supported_format(f) for f in os.listdir(folder))

            if not has_audio:
                messagebox.showerror(
                    "No Audio Files",
                    f"No supported audio files found in:\n{folder}\n\n"
                    "Supported formats: MP3, FLAC, OGG, M4A, Opus, WAV, AIFF",
                )
                return

            # Changed in 3.4.0: ask before a live run writes.
            if not self._live_write_confirmed():
                return

            # The run writes tempo tags in place, so it claims the folder
            # before its worker starts and releases it when the run ends.
            if not self.claim_folder_run(folder, "tempo"):
                return
            self.start_btn.config(state="disabled")
            self.file_listbox.delete(0, tk.END)
            self.progress["value"] = 0
            self.notebook.select(self.processing_frame)
            self.overall_status.set("Analyzing tempo markings...")

            # Snapshot the run's inputs on the main thread: the worker and the
            # completion must never call .get() off the Tk thread (see _run).
            self._run_path = folder
            self._run_mode = self.run_mode.get()
            self._run_scheme = self.tempo_scheme.get()
            self._run_markings = self._active_markings
            self._run_recursive = self.recursive.get()
            # Changed in 4.1.0: W3-9 keeps a run-only override out of the
            # saved store; user edits already saved through the trace.

            threading.Thread(target=self._run, daemon=True).start()

        except Exception as exc:
            mapped = map_to_audio_error(exc)
            logger.error("Processing Error: %s", mapped, exc_info=True)
            messagebox.showerror(
                "Processing Error",
                f"Failed to start processing:\n{user_message_for(mapped)}",
            )

    # ── Background thread ─────────────────────────────────────────────────────

    @handle_audio_errors(reraise=False, context="tempo_analyzer_app_run")
    @releases_folder_run
    def _run(self) -> None:
        """Analyse the folder on a worker thread.

        Thread safety: this runs off the Tk main thread, so it must not touch
        a widget or call ``.get()`` on a Tk variable. The inputs are the
        snapshot ``start_processing`` took on the main thread, and every UI
        write goes through ``root.after(0, ...)``.
        """
        dir_path = self._run_path
        is_dry_run = self._run_mode == "Dry Run"
        scheme_name = self._run_scheme
        markings = self._run_markings
        recursive = self._run_recursive

        self._log_path = os.path.join(
            dir_path,
            "tempo_dry_run_log.txt" if is_dry_run else "tempo_analysis_log.txt",
        )

        header: list[str] = [
            "TEMPO ANALYSIS REPORT\n",
            f"Scheme: {scheme_name}\n",
            f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
            f"Sub-folders: {'yes' if recursive else 'no'}\n",
            "=" * 60 + "\n",
        ]

        with active_batch("tempo_analyzer", "tag_edit"):
            file_processor.run_analysis(
                dir_path=dir_path,
                is_dry_run=is_dry_run,
                markings=markings,
                scheme_name=scheme_name,
                recursive=recursive,
                slot_vars=self._safe_slot_vars,
                slot_queue=self.slot_queue,
                on_progress=self._on_progress,
                on_complete=lambda **kw: self._on_complete(header=header, **kw),
                on_error=self._on_error,
            )

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def _on_progress(
        self,
        processed: int,
        total: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        """Called from worker threads — schedule UI update on main thread."""
        self.root.after(
            0, self._update_progress_ui, processed, total, skipped, errors, display_text
        )

    def _update_progress_ui(
        self, processed: int, total: int, skipped: int, errors: int, display_text: str
    ) -> None:
        """Update progress UI elements (must run on main thread)."""
        self._render_progress_standard(processed, total, display_text)
        self.stats_label.config(
            text=f"Processed: {processed} | Skipped: {skipped} | Errors: {errors}"
        )

    def _on_complete(
        self,
        header: list[str],
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        **_extra: Any,
    ) -> None:
        """Called on background thread — file I/O here, then schedule UI on
        main thread."""
        self._record_run_note(total=total, skipped=skipped, errors=errors)

        analysed = processed - skipped - errors

        summary: list[str] = summary_lines(
            total=total,
            tagged=analysed,
            tagged_label="Tagged/Analyzed",
            skipped=skipped,
            skipped_label="Skipped (no BPM)",
            errors=errors,
            duration_secs=duration_secs,
        )
        all_entries = header + log_entries + summary

        try:
            with open(self._log_path, "w", encoding="utf-8") as f:
                f.writelines(all_entries)
        except Exception as exc:
            mapped = map_to_audio_error(exc)
            logger.error("Error: %s", mapped, exc_info=True)

        self.root.after(
            0,
            self._update_ui_on_complete,
            total,
            analysed,
            skipped,
            errors,
            duration_secs,
        )

        if self.auto_end_requested():
            self.close_for_auto_end()

    def _record_run_note(self, *, total: int, skipped: int, errors: int) -> None:
        """Record the tracks this run could not derive a tempo marking for.

        A track is skipped when it carries no BPM tag (or no tag block at all),
        so the marking the run exists to compute has nothing to be derived
        from.  A clean run records nothing, which clears any earlier note.

        Args:
            total: Files the run attempted.
            skipped: Files with no BPM tag to derive a marking from.
            errors: Files whose tags could not be read or written.
        """
        record_caveats(
            DRIVER_TOOL_ID,
            shortfall(skipped, total, "track", "had no BPM tag to derive a tempo from")
            if skipped
            else "",
            shortfall(errors, total, "track", "could not be analyzed")
            if errors
            else "",
        )

    def _update_ui_on_complete(
        self,
        total: int,
        analysed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
    ) -> None:
        """Render the finished run (must run on the main thread)."""
        self.summary_label.config(
            text=f"Total: {total} files\n"
            f"Tagged/Analyzed: {analysed}\n"
            f"Skipped: {skipped}\n"
            f"Errors: {errors}"
        )
        # This window has always labelled a finished run by its mode; the shell
        # renders ``completion_text``, so point it at this run's wording first.
        self.completion_text = (
            "Analysis Complete!"
            if self._run_mode == "Dry Run"
            else "Tempo Tagging Complete!"
        )
        self.render_completion(duration_secs=duration_secs, output_dir=self._run_path)
