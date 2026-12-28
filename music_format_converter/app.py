# Changed in 3.5.1: the Setup heading opens the guide's Overview through a
# Guide link; the run summary leaves the window.
"""
app.py
MusicFormatConverterApp — thin orchestrator.
Wires UI, core logic, and utilities together. No business logic here.

Changed in 1.2.0: records the files a run skipped (no reachable target, or an
output another source already produced) and the ones whose conversion failed as
the run's note, so a Master Driver batch reports them on the Music Format
Converter step instead of only in the run log.
Changed in 1.4.0: the worker slot grid is sized from ``DEFAULT_MAX_WORKERS``
instead of a literal 4 (PLAN D56).

Changed in 1.4.1: ``_on_complete`` and ``_on_progress`` accept ``**_extra: Any``,
so a payload field the processor adds (D112) is ignored instead of aborting an
otherwise-finished run; ``tests/test_callback_payload_contract.py`` locks the
completion, progress and error seams.

Changed in 2.4.3: the window is built by ``audio_suite_shared.suite_app.SuiteApp``
(WP-8).  This module keeps the Setup tab's settings, the presets, the run and the
report it writes; the Help bar, notebook, Processing and Results tabs and the
help/log/folder handlers come from the shell.  No control, tab name or report
line changed.

Changed in 2.9.0: the run report's ``SUMMARY:`` footer is
``audio_suite_shared.run_report.summary_lines``, the one implementation
every window writes with (D36).
Changed in 2.9.0: the preset trio (select, save, delete) is the shell's,
so this window declares the settings a preset carries and keeps only that (D58).
Changed in 3.6.0: adds Bitrate, Rate Mode, Resampler, Stream copy and If
Output Exists, validates them through ``EncodingOptions`` and resolves the
``ask`` overwrite rule before a live run (WP-4).

Changed in 4.1.0: the Output Directory browse dialog reads the shared title
from ``core.parameters`` (W2-5).
Changed in 4.1.0: all fourteen settings open from and save to the one shared
store, and the initial Output Format menu offers only supported outputs
(PLAN_2026-12-26_parameter_consistency.md audit).
Changed in 4.1.0: the deferred folder scan never saves its menu fallback, and
an explicit CLI output format stays selected for the run without writing back.
"""
# Changed in 3.3.1: the Setup tab says what a run does.

