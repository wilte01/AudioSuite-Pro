# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
# Changed in 3.0.0: the run claims the folder, so no other run tags that album.
"""
app.py — AudioSuiteV6 orchestrator for Album Art Sync.
Contains the thread-safe on_pick bridge that connects background API
queries to the main-thread picker dialog.

Changed in 2.1.3: reads the album-art config through ``load_config()`` with no
argument, so the GUI and the CLI/batch pipeline resolve the same file (audit
R-04, plan B1). The call used to pass ``__file__``, which made this module read
``album_art_sync/album_art_config.json`` while the pipeline read
``album_art_sync/core/album_art_config.json``.

Changed in 2.5.0: presets moved off a tool-local ``presets.json`` onto the
shared ``suite_config`` preset store, and the save/delete prompts are the
shared ``ui_presets`` dialogs. A file left by an earlier version is imported
once and renamed (plan D-49).

Changed in 2.9.0: the source-folder opener is the shared mixin helper (A1).
Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2), so the shell owns
the Help bar and the Processing and Results tabs; this tool adds its Cancel
button to the shell's ``processing_panel``, its log lines fill the shared file
list, and the run report ends with the SUMMARY block the shell's contract
reads.
Changed in 2.9.0: the Processing tab's stats line counts the run — the file
total as soon as the folder is read, then the applier's per-file ticks — so it
no longer sits at zero for the whole run. A dry run writes nothing, so its line
counts what the run examined (``Examined: N / N (dry run, nothing written)``)
rather than claiming files were processed.
Changed in 2.9.0: the preset trio (select, save, delete) is the shell's,
so this window keeps only its own settings mapping (D58).

Changed in 2.9.0: Auto End is the shell's - the condition is
``auto_end_requested``, the sentence ``auto_end_sentence`` and the close
``close_for_auto_end`` - so this window's 2 s (3 s after a failure) is
stated once, and ``start_thread`` snapshots the arming decision with the
run's other Tk inputs so the worker never reads the checkbox itself (D61,
D62).
Changed in 2.9.0: the worker's UI bridge is the shell's queue and poller, so
``_run_logic`` and the picker bridge never call ``root.after`` off the Tk
thread: the ``_set_*``/``_show_*`` helpers only queue a message, and
``_dispatch_ui_message`` renders it - the Auto End close included (D63).

Changed in 3.3.0: one album per folder. ``recursive`` is a saved preference
(``album_art_sync_recursive``), mirrored from the driver only on a driver
launch and snapshotted before the worker; with it on, ``_run_logic`` resolves
and writes every folder holding audio as its own album, and the report states
``Sub-folders:``. The root's own flat path is unchanged.  The minimum candidate
dimension and the album match threshold are tab sliders bound to window
variables, prefilled from the driver's argv and snapshotted with the other run
inputs, so the tab shows every option the card passes.
Changed in 4.1.0: all five settings open on the shared saved preferences and
install write traces after the CLI overrides are applied, so user edits save
and a folder-only launch or explicit flag stays run-only.  The parser's
``*_given`` markers decide which values override, no run-start bulk save runs,
explicit minimum-dimension and threshold flags keep valid values between the
slider stops for the run, and the Setup tab uses the shared parameter rows
(W3-4).
"""
# Changed in 3.3.1: the Setup tab says what a run does.

import json
import logging
import os
import time
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk
from typing import Any, Optional

