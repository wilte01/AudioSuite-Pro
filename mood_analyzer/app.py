# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
# Changed in 3.0.0: the run claims the folder, so no other run tags that album.
"""
app.py
MoodAnalyzerApp — thin orchestrator.
Wires UI, core logic, and utilities together. No business logic here.

The window is the shared :class:`~audio_suite_shared.suite_app.SuiteApp`: the
shell builds the Help bar, the notebook, the Processing tab (progress, worker
grid, file list) and the Results tab, and owns the worker hand-off and the run
report.  This module supplies Mood Analyzer's identity, its settings panel, the
run itself, and the rendering of the messages the run queues.

Changed in 3.8.0: the run report header names the explicit heuristic signal
model (``russell-circumplex-heuristic-v1``) (WP-10).

Changed in 1.2.0: records the tracks the run had to skip as a run note, so a
batch report says so instead of only the tool's own log.

Changed in 2.9.0: the window composes ``SuiteApp`` (C1 stage 3, D54).  The three
callbacks queue their payload for the shell's poller instead of calling
``root.after`` from the run's thread, and the run's settings are
snapshotted on the Tk thread before that thread starts, so the worker reads no
widget and no Tk variable.  The report is the shell's writer with this tool's
two counter words, and the run note is recorded before it.

Changed in 2.9.0: the run controls are the shell's (D56).  The preset trio,
the ``audio_suite_config`` key builder, the driver's argv mirror,
``start_processing`` and the Auto End marker have one implementation in
``SuiteApp``; this window supplies its parser, its ``_run``, its per-tick
stats line and the run note, and the only Auto End decision left here is
which of the two sources asked for the close.
Changed in 2.9.0: the Auto End condition is the shell's ``auto_end_requested``,
which reads both the driver's flag and the checkbox (D60).

Changed in 3.2.0: the Setup tab offers *Include subfolders*.  Its value comes
from this machine's saved choice, falling back to
``DEFAULT_RECURSIVE_SCAN``; a driver launch mirrors the batch's own choice, a
run snapshots it with the other settings, and the report's header states it
(REC-2).
Changed in 4.1.0: all four settings seed from and save through the shared
preference store when the user edits them, CLI overrides apply only when given
and for the run only, and a run start no longer saves preferences
(PLAN_2026-12-26_parameter_consistency.md W3-7).  The run mode likewise
changes only when the handshake gave it.
"""
# Changed in 3.3.1: the Setup tab says what a run does.

from __future__ import annotations

import os
import tkinter as tk
from queue import Queue
from typing import Any, ClassVar

from audio_suite_shared import suite_config
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.constants import DEFAULT_MAX_WORKERS
from audio_suite_shared.exceptions import handle_audio_errors
from audio_suite_shared.run_outcome import record_caveats, shortfall
from audio_suite_shared.suite_app import SuiteApp, releases_folder_run
from audio_suite_shared.thread_safe_slot_var import make_safe_slot_vars

from .core import file_processor, parameters
from .ui import rows as mood_rows
from .ui import setup_tab
from .utils import config as mood_config
from .utils.cli_args import parse as parse_cli
from .utils.cli_args import was_launched_from_driver

#: The Master Driver keys this tool's batch step — and therefore its run note
#: — by the manifest id.  It happens to equal the window key below, but the
#: constant is separate because the two keys are owned by different layers.
DRIVER_TOOL_ID = "mood_analyzer"


