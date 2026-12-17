# Changed in 3.5.1: moves Undo Tag Edits to its own UNDO tab.
"""
app.py — AudioSuiteDriver orchestrator.

Tab layout:
  REFINE  — Audio Refinery pipeline (own source/output pickers)
  ENRICH  — Tag & metadata tools (uses shared directory bar)
  UTIL    — Utility tools + audio file tools
  UNDO    — Undo Tag Edits (opens its own window, not a batch step)
  SETTINGS — Settings

Changed in 1.2.0: a completed step's line in the batch report carries the note
the tool recorded (e.g. a rejected ISRC submission), so a caveat is visible
without opening that tool's run log.
Changed in 1.3.0: offers the shared What's New panel after an update (once per
version) and adds a Help entry to reopen it on demand.
Changed in 1.4.1: the finished batch report closes with one verdict line that
folds every step's note together, so a twelve-step run can be judged without
scanning twelve lines (PLAN D110).
Changed in 2.1.4: a skipped step's line carries the reason it was skipped (the
failed dependency, or the dependency that never ran), so the panel says why a
step did not run instead of only that it did not (plan C4).
Changed in 2.1.5: the Help menu gains a Full Changelog entry, so the complete
release history opens without going through the What's New panel first.
Changed in 2.7.0: Help gains a Licences entry that opens the shared licence
viewer, so the texts the installer stages are readable from the app.
Changed in 2.1.6: the menubar is built with ``tearoff=0``. ``tk.Menu`` defaults
to a tear-off entry, which Tk 8.6 renders as a dashed row above Help (Tk 9
defaults to no tear-off, so only the older interpreter legs showed it), and
which shifts every entry index on those legs.
Changed in 3.0.0: a refused step has a line of its own in the batch report - a
``⊘`` marker, the reason its window recorded (who held the folder), and its own
count in the overall summary - so a batch that lost a step to the folder guard
cannot read as one where every step ran (2026-11-29).
Changed in 3.3.1: About names the running version, read from pyproject.toml,
and copies it.
Changed in 3.4.0: the saved card settings are restored before the tabs are
built, and ``save_app_state`` writes the cards back on close.
Changed in 3.5.1: Help gains Quick Help, opening the shared section index.
"""

import logging
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import cast

from audio_suite_shared import platform_utils as _shared_platform_utils
from audio_suite_shared import secure_subprocess, styles, ui_common, whats_new
from audio_suite_shared import suite_config as _suite_config
from audio_suite_shared.project_version import declared_version
from audio_suite_shared.styles import set_active_palette as _set_palette
from audio_suite_shared.suite_paths import suite_root
from audio_suite_shared.tool_plugin import (
    get_registry,
    utility_tab_manifests,
)
from audio_suite_shared.ui_helpers import UIHelperMixin

from .batch_orchestrator import DEPENDENCY_GRAPH, BatchProgress
from .runner.arg_builder import REFINERY_STAGES
from .state.app_state import AppState
from .tool_launcher import (
    _get_current_accent,
    launch_enrich,
    launch_refinery,
    launch_utility,
)
from .ui import enrich_tab, refinery_tab, settings_tab, undo_tab, utilities_window
from .ui.card_order import format_run_order
from .ui_panels import build_control_strip, build_header, build_sidebar

logger = logging.getLogger(f"audio_suite.{__name__}")

_ACCENT_POLL_MS = 2000


def _version_line() -> str:
    """Return the About box's version line for the running build.

    A diagnostic on a broken install must never stop About from opening, so an
    unreadable version reports itself as unknown rather than raising into Tk.

    Returns:
        ``Version <declared version>``, or ``Version unknown`` when the
        manifest cannot be read.
    """
    try:
        return f"Version {declared_version()}"
    except (OSError, RuntimeError, ValueError):
        logger.warning("Cannot read the suite version", exc_info=True)
        return "Version unknown"


