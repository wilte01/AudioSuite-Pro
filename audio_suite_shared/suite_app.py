"""
suite_app.py — The one window shell for the suite's batch-transformer tools.

A batch transformer is a tool with a source folder, an output target, settings
staged in a Setup tab and a run it reports on a Results tab.  Eighteen of them
hand-built the same window around those pieces: a Help bar, a notebook, a
Processing tab with a progress bar, a stats line, a worker grid and a file list,
a Results tab with a completion heading and two buttons, and the three
callbacks the processor drives.  ``SuiteApp`` composes that window once from the
builders that already exist (``ui_common.build_processing_tab`` and
``ui_common.build_results_tab``), so a tool supplies its settings panel and its
run, and nothing about the frame around them.

What the shell owns:

- bootstrap (window geometry, theme, logger) through ``bootstrap_tool_app``;
- the Help button and the notebook;
- the Processing tab (progress, stats, worker grid, file list) and the Results
  tab (completion, summary and time labels, View Log, Open Folder);
- the progress and completion tails, ``_on_error``, and the help/log/folder
  helpers, all obeying the GUI callback contract in ``AGENTS.md``;
- the worker hand-off: the run's queue, its daemon thread and the
  ``event_pump.pump_events`` poller, so a tool supplies only its
  ``_dispatch_ui_message``;
- the run report: one writer for the ``SUMMARY:`` block every tool's View Log
  reads, so a tool supplies its header, its per-file lines and its own rows;
- the run controls a preset-carrying window shares: its
  ``audio_suite_config`` keys, its preset trio, the driver's argv mirror and
  the start every analysis window takes, so the window supplies its parser
  and its run and nothing about the panel around them;
- the Auto End marker a finished run appends to its report before the window
  closes itself.

What a tool supplies:

- ``title``, ``window_key``, ``program_name``, ``guide_name`` and
  ``completion_text`` as class attributes;
- ``slot_vars`` (optional) *before* calling ``super().__init__``: the Processing
  tab renders its worker grid from that list when it is present;
- ``_build_setup_tab(parent)``, the one layout hook.  A tool that needs an extra
  tab overrides ``_tab_specs`` and extends ``tab_labels`` in lockstep;
- ``_dispatch_ui_message(message)``, the rendering of one message the run's
  thread queued.  ``_start_worker`` starts the run and the poller that feeds it.

A tool keeps a payload handler when the payload is its own.  The shell offers
``render_progress`` / ``render_completion`` for the universal widgets and a
tool's handler calls them after doing its own work.  They are helpers rather
than overridable callbacks on purpose: a tool's completion payload is wider
than the universal one, and an override that *requires* those extra fields is
an LSP break (mypy's ``[override]``) — silencing it with ``# type: ignore`` is
what this repository forbids.  ``music_format_converter`` is the worked
example.

Changed in 2.4.3: adds SuiteApp (PLAN_2026-11-03_2.4.3_structure.md, WP-8).
Changed in 4.1.0: a window can set ``SAVE_RUN_SETTINGS_ON_START = False`` to
keep the run-start worker cap from writing preferences back, so every setting
saves on user edit and a CLI or launcher override stays run-only (W3-6).
Changed in 3.8.0: ``render_completion`` takes ``show_results`` (default True),
so a tool can refresh the Results tab after a run without moving the user away
from the tab they are on (the Tag Editor's in-place scan).
Changed in 2.9.0: the progress-tick writes are the shared mixin helper (C1).
Changed in 2.9.0: the shell publishes the Processing tab's panel as
``processing_panel``, so a tool that adds a control of its own beside the
shared ones names that parent instead of reaching through ``progress.master``
(C1 stage 2).
Changed in 2.9.0: ``processing_stats_text`` lets an adopter keep its own stats
wording (Genre Sync counts updated/skipped/errors) instead of the shell's
starting line (C1 stage 2).
Changed in 2.9.0: ``window_size`` and ``apply_ttk_styles`` carry the two
``bootstrap_tool_app`` arguments an adopter set for itself (ASX Playlist
Extractor opens at 700 px and styles its own ttk widgets), so joining the shell
does not resize or restyle its window (C1 stage 2).
Changed in 2.9.0: the shell keeps the Help bar's frame as ``help_frame``, so a
test that builds a real window can destroy the two widgets ``_build_ui`` puts on
the root (the bar and the notebook) and leave the shared root empty.
Changed in 2.9.0: ``result_extra_labels`` lets an adopter keep a label of its
own on the Results tab (the fingerprinter's ISRC submission line), built by the
shared builder and published on the instance under its name (C1 stage 2).
Changed in 2.9.0: the shell owns the worker hand-off.  ``_start_worker`` builds
the run's queue and starts its daemon thread, and ``_poll_ui_updates`` drains it
through ``event_pump.pump_events``; a tool supplies only
``_dispatch_ui_message``.  The four queue-driven adopters had written that
wrapper four times, byte for byte (C1 stage 2, D31).
Changed in 2.9.0: the shell owns the run report.  ``_write_run_report_standard``
writes the header, the per-file lines and the ``SUMMARY:`` footer into
``_log_path``; a tool supplies its own rows, and a failed write is logged rather
than raised off the worker thread.  Three adopters had carried the same block
(C1 stage 2, D32).
Changed in 2.9.0: the writer creates the report's folder when it is missing,
so a tool that writes into a fresh output directory still finishes with a report
View Log can open rather than a logged failure (D33).
Changed in 2.9.0: the report's ``SUMMARY:`` footer is
``run_report.summary_lines``, shared with the analysis scaffold instead
of built in each writer (D35).
Changed in 2.9.0: ``audition_row`` gives the shared Results tab the
before/after audition row and binds ``AuditionMixin``, so an in-place repair
tool's last capability is the shell's instead of a base class of its own
(C1 stage 2, D34).
Changed in 2.9.0: ``SKIPPED_LABEL`` names the report's skipped count, so a
tool whose skips mean something specific (Key Detector's already-tagged
files) keeps its own word instead of the shell's fallback (C1 stage 3).
Changed in 2.9.0: the shell owns the run controls a preset-carrying window
needs - ``_setting_key``, ``_collect_settings``/``_apply_preset``, the preset
trio, ``_mirror_cli_args`` and ``start_processing`` - so Key Detector and
Mood Analyzer stop carrying them twice, byte for byte, and the fourteen
other preset-carrying windows can drop their copies onto the same methods
without changing a literal (D56).
Changed in 2.9.0: ``close_for_auto_end`` gives the Auto End marker and its
close delay one home; the pair had become the marker's sixth and seventh
copies (D56).
Changed in 2.9.0: ``PRESET_ALIASES`` and ``PRESET_KEY_PREFIX`` let one preset
trio serve every preset-carrying window: a window whose saved key is not its
variable's name maps the two, and a window whose presets still live under the
older ``<prefix>_preset_<name>`` keys keeps reading them, so no adoption
renames a preset a user already saved (D58).
Changed in 2.9.0: ``auto_end_requested`` is the one Auto End condition and
``close_for_auto_end`` the one marker plus close; ``status`` lets a window
whose run is read from its status line show the same sentence (D60).
Changed in 2.9.0: ``auto_end_sentence`` states the closing time too, so the
one window whose line gives it (2 s, or 3 s after a failure) says the
shell's sentence, and a run that wrote no report is marked nowhere (D61).

Changed in 3.0.0: the shell owns a window's one-run-per-folder claim.
``claim_folder_run`` takes the same folder lock the CLI commands take, and
``releases_folder_run`` gives it back when the worker ends, so a window run
and a CLI run - or two windows - can no longer rewrite one album's tags at
the same moment (2026-11-29).  The claim is taken on the Tk thread, before
the run starts, so a refused run shows its dialog there rather than across
threads.

Changed in 3.0.0: a run that never got a worker gives its claim back.  A
window that claimed the album and then failed to start its thread left the
folder claimed for the life of the process, refusing its own next run and
every other surface; ``release_folder_run`` is called when ``_start_run`` or
the spawn raises, and the in-process sharing rule that papered over the leak
is gone - one process never holds one folder twice.

Changed in 3.0.0: a window the Master Driver launched closes when it refuses a
folder another run holds, exiting ``run_lock.REFUSED_EXIT_CODE``.  The driver
waits for its step's process, so a window left idle behind a dialog stalled the
whole batch; that exit status is also what reports the step as refused rather
than completed.
"""
# Changed in 3.3.1: run_summary and the report path on the Results tab.
# Changed in 3.5.1: the Setup tab opens Guide (Overview) instead of the run
# summary, Quick Help is a compact section index (Phase 1 of
# PLAN_2026-12-16_ui_explanations_to_guides.md), and the follow-up uses the
# shared ui_common Quick Help window so CD Ripper shows the same index.