class MoodAnalyzerApp(SuiteApp):
    """Mood Analyzer application GUI."""

    title = "Mood Analyzer & Tagger"
    window_key = "mood_analyzer_window"
    TOOL_ID: ClassVar[str] = "mood_analyzer"
    program_name = TOOL_ID
    #: Kept for the guide registry scan; the shell reads ``guide_name``.
    HELP_GUIDE = "Mood_Analyzer_User_Guide.docx"
    guide_name = HELP_GUIDE

    #: Prefix of this tool's ``audio_suite_config.json`` keys and of its report
    #: file names (``mood_parallel_mode``, ``mood_dry_run_log.txt``).
    SETTINGS_PREFIX: ClassVar[str] = "mood"
    #: The shared preset fields plus this tool's scope switch, so a saved preset
    #: remembers whether it scanned sub-folders.  Spelled out rather than spread
    #: from the shell's tuple: ``tests/test_preset_trio.py`` reads this value
    #: literally, so the frozen key set stays the lock it is.
    PRESET_FIELDS: ClassVar[tuple[str, ...]] = (
        "folder_path",
        "run_mode",
        "analysis_duration",
        "parallel_mode",
        "max_workers",
        "recursive",
    )
    #: The command recorded in the folder run lock.  The run tags files in
    #: place, so the shell's ``start_processing`` claims the folder for it.
    FOLDER_RUN_COMMAND: ClassVar[str] = "mood-analyzer"
    #: Preferences save on user edit; a run start (including a CLI override)
    #: changes no saved value (W3-7).
    SAVE_RUN_SETTINGS_ON_START: ClassVar[bool] = False

    STARTING_STATUS: ClassVar[str] = "Detecting mood from the audio signal..."
    REPORT_HEADER: ClassVar[str] = "MOOD DETECTION REPORT"
    #: The report's two counter words; the shell prints both verbatim.
    TAGGED_LABEL = "Tagged/Analyzed"
    SKIPPED_LABEL = "Skipped (undecodable/silent)"
    LIVE_COMPLETION_TEXT: ClassVar[str] = "Mood Tagging Complete!"
    DRY_RUN_COMPLETION_TEXT: ClassVar[str] = "Analysis Complete!"
    #: The heading the Results tab shows before the first run; a finished run
    #: replaces it with the dry/live text above.
    completion_text = "Mood Analysis Complete!"

    def __init__(self, root: tk.Tk) -> None:
        # ── Tk variables ──────────────────────────────────────────────────────
        self.folder_path = tk.StringVar()
        self.run_mode = tk.StringVar(value="Dry Run")
        # Changed in 4.1.0: the four settings seed from the shared saved store,
        # so a fresh window opens on what the card or last run left (W3-7).
        self.analysis_duration = tk.IntVar(value=int(mood_config.load_duration()))
        self.parallel_mode = tk.BooleanVar(value=mood_config.load_parallel())
        self.max_workers = tk.IntVar(value=int(mood_config.load_workers()))
        #: Level B: this machine's remembered scope choice (REC-2).  A missing
        #: key falls back to the product default, so a Level-C flip reaches a
        #: fresh install and never overrides a choice the user already made.
        self.recursive = tk.BooleanVar(value=mood_config.load_recursive())

        # Driver-mirrored run controls (Clear Logs / Parallel are display-only)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        self._launched_from_driver: bool = was_launched_from_driver()

        # ── The run's settings, snapshotted by start_processing ───────────────
        self._dir_path: str = ""
        self._is_dry_run: bool = True
        self._analysis_seconds: int = int(parameters.DURATION.default)
        self._parallel: bool = bool(parameters.PARALLEL.default)
        self._workers: int = int(parameters.WORKERS.default)
        self._recursive: bool = bool(parameters.RECURSIVE.default)
        #: The driver's Auto End flag.  The Setup-tab checkbox is the other half:
        #: either one closes the window, because a driver launch cannot click it.
        self.auto_end: bool = False

        # ── Worker slot pool ──────────────────────────────────────────────────
        # Built before super().__init__: the shell renders the grid from it.
        self.slot_vars: list[tk.StringVar] = [
            tk.StringVar(value="IDLE") for _ in range(DEFAULT_MAX_WORKERS)
        ]
        self._safe_slot_vars = make_safe_slot_vars(root, self.slot_vars)
        self.slot_queue: Queue[Any] = Queue()
        for i in range(DEFAULT_MAX_WORKERS):
            self.slot_queue.put(i)

        super().__init__(root)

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
        """Emit the folder row, the run controls and the analysis options."""
        widgets = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            run_mode=self.run_mode,
            analysis_duration=self.analysis_duration,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            on_browse=self._browse_folder,
            on_start=self.start_processing,
            driver_locked=self._launched_from_driver,
            parallel_mode=self.parallel_mode,
            max_workers=self.max_workers,
            recursive=self.recursive,
            preset_names=suite_config.list_presets(self.TOOL_ID),
            on_save_preset=self.store_preset,
            on_delete_preset=self.remove_preset,
            on_preset_selected=self.use_preset,
        )
        self.start_btn: tk.Button = widgets["start_btn"]
        self.controls_panel = widgets["controls_panel"]
        self._refresh_preset_list = widgets.get("refresh_preset_list")

    # ── Launcher handshake ────────────────────────────────────────────────────

    def _persist_preferences(self) -> None:
        """Save each shared parameter when the user edits it (D3, W3-7)."""
        if getattr(self, "_mood_preferences_traced", False) is True:
            return
        mood_rows.trace_preferences(
            {
                key: getattr(self, attr)
                for key, attr in parameters.WINDOW_VARIABLES.items()
            },
            owner=self,
            flag="_mood_preferences_traced",
        )

    def _apply_cli_args(self) -> None:
        """Apply only the settings the Master Driver's handshake gave.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the edit traces are installed after
        this method, and a run start saves nothing.
        """
        parsed = parse_cli()
        if not parsed.folder_path:
            return
        self.folder_path.set(parsed.folder_path)
        if getattr(parsed, "mode_given", False):
            self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)
        self.auto_end = parsed.auto_end
        if getattr(parsed, "recursive_given", False):
            self.recursive.set(bool(parsed.recursive))
        if getattr(parsed, "duration_given", False):
            self.analysis_duration.set(int(parsed.analysis_duration))
        if getattr(parsed, "parallel_mode_given", False):
            self.parallel_mode.set(bool(parsed.parallel_mode))
        if getattr(parsed, "max_workers_given", False):
            self.max_workers.set(int(parsed.max_workers))
        if parsed.auto_start:
            self.root.after(1500, self.start_processing)

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse_folder(self) -> None:
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )

    def _open_folder(self) -> None:
        """Open the source folder, since this tool processes files in-place."""
        self._open_source_folder_standard()

    def _start_run(self) -> None:
        """Snapshot the scope switch, then start the run's worker.

        Called by ``start_processing`` on the Tk thread after its validation, so
        the checkbox is read here and never by the worker.  The snapshot is
        not saved: a launcher or CLI override stays run-only, while a user
        edit saves through the preference trace (W3-7).
        """
        self._recursive = self.recursive.get()
        self._start_worker(self._run, ())

    # ── Background thread ─────────────────────────────────────────────────────

    @handle_audio_errors(reraise=False, context="mood_analyzer_app_run")
    @releases_folder_run
    def _run(self) -> None:
        """Analyse the snapshotted folder and queue the result for the poller."""
        is_dry_run = self._is_dry_run
        self._log_path = os.path.join(
            self._dir_path,
            f"{self.SETTINGS_PREFIX}_dry_run_log.txt"
            if is_dry_run
            else f"{self.SETTINGS_PREFIX}_sync_log.txt",
        )
        from mood_analyzer.core.signal_mood_engine import MOOD_MODEL

        header = [
            f"{self.REPORT_HEADER}\n",
            f"Model: {MOOD_MODEL}\n",
            f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
            f"Analysis Duration: {self._analysis_seconds} seconds\n",
            f"Sub-folders: {'yes' if self._recursive else 'no'}\n",
            f"Parallel: {'Yes' if self._parallel else 'No'}\n",
            f"Workers: {self._workers}\n",
            "=" * 60 + "\n",
        ]

        with active_batch(self.TOOL_ID, "tag_edit"):
            file_processor.run_analysis(
                dir_path=self._dir_path,
                is_dry_run=is_dry_run,
                analysis_duration=self._analysis_seconds,
                slot_vars=self._safe_slot_vars,
                slot_queue=self.slot_queue,
                on_progress=self._on_progress,
                on_complete=lambda **kw: self._on_complete(header=header, **kw),
                on_error=self._on_error,
                parallel_mode=self._parallel,
                max_workers=self._workers,
                recursive=self._recursive,
            )

    # ── Callbacks (worker thread: queue only, no widget writes) ──────────────

    def _on_progress(
        self,
        processed: int,
        total: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        """Queue one progress tick for the shell's poller."""
        self._ui_updates.put(
            ("progress", processed, total, skipped, errors, display_text)
        )

    def _on_complete(
        self,
        *,
        header: list[str],
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        **_extra: Any,
    ) -> None:
        """Record the run's note, write its report, then queue the finished run.

        The note is recorded before the report, so a damaged Tk or an
        unwritable log cannot suppress what the Master Driver reads.  The
        report is serialised on the run's own thread; every widget write is the
        poller's.  ``analysed`` is what the run handled without skipping or
        erroring, which is the count the report and the Results tab show.
        """
        record_caveats(
            DRIVER_TOOL_ID,
            shortfall(
                skipped, total, "track", "had no usable audio (undecodable or silent)"
            )
            if skipped
            else "",
            shortfall(errors, total, "track", "could not be analyzed")
            if errors
            else "",
        )
        analysed = processed - skipped - errors
        self._write_run_report_standard(
            header=header,
            log_entries=log_entries,
            rows=(),
            total=total,
            tagged=analysed,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
        )
        self._ui_updates.put(
            ("complete", total, analysed, skipped, errors, duration_secs)
        )

    def _on_error(self, message: str) -> None:
        """Queue a fatal run error for the shell's poller."""
        self._ui_updates.put(("error", message))

    # ── Rendering (Tk thread: one queued message at a time) ──────────────────

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        """Render one queued message on the Tk thread."""
        kind = message[0]
        if kind == "progress":
            _, processed, total, skipped, errors, display_text = message
            self._render_progress_standard(processed, total, display_text)
            # The window's own counters: the shell's stats line is only its
            # starting text, and this tool reports all three counts per tick.
            self.stats_label.config(
                text=f"Processed: {processed} | Skipped: {skipped} | Errors: {errors}"
            )
        elif kind == "complete":
            _, total, analysed, skipped, errors, duration_secs = message
            self._render_complete(total, analysed, skipped, errors, duration_secs)
        elif kind == "error":
            super()._on_error(message[1])

    def _render_complete(
        self,
        total: int,
        analysed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
    ) -> None:
        """Show the finished run (Tk thread only)."""
        self.summary_label.config(
            text=(
                f"Total: {total} files\n"
                f"Tagged/Analyzed: {analysed}\n"
                f"Skipped: {skipped}\n"
                f"Errors: {errors}"
            )
        )
        self.completion_text = (
            self.DRY_RUN_COMPLETION_TEXT
            if self._is_dry_run
            else self.LIVE_COMPLETION_TEXT
        )
        self.render_completion(duration_secs=duration_secs, output_dir=self._dir_path)

        # Auto End is honoured from *either* source: the driver-issued flag, or
        # the Setup-tab checkbox, which is editable on a standalone launch.
        if self.auto_end_requested():
            self.close_for_auto_end()


def main() -> None:
    root = tk.Tk()
    MoodAnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
