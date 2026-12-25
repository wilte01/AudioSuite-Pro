"""Tkinter UI for the Tag Editor.

The Tag Editor is the suite's interactive grid: the load walk fills a table of
files and their editable tag values, and the user prepares validated tag
requests (single-field edit, bulk transformation, Copy fields, saved template,
CSV import or online Lookup) and runs them together from EXECUTE TAG REQUESTS.

Changed in 2.2.1: the window is built on the suite's shared pieces (maintenance
item U5) — the palette Help bar, a three-tab notebook, the shared Processing tab
(progress bar, per-file list, status line) and Results tab (View Log / Open
Folder) — and the Setup tab is a ``BaseSetupFrame``, so the shared Run Controls
strip supplies the source row, the browse dialog, the Mode combobox and the
driver's orchestration display.  At the time the app was an
``AnalysisTagToolApp``: the load walk and every apply run went through the
processor's ``run_*`` entry points, so the run drove the shared
progress/completion handlers, the browse dialog was the shared one (initial
directory, last-directory memory), the argv handshake was the positional one
every folder tool reads, and each run wrote its report into the scanned folder
(``tag_editor_scan_log.txt`` for the load walk,
``tag_editor_dry_run_log.txt`` / ``tag_editor_sync_log.txt`` for an apply), which
is the file View Log opens.

Changed in 2.6.0: the Setup tab's **Copy Fields…** and **Templates…** actions
(plan F-E7). A copied field set and a saved template both become ``FieldEdit``
lists for the selected rows, so the dry-run diff, the run report and the undo
batch are the window's existing apply path rather than a second writer.

Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2, D8's wave 3), so the
shell owns the Help bar and the Processing and Results tabs and this tool keeps
its Setup panel and its grid.  Both run reports are written here now that the
window no longer inherits ``AnalysisTagToolApp``: each is serialised on the run's
thread with the ``SUMMARY:`` footer every peer writes, and the run's mode and
folder are snapshotted on the Tk thread in ``start_processing``/``_start_apply``
so the completion never reads a Tk variable off it.  Every callback the two run
kinds publish — the progress tick, the run error, the completion, the grid fill,
the row refresh and the CSV warnings — is a message on one ``SimpleQueue`` that
a poller the Tk thread starts drains, because the runs are raw
``threading.Thread`` workers and may not call ``root.after`` or a widget at all.
View Log and Open Folder are the shell's.

Changed in 2.9.0: that poller is the shared ``event_pump.pump_events``, so the
drain loop and its finished-run drain are the suite's one implementation (B2).

Changed in 2.9.0: the window keeps no tick id.  It has no close handler, so
nothing could ever cancel the pending tick, and a destroyed root drops its
``after`` callbacks itself (D30).

Changed in 2.9.0: the shell owns the hand-off - ``_start_worker`` builds the
queue and starts the thread, and ``_poll_ui_updates`` is inherited - so this
window supplies only ``_dispatch_ui_message`` (D31).

Changed in 2.9.0: the run report is the shell's ``_write_run_report_standard``,
so this window supplies only the run's rows (D32).

Changed in 3.8.0: the Library Grid shows the read-only ReplayGain summary in
its own column between Synced Lyrics and Custom Fields (plan WP-11).
"""
# Changed in 3.7.0: Copy Fields uses the shared taggable format list, so WMA
# and every other writable tag container is selectable (plan WP-7).
# Changed in 3.7.0: the grid shows the extended fields and a Custom Fields
# summary; templates and Copy Fields carry extended and custom fields, and
# artwork cells show a short summary instead of the data URI (plan WP-7).
# Changed in 3.8.0: the Lookup tick box opens the metadata lookup panel and
# adds the ticked candidate fields as a Lookup tag request; EXECUTE TAG
# REQUESTS runs it through the normal validated dry-run/undo path (plan WP-8).
# Changed in 3.8.0: the Library Grid fills in place inside Setup.  Opening the
# window with a folder, or choosing a new folder, starts a quick read that
# streams rows in pages; the full scan writes the scan report, but neither run
# selects a tab.  Runs are serialised so a second request waits for the one in
# flight, Processing stays a progress strip with Stop, and Results gains a
# click-only Back to Setup button (D51).
# Changed in 3.8.0: every immediate tag action becomes a tick box and the start
# button reads EXECUTE TAG REQUESTS.  The tick boxes collect the single-field,
# bulk, Copy fields, template, CSV and Lookup requests without writing; the
# button runs all ticked requests in one apply run, or the full scan when none
# is ticked (D52).
# Changed in 3.3.1: the Setup tab says what a run does.

from __future__ import annotations

import logging
import os
import sys
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared import suite_config as _suite_config
from audio_suite_shared.audio_formats import FORMAT_MATRIX
from audio_suite_shared.cli_helpers import UniversalCLIHandler
from audio_suite_shared.exceptions import (
    AudioSuiteError,
    handle_audio_errors,
)

# Changed in 3.4.0: the load walk honours the shared Stop button's signal.
from audio_suite_shared.run_stop import clear_stop, request_stop
from audio_suite_shared.styles import bootstrap_theme
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.tag_field_engine import (
    ARTWORK_FIELD,
    CUSTOM_FIELD_PREFIX,
    canonical_editor_field,
    is_extended_editor_field,
)
from audio_suite_shared.tag_templates import (
    TagTemplate,
    load_templates,
    parse_fields,
    save_template,
    template_from_file,
)

from ..core.csv_io import build_import_plan, export_csv
from ..core.processor import (
    FIELD_LABELS,
    REPLAYGAIN_FIELD,
    EditResult,
    FieldEdit,
    TagEditorProcessor,
    TagRow,
    build_bulk_edits,
    normalize_field,
    run_apply,
    run_scan,
)
from ..utils import cli_args
from . import setup_tab
from .lookup_panel import LookupPanel

logger = logging.getLogger(__name__)

#: Manifest id the Master Driver keys this tool's batch step by.
DRIVER_TOOL_ID = "tag_editor"

#: This program's own diagnostic log - what ``configure_logging("tag_editor")``
#: writes, and where the per-program detail goes.
PROGRAM_LOG_NAME = "tag_editor.log"

#: The run reports the window writes into the folder it scanned.  A load walk
#: and an apply run are different runs: the walk reports what it read, the apply
#: reports what it changed, so the walk has its own name instead of posing as a
#: dry run of an edit.
RUN_REPORT_SCAN = "tag_editor_scan_log.txt"
RUN_REPORT_DRY_RUN = "tag_editor_dry_run_log.txt"
RUN_REPORT_LIVE = "tag_editor_sync_log.txt"

#: File-dialog filter for the Copy Fields reference picker, derived from the
#: shared format matrix so every taggable container is selectable.
TAGGABLE_AUDIO_PATTERN = " ".join(
    f"*{extension}"
    for extension, capability in FORMAT_MATRIX.items()
    if capability.tag_writable
)

#: The two labels the shared Run Controls strip binds its Mode combobox to.
#: They are the Master Driver's own strings.
DRY_RUN = "Dry Run"
LIVE_UPDATE = "Live Update"
RUN_MODES = (DRY_RUN, LIVE_UPDATE)

#: The summary's middle line, per run kind: a load walk reads, an apply changes.
SCAN_LABEL = "Files read"
APPLY_LABEL = "Files changed"

#: The Library Grid panel's opening status line.
GRID_EMPTY_TEXT = "No tags loaded yet."

#: The request summary line before any tag-request tick box is ticked.
REQUEST_SUMMARY_EMPTY = "No tag requests ticked — EXECUTE runs a full scan."


