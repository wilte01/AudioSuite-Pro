# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
"""
app.py
StemSeparatorApp — thin orchestrator for the Stem Separator.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 2.1.0: the run mode is applied from the driver's argv before the
    missing-``folder_path`` early return.  A standalone utility launch hands
    over an empty positional slot, so ``--live`` was parsed and then dropped
    and the window opened in Dry Run.

Changed in 2.1.0: a live run whose Demucs install is missing no longer stops
    with an "install the ml extra" dialog.  The tool installs Demucs itself on
    first use (verified by an import in a fresh process) and continues, which
    is also the only thing that works when the window was started by an
    interpreter other than the one ``uv sync`` installed into.
Changed in 2.9.0: the progress tick is the shared mixin helper (C1).
Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2), so the shell
owns the Help bar and the Processing and Results tabs; the report now ends
with the SUMMARY block the shell's contract reads.

Changed in 3.2.0: the window holds the *Include subfolders* switch, snapshots
it on the Tk thread and mirrors a driver launch's own choice.

Changed in 3.7.0: the window holds all six stem switches, the two-stem switch
and the format, bit-depth and sample-rate choices; they reach the run
parameters and follow a driver launch (WP-6).

Changed in 4.1.0: all fifteen settings load from and trace-save to the shared
store, launcher flags apply only when given and never save, starting a run or
browsing no longer writes preferences, and ``main`` parses the launcher argv
through the shared helper before Tk starts (W4-5).
"""
# Changed in 3.3.1: the Setup tab says what a run does.

# Changed in 2.1.7: ASCII-only status output (R-14) - typography stays in
# comments and docs; a cp1252 console cannot encode these glyphs.

from __future__ import annotations

import logging
import os
import threading
import tkinter as tk
from queue import Queue
from tkinter import messagebox
from typing import Any, cast

from audio_suite_shared import optional_deps, suite_config, ui_common
from audio_suite_shared.cli_helpers import UniversalCLIHandler
from audio_suite_shared.constants import (
    DEFAULT_MAX_WORKERS,
    DEFAULT_RECURSIVE_SCAN,
)
from audio_suite_shared.exceptions import failure_reason
from audio_suite_shared.gpu_utils import status_line
from audio_suite_shared.suite_app import SuiteApp

from .core import demucs_engine, parameters
from .core.file_processor import run_stem_separation
from .core.models import (
    SIX_STEM_NAMES,
    StemSeparationParams,
    normalise_stems,
    selected_stems,
)
from .ui import rows as stem_rows
from .ui import setup_tab
from .utils import cli_args
from .utils import config as prefs

logger = logging.getLogger(__name__)

TOOL_ID = "stem_separator"


