# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
"""app.py — the Pitch / Time window.

The shell (Help bar, notebook, Processing and Results tabs) comes from
``audio_suite_shared.suite_app.SuiteApp``; this module supplies the Setup tab,
the mode and its value, the run and the three callback seams.  The run happens
on a worker thread and hands every result to the Tk thread through a
``SimpleQueue``: a worker thread that called ``root.after`` (or any widget
method) would raise on 3.14 and leave the window waiting for a result that
never arrives.

Changed in 2.7.0: new module (PLAN_2026-11-03_2.7.0_feature_wave_3.md F-S4).
Changed in 2.7.0: the Tempo / Pitch row is labelled "Change:" rather than
"Mode:", which the run-mode row above it already used; two rows sharing one
word read as one control.

Changed in 2.9.0: the Tk poller is the shared event_pump.pump_events (B1).

Changed in 3.3.0: the start button packs to the bottom of the Setup tab
(``side=tk.BOTTOM``), below every option and the operation explanation, instead
of above it.  The tempo rate and pitch shift are sliders, each printing its
current value above the track and its accepted range to the right.
"""
# Changed in 3.3.1: the Setup tab says what a run does.
# Changed in 3.5.1: the mode and preservation explanation becomes a Guide link
# (Phase 5).
# Changed in 4.1.0: W4-12 builds the mode and slider rows from the shared
# parameter definition, seeds them from the shared saved store, keeps the live
# Setting caption window-only and applies launcher overrides for one run before
# the preference traces are installed.

from __future__ import annotations

import logging
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from audio_suite_shared import styles, suite_config, ui_common

# Changed in 3.4.0: the GUI run opens the undo batch Undo This Run reverts.
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_helpers import was_launched_from_driver
from audio_suite_shared.event_pump import pump_events
from audio_suite_shared.exceptions import AudioConfigValueError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from pitch_time.core.engine import (
    REPORT_NAMES,
    UNDO_OPERATION,
    discover,
    run_pitch_time,
)
from pitch_time.core.models import PitchTimeSettings

from .core import parameters
from .ui import rows as pitch_rows
from .utils import cli_args
from .utils import config as pitch_config

logger = logging.getLogger(__name__)

LIVE_MODE = "Live Update"
DRY_MODE = "Dry Run"
RUN_MODES = (LIVE_MODE, DRY_MODE)


