# Changed in 4.1.0: the Setup rows come from Channel Tools' one parameter
# definition, and the window restores and saves all five shared preferences
# (PLAN_2026-12-26_parameter_consistency.md CT-3, CT-5).
# Changed in 4.1.0: traces attach after CLI arguments apply, so explicit
# launcher values stay run-only instead of persisting at run start.
# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window; *Include subfolders* links
# to its Setup Tab guide section.
# Changed in 3.5.1: the in-place rules explanation becomes a Guide link
# (Phase 5).
# Changed in 3.2.0: the saved sub-folder scope and its worker hand-off (REC-2).
# Changed in 3.3.0: the Setup tab reads control strip, the run-wide
# *Include subfolders* switch, the operation rows, the explanation and the
# start button, which packs to the bottom (`side=tk.BOTTOM`).
"""app.py — the Channel Tools window.

The shell (Help bar, notebook, Processing and Results tabs) comes from
``audio_suite_shared.suite_app.SuiteApp``; this module supplies the Setup tab,
the run and the three callback seams.  The run happens on a worker thread and
hands every result to the Tk thread through a ``SimpleQueue``: a worker thread
that called ``root.after`` (or any widget method) would raise on 3.14 and leave
the window waiting for a result that never arrives.

Changed in 2.5.0: new module (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E6).

Changed in 2.9.0: the Tk poller is the shared event_pump.pump_events (B1).

Changed in 3.1.0: the operation list gains the documented ITU-R BS.775 surround
fold (``downmix_bs775``), so a 5.1 source is folded by a rule the user chose
rather than refused outright (F-M3 phase 1).

Changed in 3.3.0: the stereo width is a slider showing its value above the
track and its accepted 0-400 percent range to the right, instead of a typed
field.
"""
# Changed in 3.3.1: the Setup tab says what a run does.

from __future__ import annotations

import logging
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from audio_suite_shared import channel_ops, styles, suite_config, ui_common

# Changed in 3.4.0: the GUI run records its in-place writes for Undo This Run.
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_helpers import was_launched_from_driver
from audio_suite_shared.event_pump import pump_events
from audio_suite_shared.exceptions import AudioConfigValueError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from audio_suite_shared.ui_rows import (
    spec_choice_row,
    spec_slider_row,
)

from .core import parameters
from .core.models import ChannelSettings
from .core.processor import REPORT_NAMES, UNDO_OPERATION, run_channels
from .utils import cli_args, config

logger = logging.getLogger(__name__)

LIVE_MODE = "Live Update"
DRY_MODE = "Dry Run"
RUN_MODES = (LIVE_MODE, DRY_MODE)