class AudioSuiteDriver(UIHelperMixin):
    """Audio Suite Master Driver - orchestrates all tools.

    Changed in 2.1.0: the ENRICH/REFINE and UTIL run modes are mirrored, so the
    one Mode dropdown cannot leave a utility launching in the mode the toolbar
    stopped showing.
    """

    HELP_GUIDE = "Master_Driver_User_Guide.docx"

    #: Set while the batch report carries at least one per-step note.  The
    #: report auto-hides half a second after a batch finishes, which would
    #: flash a caveat (a refused ISRC submission) past the user, so a report
    #: holding one stays on screen until the next batch replaces it.  A class
    #: default, not an ``__init__`` assignment, so a driver built in a test
    #: without ``__init__`` still reads a defined value.
    _batch_report_has_notes = False

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Audio Suite Master Driver")
        _shared_platform_utils.setup_window(
            self.root, 1250, 950, _suite_config, "master_driver_window"
        )
        self.root.configure(bg=styles.BG_APP)

        self.state = AppState()
        self.state.dir_path.set(_suite_config.load_last_directory())

        palette_name = _suite_config.load_palette()
        theme_mode = _suite_config.load_theme_mode()
        font_family = _suite_config.load_font_family()
        font_sizes = _suite_config.load_font_sizes()

        self.state.palette_var.set(palette_name)
        self.state.theme_mode_var.set(theme_mode)
        self.state.font_family_var.set(font_family)
        for k, v in font_sizes.items():
            if k in self.state.font_sizes_vars:
                self.state.font_sizes_vars[k].set(v)

        _set_palette(palette_name)
        styles.set_theme_mode(theme_mode)
        styles.set_active_typography(font_family, font_sizes)
        _suite_config.load_card_settings(self.state)

        self.style = ttk.Style()
        styles.apply_styles(self.style)
        self.style.configure("TCombobox", arrowcolor=styles.get_main())
        self.style.configure("TSpinbox", arrowcolor=styles.get_main())

        self._last_accent: str | None = (
            _get_current_accent() if palette_name == "Windows Accent" else None
        )

        self.root.configure(bg=styles.BG_APP)
        self._build_ui()
        self._link_run_modes()
        self._setup_menu()

        # After an update, the hub is the natural place to say what changed.
        # Deferred so the driver's own window is drawn first.
        self.root.after_idle(lambda: whats_new.offer_pending(self.root))

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._start_accent_poll()

        self.state.palette_var.trace_add(
            "write", lambda *_: self._on_palette_var_changed()
        )

    # ── Windows Accent colour live-update ─────────────────────────────────────

    def _on_palette_var_changed(self) -> None:
        if self.state.palette_var.get() == "Windows Accent":
            self._last_accent = _get_current_accent()
            if not getattr(self, "_accent_poll_active", False):
                self._start_accent_poll()

    def _start_accent_poll(self) -> None:
        if self.state.palette_var.get() == "Windows Accent":
            self._accent_poll_active = True
            self.root.after(_ACCENT_POLL_MS, self._poll_accent)

    def _poll_accent(self) -> None:
        if not getattr(self, "_accent_poll_active", False):
            return
        if self.state.palette_var.get() != "Windows Accent":
            self._last_accent = None
            self._accent_poll_active = False
            return

        current = _get_current_accent()
        if current is not None and current != self._last_accent:
            self._last_accent = current
            self._apply_accent_refresh()

        self.root.after(_ACCENT_POLL_MS, self._poll_accent)

    def _apply_accent_refresh(self) -> None:
        _set_palette("Windows Accent")
        styles.apply_styles(self.style)
        self.style.configure("TCombobox", arrowcolor=styles.get_main())
        self.style.configure("TSpinbox", arrowcolor=styles.get_main())

        main_col = styles.get_main()

        self.root.configure(bg=styles.BG_APP)
        for widget in self.root.winfo_children():
            if isinstance(widget, tk.Frame):
                try:
                    if widget.cget("bg") not in (
                        styles.BG_APP,
                        styles.BG_WHITE,
                        styles.BG_LIGHT,
                        styles.BG_ITEM,
                        "#cccccc",
                    ):
                        widget.configure(bg=main_col)
                        for child in widget.winfo_children():
                            if isinstance(child, tk.Label):
                                child.configure(bg=main_col)
                except tk.TclError:
                    # Some widgets (e.g. ttk separators, themed frames) don't
                    # support background colour — log at DEBUG so the skip is
                    # visible when investigating theme issues, but never warn.
                    logger.debug(
                        "Widget %s does not support bg configuration",
                        type(widget).__name__,
                    )

        tab = self._active_tab
        self._btn_refine.config(
            bg=styles.tab_active() if tab == "refine" else styles.tab_inactive()
        )
        self._btn_enrich.config(
            bg=styles.tab_active() if tab == "enrich" else styles.tab_inactive()
        )
        self._btn_util.config(
            bg=styles.tab_active() if tab == "util" else styles.tab_inactive()
        )
        self._btn_undo.config(
            bg=styles.tab_active() if tab == "undo" else styles.tab_inactive()
        )
        self._btn_settings.config(
            bg=(
                styles.SETTINGS_TAB_ACTIVE
                if tab == "settings"
                else styles.SETTINGS_TAB_INACTIVE
            )
        )

        for child in self._dir_frame.winfo_children():
            if isinstance(child, tk.Button):
                child.configure(bg=main_col)

    # ── Shared run controls ──────────────────────────────────────────────────

    def _link_run_modes(self) -> None:
        """Keep the one Mode dropdown on one effective value.

        The Mode control is a single widget, rebound to the active tab's
        variable, but the arg builders read two of them: ``global_mode`` for
        ENRICH/REFINE and ``util_global_mode`` for UTIL.  Picking "Live Update"
        on ENRICH therefore left UTIL on "Dry Run", so LAUNCH UTILITY PROCESS
        handed the child ``--dry`` while the toolbar had just shown Live Update
        — a launched Stem Separator opened in Dry Run.  The guide documents one
        shared Mode, so a write to either variable is mirrored to the other;
        the tabs can no longer disagree about the run mode.
        """
        for mode_var in (self.state.global_mode, self.state.util_global_mode):
            mode_var.trace_add(
                "write", lambda *_a, source=mode_var: self._mirror_run_mode(source)
            )

    def _mirror_run_mode(self, source: tk.StringVar) -> None:
        """Copy *source*'s run mode to the other area's variable.

        Args:
            source: The variable the user just wrote.  Mirroring it back onto
                itself is skipped, and the second write carries the same value
                so the traces terminate after one hop.
        """
        mode = source.get()
        for target in (self.state.global_mode, self.state.util_global_mode):
            if target is not source and target.get() != mode:
                target.set(mode)

    # ── App lifecycle ─────────────────────────────────────────────────────────

    def _on_close(self) -> None:
        _suite_config.save_app_state(self.state)
        self.root.destroy()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        build_header(self.root, "AUDIO SUITE MASTER DRIVER")

        body = tk.Frame(self.root, bg=styles.BG_APP)
        body.pack(fill="both", expand=True)

        sidebar_btns = build_sidebar(body, self._switch_tab)
        self._btn_refine = sidebar_btns["refine"]
        self._btn_enrich = sidebar_btns["enrich"]
        self._btn_util = sidebar_btns["util"]
        self._btn_undo = sidebar_btns["undo"]
        self._btn_settings = sidebar_btns["settings"]

        right = tk.Frame(body, bg=styles.BG_APP)
        right.pack(side="left", fill="both", expand=True)

        self._dir_frame = tk.Frame(right, bg=styles.BG_WHITE, padx=20, pady=10)
        self._dir_frame.pack(fill="x")
        dir_entry = tk.Entry(
            self._dir_frame,
            textvariable=self.state.dir_path,
            font=styles.FONT_LABEL,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        )
        dir_entry.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 10))
        tk.Button(
            self._dir_frame,
            text="Browse Folder",
            command=self._browse,
            font=styles.FONT_BUTTON,
            bg=styles.get_main(),
            fg="white",
        ).pack(side=tk.RIGHT)

        dir_entry.bind(
            "<FocusOut>",
            lambda e: (
                utilities_window.update_format_detection(self.state)
                if self.state.converter_toggle.get()
                else None
            ),
        )
        dir_entry.bind(
            "<Return>",
            lambda e: (
                utilities_window.update_format_detection(self.state)
                if self.state.converter_toggle.get()
                else None
            ),
        )

        self._ctrl_frame = tk.Frame(right, bg=styles.BG_APP, padx=20, pady=5)
        self._ctrl_frame.pack(fill="x")
        ctrl_widgets = build_control_strip(self._ctrl_frame, self.state)
        self._select_all_btn = cast(tk.Checkbutton, ctrl_widgets["select_all"])
        self._mode_combo = cast(ttk.Combobox, ctrl_widgets["mode_combo"])
        self._auto_start_btn = cast(tk.Checkbutton, ctrl_widgets["auto_start"])
        self._auto_end_btn = cast(tk.Checkbutton, ctrl_widgets["auto_end"])
        self._clear_logs_btn = cast(tk.Checkbutton, ctrl_widgets["clear_logs"])
        self._parallel_btn = cast(tk.Checkbutton, ctrl_widgets["parallel"])
        self._batch_status_text = cast(tk.Text, ctrl_widgets["batch_status_text"])
        self._batch_eta_label = cast(tk.Label, ctrl_widgets["batch_eta_label"])
        self._batch_progress_bar = cast(
            ttk.Progressbar, ctrl_widgets["batch_progress_bar"]
        )

        self._ctrl_rule = tk.Frame(right, bg="#cccccc", height=1)
        self._ctrl_rule.pack(fill="x", padx=20)

        self._frame_refine = tk.Frame(right, bg=styles.BG_APP)
        self._frame_enrich = tk.Frame(right, bg=styles.BG_APP)
        self._frame_util = tk.Frame(right, bg=styles.BG_APP)
        self._frame_undo = tk.Frame(right, bg=styles.BG_APP)
        self._frame_settings = tk.Frame(right, bg=styles.BG_LIGHT)

        self.refine_btn, self._refinery_config, self._refinery_setup_state = (
            refinery_tab.build(
                self._frame_refine,
                self.state,
                on_run=self._start_refinery_thread,
                on_open_refinery=self._open_refinery_ui,
            )
        )
        self.run_btn = enrich_tab.build(
            self._frame_enrich, self.state, on_run=self._start_enrich_thread
        )
        self.util_run_btn = utilities_window.build(
            self._frame_util,
            self.state,
            on_run=self._start_utility_thread,
        )
        undo_tab.build(self._frame_undo, self.state, on_open=self._open_undo_ui)
        settings_tab.build(self._frame_settings, self.state)

        self._active_tab: str | None = None
        self._switch_tab("refine")

    # ── Tab switching ─────────────────────────────────────────────────────────

    def _switch_tab(self, tab: str) -> None:
        if tab == self._active_tab:
            return

        if self._active_tab == "refine":
            src = self.state.refinery_source.get().strip()
            if src:
                self.state.dir_path.set(src)
        if tab == "refine":
            main_dir = self.state.dir_path.get().strip()
            if main_dir:
                self.state.refinery_source.set(main_dir)

        self._active_tab = tab

        for frame in (
            self._frame_refine,
            self._frame_enrich,
            self._frame_util,
            self._frame_undo,
            self._frame_settings,
        ):
            frame.pack_forget()
        self._dir_frame.pack_forget()
        self._ctrl_frame.pack_forget()
        self._ctrl_rule.pack_forget()

        show_shared = tab in ("enrich", "util", "refine")
        if show_shared:
            if tab in ("enrich", "util"):
                self._dir_frame.pack(fill="x")
                self._ctrl_frame.pack(fill="x")
                self._ctrl_rule.pack(fill="x", padx=20)

        if tab == "refine":
            self._frame_refine.pack(fill="both", expand=True)
        elif tab == "enrich":
            self._frame_enrich.pack(fill="both", expand=True)
        elif tab == "util":
            self._frame_util.pack(fill="both", expand=True)
        elif tab == "undo":
            self._frame_undo.pack(fill="both", expand=True)
        else:
            self._frame_settings.pack(fill="both", expand=True)

        self._btn_refine.config(
            bg=styles.tab_active() if tab == "refine" else styles.tab_inactive()
        )
        self._btn_enrich.config(
            bg=styles.tab_active() if tab == "enrich" else styles.tab_inactive()
        )
        self._btn_util.config(
            bg=styles.tab_active() if tab == "util" else styles.tab_inactive()
        )
        self._btn_undo.config(
            bg=styles.tab_active() if tab == "undo" else styles.tab_inactive()
        )
        self._btn_settings.config(
            bg=(
                styles.SETTINGS_TAB_ACTIVE
                if tab == "settings"
                else styles.SETTINGS_TAB_INACTIVE
            )
        )

        select_var = mode_var = start_var = end_var = logs_var = parallel_var = None
        _toggle_all = None

        if tab == "enrich":
            select_var = self.state.select_all_var
            mode_var = self.state.global_mode
            start_var = self.state.auto_start
            end_var = self.state.auto_end
            logs_var = self.state.clear_logs_var
            parallel_var = self.state.parallel_var

            def _toggle_all() -> None:
                v = self.state.select_all_var.get()
                for var in self.state.module_toggles.values():
                    if var.get() != v:
                        var.set(v)

        elif tab == "refine":
            select_var = self.state.refinery_select_all_var
            mode_var = self.state.global_mode
            start_var = self.state.refinery_auto_start
            end_var = self.state.refinery_auto_end
            logs_var = self.state.clear_logs_var

            def _toggle_all() -> None:
                v = self.state.refinery_select_all_var.get()
                if (
                    hasattr(self, "_refinery_setup_state")
                    and self._refinery_setup_state
                ):
                    stage_vars = self._refinery_setup_state.get("stage_vars", {})
                    # Same source the arg builder emits (audit M12a), so
                    # select-all can never omit a stage the pipeline runs.
                    for _field, stage_name in REFINERY_STAGES:
                        if stage_name in stage_vars:
                            if stage_vars[stage_name].get() != v:
                                stage_vars[stage_name].set(v)

        elif tab == "util":
            select_var = self.state.util_select_all_var
            mode_var = self.state.util_global_mode
            start_var = self.state.util_auto_start
            end_var = self.state.util_auto_end
            logs_var = self.state.util_clear_logs_var

            def _toggle_all() -> None:
                self._apply_util_select_all(self.state.util_select_all_var.get())

        if show_shared:
            self._select_all_btn.config(
                variable=cast(tk.Variable, select_var), command=_toggle_all
            )
            self._mode_combo.grid()
            self._mode_combo.config(textvariable=cast(tk.StringVar, mode_var))
            self._auto_start_btn.config(variable=cast(tk.Variable, start_var))
            self._auto_end_btn.config(variable=cast(tk.Variable, end_var))
            self._clear_logs_btn.config(variable=cast(tk.Variable, logs_var))
            if parallel_var is not None:
                self._parallel_btn.config(variable=parallel_var)
                self._parallel_btn.grid()
            else:
                self._parallel_btn.grid_remove()

    # ── Select-all helper ────────────────────────────────────────────────────

    def _apply_util_select_all(self, v: bool) -> None:
        """Toggle every batch-togglable utility module checkbox to *v*.

        The utility list is derived from the ToolRegistry (single source of
        truth) so a newly registered utility tool is picked up automatically.
        ``undo_tag_edits`` is excluded — its card has no module checkbox, it
        is opened on demand and never part of a batch run.

        Args:
            v: The value to assign to each utility module toggle.
        """
        for manifest in utility_tab_manifests(
            get_registry().driver_by_category("utility")
        ):
            toggle = self.state.module_toggles[manifest.id]
            if toggle.get() != v:
                toggle.set(v)
        if v:
            utilities_window.update_format_detection(self.state)

    # ── Menu ──────────────────────────────────────────────────────────────────

    def _setup_menu(self) -> None:
        menubar = tk.Menu(self.root, tearoff=0, font=styles.FONT_BODY)
        self.root.config(menu=menubar)
        help_menu = tk.Menu(menubar, tearoff=0, font=styles.FONT_BODY)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="User Guide", command=self._open_help)
        # Changed in 3.4.0: the glossary sits beside the User Guide entry, where
        # the guides' pointer sentence sends a reader ("Help > Glossary").
        help_menu.add_command(label="Glossary", command=self._open_glossary_standard)
        help_menu.add_command(label="Quick Help", command=self._quick_help)
        help_menu.add_command(label="What's New", command=self._show_whats_new)
        help_menu.add_command(label="Full Changelog", command=self._show_full_changelog)
        help_menu.add_command(label="Licences", command=self._open_licences)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse(self) -> None:
        from audio_suite_shared.security.input_validator import InputValidator

        folder = filedialog.askdirectory(initialdir=self.state.dir_path.get() or "")
        if folder and InputValidator.validate_directory_path(folder):
            self.state.dir_path.set(folder)
            _suite_config.save_last_directory(folder)
            if self.state.converter_toggle.get():
                utilities_window.update_format_detection(self.state)
        elif folder:
            messagebox.showwarning(
                "Invalid Path", "Selected folder path is invalid or potentially unsafe."
            )

    def _open_help(self) -> None:
        self._open_help_standard(self.HELP_GUIDE)

    def _quick_help(self) -> None:
        """Show the Master Driver guide section index."""
        ui_common.open_quick_help(
            self.root,
            title="Audio Suite Master Driver",
            guide_file=self.HELP_GUIDE,
            open_help=self._open_help,
            open_glossary=self._open_glossary_standard,
        )

    def _show_whats_new(self) -> None:
        """Open the release notes for the running version on demand."""
        whats_new.offer_pending(self.root, force=True)

    def _show_full_changelog(self) -> None:
        """Open the complete release history on demand.

        The What's New panel only shows the releases the user has not seen, so
        this entry is the direct route to the whole changelog.  An install
        without one says so instead of opening nothing.
        """
        if whats_new.show_full_changelog(self.root) is None:
            messagebox.showinfo(
                "Changelog Unavailable",
                "No released versions were found in this installation's CHANGELOG.md.",
            )

    def _open_licences(self) -> None:
        """Open the licence texts this installation ships (Help > Licences)."""
        self._open_licences_standard()

    # Changed in 2.5.0: both launcher paths ask the shared
    # installation-root resolver instead of counting directories up
    # from this module (plan D-44).
    def _open_refinery_ui(self) -> None:

        root_dir = str(suite_root())
        script = os.path.join(root_dir, "Audio_Refinery.pyw")
        if os.path.exists(script):
            secure_subprocess.start_python_script(script, [])
        else:
            messagebox.showwarning(
                "Not Found", f"Audio_Refinery.pyw not found at:\n{script}"
            )

    def _open_undo_ui(self) -> None:
        """Open the Undo Tag Edits window (non-blocking standalone tool)."""
        root_dir = str(suite_root())
        script = os.path.join(root_dir, "Undo_Tag_Edits.pyw")
        if os.path.exists(script):
            secure_subprocess.start_python_script(script, [])
        else:
            messagebox.showwarning(
                "Not Found", f"Undo_Tag_Edits.pyw not found at:\n{script}"
            )

    def _show_about(self) -> None:
        """Show the About box, with the version of the build that is running.

        The version is read from ``pyproject.toml`` through
        :func:`audio_suite_shared.project_version.declared_version`, the one
        source ``audiosuite --version`` reports as well, so a release bump is
        still one edit.  Copy hands the version line over, because a support
        message asks for it and a dialog cannot be selected from.
        """
        version_line = _version_line()
        ui_common.show_message(
            self.root,
            "About",
            "Audio Suite Master Driver\n"
            f"{version_line}\n"
            "Enhanced with Album Genre Tools\n\n"
            "Streamlined workflow automation for audio processing",
            copy_text=version_line,
        )

    # ── Batch progress UI update ──────────────────────────────────────────────

    def _update_batch_progress(self, progress: BatchProgress) -> None:
        """Update the per-step status text, overall summary, and progress bar."""

        def _update() -> None:
            self._batch_report_has_notes = bool(progress.notes)
            if progress.total_steps == 0:
                self._batch_status_text.grid_remove()
                self._batch_eta_label.grid_remove()
                self._batch_progress_bar.grid_remove()
                return

            total = progress.total_steps
            completed = progress.completed_steps
            elapsed_str = str(progress.elapsed).split(".")[0]
            eta_str = str(progress.estimated_remaining).split(".")[0]

            # ── Build per-step status lines ──────────────────────────────────
            status_chars = {
                "completed": "\u2713",  # ✓
                "running": "\u25b6",  # ▶
                "failed": "\u2717",  # ✗
                "pending": "\u23f3",  # ⏳
                "waiting": "\u23f3",  # ⏳
                "skipped": "\u2014",  # —
                "refused": "\u2298",  # ⊘ another run held the folder
            }
            lines: list[str] = []
            running_count = 0
            for i, (tid, name, st) in enumerate(progress.steps):
                icon = status_chars.get(st, "?")
                # A note about this step's run: a caveat a tool recorded (a
                # refused ISRC submission, for instance) or the reason a step
                # was skipped because the step it needs failed.  It is
                # appended, never substituted for the status: a completed step
                # really did the work, and a skipped one says why it did not
                # run.
                note = progress.notes.get(tid, "")
                suffix = f" — {note}" if note else ""
                if st == "running":
                    running_count += 1
                    lines.append(
                        f"[{i + 1}/{total}] {name:<25s} {icon} running  ({elapsed_str})"
                    )
                elif st == "completed":
                    lines.append(
                        f"[{i + 1}/{total}] {name:<25s} {icon} completed{suffix}"
                    )
                elif st == "failed":
                    lines.append(f"[{i + 1}/{total}] {name:<25s} {icon} FAILED")
                elif st == "refused":
                    # The step did nothing at all, so unlike a failure its line
                    # says so: another run held the folder (2026-11-29).
                    lines.append(
                        f"[{i + 1}/{total}] {name:<25s} {icon} refused{suffix}"
                    )
                elif st == "waiting":
                    deps = DEPENDENCY_GRAPH.get(tid, [])
                    dep_str = ", ".join(deps) if deps else "dependencies"
                    lines.append(
                        f"[{i + 1}/{total}] {name:<25s} {icon} waiting for {dep_str}"
                    )
                elif st == "skipped":
                    lines.append(
                        f"[{i + 1}/{total}] {name:<25s} {icon} skipped{suffix}"
                    )
                else:
                    lines.append(f"[PENDING] {name:<25s} {icon} pending")

            # ── Overall summary ──────────────────────────────────────────────
            failed_count = len(progress.failed_steps)
            refused_count = sum(1 for step in progress.steps if step[2] == "refused")
            running_str = f" · {running_count} running" if running_count > 0 else ""
            summary = f"Overall: {completed}/{total} completed{running_str}"
            if failed_count:
                summary += f" · {failed_count} failed"
            if refused_count:
                summary += f" · {refused_count} refused"
            summary += f" · Elapsed: {elapsed_str} · ETA: {eta_str}"

            # ── Closing verdict ─────────────────────────────────────────────
            # A finished batch's caveats are spread one per step line, so a
            # long run has to be read in full to be judged.  The verdict folds
            # them into one line; it is empty while running and for a run that
            # recorded nothing, and then this report is exactly as it was.
            verdict = progress.verdict
            order_line = format_run_order(name for _tid, name, _state in progress.steps)
            body = "\n".join(([order_line] if order_line else []) + lines)
            if verdict:
                body += "\n" + verdict

            # ── Update widgets ───────────────────────────────────────────────
            self._batch_status_text.config(state="normal")
            self._batch_status_text.delete("1.0", "end")
            self._batch_status_text.insert("1.0", body + "\n")
            self._batch_status_text.config(state="disabled")
            self._batch_status_text.grid()

            self._batch_eta_label.config(text=summary)
            self._batch_eta_label.grid()

            pct = int(progress.current_progress * 100)
            self._batch_progress_bar.config(value=pct)
            self._batch_progress_bar.grid()

        self.root.after(0, _update)

    def _hide_batch_progress(self) -> None:
        """Hide batch progress widgets after completion.

        A report that carries a step note is kept on screen: it holds a caveat
        the run recorded (e.g. an ISRC submission MusicBrainz refused), and
        hiding it half a second later would put that caveat back where it can
        only be found by reading the tool's log.  The next batch clears it.
        """

        def _hide() -> None:
            if self._batch_report_has_notes:
                return
            self._batch_status_text.grid_remove()
            self._batch_eta_label.grid_remove()
            self._batch_progress_bar.grid_remove()

        self.root.after(500, _hide)

    # ── Processing entry points (delegate to tool_launcher) ───────────────────

    def _start_refinery_thread(self) -> None:
        launch_refinery(self.state, self._refinery_config, self.refine_btn, self.root)

    def _start_enrich_thread(self) -> None:
        launch_enrich(
            self.state,
            self.run_btn,
            self.root,
            progress_callback=self._update_batch_progress,
            on_batch_done=self._hide_batch_progress,
        )

    def _start_utility_thread(self) -> None:
        launch_utility(
            self.state,
            self.util_run_btn,
            self.root,
            progress_callback=self._update_batch_progress,
            on_batch_done=self._hide_batch_progress,
        )
