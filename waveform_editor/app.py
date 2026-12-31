"""app.py — the Waveform Editor window.

One audio file is open at a time.  The window draws each channel on a waveform
canvas, edits the in-memory buffer with the shared sample-domain engine, keeps
an undo/redo history of up to 50 steps, plays temporary previews through the
shared playback layer, and writes only when the user chooses Save As or Save
over original.  Save over original always runs inside one undo batch with a
full-file snapshot, so Undo save can restore the original bytes.

Changed in 3.6.0: new module — the Waveform Editor Tk window, A/B preview,
Save As, overwrite undo and dry-run preview (PLAN_2026-12-17_feature_roadmap.md
WP-1).  The headless batch entry moved to the ``audiosuite waveform`` command;
the launcher now opens this window.
Changed in 4.1.0: the window shares its edit-script row and Output group with
the Master Driver card, seeds all four settings from the shared saved store,
applies only the launcher flags the driver gave, and installs preference
traces after that override (PLAN_2026-12-26_parameter_consistency.md W4-6).
"""

from __future__ import annotations

import logging
import os
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, cast

from audio_suite_shared import audio_playback, styles
from audio_suite_shared.app_bootstrap import bootstrap_tool_app
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.trace_selection import SelectionError, TimeSelection
from audio_suite_shared.ui_common import open_quick_help
from audio_suite_shared.ui_helpers import UIHelperMixin, show_error_from_exception
from audio_suite_shared.waveform_edits import (
    EditError,
    EditHistory,
    EditReport,
    EditResult,
    EditStep,
    FadeCurve,
    FloatBuffer,
    copy_selection,
    crop,
    delete,
    gain,
    measure_buffer,
    normalise,
    paste,
)
from audio_suite_shared.waveform_edits import (
    fade_in as apply_fade_in,
)
from audio_suite_shared.waveform_edits import (
    fade_out as apply_fade_out,
)
from waveform_editor.core import parameters, preview
from waveform_editor.core.audio_io import LoadedAudio, load_audio
from waveform_editor.core.edit_script import (
    FADE_CURVES,
    ScriptResult,
    apply_edit_script,
    parse_edit_text,
)
from waveform_editor.core.file_processor import (
    IN_PLACE_EXTENSIONS,
    iter_audio_files,
    output_format_for,
    output_path_for,
    restore_in_place,
    save_copy,
    save_in_place,
)
from waveform_editor.ui import rows as waveform_rows
from waveform_editor.ui.canvas import (
    TimeViewport,
    WaveformCanvas,
    selection_from_seconds,
)
from waveform_editor.ui.controls import EditorControls, build_controls
from waveform_editor.utils import cli_args
from waveform_editor.utils import config as prefs

#: Window size when the stored geometry is absent.
DEFAULT_WINDOW_WIDTH = 1380
DEFAULT_WINDOW_HEIGHT = 920

#: This program's own diagnostic log under ``logs/``.
PROGRAM_LOG_NAME = "waveform_editor.log"

logger = logging.getLogger(__name__)


def _describe_report(report: EditReport) -> str:
    """Return a short one-line summary of *report*."""
    return (
        f"{report.duration_s:.3f} s, peak {report.peak_dbfs:.2f} dBFS, "
        f"RMS {report.rms_dbfs:.2f} dBFS"
    )


def _parse_number(raw: str, message: str) -> float:
    """Return *raw* as a float, or raise ``EditError`` with *message*."""
    text = raw.strip()
    try:
        return float(text)
    except ValueError as exc:
        raise EditError(message) from exc