class StemSeparatorApp(SuiteApp):
    """Stem Separator application GUI."""

    title = "Stem Separator"
    window_key = "stem_separator_window"
    program_name = TOOL_ID
    guide_name = "Stem_Separator_User_Guide.docx"
    completion_text = "Stem Separation Complete!"
    # The labels this window has always shown; the shell does not renumber them.
    tab_labels = (" Setup ", " Processing ", " Results ")

    def __init__(
        self,
        root: tk.Tk,
        *,
        apply_argv: bool = True,
        parsed: cli_args.StemSeparatorArgs | None = None,
    ) -> None:
        self.folder_path: tk.StringVar = tk.StringVar()
        self.output_dir: tk.StringVar = tk.StringVar(value=prefs.load_output_dir())
        self.model: tk.StringVar = tk.StringVar(value=prefs.load_model())
        self.vocals_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_vocals())
        self.drums_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_drums())
        self.bass_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_bass())
        self.other_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_other())
        self.guitar_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_guitar())
        self.piano_var: tk.BooleanVar = tk.BooleanVar(value=prefs.load_piano())
        self.stem_vars: dict[str, tk.BooleanVar] = {
            "vocals": self.vocals_var,
            "drums": self.drums_var,
            "bass": self.bass_var,
            "other": self.other_var,
            "guitar": self.guitar_var,
            "piano": self.piano_var,
        }
        self.two_stem: tk.BooleanVar = tk.BooleanVar(value=prefs.load_two_stem())
        self.output_format: tk.StringVar = tk.StringVar(value=prefs.load_format())
        self.bit_depth: tk.StringVar = tk.StringVar(value=prefs.load_bit_depth())
        self.sample_rate: tk.StringVar = tk.StringVar(value=prefs.load_sample_rate())
        self.write_mix: tk.BooleanVar = tk.BooleanVar(value=prefs.load_mix())
        self.device: tk.StringVar = tk.StringVar(value=prefs.load_device())
        self.device_status: tk.StringVar = tk.StringVar()
        self.run_mode: tk.StringVar = tk.StringVar(value="Dry Run")

        self.auto_start_var: tk.BooleanVar = tk.BooleanVar(value=False)
        self.auto_end_var: tk.BooleanVar = tk.BooleanVar(value=False)
        self.clear_logs_var: tk.BooleanVar = tk.BooleanVar(value=False)
        self.parallel_var: tk.BooleanVar = tk.BooleanVar(value=False)
        self.recursive: tk.BooleanVar = tk.BooleanVar(value=prefs.load_recursive())
        self._launched_from_driver = cli_args.was_launched_from_driver()

        # The shell renders the worker grid from these before the tabs exist,
        # so the pool has to be ready before ``SuiteApp.__init__`` runs.
        self.slot_vars = [
            tk.StringVar(value="IDLE") for _ in range(DEFAULT_MAX_WORKERS)
        ]
        self.slot_queue: Queue[int] = Queue()
        for index in range(DEFAULT_MAX_WORKERS):
            self.slot_queue.put(index)
        self.cli_handler = UniversalCLIHandler(self)

        self._log_entries: list[str] = []
        self._run_recursive: bool = DEFAULT_RECURSIVE_SCAN

        super().__init__(root)
        if apply_argv:
            parsed = cli_args.parse()
        if parsed is not None:
            self._apply_cli_args(parsed)
        # Installed after the launcher override, so a driver flag never saves.
        stem_rows.trace_window_preferences(self)
        self._refresh_device_status()

        if not self.folder_path.get():
            last: str = suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)

    # ── Setup tab ─────────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit the folder, output, stem and device controls into *parent*."""
        widgets = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            output_dir=self.output_dir,
            model=self.model,
            stem_vars=self.stem_vars,
            two_stem=self.two_stem,
            output_format=self.output_format,
            bit_depth=self.bit_depth,
            sample_rate=self.sample_rate,
            write_mix=self.write_mix,
            device=self.device,
            device_status=self.device_status,
            run_mode=self.run_mode,
            on_browse=self._browse_folder,
            on_browse_output=self._browse_output,
            on_refresh_device=self._refresh_device_status,
            on_start=self.start_processing,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            recursive=self.recursive,
            driver_locked=self._launched_from_driver,
        )
        self.start_btn: tk.Button = cast(tk.Button, widgets["start_btn"])
        self.controls_panel: Any = widgets.get("controls_panel")

    def _apply_cli_args(self, parsed: cli_args.StemSeparatorArgs | None = None) -> None:
        """Apply only the settings the launcher argv gave for this run.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the preference traces are installed
        after this method, and a run start saves nothing (D3, W4-5).

        Args:
            parsed: Parsed launcher arguments; parsed from ``sys.argv`` when
                omitted.
        """
        if parsed is None:
            parsed = cli_args.parse()
        # The run mode is a setting of its own, not part of the folder
        # handshake below: the Master Driver passes the mode picked in its
        # toolbar even when it hands over no source folder (a standalone
        # launch), and applying it only when ``folder_path`` arrived is how a
        # launched separator opened in Dry Run while the toolbar showed Live
        # Update.
        if getattr(parsed, "live_mode_given", False) is True:
            self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")

        if getattr(parsed, "output_dir_given", False) is True:
            self.output_dir.set(parameters.normalize_output_dir(parsed.output_dir))
        if getattr(parsed, "model_given", False) is True:
            self.model.set(parsed.model)
        if getattr(parsed, "two_stem_given", False) is True:
            self.two_stem.set(bool(parsed.two_stem))
        if (
            getattr(parsed, "stems_given", False) is True
            and parsed.stems is not None
            and not self.two_stem.get()
        ):
            selected = set(parsed.stems)
            for stem, var in self.stem_vars.items():
                var.set(stem in selected)
        if getattr(parsed, "output_format_given", False) is True:
            self.output_format.set(parsed.output_format)
        if getattr(parsed, "bit_depth_given", False) is True:
            self.bit_depth.set(parsed.bit_depth)
        if getattr(parsed, "sample_rate_given", False) is True:
            self.sample_rate.set(parsed.sample_rate)
        if getattr(parsed, "mix_given", False) is True:
            self.write_mix.set(bool(parsed.mix))
        if getattr(parsed, "device_given", False) is True:
            self.device.set(parsed.device)
        if getattr(parsed, "recursive_given", False) is True:
            self.recursive.set(bool(parsed.recursive))

        if not parsed.folder_path:
            return

        self.folder_path.set(parsed.folder_path)
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)

        should_auto_start: bool = self.cli_handler.apply_cli_args(
            parsed,
            folder_var=self.folder_path,
        )

        if should_auto_start:
            self.root.after(1500, self.start_processing)

    def _browse_folder(self) -> None:
        """Browse for a music directory."""
        self._browse_folder_standard(
            title="Select Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )

    def _browse_output(self) -> None:
        """Browse for the directory the stems are written into."""
        self._browse_folder_standard(
            title=parameters.OUTPUT_DIALOG_TITLE,
            path_variable=self.output_dir,
            save_last_dir=False,
        )

    def _refresh_device_status(self) -> None:
        """Re-read the device torch reports and show what it measured."""
        # Changed in 3.4.0: the sentence comes from the shared helper, so the
        # Master Driver card's caption and this tab cannot disagree.
        self.device_status.set(status_line(self.device.get()))

    # ── Run ───────────────────────────────────────────────────────────────

    def _selected_stems(self) -> tuple[str, ...]:
        """Return the stems the Setup tab and model currently select."""
        switches = {stem: self.stem_vars[stem].get() for stem in SIX_STEM_NAMES}
        return selected_stems(switches, self.model.get(), self.two_stem.get())

    def _validate_start(self) -> str | None:
        """Return why the run cannot start, or None when it can."""
        folder = self.folder_path.get().strip()
        if not folder:
            return "Please select a music directory."
        if not os.path.exists(folder):
            return f"Directory not found:\n{folder}"
        if not os.path.isdir(folder):
            return f"Not a valid directory:\n{folder}"

        output = self.output_dir.get().strip()
        if not output:
            return "Choose an output directory for the separated stems."
        if os.path.exists(output) and not os.path.isdir(output):
            return f"The output path is a file, not a folder:\n{output}"

        # An empty tick-box set is *not* the same as "no selection made":
        # ``normalise_stems(())`` means every stem of the model for a headless
        # default, so the GUI has to refuse an explicit nothing-ticked itself.
        selected = self._selected_stems()
        if not selected:
            return "Select at least one stem to export."
        try:
            normalise_stems(
                selected, model=self.model.get(), two_stem=self.two_stem.get()
            )
        except ValueError as exc:
            return str(exc)
        return None

    def start_processing(self) -> None:
        """Validate the run, provide Demucs when needed, then start it.

        A missing Demucs is no longer a refusal: the tool installs it (once)
        at the moment a live run first needs it, then continues on its own.
        """
        problem = self._validate_start()
        if problem:
            messagebox.showwarning("Cannot Start", problem)
            return
        # Changed in 3.4.0: ask before a live run writes.
        if not self._live_write_confirmed():
            return

        if (
            self.run_mode.get() == "Live Update"
            and demucs_engine.missing_dependency_reason() is not None
        ):
            ui_common.install_optional_dependency(
                self.root,
                optional_deps.DEMUCS,
                on_ready=self._begin_run,
            )
            return

        self._begin_run()

    def _begin_run(self) -> None:
        """Start the separation thread for the settings already validated."""
        folder = self.folder_path.get().strip()
        output = self.output_dir.get().strip()
        # Read on the Tk thread; the preference trace already saved any user
        # change, so starting a run writes nothing itself (D3, W4-5).
        self._run_recursive = bool(self.recursive.get())

        params = StemSeparationParams(
            output_dir=output,
            stems=self._selected_stems(),
            model=self.model.get(),
            write_mix=self.write_mix.get(),
            device=self.device.get(),
            dry_run=self.run_mode.get() != "Live Update",
            two_stem=self.two_stem.get(),
            output_format=self.output_format.get(),
            bit_depth=self.bit_depth.get(),
            sample_rate=self.sample_rate.get(),
        )

        logger.info(
            "start_processing: folder=%s output=%s model=%s stems=%s "
            "mix=%s device=%s dry_run=%s format=%s bit_depth=%s sample_rate=%s",
            folder,
            output,
            params.model,
            params.resolved_stems(),
            params.write_mix,
            params.device,
            params.dry_run,
            params.output_format,
            params.bit_depth,
            params.sample_rate,
        )

        self.start_btn.config(state="disabled")
        self.notebook.select(self.processing_frame)
        self.overall_status.set("Separating stems...")

        threading.Thread(
            target=self._run_separation,
            args=(folder, params, self._run_recursive),
            daemon=True,
        ).start()

    def _run_separation(
        self, directory: str, params: StemSeparationParams, recursive: bool
    ) -> None:
        """Background thread: run the processor and route fatal errors to the UI.

        Per-file failures are already reported by the processor through
        ``on_progress``; only a fatal error (missing Demucs, unreadable
        directory) arrives here, and it must reach the dialog rather than
        dying silently in the thread.
        """
        self._out_dir = params.output_dir
        self._log_entries = []
        # The log path must exist before the first progress line is appended
        # from a worker thread; the completion render rewrites the file.
        self._log_path = os.path.join(params.output_dir, "stem_separation_log.txt")
        try:
            run_stem_separation(
                directory,
                params,
                self._safe_slot_vars(),
                self.slot_queue,
                on_progress=self._on_progress,
                on_complete=self._on_complete,
                on_error=self._on_error,
                recursive=recursive,
            )
        except Exception as exc:
            logger.error("Stem separation run failed", exc_info=True)
            self.root.after(0, self._on_error, failure_reason(exc))

    def _safe_slot_vars(self) -> list[Any]:
        """Return the slot variables the processing tab renders."""
        return cast(list[Any], self.slot_vars)

    # ── Callbacks ─────────────────────────────────────────────────────────

    def _on_progress(
        self,
        processed: int,
        total: int,
        separated: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        """Thread-safe progress handler: log here, touch widgets on the Tk thread."""
        self._log_entries.append(display_text)
        if self._log_path:
            with open(self._log_path, "a", encoding="utf-8") as handle:
                handle.write(display_text + "\n")
        self.root.after(
            0,
            self._update_progress_ui,
            processed,
            total,
            separated,
            skipped,
            errors,
            display_text,
        )

    def _update_progress_ui(
        self,
        processed: int,
        total: int,
        separated: int,
        skipped: int,
        errors: int,
        display_text: str,
    ) -> None:
        self._render_progress_standard(processed, max(total, 1), display_text)
        self.stats_label.config(
            text=(
                f"Processed: {processed} | Separated: {separated} | "
                f"Skipped: {skipped} | Errors: {errors}"
            )
        )

    def _on_complete(
        self,
        total: int,
        processed: int,
        separated: int,
        files_written: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        output_dir: str,
        device: str,
        **_extra: Any,
    ) -> None:
        """Completion seam: write the report here, render it on the Tk thread."""
        self._write_run_report(
            output_dir=output_dir,
            log_entries=log_entries,
            total=total,
            separated=separated,
            files_written=files_written,
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
            device=device,
        )
        self.root.after(
            0,
            self._update_ui_on_complete,
            total,
            processed,
            separated,
            files_written,
            skipped,
            errors,
            duration_secs,
            log_entries,
            output_dir,
            device,
        )

    def _write_run_report(
        self,
        *,
        output_dir: str,
        log_entries: list[str],
        total: int,
        separated: int,
        files_written: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        device: str,
    ) -> None:
        """Serialise the run report View Log opens; a failed write is logged."""
        log_path = os.path.join(output_dir, "stem_separation_log.txt")
        self._log_path = log_path
        minutes = int(duration_secs // 60)
        seconds = int(duration_secs % 60)
        summary = [
            "",
            "=" * 60,
            "SUMMARY:",
            f"Files examined: {total}",
            f"Separated: {separated}",
            f"Stem files written: {files_written}",
            f"Skipped: {skipped}",
            f"Errors: {errors}",
            f"Device: {device}",
            f"Output: {output_dir}",
            f"Time: {minutes:02d}:{seconds:02d}",
        ]
        try:
            os.makedirs(output_dir, exist_ok=True)
            with open(log_path, "w", encoding="utf-8") as handle:
                for line in [*log_entries, *summary]:
                    handle.write(line if line.endswith("\n") else line + "\n")
        except OSError as exc:
            logger.error("Failed to write log '%s': %s", log_path, exc, exc_info=True)

    def _update_ui_on_complete(
        self,
        total: int,
        processed: int,
        separated: int,
        files_written: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        output_dir: str,
        device: str,
    ) -> None:
        """Render the finished run (must run on the main thread)."""
        self.summary_label.config(
            text=(
                f"Files examined: {total}\n"
                f"Separated: {separated}\n"
                f"Stem files written: {files_written}\n"
                f"Skipped: {skipped}\n"
                f"Errors: {errors}\n"
                f"Device: {device}\n"
                f"Output: {output_dir}"
            )
        )
        self.render_completion(duration_secs=duration_secs, output_dir=output_dir)

        minutes = int(duration_secs // 60)
        seconds = int(duration_secs % 60)
        logger.info(
            "Stem separation complete - total=%d separated=%d files=%d "
            "skipped=%d errors=%d device=%s time=%02d:%02d",
            total,
            separated,
            files_written,
            skipped,
            errors,
            device,
            minutes,
            seconds,
        )

        if self.auto_end_var.get():
            self.root.after(2000, self.root.destroy)


def main() -> None:
    """Parse the launcher argv, build the window and enter the mainloop."""
    from audio_suite_shared.launcher import parse_cli_args
    from audio_suite_shared.styles import bootstrap_theme

    parsed = parse_cli_args(cli_args.parse)
    root = tk.Tk()
    bootstrap_theme()
    StemSeparatorApp(root, apply_argv=False, parsed=parsed)
    root.mainloop()


if __name__ == "__main__":
    main()
