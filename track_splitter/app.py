# Changed in 4.1.0: the Setup rows come from Track Splitter's one parameter
# definition, and the window restores and saves all seven shared preferences
# (PLAN_2026-12-26_parameter_consistency.md W2-1).
# Changed in 4.1.0: traces attach after CLI arguments apply, so explicit
# launcher values stay run-only instead of persisting at run start.
# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
"""app.py — the Track Splitter window.

The shell (Help bar, notebook, Processing and Results tabs) comes from
``audio_suite_shared.suite_app.SuiteApp``; this module supplies the Setup tab,
the run, and the three callback seams.  The run happens on a worker thread and
hands every result to the Tk thread through a ``SimpleQueue``: a worker thread
that called ``root.after`` (or any widget method) would raise on 3.14 and leave
the window waiting for a result that never arrives.

Changed in 2.5.0: new module (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E4).

Changed in 2.9.0: the Tk poller is the shared event_pump.pump_events (B1).

Changed in 3.3.0: the start button packs to the bottom of the Setup tab
(``side=tk.BOTTOM``), below every option and the splitting explanation, instead
of above it.  The three numeric settings are sliders, each printing its value
above the track and its accepted range to the right.
"""
# Changed in 3.3.1: the Setup tab says what a run does.
# Changed in 3.5.1: the boundary explanation becomes a Guide link (Phase 5).

from __future__ import annotations

import logging
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any

from audio_suite_shared import styles, suite_config, ui_common
from audio_suite_shared.cli_helpers import was_launched_from_driver
from audio_suite_shared.event_pump import pump_events
from audio_suite_shared.exceptions import AudioConfigValueError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.parameter_spec import canonical_slider_text
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from audio_suite_shared.ui_rows import spec_choice_row, spec_slider_row
from track_splitter.core import parameters
from track_splitter.core.models import SplitSettings
from track_splitter.core.naming import pattern_error
from track_splitter.core.splitter import run_split

from .utils import cli_args, config

logger = logging.getLogger(__name__)

LIVE_MODE = "Live Update"
DRY_MODE = "Dry Run"
RUN_MODES = (LIVE_MODE, DRY_MODE)