class WaveformEditorApp(UIHelperMixin):
    """The Waveform Editor window."""

    HELP_GUIDE = "Waveform_Editor_User_Guide.docx"

    def __init__(
        self,
        root: tk.Tk,
        *,
        apply_argv: bool = True,
        parsed: cli_args.WaveformEditorArgs | None = None,
        path: str = "",
        edits: str | None = None,
        output_dir: str | None = None,
        output_format: str | None = None,
        in_place: bool | None = None,
        dry_run: bool = False,
    ) -> None:
        """Build the window and open *path* when it was given.

        Args:
            root: The Tk root.
            apply_argv: Parse ``sys.argv`` when no *parsed* value arrived.
            parsed: Launcher arguments already parsed by ``main()``.
            path: Audio file or folder to open at launch.
            edits: Edit script override for this run; ``None`` uses saved.
            output_dir: Output folder override; ``None`` uses saved.
            output_format: Format override; ``None`` uses saved.
            in_place: In-place override; ``None`` uses saved.
            dry_run: Whether the Master Driver launched in Dry Run mode.
        """
        self.root = root
        self.error_logger, _ = bootstrap_tool_app(
            self.root,
            "Waveform Editor",
            "waveform_editor_window",
            "waveform_editor",
            width=DEFAULT_WINDOW_WIDTH,
            height=DEFAULT_WINDOW_HEIGHT,
        )
        if apply_argv:
            parsed = cli_args.parse(require_edits=False)
        self._dry_run_hint = dry_run

        self._source: str = ""
        self._loaded: LoadedAudio | None = None
        self._sample_rate = 0
        self._history: EditHistory | None = None
        self._original_audio: FloatBuffer | None = None
        self._original_report: EditReport | None = None
        self._saved_step: EditStep | None = None
        self._selection: TimeSelection | None = None
        self._selection_key: tuple[str, str] | None = None
        self._syncing_selection = False
        self._playhead_frame = 0
        self._viewport: TimeViewport | None = None
        self._clipboard: FloatBuffer | None = None
        self._last_save_batch: str | None = None
        self._preview_dir = ""
        self._preview_counter = 0
        self._recent_previews: list[Path] = []

        self.path_var = tk.StringVar(
            value=path or (parsed.folder_path if parsed is not None else "")
        )
        self.start_var = tk.StringVar(value="")
        self.end_var = tk.StringVar(value="")
        self.curve_var = tk.StringVar(value=FADE_CURVES[0])
        self.gain_var = tk.StringVar(value="-3")
        self.normalise_var = tk.StringVar(value="-1")
        self.script_var = tk.StringVar(value=prefs.load_edits())
        self.in_place_var = tk.BooleanVar(value=prefs.load_in_place())
        self.output_dir_var = tk.StringVar(value=prefs.load_output_dir())
        self.output_format_var = tk.StringVar(value=prefs.load_format())
        self.level_match_var = tk.BooleanVar(value=False)
        self.playhead_var = tk.StringVar(value="Playhead: -")
        self.audition_var = tk.StringVar(value="Ready.")
        self.status_var = tk.StringVar(value="Open an audio file to edit.")
        self.start_var.trace_add("write", self._on_selection_entry_changed)
        self.end_var.trace_add("write", self._on_selection_entry_changed)

        if parsed is not None:
            self._apply_cli_args(parsed)
        if edits is not None:
            self.script_var.set(edits)
        if in_place is not None:
            self.in_place_var.set(bool(in_place))
        if output_dir is not None:
            self.output_dir_var.set(output_dir)
        if output_format is not None:
            self.output_format_var.set(output_format)

        self._controls: EditorControls
        self._canvas: WaveformCanvas
        self._build_ui()
        # Installed after the launcher override, so a driver flag never saves.
        waveform_rows.trace_window_preferences(self)
        self._refresh_buttons()
        self._update_playhead_label()
        if self.path_var.get().strip():
            self._open_path(self.path_var.get().strip())

    def _apply_cli_args(self, parsed: cli_args.WaveformEditorArgs) -> None:
        """Apply only the settings the launcher argv gave for this run.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the preference traces are installed
        after this method, and startup saves nothing (W4-6).
        """
        if getattr(parsed, "edits_given", False) is True:
            self.script_var.set(parsed.edits)
        if getattr(parsed, "in_place_given", False) is True:
            self.in_place_var.set(parsed.in_place)
        if getattr(parsed, "output_dir_given", False) is True:
            self.output_dir_var.set(parsed.output_dir)
        if getattr(parsed, "format_given", False) is True:
            self.output_format_var.set(parsed.format)
        if parsed.dry_run:
            self._dry_run_hint = True

    # ── Construction ──────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """Lay out the control panel, waveform canvas and Help buttons."""
        self.root.title("Waveform Editor")
        self.root.protocol("WM_DELETE_WINDOW", self._close_window)

        # Pack the status bar first so it keeps its row: the body below asks
        # for more height than the window has, and a strip packed after it is
        # squeezed off the bottom edge.
        tk.Label(
            self.root,
            textvariable=self.status_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_SUB,
            anchor="w",
            padx=12,
            pady=4,
        ).pack(side=tk.BOTTOM, fill="x")

        outer = tk.Frame(self.root, bg=styles.BG_APP, padx=12, pady=10)
        outer.pack(fill="both", expand=True)
        body = tk.Frame(outer, bg=styles.BG_WHITE)
        body.pack(fill="both", expand=True)

        self._controls = build_controls(
            body,
            path_var=self.path_var,
            start_var=self.start_var,
            end_var=self.end_var,
            curve_var=self.curve_var,
            gain_var=self.gain_var,
            normalise_var=self.normalise_var,
            script_var=self.script_var,
            in_place_var=self.in_place_var,
            output_dir_var=self.output_dir_var,
            output_format_var=self.output_format_var,
            level_match_var=self.level_match_var,
            playhead_var=self.playhead_var,
            audition_var=self.audition_var,
            on_open=self._open,
            on_crop=self._crop,
            on_delete=self._delete,
            on_copy=self._copy,
            on_paste=self._paste,
            on_fade_in=self._fade_in,
            on_fade_out=self._fade_out,
            on_gain=self._gain,
            on_normalise=self._normalise,
            on_apply_script=self._apply_script,
            on_browse_output=self._browse_output,
            on_zoom_in=self._zoom_in,
            on_zoom_out=self._zoom_out,
            on_full_view=self._full_view,
            on_undo=self._undo,
            on_redo=self._redo,
            on_play=self._play,
            on_play_pointer=self._play_from_pointer,
            on_stop=self._stop,
            on_play_original=self._play_original,
            on_play_edited=self._play_edited,
            on_save_as=self._save_as,
            on_save_over=self._save_over_original,
            on_undo_save=self._undo_save,
            on_dry_run=self._dry_run,
        )

        right = tk.Frame(body, bg=styles.BG_WHITE)
        right.pack(side=tk.LEFT, fill="both", expand=True)
        canvas_frame = tk.Frame(right, bg=styles.BG_WHITE)
        canvas_frame.pack(fill="both", expand=True)
        self._canvas = WaveformCanvas(
            canvas_frame,
            on_selection=self._on_selection,
            on_seek=self._on_seek,
            on_view_change=self._on_view_change,
        )
        self._canvas.widget.pack(fill="both", expand=True)

        help_row = tk.Frame(body, bg=styles.BG_LIGHT)
        help_row.place(relx=1.0, rely=1.0, anchor="se")
        tk.Button(
            help_row,
            text="Quick Help",
            command=self._quick_help,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            relief="flat",
            padx=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))
        tk.Button(
            help_row,
            text="Help",
            command=lambda: self._open_help_standard(self.HELP_GUIDE),
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            relief="flat",
            padx=8,
        ).pack(side=tk.RIGHT)
        tk.Button(
            help_row,
            text="Glossary",
            command=self._open_glossary_standard,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            relief="flat",
            padx=8,
        ).pack(side=tk.RIGHT)

    def _browse_output(self) -> None:
        """Pick the output folder with the shared dialog title."""
        waveform_rows.browse_output_folder(self.output_dir_var)

    def _quick_help(self) -> None:
        """Show the Waveform Editor guide section index."""
        open_quick_help(
            self.root,
            title="Waveform Editor",
            guide_file=self.HELP_GUIDE,
            open_help=lambda: self._open_help_standard(self.HELP_GUIDE),
            open_glossary=self._open_glossary_standard,
        )

    def _close_window(self) -> None:
        """Stop playback, remove preview files and close the window."""
        audio_playback.stop_playback()
        preview.cleanup_previews(self._preview_dir)
        self._preview_dir = ""
        self._recent_previews = []
        self.root.destroy()

    # ── Opening ───────────────────────────────────────────────────────────────

    def _open(self) -> None:
        """Ask for an audio file and open it."""
        chosen = filedialog.askopenfilename(
            initialdir=os.path.dirname(self.path_var.get().strip()) or "",
            title="Open Audio File",
            filetypes=[
                (
                    "Audio files",
                    "*.wav *.flac *.aiff *.aif *.mp3 *.ogg *.m4a",
                ),
                ("All files", "*.*"),
            ],
        )
        if chosen:
            self.path_var.set(chosen)
            self._open_path(chosen)

    def _resolve_open_path(self, path: str) -> Path:
        """Return the file to open; a folder yields its first supported file."""
        target = Path(path)
        if target.is_dir():
            files = iter_audio_files(target)
            if not files:
                raise EditError(f"No supported audio files found in {target}.")
            target = Path(files[0])
        return target

    def _open_path(self, path: str) -> None:
        """Decode and display *path*, resetting history, selection and clipboard.

        Args:
            path: Audio file or folder to open.
        """
        try:
            target = self._resolve_open_path(path)
            loaded = load_audio(target)
            report = measure_buffer(loaded.audio, loaded.sample_rate)
        except (EditError, AudioSuiteError, OSError, ValueError) as exc:
            self.status_var.set(f"Could not open {os.path.basename(path)}.")
            show_error_from_exception(exc, title="Open Error")
            return

        audio_playback.stop_playback()
        preview.cleanup_previews(self._preview_dir)
        self._preview_dir = ""
        self._preview_counter = 0
        self._recent_previews = []

        self._source = str(target)
        self.path_var.set(str(target))
        self._loaded = loaded
        self._sample_rate = loaded.sample_rate
        self._history = EditHistory(loaded.audio, report)
        self._original_audio = loaded.audio
        self._original_report = report
        self._saved_step = self._history.current
        self._last_save_batch = None
        self._selection = None
        self._clipboard = None
        self._playhead_frame = 0
        duration_s = loaded.audio.shape[1] / float(loaded.sample_rate)
        self._viewport = TimeViewport.full(duration_s)
        self._clear_selection()
        self.audition_var.set("Ready.")
        self._show_document()
        self._refresh_buttons()
        self._update_playhead_label()
        status = (
            f"{target.name}: {loaded.audio.shape[0]} channel(s), "
            f"{loaded.sample_rate} Hz, {duration_s:.2f}s"
        )
        if self._dry_run_hint:
            status += " Dry Run launch: the window writes nothing automatically."
        if self.in_place_var.get():
            if self._is_wav_flac():
                status += " In-place is ticked: use Save over original."
            else:
                status += " In-place is ticked; use Save As for this format."
        self.status_var.set(status)

    # ── Document state ────────────────────────────────────────────────────────

    def _duration_s(self) -> float:
        """Return the current buffer's duration in seconds."""
        if self._history is None or self._sample_rate <= 0:
            return 0.0
        return int(self._history.current.audio.shape[1]) / float(self._sample_rate)

    def _is_wav_flac(self) -> bool:
        """Return whether the open source can be rewritten in place."""
        return Path(self._source).suffix.lower() in IN_PLACE_EXTENSIONS

    def _is_dirty(self) -> bool:
        """Return whether the document differs from the last written state."""
        return (
            self._history is not None
            and self._saved_step is not None
            and self._history.current is not self._saved_step
        )

    def _clamp_playhead(self) -> None:
        """Keep the playhead inside the current buffer."""
        if self._history is None:
            self._playhead_frame = 0
            return
        total = int(self._history.current.audio.shape[1])
        self._playhead_frame = max(0, min(self._playhead_frame, total - 1))

    def _update_playhead_label(self) -> None:
        """Refresh the playhead readout."""
        if self._history is None or self._sample_rate <= 0:
            self.playhead_var.set("Playhead: -")
            return
        seconds = self._playhead_frame / float(self._sample_rate)
        self.playhead_var.set(f"Playhead: {seconds:.3f} s")

    def _show_document(self) -> None:
        """Draw the current step with its selection and playhead."""
        if self._history is None or self._sample_rate <= 0:
            return
        duration_s = self._duration_s()
        viewport = self._viewport or TimeViewport.full(duration_s)
        viewport = viewport.clamped(duration_s)
        self._viewport = viewport
        self._canvas.show(
            self._history.current.audio,
            self._sample_rate,
            viewport,
            selection=self._selection,
            playhead_s=self._playhead_frame / float(self._sample_rate),
        )

    @staticmethod
    def _set_enabled(widget: Any, enabled: bool) -> None:
        """Enable or disable *widget*."""
        widget.config(state="normal" if enabled else "disabled")

    def _refresh_buttons(self) -> None:
        """Enable the controls the current document state allows."""
        controls = self._controls
        loaded = self._history is not None
        history = self._history
        self._set_enabled(controls.crop_button, loaded)
        self._set_enabled(controls.delete_button, loaded)
        self._set_enabled(controls.copy_button, loaded)
        self._set_enabled(controls.fade_in_button, loaded)
        self._set_enabled(controls.fade_out_button, loaded)
        self._set_enabled(controls.paste_button, loaded and self._clipboard is not None)
        self._set_enabled(controls.gain_button, loaded)
        self._set_enabled(controls.normalise_button, loaded)
        self._set_enabled(controls.apply_script_button, loaded)
        self._set_enabled(controls.zoom_in_button, loaded)
        self._set_enabled(controls.zoom_out_button, loaded)
        self._set_enabled(controls.full_view_button, loaded)
        self._set_enabled(controls.undo_button, bool(history and history.can_undo))
        self._set_enabled(controls.redo_button, bool(history and history.can_redo))
        self._set_enabled(controls.play_button, loaded)
        self._set_enabled(controls.play_pointer_button, loaded)
        self._set_enabled(controls.stop_button, loaded)
        self._set_enabled(controls.play_original_button, loaded)
        self._set_enabled(controls.play_edited_button, loaded)
        self._set_enabled(controls.save_as_button, loaded)
        self._set_enabled(
            controls.save_over_button,
            loaded and self._is_wav_flac() and self._is_dirty(),
        )
        self._set_enabled(controls.undo_save_button, self._last_save_batch is not None)
        self._set_enabled(controls.dry_run_button, loaded)

    # ── Selection and editing ─────────────────────────────────────────────────

    def _parse_selection_entries(self, *, require: bool) -> TimeSelection | None:
        """Turn the start and end entries into a selection.

        Args:
            require: When True, a blank selection raises ``EditError``.

        Returns:
            The selection, or ``None`` when both fields are blank and not
            required.

        Raises:
            EditError: If the fields are malformed or no selection exists when
                one is required.
            SelectionError: If the values describe no frames inside the audio.
        """
        if self._history is None:
            raise EditError("Open an audio file first.")
        raw_start = self.start_var.get().strip()
        raw_end = self.end_var.get().strip()
        if not raw_start and not raw_end:
            if require:
                raise EditError(
                    "Select a range first: drag on the waveform or type start "
                    "and end times."
                )
            return None
        try:
            start = float(raw_start or "0")
            end = None if not raw_end else float(raw_end)
        except ValueError as exc:
            raise EditError("Start and end must be numbers of seconds.") from exc
        total = int(self._history.current.audio.shape[1])
        return selection_from_seconds(start, end, self._sample_rate, total)

    def _read_selection(self, *, require: bool) -> TimeSelection | None:
        """Return the exact selection, keeping drag ranges frame-accurate.

        A drag stores its exact frame range while the entries show rounded
        seconds.  When the entries still match that text, the stored selection
        is returned unchanged; typing new values replaces it.

        Args:
            require: When True, a blank selection raises ``EditError``.

        Returns:
            The selection, or ``None`` when both fields are blank and not
            required.

        Raises:
            EditError: If the fields are malformed or no selection exists when
                one is required.
            SelectionError: If the values describe no frames inside the audio.
        """
        raw_start = self.start_var.get().strip()
        raw_end = self.end_var.get().strip()
        if not raw_start and not raw_end:
            self._selection = None
            self._selection_key = None
            if require:
                raise EditError(
                    "Select a range first: drag on the waveform or type start "
                    "and end times."
                )
            return None
        if self._selection is not None and self._selection_key == (
            raw_start,
            raw_end,
        ):
            return self._selection
        selection = self._parse_selection_entries(require=require)
        self._selection = selection
        self._selection_key = (raw_start, raw_end)
        return selection

    def _clear_selection(self) -> None:
        """Drop the current selection and clear its entries."""
        self._selection = None
        self._selection_key = None
        self._syncing_selection = True
        try:
            self.start_var.set("")
            self.end_var.set("")
        finally:
            self._syncing_selection = False

    def _on_selection_entry_changed(self, *_args: object) -> None:
        """Keep the canvas shade in step with typed selection values."""
        if self._syncing_selection or self._history is None:
            return
        raw_start = self.start_var.get().strip()
        raw_end = self.end_var.get().strip()
        if not raw_start and not raw_end:
            if self._selection is not None:
                self._selection = None
                self._selection_key = None
                self._show_document()
            return
        try:
            selection = self._parse_selection_entries(require=False)
        except (EditError, SelectionError, ValueError):
            if self._selection is not None:
                self._selection = None
                self._selection_key = None
                self._show_document()
            return
        self._selection = selection
        self._selection_key = (raw_start, raw_end)
        self._show_document()

    def _edit_failed(self, exc: Exception) -> None:
        """Show an edit or selection problem in the status line."""
        self.status_var.set(str(exc))

    def _run_guarded(self, action: Callable[[], None]) -> None:
        """Run *action*, reporting edit and selection errors in the status line."""
        try:
            action()
        except (EditError, SelectionError, ValueError) as exc:
            self._edit_failed(exc)

    def _apply_change(
        self,
        result: EditResult | ScriptResult,
        label: str,
        *,
        reset_view: bool = False,
        playhead_frame: int | None = None,
    ) -> None:
        """Push an edit result into the history and redraw."""
        assert self._history is not None
        audio_playback.stop_playback()
        self._history.push(result.audio, label, result.report)
        self._clear_selection()
        if playhead_frame is not None:
            self._playhead_frame = playhead_frame
        self._clamp_playhead()
        duration_s = self._duration_s()
        if reset_view or self._viewport is None:
            self._viewport = TimeViewport.full(duration_s)
        else:
            self._viewport = self._viewport.clamped(duration_s)
        self._show_document()
        self._refresh_buttons()
        self._update_playhead_label()
        self.status_var.set(f"{label}: {_describe_report(result.report)}")

    def _required_selection(self) -> TimeSelection:
        """Return the current selection or raise a user-facing error."""
        selection = self._read_selection(require=True)
        assert selection is not None
        return selection

    def _crop(self) -> None:
        """Crop the buffer to the selection."""
        self._run_guarded(self._do_crop)

    def _do_crop(self) -> None:
        """Apply the Crop action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        selection = self._required_selection()
        result = crop(
            self._history.current.audio,
            selection,
            sample_rate=self._sample_rate,
        )
        start = selection.start_frame / float(self._sample_rate)
        end = selection.end_frame / float(self._sample_rate)
        self._apply_change(
            result,
            f"crop {start:.3f}-{end:.3f}s",
            reset_view=True,
        )

    def _delete(self) -> None:
        """Delete the selection."""
        self._run_guarded(self._do_delete)

    def _do_delete(self) -> None:
        """Apply the Delete action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        selection = self._required_selection()
        result = delete(
            self._history.current.audio,
            selection,
            sample_rate=self._sample_rate,
        )
        start = selection.start_frame / float(self._sample_rate)
        end = selection.end_frame / float(self._sample_rate)
        self._apply_change(
            result,
            f"delete {start:.3f}-{end:.3f}s",
            reset_view=True,
        )

    def _copy(self) -> None:
        """Copy the selection into the window clipboard."""
        self._run_guarded(self._do_copy)

    def _do_copy(self) -> None:
        """Apply the Copy action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        selection = self._required_selection()
        result = copy_selection(
            self._history.current.audio,
            selection,
            sample_rate=self._sample_rate,
        )
        self._clipboard = result.audio
        start = selection.start_frame / float(self._sample_rate)
        length = selection.length_frames / float(self._sample_rate)
        self.status_var.set(f"Copied {length:.3f}s from {start:.3f}s.")
        self._refresh_buttons()

    def _paste(self) -> None:
        """Paste the clipboard into the buffer."""
        self._run_guarded(self._do_paste)

    def _do_paste(self) -> None:
        """Apply the Paste action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        if self._clipboard is None:
            raise EditError("The clipboard is empty. Copy a range first.")
        selection = self._read_selection(require=False)
        total = int(self._history.current.audio.shape[1])
        at_frame = (
            selection.start_frame if selection is not None else self._playhead_frame
        )
        at_frame = max(0, min(at_frame, total))
        result = paste(
            self._history.current.audio,
            self._clipboard,
            at_frame,
            sample_rate=self._sample_rate,
        )
        clip_frames = int(self._clipboard.shape[1])
        self._apply_change(
            result,
            f"paste {clip_frames / float(self._sample_rate):.3f}s at "
            f"{at_frame / float(self._sample_rate):.3f}s",
            reset_view=True,
            playhead_frame=at_frame + clip_frames,
        )

    def _fade_in(self) -> None:
        """Fade the selection in."""
        self._run_guarded(lambda: self._do_fade(incoming=True))

    def _fade_out(self) -> None:
        """Fade the selection out."""
        self._run_guarded(lambda: self._do_fade(incoming=False))

    def _do_fade(self, *, incoming: bool) -> None:
        """Apply Fade in or Fade out to the selection."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        selection = self._required_selection()
        curve = self.curve_var.get().strip() or "linear"
        if curve not in FADE_CURVES:
            raise EditError(
                f"The fade curve must be one of {', '.join(FADE_CURVES)}, "
                f"not {curve!r}."
            )
        audio = self._history.current.audio
        fade_curve = cast(FadeCurve, curve)
        if incoming:
            result = apply_fade_in(
                audio, selection, fade_curve, sample_rate=self._sample_rate
            )
            name = "fade-in"
        else:
            result = apply_fade_out(
                audio, selection, fade_curve, sample_rate=self._sample_rate
            )
            name = "fade-out"
        start = selection.start_frame / float(self._sample_rate)
        end = selection.end_frame / float(self._sample_rate)
        self._apply_change(result, f"{name} {start:.3f}-{end:.3f}s ({curve})")

    def _gain(self) -> None:
        """Apply the gain entry to the selection or the whole buffer."""
        self._run_guarded(self._do_gain)

    def _do_gain(self) -> None:
        """Apply the Gain action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        value = _parse_number(
            self.gain_var.get(), "Gain must be a number in dB, for example -3."
        )
        selection = self._read_selection(require=False)
        result = gain(
            self._history.current.audio,
            value,
            selection,
            sample_rate=self._sample_rate,
        )
        where = ""
        if selection is not None:
            start = selection.start_frame / float(self._sample_rate)
            end = selection.end_frame / float(self._sample_rate)
            where = f" {start:.3f}-{end:.3f}s"
        self._apply_change(result, f"gain {value:+g} dB{where}")

    def _normalise(self) -> None:
        """Peak-normalise the selection or the whole buffer."""
        self._run_guarded(self._do_normalise)

    def _do_normalise(self) -> None:
        """Apply the Normalise action."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        target = _parse_number(
            self.normalise_var.get(),
            "The peak target must be a number in dBFS, for example -1.",
        )
        selection = self._read_selection(require=False)
        result = normalise(
            self._history.current.audio,
            target,
            selection,
            sample_rate=self._sample_rate,
        )
        where = ""
        if selection is not None:
            start = selection.start_frame / float(self._sample_rate)
            end = selection.end_frame / float(self._sample_rate)
            where = f" {start:.3f}-{end:.3f}s"
        self._apply_change(result, f"normalise {target:g} dBFS{where}")

    def _apply_script(self) -> None:
        """Apply the comma-separated edit script in memory."""
        self._run_guarded(self._do_script)

    def _do_script(self) -> None:
        """Apply the typed or saved edit script as one history step."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        specs = parse_edit_text(self.script_var.get())
        result = apply_edit_script(
            self._history.current.audio, self._sample_rate, specs
        )
        self._apply_change(
            result,
            f"script: {', '.join(result.labels)}",
            reset_view=True,
        )

    def _undo(self) -> None:
        """Step back one edit and redraw."""
        if self._history is None or not self._history.undo():
            return
        audio_playback.stop_playback()
        self._clear_selection()
        self._clamp_playhead()
        if self._viewport is not None:
            self._viewport = self._viewport.clamped(self._duration_s())
        self._show_document()
        self._refresh_buttons()
        self._update_playhead_label()
        self.status_var.set(
            f"Undid one step; {len(self._history.labels)} edit(s) remain applied."
        )

    def _redo(self) -> None:
        """Step forward one undone edit and redraw."""
        if self._history is None or not self._history.redo():
            return
        audio_playback.stop_playback()
        self._clear_selection()
        self._clamp_playhead()
        if self._viewport is not None:
            self._viewport = self._viewport.clamped(self._duration_s())
        self._show_document()
        self._refresh_buttons()
        self._update_playhead_label()
        self.status_var.set(f"Re-applied: {self._history.current.label}")

    # ── View, selection and playhead ──────────────────────────────────────────

    def _zoom(self, factor: float) -> None:
        """Zoom the visible window around its centre."""
        if self._history is None or self._viewport is None:
            return
        centre = (self._viewport.start_s + self._viewport.end_s) / 2.0
        try:
            zoomed = self._viewport.zoomed(factor, centre, self._duration_s())
        except ValueError:
            return
        self._viewport = zoomed
        self._show_document()

    def _zoom_in(self) -> None:
        """Zoom in one step."""
        self._zoom(0.8)

    def _zoom_out(self) -> None:
        """Zoom out one step."""
        self._zoom(1.25)

    def _full_view(self) -> None:
        """Return the canvas to the whole file."""
        if self._history is None:
            return
        self._viewport = TimeViewport.full(self._duration_s())
        self._show_document()

    def _on_view_change(self, viewport: TimeViewport) -> None:
        """Show the window the canvas's scroll wheel asked for."""
        if self._history is None:
            return
        try:
            self._viewport = viewport.clamped(self._duration_s())
        except ValueError:
            return
        self._show_document()

    def _on_selection(self, selection: TimeSelection) -> None:
        """Store a drag's exact range and show rounded seconds in the entries."""
        if self._history is None:
            return
        start = selection.start_frame / float(self._sample_rate)
        end = selection.end_frame / float(self._sample_rate)
        start_text = f"{start:.3f}"
        end_text = f"{end:.3f}"
        self._selection = selection
        self._selection_key = (start_text, end_text)
        self._syncing_selection = True
        try:
            self.start_var.set(start_text)
            self.end_var.set(end_text)
        finally:
            self._syncing_selection = False
        self._show_document()
        self._refresh_buttons()
        self.status_var.set(
            f"Selected {start:.3f}s to {end:.3f}s "
            f"({selection.length_frames / float(self._sample_rate):.3f}s)."
        )

    def _on_seek(self, time_s: float) -> None:
        """Move the playhead to the time a click describes."""
        if self._history is None:
            return
        total = int(self._history.current.audio.shape[1])
        frame = int(round(time_s * self._sample_rate))
        self._playhead_frame = max(0, min(frame, total - 1))
        self._update_playhead_label()
        self._show_document()
        self.status_var.set(
            f"Playhead at {self._playhead_frame / float(self._sample_rate):.3f}s."
        )

    # ── Playback ──────────────────────────────────────────────────────────────

    def _play_preview(
        self,
        audio: FloatBuffer,
        *,
        start_frame: int = 0,
        gain_db: float = 0.0,
        label: str = "edited audio",
    ) -> bool:
        """Write a temporary WAV and hand it to the shared playback layer."""
        try:
            if not self._preview_dir:
                self._preview_dir = str(preview.make_preview_folder())
            self._preview_counter += 1
            path = preview.write_preview(
                self._preview_dir,
                f"preview_{self._preview_counter:04d}.wav",
                audio,
                self._sample_rate,
                start_frame=start_frame,
                gain_db=gain_db,
            )
        except (EditError, OSError) as exc:
            self._edit_failed(exc)
            return False
        played = audio_playback.play_audio(path)
        self._replace_preview_file(path)
        if played:
            self.audition_var.set(f"Playing {label}.")
            return True
        self.audition_var.set(audio_playback.describe_failure(path))
        return False

    def _replace_preview_file(self, path: Path) -> None:
        """Keep the last two preview files and remove older ones."""
        if path not in self._recent_previews:
            self._recent_previews.append(path)
        while len(self._recent_previews) > 2:
            old = self._recent_previews.pop(0)
            try:
                old.unlink(missing_ok=True)
            except OSError:
                logger.debug("Could not remove old preview %s", old)

    def _play(self) -> None:
        """Play the edited audio from the start."""
        self._run_guarded(self._do_play)

    def _do_play(self) -> None:
        """Start playback from frame 0."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        self._play_preview(self._history.current.audio, label="edited audio")

    def _play_from_pointer(self) -> None:
        """Play the edited audio from the playhead."""
        self._run_guarded(self._do_play_from_pointer)

    def _do_play_from_pointer(self) -> None:
        """Start playback from the current playhead."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        seconds = self._playhead_frame / float(self._sample_rate)
        self._play_preview(
            self._history.current.audio,
            start_frame=self._playhead_frame,
            label=f"edited audio from {seconds:.3f}s",
        )

    def _ab_gains(self) -> tuple[float, float]:
        """Return the level-match gains for the original and edited sides."""
        history = self._history
        if history is None or not self.level_match_var.get():
            return 0.0, 0.0
        if self._original_audio is None:
            return 0.0, 0.0
        original_report = self._original_report or measure_buffer(
            self._original_audio, self._sample_rate
        )
        edited_report = history.current.report or measure_buffer(
            history.current.audio, self._sample_rate
        )
        return preview.match_gains(original_report, edited_report)

    def _play_original(self) -> None:
        """Play the original side of the A/B pair."""
        self._run_guarded(self._do_play_original)

    def _do_play_original(self) -> None:
        """Start original playback with the current level-match setting."""
        if self._history is None or self._original_audio is None:
            raise EditError("Open an audio file first.")
        gain_original, _gain_edited = self._ab_gains()
        matched = " (level matched)" if self.level_match_var.get() else ""
        self._play_preview(
            self._original_audio,
            gain_db=gain_original,
            label=f"original{matched}",
        )

    def _play_edited(self) -> None:
        """Play the edited side of the A/B pair."""
        self._run_guarded(self._do_play_edited)

    def _do_play_edited(self) -> None:
        """Start edited playback with the current level-match setting."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        _gain_original, gain_edited = self._ab_gains()
        matched = " (level matched)" if self.level_match_var.get() else ""
        self._play_preview(
            self._history.current.audio,
            gain_db=gain_edited,
            label=f"edited{matched}",
        )

    def _stop(self) -> None:
        """Stop any in-flight playback."""
        audio_playback.stop_playback()
        self.audition_var.set("Stopped.")
        self.status_var.set("Playback stopped.")

    # ── Saving and dry run ────────────────────────────────────────────────────

    def _default_copy_format(self) -> str:
        """Return the format Save As suggests for the open source."""
        fmt = parameters.normalize_format(self.output_format_var.get())
        if fmt in ("wav", "flac"):
            return fmt
        if not self._source:
            return "wav"
        return output_format_for(Path(self._source), fmt)

    def _save_as(self) -> None:
        """Ask for a destination and write a WAV or FLAC copy."""
        if self._history is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        source = Path(self._source)
        suggested_format = self._default_copy_format()
        output_dir = self.output_dir_var.get().strip()
        initial_dir = (
            output_dir
            if output_dir and Path(output_dir).is_dir()
            else str(source.parent)
        )
        destination = filedialog.asksaveasfilename(
            initialdir=initial_dir,
            initialfile=f"{source.stem}_edited.{suggested_format}",
            title="Save Edited Audio As",
            defaultextension=f".{suggested_format}",
            filetypes=[("WAV audio", "*.wav"), ("FLAC audio", "*.flac")],
        )
        if not destination:
            return
        target = Path(destination)
        suffix = target.suffix.lower()
        if not suffix:
            suffix = f".{suggested_format}"
            target = Path(f"{destination}{suffix}")
        if suffix not in (".wav", ".flac"):
            messagebox.showwarning(
                "Save As Format", "Save As writes WAV and FLAC files only."
            )
            self.status_var.set("Save As writes WAV and FLAC files only.")
            return
        if self._same_path(target, source):
            messagebox.showwarning(
                "Save As",
                "Choose a different name. To replace the open source, use "
                "Save over original so that Undo save can restore it.",
            )
            self.status_var.set(
                "Save As cannot overwrite the open source; use Save over original."
            )
            return
        fmt = "FLAC" if suffix == ".flac" else "WAV"
        subtype = self._loaded.subtype if self._loaded is not None else None
        try:
            save_copy(
                target,
                self._history.current.audio,
                self._sample_rate,
                fmt=fmt,
                subtype=subtype,
            )
        except (EditError, OSError, ValueError) as exc:
            show_error_from_exception(exc, title="Save Error")
            self.status_var.set("The edit could not be written.")
            return
        self.status_var.set(f"Saved {target.name} ({fmt}, {self._sample_rate} Hz).")

    @staticmethod
    def _same_path(first: Path, second: Path) -> bool:
        """Return whether two paths name the same file on this system."""
        return os.path.normcase(str(first.resolve())) == os.path.normcase(
            str(second.resolve())
        )

    def _save_over_original(self) -> None:
        """Rewrite the source inside one undo batch after a confirmation."""
        if self._history is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        if not self._is_wav_flac():
            messagebox.showwarning(
                "Save over original",
                "Save over original keeps only WAV and FLAC files. "
                "Use Save As for other formats.",
            )
            return
        if not self._is_dirty():
            return
        if not messagebox.askyesno(
            "Save over original",
            f"Replace the original file?\n\n{self._source}\n\n"
            "Undo save can restore it while this window stays open.",
        ):
            return
        subtype = self._loaded.subtype if self._loaded is not None else None
        try:
            batch_id = save_in_place(
                self._source,
                self._history.current.audio,
                self._sample_rate,
                subtype=subtype,
            )
        except (EditError, OSError, ValueError) as exc:
            show_error_from_exception(exc, title="Save Error")
            self.status_var.set("The edit could not be written.")
            return
        self._last_save_batch = batch_id
        self._saved_step = self._history.current
        self._refresh_buttons()
        self.status_var.set(
            f"Saved over {os.path.basename(self._source)} - undo batch {batch_id[:8]}"
        )

    def _undo_save(self) -> None:
        """Put the file back as it was before the last overwrite save."""
        batch_id = self._last_save_batch
        if not batch_id or not self._source:
            return
        if not messagebox.askyesno(
            "Undo Save", "Put the file back as it was before the last save?"
        ):
            return
        try:
            result = restore_in_place(batch_id)
        except Exception as exc:  # noqa: BLE001 - reported in a dialog
            logger.error("Could not undo the save: %s", exc, exc_info=True)
            messagebox.showerror(
                "Undo Failed",
                "The save could not be undone. See the log for details.",
            )
            return
        if getattr(result, "failed", 0) or getattr(result, "errors", None):
            self.status_var.set("The saved edit could not be fully undone.")
            return
        self._last_save_batch = None
        self._open_path(self._source)
        self.status_var.set(
            f"Restored {os.path.basename(self._source)} to before the last save."
        )

    def _dry_run(self) -> None:
        """Show what Save As would write without touching any file."""
        self._run_guarded(self._do_dry_run)

    def _do_dry_run(self) -> None:
        """Measure the buffer and report the planned output without writing."""
        if self._history is None:
            raise EditError("Open an audio file first.")
        source = Path(self._source)
        report = measure_buffer(self._history.current.audio, self._sample_rate)
        in_place = bool(self.in_place_var.get())
        output_dir = self.output_dir_var.get().strip()
        output_format = parameters.normalize_format(self.output_format_var.get())
        if (
            in_place
            and self._is_wav_flac()
            and not output_dir
            and output_format == str(parameters.OUTPUT_FORMAT.default)
        ):
            plan = (
                f"Dry run: would write over {source} (in place; use Save over original)"
            )
        else:
            fmt = output_format_for(source, output_format)
            destination = output_path_for(source, output_dir, fmt)
            plan = f"Dry run: would write {destination}"
        self.status_var.set(
            f"{plan} ({_describe_report(report)}). Nothing was written."
        )


def main() -> None:
    """Parse the launcher argv, open the window and enter the mainloop."""
    from audio_suite_shared.styles import bootstrap_theme

    args = parse_cli_args(lambda: cli_args.parse(require_edits=False))
    root = tk.Tk()
    bootstrap_theme()
    logger.info("Waveform Editor opened; diagnostics go to %s", PROGRAM_LOG_NAME)
    WaveformEditorApp(
        root,
        apply_argv=False,
        parsed=args,
        path=args.folder_path,
    )
    root.mainloop()