from __future__ import annotations

import functools
import logging
import os
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from queue import SimpleQueue
from tkinter import filedialog, messagebox, ttk
from typing import Any, ClassVar, TypeVar, cast

from . import styles, suite_config
from .app_bootstrap import bootstrap_tool_app
from .batch_undo import list_recent_batches, revert_batch_by_id
from .event_pump import pump_events
from .exceptions import map_to_audio_error
from .guide_links import overview_target_key
from .run_lock import REFUSED_EXIT_CODE, FolderRunLock, describe_holder
from .run_report import summary_lines
from .run_stop import clear_stop, request_stop
from .ui_audition import AuditionMixin
from .ui_common import (
    GuideLink,
    build_processing_tab,
    build_results_tab,
    cap_typed_workers,
    open_quick_help,
)
from .ui_helpers import UIHelperMixin
from .ui_presets import (
    delete_tool_preset,
    load_preset_names,
    load_tool_preset,
    save_tool_preset,
)

logger = logging.getLogger(f"audio_suite.{__name__}")

#: How long a finished window stays readable before Auto End closes it.
AUTO_END_CLOSE_MS = 2000


def auto_end_sentence(delay_ms: int = AUTO_END_CLOSE_MS) -> str:
    """Return the one Auto End sentence, for a window closing in *delay_ms*.

    The report marker brackets it, the status line shows it, and the one
    window whose log states the closing time says it too, so a window cannot
    promise a time the shell does not wait.
    """
    return f"Auto End enabled - closing in {delay_ms // 1000} seconds..."


#: Emits one tab's widgets into the frame the shell created for it.
TabBuilder = Callable[[tk.Frame], Any]


def _find_heading(parent: tk.Misc, title: str) -> tk.Label | None:
    """Return the label in *parent* that shows *title*, depth first.

    A tool draws its Setup heading itself, sometimes inside a panel rather than
    directly on the tab, so the first label carrying the window title is the
    one the run sentence belongs under.

    Args:
        parent: The built tab to search.
        title: The window title the heading shows.

    Returns:
        The heading label, or ``None`` when the tab shows no such label.
    """
    if not title:
        return None
    try:
        children = parent.winfo_children()
    except tk.TclError:
        return None
    for child in children:
        if isinstance(child, tk.Label):
            try:
                if str(child.cget("text")) == title:
                    return child
            except tk.TclError:
                continue
        found = _find_heading(child, title)
        if found is not None:
            return found
    return None


_F = TypeVar("_F", bound=Callable[..., Any])


def releases_folder_run(func: _F) -> _F:
    """Release the folder a window's run claimed, however the worker ends.

    Apply it directly above the worker method, under ``handle_audio_errors``::

        @handle_audio_errors(reraise=False, context="bpm_analyzer_app_run")
        @releases_folder_run
        def _run_analysis(self, ...) -> None:
            ...

    The claim itself is taken by :meth:`SuiteApp.claim_folder_run` on the Tk
    thread, because a refused run has to show its dialog there; the release
    happens on whichever thread ended the worker, which is why it is a
    ``finally`` rather than a second call at the end of the run.  A worker
    with no claim - a direct call in a test - releases nothing.  The release
    itself is :meth:`SuiteApp.release_folder_run`, which the shell also calls
    when the run never got a worker.

    Args:
        func: The window's worker method.

    Returns:
        The wrapped worker, which releases the claim when it returns or raises.
    """

    @functools.wraps(func)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return func(self, *args, **kwargs)
        finally:
            self.release_folder_run()

    return cast(_F, wrapper)