class PitchTimeApp(SuiteApp):
    """Change a folder's tempo or pitch, writing each result beside its source."""

    title = "Pitch / Time"
    window_key = "pitch_time_window"
    program_name = "pitch_time"
    guide_name = "Pitch_Time_User_Guide.docx"
    completion_text = "Pitch / Time Complete!"

    def __init__(
        self,
        root: tk.Tk,
        *,
        parsed: cli_args.PitchTimeArgs | None = None,
    ) -> None:
        self.folder_path = tk.StringVar(value=suite_config.load_last_directory())
        # Changed in 4.1.0: W4-12 seeds all three settings from the shared
        # saved store before any launcher override is applied.
        self.transform_mode = tk.StringVar(value=pitch_config.load_mode())
        self.rate_var = tk.StringVar(value=pitch_config.load_rate())
        self.semitones_var = tk.StringVar(value=pitch_config.load_semitones())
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
        self._settings_label: tk.Label | None = None

        directory = ""
        overrides: dict[str, Any] = {}
        if parsed is not None:
            if parsed.run_mode_given:
                self.run_mode.set(LIVE_MODE if parsed.live_mode else DRY_MODE)
            if parsed.rate_given:
                overrides["rate"] = parsed.rate
            if parsed.semitones_given:
                overrides["semitones"] = parsed.semitones
            if parsed.semitones_given:
                overrides["mode"] = parameters.MODE_PITCH
            elif parsed.rate_given:
                overrides["mode"] = parameters.MODE_TEMPO
            if parsed.folder_path:
                directory = parsed.folder_path
            if parsed.auto_start:
                self.auto_start_var.set(True)
            if parsed.auto_end:
                self.auto_end_var.set(True)
            if parsed.clear_logs:
                self.clear_logs_var.set(True)
            if parsed.parallel_run:
                self.parallel_var.set(True)
        self._apply_run_values(overrides, directory=directory)

        super().__init__(root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Changed in 4.1.0: installed after the launcher overrides, so a launch
        # never saves the run-only values (W4-12).
        pitch_rows.trace_window_preferences(self)
        for spec in parameters.PARAMETERS:
            variable = getattr(self, parameters.WINDOW_VARIABLES[spec.key])
            variable.trace_add("write", self._on_setting_changed)
        self._update_settings_label()
        # Auto Start is the driver's choice, not a consequence of being
        # launched by it: a batch step passes `--start`.
        if self.folder_path.get() and self.auto_start_var.get():
            self.root.after(500, self._start_run)

    def _on_setting_changed(self, *_args: object) -> None:
        """Refresh the live Setting caption when a parameter changes."""
        self._update_settings_label()

    def _apply_run_values(self, values: dict[str, Any], *, directory: str = "") -> None:
        """Apply run-only overrides without saving them to the shared store.

        Called before the preference traces are installed, so opening the
        window or launching from the driver saves nothing (W4-12).
        """
        if directory:
            self.folder_path.set(directory)
        for spec in parameters.PARAMETERS:
            if spec.key not in values:
                continue
            variable = getattr(self, parameters.WINDOW_VARIABLES[spec.key])
            variable.set(parameters.normalize_value(spec.key, values[spec.key]))

    # ── Setup tab ─────────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the folder, the mode, its value and Start."""
        frame = tk.Frame(parent, padx=30, pady=16, bg=styles.BG_WHITE)
        frame.pack(expand=True, fill="both")

        tk.Label(
            frame,
            text=self.title,
            font=styles.FONT_TITLE,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(pady=(0, 12))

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
        panel.pack(fill="x", pady=(0, 10))
        panel.set_driven(self._launched_from_driver)
        self.controls_panel = panel

        pitch_rows.mode_row(
            frame,
            self.transform_mode,
            command=self._update_settings_label,
        )
        pitch_rows.slider_rows(
            frame,
            {"rate": self.rate_var, "semitones": self.semitones_var},
        )

        self._settings_label = tk.Label(
            frame,
            text="",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
        )
        self._settings_label.pack(fill="x", pady=(4, 6))

        self.start_btn = tk.Button(
            frame,
            text="Process Files",
            command=self._start_run,
            font=styles.FONT_BUTTON,
            bg=styles.get_main(),
            fg="white",
            relief="flat",
            padx=12,
        )
        # Changed in 3.3.0: bottom-packed, so the launch button comes after
        # every option and the explanation below it.
        self.start_btn.pack(side=tk.BOTTOM, anchor="w", pady=(4, 8))

        ui_common.GuideLink(
            frame,
            "pitch_time.overview_behaviour",
            text="Guide: How it works",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

    # ── Actions ───────────────────────────────────────────────────────────────

    def _browse(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.folder_path.get() or "")
        if folder:
            self.folder_path.set(folder)
            suite_config.save_last_directory(folder)

    def _settings(self) -> PitchTimeSettings:
        """Build the run's settings from the widgets.

        Raises:
            ValueError: A numeric field is not a number.
            AudioConfigValueError: The mode or a value is not one the engine
                can honour.
        """
        try:
            rate = float(self.rate_var.get().strip() or parameters.DEFAULT_RATE_TEXT)
            semitones = float(
                self.semitones_var.get().strip() or parameters.DEFAULT_SEMITONES_TEXT
            )
        except ValueError as exc:
            raise ValueError("The rate and semitones fields must be numbers.") from exc
        return PitchTimeSettings(
            mode=self.transform_mode.get(), rate=rate, semitones=semitones
        )

    def _update_settings_label(self) -> None:
        """Show the setting the run would use, and say when it changes nothing."""
        if self._settings_label is None:
            return
        try:
            settings = self._settings()
        except (ValueError, AudioConfigValueError) as exc:
            text = getattr(exc, "message", None) or str(exc)
            self._settings_label.config(text=text)
            return
        suffix = " (no change requested)" if settings.is_neutral else ""
        self._settings_label.config(text=f"Setting: {settings.description}{suffix}")

    def _start_run(self) -> None:
        """Validate the window, name the report, then run on a worker thread."""
        folder = self.folder_path.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning(
                "Invalid Folder", "Please select a valid source folder."
            )
            return
        try:
            settings = self._settings()
        except ValueError:
            messagebox.showwarning(
                "Invalid Setting", "The rate and semitones fields must be numbers."
            )
            return
        except AudioConfigValueError as exc:
            messagebox.showwarning("Invalid Setting", exc.message)
            return

        if self._thread is not None and self._thread.is_alive():
            return
        dry_run = self.run_mode.get() == DRY_MODE
        # Changed in 3.4.0: ask before a live run writes.
        if not self._live_write_confirmed(is_live=not dry_run):
            return
        # Remember the undo batches that predate this run.
        self._undo_batch_id = None
        self._record_undo_baseline()
        self._log_path = str(Path(folder) / REPORT_NAMES[dry_run])
        self.start_btn.config(state="disabled", text="Processing...")
        self.progress["mode"] = "determinate"
        self.progress["value"] = 0
        self.progress["maximum"] = max(len(discover(Path(folder))), 1)
        self.stats_label.config(text="Processing...")
        self._thread = threading.Thread(
            target=self._worker,
            args=(folder, settings, dry_run),
            daemon=True,
        )
        self._thread.start()
        self._poll_events()

    def _worker(self, folder: str, settings: PitchTimeSettings, dry_run: bool) -> None:
        """Run the batch off the Tk thread; never touch a widget here."""
        try:
            # Changed in 3.4.0: a live run records its results in this batch.
            with active_batch("pitch_time", UNDO_OPERATION):
                run_pitch_time(
                    folder,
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
        them; the tool's own fields (``written``, ``mode``, ``rate``,
        ``semitones``) ride the catch-all so a payload that grows cannot raise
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
            self.stats_label.config(
                text=(
                    f"Files: {payload.get('processed', 0)}"
                    f"/{payload.get('total', 0)}"
                    f" | Errors: {payload.get('errors', 0)}"
                )
            )
        elif kind == "complete":
            self._finish(payload)
        else:
            self._failed(payload if isinstance(payload, str) else str(payload))

    def _finish(self, payload: dict[str, Any]) -> None:
        """Render a finished run on the Results tab."""
        self.start_btn.config(state="normal", text="Process Files")
        self.progress["value"] = self.progress["maximum"]
        self.summary_label.config(
            text=(
                f"Files: {payload.get('total', 0)}\n"
                f"Written: {payload.get('written', 0)}\n"
                f"Skipped: {payload.get('skipped', 0)}\n"
                f"Errors: {payload.get('errors', 0)}"
            )
        )
        self.render_completion(
            duration_secs=float(payload.get("duration_secs", 0.0)),
            output_dir=self.folder_path.get().strip(),
        )
        if self.auto_end_var.get():
            self.root.after(1500, self.root.destroy)

    def _failed(self, message: str) -> None:
        """Show a run failure and re-enable the start button."""
        self.start_btn.config(state="normal", text="Process Files")
        self.stats_label.config(text="Processing failed.")
        messagebox.showerror("Pitch / Time Error", message)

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
    PitchTimeApp(root, parsed=args)
    root.mainloop()