import logging
import os
import threading
import tkinter as tk
from queue import Queue
from tkinter import messagebox
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_helpers import UniversalCLIHandler
from audio_suite_shared.constants import DEFAULT_MAX_WORKERS
from audio_suite_shared.exceptions import (
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.run_outcome import record_caveats, shortfall
from audio_suite_shared.run_report import summary_lines
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.thread_safe_slot_var import make_safe_slot_vars

from .core import file_processor, parameters
from .core.encoding_options import (
    RESAMPLER,
    EncodingOptions,
    parse_bitrate,
    validation_errors,
)
from .core.formats import (
    ALL_FORMATS,
    ALL_OUTPUT_FORMATS,
    LOSSY_FORMATS,
    can_convert,
    detect_format,
    discover_input_files,
    output_extension,
    rerender_requested,
    scan_input_directory,
)
from .ui import setup_tab
from .utils import cli_args
from .utils import config as converter_config
from .utils.ffmpeg_check import check_ffmpeg

logger = logging.getLogger(__name__)

TOOL_ID = "music_format_converter"

#: Manifest id the Master Driver keys this tool's batch step by; a note
#: recorded under any other key is never read.  Locked to the manifest by
#: ``tests/test_run_outcome_contract.py``.
DRIVER_TOOL_ID = "converter"


def _read_encoding_choices(app: Any) -> dict[str, Any]:
    """Read the Setup tab's encoding variables into ``EncodingOptions`` fields.

    Returns:
        Keyword arguments for :class:`EncodingOptions`, with the raw overwrite
        choice (which may be ``ask``).

    Raises:
        ValueError: The bitrate field is not a whole number.
    """
    try:
        bitrate = parse_bitrate(app.bitrate_kbps.get())
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    return {
        "quality": str(app.quality_preset.get()).strip().lower() or "highest",
        "bitrate_kbps": bitrate,
        "rate_mode": str(app.rate_mode.get()).strip().lower() or "auto",
        "resampler": str(app.resampler.get()).strip().lower() or RESAMPLER,
        "copy": bool(app.copy_stream.get()),
        "overwrite": str(app.overwrite.get()).strip().lower() or "ask",
        "sample_rate": str(app.sample_rate.get()),
        "bit_depth": str(app.bit_depth.get()),
        "dither": bool(app.dither.get()),
    }


def _existing_output_collisions(
    input_folder: str,
    output_folder: str,
    output_format: str,
    options: EncodingOptions,
) -> list[str]:
    """Return output paths this run would hit that already exist on disk.

    Same-format no-op candidates are skipped, exactly as the processor skips
    them; a same-format render admitted by a depth/rate change or stream copy
    is included.
    """
    extension = output_extension(output_format)
    same_format_allowed = options.copy or rerender_requested(
        output_format, options.sample_rate, options.bit_depth
    )
    collisions: list[str] = []
    for rel_path in discover_input_files(input_folder, recursive=True):
        fmt = detect_format(rel_path)
        if not fmt:
            continue
        ok, _reason = can_convert(
            fmt, output_format, allow_same_format=same_format_allowed
        )
        if not ok:
            continue
        candidate = os.path.join(
            output_folder, f"{os.path.splitext(rel_path)[0]}.{extension}"
        )
        if os.path.exists(candidate):
            collisions.append(candidate)
    return collisions


def _ask_overwrite_rule(
    input_folder: str,
    output_folder: str,
    output_format: str,
    options: EncodingOptions,
    overwrite_rule: str,
    is_dry_run: bool,
) -> str | None:
    """Resolve the GUI's ``ask`` overwrite rule for one run.

    Returns:
        ``replace``, ``skip``, ``rename``, or None when the user cancels the
        prompt.
    """
    if overwrite_rule != "ask" or is_dry_run:
        return "replace" if overwrite_rule == "ask" else overwrite_rule
    collisions = _existing_output_collisions(
        input_folder, output_folder, output_format, options
    )
    if not collisions:
        return "replace"
    preview = "\n".join(collisions[:5])
    if len(collisions) > 5:
        preview += f"\n... and {len(collisions) - 5} more"
    answer = messagebox.askyesnocancel(
        "Existing Output Files",
        f"{len(collisions)} output file(s) already exist:\n{preview}\n\n"
        "Yes replaces them, No skips them, and Cancel stops the run.",
        icon="warning",
    )
    if answer is None:
        return None
    return "replace" if answer else "skip"


class MusicFormatConverterApp(SuiteApp):
    """Music Format Converter application GUI."""

    HELP_GUIDE = "Music_Format_Converter_User_Guide.docx"

    # The shared shell reads its identity from these.  HELP_GUIDE stays because
    # the Help button's filename registration keys off it.
    title = "Music Format Converter"
    window_key = "music_format_converter_window"
    program_name = TOOL_ID
    guide_name = HELP_GUIDE
    completion_text = "Conversion Complete!"

    #: The key these presets live under in the shared store.
    TOOL_ID = TOOL_ID
    #: The settings a preset carries, in the order it has always stored them.
    PRESET_FIELDS = (
        "output_format",
        "quality_preset",
        "sample_rate",
        "bit_depth",
        "delete_originals",
        "normalize_mp3",
        "target_lufs",
        "dither",
        "bitrate_kbps",
        "rate_mode",
        "resampler",
        "copy_stream",
        "overwrite",
        "run_mode",
    )

    def __init__(self, root: tk.Tk):
        self.root = root

        # ── Tk variables ──────────────────────────────────────────────────────
        self.folder_path = tk.StringVar()
        self.output_format = tk.StringVar(value=converter_config.load_output_format())
        self.output_folder = tk.StringVar(value=converter_config.load_output_dir())
        self.quality_preset = tk.StringVar(value=converter_config.load_quality())
        self.sample_rate = tk.StringVar(value=converter_config.load_sample_rate())
        self.bit_depth = tk.StringVar(value=converter_config.load_bit_depth())
        self.delete_originals = tk.BooleanVar(
            value=converter_config.load_delete_originals()
        )
        self.normalize_mp3 = tk.BooleanVar(value=converter_config.load_normalize_mp3())
        self.target_lufs = tk.DoubleVar(value=converter_config.load_target_lufs())
        # TPDF dither is on by default (plan E1 / decision D1 option A): it is
        # what makes a bit-depth reduction artefact-free. The checkbox is the
        # documented opt-out for bit-exact legacy output.
        self.dither = tk.BooleanVar(value=converter_config.load_dither())
        # WP-4 encoding controls; the GUI asks before replacing an existing
        # output, while the CLI and Master Driver default to replace.
        self.bitrate_kbps = tk.StringVar(value=converter_config.load_bitrate())
        self.rate_mode = tk.StringVar(value=converter_config.load_rate_mode())
        self.resampler = tk.StringVar(value=converter_config.load_resampler())
        self.copy_stream = tk.BooleanVar(value=converter_config.load_copy_stream())
        self.overwrite = tk.StringVar(value=converter_config.load_overwrite())
        self.run_mode = tk.StringVar(value="Live Update")

        # Driver-mirrored run controls (Clear Logs / Parallel are display-only)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)
        self.clear_logs_var = tk.BooleanVar(value=False)
        self.parallel_var = tk.BooleanVar(value=False)
        self._launched_from_driver = cli_args.was_launched_from_driver()
        self._cli_output_format = ""
        self._suppress_pref_saves = False

        # ── State ─────────────────────────────────────────────────────────────
        self._log_path: str = ""
        self._out_dir: str = ""
        self._pending_options: EncodingOptions | None = None
        self._available_formats: list[Any] = list(ALL_OUTPUT_FORMATS)
        self.ffmpeg_available: bool = check_ffmpeg()

        # ── Worker slot pool ──────────────────────────────────────────────────
        self.slot_vars = [
            tk.StringVar(value="IDLE") for _ in range(DEFAULT_MAX_WORKERS)
        ]
        self._safe_slot_vars = make_safe_slot_vars(self.root, self.slot_vars)
        self.slot_queue: Queue[Any] = Queue()
        for i in range(DEFAULT_MAX_WORKERS):
            self.slot_queue.put(i)

        # ── Build the shared shell (Help bar, notebook, Processing, Results) ──
        super().__init__(root)

        # ── Apply CLI arguments before tracing ────────────────────────────────
        # A CLI value overrides a saved preference for this run only, so it
        # must not write back through the preference traces.
        self._apply_cli_args()
        self._persist_preferences()

        # ── Restore last-used directory (if not set by CLI) ───────────────────
        if not self.folder_path.get():
            last = suite_config.load_last_directory()
            if last:
                self.folder_path.set(last)
                self._schedule_folder_scan()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_setup_tab(self, parent: tk.Frame) -> None:
        """Emit this tool's Setup tab; the shared shell owns the notebook."""
        widgets = setup_tab.build(
            parent,
            folder_path=self.folder_path,
            output_folder=self.output_folder,
            output_format=self.output_format,
            quality_preset=self.quality_preset,
            sample_rate=self.sample_rate,
            bit_depth=self.bit_depth,
            delete_originals=self.delete_originals,
            normalize_mp3=self.normalize_mp3,
            target_lufs=self.target_lufs,
            dither=self.dither,
            bitrate_kbps=self.bitrate_kbps,
            rate_mode=self.rate_mode,
            resampler=self.resampler,
            copy_stream=self.copy_stream,
            overwrite=self.overwrite,
            run_mode=self.run_mode,
            auto_start_var=self.auto_start_var,
            auto_end_var=self.auto_end_var,
            clear_logs_var=self.clear_logs_var,
            parallel_var=self.parallel_var,
            ffmpeg_available=self.ffmpeg_available,
            all_formats=ALL_OUTPUT_FORMATS,
            on_browse_input=self._browse_input,
            on_browse_output=self._browse_output,
            on_start=self.start_processing,
            driver_locked=self._launched_from_driver,
            on_folder_change=self._on_folder_change,
            preset_names=suite_config.list_presets(TOOL_ID),
            on_save_preset=self.store_preset,
            on_delete_preset=self.remove_preset,
            on_preset_selected=self.use_preset,
        )
        self.start_btn = widgets["start_btn"]
        self.controls_panel = widgets["controls_panel"]
        self._update_detected_label = widgets["update_detected_label"]
        self._update_format_menu = widgets["update_format_menu"]
        self._update_format_info = widgets["update_format_info"]
        self._refresh_preset_list = widgets["refresh_preset_list"]

    def _persist_preferences(self) -> None:
        """Save every shared setting when its window variable changes (D3)."""
        savers = {
            "output_folder": converter_config.save_output_dir,
            "output_format": converter_config.save_output_format,
            "overwrite": converter_config.save_overwrite,
            "copy_stream": converter_config.save_copy_stream,
            "quality_preset": converter_config.save_quality,
            "rate_mode": converter_config.save_rate_mode,
            "bitrate_kbps": converter_config.save_bitrate,
            "sample_rate": converter_config.save_sample_rate,
            "resampler": converter_config.save_resampler,
            "bit_depth": converter_config.save_bit_depth,
            "delete_originals": converter_config.save_delete_originals,
            "normalize_mp3": converter_config.save_normalize_mp3,
            "target_lufs": converter_config.save_target_lufs,
            "dither": converter_config.save_dither,
        }
        for attr, saver in savers.items():
            variable: tk.Variable = getattr(self, attr)
            variable.trace_add(
                "write",
                lambda *_args, _v=variable, _s=saver: (
                    None if self._suppress_pref_saves else _s(_v.get())
                ),
            )

    # ── CLI handling ──────────────────────────────────────────────────────────

    def _apply_cli_args(self) -> None:
        parsed = cli_args.parse()
        self._cli_output_format = parsed.output_format or ""
        if not parsed.folder_path:
            return

        # Mirror the driver's run controls onto the Setup tab panel.
        self.auto_start_var.set(parsed.auto_start)
        self.auto_end_var.set(parsed.auto_end)
        self.clear_logs_var.set(parsed.clear_logs)
        self.parallel_var.set(parsed.parallel_run)

        cli_handler = UniversalCLIHandler(self)
        should_auto_start = cli_handler.apply_cli_args(
            parsed,
            folder_var=self.folder_path,
            apply_app_specific=False,
        )

        defaults = cli_args.ConverterArgs()
        if parsed.output_format:
            self.output_format.set(parsed.output_format)
        if parsed.mode_given or parsed.live_mode != defaults.live_mode:
            self.run_mode.set("Live Update" if parsed.live_mode else "Dry Run")
        if parsed.quality:
            self.quality_preset.set(parsed.quality)
        if parsed.sample_rate:
            self.sample_rate.set(parsed.sample_rate)
        if parsed.bit_depth:
            self.bit_depth.set(parsed.bit_depth)
        if parsed.delete_originals:
            self.delete_originals.set(True)
        if parsed.normalize_mp3:
            self.normalize_mp3.set(True)
        if parsed.target_lufs_given or parsed.target_lufs != defaults.target_lufs:
            self.target_lufs.set(parsed.target_lufs)
        # Tri-state on the parsed args: None means the flag was absent, so the
        # GUI default (dither on) is kept. Only an explicit --no-dither
        # switches it off.
        if parsed.dither is not None:
            self.dither.set(parsed.dither)
        if parsed.bitrate_kbps is not None:
            self.bitrate_kbps.set(str(parsed.bitrate_kbps))
        if parsed.rate_mode:
            self.rate_mode.set(parsed.rate_mode)
        if parsed.resampler:
            self.resampler.set(parsed.resampler)
        if parsed.copy is not None:
            self.copy_stream.set(parsed.copy)
        if parsed.overwrite:
            self.overwrite.set(parsed.overwrite)
        if parsed.output_dir:
            self.output_folder.set(parsed.output_dir)

        # A folder handed over by the CLI/Driver arrives with no user edit, so
        # the setup tab's <FocusOut>/<Return> triggers never fire and the
        # format menu would keep its build-time seed of every format. Scan
        # unconditionally — the Output Format menu must reflect the folder
        # contents whenever the field is pre-filled.
        if self.folder_path.get():
            self.root.after(0, self._on_folder_change)

        if should_auto_start:
            self.root.after(1500, self.start_processing)

    def _schedule_folder_scan(self) -> None:
        """Queue a deferred scan of the current folder field (pre-filled path)."""
        if self.folder_path.get():
            self.root.after(0, self._on_folder_change)

    # ── Folder-change handler (scan + update UI) ──────────────────────────────

    def _on_folder_change(self) -> None:
        result = scan_input_directory(self.folder_path.get())
        self._available_formats = result.output_formats

        self._update_detected_label(
            result.status_text, not result.ok and bool(result.error_message)
        )

        current = self.output_format.get()
        if self._cli_output_format:
            selected = self._cli_output_format
        elif current in result.output_formats:
            selected = current
        elif "mp3" in result.output_formats:
            selected = "mp3"
        elif result.output_formats:
            selected = result.output_formats[0]
        else:
            selected = ""

        # A scan is not a direct format choice: never persist its fallback or
        # overwrite an explicit CLI format through the preference trace.
        self._suppress_pref_saves = True
        try:
            self._update_format_menu(result.output_formats, selected)
        finally:
            self._suppress_pref_saves = False

    # ── User actions ──────────────────────────────────────────────────────────

    def _browse_input(self) -> None:
        self._browse_folder_standard(
            title="Select Input Music Directory",
            path_variable=self.folder_path,
            save_last_dir=True,
        )
        self._on_folder_change()

    def _browse_output(self) -> None:
        self._browse_folder_standard(
            title=parameters.OUTPUT_DIR_DIALOG_TITLE,
            path_variable=self.output_folder,
            save_last_dir=False,
        )

    def start_processing(self) -> None:
        """Start processing with enhanced validation and error handling."""
        try:
            input_folder = self.folder_path.get().strip()

            if not input_folder:
                messagebox.showerror(
                    "No Input Directory",
                    "Please select an input music directory containing audio files.",
                )
                return

            if not os.path.exists(input_folder):
                messagebox.showerror(
                    "Input Not Found",
                    f"The input directory does not exist:\n{input_folder}",
                )
                return

            if not os.path.isdir(input_folder):
                messagebox.showerror(
                    "Invalid Input Directory",
                    f"The input path is not a valid directory:\n{input_folder}",
                )
                return

            scan = scan_input_directory(input_folder)

            if not scan.ok:
                messagebox.showerror(
                    "Access Denied",
                    f"Cannot access input directory:\n{input_folder}\n\n"
                    f"{scan.error_message or 'Unknown error'}",
                )
                return

            if scan.file_count == 0:
                messagebox.showerror(
                    "No Audio Files",
                    f"No supported audio files found in:\n{input_folder}\n\n"
                    f"Supported formats: "
                    f"{', '.join(f.upper() for f in ALL_FORMATS)}",
                )
                return

            if not self.ffmpeg_available:
                messagebox.showerror(
                    "FFmpeg Required",
                    "FFmpeg is not available. Please install FFmpeg first.",
                )
                return

            if not self._available_formats:
                messagebox.showerror(
                    "No Valid Formats",
                    "No valid output formats available. "
                    "Please check your input directory.",
                )
                return

            output_format = self.output_format.get()
            if not output_format:
                messagebox.showerror(
                    "No Output Format", "Please select an output format."
                )
                return

            output_folder = self.output_folder.get().strip()
            if output_folder:
                if not os.path.exists(output_folder):
                    messagebox.showerror(
                        "Output Not Found",
                        f"The output directory does not exist:\n{output_folder}",
                    )
                    return

                if not os.path.isdir(output_folder):
                    messagebox.showerror(
                        "Invalid Output Directory",
                        f"The output path is not a valid directory:\n{output_folder}",
                    )
                    return

            try:
                choices = _read_encoding_choices(self)
            except ValueError as exc:
                messagebox.showerror("Invalid Encoding Options", str(exc))
                return
            requested_overwrite = choices["overwrite"]
            safe_overwrite = (
                "replace" if requested_overwrite == "ask" else requested_overwrite
            )
            base_options = EncodingOptions(**{**choices, "overwrite": safe_overwrite})
            option_errors = validation_errors(base_options, output_format)
            if option_errors:
                messagebox.showerror(
                    "Invalid Encoding Options", "\n".join(option_errors)
                )
                return
            overwrite_rule = _ask_overwrite_rule(
                input_folder,
                output_folder or input_folder,
                output_format,
                base_options,
                requested_overwrite,
                self.run_mode.get() == "Dry Run",
            )
            if overwrite_rule is None:
                return
            self._pending_options = EncodingOptions(
                **{**choices, "overwrite": overwrite_rule}
            )

            if self.delete_originals.get():
                if not messagebox.askyesno(
                    "Confirm Delete Originals",
                    "⚠ WARNING ⚠\n\n"
                    "You have chosen to DELETE ORIGINAL FILES after conversion.\n\n"
                    "This action is PERMANENT and cannot be undone!\n\n"
                    "Are you sure you want to continue?",
                    icon="warning",
                ):
                    return

            # Changed in 3.4.0: ask before a live run writes.
            if not self._live_write_confirmed():
                return

            self.start_btn.config(state="disabled")
            self.file_listbox.delete(0, tk.END)
            self.notebook.select(self.processing_frame)
            self.overall_status.set(f"Converting to {output_format.upper()}...")

            threading.Thread(target=self._run, daemon=True).start()

        except Exception as exc:
            mapped = map_to_audio_error(exc)
            logger.error("Processing Error: %s", mapped, exc_info=True)
            messagebox.showerror(
                "Processing Error",
                f"Failed to start processing:\n{user_message_for(mapped)}",
            )

    @handle_audio_errors(reraise=False, context="format_converter_app_run")
    def _run(self) -> None:
        input_dir = self.folder_path.get()
        output_dir = self.output_folder.get() or input_dir
        fmt = self.output_format.get()
        pending = getattr(self, "_pending_options", None)
        if isinstance(pending, EncodingOptions):
            options = pending
            self._pending_options = None
        else:
            # Direct calls (tests, shell) and a bare instance read the current
            # variables; the interactive ask rule resolves to replace here.
            choices = _read_encoding_choices(self)
            if choices["overwrite"] == "ask":
                choices["overwrite"] = "replace"
            options = EncodingOptions(**choices)
        delete = self.delete_originals.get()
        is_dry_run = self.run_mode.get() == "Dry Run"
        normalize_mp3 = self.normalize_mp3.get() and fmt == "mp3"
        target_lufs = self.target_lufs.get()

        log_name = f"conversion_{'dry_run' if is_dry_run else 'live'}_log_{fmt}.txt"
        self._log_path = os.path.join(output_dir, log_name)
        self.progress["value"] = 0

        bitrate_text = (
            f"{options.bitrate_kbps} kbps"
            if options.bitrate_kbps is not None
            else "preset"
        )
        header: list[str] = [
            "MUSIC FORMAT CONVERSION REPORT\n",
            f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
            f"Output Format: {fmt.upper()}\n",
            f"Quality Preset: {options.quality}\n",
            f"Bitrate: {bitrate_text}\n",
            f"Rate Mode: {options.rate_mode}\n",
            f"Resampler: {options.resampler}\n",
            f"Stream Copy: {'YES' if options.copy else 'NO'}\n",
            f"Overwrite: {options.overwrite}\n",
            f"Sample Rate: {options.sample_rate}\n",
            f"Bit Depth: {options.bit_depth}\n",
            f"Input Directory: {input_dir}\n",
            f"Output Directory: {output_dir}\n",
            f"Delete Originals: {'YES' if delete else 'NO'}\n",
            "Scan: recursive (subfolders included)\n",
        ]
        scan = scan_input_directory(input_dir)
        if scan.format_counts:
            breakdown = ", ".join(
                f"{name.upper()}: {count}"
                for name, count in sorted(
                    scan.format_counts.items(), key=lambda kv: (-kv[1], kv[0])
                )
            )
            header.append(f"Input Files Found: {scan.file_count} ({breakdown})\n")
        if self.normalize_mp3.get() and fmt == "mp3":
            header.append(
                "Normalize MP3 (Lossless): YES\n"
                f"Target Loudness: {target_lufs:.1f} LUFS\n"
            )
        else:
            header.append("Normalize MP3 (Lossless): NO\n")
        header.append(f"Dither (TPDF): {'ON' if options.dither else 'OFF'}\n")
        header.append("=" * 60 + "\n")

        with active_batch("music_format_converter", "file_delete"):
            file_processor.run_conversion(
                input_dir=input_dir,
                output_dir=output_dir,
                output_format=fmt,
                quality=options.quality,
                delete_originals=delete,
                is_dry_run=is_dry_run,
                lossy_formats=LOSSY_FORMATS,
                slot_vars=self._safe_slot_vars,
                slot_queue=self.slot_queue,
                on_progress=self._on_progress,
                on_complete=lambda **kw: self._on_complete(
                    header=header, delete=delete, **kw
                ),
                on_error=self._on_error,
                sample_rate=options.sample_rate,
                bit_depth=options.bit_depth,
                normalize_mp3=normalize_mp3,
                target_lufs=target_lufs,
                dither=options.dither,
                bitrate_kbps=options.bitrate_kbps,
                rate_mode=options.rate_mode,
                resampler=options.resampler,
                copy=options.copy,
                overwrite=options.overwrite,
            )

    def _on_progress(
        self,
        processed: int,
        total: int,
        converted: int,
        skipped: int,
        errors: int,
        display_text: str,
        **_extra: Any,
    ) -> None:
        self.stats_label.config(
            text=f"Converted: {converted} | Skipped: {skipped} | Errors: {errors}"
        )
        self.render_progress(
            processed=processed, total=total, display_text=display_text
        )

    def _on_complete(
        self,
        header: list[str],
        delete: bool,
        total: int,
        processed: int,
        converted: int,
        skipped: int,
        errors: int,
        duration_secs: float,
        log_entries: list[str],
        output_dir: str,
        format_counts: dict[str, int] | None = None,
        **_extra: Any,
    ) -> None:
        rows: list[tuple[str, str]] = []
        if delete:
            rows.append(("Originals deleted", f"{converted} (successful conversions)"))
        if format_counts:
            breakdown = ", ".join(
                f"{name.upper()}: {count}"
                for name, count in sorted(
                    format_counts.items(), key=lambda kv: (-kv[1], kv[0])
                )
            )
            rows.append(("Input files", f"{total} ({breakdown})"))
        summary: list[str] = summary_lines(
            total=total,
            tagged=converted,
            tagged_label="Converted",
            skipped=skipped,
            errors=errors,
            duration_secs=duration_secs,
            rows=rows,
        )

        try:
            with open(self._log_path, "w", encoding="utf-8") as f:
                f.writelines(header + log_entries + summary)
        except Exception as exc:
            mapped = map_to_audio_error(exc)
            logger.error("Error: %s", mapped, exc_info=True)
            messagebox.showerror(
                "Error",
                f"Could not write log file:\n{user_message_for(mapped)}",
            )

        summary_text = (
            f"Total: {total} files\n"
            f"Converted: {converted}\n"
            f"Skipped: {skipped}\n"
            f"Errors: {errors}"
        )
        if delete:
            summary_text += f"\nOriginals Deleted: {converted}"
        if format_counts:
            breakdown = ", ".join(
                f"{name.upper()}: {count}"
                for name, count in sorted(
                    format_counts.items(), key=lambda kv: (-kv[1], kv[0])
                )
            )
            summary_text += f"\nInput: {total} files ({breakdown})"
        self.summary_label.config(text=summary_text)
        self.render_completion(duration_secs=duration_secs, output_dir=output_dir)
        self._record_run_note(total=total, skipped=skipped, errors=errors)

    def _record_run_note(self, *, total: int, skipped: int, errors: int) -> None:
        """Record the files this run did not convert.

        The Results tab shows the same two counts; this is the one-line version
        the Master Driver reads after the window closes.  A run that converted
        every file records nothing, which clears any earlier note.

        Args:
            total: Files the run attempted.
            skipped: Files it deliberately left alone (no reachable target
                format, or an output another source in the run already made).
            errors: Files whose conversion failed.
        """
        record_caveats(
            DRIVER_TOOL_ID,
            shortfall(errors, total, "file", "failed to convert") if errors else "",
            shortfall(
                skipped,
                total,
                "file",
                "were skipped (no reachable target or duplicate output)",
            )
            if skipped
            else "",
        )
