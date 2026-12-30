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
so it is never squeezed off the bottom edge.  Adds the ordered region list,
Apply All, per-region reports and the looped before/after selection preview
(WP-2).

Changed in 4.1.0: the seven settings come from the shared parameter definition
and saved store (W4-2).  The window builds from the saved values, applies only
the CLI flags the launcher gave for that run, then installs trace-driven saves
so a launch never writes the override back.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox

from pydub import AudioSegment

from audio_suite_shared import audio_playback, styles
from audio_suite_shared.app_bootstrap import bootstrap_tool_app
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.launcher import parse_cli_args
from audio_suite_shared.ui_common import open_quick_help
from audio_suite_shared.ui_helpers import UIHelperMixin, show_error_from_exception
from spectral_repair.core import parameters
from spectral_repair.core.file_processor import (
    RepairSettings,
    analyse_segment,
    apply_to_regions,
    apply_to_spectrograms,
    measure_rendered,
    parse_band,
    save_repair,
    segment_from_spectrograms,
    settings_for_region,
)
from spectral_repair.core.ops import (
    OpsError,
    RepairReport,
    combine_rendered,
    with_rendered,
)
from spectral_repair.core.render import RenderError, Viewport, render_viewport
from spectral_repair.core.selection import (
    RegionList,
    SelectionError,
    TimeFreqSelection,
)
from spectral_repair.core.stft import Spectrogram
from spectral_repair.core.undo import EditHistory, EditStep, open_batch, restore
from spectral_repair.ui import rows as spectral_rows
from spectral_repair.ui.canvas import SpectrogramCanvas
from spectral_repair.ui.results_tab import (
    ResultsPane,
    build_results,
    format_report,
)
from spectral_repair.ui.setup_tab import EditorControls, build_controls
from spectral_repair.utils import cli_args
from spectral_repair.utils import config as spectral_config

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
        cli: cli_args.SpectralRepairArgs | None = None,
    ) -> None:
        """Build the window and open *path* when one was given.

        Args:
            root: The Tk root.
            path: An audio file to open at launch.
            cli: The parsed launcher arguments; only the flags the launcher
                gave override the saved settings, for this run only.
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

        self.path_var = tk.StringVar(value=path)
        # Changed in 4.1.0: every control opens on the shared saved value
        # (D3, W4-2).
        self.op_var = tk.StringVar(value=spectral_config.load_operation())
        self.band_var = tk.StringVar(value=spectral_config.load_band())
        self.start_var = tk.StringVar(value=spectral_config.load_start())
        self.end_var = tk.StringVar(value=spectral_config.load_end())
        self.db_var = tk.StringVar(value=spectral_config.load_attenuation())
        self.method_var = tk.StringVar(value=spectral_config.load_method())
        self.n_fft_var = tk.StringVar(value=spectral_config.load_n_fft())

        self._source: str = ""
        self._audio: AudioSegment | None = None
        self._history: EditHistory | None = None
        self._saved_step: EditStep | None = None
        self._last_save_batch: str | None = None
        self._showing_before = False
        self._viewport: Viewport | None = None
        self._selection: TimeFreqSelection | None = None
        self._regions = RegionList()
        self._preview_dir: Path | None = None

        self._controls: EditorControls
        self._canvas: SpectrogramCanvas
        self._results: ResultsPane
        self._build_ui()
        if cli is not None:
            self._apply_cli_args(cli)
        # Installed after the CLI override, so a launcher flag never saves.
        self._persist_preferences()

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
            on_add_region=self._add_region,
            on_remove_region=self._remove_region,
            on_region_select=self._on_region_select,
            on_apply_all=self._apply_all,
            on_play_before=lambda: self._preview_audio(after=False),
            on_play_after=lambda: self._preview_audio(after=True),
            on_stop=self._stop_preview,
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
        self._refresh_regions()
        try:
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        except tk.TclError:  # pragma: no cover - a root without a window manager
            logger.debug("Could not bind the close handler", exc_info=True)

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

    def _persist_preferences(self) -> None:
        """Save each shared parameter when the user changes it (D3, W4-2)."""
        spectral_rows.trace_preferences(
            {
                key: getattr(self, attr)
                for key, attr in parameters.WINDOW_VARIABLES.items()
            },
            owner=self,
            flag="_spectral_preferences_traced",
        )

    def _apply_cli_args(self, parsed: cli_args.SpectralRepairArgs) -> None:
        """Apply only the settings the Master Driver's handshake gave.

        A setting the argv did not give keeps this machine's saved choice.
        The override is for this run only: the preference traces are installed
        after this method, and opening the window saves nothing (D3, W4-2).

        Args:
            parsed: Parsed launcher arguments.
        """
        if parsed.operation_given:
            self.op_var.set(parameters.normalize_operation(parsed.operation))
        if parsed.band_given:
            self.band_var.set(
                parameters.normalize_band(
                    f"{parsed.band_low_hz:g}-{parsed.band_high_hz:g}"
                )
            )
        if parsed.attenuation_db_given:
            self.db_var.set(parameters.normalize_attenuation(parsed.attenuation_db))
        if parsed.start_s_given:
            self.start_var.set(parameters.normalize_start(parsed.start_s))
        if parsed.end_s_given:
            self.end_var.set(parameters.normalize_end(parsed.end_s))
        if parsed.method_given:
            self.method_var.set(parameters.normalize_method(parsed.method))
        if parsed.n_fft_given:
            self.n_fft_var.set(parameters.normalize_n_fft(parsed.n_fft))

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

        audio_playback.stop_playback()
        self._clear_previews()
        self._source = path
        self._audio = audio
        self._history = EditHistory(spectrograms)
        self._saved_step = self._history.current
        self._last_save_batch = None
        self._showing_before = False
        self._selection = None
        self._regions.clear()
        self._viewport = Viewport.full(spectrograms[0])
        self._render()
        self._refresh_regions()
        self._refresh_buttons()
        self._results.show("")
        self._results.status(
            f"{os.path.basename(path)}: {audio.channels} channel(s), "
            f"{audio.frame_rate} Hz, {len(audio) / 1000.0:.2f}s"
        )

    # ── Settings ──────────────────────────────────────────────────────────────

    def _settings_from_widgets(
        self, *, include_selection: bool = True
    ) -> RepairSettings:
        """Build a repair from the panel's values.

        Args:
            include_selection: When False, ignore the typed band and time
                fields and use the default selection; Apply All reads only
                the operation, gain, method and grid.

        Returns:
            The settings the Apply button would use.

        Raises:
            ValueError: If a field is not a number or the band is malformed.
        """
        attenuation_db = float(
            self.db_var.get().strip() or f"{parameters.ATTENUATION.default:g}"
        )
        n_fft = int(
            float(self.n_fft_var.get().strip() or f"{parameters.N_FFT.default:g}")
        )
        if include_selection:
            low_hz, high_hz = parse_band(self.band_var.get().strip())
            start_s = float(
                self.start_var.get().strip() or parameters.TIME_START.default
            )
            end_s = float(self.end_var.get().strip() or parameters.TIME_END.default)
        else:
            low_hz, high_hz, start_s, end_s = (
                parameters.DEFAULT_BAND_LOW_HZ,
                parameters.DEFAULT_BAND_HIGH_HZ,
                parameters.DEFAULT_START_S,
                parameters.DEFAULT_END_S,
            )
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
        """Add a drag's region to the list and copy it into the panel fields.

        Args:
            selection: The region the user dragged.
        """
        self._selection = selection
        index = self._regions.add(selection)
        self._load_region_into_fields(selection)
        self._refresh_regions()
        self._results.status(f"Region {index + 1}: {selection.describe()}")

    def _load_region_into_fields(self, region: TimeFreqSelection) -> None:
        """Show *region* in the panel's selection fields."""
        self._selection = region
        self.band_var.set(f"{region.low_hz:g}-{region.high_hz:g}")
        self.start_var.set(f"{region.start_s:.3f}")
        self.end_var.set(f"{region.end_s:.3f}")

    def _region_from_fields(self) -> TimeFreqSelection:
        """Return the panel's selection as a region, resolving a zero end.

        Raises:
            ValueError: If the fields do not describe a valid selection.
            SelectionError: If the selection has no end without an open file.
        """
        settings = self._settings_from_widgets()
        duration = len(self._audio) / 1000.0 if self._audio is not None else 0.0
        end_s = settings.end_s if settings.end_s > 0.0 else duration
        if end_s <= 0.0:
            raise SelectionError(
                "Open an audio file before adding a region whose end is 0."
            )
        return TimeFreqSelection(
            start_s=settings.start_s,
            end_s=end_s,
            low_hz=settings.band_low_hz,
            high_hz=settings.band_high_hz,
        )

    def _add_region(self) -> None:
        """Add the panel's selection to the region list."""
        if self._history is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        try:
            region = self._region_from_fields()
        except (ValueError, SelectionError) as exc:
            self._results.status(str(exc))
            return
        index = self._regions.add(region)
        self._selection = region
        self._refresh_regions()
        self._results.status(f"Region {index + 1}: {region.describe()}")

    def _remove_region(self) -> None:
        """Remove the active region from the list."""
        try:
            removed = self._regions.remove()
        except IndexError:
            return
        active = self._regions.active
        if active is not None:
            self._load_region_into_fields(active)
        else:
            self._selection = None
        self._refresh_regions()
        self._results.status(f"Removed region: {removed.describe()}")

    def _on_region_select(self) -> None:
        """Make the region the listbox selected active."""
        chosen = self._controls.region_list.curselection()
        if not chosen:
            return
        index = int(chosen[0])
        if index >= len(self._regions):
            return
        region = self._regions.select(index)
        self._load_region_into_fields(region)
        self._draw_regions()
        self._results.status(f"Region {index + 1}: {region.describe()}")

    def _refresh_regions(self) -> None:
        """Show the region list and the active choice in the panel."""
        listing = self._controls.region_list
        listing.delete(0, tk.END)
        for index, region in enumerate(self._regions.regions, start=1):
            listing.insert(tk.END, f"{index}. {region.describe()}")
        if self._regions.active_index is not None:
            listing.selection_set(self._regions.active_index)
            listing.see(self._regions.active_index)
        self._controls.remove_region_button.config(
            state="normal" if len(self._regions) else "disabled"
        )
        self._draw_regions()

    def _draw_regions(self) -> None:
        """Outline every region on the canvas, highlighting the active one."""
        self._canvas.draw_regions(self._regions.regions, self._regions.active_index)

    def _compute_pending(
        self, *, all_regions: bool
    ) -> tuple[tuple[Spectrogram, ...], RepairReport, RepairSettings]:
        """Compute the pending repair without changing the document or file."""
        assert self._history is not None
        settings = self._document_settings(
            self._settings_from_widgets(include_selection=not all_regions)
        )
        spectrograms = self._history.current.spectrograms
        if all_regions:
            regions = self._regions.regions
            if not regions:
                raise SelectionError("Add at least one region before Apply All.")
            edited, report = apply_to_regions(spectrograms, settings, regions)
            if self._audio is not None:
                rendered_audio = segment_from_spectrograms(self._audio, edited)
                measured = tuple(
                    replace(
                        item,
                        rendered=measure_rendered(
                            self._audio,
                            rendered_audio,
                            settings_for_region(settings, region),
                        ),
                    )
                    for region, item in zip(regions, report.regions, strict=True)
                )
                bands = tuple(
                    item.rendered for item in measured if item.rendered is not None
                )
                report = replace(
                    report,
                    regions=measured,
                    rendered=combine_rendered(bands) if bands else None,
                )
            return edited, report, settings
        edited, report = apply_to_spectrograms(spectrograms, settings)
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
        return edited, report, settings

    def _apply(self, *, all_regions: bool = False) -> None:
        """Apply the panel's operation to the active region or every region."""
        if self._history is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        try:
            edited, report, settings = self._compute_pending(all_regions=all_regions)
        except (ValueError, SelectionError, OpsError) as exc:
            self._results.status(str(exc))
            return
        label = settings.describe_report(report)
        self._history.push(edited, label, report, settings)
        self._showing_before = False
        self._render()
        self._refresh_buttons()
        self._results.show(format_report(report, settings))
        self._results.status(f"Applied: {label}")

    def _apply_all(self) -> None:
        """Apply the operation to every region in the list."""
        self._apply(all_regions=True)

    def _ensure_preview_dir(self) -> Path:
        """Return the folder holding the temporary preview WAV files."""
        if self._preview_dir is None or not self._preview_dir.is_dir():
            self._preview_dir = Path(tempfile.mkdtemp(prefix="spectral_preview_"))
        return self._preview_dir

    def _clear_previews(self) -> None:
        """Remove preview files written for the looped audition."""
        if self._preview_dir is not None and self._preview_dir.is_dir():
            shutil.rmtree(self._preview_dir, ignore_errors=True)
        self._preview_dir = None

    def _preview_audio(self, *, after: bool) -> None:
        """Play the selection before or after the pending repair, looped."""
        if self._history is None or self._audio is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        try:
            region = self._region_from_fields()
            if not region.mask(self._history.current.spectrograms[0]).any():
                raise SelectionError("The selection covers no cells in this file.")
            if after:
                edited, _report, _settings = self._compute_pending(all_regions=False)
                audio = segment_from_spectrograms(self._audio, edited)
            else:
                audio = segment_from_spectrograms(
                    self._audio, self._history.current.spectrograms
                )
        except (ValueError, SelectionError, OpsError) as exc:
            self._results.status(str(exc))
            return
        start_ms = int(round(region.start_s * 1000.0))
        end_ms = min(len(audio), int(round(region.end_s * 1000.0)))
        clip = audio[start_ms:end_ms]
        if len(clip) == 0:
            self._results.status("The selection is empty.")
            return
        audio_playback.stop_playback()
        path = self._ensure_preview_dir() / (
            "preview_after.wav" if after else "preview_before.wav"
        )
        try:
            clip.export(str(path), format="wav")
        except (AudioSuiteError, OSError, ValueError) as exc:
            self._clear_previews()
            self._results.status(f"Could not prepare the preview: {exc}")
            return
        if not audio_playback.play_audio(path, loop=True):
            failure = audio_playback.describe_failure(path)
            self._clear_previews()
            self._results.status(failure)
            return
        word = "after" if after else "before"
        self._results.status(
            f"Playing the selection {word} the pending repair (looped)."
        )

    def _stop_preview(self) -> None:
        """Stop the looped audition and remove its preview files."""
        audio_playback.stop_playback()
        self._clear_previews()
        self._results.status("Preview stopped.")

    def _on_close(self) -> None:
        """Stop playback, remove preview files and close the window."""
        audio_playback.stop_playback()
        self._clear_previews()
        self.root.destroy()

    def _save(self) -> None:
        """Write the document over its source and record one undoable step."""
        if self._history is None or self._audio is None:
            messagebox.showwarning("No File", "Open an audio file first.")
            return
        if self._showing_before:
            self._toggle_before()
        step = self._history.current
        step_report = step.report
        regions = step_report.regions if step_report is not None else ()
        try:
            with open_batch() as batch_id:
                saved = save_repair(
                    self._source,
                    self._audio,
                    step.spectrograms,
                    None if regions else step.settings,
                )
        except (AudioSuiteError, OSError, ValueError) as exc:
            show_error_from_exception(exc, title="Save Error")
            self._results.status("The repair could not be written.")
            return

        self._saved_step = step
        self._last_save_batch = batch_id
        self._refresh_buttons()
        # A multi-region edit carries its aggregate audio measurement on the
        # step's report; a single edit uses the measurement saved with it.
        rendered = (
            step_report.rendered
            if regions and step_report is not None
            else saved.rendered
        )
        heard = ""
        if rendered is not None:
            scope = f"{len(regions)} regions, " if len(regions) > 1 else ""
            heard = f" - {scope}band {-rendered.change_db:+.1f} dB in the audio"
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
        self._draw_regions()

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
    SpectralRepairApp(root, path=args.folder_path, cli=args)
    root.mainloop()