class SuiteApp(UIHelperMixin, AuditionMixin):
    """One window shell for a batch-transformer tool.

    Subclasses set the identity attributes, finish any state a tab reads (Tk
    variables, worker slots) and then call ``super().__init__(root)``, which
    bootstraps the window and builds the notebook.  See the module docstring
    for the split of responsibilities.

    Attributes:
        title: Window title, and the heading the Setup tab shows.
        window_key: ``platform_utils.setup_window`` key for saved geometry.
        program_name: Program name for this tool's ``logs/<program>.log``.
        guide_name: Help-guide filename the Help button opens.
        completion_text: Heading the Results tab shows when a run finishes.
        tab_labels: Notebook labels in order; ``_tab_specs`` supplies a builder
            for each one.
        notebook: The tool's notebook (set by the shell).
        setup_frame / processing_frame / results_frame: The shell-built tab
            frames, in notebook order.
        progress, stats_label, file_listbox, overall_status: Processing-tab
            widgets.
        processing_panel: The frame those Processing-tab widgets are packed
            into; a tool that adds a control of its own beside them (Album Art
            Sync's Cancel button) packs it here.
        processing_stats_text: The stats line's starting text; a tool whose
            counters differ from the default names its own.
        completion_label, summary_label, time_label: Results-tab widgets.
        start_btn: The tool's start button, once its Setup tab has built it.
        controls_panel: The Setup tab's run-controls strip, when the tool
            embeds one.
        result_extra_labels: Extra Results-tab labels the tool drives; the
            shell builds each one and publishes it on the instance under its
            name.
        audition_row: Whether the shared Results tab carries the before/after
            audition row; the shell binds the shared mixin when it does.
    """

    #: Window title, and the heading the Setup tab shows.  Shown once.
    title: str = ""
    #: ``platform_utils.setup_window`` key for saved geometry/position.
    window_key: str = ""
    #: Program name for this tool's ``logs/<program>.log``.
    program_name: str = ""
    #: Help-guide filename the Help button opens.
    guide_name: str = ""
    #: Completion heading the Results tab shows.
    completion_text: str = "Complete!"
    #: Whether a live run asks "Write these changes?" before it starts.  A
    #: driver launch never asks: the batch is already unattended.
    CONFIRM_LIVE_WRITE: ClassVar[bool] = True
    #: Where this suite keeps the report folder choice, so every shell tool
    #: reads one setting.
    REPORT_FOLDER_KEY: ClassVar[str] = "report_folder"
    #: Notebook labels, in order.  ``_tab_specs`` supplies one builder each.
    tab_labels: tuple[str, ...] = (" 1. Setup ", " 2. Processing ", " 3. Results ")
    #: The Processing tab's starting stats line, until the run reports its own.
    processing_stats_text: str = "Processed: 0 | Skipped: 0 | Errors: 0"
    #: Default window size, until a saved geometry from ``window_key`` wins.
    window_size: tuple[int, int] = (850, 950)
    #: Whether ``bootstrap_tool_app`` applies the suite's ttk styles.  An
    #: adopter that styles its own ttk widgets sets this ``False``.
    apply_ttk_styles: bool = True
    #: Extra Results-tab labels this tool drives, below the summary line.
    result_extra_labels: tuple[str, ...] = ()
    #: Whether the shared Results tab carries the before/after audition row.
    #: An in-place tool sets it, so Play Original has the snapshot the mixin
    #: captured before the run and Play Result the file it rewrote.
    audition_row: bool = False
    #: The run report's label for its handled count.  A tool whose runs count
    #: something else (``Files read``, ``Files scanned``) names its own.
    TAGGED_LABEL: str = "Tagged"
    #: The run report's label for its skipped count.  A tool whose skips mean
    #: something specific (Key Detector's already-tagged files) names its own.
    SKIPPED_LABEL: str = "Skipped"
    #: Prefix of this tool's ``audio_suite_config.json`` keys and of its
    #: report file names (``key_parallel_mode``, ``key_dry_run_log.txt``).
    SETTINGS_PREFIX: ClassVar[str] = ""
    #: The status line a run shows while it works.
    STARTING_STATUS: ClassVar[str] = "Processing..."
    #: The settings a preset carries, by the name of the Tk variable holding
    #: each one.  A tool with other settings overrides ``_collect_settings``
    #: and ``_apply_preset``, which one loop over this tuple implements.
    PRESET_FIELDS: ClassVar[tuple[str, ...]] = (
        "folder_path",
        "run_mode",
        "analysis_duration",
        "parallel_mode",
        "max_workers",
    )
    #: The older per-tool preset store's prefix (``bpm`` → ``bpm_preset_<name>``).
    #: Empty means this window's presets live in the shared ``presets`` block.
    PRESET_KEY_PREFIX: ClassVar[str] = ""
    #: Stored preset key -> Tk variable name, for a window whose saved key is
    #: not the variable's own name (``{"execution_mode": "run_mode"}``).
    PRESET_ALIASES: ClassVar[dict[str, str]] = {}
    #: Set from argv by a window that arms its Setup controls for a driver
    #: launch; the default keeps an ``object.__new__`` test shell on the
    #: interactive (modal-warning) path.
    _launched_from_driver: bool = False
    #: The Setup tab's run controls, set in the tool's ``__init__``.
    folder_path: tk.StringVar
    run_mode: tk.StringVar
    analysis_duration: tk.IntVar
    parallel_mode: tk.BooleanVar
    max_workers: tk.IntVar
    auto_start_var: tk.BooleanVar
    auto_end_var: tk.BooleanVar
    clear_logs_var: tk.BooleanVar
    parallel_var: tk.BooleanVar
    #: The driver's Auto End flag, mirrored from argv by ``_mirror_cli_args``.
    auto_end: bool = False
    #: The tool's start button, published by its Setup builder.
    start_btn: tk.Button
    #: The Setup tab's preset-combo refresher, published by that builder.
    _refresh_preset_list: Callable[[list[str]], None] | None = None

    #: Messages the run's thread queues for the Tk poller; built per run by
    #: ``_start_worker``.
    _ui_updates: SimpleQueue[tuple[Any, ...]]
    #: The run's thread; the poller stops when it ends.
    _run_thread: threading.Thread | None = None
    #: The folder this window's run claimed, cleared by
    #: ``releases_folder_run`` when its worker ends.
    _folder_run_lock: FolderRunLock | None = None
    #: The command this window records in the folder run lock.  A window whose
    #: run rewrites tags in place sets it, and the shell's ``start_processing``
    #: then claims the folder for the run; a window that writes new files
    #: (converters, splitters, the refiner's output folder) sets nothing.
    FOLDER_RUN_COMMAND: ClassVar[str] = ""

    def __init__(self, root: tk.Tk) -> None:
        """Bootstrap the window and build the shell's notebook.

        Args:
            root: The Tk root the launcher created.
        """
        self.root = root
        #: Set while the user asked this run to stop, so the close question
        #: can wait for the run to end before the window goes.
        self._close_when_idle = False
        #: The undo batch this run created, once a run finds one.
        self._undo_batch_id: str | None = None
        #: Batch ids that existed before the run, so the run's own batch is the
        #: one that is new after it.
        self._undo_ids_before: set[str] = set()
        width, height = self.window_size
        self.error_logger, _style = bootstrap_tool_app(
            root,
            self.title,
            self.window_key,
            self.program_name,
            width=width,
            height=height,
            apply_ttk_styles=self.apply_ttk_styles,
        )
        self._log_path: str = ""
        self._out_dir: str = ""
        self._build_ui()
        # A run in progress asks before the window goes; the handler runs on
        # the Tk thread, where a question belongs (2026-12-10, phase 2).
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_requested)

    # ── Construction ──────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """Build the Help header, the notebook and every declared tab."""
        self.help_frame = tk.Frame(self.root, bg=styles.BG_LIGHT)
        self.help_frame.pack(fill="x", padx=10, pady=(10, 0))
        tk.Button(
            self.help_frame,
            text="Quick Help",
            font=styles.FONT_BODY,
            padx=10,
            pady=3,
            command=self._quick_help,
        ).pack(side=tk.RIGHT, padx=(0, 6))
        tk.Button(
            self.help_frame,
            text="Help",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BODY,
            padx=15,
            pady=3,
            command=self._open_help,
        ).pack(side=tk.RIGHT)
        # Changed in 3.4.0: the glossary is one click away in every shell
        # window, beside Help, so the guides' pointer sentence has a target.
        tk.Button(
            self.help_frame,
            text="Glossary",
            font=styles.FONT_BODY,
            padx=10,
            pady=3,
            command=self._open_glossary_standard,
        ).pack(side=tk.RIGHT, padx=(6, 0))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(expand=True, fill="both", padx=10, pady=10)

        frames: list[tk.Frame] = []
        for index, (label, builder) in enumerate(self._tab_specs()):
            frame = tk.Frame(self.notebook, bg=styles.BG_LIGHT)
            self.notebook.add(frame, text=label)
            builder(frame)
            if index == 0:
                # After the tab is built, so the sentence can sit under the
                # heading wherever the tool drew it.
                self._setup_summary(frame)
            frames.append(frame)

        self.setup_frame = frames[0]
        self.processing_frame = frames[1]
        self.results_frame = frames[2]

    def _tab_specs(self) -> tuple[tuple[str, TabBuilder], ...]:
        """The tabs the shell builds, in notebook order.

        A tool with an extra tab overrides this and extends ``tab_labels`` in
        lockstep; the three entries here are the ones every batch transformer
        shares, and the last two are built by the shell.

        Returns:
            ``(label, builder)`` pairs, one per notebook tab.
        """
        return (
            (self.tab_labels[0], self._build_setup_tab),
            (self.tab_labels[1], self._build_processing_tab),
            (self.tab_labels[2], self._build_results_tab),
        )

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the tool's own settings controls into *parent*.

        Args:
            parent: The Setup tab frame the shell created.

        Raises:
            NotImplementedError: Always, in the base class: the settings panel
                is the one piece the shell cannot supply.
        """
        raise NotImplementedError(
            f"{type(self).__name__} must implement _build_setup_tab(parent)"
        )

    def _setup_summary(self, parent: tk.Misc) -> None:
        """Show one Guide link to Overview under the Setup tab's heading.

        The shell calls this once after the tool has built its Setup tab.  The
        heading is the label whose text is :attr:`title`; the link is packed
        after it, in that label's own container and colour, so a tab that draws
        its heading inside a panel keeps the link with it.  A window without a
        registered guide adds nothing.

        Args:
            parent: The built Setup tab frame.
        """
        target_key = overview_target_key(self.guide_name)
        if target_key is None:
            return
        heading = _find_heading(parent, self.title)
        container = heading.master if heading is not None else parent
        background = styles.BG_LIGHT
        if heading is not None:
            try:
                background = str(heading.cget("bg"))
            except tk.TclError:
                background = styles.BG_LIGHT
        link = GuideLink(
            container,
            target_key,
            bg=background,
            font=styles.FONT_CAPTION,
        )
        if heading is not None:
            link.pack(anchor="w", padx=4, pady=(0, 8), after=heading)
        else:
            link.pack(anchor="w", padx=4, pady=(0, 8))

    def _build_processing_tab(self, parent: tk.Frame) -> None:
        """Build the shared Processing tab, including the worker grid."""
        slot_vars: list[tk.StringVar] | None = getattr(self, "slot_vars", None)
        widgets = build_processing_tab(
            parent, slot_vars, stats_text=self.processing_stats_text
        )
        self.processing_panel: tk.Frame = widgets["panel"]
        self.overall_status: tk.StringVar = widgets["overall_status"]
        self.progress: ttk.Progressbar = widgets["progress"]
        self.stats_label: tk.Label = widgets["stats_label"]
        self.file_listbox: tk.Listbox = widgets["file_listbox"]
        # Stop ends the run after the file it is working on: that file keeps
        # its result and the report is still written (2026-12-10, phase 2).
        self.stop_button = tk.Button(
            self.processing_panel,
            text="Stop",
            command=self.request_stop,
            font=styles.FONT_BUTTON,
            state=tk.DISABLED,
        )
        self.stop_button.pack(fill="x", pady=(4, 0))

    def _build_results_tab(self, parent: tk.Frame) -> None:
        """Build the shared Results tab and wire its buttons."""
        widgets = build_results_tab(
            parent,
            self.completion_text,
            on_open_log=self._open_log,
            on_open_folder=self._open_folder,
            extra_labels=list(self.result_extra_labels) or None,
            on_play_original=self._play_original if self.audition_row else None,
            on_play_result=self._play_result if self.audition_row else None,
            on_undo=self._undo_last_run,
            on_report_folder=self._choose_report_folder,
        )
        self.completion_label: tk.Label = widgets["completion_label"]
        self.summary_label: tk.Label = widgets["summary_label"]
        self.time_label: tk.Label = widgets["time_label"]
        self.report_label: tk.Label = widgets["report_label"]
        self.undo_button: tk.Button | None = widgets["undo_button"]
        self.report_folder_button: tk.Button | None = widgets["report_folder_button"]
        for name in self.result_extra_labels:
            setattr(self, name, widgets[name])
        if self.audition_row:
            self.setup_audition(widgets)

    # ── Shared helpers ────────────────────────────────────────────────────────

    def _open_help(self) -> None:
        """Open the guide named by ``guide_name``."""
        self._open_help_standard(self.guide_name)

    def _open_log(self) -> None:
        """Open this tool's processing log."""
        self._open_log_standard()

    def _open_folder(self) -> None:
        """Open the folder the last run wrote to."""
        self._open_folder_standard()

    # ── Run controls ──────────────────────────────────────────────────────────

    def _setting_key(self, name: str) -> str:
        """Return this tool's ``audio_suite_config.json`` key for *name*.

        Args:
            name: The setting's bare name (``parallel_mode``).

        Returns:
            ``<SETTINGS_PREFIX>_<name>``.
        """
        return f"{self.SETTINGS_PREFIX}_{name}"

    def _collect_settings(self) -> dict[str, Any]:
        """Snapshot the settings a preset carries.

        Returns:
            One entry per :attr:`PRESET_FIELDS` field, read from its Tk
            variable and keyed by :meth:`_preset_key`.
        """
        return {
            self._preset_key(name): getattr(self, name).get()
            for name in self.PRESET_FIELDS
        }

    def _apply_preset(self, settings: dict[str, Any]) -> None:
        """Restore the settings a preset carries.

        A name the preset does not carry keeps its current value, so an older
        preset still applies to a window that has gained a setting.

        Args:
            settings: The preset's stored mapping.
        """
        for name in self.PRESET_FIELDS:
            key = self._preset_key(name)
            if key in settings:
                getattr(self, name).set(settings[key])

    def _preset_tool_id(self) -> str:
        """Return the key this tool's presets live under.

        Adopters disagree on the shape of ``TOOL_ID`` - a class attribute
        for most, an assignment in ``__init__`` for the four grid tools -
        so the shell reads it by name rather than declaring a type over
        both.
        """
        tool_id: str = getattr(self, "TOOL_ID")
        return tool_id

    def _preset_key(self, name: str) -> str:
        """Return the stored key the *name* field is saved under.

        Args:
            name: The Tk variable's attribute name.

        Returns:
            The key :attr:`PRESET_ALIASES` maps it to, or *name* itself.
        """
        for key, attribute in self.PRESET_ALIASES.items():
            if attribute == name:
                return key
        return name

    def _read_preset(self, name: str) -> dict[str, Any] | None:
        """Return the named preset's settings, or None when it is absent.

        Args:
            name: The preset's name as the user saved it.
        """
        if self.PRESET_KEY_PREFIX:
            return load_tool_preset(self.PRESET_KEY_PREFIX, name)
        return suite_config.load_preset(self._preset_tool_id(), name)

    def _write_preset(self, name: str, settings: dict[str, Any]) -> None:
        """Store *settings* under *name* in this window's preset store."""
        if self.PRESET_KEY_PREFIX:
            save_tool_preset(self.PRESET_KEY_PREFIX, name, settings)
        else:
            suite_config.save_preset(self._preset_tool_id(), name, settings)

    def _drop_preset(self, name: str) -> None:
        """Delete the named preset from this window's preset store."""
        if self.PRESET_KEY_PREFIX:
            delete_tool_preset(self.PRESET_KEY_PREFIX, name)
        else:
            suite_config.delete_preset(self._preset_tool_id(), name)

    def _preset_names(self) -> list[str]:
        """Return the names this window's preset store holds."""
        if self.PRESET_KEY_PREFIX:
            return load_preset_names(f"{self.PRESET_KEY_PREFIX}_presets_list")
        return suite_config.list_presets(self._preset_tool_id())

    def use_preset(self, name: str) -> None:
        """Apply the named preset to the Setup tab.

        A missing preset is a no-op in both stores; one the store returns
        whole is applied, so the older per-tool store keeps filling its own
        defaults for a key an old preset does not carry.
        """
        settings = self._read_preset(name)
        if settings is not None:
            self._apply_preset(settings)

    def store_preset(self, name: str) -> None:
        """Store the Setup tab's current settings under *name*."""
        self._write_preset(name, self._collect_settings())
        self._refresh_preset_names()

    def remove_preset(self, name: str) -> None:
        """Delete the named preset and refresh the combo."""
        self._drop_preset(name)
        self._refresh_preset_names()

    def _refresh_preset_names(self) -> None:
        """Re-read this window's preset names into its Setup-tab combo."""
        if self._refresh_preset_list is not None:
            self._refresh_preset_list(self._preset_names())

    def _mirror_cli_args(self, parsed: Any) -> None:
        """Mirror the Master Driver's handshake onto the Setup tab.

        A standalone launch passes no folder, and then nothing is touched: the
        window keeps the settings its own ``__init__`` restored.

        Args:
            parsed: The tool's parsed argv.
        """
        if not parsed.folder_path:
            return

        self.folder_path.set(parsed.folder_path)
        self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)
        self.analysis_duration.set(parsed.analysis_duration)
        self.parallel_mode.set(parsed.parallel_mode)
        self.max_workers.set(parsed.max_workers)
        self.auto_end = parsed.auto_end

        if parsed.auto_start:
            self.root.after(1500, self.start_processing)

    def start_processing(self) -> None:
        """Validate the inputs, snapshot the run's settings and start the run.

        The settings the run reads are snapshotted here, on the Tk thread, so
        the worker and the completion read no widget and no Tk variable
        (``AGENTS.md``, GUI callback contract).  A window whose run needs more
        settings overrides this and keeps :meth:`_start_run` as its entry
        point.
        """
        folder = self.folder_path.get()
        if not folder:
            messagebox.showwarning("Warning", "Please select a music directory first.")
            return
        if not os.path.isdir(folder):
            messagebox.showerror("Error", "Selected path is not a valid directory.")
            return

        # Changed in 3.4.0: a window may validate its own fields before asking.
        if not self._validate_extra_start_inputs():
            return

        if not self._live_write_confirmed():
            return

        # A new run starts unstoppped, and its own undo batch is the one that
        # did not exist before it started (phase 2).
        clear_stop()
        self._undo_batch_id = None
        self._record_undo_baseline()

        # A typed worker count can exceed the fixed slot grid; cap it on the
        # main thread (with a visible warning) before anything is persisted,
        # so the saved setting matches the run that actually happens (D66).
        # Changed in 4.1.0: a window that saves each setting on user edit
        # opts out of the run-start bulk save, so CLI overrides stay run-only
        # (W3-6).
        persist_run_settings = bool(getattr(self, "SAVE_RUN_SETTINGS_ON_START", True))
        workers = cap_typed_workers(
            self.max_workers,
            getattr(self, "slot_vars", None),
            unattended=self._launched_from_driver,
            write_back=persist_run_settings,
        )
        if persist_run_settings:
            suite_config.save_value(
                self._setting_key("parallel_mode"), self.parallel_mode.get()
            )
            suite_config.save_value(self._setting_key("max_workers"), workers)

        self._dir_path = folder
        self._is_dry_run = self.run_mode.get() == "Dry Run"
        self._analysis_seconds = self.analysis_duration.get()
        self._parallel = self.parallel_mode.get()
        self._workers = workers

        # The run rewrites this folder in place, so it contends for the folder
        # with every other writing surface - a CLI run, a Master Driver step,
        # another window.  Claimed here, on the Tk thread, after validation:
        # a refusal is a dialog and an idle window, never a half-started run.
        if self.FOLDER_RUN_COMMAND and not self.claim_folder_run(
            self._dir_path, self.FOLDER_RUN_COMMAND
        ):
            return

        self.start_btn.config(state="disabled")
        if getattr(self, "stop_button", None) is not None:
            self.stop_button.config(state=tk.NORMAL)
        self.file_listbox.delete(0, tk.END)
        self.progress["value"] = 0
        self.notebook.select(self.processing_frame)
        self.overall_status.set(self.STARTING_STATUS)

        try:
            self._start_run()
        except Exception:
            # No worker exists to give the folder back, so the shell does: a
            # claim left behind refuses this window's own next attempt and
            # every other process for the life of the window (2026-11-29).
            self._release_unstarted_claim()
            raise

    def _validate_extra_start_inputs(self) -> bool:
        """Validate a window's own settings before the run starts.

        Returns:
            ``True`` when the window's settings are valid.  A window that
            returns ``False`` has already shown why.
        """
        return True

    def _start_run(self) -> None:
        """Start the run ``start_processing`` snapshot, on the shell's thread.

        Raises:
            NotImplementedError: Always, in the base class: the run is the
                tool's own.
        """
        raise NotImplementedError(f"{type(self).__name__} must implement _start_run()")

    # ── One run per folder ────────────────────────────────────────────────────

    def claim_folder_run(self, folder: str, command: str = "") -> bool:
        """Take the one-run-per-folder lock for the run about to start.

        Call this on the Tk thread, after the run's inputs are validated and
        immediately before its worker starts, and decorate that worker with
        :func:`releases_folder_run`.  The claim is what stops a window's batch
        and a CLI run - or two windows - from rewriting one album's tags at
        the same moment: the lock is the folder's, so every writing surface
        contends for it (``audio_suite_shared.run_lock``).

        Args:
            folder: The folder this run will rewrite.
            command: The run's name, recorded so a refused caller can report
                who holds the folder.  Defaults to the window's
                ``FOLDER_RUN_COMMAND``.

        Returns:
            ``True`` when this run owns the folder and may start; ``False``
            when another run holds it, in which case the refusal has already
            been shown and this run must do nothing.
        """
        lock = FolderRunLock(folder, command=command or self.FOLDER_RUN_COMMAND)
        if not lock.acquire():
            self._refuse_folder_run(folder, describe_holder(folder))
            return False
        self._folder_run_lock = lock
        return True

    def release_folder_run(self) -> None:
        """Give back the folder this window's run claimed.

        Called by :func:`releases_folder_run` when the worker ends - on
        whichever thread that is - and by the shell when the run never got a
        worker: a thread that never started would otherwise leave the album
        claimed for the life of the window, refusing this window's own next
        attempt and every other process for as long as that process lives.
        Idempotent, so a finished run, a failed spawn and a test that calls it
        twice all leave the folder free once.
        """
        lock = self._folder_run_lock
        if lock is None:
            return
        self._folder_run_lock = None
        lock.release()

    def _release_unstarted_claim(self) -> None:
        """Release the claim when no worker is running to give it back.

        The worker's :func:`releases_folder_run` owns the release once its
        thread is alive; a ``_start_run`` that raised before spawning one, or
        a spawn that raised, leaves nobody to do it.  A live thread keeps the
        claim: releasing it there would unguard a run that is still writing.
        """
        thread = getattr(self, "_run_thread", None)
        if thread is not None and thread.is_alive():
            return
        self.release_folder_run()

    def _refuse_folder_run(self, folder: str, holder: str) -> None:
        """Tell the user another run has the folder, and leave the window idle.

        Called from ``start_processing`` on the Tk thread, so the dialog and
        the button write are same-thread calls - never the off-thread widget
        access the callback contract forbids.

        A window the Master Driver launched closes instead of waiting for a
        click: the driver blocks until the step's process has ended, so an idle
        window - or a dialog left open - would stall the whole batch.  It exits
        with ``run_lock.REFUSED_EXIT_CODE``, which is how the driver reports
        that step as refused rather than completed
        (``master_driver.batch_orchestrator``).

        Args:
            folder: The folder this window wanted.
            holder: Who holds it, from ``run_lock.describe_holder``; empty when
                the holder's record could not be read.
        """
        detail = f": {holder}" if holder else ""
        logger.warning(
            "Another audiosuite run is already processing %s%s; this run did nothing",
            folder,
            detail,
        )
        if self._launched_from_driver:
            self.root.destroy()
            raise SystemExit(REFUSED_EXIT_CODE)
        messagebox.showerror(
            "Folder Already In Use",
            "Another audiosuite run is already processing this folder"
            f"{detail}.\n\nThis run did nothing. Wait for it to finish, or stop "
            "it, and start this run again.",
        )
        start_btn = getattr(self, "start_btn", None)
        if start_btn is not None:
            start_btn.config(state="normal")
        status = getattr(self, "overall_status", None)
        if status is not None:
            status.set("Folder already in use - nothing was changed.")

    # ── Stop, close, undo and the report folder (phase 2) ────────────────────

    def request_stop(self) -> None:
        """Ask the run to stop after the file it is working on.

        The file already being written finishes and keeps its result; the
        files not started are skipped and the report is still written.
        """
        request_stop()
        status = getattr(self, "overall_status", None)
        if status is not None:
            status.set("Stopping after the current file...")
        button = getattr(self, "stop_button", None)
        if button is not None:
            button.config(state=tk.DISABLED, text="Stopping...")

    def _end_stop_controls(self) -> None:
        """Put the Stop button back for the next run."""
        button = getattr(self, "stop_button", None)
        if button is not None:
            button.config(state=tk.DISABLED, text="Stop")

    def _on_close_requested(self) -> None:
        """Close the window, asking first while a run is in progress.

        A run's thread is a daemon: the old handler destroyed the window and
        the work with it, leaving no report.  Now the user can stop the run
        and the window closes when that stop has finished.
        """
        thread = getattr(self, "_run_thread", None)
        if thread is not None and thread.is_alive():
            if not messagebox.askyesno(
                "Run In Progress",
                "A run is in progress.\n\nStop after the current file and close "
                "when the run ends?",
            ):
                return
            self._close_when_idle = True
            self.request_stop()
            return
        self._close_window()

    def _close_window(self) -> None:
        """Save the window's place and destroy it, as its own handler does."""
        closer = getattr(self.root, "audiosuite_close", None)
        if callable(closer):
            closer()
            return
        try:
            self.root.destroy()
        except tk.TclError:
            logger.debug("Window already destroyed", exc_info=True)

    def _live_write_confirmed(self, *, is_live: bool | None = None) -> bool:
        """Ask before a live run writes into the folder.

        Only a visible, interactive window asks: a driver launch is unattended
        and a hidden window is not a user's decision.  Dry Run never asks.

        Args:
            is_live: Whether this run writes.  Windows whose mode lives in
                another variable pass it here; ``None`` reads ``run_mode``.

        Changed in 3.4.0: every writing window calls this, and a window with
        its own mode variable passes the resolved live/dry flag.
        """
        if not self.CONFIRM_LIVE_WRITE or self._launched_from_driver:
            return True
        if is_live is None:
            try:
                is_live = self.run_mode.get() == "Live Update"
            except (AttributeError, tk.TclError):
                return True
        if not is_live:
            return True
        if not self._window_is_viewable():
            return True
        return bool(
            messagebox.askyesno(
                "Write Changes?",
                "Live Update writes into the files in this folder.\n\nStart the run?",
            )
        )

    def _window_is_viewable(self) -> bool:
        """Whether this window is real and on screen, so a question is seen.

        A stand-in root (a test double, or no window at all) cannot show a
        dialog, and asking one would block the run forever.
        """
        root = getattr(self, "root", None)
        if root is None:
            return False
        try:
            if not isinstance(root, (tk.Tk, tk.Toplevel)):
                return False
        except TypeError:
            # A test that replaced ``tk.Tk`` with a factory is not a window.
            return False
        try:
            return bool(root.winfo_viewable())
        except tk.TclError:
            return False

    def _record_undo_baseline(self) -> None:
        """Remember the undo batches that existed before this run."""
        try:
            self._undo_ids_before = {info.batch_id for info in list_recent_batches(50)}
        except Exception:  # noqa: BLE001 - a broken undo log is not a run failure
            logger.debug("Could not read the undo log", exc_info=True)
            self._undo_ids_before = set()

    def _find_run_undo_batch(self) -> None:
        """Enable Undo This Run when the run left a new undo batch behind."""
        button = getattr(self, "undo_button", None)
        if button is None:
            return
        batch_id: str | None = None
        before: set[str] = getattr(self, "_undo_ids_before", set())
        try:
            for info in list_recent_batches(50):
                if info.batch_id in before or info.tool_name != self.program_name:
                    continue
                batch_id = info.batch_id
                break
        except Exception:  # noqa: BLE001 - the button simply stays disabled
            logger.debug("Could not read the undo log", exc_info=True)
        self._undo_batch_id = batch_id
        button.config(state=tk.NORMAL if batch_id else tk.DISABLED)

    def _undo_last_run(self) -> None:
        """Put the files back as they were before this run, after a question."""
        batch_id = getattr(self, "_undo_batch_id", None)
        if not batch_id:
            return
        if not messagebox.askyesno(
            "Undo This Run", "Put the files back as they were before this run?"
        ):
            return
        try:
            result = revert_batch_by_id(batch_id)
        except Exception as exc:  # noqa: BLE001 - reported in a dialog
            logger.error("Could not undo the run: %s", exc, exc_info=True)
            messagebox.showerror(
                "Undo Failed",
                "The run could not be undone. See the log for details.",
            )
            return
        summary = f"Restored {result.reverted} file(s)."
        if result.failed:
            summary += f" {result.failed} could not be restored."
        if result.skipped:
            summary += f" {result.skipped} skipped."
        if result.failed or result.errors:
            for error in result.errors:
                logger.error("Could not undo batch %s: %s", batch_id, error)
            if result.errors:
                summary += "\n\n" + "\n".join(result.errors[:3])
                if len(result.errors) > 3:
                    summary += f"\n... and {len(result.errors) - 3} more; see the log."
            messagebox.showwarning("Undo Incomplete", summary)
            return
        messagebox.showinfo("Undo Complete", summary)
        button = getattr(self, "undo_button", None)
        if button is not None:
            button.config(state=tk.DISABLED)
        self._undo_batch_id = None

    def _choose_report_folder(self) -> None:
        """Choose where reports go, or go back to the music folder."""
        answer = messagebox.askyesnocancel(
            "Report Folder",
            "Do you want reports in a different folder?\n\n"
            "Yes: choose a folder.\nNo: keep reports in the music folder.",
        )
        if answer is None:
            return
        if answer is False:
            suite_config.save_value(self.REPORT_FOLDER_KEY, "")
            messagebox.showinfo(
                "Report Folder", "Reports will stay in the scanned music folder."
            )
            return
        current = str(suite_config.load_value(self.REPORT_FOLDER_KEY, "") or "")
        chosen = filedialog.askdirectory(
            title="Where should reports go?",
            initialdir=current or None,
        )
        if not chosen:
            return
        suite_config.save_value(self.REPORT_FOLDER_KEY, chosen)
        messagebox.showinfo("Report Folder", f"Reports will be written to:\n{chosen}")

    def _report_path_for_run(self, path: str) -> str:
        """Return the report's path, moved only when a folder is chosen."""
        folder = str(suite_config.load_value(self.REPORT_FOLDER_KEY, "") or "").strip()
        if not folder or not path:
            return path
        target_dir = Path(folder)
        if not target_dir.is_dir():
            return path
        return str(target_dir / Path(path).name)

    def _quick_help(self) -> None:
        """Show a compact section index for this window's guide."""
        open_quick_help(
            self.root,
            title=self.title,
            guide_file=self.guide_name,
            open_help=self._open_help,
            open_glossary=self._open_glossary_standard,
        )

    # ── Auto End ──────────────────────────────────────────────────────────────

    def auto_end_requested(self) -> bool:
        """Whether either Auto End source is armed (Tk thread only).

        The driver's flag and the Setup tab's checkbox are independent: a
        standalone launch can tick the box, and a driver launch can pass
        ``--end`` with the box left clear. A shell built without its Tk
        variables (the tests' ``object.__new__`` stand-ins) has only the flag.
        """
        variable = getattr(self, "auto_end_var", None)
        return bool(self.auto_end or (variable is not None and variable.get()))

    def close_for_auto_end(
        self,
        *,
        status: tk.StringVar | None = None,
        delay_ms: int = AUTO_END_CLOSE_MS,
    ) -> None:
        """Mark the run's report, close the window after *delay_ms*.

        Called at the end of a run, so the report the marker is appended to is
        the one that run wrote - and a run that wrote none (cancelled, or failed
        before the write) is marked nowhere, not in the previous run's report.

        Args:
            status: A status variable to show the sentence in, for a window
                whose completed run is read from its status line.
            delay_ms: How long the finished window stays readable.
        """
        self._mark_auto_end(delay_ms)
        if status is not None:
            status.set(auto_end_sentence(delay_ms))
        self.root.after(delay_ms, self.root.destroy)

    def _mark_auto_end(self, delay_ms: int) -> None:
        """Append the Auto End marker to the run's report (best effort).

        The audio work is already done and the window is about to close, so a
        report that cannot be appended to is a log line, never a dialog.
        """
        report = getattr(self, "_log_path", "")
        if not report:
            return
        try:
            with open(report, "a", encoding="utf-8") as handle:
                handle.write(f"\n[{auto_end_sentence(delay_ms)}]\n")
        except OSError as exc:
            logger.warning("Could not append the Auto End marker: %s", exc)

    # ── Worker protocol ───────────────────────────────────────────────────────

    def _start_worker(self, target: Callable[..., None], args: tuple[Any, ...]) -> None:
        """Run *target* on a daemon thread and start the Tk poller.

        A fresh queue per run: the poller drains it and stops with the run's
        thread, so no message from an earlier run can reach a widget.

        Args:
            target: The window's thread entry point.  It may not touch a widget
                or call ``root.after``.
            args: Its arguments, in order.
        """
        self._ui_updates = SimpleQueue()
        try:
            thread = threading.Thread(target=target, args=args, daemon=True)
            thread.start()
        except RuntimeError:
            # A runtime that cannot start a thread leaves no worker to release
            # the claim this run took, so the window gives it back now.
            self.release_folder_run()
            raise
        self._run_thread = thread
        self._poll_ui_updates()

    def _poll_ui_updates(self) -> None:
        """Apply the run's queued messages while its thread is alive.

        The loop is ``event_pump.pump_events``: it drains in order, re-arms
        while the run's thread lives, and drains once more after it ends, so the
        completion queued as the worker exited still renders.  No tick id is
        kept - the shell has no close handler, and a destroyed root drops its
        pending ``after`` callbacks itself.
        """
        pump_events(
            self.root,
            self._ui_updates,
            self._dispatch_ui_message,
            is_running=lambda: (
                self._run_thread is not None and self._run_thread.is_alive()
            ),
            next_tick=self._poll_ui_updates,
        )

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        """Render one queued message on the Tk thread.

        Args:
            message: One item the run's thread queued.

        Raises:
            NotImplementedError: Always, in the base class: what a message
                means is the tool's own.
        """
        raise NotImplementedError(
            f"{type(self).__name__} must implement _dispatch_ui_message(message)"
        )

    # ── Run report ────────────────────────────────────────────────────────────

    def _write_run_report_standard(
        self,
        *,
        header: list[str],
        log_entries: list[str],
        rows: tuple[tuple[str, str], ...],
        total: int,
        tagged: int,
        skipped: int,
        errors: int,
        duration_secs: float,
    ) -> None:
        """Serialise one run's report into ``_log_path``.

        The footer is the one every peer writes, so the run-report lock reads
        this file the way it reads an adopter's.  Call it from the completion
        handler, which runs off the Tk thread; a failed write is logged, never
        raised, because the audio work is already done.

        The report's folder is created when it does not exist, so a run that
        writes into a fresh output directory still leaves a report View Log can
        open instead of a logged failure.

        Args:
            header: Report header lines for this run.
            log_entries: The per-file report lines.
            rows: This run's extra summary rows, in display order.
            total: Files the run visited.
            tagged: Files handled without being skipped or erroring.
            skipped: Files left alone.
            errors: Files that failed.
            duration_secs: Wall-clock run time.
        """
        summary: list[str] = summary_lines(
            total=total,
            tagged=tagged,
            tagged_label=self.TAGGED_LABEL,
            skipped_label=self.SKIPPED_LABEL,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
            rows=rows,
        )

        self._log_path = self._report_path_for_run(self._log_path)

        try:
            Path(self._log_path).parent.mkdir(parents=True, exist_ok=True)
            with open(self._log_path, "w", encoding="utf-8") as f:
                f.writelines(header + log_entries + summary)
            logger.info("Log written to '%s'", self._log_path)
        except Exception as exc:
            # The audio work is already done by the time the report is
            # serialised, so a failed write is logged, never raised (AGENTS.md).
            mapped = map_to_audio_error(exc, context={"log_path": self._log_path})
            logger.error(
                "[%s] Could not write log '%s': %s",
                type(mapped).__name__,
                self._log_path,
                mapped,
                exc_info=True,
            )

    # ── Callback contract ─────────────────────────────────────────────────────

    def render_progress(self, *, processed: int, total: int, display_text: str) -> None:
        """Render one progress tick on the Processing tab.

        Call this from the tool's ``on_progress`` handler, after any tool-owned
        counters are rendered; the widget writes are marshalled to the Tk
        thread.

        Args:
            processed: Files finished so far.
            total: Files the run will attempt.
            display_text: The per-file line the processor published.
        """
        self.root.after(0, self._render_progress, processed, total, display_text)

    def _render_progress(self, processed: int, total: int, display_text: str) -> None:
        """Write one progress tick to the widgets (Tk thread)."""
        self._render_progress_standard(processed, total, display_text)

    def render_completion(
        self,
        *,
        duration_secs: float,
        output_dir: str,
        show_results: bool = True,
    ) -> None:
        """Record the run's target and optionally switch to its results.

        Call this from the tool's ``on_complete`` handler after it has written
        its own report and summary; the widget writes are marshalled to the Tk
        thread.

        Args:
            duration_secs: Wall-clock seconds the run took.
            output_dir: Directory the run wrote to; the Open Folder button and
                the Master Driver's report read it from here.
            show_results: When True (the default), select the Results tab;
                False refreshes it in place and leaves the current tab alone.
        """
        self._out_dir = output_dir
        self.root.after(0, self._render_completion, duration_secs, show_results)

    def _render_completion(
        self, duration_secs: float, show_results: bool = True
    ) -> None:
        """Write the completion state to the widgets (Tk thread)."""
        minutes = int(duration_secs // 60)
        seconds = int(duration_secs % 60)
        self._end_stop_controls()
        self._find_run_undo_batch()
        self.time_label.config(text=f"Total Time: {minutes:02d}:{seconds:02d}")
        self.completion_label.config(text=self.completion_text)
        report_label = getattr(self, "report_label", None)
        if report_label is not None:
            # The report keeps its place in the music folder; this only names
            # it, so the file can be found without searching.
            report_label.config(
                text=(
                    f"Report: {self._log_path}"
                    if self._log_path
                    else "No report was written for this run."
                )
            )
        if show_results:
            self.notebook.select(self.results_frame)
        start_btn = getattr(self, "start_btn", None)
        if start_btn is not None:
            start_btn.config(state="normal")
        if getattr(self, "_close_when_idle", False):
            self._close_when_idle = False
            self.root.after(200, self._close_window)

    def _on_error(self, message: str) -> None:
        """Show a run failure and re-enable the start button.

        Args:
            message: The user-facing message the processor published.
        """
        messagebox.showerror("Error", message)
        start_btn = getattr(self, "start_btn", None)
        if start_btn is not None:
            start_btn.config(state="normal")
        self._end_stop_controls()
