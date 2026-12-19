"""app.py — the Spectral Repair window.

One file is open at a time.  The window analyses it, draws a decimated overview,
and applies measured repairs to the region the user selects; Save writes the
document over the file and records one undoable step in the shared undo log.

Rendering is synchronous and prepared in one pass per view: the canvas only ever
receives a :class:`~spectral_repair.core.render.RenderedView`, so a scroll or a
redraw costs one reduction of an already-computed analysis, and the analysis
itself runs when a file is opened.  The plan's performance rule is "never block
the Tk thread" for a *run*; there is no run here - a single edit is one array
operation over the analysed grid - and a folder batch is the CLI's job.

Changed in 3.0.0: new module — the interactive editor and its save/undo path
(F-M2 order #5).
Changed in 3.5.1: adds the shared Quick Help section index beside Help and
Glossary.
Changed in 3.6.0: the report and status strip is packed before the spectrogram
so it is never squeezed off the bottom edge.
"""

from __future__ import annotations

import logging
import os
import tkinter as tk
from dataclasses import replace
from tkinter import filedialog, messagebox

from pydub import AudioSegment

from audio_suite_shared import styles
from audio_suite_shared.app_bootstrap import bootstrap_tool_app
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.ui_common import open_quick_help
from audio_suite_shared.ui_helpers import UIHelperMixin, show_error_from_exception
from spectral_repair.core.file_processor import (
    RepairSettings,
    analyse_segment,
    apply_to_spectrograms,
    measure_rendered,
    parse_band,
    save_repair,
    segment_from_spectrograms,
)
from spectral_repair.core.ops import OpsError, with_rendered
from spectral_repair.core.render import RenderError, Viewport, render_viewport
from spectral_repair.core.selection import SelectionError, TimeFreqSelection
from spectral_repair.core.stft import Spectrogram
from spectral_repair.core.undo import EditHistory, EditStep, open_batch, restore
from spectral_repair.ui.canvas import SpectrogramCanvas
from spectral_repair.ui.results_tab import (
    ResultsPane,
    build_results,
    format_report,
)
from spectral_repair.ui.setup_tab import (
    EDITOR_METHODS,
    EDITOR_OPERATIONS,
    EditorControls,
    build_controls,
)
from spectral_repair.utils import cli_args

#: Pixel size asked of the renderer before the canvas has been laid out.
DEFAULT_CANVAS_WIDTH = 960
DEFAULT_CANVAS_HEIGHT = 420

#: This program's own diagnostic log - what ``configure_logging("spectral_repair")``
#: writes under ``logs/``.  A run's result is in the results pane; the log is
#: where the stack behind a failure goes.
PROGRAM_LOG_NAME = "spectral_repair.log"

logger = logging.getLogger(__name__)