def _folder_has_entries(folder: str) -> bool:
    """Return True when *folder* holds at least one entry.

    The check reads only the first level, so opening the window on a large
    folder stays fast and the quick read does the full walk in its worker.

    Args:
        folder: Candidate source directory.

    Returns:
        True when the directory can be listed and holds an entry.
    """
    try:
        with os.scandir(folder) as entries:
            return any(True for _ in entries)
    except OSError:
        return False


def _short_name(path: Path, limit: int = 18) -> str:
    """Return a short display name for the request summary line."""
    name = path.name
    if len(name) <= limit:
        return name
    return name[: limit - 3] + "..."


@dataclass
class _TagRequestBatch:
    """Edits and report extras collected from the ticked tag requests."""

    edits: list[FieldEdit] = dataclass_field(default_factory=list)
    actions: list[str] = dataclass_field(default_factory=list)
    extra_entries: list[str] = dataclass_field(default_factory=list)
    extra_summary: list[tuple[str, str]] = dataclass_field(default_factory=list)
    warnings: list[str] = dataclass_field(default_factory=list)
    notices: list[str] = dataclass_field(default_factory=list)


class TagEditorApp(SuiteApp):
    """Interactive grid for editing common tag fields across audio files."""

    title = "Tag Editor"
    window_key = "tag_editor_window"
    program_name = DRIVER_TOOL_ID
    #: Shipped guide the Help button opens.  Registered in
    #: ``audio_suite_shared.platform_utils.guide_to_program``; an empty value
    #: would make the shell's Help button a silent no-op.
    HELP_GUIDE = "Tag_Editor_User_Guide.docx"
    guide_name = HELP_GUIDE
    # The labels this window has always shown; the shell does not renumber.
    tab_labels = (" 1. Setup ", " 2. Processing ", " 3. Results ")

    TAGGED_LABEL: str = SCAN_LABEL
    DRY_COMPLETE_LABEL: str = "Apply Complete!"
    LIVE_COMPLETE_LABEL: str = "Tags Written!"
    #: The heading the Results tab shows before a run; a finished run replaces
    #: it with the wording for its mode.
    completion_text: str = "Run Complete!"

    #: The manifest id the window has always declared (tests and the driver
    #: read it); ``program_name`` above is the shell's copy of the same value.
    TOOL_ID: str = DRIVER_TOOL_ID

    #: Set from argv in ``__init__``.  The default keeps an ``object.__new__``
    #: test shell on the interactive (modal-warning) path.
    _launched_from_driver: bool = False
    #: Read by the completion, which closes the window when it is set.
    auto_end: bool = False
    #: Built by the shell from the Setup panel.
    _setup_frame: Any = None
    #: The run's mode and folder, snapshotted on the Tk thread by
    #: ``start_processing``/``_start_apply`` so the completion reads no Tk
    #: variable.
    _run_mode: str = ""
    _run_folder: str = ""
    #: What the current/last run is: "scan", "quick" or "apply".
    _run_kind: str = "apply"
    #: True while a worker is live; another run clicked meanwhile is queued.
    _run_in_flight: bool = False
    #: The launch callable waiting for the in-flight run to end, or None.
    _queued_worker: Any = None
    #: The folder whose tags are already read or being read by a quick read.
    _quick_read_folder: str = ""
    #: True when the driver's auto-start is scheduled, so open reads wait.
    _auto_start_scheduled: bool = False
    #: Bound in ``__init__`` to the Library Grid panel's status line.
    grid_status: Any = None

    def __init__(self, root: tk.Tk, *, apply_argv: bool = True) -> None:
        """Initialise the Tag Editor window.

        Args:
            root: Tk root window.
            apply_argv: Whether to apply the Master-Driver handshake from
                ``sys.argv``.  The ``--directory`` module entry pre-populates
                the source itself and starts the walk, so it opts out.
        """
        # ── Tk variables ──────────────────────────────────────────────────────
        self.folder_path: tk.StringVar = tk.StringVar()
        #: The strip's Mode value; the only write path for dry/live.
        self.run_mode: tk.StringVar = tk.StringVar(value=DRY_RUN)
        self.field_var: tk.StringVar = tk.StringVar(value="title")
        self.value_var: tk.StringVar = tk.StringVar()
        self.clear_var: tk.BooleanVar = tk.BooleanVar(value=False)
        self.bulk_operation_var: tk.StringVar = tk.StringVar(value="Set Blank")
        self.bulk_field_var: tk.StringVar = tk.StringVar(value="genre")
        self.second_field_var: tk.StringVar = tk.StringVar(value="album_artist")
        self.case_mode_var: tk.StringVar = tk.StringVar(value="Title Case")
        #: Tag-request tick boxes: ticked requests wait for the start button.
        self.single_request_var = tk.BooleanVar(value=False)
        self.bulk_request_var = tk.BooleanVar(value=False)
        self.copy_request_var = tk.BooleanVar(value=False)
        self.template_request_var = tk.BooleanVar(value=False)
        self.csv_request_var = tk.BooleanVar(value=False)
        self.lookup_request_var = tk.BooleanVar(value=False)
        #: Names the ticked requests, or the full-scan fallback when none is.
        self.request_summary_var = tk.StringVar(value=REQUEST_SUMMARY_EMPTY)

        #: Mirrors of the driver's orchestration strip.  Auto Start/Auto End are
        #: honoured; Clear Logs and Parallel are display-only because the
        #: driver executes them.
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)

        #: Master Driver handshake: the panel is locked when it launched this
        #: process.  A caller that opted out is not a driven launch, whatever
        #: its argv length says.
        self._launched_from_driver = apply_argv and cli_args.was_launched_from_driver()

        #: The grid's model: iid (the file path) -> (path, editable values).
        self._rows: dict[str, tuple[Path, dict[str, str | None]]] = {}
        #: The Library Grid panel's status line.
        self.grid_status = tk.StringVar(value=GRID_EMPTY_TEXT)

        #: Run coordination: one worker at a time; a new request waits for it.
        self._run_in_flight = False
        self._queued_worker = None
        self._queued_wait_scheduled = False
        self._quick_read_folder = ""
        self._auto_start_scheduled = False

        #: The processor is kept so Stop can signal the walk it started.
        self.processor = TagEditorProcessor()

        #: Filled at the start of a run with the report path inside the scanned
        #: folder; blank until then, which makes View Log say so instead of
        #: opening the suite log.
        self._log_path: str = ""

        #: Per-apply-run context the completion adds to the report and the
        #: summary (CSV bookkeeping), captured before the thread starts so the
        #: completion signature stays the processor's payload plus the report
        #: header.
        self._pending_extra_entries: tuple[str, ...] = ()
        self._pending_extra_summary: tuple[tuple[str, str], ...] = ()
        self._pending_warnings: tuple[str, ...] = ()

        #: Inputs chosen for the ticked requests, snapshotted before Execute.
        self._pending_copy: tuple[Path, dict[str, str], tuple[str, ...]] | None = None
        self._pending_template: TagTemplate | None = None
        self._pending_csv: Path | None = None
        self._pending_lookup: tuple[dict[str, str], str, str] | None = None
        self._lookup_panel: LookupPanel | None = None

        super().__init__(root)
        # The shared Processing tab starts at "Waiting..."; this window has
        # always said "Ready" until a run begins.
        self.overall_status.set("Ready")
        if apply_argv:
            self._apply_cli_args(cli_args.parse())

        # Force UI refresh so Entry widgets display current variable values.
        self.root.update_idletasks()

        # ── Restore last-used directory (if not set by CLI) ───────────────────
        if not self.folder_path.get():
            last: str = _suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)
        # Changed in 3.8.0: a folder that already holds files fills the grid
        # with a quick read, without a click and without changing tabs.
        self._start_quick_read()

    # ── Shell tabs ───────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the grid, the edit form and the run controls into the tab."""
        widgets: dict[str, Any] = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            run_mode=self.run_mode,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            field_var=self.field_var,
            value_var=self.value_var,
            clear_var=self.clear_var,
            bulk_operation_var=self.bulk_operation_var,
            bulk_field_var=self.bulk_field_var,
            second_field_var=self.second_field_var,
            case_mode_var=self.case_mode_var,
            single_request_var=self.single_request_var,
            bulk_request_var=self.bulk_request_var,
            copy_request_var=self.copy_request_var,
            template_request_var=self.template_request_var,
            csv_request_var=self.csv_request_var,
            lookup_request_var=self.lookup_request_var,
            request_summary_var=self.request_summary_var,
            on_browse=self._browse_folder,
            on_start=self.start_processing,
            on_stop=self.stop_processing,
            on_request_changed=self._refresh_request_summary,
            on_import_csv=self._on_import_csv_toggled,
            on_export_csv=self.export_csv,
            on_copy_fields=self._on_copy_fields_toggled,
            on_templates=self._on_templates_toggled,
            on_lookup=self._on_lookup_toggled,
            on_tree_select=self._on_tree_select,
            grid_status=self.grid_status,
            driver_locked=self._launched_from_driver,
            modes=RUN_MODES,
        )
        self._setup_frame = widgets["setup_frame"]
        self.start_btn = widgets["start_btn"]
        self.stop_btn = widgets["stop_btn"]
        self.tree: ttk.Treeview = widgets["tree"]
        self.value_entry: tk.Entry = widgets["value_entry"]
        self.controls_panel = widgets["controls_panel"]
        self.grid_panel: tk.LabelFrame = widgets["grid_panel"]
        self.grid_status_label: tk.Label = widgets["grid_status_label"]
        self.request_summary_label: tk.Label = widgets["request_summary_label"]
        source_entry = self.controls_panel.source_entry
        source_entry.bind("<Return>", self._on_source_entry_committed)
        source_entry.bind("<FocusOut>", self._on_source_entry_committed)

    def _build_results_tab(self, parent: tk.Frame) -> None:
        """Build the shared Results tab and add the click-only Back button."""
        super()._build_results_tab(parent)
        # Changed in 3.8.0: Results stays the place for the write job.  Back
        # to Setup moves the user only when it is clicked, never by itself.
        self.back_to_setup_btn = tk.Button(
            self.summary_label.master,
            text="Back to Setup",
            width=30,
            pady=4,
            command=self.back_to_setup,
            font=styles.FONT_BUTTON,
        )
        self.back_to_setup_btn.pack(pady=(6, 0))

    def back_to_setup(self) -> None:
        """Return to the Setup tab when the user clicks Back to Setup."""
        self.notebook.select(self.setup_frame)

    # ── User actions ──────────────────────────────────────────────────

    def _browse_folder(self) -> None:
        """Browse for a music directory, then quick-read a new choice."""
        previous = self.folder_path.get().strip()
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )
        chosen = self.folder_path.get().strip()
        if chosen and chosen != previous:
            # A folder picked again after another one is a new choice, so the
            # quick read starts even if this folder was read before.
            self._quick_read_folder = ""
            self._start_quick_read()

    def _on_source_entry_committed(self, _event: object = None) -> None:
        """Quick-read a folder typed into the source entry when it changes."""
        folder = self.folder_path.get().strip()
        if folder and folder != self._quick_read_folder:
            self._start_quick_read()

    # ── CLI handling ──────────────────────────────────────────────────────────

    def _apply_cli_args(self, parsed: cli_args.TagEditorArgs) -> None:
        """Apply a parsed Master-Driver handshake onto the controls.

        Every route that writes a control has to reach the same widget the
        user's own edit would, and the auto-start has to be scheduled rather
        than run inside ``__init__``, so the window is drawn first.

        Args:
            parsed: The per-tool ``cli_args.parse()`` dataclass.
        """
        self.run_mode.set(LIVE_UPDATE if parsed.live_mode else DRY_RUN)
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)
        self.auto_end = bool(parsed.auto_end)

        if not parsed.folder_path:
            return

        cli_handler = UniversalCLIHandler(self)
        should_auto_start = cli_handler.apply_cli_args(
            parsed,
            folder_var=self.folder_path,
            auto_start_func=self.start_processing,
        )
        if should_auto_start:
            # The driver's scheduled scan starts instead of an open quick read.
            self._auto_start_scheduled = True
            self.root.after(1500, self.start_processing)

    # ── Load run ──────────────────────────────────────────────────────────────

    def start_processing(self) -> None:
        """Run the ticked tag requests, or a full scan when none is ticked.

        With no request tick box ticked the start button keeps its full-scan
        job: it reads every file in the folder and writes the scan report.
        With one or more requests ticked, it collects them into one apply run
        so the report, the undo batch and the Results summary cover the batch.
        """
        folder = self.folder_path.get().strip()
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

        if not self._any_tag_request_ticked():
            self._start_full_scan(folder)
            return

        batch = self._collect_tag_requests()
        if batch is None:
            return
        if not batch.edits:
            if batch.notices:
                self.overall_status.set(batch.notices[0])
            elif batch.actions:
                self.overall_status.set(
                    f"{'; '.join(batch.actions)}: no edits to apply."
                )
            else:
                self.overall_status.set("No edits to apply.")
            return
        for notice in batch.notices:
            batch.extra_summary.append(("No changes", notice))
        self._start_apply(
            batch.edits,
            action="; ".join(batch.actions),
            extra_entries=tuple(batch.extra_entries),
            extra_summary=tuple(batch.extra_summary),
            warnings=tuple(batch.warnings),
        )

    def _start_full_scan(self, folder: str) -> None:
        """Run the full library scan and write its report.

        Args:
            folder: The validated source directory.
        """
        mode = self.run_mode.get()
        header: list[str] = [
            "TAG EDITOR REPORT\n",
            "Action: full library scan\n",
            f"Directory: {folder}\n",
            "=" * 60 + "\n",
        ]
        self._quick_read_folder = folder

        def _launch() -> None:
            """Snapshot the run and start the full scan (Tk thread)."""
            self._run_kind = "scan"
            self._run_mode = mode
            self._run_folder = folder
            self._log_path = os.path.join(folder, RUN_REPORT_SCAN)
            self._pending_extra_entries = ()
            self._pending_extra_summary = ()
            self._pending_warnings = ()
            self._clear_grid()
            self._set_grid_status("Reading tags...")
            # Changed in 3.5.1: a new walk starts unstopped after an older stop.
            processor = TagEditorProcessor()
            self.processor = processor
            processor.clear_stop()
            clear_stop()
            self._prepare_run("Scanning library...")
            logger.info("start_processing: folder=%s", folder)
            self._start_worker(self._run_scan, (folder, header, processor))

        self._launch_or_queue(_launch)

    @handle_audio_errors(reraise=False, context="tag_editor_app_scan")
    def _run_scan(
        self,
        folder: str,
        header: list[str],
        processor: TagEditorProcessor | None = None,
    ) -> None:
        """Background thread: delegate to :func:`processor.run_scan`.

        Args:
            folder: Root directory to walk.
            header: Report header lines for this run.
            processor: The processor this run started with.
        """
        run_scan(
            folder,
            on_progress=self._on_progress,
            on_complete=lambda **kw: self._finish_scan(header=header, **kw),
            on_error=self._on_error,
            processor=processor if processor is not None else self.processor,
            on_page=self._on_scan_page,
        )

    def stop_processing(self) -> None:
        """Request the running walk to stop and update the status line."""
        # Changed in 3.8.0: Stop also cancels a run queued behind the current
        # one, so the quick read, the full scan and the progress strip all end.
        if getattr(self, "_queued_worker", None) is not None:
            self._queued_worker = None
        # Changed in 3.4.0: signal both the scan's processor and the shared
        # stop flag so an apply run stops from the same button too.
        self.processor.stop()
        request_stop()
        self.overall_status.set("Stopping...")
        stop_button = getattr(self, "stop_button", None)
        if stop_button is not None:
            stop_button.config(state=tk.DISABLED, text="Stopping...")

    def _finish_scan(
        self,
        header: list[str],
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        rows: list[TagRow],
        **_extra: Any,
    ) -> None:
        """Write the walk's report, then queue the Results summary.

        Bound by the wiring lambda rather than overriding a shell handler: the
        payload carries ``rows``, which the shell never learns, and a required
        field an override adds to the supertype's signature is a type error.

        Runs on the worker thread: the report is written here, and every widget
        write is queued for the Tk poller.  The grid rows already arrived in
        pages through :meth:`_on_scan_page`, so no grid message is queued.

        Args:
            header: Report header lines for this run.
            total: Files the walk visited.
            processed: Files it finished visiting.
            skipped: Files left alone (unsupported format).
            errors: Files whose tags could not be read.
            duration_secs: Wall-clock run time.
            log_entries: The per-file report lines.
            rows: The loaded grid rows.
            **_extra: Any other completion field the processor publishes.
        """
        self.TAGGED_LABEL = SCAN_LABEL
        tagged = processed - skipped - errors
        summary_rows: tuple[tuple[str, str], ...] = (
            (("Audio files", f"{len(rows)} of {total} files"),) if total else ()
        )
        self._write_run_report_standard(
            header=header,
            log_entries=log_entries,
            rows=summary_rows,
            total=total,
            tagged=tagged,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
        )
        self._ui_updates.put(
            ("complete", total, tagged, skipped, errors, duration_secs, summary_rows)
        )

    # ── Quick read (automatic, no report) ────────────────────────────────────

    def _start_quick_read(self) -> None:
        """Read the current folder's tags without a click, when it has files."""
        if getattr(self, "_auto_start_scheduled", False):
            return
        folder = self.folder_path.get().strip()
        if not folder or not os.path.isdir(folder):
            return
        if not _folder_has_entries(folder):
            return
        if folder == getattr(self, "_quick_read_folder", ""):
            return
        self._quick_read_folder = folder

        def _launch() -> None:
            """Snapshot the quick read and start it (Tk thread)."""
            self._run_kind = "quick"
            self._run_folder = folder
            self._clear_grid()
            self._set_grid_status("Reading tags...")
            processor = TagEditorProcessor()
            self.processor = processor
            processor.clear_stop()
            clear_stop()
            self._prepare_run("Reading tags...", quick=True)
            logger.info("start_quick_read: folder=%s", folder)
            self._start_worker(self._run_quick_read, (folder, processor))

        self._launch_or_queue(_launch)

    @handle_audio_errors(reraise=False, context="tag_editor_app_quick_read")
    def _run_quick_read(self, folder: str, processor: TagEditorProcessor) -> None:
        """Background thread: quick tag read through :func:`run_scan`.

        Args:
            folder: Root directory to walk.
            processor: The processor this run started with.
        """
        run_scan(
            folder,
            on_progress=self._on_progress,
            on_complete=lambda **kw: self._finish_quick_read(**kw),
            on_error=self._on_error,
            processor=processor,
            on_page=self._on_scan_page,
        )

    def _finish_quick_read(
        self,
        *,
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        rows: list[TagRow],
        **_extra: Any,
    ) -> None:
        """Queue the quick read's grid state (no report, no Results update).

        Runs on the worker thread; the poller renders the final status line.

        Args:
            total: Files the walk visited.
            processed: Files it finished visiting.
            skipped: Files left alone (unsupported format).
            errors: Files whose tags could not be read.
            duration_secs: Unused; a quick read writes no report or time.
            log_entries: Unused; a quick read writes no report.
            rows: Unused; the rows already arrived in pages.
            **_extra: Any other completion field the processor publishes.
        """
        del duration_secs, log_entries, rows
        self._ui_updates.put(("quick_done", total, processed, skipped, errors))

    @staticmethod
    def _grid_cell(field: str, value: str | None) -> str:
        """Render one value for a grid cell, keeping artwork compact."""
        if not value:
            return ""
        if field == ARTWORK_FIELD:
            mime = value.split(";", 1)[0].removeprefix("data:") or "image"
            return f"Embedded ({mime})"
        if len(value) > 120:
            return value[:117] + "..."
        return value

    @classmethod
    def _custom_summary(cls, values: dict[str, str | None]) -> str:
        """Return the Custom Fields summary text for one row."""
        parts = [
            f"{name[len(CUSTOM_FIELD_PREFIX) :]}={value}"
            for name, value in sorted(values.items())
            if name.startswith(CUSTOM_FIELD_PREFIX) and value
        ]
        summary = "; ".join(parts)
        return summary if len(summary) <= 200 else summary[:197] + "..."

    def _set_grid_status(self, text: str) -> None:
        """Write the tag panel's status line when the window has one."""
        status = getattr(self, "grid_status", None)
        if status is not None:
            status.set(text)

    def _clear_grid(self) -> None:
        """Remove every row from the Library Grid (main thread)."""
        self.tree.delete(*self.tree.get_children())
        self._rows.clear()

    def _append_grid_rows(self, rows: list[TagRow]) -> None:
        """Append *rows* to the Library Grid without clearing it (main thread).

        Args:
            rows: One page of loaded rows, in walk order.
        """
        for row in rows:
            iid = str(row.path)
            if iid in self._rows:
                continue
            values = tuple(
                self._grid_cell(field, row.values.get(field)) for field in FIELD_LABELS
            )
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    row.path.name,
                    *values,
                    self._grid_cell(REPLAYGAIN_FIELD, row.values.get(REPLAYGAIN_FIELD)),
                    self._custom_summary(row.values),
                ),
            )
            self._rows[iid] = (row.path, dict(row.values))

    def _fill_grid(self, rows: list[TagRow]) -> None:
        """Replace the grid with *rows* (main thread).

        Args:
            rows: The rows the load walk produced, in walk order.
        """
        self._clear_grid()
        self._append_grid_rows(rows)
        status = f"Loaded {len(rows)} audio file(s)"
        self._set_grid_status(status)
        self.overall_status.set(status)

    # ── Tag requests ──────────────────────────────────────────────────────────

    def _any_tag_request_ticked(self) -> bool:
        """Return True when at least one tag-request tick box is ticked."""
        return any(
            var.get()
            for var in (
                self.single_request_var,
                self.bulk_request_var,
                self.copy_request_var,
                self.template_request_var,
                self.csv_request_var,
                self.lookup_request_var,
            )
        )

    def _refresh_request_summary(self) -> None:
        """Name the ticked requests in the Setup summary line."""
        summary = getattr(self, "request_summary_var", None)
        if summary is None:
            return
        parts: list[str] = []
        if self.single_request_var.get():
            parts.append("single field edit")
        if self.bulk_request_var.get():
            parts.append("bulk operation")
        if self.copy_request_var.get():
            if self._pending_copy is None:
                parts.append("copy fields")
            else:
                parts.append(f"copy fields from {_short_name(self._pending_copy[0])}")
        if self.template_request_var.get():
            if self._pending_template is None:
                parts.append("template")
            else:
                parts.append(f"template {self._pending_template.name!r}")
        if self.csv_request_var.get():
            if self._pending_csv is None:
                parts.append("import CSV")
            else:
                parts.append(f"import {_short_name(self._pending_csv)}")
        if self.lookup_request_var.get():
            if self._pending_lookup is None:
                parts.append("lookup")
            else:
                _fields, provider, provider_id = self._pending_lookup
                label = provider if not provider_id else f"{provider} {provider_id}"
                parts.append(f"lookup {label}")
        summary.set(f"Ticked: {'; '.join(parts)}" if parts else REQUEST_SUMMARY_EMPTY)

    def _on_copy_fields_toggled(self) -> None:
        """Choose the Copy fields reference when its tick box is ticked."""
        if self.copy_request_var.get():
            self.copy_fields()
        else:
            self._clear_copy_request()

    def _on_templates_toggled(self) -> None:
        """Choose or save a template when its tick box is ticked."""
        if self.template_request_var.get():
            self.templates()
        else:
            self._clear_template_request()

    def _on_import_csv_toggled(self) -> None:
        """Choose the CSV file when its tick box is ticked."""
        if self.csv_request_var.get():
            self.import_csv()
        else:
            self._clear_csv_request()

    def _on_lookup_toggled(self) -> None:
        """Open the Lookup panel when its tick box is ticked."""
        if self.lookup_request_var.get():
            self.lookup()
        else:
            self._clear_lookup_request()

    def _collect_tag_requests(self) -> _TagRequestBatch | None:
        """Build one apply batch from the ticked requests, or None on error."""
        batch = _TagRequestBatch()
        if self.single_request_var.get() and not self._add_single_request(batch):
            return None
        if self.bulk_request_var.get() and not self._add_bulk_request(batch):
            return None
        if self.copy_request_var.get() and not self._add_copy_request(batch):
            return None
        if self.template_request_var.get() and not self._add_template_request(batch):
            return None
        if self.csv_request_var.get() and not self._add_csv_request(batch):
            return None
        if self.lookup_request_var.get() and not self._add_lookup_request(batch):
            return None
        return batch

    def _add_single_request(self, batch: _TagRequestBatch) -> bool:
        """Add the single-field edit for the highlighted rows to *batch*."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return False
        if self._rows.get(selection[0]) is None:
            messagebox.showwarning("Tag Editor", "Load the grid before editing.")
            return False
        try:
            field = normalize_field(self.field_var.get())
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            return False

        value = None if self.clear_var.get() else self.value_var.get()
        batch.edits.extend(
            FieldEdit(path=self._rows[iid][0], field=field, value=value)
            for iid in selection
            if iid in self._rows
        )
        label = FIELD_LABELS.get(field, field)
        batch.actions.append(f"Single field edit: {label}")
        return True

    def _add_bulk_request(self, batch: _TagRequestBatch) -> bool:
        """Add the bulk operation for the highlighted rows to *batch*."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return False
        rows = [
            TagRow(path=self._rows[iid][0], values=dict(self._rows[iid][1]))
            for iid in selection
            if iid in self._rows
        ]
        if not rows:
            messagebox.showwarning("Tag Editor", "Load the grid before editing.")
            return False
        operation = self.bulk_operation_var.get()
        try:
            edits = build_bulk_edits(
                rows,
                operation,
                self.bulk_field_var.get(),
                second_field=self.second_field_var.get(),
                case_mode=self.case_mode_var.get(),
            )
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            return False
        batch.actions.append(f"Bulk operation: {operation}")
        if edits:
            batch.edits.extend(edits)
        else:
            batch.notices.append(
                f"{operation}: no changes — every selected row already matches."
            )
        return True

    def import_csv(self) -> bool:
        """Choose a CSV file for the Import CSV tag request."""
        directory = self.folder_path.get().strip()
        if not directory:
            messagebox.showerror(
                "Tag Editor", "Select a music library directory first."
            )
            self._clear_csv_request()
            return False
        selected = filedialog.askopenfilename(
            title="Import Tag CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not selected:
            self._clear_csv_request()
            return False
        self._pending_csv = Path(selected)
        self.csv_request_var.set(True)
        self._refresh_request_summary()
        return True

    def _clear_csv_request(self) -> None:
        """Clear the pending CSV request and untick its box."""
        self._pending_csv = None
        self.csv_request_var.set(False)
        self._refresh_request_summary()

    def _add_csv_request(self, batch: _TagRequestBatch) -> bool:
        """Plan the chosen CSV import and add it to *batch*."""
        if self._pending_csv is None:
            messagebox.showerror("Tag Editor", "Choose a CSV file to import.")
            return False
        directory = self.folder_path.get().strip()
        if not directory:
            messagebox.showerror(
                "Tag Editor", "Select a music library directory first."
            )
            return False
        try:
            plan = build_import_plan(self._pending_csv, Path(directory))
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            return False
        batch.edits.extend(plan.edits)
        batch.actions.append(f"CSV import: {self._pending_csv.name}")
        batch.extra_entries.extend(
            f"[SKIPPED]   CSV row: {row_error}\n" for row_error in plan.row_errors
        )
        batch.extra_summary.append(("CSV rows read", str(plan.row_count)))
        if plan.ignored_columns:
            batch.extra_summary.append(
                ("Ignored columns", ", ".join(plan.ignored_columns))
            )
        batch.warnings.extend(plan.row_errors)
        return True

    def export_csv(self) -> None:
        """Write the loaded grid to a CSV file."""
        if not self._rows:
            messagebox.showwarning("Tag Editor", "Load the grid before exporting.")
            return
        selected = filedialog.asksaveasfilename(
            title="Export Tag CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not selected:
            return
        rows = [
            TagRow(path=path, values=dict(values))
            for path, values in self._rows.values()
        ]
        directory = self.folder_path.get().strip()
        try:
            written = export_csv(
                rows,
                Path(selected),
                Path(directory) if directory else None,
            )
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            return
        self.overall_status.set(f"Exported {written} file row(s) to {selected}")

    # ── Copy from a reference file and saved templates ────────────────────────

    def _selected_paths(self) -> list[Path]:
        """Return the file paths behind the current grid selection."""
        return [
            self._rows[iid][0] for iid in self.tree.selection() if iid in self._rows
        ]

    def lookup(self) -> LookupPanel | None:
        """Open the metadata lookup panel; ticked fields become a request."""
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            self._clear_lookup_request()
            return None
        panel = LookupPanel(
            self.root,
            selected_path=paths[0],
            on_apply=self._queue_lookup_candidate,
        )
        self._lookup_panel = panel
        panel.bind("<Destroy>", self._on_lookup_panel_closed, add="+")
        self._refresh_request_summary()
        return panel

    def _clear_lookup_request(self) -> None:
        """Clear the pending Lookup request and untick its box."""
        self._pending_lookup = None
        self.lookup_request_var.set(False)
        self._refresh_request_summary()

    def _on_lookup_panel_closed(self, event: Any) -> None:
        """Untick Lookup when its panel closes without adding a request."""
        panel = getattr(self, "_lookup_panel", None)
        if panel is None or event.widget is not panel:
            return
        self._lookup_panel = None
        if self._pending_lookup is None:
            self._clear_lookup_request()

    def _queue_lookup_candidate(
        self, fields: dict[str, str], candidate: object
    ) -> None:
        """Store ticked lookup fields as the pending Lookup tag request.

        Args:
            fields: Field name → chosen value from the lookup panel.
            candidate: The chosen metadata candidate, used for the report label.
        """
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return
        if not fields:
            return
        provider = getattr(candidate, "provider", "lookup")
        provider_id = getattr(candidate, "provider_id", "")
        self._pending_lookup = (dict(fields), str(provider), str(provider_id))
        self.lookup_request_var.set(True)
        self._refresh_request_summary()
        panel = getattr(self, "_lookup_panel", None)
        if panel is not None:
            panel.destroy()

    def _add_lookup_request(self, batch: _TagRequestBatch) -> bool:
        """Add the pending Lookup request for the selected rows to *batch*."""
        if self._pending_lookup is None:
            messagebox.showerror(
                "Tag Editor", "Use Lookup to add fields to the tag requests."
            )
            return False
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return False
        fields, provider, provider_id = self._pending_lookup
        edits = [
            FieldEdit(path=path, field=field, value=value)
            for path in paths
            for field, value in fields.items()
        ]
        if not edits:
            messagebox.showerror("Tag Editor", "Choose at least one lookup field.")
            return False
        batch.edits.extend(edits)
        batch.actions.append(f"Lookup: {provider} {provider_id}".strip())
        return True

    def copy_fields(self) -> bool:
        """Choose a reference and fields for the Copy fields request."""
        if not self._selected_paths():
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            self._clear_copy_request()
            return False
        reference = filedialog.askopenfilename(
            title="Copy Fields From",
            filetypes=[
                ("Audio files", TAGGABLE_AUDIO_PATTERN),
                ("All files", "*.*"),
            ],
        )
        if not reference:
            self._clear_copy_request()
            return False
        requested = simpledialog.askstring(
            "Copy Fields",
            "Fields to copy (comma-separated):",
            initialvalue="title,artist,album,album_artist",
        )
        if not requested:
            self._clear_copy_request()
            return False
        try:
            names = parse_fields(requested)
            template = template_from_file(reference, names)
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            self._clear_copy_request()
            return False
        absent = tuple(name for name in names if name not in template.fields)
        self._pending_copy = (Path(reference), dict(template.fields), absent)
        self.copy_request_var.set(True)
        self._refresh_request_summary()
        return True

    def _clear_copy_request(self) -> None:
        """Clear the pending Copy fields request and untick its box."""
        self._pending_copy = None
        self.copy_request_var.set(False)
        self._refresh_request_summary()

    def _add_copy_request(self, batch: _TagRequestBatch) -> bool:
        """Add the Copy fields request for the selected rows to *batch*."""
        if self._pending_copy is None:
            messagebox.showerror(
                "Tag Editor", "Choose a reference file for Copy fields."
            )
            return False
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return False
        reference, values, absent = self._pending_copy
        # extended/custom fields copy through the same FieldEdit apply path
        batch.edits.extend(
            FieldEdit(path=path, field=name, value=value)
            for path in paths
            for name, value in values.items()
        )
        batch.actions.append(f"Copy fields from {reference.name}")
        if absent:
            batch.extra_summary.append(("Fields not in reference", ", ".join(absent)))
        return True

    def templates(self) -> bool:
        """Choose a saved template for the Apply template request, or save one.

        Returns:
            True when a template is queued for EXECUTE TAG REQUESTS.
        """
        saved = load_templates()
        listed = ", ".join(sorted(saved)) or "(none saved)"
        choice = simpledialog.askstring(
            "Templates",
            f"Saved: {listed}\n\nType a name to add it to the tag requests, or "
            "save:<name> to save the selected row's values.",
        )
        if not choice:
            self._clear_template_request()
            return False
        name = choice.strip()
        if name.lower().startswith("save:"):
            self.save_selection_as_template(name.split(":", 1)[1].strip())
            self._clear_template_request()
            return False
        template = saved.get(name)
        if template is None:
            messagebox.showerror("Tag Editor", f"No saved template named {name!r}.")
            self._clear_template_request()
            return False
        if not self._selected_paths():
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            self._clear_template_request()
            return False
        if not any(
            field in FIELD_LABELS or is_extended_editor_field(field)
            for field in template.fields
        ):
            messagebox.showerror(
                "Tag Editor", f"Template {name!r} has no editable grid fields."
            )
            self._clear_template_request()
            return False
        self._pending_template = template
        self.template_request_var.set(True)
        self._refresh_request_summary()
        return True

    def _clear_template_request(self) -> None:
        """Clear the pending template request and untick its box."""
        self._pending_template = None
        self.template_request_var.set(False)
        self._refresh_request_summary()

    def save_selection_as_template(self, name: str) -> bool:
        """Store the first selected row's editable values under *name*.

        Args:
            name: Template name.

        Returns:
            True when the template was saved.
        """
        cleaned = name.strip()
        if not cleaned:
            messagebox.showerror("Tag Editor", "A template needs a name.")
            return False
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning(
                "Tag Editor", "Select a file row to copy its values."
            )
            return False
        selection = self.tree.selection()
        values = dict(self._rows[selection[0]][1])
        fields = {
            canonical: value
            for field, value in values.items()
            if (
                (canonical := canonical_editor_field(field)) is not None
                and isinstance(value, str)
                and value
            )
        }
        if not fields:
            messagebox.showwarning(
                "Tag Editor", "The selected row has no tag values to save."
            )
            return False
        try:
            save_template(
                TagTemplate(name=cleaned, fields=fields, source=str(paths[0]))
            )
        except AudioSuiteError as exc:
            messagebox.showerror("Tag Editor", str(exc))
            return False
        self.overall_status.set(f"Saved template '{cleaned}' ({len(fields)} field(s))")
        return True

    def _add_template_request(self, batch: _TagRequestBatch) -> bool:
        """Add the pending template's editable fields to *batch*."""
        if self._pending_template is None:
            messagebox.showerror("Tag Editor", "Choose a saved template to apply.")
            return False
        paths = self._selected_paths()
        if not paths:
            messagebox.showwarning("Tag Editor", "Select at least one file row.")
            return False
        template = self._pending_template
        edits = [
            FieldEdit(path=path, field=field, value=value)
            for path in paths
            for field, value in template.fields.items()
            if field in FIELD_LABELS or is_extended_editor_field(field)
        ]
        if not edits:
            messagebox.showerror(
                "Tag Editor", f"Template {template.name!r} has no editable grid fields."
            )
            return False
        batch.edits.extend(edits)
        batch.actions.append(f"Template: {template.name}")
        return True

    def _start_apply(
        self,
        edits: list[FieldEdit],
        *,
        action: str,
        extra_entries: tuple[str, ...] = (),
        extra_summary: tuple[tuple[str, str], ...] = (),
        warnings: tuple[str, ...] = (),
    ) -> None:
        """Prepare the run UI and launch an apply run on a worker thread.

        Args:
            edits: The field edits to apply.
            action: What the run is doing, for the report header.
            extra_entries: Report lines the run adds beyond its edit lines
                (CSV row failures).
            extra_summary: Extra summary rows for the report and Results panel.
            warnings: Messages the finished run shows in a dialog (CSV rows
                that could not be planned).
        """
        folder = self.folder_path.get().strip()
        if not folder:
            messagebox.showerror(
                "Tag Editor", "Select a music library directory first."
            )
            return
        if not edits:
            self.overall_status.set(f"{action}: no edits to apply.")
            return

        is_dry_run = self.run_mode.get() == DRY_RUN
        # Changed in 3.4.0: ask before a live apply run rewrites tags.
        if not self._live_write_confirmed(is_live=not is_dry_run):
            return
        files = len({str(edit.path) for edit in edits})
        header: list[str] = [
            "TAG EDITOR REPORT\n",
            f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
            f"Directory: {folder}\n",
            f"Action: {action}\n",
            f"Files selected: {files}\n",
            "=" * 60 + "\n",
        ]

        def _launch() -> None:
            """Snapshot the apply run and start it (Tk thread)."""
            self._run_kind = "apply"
            self._run_mode = DRY_RUN if is_dry_run else LIVE_UPDATE
            self._run_folder = folder
            self._log_path = os.path.join(
                folder, RUN_REPORT_DRY_RUN if is_dry_run else RUN_REPORT_LIVE
            )
            self._pending_extra_entries = extra_entries
            self._pending_extra_summary = extra_summary
            self._pending_warnings = warnings
            # Changed in 3.5.1: a new apply run starts unstopped.
            self.processor.clear_stop()
            clear_stop()
            self._prepare_run(f"Applying: {action}")
            logger.info(
                "start_apply: action=%s files=%d edits=%d dry_run=%s",
                action,
                files,
                len(edits),
                is_dry_run,
            )
            self._start_worker(self._run_apply, (list(edits), is_dry_run, header))

        self._launch_or_queue(_launch)

    @handle_audio_errors(reraise=False, context="tag_editor_app_apply")
    def _run_apply(
        self,
        edits: list[FieldEdit],
        is_dry_run: bool,
        header: list[str],
    ) -> None:
        """Background thread: delegate to :func:`processor.run_apply`.

        Args:
            edits: The field edits to apply.
            is_dry_run: Whether the run may write.
            header: Report header lines for this run.
        """
        run_apply(
            edits,
            is_dry_run=is_dry_run,
            on_progress=self._on_progress,
            on_complete=lambda **kw: self._finish_apply(header=header, **kw),
            on_error=self._on_error,
            processor=self.processor,
        )

    def _finish_apply(
        self,
        header: list[str],
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        results: list[EditResult],
        changed: int,
        written: int,
        **_extra: Any,
    ) -> None:
        """Write the apply run's report, then queue the grid and the Results.

        Runs on the worker thread: the report is written here, and every widget
        write is queued for the Tk poller.

        Args:
            header: Report header lines for this run.
            total: Files in the batch.
            processed: Files handled.
            skipped: Files with nothing to change.
            errors: Files with at least one failed edit.
            duration_secs: Wall-clock run time.
            log_entries: The per-edit report lines.
            results: One edit outcome per requested edit.
            changed: Files whose values changed (or would, in a dry run).  The
                report counts the same files through its per-file results.
            written: Individual tag writes performed.
            **_extra: Any other completion field the processor publishes.
        """
        self.TAGGED_LABEL = APPLY_LABEL
        tagged = processed - skipped - errors
        summary_rows: tuple[tuple[str, str], ...] = (
            ("Tag edits", f"{len(results)} planned, {written} written"),
            *self._pending_extra_summary,
        )
        self._write_run_report_standard(
            header=header,
            log_entries=list(log_entries) + list(self._pending_extra_entries),
            rows=summary_rows,
            total=total,
            tagged=tagged,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
        )
        self._ui_updates.put(("results", results))
        self._ui_updates.put(
            ("complete", total, tagged, skipped, errors, duration_secs, summary_rows)
        )
        if self._pending_warnings:
            self._ui_updates.put(("warnings", self._pending_warnings))

    def _render_finish(
        self,
        total: int,
        tagged: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        rows: tuple[tuple[str, str], ...],
    ) -> None:
        """Render the finished run (must run on the main thread).

        Args:
            total: Files the run visited.
            tagged: Files handled without being skipped or erroring.
            skipped: Files left alone.
            errors: Files that failed.
            duration_secs: Wall-clock run time.
            rows: This run's extra summary rows, as the completion message
                carries them.
        """
        text: str = (
            f"Total: {total} files\n"
            f"{self.TAGGED_LABEL}: {tagged}\n"
            f"Skipped: {skipped}\n"
            f"Errors: {errors}"
        )
        for label, value in rows:
            text += f"\n{label}: {value}"
        self.summary_label.config(text=text)
        self.stop_btn.config(state=tk.DISABLED)
        is_scan = getattr(self, "_run_kind", "apply") == "scan"
        if is_scan:
            # The full scan fills the grid in place: report its final state on
            # the Setup panel and never select another tab (D51).
            loaded = tagged + errors
            if tagged + skipped + errors < total:
                status = f"Reading stopped after {loaded} file(s)."
            else:
                status = f"Loaded {loaded} audio file(s)"
            self._set_grid_status(status)
            self.overall_status.set(status)
        # This window has always labelled a finished apply run by its mode; the
        # shell renders ``completion_text``, so point it at this run's wording
        # first.  A scan shows the Results summary without switching tabs.
        if is_scan:
            self.completion_text = "Run Complete!"
        else:
            self.completion_text = (
                self.DRY_COMPLETE_LABEL
                if self._run_mode == DRY_RUN
                else self.LIVE_COMPLETE_LABEL
            )
        self.render_completion(
            duration_secs=duration_secs,
            output_dir=self._run_folder,
            show_results=not is_scan,
        )
        if self.auto_end:
            self.root.after(2000, self.root.destroy)

    def _refresh_rows(self, results: list[EditResult]) -> None:
        """Update the grid from an apply run's results (main thread).

        Args:
            results: One outcome per edit; failed edits leave the row alone.
        """
        for result in results:
            if result.error is None:
                self._update_row(result)

    def _warn_rows(self, warnings: tuple[str, ...]) -> None:
        """Show the CSV rows this run could not plan (main thread)."""
        messagebox.showwarning("Tag Editor", "\n".join(dict.fromkeys(warnings)))

    # ── Callbacks (queued from a run's thread — no widget writes) ─────────

    def _on_progress(
        self,
        processed: int,
        total: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        """Queue one progress tick for the Tk thread's poller.

        Called from the run's own thread, so it only queues; the tick is
        written by ``_dispatch_ui_message`` (AGENTS.md).

        Args:
            processed: Files finished so far.
            total: Files the run will attempt.
            skipped: Files left alone so far.
            errors: Files that failed so far.
            display_text: The per-file line the processor published.
            **_extra: The other progress fields the processor publishes.
        """
        self._ui_updates.put(
            ("progress", processed, total, skipped, errors, display_text)
        )

    def _on_error(self, message: str) -> None:
        """Queue a fatal run error for the Tk thread's poller.

        The processor publishes this from the run's thread and the shell's
        handler raises a dialog, so it must run on the Tk thread only.

        Args:
            message: The user-facing message the processor published.
        """
        self._ui_updates.put(("error", message))

    def _on_scan_page(
        self, *, rows: list[TagRow], processed: int, total: int, **_extra: Any
    ) -> None:
        """Queue one page of loaded rows for the Tk thread's poller.

        Called from the run's own thread; the page is appended by
        ``_dispatch_ui_message``.

        Args:
            rows: The rows this page carries.
            processed: Files visited so far.
            total: Files the walk will visit.
            **_extra: Any other page field the processor publishes.
        """
        self._ui_updates.put(("page", list(rows), processed, total))

    def _render_quick_finish(
        self, total: int, processed: int, skipped: int, errors: int
    ) -> None:
        """Show the quick read's outcome on the Setup panel (Tk thread)."""
        del errors
        loaded = processed - skipped
        if processed < total:
            status = f"Reading stopped after {loaded} file(s)."
        elif loaded == 0:
            status = "No audio files found in this folder."
        else:
            status = f"Loaded {loaded} audio file(s)"
        self._set_grid_status(status)
        self.overall_status.set(status)
        self.stop_btn.config(state=tk.DISABLED)
        self._end_stop_controls()

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        """Render one queued message on the Tk thread."""
        kind = message[0]
        if kind == "progress":
            _, processed, total, skipped, errors, display_text = message
            self._render_progress_standard(processed, total, display_text)
            self.stats_label.config(
                text=(f"Processed: {processed} | Skipped: {skipped} | Errors: {errors}")
            )
            if getattr(self, "_run_kind", "apply") in ("quick", "scan"):
                self._set_grid_status(f"Reading tags... {processed} of {total} files")
        elif kind == "error":
            _, text = message
            self._run_in_flight = False
            super()._on_error(text)
            self.stop_btn.config(state=tk.DISABLED)
            if getattr(self, "_run_kind", "apply") in ("quick", "scan"):
                self._set_grid_status(GRID_EMPTY_TEXT)
        elif kind == "page":
            _, rows, _processed, _total = message
            self._append_grid_rows(rows)
        elif kind == "grid":
            _, rows = message
            self._fill_grid(rows)
        elif kind == "results":
            _, results = message
            self._refresh_rows(results)
        elif kind == "warnings":
            _, warnings = message
            self._warn_rows(warnings)
        elif kind == "quick_done":
            _, total, processed, skipped, errors = message
            self._run_in_flight = False
            self._render_quick_finish(total, processed, skipped, errors)
        elif kind == "complete":
            _, total, tagged, skipped, errors, duration_secs, rows = message
            self._run_in_flight = False
            self._render_finish(total, tagged, skipped, errors, duration_secs, rows)

    # ── Run serialisation ────────────────────────────────────────────────────

    def _worker_thread_alive(self) -> bool:
        """Return True while the shell's last worker thread is still running."""
        thread = getattr(self, "_run_thread", None)
        if thread is None:
            return False
        try:
            return bool(thread.is_alive())
        except Exception:  # noqa: BLE001 - a stand-in thread has no real state
            return False

    def _request_stop_on_active(self) -> None:
        """Ask the run in flight to stop so a queued run can start next."""
        processor = getattr(self, "processor", None)
        if processor is not None:
            processor.stop()
        request_stop()

    def _start_run_callable(self, start: Callable[[], None]) -> None:
        """Run one launch callable with the in-flight marker set."""
        self._run_in_flight = True
        try:
            start()
        except Exception:
            self._run_in_flight = False
            raise

    def _launch_or_queue(self, start: Callable[[], None]) -> None:
        """Start a run now, or queue it until the run in flight ends.

        The shell's poller owns one queue per worker, so two overlapping
        workers would fight over it.  A click during a run therefore stops the
        run in flight and runs the new request when the poller is done with it.

        Args:
            start: Tk-thread callable that snapshots its context and starts the
                worker.
        """
        if getattr(self, "_run_in_flight", False) or self._worker_thread_alive():
            self._request_stop_on_active()
            self._queued_worker = start
            if not getattr(self, "_queued_wait_scheduled", False):
                self._queued_wait_scheduled = True
                self.root.after(50, self._start_queued_when_idle)
            return
        self._start_run_callable(start)

    def _start_queued_when_idle(self) -> None:
        """Start the queued run once the in-flight run and poller are done."""
        self._queued_wait_scheduled = False
        start = getattr(self, "_queued_worker", None)
        if start is None:
            return
        if getattr(self, "_run_in_flight", False) or self._worker_thread_alive():
            if not getattr(self, "_queued_wait_scheduled", False):
                self._queued_wait_scheduled = True
                self.root.after(50, self._start_queued_when_idle)
            return
        self._queued_worker = None
        self._start_run_callable(start)

    # ── Shared run plumbing ───────────────────────────────────────────────────

    def _prepare_run(self, status_text: str, *, quick: bool = False) -> None:
        """Reset the run UI without moving the user to another tab.

        Args:
            status_text: The status line the run starts with.
            quick: True for a quick read, which leaves the scan button usable
                so the user can ask for a full scan at any time.
        """
        if not quick:
            self.start_btn.config(state="disabled")
        self.stop_btn.config(state=tk.NORMAL)
        # Changed in 3.4.0: the Processing tab's Stop button is active too.
        stop_button = getattr(self, "stop_button", None)
        if stop_button is not None:
            stop_button.config(state=tk.NORMAL, text="Stop")
        # Changed in 3.8.0: runs never select a tab (D51).  Setup, Processing
        # and Results stay clickable at every moment.
        self.file_listbox.delete(0, tk.END)
        self._reset_progress_ui()
        self.overall_status.set(status_text)

    def _reset_progress_ui(self) -> None:
        """Reset the bar and the counters (must be called on the Tk thread)."""
        self.progress["value"] = 0
        self.stats_label.config(text=self.processing_stats_text)

    # ── Grid interaction ──────────────────────────────────────────────────────

    def _on_tree_select(self, _event: object) -> None:
        """Populate the edit form from the single selected row."""
        selection = self.tree.selection()
        if len(selection) != 1 or selection[0] not in self._rows:
            return
        _path, values = self._rows[selection[0]]
        try:
            field = normalize_field(self.field_var.get())
        except AudioSuiteError:
            self.value_var.set("")
            self.clear_var.set(False)
            return
        self.value_var.set(values.get(field) or "")
        self.clear_var.set(False)

    def _update_row(self, result: EditResult) -> None:
        """Refresh one grid row from an edit result.

        Args:
            result: Edit result whose field should be updated in place.
        """
        iid = str(result.path)
        if iid not in self._rows:
            return
        path, values = self._rows[iid]
        values[result.field] = result.new_value
        if result.field in tuple(FIELD_LABELS):
            self.tree.set(
                iid, result.field, self._grid_cell(result.field, result.new_value)
            )
        if any(key.startswith(CUSTOM_FIELD_PREFIX) for key in values):
            self.tree.set(iid, "custom_fields", self._custom_summary(values))
        self._rows[iid] = (path, values)


def main(directory: str | None = None) -> None:
    """Launch the Tag Editor window.

    The driver's handshake is applied by the window itself (as every peer's
    does): ``TagEditorApp`` mirrors the Mode, Auto Start/Auto End and the
    display flags onto the Run Controls strip, locks the panel when the driver
    launched the process, and schedules the load walk only when the driver asked
    for it.  A path passed to this function directly — the module entry — keeps
    its documented immediate-start behaviour.

    Args:
        directory: Optional path to pre-populate the source field and scan
            immediately.  When ``None``, the Master-Driver argv is applied by
            the window instead.
    """
    root = tk.Tk()
    bootstrap_theme()
    apply_argv = directory is None and cli_args.looks_like_driver_argv()
    app = TagEditorApp(root, apply_argv=apply_argv)

    if directory is not None:
        if not os.path.exists(directory):
            logger.error("Launch directory does not exist: %s", directory)
            sys.exit(1)
        if not os.path.isdir(directory):
            logger.error("Launch path is not a directory: %s", directory)
            sys.exit(1)

        app.folder_path.set(directory)
        app.start_processing()

    app.root.mainloop()