class ChannelToolsApp(SuiteApp):
    """Apply one channel operation to every file in a folder, in place."""

    title = "Channel Tools"
    window_key = "channel_tools_window"
    program_name = "channel_tools"
    guide_name = "Channel_Tools_User_Guide.docx"
    completion_text = "Channel Edit Complete!"

    def __init__(
        self,
        root: tk.Tk,
        *,
        directory: str = "",
        operation: str = "",
        width: str = "",
        source_channel: str = "",
        invert_target: str = "",
        dry_run: bool = False,
        auto_start: bool = False,
        recursive: bool | None = None,
    ) -> None:
        self.folder_path = tk.StringVar(value=suite_config.load_last_directory())
        self.run_mode = tk.StringVar(value=LIVE_MODE)
        # The driver's Auto Start decides whether this launch runs by itself;
        # the panel shows the inherited state rather than its own default.
        self.auto_start_var = tk.BooleanVar(value=auto_start)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        self.operation_label = tk.StringVar(
            value=parameters.operation_label(operation or config.load_operation())
        )
        self.width_percent = tk.StringVar(value=config.load_width())
        self.channel_label = tk.StringVar(
            value=parameters.source_channel_label(config.load_source_channel())
        )
        self.invert_label = tk.StringVar(
            value=parameters.invert_target_label(config.load_invert_target())
        )
        self.rule_label: tk.Label | None = None
        self.recursive = tk.BooleanVar(
            value=config.load_recursive() if recursive is None else recursive
        )
        self._run_recursive = self.recursive.get()

        self.controls_panel: DriverControlsPanel | None = None
        self._launched_from_driver = was_launched_from_driver()
        self._auto_start = auto_start
        self._events: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()
        self._thread: threading.Thread | None = None
        self._poll_id: str = ""
        self._closing = False

        self._apply_cli_args(
            directory=directory,
            operation=operation,
            width=width,
            source_channel=source_channel,
            invert_target=invert_target,
            dry_run=dry_run,
            recursive=recursive,
        )
        super().__init__(root)
        self._persist_preferences()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_rule()
        if self._should_auto_run():
            self.root.after(500, self._start_channels)

    def _should_auto_run(self) -> bool:
        """Whether this launch starts the batch by itself.

        A Master Driver launch supplies the folder and the run mode, so it is
        not a reason to run: only a launch whose Auto Start was ticked (the
        ``--start`` handshake flag) runs on its own. Without this, a driver
        launch with Auto Start off applied the channels immediately instead of
        loading and waiting on Setup.

        Returns:
            True only when a folder is set, the process came from the driver
            and the handshake asked for Auto Start.
        """
        return bool(
            self.folder_path.get().strip()
            and self._launched_from_driver
            and self._auto_start
        )

    def _persist_preferences(self) -> None:
        """Save each shared setting when the user changes it."""
        self.operation_label.trace_add(
            "write",
            lambda *_a: config.save_operation(
                parameters.OPERATION.to_stored(self.operation_label.get())
                or channel_ops.DEFAULT_OPERATION
            ),
        )
        self.width_percent.trace_add(
            "write", lambda *_a: config.save_width(self.width_percent.get())
        )
        self.channel_label.trace_add(
            "write",
            lambda *_a: config.save_source_channel(
                parameters.SOURCE_CHANNEL.to_stored(self.channel_label.get())
                or str(parameters.SOURCE_CHANNEL.default)
            ),
        )
        self.invert_label.trace_add(
            "write",
            lambda *_a: config.save_invert_target(
                parameters.INVERT_TARGET.to_stored(self.invert_label.get())
                or str(parameters.INVERT_TARGET.default)
            ),
        )
        self.recursive.trace_add(
            "write", lambda *_a: config.save_recursive(bool(self.recursive.get()))
        )

    def _apply_cli_args(
        self,
        *,
        directory: str,
        operation: str,
        width: str,
        source_channel: str,
        invert_target: str,
        dry_run: bool,
        recursive: bool | None,
    ) -> None:
        """Pre-fill the window from the Master Driver / launcher arguments.

        Runs before the shell builds the tabs, so every widget is constructed
        from the value it will show rather than corrected afterwards.
        """
        if directory:
            self.folder_path.set(directory)
        if operation in OPERATIONS_IDS:
            self.operation_label.set(parameters.operation_label(operation))
        if width:
            self.width_percent.set(width)
        if source_channel in channel_ops.CHANNEL_SIDES:
            self.channel_label.set(parameters.source_channel_label(source_channel))
        if invert_target in channel_ops.INVERT_TARGETS:
            self.invert_label.set(parameters.invert_target_label(invert_target))
        if dry_run:
            self.run_mode.set(DRY_MODE)
        if recursive is not None:
            self.recursive.set(recursive)

    # ── Setup tab ─────────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the folder controls, the operation and Start."""
        frame = tk.Frame(parent, padx=30, pady=16, bg=styles.BG_WHITE)
        frame.pack(expand=True, fill="both")

        # Changed in 3.3.0: the launch button reserves the bottom strip before
        # any option claims space, so a short window clips an option rather
        # than losing the button.
        self.start_btn = tk.Button(
            frame,
            text="Apply Channels",
            command=self._start_channels,
            font=styles.FONT_BUTTON,
            bg=styles.get_main(),
            fg="white",
            relief="flat",
            padx=12,
        )
        self.start_btn.pack(side=tk.BOTTOM, anchor="w", pady=(2, 10))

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

        # Changed in 3.3.0: the scope switch is a run-wide option, so it packs
        # above the tool's own rows, directly under the control strip, and the
        # bottom-packed button below it.
        scope_row = tk.Frame(frame, bg=styles.BG_WHITE)
        scope_row.pack(fill="x", pady=2)
        tk.Checkbutton(
            scope_row,
            text=parameters.SCOPE.label,
            variable=self.recursive,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
        ).pack(side=tk.LEFT)
        ui_common.GuideLink(
            scope_row,
            "channel_tools.setup.recursive",
            text="Guide: Include Subfolders",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(10, 0))

        self._build_operation_row(frame)
        self._build_parameter_rows(frame)

        self.rule_label = tk.Label(
            frame,
            text="",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
            justify=tk.LEFT,
            wraplength=760,
        )
        self.rule_label.pack(fill="x", pady=(6, 8))
        for variable in (
            self.operation_label,
            self.width_percent,
            self.channel_label,
            self.invert_label,
        ):
            variable.trace_add("write", lambda *_args: self._refresh_rule())

        ui_common.GuideLink(
            frame,
            "channel_tools.setup.intro",
            text="Guide: In-place rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

    def _build_operation_row(self, parent: tk.Frame) -> None:
        """Emit the operation dropdown and its live rule line."""
        box = spec_choice_row(
            parent,
            parameters.OPERATION,
            self.operation_label,
            label_width=22,
            combo_width=52,
        )
        box.bind("<<ComboboxSelected>>", lambda _event: self._refresh_rule())

    def _build_parameter_rows(self, parent: tk.Frame) -> None:
        """Emit the width, source-channel and invert controls."""
        spec_slider_row(
            parent,
            parameters.WIDTH,
            self.width_percent,
            label_width=22,
        )
        spec_choice_row(
            parent,
            parameters.SOURCE_CHANNEL,
            self.channel_label,
            label_width=22,
            combo_width=16,
        )
        spec_choice_row(
            parent,
            parameters.INVERT_TARGET,
            self.invert_label,
            label_width=22,
            combo_width=16,
        )

    # ── Actions ───────────────────────────────────────────────────────────────

    def _browse(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.folder_path.get() or "")
        if folder:
            self.folder_path.set(folder)
            suite_config.save_last_directory(folder)

    def _settings(self) -> ChannelSettings:
        """Build the run's settings from the widgets.

        Raises:
            ValueError: The width is not a number.
            AudioConfigValueError: The request names no meaningful rule.
        """
        return ChannelSettings(
            operation=parameters.OPERATION.to_stored(self.operation_label.get())
            or channel_ops.DEFAULT_OPERATION,
            width_percent=float(self.width_percent.get().strip() or "100"),
            source_channel=parameters.SOURCE_CHANNEL.to_stored(self.channel_label.get())
            or str(parameters.SOURCE_CHANNEL.default),
            invert_target=parameters.INVERT_TARGET.to_stored(self.invert_label.get())
            or str(parameters.INVERT_TARGET.default),
        )

    def _refresh_rule(self) -> None:
        """Show the rule the current widgets describe, or why they describe none."""
        if self.rule_label is None:
            return
        try:
            text = self._settings().rule
        except ValueError:
            text = parameters.WIDTH_NUMBER_MESSAGE
        except AudioConfigValueError as exc:
            text = exc.message
        self.rule_label.config(text=text)

    def _start_channels(self) -> None:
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
                "Invalid Setting", "The width field must be a number."
            )
            return
        except AudioConfigValueError as exc:
            messagebox.showwarning("Invalid Setting", exc.message)
            return

        if self._thread is not None and self._thread.is_alive():
            return
        dry_run = self.run_mode.get() == DRY_MODE
        # Changed in 3.4.0: ask before a live run rewrites files.
        if not self._live_write_confirmed(is_live=not dry_run):
            return
        # Changed in 3.4.0: remember the undo batches that predate this run.
        self._undo_batch_id = None
        self._record_undo_baseline()
        self._run_recursive = self.recursive.get()
        self._refresh_rule()
        self._log_path = str(Path(folder) / REPORT_NAMES[dry_run])
        self.start_btn.config(state="disabled", text="Processing...")
        self.progress["mode"] = "determinate"
        self.progress["value"] = 0
        self.stats_label.config(text="Processing channels...")
        self._thread = threading.Thread(
            target=self._worker,
            args=(folder, settings, dry_run, self._run_recursive),
            daemon=True,
        )
        self._thread.start()
        self._poll_events()

    def _worker(
        self,
        folder: str,
        settings: ChannelSettings,
        dry_run: bool,
        recursive: bool,
    ) -> None:
        """Run the batch off the Tk thread; never touch a widget here."""
        try:
            # Changed in 3.4.0: a live run records byte snapshots in this batch.
            with active_batch("channel_tools", UNDO_OPERATION):
                run_channels(
                    folder,
                    settings=settings,
                    dry_run=dry_run,
                    recursive=recursive,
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
        them; the tool's own fields (``succeeded``, ``report``, ``rule``) ride
        the catch-all so a payload that grows cannot raise inside the callback.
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
        self.start_btn.config(state="normal", text="Apply Channels")
        self.progress["value"] = self.progress["maximum"]
        self.summary_label.config(
            text=(
                f"Files: {payload.get('total', 0)}\n"
                f"Changed: {payload.get('succeeded', 0)}\n"
                f"Unchanged: {payload.get('skipped', 0)}\n"
                f"Errors: {payload.get('errors', 0)}\n"
                f"Rule: {payload.get('rule', '')}"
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
        self.start_btn.config(state="normal", text="Apply Channels")
        self.stats_label.config(text="Channel edit failed.")
        messagebox.showerror("Channel Error", message)

    def _on_close(self) -> None:
        """Stop the poller, then close the window."""
        self._closing = True
        if self._poll_id:
            self.root.after_cancel(self._poll_id)
            self._poll_id = ""
        self.root.destroy()


#: The operation ids, in the order the combobox lists them.
OPERATIONS_IDS: tuple[str, ...] = channel_ops.OPERATION_IDS


def main() -> None:
    """Parse the launcher argv, pre-fill the window and enter the mainloop."""
    from audio_suite_shared.styles import bootstrap_theme

    args = parse_cli_args(cli_args.parse)
    root = tk.Tk()
    bootstrap_theme()
    channel_app_kwargs = {
        "directory": args.folder_path,
        "operation": args.operation if getattr(args, "operation_given", False) else "",
        "width": args.width,
        "source_channel": (
            args.source_channel if getattr(args, "source_channel_given", False) else ""
        ),
        "invert_target": (
            args.invert_target if getattr(args, "invert_target_given", False) else ""
        ),
        "dry_run": (
            not args.live_mode if getattr(args, "mode_given", False) else False
        ),
        # Changed in 2.7.0: the launch runs only when --start says so,
        # instead of any driver launch applying the folder (F-E6 follow-up).
        "auto_start": getattr(args, "auto_start", False),
        "recursive": (
            args.recursive if getattr(args, "recursive_given", False) else None
        ),
    }
    ChannelToolsApp(root, **channel_app_kwargs)
    root.mainloop()