class SpectralRepairApp(UIHelperMixin):
    """The Spectral Repair editor window."""

    HELP_GUIDE = "Spectral_Repair_User_Guide.docx"

    def __init__(
        self,
        root: tk.Tk,
        *,
        path: str = "",
        settings: RepairSettings | None = None,
    ) -> None:
        """Build the window and open *path* when one was given.

        Args:
            root: The Tk root.
            path: An audio file to open at launch.
            settings: The launch's saved repair, used to pre-fill the panel.
        """
        self.root = root
        self.error_logger, _ = bootstrap_tool_app(
            self.root,
            "Spectral Repair",
            "spectral_repair_window",
            "spectral_repair",
            width=1340,
            height=880,
        )

        chosen = settings or RepairSettings()
        self.path_var = tk.StringVar(value=path)
        self.op_var = tk.StringVar(
            value=chosen.operation
            if chosen.operation in EDITOR_OPERATIONS
            else EDITOR_OPERATIONS[0]
        )
        self.band_var = tk.StringVar(value=chosen.band_text)
        self.start_var = tk.StringVar(value=f"{chosen.start_s:g}")
        self.end_var = tk.StringVar(value=f"{chosen.end_s:g}")
        self.db_var = tk.StringVar(value=f"{chosen.attenuation_db:g}")
        self.method_var = tk.StringVar(
            value=chosen.method
            if chosen.method in EDITOR_METHODS
            else EDITOR_METHODS[0]
        )
        self.n_fft_var = tk.StringVar(value=str(chosen.n_fft))

        self._source: str = ""
        self._audio: AudioSegment | None = None
        self._history: EditHistory | None = None
        self._saved_step: EditStep | None = None
        self._last_save_batch: str | None = None
        self._showing_before = False
        self._viewport: Viewport | None = None
        self._selection: TimeFreqSelection | None = None

        self._controls: EditorControls
        self._canvas: SpectrogramCanvas
        self._results: ResultsPane
        self._build_ui()

        if self.path_var.get().strip():
            self._open_path(self.path_var.get().strip())

    # ── Construction ──────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """Lay out the panel, the canvas, the report and the Help button."""
        self.root.title("Spectral Repair")

        outer = tk.Frame(self.root, bg=styles.BG_APP, padx=12, pady=10)
        outer.pack(fill="both", expand=True)
        body = tk.Frame(outer, bg=styles.BG_WHITE)
        body.pack(fill="both", expand=True)

        self._controls = build_controls(
            body,
            path_var=self.path_var,
            op_var=self.op_var,
            band_var=self.band_var,
            start_var=self.start_var,
            end_var=self.end_var,
            db_var=self.db_var,
            method_var=self.method_var,
            n_fft_var=self.n_fft_var,
            on_open=self._open,
            on_apply=self._apply,
            on_save=self._save,
            on_undo_save=self._undo_save,
            on_undo=self._undo,
            on_redo=self._redo,
            on_toggle=self._toggle_before,
            on_zoom=self._full_view,
        )

        right = tk.Frame(body, bg=styles.BG_WHITE)
        right.pack(side=tk.LEFT, fill="both", expand=True)
        # Pack the report and status strip first so it keeps its rows: the
        # spectrogram below asks for more height than the window has, and a
        # strip packed after it is squeezed off the bottom edge.
        results_frame = tk.Frame(right, bg=styles.BG_WHITE)
        results_frame.pack(side=tk.BOTTOM, fill="x")
        self._results = build_results(results_frame)

        canvas_frame = tk.Frame(right, bg=styles.BG_WHITE)
        canvas_frame.pack(fill="both", expand=True)
        self._canvas = SpectrogramCanvas(
            canvas_frame,
            on_selection=self._on_selection,
            on_view_change=self._show_viewport,
        )
        self._canvas.widget.pack(fill="both", expand=True)

        # Changed in 3.4.0: Glossary beside Help, in one row so neither button
        # can cover the other at the bottom-right corner.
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

    def _quick_help(self) -> None:
        """Show the Spectral Repair guide section index."""
        open_quick_help(
            self.root,
            title="Spectral Repair",
            guide_file=self.HELP_GUIDE,
            open_help=lambda: self._open_help_standard(self.HELP_GUIDE),
            open_glossary=self._open_glossary_standard,
        )

    # ── Opening ───────────────────────────────────────────────────────────────

    def _open(self) -> None:
        """Ask for an audio file and open it."""
        chosen = filedialog.askopenfilename(
            initialdir=os.path.dirname(self.path_var.get().strip()) or "",
            title="Open Audio File",
            filetypes=[
                ("Audio files", "*.wav *.flac *.aiff *.aif *.mp3 *.ogg *.m4a"),
                ("All files", "*.*"),
            ],
        )
        if chosen:
            self.path_var.set(chosen)
            self._open_path(chosen)

    def _open_path(self, path: str) -> None:
        """Decode, analyse and draw *path*.

        Args:
            path: The audio file to open.
        """
        try:
            audio = AudioSegment.from_file(path)
            spectrograms = analyse_segment(audio, self._settings_from_widgets())
        except (AudioSuiteError, OSError, ValueError) as exc:
            self._results.status(f"Could not open {os.path.basename(path)}.")
            show_error_from_exception(exc, title="Open Error")
            return

        self._source = path
        self._audio = audio
        self._history = EditHistory(spectrograms)
        self._saved_step = self._history.current
        self._last_save_batch = None
        self._showing_before = False
        self._selection = None
        self._viewport = Viewport.full(spectrograms[0])
        self._render()
        self._refresh_buttons()
        self._results.show("")
        self._results.status(
            f"{os.path.basename(path)}: {audio.channels} channel(s), "
            f"{audio.frame_rate} Hz, {len(audio) / 1000.0:.2f}s"
        )

    # ── Settings ──────────────────────────────────────────────────────────────

    def _settings_from_widgets(self) -> RepairSettings:
        """Build a repair from the panel's values.

        Returns:
            The settings the Apply button would use.

        Raises:
            ValueError: If a field is not a number or the band is malformed.
        """
        try:
            low_hz, high_hz = parse_band(self.band_var.get().strip())
            start_s = float(self.start_var.get().strip() or "0")
            end_s = float(self.end_var.get().strip() or "0")
            attenuation_db = float(self.db_var.get().strip() or "-12")
            n_fft = int(float(self.n_fft_var.get().strip() or "2048"))
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return RepairSettings(
            operation=self.op_var.get(),
            band_low_hz=low_hz,
            band_high_hz=high_hz,
            start_s=start_s,
            end_s=end_s,
            attenuation_db=attenuation_db,
            method=self.method_var.get(),
            n_fft=n_fft,
        )

    def _document_settings(self, settings: RepairSettings) -> RepairSettings:
        """Pin *settings* to the opened document's analysis grid.

        The FFT size is an opening-time choice: applying an edit with a
        different window would describe a different grid than the one drawn.

        Args:
            settings: The panel's repair.

        Returns:
            The repair with the document's analysis parameters.
        """
        if self._history is None:
            return settings
        spectrogram = self._history.current.spectrograms[0]
        return replace(
            settings,
            n_fft=spectrogram.n_fft,
            hop_length=spectrogram.hop_length,
            window=spectrogram.window,
        )

    # ── Actions ───────────────────────────────────────────────────────────────

    def _on_selection(self, selection: TimeFreqSelection) -> None:
        """Copy a drag's region into the panel's fields.

        Args:
            selection: The region the user dragged.
        """
        self._selection = selection
        self.band_var.set(f"{selection.low_hz:.0f}-{selection.high_hz:.0f}")
        self.start_var.set(f"{selection.start_s:.3f}")
        self.end_var.set(f"{selection.end_s:.3f}")
        self._results.status(
            f"Selected {selection.low_hz:.0f}-{selection.high_hz:.0f} Hz "
            f"between {selection.start_s:.3f}s and {selection.end_s:.3f}s"
        )

    def _apply(self) -> None:
        """Apply the panel's operation to the current document."""
        if self._history is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        try:
            settings = self._document_settings(self._settings_from_widgets())
            edited, report = apply_to_spectrograms(
                self._history.current.spectrograms, settings
            )
        except (ValueError, SelectionError, OpsError) as exc:
            self._results.status(str(exc))
            return

        # The band is measured in the audio this edit renders as well as in the
        # mask, because the two differ: the mask writes the full attenuation,
        # the audio keeps its band's leakage and falls less.
        if self._audio is not None:
            report = with_rendered(
                report,
                measure_rendered(
                    self._audio,
                    segment_from_spectrograms(self._audio, edited),
                    settings,
                ),
            )
        self._history.push(edited, settings.describe(), report, settings)
        self._showing_before = False
        self._render()
        self._refresh_buttons()
        self._results.show(format_report(report, settings))
        self._results.status(f"Applied: {settings.describe()}")

    def _save(self) -> None:
        """Write the document over its source and record one undoable step."""
        if self._history is None or self._audio is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        if self._showing_before:
            self._toggle_before()
        step = self._history.current
        try:
            with open_batch() as batch_id:
                saved = save_repair(
                    self._source,
                    self._audio,
                    step.spectrograms,
                    step.settings,
                )
        except (AudioSuiteError, OSError, ValueError) as exc:
            show_error_from_exception(exc, title="Save Error")
            self._results.status("The repair could not be written.")
            return

        self._saved_step = step
        self._last_save_batch = batch_id
        self._refresh_buttons()
        # The save reports the band it measured in the written audio, so the
        # status line and the file agree with each other.
        heard = ""
        if saved.rendered is not None:
            heard = f" - band {saved.rendered.change_db:+.1f} dB in the audio"
        self._results.status(
            f"Saved {os.path.basename(self._source)}{heard} - undo batch {batch_id[:8]}"
        )

    def _undo_save(self) -> None:
        """Put the file back as it was before the last save, after a question."""
        batch_id = getattr(self, "_last_save_batch", None)
        if not batch_id or not self._source:
            return
        if not messagebox.askyesno(
            "Undo Save", "Put the file back as it was before the last save?"
        ):
            return
        try:
            result = restore(batch_id)
        except Exception as exc:  # noqa: BLE001 - reported in a dialog
            logger.error("Could not undo the save: %s", exc, exc_info=True)
            messagebox.showerror(
                "Undo Failed",
                "The save could not be undone. See the log for details.",
            )
            return
        if getattr(result, "failed", 0) or getattr(result, "errors", None):
            self._results.status("The saved repair could not be fully undone.")
            return
        self._last_save_batch = None
        self._open_path(self._source)
        self._results.status(
            f"Restored {os.path.basename(self._source)} to before the last save."
        )

    def _undo(self) -> None:
        """Step back one edit and redraw."""
        if self._history is None or not self._history.undo():
            return
        self._render()
        self._refresh_buttons()
        self._results.status(
            f"Undid one step; {len(self._history.labels)} edit(s) remain applied."
        )

    def _redo(self) -> None:
        """Step forward one undone edit and redraw."""
        if self._history is None or not self._history.redo():
            return
        self._render()
        self._refresh_buttons()
        step = self._history.current
        self._results.status(f"Re-applied: {step.label}")

    def _toggle_before(self) -> None:
        """Show the file as it was opened, or the current document."""
        if self._history is None:
            return
        self._showing_before = not self._showing_before
        self._render()
        self._refresh_buttons()
        self._results.status(
            "Showing the file as opened."
            if self._showing_before
            else "Showing the edit."
        )

    def _full_view(self) -> None:
        """Return the canvas to the whole file."""
        if self._history is None:
            return
        spectrogram = self._current_spectrogram()
        self._viewport = Viewport.full(spectrogram)
        self._render()

    def _show_viewport(self, viewport: Viewport) -> None:
        """Re-render the document for a viewport the canvas asked for.

        Args:
            viewport: The window the scroll wheel described.
        """
        if self._history is None:
            return
        self._viewport = viewport
        self._render()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _current_spectrogram(self) -> Spectrogram:
        """Return the analysis the canvas should draw."""
        assert self._history is not None
        step = self._history.original if self._showing_before else self._history.current
        return step.spectrograms[0]

    def _render(self) -> None:
        """Reduce the current viewport and hand it to the canvas."""
        if self._history is None:
            return
        spectrogram = self._current_spectrogram()
        viewport = self._viewport or Viewport.full(spectrogram)
        width = max(self._canvas.widget.winfo_width(), DEFAULT_CANVAS_WIDTH) // 2
        height = max(self._canvas.widget.winfo_height(), DEFAULT_CANVAS_HEIGHT) // 2
        try:
            view = render_viewport(spectrogram, viewport, width=width, height=height)
        except RenderError as exc:  # pragma: no cover - a 1x1 window only
            self._results.status(str(exc))
            return
        self._viewport = view.viewport
        self._canvas.show(view)

    def _refresh_buttons(self) -> None:
        """Enable the buttons the current state allows."""
        history = self._history
        if history is None:
            return
        dirty = history.current is not self._saved_step
        self._controls.save_button.config(state="normal" if dirty else "disabled")
        self._controls.undo_button.config(
            state="normal" if history.can_undo else "disabled"
        )
        self._controls.redo_button.config(
            state="normal" if history.can_redo else "disabled"
        )
        undo_save = getattr(self._controls, "undo_save_button", None)
        if undo_save is not None:
            undo_save.config(
                state="normal"
                if getattr(self, "_last_save_batch", None)
                else "disabled"
            )
        self._controls.toggle_button.config(
            text="After" if self._showing_before else "Before"
        )


def main() -> None:
    """Parse the launcher argv, pre-fill the window and enter the mainloop."""
    from audio_suite_shared.styles import bootstrap_theme

    args = parse_cli_args(cli_args.parse)
    root = tk.Tk()
    bootstrap_theme()
    logger.info("Spectral Repair opened; diagnostics go to %s", PROGRAM_LOG_NAME)
    SpectralRepairApp(root, path=args.folder_path, settings=args.settings())
    root.mainloop()