class TrackSplitterApp(SuiteApp):
    """Split recordings into tracks at their silent gaps."""

    title = "Track Splitter"
    window_key = "track_splitter_window"
    program_name = "track_splitter"
    guide_name = "Track_Splitter_User_Guide.docx"
    completion_text = "Split Complete!"

    def __init__(
        self,
        root: tk.Tk,
        *,
        directory: str = "",
        output_dir: str | None = None,
        min_silence: str = "",
        silence_db: str = "",
        min_track: str = "",
        boundary: str = "",
        naming: str = "",
        cue: bool | None = None,
        dry_run: bool = False,
    ) -> None:
        self.folder_path = tk.StringVar(value=suite_config.load_last_directory())
        self.output_path = tk.StringVar(value=config.load_output_dir())
        self.min_silence = tk.StringVar(value=config.load_min_silence())
        self.silence_db = tk.StringVar(value=config.load_silence_db())
        self.min_track = tk.StringVar(value=config.load_min_track())
        self.boundary_label = tk.StringVar(
            value=parameters.boundary_label(config.load_boundary())
        )
        self.naming = tk.StringVar(value=config.load_naming())
        self.write_cue = tk.BooleanVar(value=config.load_cue())
        self.naming_caption: tk.Label | None = None
        self.run_mode = tk.StringVar(value=LIVE_MODE)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)

        self.controls_panel: DriverControlsPanel | None = None
        self._launched_from_driver = was_launched_from_driver()
        self._events: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()
        self._thread: threading.Thread | None = None
        self._poll_id: str = ""
        self._closing = False

        self._apply_cli_args(
            directory=directory,
            output_dir=output_dir,
            min_silence=min_silence,
            silence_db=silence_db,
            min_track=min_track,
            boundary=boundary,
            naming=naming,
            cue=cue,
            dry_run=dry_run,
        )
        super().__init__(root)
        self._persist_preferences()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if self.folder_path.get() and self._launched_from_driver:
            self.root.after(500, self._start_split)

    def _persist_preferences(self) -> None:
        """Save each shared setting when the user changes it."""
        self.output_path.trace_add(
            "write", lambda *_a: config.save_output_dir(self.output_path.get())
        )
        self.min_silence.trace_add(
            "write", lambda *_a: config.save_min_silence(self.min_silence.get())
        )
        self.silence_db.trace_add(
            "write", lambda *_a: config.save_silence_db(self.silence_db.get())
        )
        self.min_track.trace_add(
            "write", lambda *_a: config.save_min_track(self.min_track.get())
        )
        self.boundary_label.trace_add(
            "write",
            lambda *_a: config.save_boundary(
                parameters.BOUNDARY.to_stored(self.boundary_label.get())
                or str(parameters.BOUNDARY.default)
            ),
        )
        self.naming.trace_add(
            "write", lambda *_a: config.save_naming(self.naming.get())
        )
        self.write_cue.trace_add(
            "write", lambda *_a: config.save_cue(bool(self.write_cue.get()))
        )

    def _apply_cli_args(
        self,
        *,
        directory: str,
        output_dir: str | None,
        min_silence: str,
        silence_db: str,
        min_track: str,
        boundary: str,
        naming: str,
        cue: bool | None,
        dry_run: bool,
    ) -> None:
        """Pre-fill the window from the Master Driver / launcher arguments.

        Runs before the shell builds the tabs, so every widget is constructed
        from the value it will show rather than corrected afterwards.  An
        omitted argument leaves the saved shared preference in place.
        """
        if directory:
            self.folder_path.set(directory)
        if output_dir is not None:
            self.output_path.set(output_dir)
        for var, spec, value in (
            (self.min_silence, parameters.MIN_SILENCE, min_silence),
            (self.silence_db, parameters.SILENCE_DB, silence_db),
            (self.min_track, parameters.MIN_TRACK, min_track),
        ):
            if value:
                var.set(canonical_slider_text(spec, value))
        if boundary and parameters.BOUNDARY.to_display(boundary) is not None:
            self.boundary_label.set(parameters.boundary_label(boundary))
        if naming:
            self.naming.set(naming)
        if cue is not None:
            self.write_cue.set(cue)
        if dry_run:
            self.run_mode.set(DRY_MODE)

    # ── Setup tab ─────────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the folder pickers, the gap settings and the start button."""
        frame = tk.Frame(parent, padx=30, pady=20, bg=styles.BG_WHITE)
        frame.pack(expand=True, fill="both")

        tk.Label(
            frame,
            text=self.title,
            font=styles.FONT_TITLE,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(pady=(0, 16))

        panel = DriverControlsPanel(
            frame,
            source_var=self.folder_path,
            mode_var=self.run_mode,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            on_browse=self._browse,
            modes=RUN_MODES,
        )
        panel.pack(fill="x", pady=(0, 12))
        panel.set_driven(self._launched_from_driver)
        self.controls_panel = panel

        self._build_output_row(frame)
        self._build_settings_row(frame)

        tk.Checkbutton(
            frame,
            text=parameters.CUE.label,
            variable=self.write_cue,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(0, 6))

        self.start_btn = tk.Button(
            frame,
            text="Split Tracks",
            command=self._start_split,
            font=styles.FONT_BUTTON,
            bg=styles.get_main(),
            fg="white",
            relief="flat",
            padx=12,
        )
        # Changed in 3.3.0: bottom-packed, so the launch button comes after
        # every option and the explanation below it.
        self.start_btn.pack(side=tk.BOTTOM, anchor="w", pady=(6, 10))

        ui_common.GuideLink(
            frame,
            "track_splitter.boundary",
            text="Guide: Boundary Rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

    def _build_output_row(self, parent: tk.Frame) -> None:
        """Emit the output-folder row and its shared optional hint."""
        row = tk.Frame(parent, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=2)
        tk.Label(
            row,
            text=parameters.OUTPUT_DIR.label,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=22,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=self.output_path,
            width=42,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            row,
            text="Browse",
            command=self._browse_output,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            relief="flat",
            padx=6,
        ).pack(side=tk.LEFT)
        tk.Label(
            parent,
            text=parameters.OUTPUT_DIR_HINT,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
            justify=tk.LEFT,
            wraplength=760,
        ).pack(fill="x", pady=(0, 4))

    def _build_settings_row(self, parent: tk.Frame) -> None:
        """Emit the threshold, length, boundary and naming controls."""
        spec_slider_row(
            parent, parameters.MIN_SILENCE, self.min_silence, label_width=22
        )
        spec_slider_row(parent, parameters.SILENCE_DB, self.silence_db, label_width=22)
        spec_slider_row(parent, parameters.MIN_TRACK, self.min_track, label_width=22)
        spec_choice_row(
            parent,
            parameters.BOUNDARY,
            self.boundary_label,
            label_width=22,
            combo_width=30,
        )

        row = tk.Frame(parent, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(2, 0))
        tk.Label(
            row,
            text=parameters.NAMING.label,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=22,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=self.naming,
            width=30,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)
        self.naming_caption = tk.Label(
            parent,
            text=parameters.naming_caption(self.naming.get()),
            font=styles.FONT_CAPTION,
            fg=styles.COLOR_ERROR,
            bg=styles.BG_WHITE,
            anchor="w",
            justify=tk.LEFT,
            wraplength=760,
        )
        self.naming_caption.pack(fill="x", pady=(0, 8))
        self.naming.trace_add("write", self._refresh_naming_caption)

    def _refresh_naming_caption(self, *_args: object) -> None:
        """Show the required or invalid naming-pattern caption."""
        if self.naming_caption is not None:
            self.naming_caption.config(
                text=parameters.naming_caption(self.naming.get())
            )

    # ── Actions ───────────────────────────────────────────────────────────────

    def _browse(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.folder_path.get() or "")
        if folder:
            self.folder_path.set(folder)
            suite_config.save_last_directory(folder)

    def _browse_output(self) -> None:
        folder = filedialog.askdirectory(
            title=parameters.OUTPUT_DIR_DIALOG_TITLE,
            initialdir=self.output_path.get() or "",
        )
        if folder:
            self.output_path.set(folder)

    def _settings(self) -> SplitSettings:
        """Build the run's settings from the widgets.

        Raises:
            ValueError: A numeric field is not a number.
            AudioConfigValueError: The naming pattern is unusable.
        """
        naming_pattern = self.naming.get().strip()
        naming_error = pattern_error(naming_pattern)
        if naming_error:
            raise AudioConfigValueError(naming_error)
        return SplitSettings(
            min_silence_ms=int(self.min_silence.get().strip()),
            silence_db=float(self.silence_db.get().strip()),
            min_track_ms=int(self.min_track.get().strip()),
            boundary=parameters.BOUNDARY.to_stored(self.boundary_label.get())
            or str(parameters.BOUNDARY.default),
            naming_pattern=naming_pattern,
            write_cue=self.write_cue.get(),
        )

    def _start_split(self) -> None:
        """Validate the widgets, then hand the run to a worker thread."""
        path = self.folder_path.get().strip()
        if not path or not os.path.isdir(path):
            messagebox.showwarning(
                "Invalid Folder", "Please select a valid source folder."
            )
            return
        try:
            settings = self._settings()
        except ValueError:
            messagebox.showwarning(
                "Invalid Setting", "The length and level fields must be numbers."
            )
            return
        except AudioConfigValueError as exc:
            messagebox.showwarning("Invalid Setting", exc.message)
            return

        if self._thread is not None and self._thread.is_alive():
            return
        # Changed in 3.4.0: ask before a live split writes tracks.
        if not self._live_write_confirmed(is_live=self.run_mode.get() != DRY_MODE):
            return
        self.start_btn.config(state="disabled", text="Splitting...")
        self.progress["mode"] = "determinate"
        self.progress["value"] = 0
        self.progress["maximum"] = 1
        self.stats_label.config(text="Splitting...")
        dry_run = self.run_mode.get() == DRY_MODE
        self._thread = threading.Thread(
            target=self._worker,
            args=(path, self.output_path.get().strip() or None, settings, dry_run),
            daemon=True,
        )
        self._thread.start()
        self._poll_events()

    def _worker(
        self,
        path: str,
        output_dir: str | None,
        settings: SplitSettings,
        dry_run: bool,
    ) -> None:
        """Run the split off the Tk thread; never touch a widget here."""
        try:
            run_split(
                path,
                output_dir=output_dir,
                settings=settings,
                dry_run=dry_run,
                on_progress=self._on_progress,
                on_complete=self._on_complete,
                on_error=self._on_error,
            )
        except Exception as exc:  # noqa: BLE001 - surfaced in the window, never lost
            self._events.put(("fatal", exc))

    # ── Callback seams ────────────────────────────────────────────────────────

    def _on_progress(self, **payload: Any) -> None:
        """Queue one progress payload for the Tk thread."""
        self._events.put(("progress", payload))

    def _on_complete(
        self,
        *,
        total: int,
        processed: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        **_extra: Any,
    ) -> None:
        """Queue the completion payload for the Tk thread.

        The five counters are declared because the poller displays every one of
        them; the tool's own fields (``tracks``, ``files_written``,
        ``output_dir``) ride the catch-all so a payload that grows cannot raise
        inside the callback.
        """
        self._events.put(
            (
                "complete",
                {
                    "total": total,
                    "processed": processed,
                    "skipped": skipped,
                    "errors": errors,
                    "duration_secs": duration_secs,
                    **_extra,
                },
            )
        )

    def _on_error(self, message: str) -> None:
        """Queue a run-failure message for the Tk thread."""
        self._events.put(("error", message))

    # ── Tk-thread poller ──────────────────────────────────────────────────────

    def _poll_events(self) -> None:
        """Apply every queued worker result, then re-arm while it still runs."""
        self._poll_id = pump_events(
            self.root,
            self._events,
            self._dispatch,
            is_active=lambda: not self._closing,
            is_running=lambda: self._thread is not None and self._thread.is_alive(),
            next_tick=self._poll_events,
        )

    def _dispatch(self, item: tuple[str, Any]) -> None:
        """Render one queued ``(kind, payload)`` on the Tk thread."""
        kind, payload = item
        if kind == "progress":
            self.render_progress(
                processed=int(payload.get("processed", 0)),
                total=int(payload.get("total", 0)),
                display_text=str(payload.get("display_text", "")),
            )
            processed = payload.get("processed", 0)
            total = payload.get("total", 0)
            self.stats_label.config(
                text=(
                    f"Files: {processed}/{total} | Errors: {payload.get('errors', 0)}"
                )
            )
        elif kind == "complete":
            self._finish(payload)
        else:
            self._failed(payload if isinstance(payload, str) else str(payload))

    def _finish(self, payload: dict[str, Any]) -> None:
        """Render a finished run on the Results tab."""
        self.start_btn.config(state="normal", text="Split Tracks")
        tracks = payload.get("tracks", 0)
        written = payload.get("files_written", 0)
        self.progress["value"] = self.progress["maximum"]
        self.summary_label.config(
            text=(
                f"Files: {payload.get('total', 0)}\n"
                f"Tracks: {tracks}\n"
                f"Written: {written}\n"
                f"Errors: {payload.get('errors', 0)}"
            )
        )
        self.render_completion(
            duration_secs=float(payload.get("duration_secs", 0.0)),
            output_dir=str(payload.get("output_dir", "")),
        )
        if self.auto_end_var.get():
            self.root.after(1500, self.root.destroy)

    def _failed(self, message: str) -> None:
        """Show a run failure and re-enable the start button."""
        self.start_btn.config(state="normal", text="Split Tracks")
        self.stats_label.config(text="Split failed.")
        messagebox.showerror("Split Error", message)

    def _on_close(self) -> None:
        """Stop the poller, then close the window."""
        self._closing = True
        if self._poll_id:
            self.root.after_cancel(self._poll_id)
            self._poll_id = ""
        self.root.destroy()


def main() -> None:
    """Parse the launcher argv, pre-fill the window and enter the mainloop."""
    from audio_suite_shared.styles import bootstrap_theme

    args = parse_cli_args(cli_args.parse)
    root = tk.Tk()
    bootstrap_theme()
    TrackSplitterApp(
        root,
        directory=args.folder_path,
        output_dir=args.output_dir if args.output_dir_given else None,
        min_silence=args.min_silence,
        silence_db=args.silence_db,
        min_track=args.min_track,
        boundary=args.boundary if args.boundary_given else "",
        naming=args.naming if args.naming_given else "",
        cue=args.cue if args.cue_given else None,
        dry_run=(not args.live_mode) if getattr(args, "mode_given", False) else False,
    )
    root.mainloop()