from audio_suite_shared import styles, suite_config
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_helpers import UniversalCLIHandler
from audio_suite_shared.exceptions import (
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.file_discovery import discover_by_folder
from audio_suite_shared.suite_app import (
    AUTO_END_CLOSE_MS,
    SuiteApp,
    auto_end_sentence,
    releases_folder_run,
)
from audio_suite_shared.suite_paths import package_path
from audio_suite_shared.tag_helper import (
    SUPPORTED_EXTENSIONS,
    read_album_artist,
    read_artist_album,
)
from audio_suite_shared.tag_helper_reader import read_musicbrainz_ids
from audio_suite_shared.ui_common import delete_preset_action, save_preset_dialog

from .api import source_resolver
from .config.settings import load_config
from .core import parameters
from .core.artwork_applier import apply as apply_artwork
from .ui import main_tabs
from .ui import rows as album_art_rows
from .ui.picker_dialog import PickerDialog
from .utils import cli_args
from .utils import config as album_art_config

logger = logging.getLogger(__name__)
TOOL_ID = "album_art_sync"

#: Presets written by versions before 2.5.0, imported once into the shared
#: config and then renamed so a deleted preset cannot come back.
LEGACY_PRESETS_PATH: Path = package_path(__file__, "presets.json")


class AudioSuiteV6(SuiteApp):
    """Album Art Synchronizer application GUI."""

    title = "Album Art Synchronizer v6.0 (Optimized)"
    window_key = "album_art_sync_window"
    program_name = TOOL_ID
    guide_name = "Album_Art_Synchronizer_User_Guide.docx"
    completion_text = "Album Art Sync Complete!"
    # The labels this window has always shown; the shell does not renumber.
    tab_labels = (" Setup ", " Processing ", " Results ")

    #: The key these presets live under in the shared store.
    TOOL_ID = TOOL_ID
    #: The settings a preset carries, in the order it has always stored them.
    PRESET_FIELDS = ("run_mode", "size_var", "purge_var")
    #: This window's saved keys are not its variables' names.
    PRESET_ALIASES = {
        "execution_mode": "run_mode",
        "embedded_resolution": "size_var",
        "purge_hidden": "purge_var",
    }

    def __init__(self, root: tk.Tk, pre_parsed: cli_args.ArtArgs | None = None) -> None:
        # Tk variables
        self.folder_path = tk.StringVar()
        # Changed in 4.1.0: all five settings open on the shared saved store
        # (D3, W3-4).
        self.size_var = tk.StringVar(value=album_art_config.load_embed_size())
        self.run_mode = tk.StringVar(value="Dry Run")
        self.purge_var = tk.BooleanVar(value=album_art_config.load_purge())
        self.min_dim_var = tk.StringVar(value=album_art_config.load_min_dimension())
        self.match_threshold_var = tk.StringVar(
            value=album_art_config.load_match_threshold()
        )
        self.recursive = tk.BooleanVar(value=album_art_config.load_recursive())

        # CLI argument attributes for UniversalCLIHandler
        self.embed_size = self.size_var
        self.purge = self.purge_var

        # Driver-mirrored run controls (Clear Logs / Parallel are display-only)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        self._launched_from_driver = cli_args.was_launched_from_driver()

        self._log_entries: list[Any] = []
        self._cancel_requested: bool = False
        self._running: bool = False  # guard against concurrent start_thread()
        self.auto_end: bool = False
        self._app_config: dict[str, Any] = load_config()

        # Presets
        self._preset_combo: ttk.Combobox | None = None
        self._migrate_legacy_presets()

        # Thread-safe picker dialog
        self._picker = PickerDialog(root)

        # Pre-parsed CLI args supplied by the .pyw launcher (avoids double parse).
        self._pre_parsed_cli: cli_args.ArtArgs | None = pre_parsed

        super().__init__(root)
        # Apply explicit CLI overrides before installing the preference traces,
        # so a run-only override never writes back to the saved store.
        self._apply_cli_args()
        self._persist_preferences()

        # ── Restore last-used directory (if not set by CLI) ───────────────────
        if not self.folder_path.get():
            last = suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)

    # ── Shell tabs ────────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the shared rows, run controls and presets into *parent*."""
        widgets = main_tabs.build_setup_tab(
            parent,
            title=self.title,
            folder_path=self.folder_path,
            run_mode=self.run_mode,
            size_var=self.size_var,
            min_dim_var=self.min_dim_var,
            threshold_var=self.match_threshold_var,
            purge_var=self.purge_var,
            recursive_var=self.recursive,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            on_start=self.start_thread,
            driver_locked=self._launched_from_driver,
            on_browse=self._browse_folder,
            preset_names=self._preset_names(),
            on_save_preset=self.store_preset,
            on_delete_preset=self.remove_preset,
            on_preset_selected=self.use_preset,
        )
        self.start_btn = widgets["start_btn"]
        self._preset_combo = widgets["preset_combo"]
        self._refresh_preset_list = widgets["refresh_preset_list"]
        self.controls_panel = widgets["controls_panel"]

    def _build_processing_tab(self, parent: tk.Frame) -> None:
        """Build the shared Processing tab, then add this tool's Cancel button."""
        super()._build_processing_tab(parent)
        self.cancel_btn = tk.Button(
            self.processing_panel,
            text="Cancel",
            bg="#999",
            fg="white",
            font=styles.FONT_BUTTON,
            command=self._cancel_operation,
            state=tk.DISABLED,
        )
        self.cancel_btn.pack(fill="x", pady=5)

    def _persist_preferences(self) -> None:
        """Save each shared parameter when the user changes it (D3, W3-4)."""
        album_art_rows.trace_preferences(
            {
                key: getattr(self, attr)
                for key, attr in parameters.WINDOW_VARIABLES.items()
            },
            owner=self,
            flag="_album_art_sync_preferences_traced",
        )

    # ── CLI handling ──────────────────────────────────────────────────────────

    def _apply_cli_args(self) -> None:
        parsed = (
            self._pre_parsed_cli
            if self._pre_parsed_cli is not None
            else cli_args.parse()
        )
        if not parsed.folder_path:
            return

        # Mirror the driver's run controls onto the Setup tab panel.
        self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)
        # Only a value the launcher actually passed overrides the saved value;
        # a folder-only launch keeps what the window or card last saved (W3-4).
        if getattr(parsed, "embed_size_given", False):
            self.size_var.set(parameters.normalize_embed_size(parsed.embed_size))
        if getattr(parsed, "min_art_dimension_given", False):
            # Keep the validated CLI value for this run even when it falls
            # between slider stops; the traces only write on later edits.
            self.min_dim_var.set(
                parameters.min_dimension_text(parsed.min_art_dimension)
            )
        if getattr(parsed, "album_match_threshold_given", False):
            self.match_threshold_var.set(
                parameters.match_threshold_text(parsed.album_match_threshold)
            )
        if getattr(parsed, "purge_given", False):
            self.purge_var.set(bool(parsed.purge))
        if getattr(parsed, "recursive_given", False):
            self.recursive.set(bool(parsed.recursive))

        # Universal CLI handling
        cli_handler = UniversalCLIHandler(self)
        should_auto_start = cli_handler.apply_cli_args(
            parsed,
            folder_var=self.folder_path,
            auto_start_func=self.start_thread,
            apply_app_specific=False,
        )

        # Auto-start if instructed by Master Driver (schedule after mainloop starts)
        if should_auto_start:
            self.root.after(0, self.start_thread)

    # ── Presets ───────────────────────────────────────────────────────────────

    def _migrate_legacy_presets(self) -> None:
        """Import a pre-2.5.0 ``presets.json`` once, then rename it.

        The shared store wins when it already holds presets, so a user who has
        saved a preset since upgrading never sees an old file reappear after
        deleting everything; the legacy file is renamed rather than removed, so
        its contents stay available for manual recovery.
        """
        legacy = LEGACY_PRESETS_PATH
        if not legacy.is_file() or suite_config.list_presets(TOOL_ID):
            return
        try:
            with open(legacy, "r", encoding="utf-8") as f:
                stored = json.load(f)
        except (json.JSONDecodeError, OSError):
            logger.warning("Could not read legacy presets from %s", legacy)
            return
        if not isinstance(stored, dict):
            return
        imported = 0
        for name, settings in stored.items():
            if isinstance(settings, dict):
                suite_config.save_preset(TOOL_ID, str(name), settings)
                imported += 1
        try:
            legacy.replace(legacy.with_name(legacy.name + ".migrated"))
        except OSError:
            logger.warning("Could not rename legacy presets %s", legacy)
        logger.info(
            "Migrated %d album-art preset(s) from %s to the suite config",
            imported,
            legacy,
        )

    def _on_save_preset(self) -> None:
        """Ask for a name with the shared dialog and store the current settings."""
        if self._preset_combo is None:
            return
        save_preset_dialog(self._preset_combo, self.store_preset)

    def _on_delete_preset(self) -> None:
        """Confirm with the shared prompt and remove the selected preset."""
        if self._preset_combo is None:
            return
        delete_preset_action(self._preset_combo, self.remove_preset)

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse_folder(self) -> None:
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )

    def _open_folder(self) -> None:
        """Open the source folder since Album Art Sync processes files in-place."""
        self._open_source_folder_standard()

    def _cancel_operation(self) -> None:
        self._cancel_requested = True
        self._add_log("[User requested cancellation...]")
        self.cancel_btn.config(state=tk.DISABLED)

    def start_thread(self) -> None:
        if getattr(self, "_running", False) or not self.folder_path.get():
            return
        # Changed in 3.4.0: ask before a live run writes.
        if not self._live_write_confirmed():
            return
        # The run embeds artwork in place, so it claims the album before the
        # worker starts; a refusal leaves ``_running`` clear so Start works
        # again once the other run ends.
        if not self.claim_folder_run(self.folder_path.get(), "album-art"):
            return
        self._running = True
        self.file_listbox.delete(0, tk.END)
        self._log_entries = []
        # No report for this run yet: _maybe_auto_end marks only the report a
        # run writes, never the previous run's.
        self._log_path = ""
        self._cancel_requested = False
        self.cancel_btn.config(state=tk.NORMAL)
        self.start_btn.config(state=tk.DISABLED)
        self.notebook.select(self.processing_frame)
        # Snapshot every Tk variable on the main thread: _run_logic must not
        # call .get() off-thread (see its thread-safety note below).
        self._run_path = self.folder_path.get()
        self._run_mode = self.run_mode.get()
        self._run_embed_size = int(self.size_var.get())
        self._run_purge = self.purge_var.get()
        # Changed in 3.3.0: the two search settings are snapshotted here too,
        # because _run_logic may not read a Tk variable off the main thread.
        self._run_min_dim = int(self.min_dim_var.get())
        self._run_match_threshold = float(self.match_threshold_var.get())
        # Changed in 3.3.0: the scope is snapshotted with the other Tk inputs.
        # Changed in 4.1.0: no run-start bulk save writes preferences; the
        # window's write traces (W3-4) save only what the user changes.
        self._run_recursive = self.recursive.get()
        # Auto End's arming is a Tk read like the four above: _maybe_auto_end
        # runs on the worker, which may not call .get() on the checkbox.
        self._run_auto_end = self.auto_end_requested()
        # The shell owns the run's queue, its daemon thread and the poller; the
        # worker only ever puts messages on that queue.
        self._start_worker(self._run_logic, ())

    # ── Logging ────────────────────────────────────────────────────────────────
    #
    # Thread safety: every helper below is called from the worker thread, so it
    # only appends to the plain in-memory list (what the log file is written
    # from) or puts a message on the run's queue. The shell's poller drains that
    # queue on the Tk thread and _dispatch_ui_message renders it, so the worker
    # never calls root.after (AGENTS.md, GUI Callback Contract). update_idletasks
    # is kept only to force a repaint -- it does not make cross-thread Tk access
    # safe.

    def _add_log(self, txt: str) -> None:
        """Append a line to the on-screen log and the in-memory log list."""
        self._log_entries.append(txt + "\n")
        self._ui_updates.put(("log", txt))

    def _append_log_line(self, txt: str) -> None:
        """Append one line to the Processing tab's file list (Tk thread only)."""
        self.file_listbox.insert(tk.END, txt)
        self.file_listbox.see(tk.END)
        self.root.update_idletasks()

    def _set_status(self, text: str) -> None:
        """Queue a status-label write for the Tk thread."""
        self._ui_updates.put(("status", text))

    def _apply_status(self, text: str) -> None:
        """Write the status label (must run on the main thread)."""
        self.overall_status.set(text)

    def _set_progress(self, value: int, maximum: int | None = None) -> None:
        """Queue a progress-bar write for the Tk thread."""
        self._ui_updates.put(("progress", value, maximum))

    def _apply_progress(self, value: int, maximum: int | None = None) -> None:
        """Write the progress bar (must run on the main thread)."""
        if maximum is None:
            self.progress.config(value=value)
        else:
            self.progress.config(value=value, maximum=maximum)

    def _set_stats(self, processed: int, total: int, *, dry_run: bool = False) -> None:
        """Queue a stats-line write for the Tk thread."""
        self._ui_updates.put(("stats", processed, total, dry_run))

    def _apply_stats(self, processed: int, total: int, dry_run: bool = False) -> None:
        """Write the stats line (must run on the main thread)."""
        if dry_run:
            self.stats_label.config(
                text=f"Examined: {processed} / {total} (dry run, nothing written)"
            )
        else:
            self.stats_label.config(text=f"Processed: {processed} / {total}")

    def _show_result(
        self,
        text: str,
        *,
        files: int = 0,
        source: str = "",
        duration_secs: float = 0.0,
    ) -> None:
        """Queue the result message and the Results tab switch for the Tk thread."""
        self._ui_updates.put(("result", text, files, source, duration_secs))

    def _apply_result(
        self, text: str, files: int, source: str, duration_secs: float
    ) -> None:
        """Write the result widgets and select the results tab (main thread)."""
        minutes = int(duration_secs // 60)
        seconds = int(duration_secs % 60)
        self.completion_label.config(text=text)
        self.summary_label.config(
            text=f"Files: {files}\nArtwork source: {source or 'none'}"
        )
        self.time_label.config(text=f"Total Time: {minutes:02d}:{seconds:02d}")
        self.notebook.select(self.results_frame)

    def _restore_controls(self) -> None:
        """Queue the Start/Cancel reset for the Tk thread (see _apply_controls)."""
        self._ui_updates.put(("controls",))

    def _apply_controls(self) -> None:
        """Enable Start and disable Cancel (must run on the Tk thread)."""
        self.start_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)

    def _post_picker_request(self, callback: Callable[[], None]) -> None:
        """Queue the artwork picker's dialog for the Tk thread (worker side).

        The picker blocks until its dialog closes, so its request cannot be a
        message the poller renders like the others: the worker hands the dialog
        over under its own kind and waits on the dialog's event, which the Tk
        thread sets when the user answers.
        """
        self._ui_updates.put(("picker", callback))

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        """Render one queued worker message on the Tk thread."""
        kind = message[0]
        if kind == "log":
            self._append_log_line(message[1])
        elif kind == "status":
            self._apply_status(message[1])
        elif kind == "progress":
            self._apply_progress(message[1], message[2])
        elif kind == "stats":
            self._apply_stats(message[1], message[2], message[3])
        elif kind == "result":
            _, text, files, source, duration_secs = message
            self._apply_result(text, files, source, duration_secs)
        elif kind == "controls":
            self._apply_controls()
        elif kind == "auto_end":
            self.close_for_auto_end(delay_ms=message[1])
        elif kind == "picker":
            message[1]()

    # ── Thread-safe picker bridge ─────────────────────────────────────────────

    def _on_pick(self, items: list[Any], artist: str, engine: str) -> Optional[bytes]:
        """
        Called from the background thread whenever an API returns candidates.
        Delegates to PickerDialog.show_threadsafe(), which hands the dialog to
        this window's queue for the Tk thread and blocks here until the user
        responds; the worker never schedules on the root itself.
        """
        return self._picker.show_threadsafe(
            items, artist, engine, schedule=self._post_picker_request
        )

    # ── Background thread ─────────────────────────────────────────────────────

    @handle_audio_errors(reraise=False, context="art_sync_app_run")
    @releases_folder_run
    def _run_logic(self) -> None:
        """Resolve artwork and embed it, on a worker thread.

        Thread safety: this runs off the Tk main thread, so it must not touch
        a widget, call ``.get()`` on a Tk variable or schedule on the root. The
        inputs are snapshotted by ``start_thread`` on the main thread, and every
        UI write goes through the small ``_set_*``/``_show_*`` helpers above,
        which put a message on the run's queue for the shell's poller to render.
        """
        start = time.monotonic()
        path = self._run_path
        mode = self._run_mode
        self._add_log(f"--- SESSION START: {mode.upper()} ---")
        self._add_log(f"Directory: {path}")

        if not os.path.exists(path):
            self._add_log("Error: Directory does not exist")
            self._running = False
            self._restore_controls()
            return

        try:
            groups = discover_by_folder(
                path, SUPPORTED_EXTENSIONS, recursive=self._run_recursive
            )
        except OSError as exc:
            mapped = map_to_audio_error(exc)
            logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
            self._add_log(f"Error: {user_message_for(mapped)}")
            self._running = False
            self._restore_controls()
            return
        if not groups:
            self._add_log("Error: No supported audio files found in directory")
            self._running = False
            self._restore_controls()
            return

        multi = len(groups) > 1
        total_files = sum(len(names) for _, names in groups)
        self._add_log(f"Sub-folders: {'yes' if self._run_recursive else 'no'}")
        # The stats line counts this run from the moment the folder is read, so
        # it shows the file total through the artwork search as well.  A dry run
        # writes nothing, so its line counts files examined, not processed.
        self._set_stats(0, total_files, dry_run=mode == "Dry Run")

        # The search settings were snapshotted from the tab's sliders when the
        # run started, so the worker never reads a Tk variable (3.3.0).
        min_dim = self._run_min_dim
        match_threshold = self._run_match_threshold

        processed = 0
        skipped = 0
        examined = 0
        warnings = 0
        found_any = False
        sources: list[str] = []
        cancelled = False

        for folder, names in groups:
            label = (
                "."
                if os.path.abspath(folder) == os.path.abspath(path)
                else os.path.relpath(folder, path)
            )
            if multi:
                self._add_log(f"\nAlbum folder: {label}")

            # Read artist/album from this folder's first file.
            first_file = os.path.join(folder, names[0])
            try:
                artist, album = read_artist_album(first_file)
                album_artist = read_album_artist(first_file)
                lookup_artist = album_artist if album_artist else artist
            except Exception as exc:
                mapped = map_to_audio_error(exc)
                logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
                if not multi:
                    self._add_log(
                        f"Error reading file metadata:"
                        f" {user_message_for(map_to_audio_error(exc))}"
                    )
                    self._running = False
                    self._restore_controls()
                    return
                self._add_log(f"[SKIP FOLDER] {label}: {user_message_for(mapped)}")
                skipped += len(names)
                examined += len(names)
                continue

            self._add_log(f"Album: {lookup_artist} - {album}")
            # Never raises: an unreadable/untagged file yields an empty dict.
            album_mbid = read_musicbrainz_ids(first_file).get("MUSICBRAINZ_ALBUMID", "")
            if album_mbid:
                self._add_log(f"MusicBrainz release ID: {album_mbid}")
            if not multi:
                self._add_log(f"Files: {len(names)} audio file(s)")
            self._add_log("")

            try:
                img_raw, source_used = self._resolve_album(
                    lookup_artist, album, album_mbid, min_dim, match_threshold
                )
            except Exception as exc:
                mapped = map_to_audio_error(exc)
                logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
                if not multi:
                    self._add_log("\nCRITICAL ERROR: " + user_message_for(mapped))
                    self._show_result(
                        "Error - See Log",
                        files=total_files,
                        source="",
                        duration_secs=time.monotonic() - start,
                    )
                    self._maybe_auto_end(delay_ms=3000)
                    self._running = False
                    self._restore_controls()
                    return
                self._add_log(f"[SKIP FOLDER] {label}: {user_message_for(mapped)}")
                skipped += len(names)
                examined += len(names)
                continue

            if self._cancel_requested:
                cancelled = True
                self._add_log("\n--- CANCELLED BY USER ---")
                break

            if img_raw:
                found_any = True
                success = self._apply_folder(
                    folder, names, img_raw, source_used, mode, examined, total_files
                )
                if success:
                    processed += len(names)
                    sources.append(source_used or "")
                else:
                    warnings += 1
            else:
                self._add_log("\n✗ No artwork was found or selected")
                if multi:
                    skipped += len(names)
            examined += len(names)

        joined = ", ".join(dict.fromkeys(source for source in sources if source))
        outcome = self._run_outcome(
            cancelled=cancelled,
            warnings=warnings,
            skipped=skipped,
            found_any=found_any,
            sources=sources,
        )
        if outcome.startswith("Sync Complete"):
            self._add_log("\n✓ Artwork sync completed successfully")
        elif outcome == "Partial Success - Check Log":
            self._add_log("\n⚠ Artwork sync completed with warnings")

        self._show_result(
            outcome,
            files=total_files,
            source=joined,
            duration_secs=time.monotonic() - start,
        )

        if not cancelled and not self._cancel_requested:
            self._write_run_report(
                folder=path,
                files=total_files,
                source=joined,
                outcome=outcome,
                duration_secs=time.monotonic() - start,
                subfolders=self._run_recursive,
                folders=len(groups),
            )
            self._add_log(f"\n✓ Log saved: {self._log_path}")
        self._maybe_auto_end()

        self._running = False
        self._restore_controls()

    @staticmethod
    def _run_outcome(
        *,
        cancelled: bool,
        warnings: int,
        skipped: int,
        found_any: bool,
        sources: list[str],
    ) -> str:
        """Name one run's result from what its folders did."""
        if cancelled:
            return "Operation Cancelled"
        if warnings or skipped or (found_any and not sources):
            return "Partial Success - Check Log"
        if sources:
            named = dict.fromkeys(source for source in sources if source)
            return f"Sync Complete via {', '.join(named)}"
        return "No Artwork Found"

    def _resolve_album(
        self,
        artist: str,
        album: str,
        album_mbid: str,
        min_dim: int,
        threshold: float,
    ) -> tuple[bytes | None, str | None]:
        """Look one folder's album up; the caller reports a raised failure."""
        self._set_status("Searching for artwork...")
        return source_resolver.resolve(
            artist=artist,
            album=album,
            fanart_config=self._app_config.get("fanart", {}),
            min_art_dimension=min_dim,
            album_match_threshold=threshold,
            log=self._add_log,
            cancel_flag=lambda: self._cancel_requested,
            on_pick=self._on_pick,
            album_mbid=album_mbid,
        )

    def _apply_folder(
        self,
        folder: str,
        names: list[str],
        img_raw: bytes,
        source_used: str | None,
        mode: str,
        examined: int,
        total_files: int,
    ) -> bool:
        """Write one folder's artwork and report whether the write succeeded."""
        self._add_log(f"\n✓ Artwork retrieved from {source_used}")
        self._set_status("Applying artwork...")
        applier_mode = "Dry Run" if mode == "Dry Run" else "Update Artwork"
        self._set_progress(examined, total_files)

        def _on_file_progress(i: int) -> None:
            self._set_progress(examined + i, total_files)
            self._set_stats(examined + i, total_files)

        with active_batch("album_art_sync", "tag_edit"):
            success = bool(
                apply_artwork(
                    path=folder,
                    files=names,
                    img_raw=img_raw,
                    mode=applier_mode,
                    embed_size=self._run_embed_size,
                    purge=self._run_purge,
                    log=self._add_log,
                    cancel_flag=lambda: self._cancel_requested,
                    on_file_progress=_on_file_progress,
                )
            )

        if applier_mode == "Dry Run":
            # A dry run writes nothing, so the applier reports no per-file
            # ticks; it still examined the whole list, and the line says so
            # rather than freezing at the start.
            self._set_stats(examined + len(names), total_files, dry_run=True)
        return success

    def _write_run_report(
        self,
        *,
        folder: str,
        files: int,
        source: str,
        outcome: str,
        duration_secs: float,
        subfolders: bool = False,
        folders: int = 1,
    ) -> None:
        """Serialise the run report View Log opens; a failed write is logged."""
        minutes = int(duration_secs // 60)
        seconds = int(duration_secs % 60)
        summary = [
            "",
            "=" * 60,
            "SUMMARY:",
            f"Directory: {folder}",
            f"Sub-folders: {'yes' if subfolders else 'no'}",
            *([f"Folders: {folders}"] if folders > 1 else []),
            f"Files examined: {files}",
            f"Artwork source: {source or 'none'}",
            f"Outcome: {outcome or 'none'}",
            f"Time: {minutes:02d}:{seconds:02d}",
        ]
        self._log_path = os.path.join(folder, "art_sync_log.txt")
        try:
            with open(self._log_path, "w", encoding="utf-8") as handle:
                for line in [*self._log_entries, *summary]:
                    handle.write(line if line.endswith("\n") else line + "\n")
        except OSError as exc:
            logger.error(
                "Failed to write log '%s': %s", self._log_path, exc, exc_info=True
            )

    def _maybe_auto_end(self, delay_ms: int = AUTO_END_CLOSE_MS) -> None:
        """Show the Auto End sentence in the log, then close through the shell.

        The run this ends is on the worker thread, so the arming decision is
        the one ``start_thread`` snapshotted on the Tk thread - never a second
        read of the checkbox. The sentence is queued with the other log lines
        and the close is queued with it, because the shell marking the report
        and scheduling the destroy are both Tk-thread work; a cancelled or
        failed run wrote no report, so nothing is marked.
        """
        if not self._run_auto_end:
            return
        self._add_log(f"\n[{auto_end_sentence(delay_ms)}]")
        self._ui_updates.put(("auto_end", delay_ms))
