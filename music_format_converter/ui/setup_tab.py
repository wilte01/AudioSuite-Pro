"""
setup_tab.py — Setup tab for Music Format Converter.

Opens with the shared DriverControlsPanel mirroring the Master Driver's
source bar and control strip, followed by tool-specific controls.

Changed in 3.3.0: the tab scrolls its settings.  The format, quality, sample
rate, bit depth and post-conversion controls need 1013 px of a 857 px notebook
at the shipped 850x950 window, so the start button was clipped off-screen; they
now pack into the shared scrolling column, and the title, run controls and
presets stay above it.  The **START CONVERSION** button sits at the bottom of
the tab, below the column, and the preset row now follows the control strip, so
the page reads control strip, presets, settings, button.  The shaded box
that explained what a conversion does has been removed; that material lives in
the user guide.

Changed in 3.3.0: the target loudness, sample rate and bit depth are sliders.
The two preset lists keep every value they offered (including ``source`` and
``auto``), and the bit-depth slider is disabled for non-WAV output exactly as
its drop-down was.

Changed in 3.4.0: the quality menu reads ``QUALITY_PRESETS`` from the tool's
core, so the window and the Master Driver card offer one list.

Changed in 3.5.1: the Setup explanations become Guide links to the guide
sections (Phase 5).
Changed in 3.6.0: adds Bitrate, Rate Mode, Resampler, Stream copy and If
Output Exists controls built from ``encoding_options`` (WP-4).

Changed in 3.7.0: orders the controls by dependency (D42): Stream copy sits
before the encode settings it bypasses, Rate Mode precedes Bitrate, the
Sample Rate slider precedes the Resampler row it governs, and Resampler has
its own row after Bit Depth.
"""

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame

from ..core.encoding_options import (
    BIT_DEPTH_PRESETS,
    GUI_OVERWRITE_RULES,
    QUALITY_PRESETS,
    RATE_MODES,
    RESAMPLERS,
    SAMPLE_RATE_PRESETS,
)
from ..core.formats import format_info, supports_bit_depth


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    output_folder: tk.StringVar,
    output_format: tk.StringVar,
    quality_preset: tk.StringVar,
    sample_rate: tk.StringVar,
    bit_depth: tk.StringVar,
    delete_originals: tk.BooleanVar,
    normalize_mp3: tk.BooleanVar,
    target_lufs: tk.DoubleVar,
    dither: tk.BooleanVar,
    bitrate_kbps: tk.StringVar,
    rate_mode: tk.StringVar,
    resampler: tk.StringVar,
    copy_stream: tk.BooleanVar,
    overwrite: tk.StringVar,
    run_mode: tk.StringVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    ffmpeg_available: bool,
    all_formats: list[str],
    on_browse_input: Callable[..., Any],
    on_browse_output: Callable[..., Any],
    on_start: Callable[..., Any],
    on_folder_change: Callable[..., Any],
    driver_locked: bool = False,
    preset_names: list[str] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
    Populate the Setup tab.

    Returns:
        Dict with keys: start_btn, update_detected_label,
        update_format_menu, update_format_info, refresh_preset_list,
        preset_combo, controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="Music Format Converter",
        start_text="START CONVERSION",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse_input,
        driver_locked=driver_locked,
        preset_names=preset_names,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        on_preset_selected=on_preset_selected,
        pady=15,
        title_pady=(0, 10),
        output_folder=output_folder,
        output_format=output_format,
        quality_preset=quality_preset,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        delete_originals=delete_originals,
        normalize_mp3=normalize_mp3,
        target_lufs=target_lufs,
        dither=dither,
        bitrate_kbps=bitrate_kbps,
        rate_mode=rate_mode,
        resampler=resampler,
        copy_stream=copy_stream,
        overwrite=overwrite,
        ffmpeg_available=ffmpeg_available,
        all_formats=all_formats,
        on_browse_output=on_browse_output,
        on_folder_change=on_folder_change,
    )
    return {
        "start_btn": frame.start_btn,
        "update_detected_label": frame.update_detected_label,
        "update_format_menu": frame.update_format_menu,
        "update_format_info": frame.update_format_info,
        "refresh_preset_list": frame.refresh_preset_list,
        "preset_combo": frame.preset_combo,
        "controls_panel": frame.controls_panel,
    }


class _SetupFrame(BaseSetupFrame):
    """Music Format Converter Setup tab built on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        output_folder: tk.StringVar,
        output_format: tk.StringVar,
        quality_preset: tk.StringVar,
        sample_rate: tk.StringVar,
        bit_depth: tk.StringVar,
        delete_originals: tk.BooleanVar,
        normalize_mp3: tk.BooleanVar,
        target_lufs: tk.DoubleVar,
        dither: tk.BooleanVar,
        bitrate_kbps: tk.StringVar,
        rate_mode: tk.StringVar,
        resampler: tk.StringVar,
        copy_stream: tk.BooleanVar,
        overwrite: tk.StringVar,
        ffmpeg_available: bool,
        all_formats: list[str],
        on_browse_output: Callable[..., Any],
        on_folder_change: Callable[..., Any],
        **kwargs: Any,
    ) -> None:
        self._output_folder_var = output_folder
        self._output_format_var = output_format
        self._quality_preset_var = quality_preset
        self._sample_rate_var = sample_rate
        self._bit_depth_var = bit_depth
        self._delete_originals_var = delete_originals
        self._normalize_mp3_var = normalize_mp3
        self._target_lufs_var = target_lufs
        self._dither_var = dither
        self._bitrate_kbps_var = bitrate_kbps
        self._rate_mode_var = rate_mode
        self._resampler_var = resampler
        self._copy_stream_var = copy_stream
        self._overwrite_var = overwrite
        self._ffmpeg_available = ffmpeg_available
        self._all_formats = all_formats
        self._on_browse_output = on_browse_output
        self._on_folder_change = on_folder_change
        super().__init__(parent, scrollable_options=True, **kwargs)

    def _add_controls_panel(self) -> None:
        if not self._ffmpeg_available:
            self._add_ffmpeg_warning()
        super()._add_controls_panel()
        if self.controls_panel is not None:
            # Preserve the legacy folder-change triggers on the panel's entry.
            self.controls_panel.source_entry.bind(
                "<FocusOut>", lambda _e: self._on_folder_change()
            )
            self.controls_panel.source_entry.bind(
                "<Return>", lambda _e: self._on_folder_change()
            )

    def _add_ffmpeg_warning(self) -> tk.Frame:
        warn = tk.Frame(self, bg="#ffeeee", relief=tk.RIDGE, bd=2)
        warn.pack(fill="x", pady=(0, 8))
        tk.Label(
            warn,
            text="⚠ FFmpeg not found! Please install FFmpeg to use this converter.",
            font=styles.FONT_BODY_B,
            bg="#ffeeee",
            fg="#cc0000",
            wraplength=700,
        ).pack(padx=10, pady=8)
        return warn

    def _add_start_button(self) -> None:
        super()._add_start_button()
        if not self._ffmpeg_available and self.start_btn is not None:
            self.start_btn.config(state="disabled")

    def _build_options(self) -> None:
        detected_label = tk.Label(
            self.options_target,
            text="",
            font=styles.FONT_BODY_B,
            bg=styles.BG_WHITE,
            fg=styles.get_main(),
        )
        detected_label.pack(anchor="w", pady=(2, 0))

        # ── Output folder ─────────────────────────────────────────────────────
        output_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        output_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            output_row,
            text="Output Directory:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT)
        ui_common.GuideLink(
            output_row,
            "music_format_converter.setup.output",
            text="Guide: Output Directory",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))
        o_frame = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        o_frame.pack(fill="x", pady=3)
        tk.Entry(
            o_frame,
            textvariable=self._output_folder_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        tk.Button(
            o_frame,
            text="Browse",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=self._on_browse_output,
        ).pack(side=tk.RIGHT)

        # ── Output format ─────────────────────────────────────────────────────
        tk.Label(
            self.options_target,
            text="Output Format:",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=(8, 0))
        format_menu = ttk.Combobox(
            self.options_target,
            textvariable=self._output_format_var,
            state="readonly",
            font=styles.FONT_BODY,
        )
        format_menu["values"] = tuple(self._all_formats)
        format_menu.pack(fill="x", pady=3)

        format_info_label = tk.Label(
            self.options_target,
            text="",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
        )
        format_info_label.pack(anchor="w")

        def _update_format_info(fmt: str | None = None) -> None:
            if fmt is None:
                fmt = self._output_format_var.get()
            if fmt:
                format_info_label.config(text=format_info(fmt))

        format_menu.bind("<<ComboboxSelected>>", lambda _e: _update_format_info())
        _update_format_info()

        # ── If Output Exists ─────────────────────────────────────────────────
        overwrite_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        overwrite_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            overwrite_row,
            text="If Output Exists:",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            overwrite_row,
            textvariable=self._overwrite_var,
            values=GUI_OVERWRITE_RULES,
            state="readonly",
            width=10,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=(6, 8))
        ui_common.GuideLink(
            overwrite_row,
            "music_format_converter.setup.overwrite",
            text="Guide: Overwrite Rule",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT)

        # ── Stream copy (remux, no re-encode) ────────────────────────────────
        # Changed in 3.7.0: the switch sits above the encode settings it
        # bypasses; it only depends on the output format chosen above.
        copy_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        copy_row.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(
            copy_row,
            text="Stream copy (remux, no re-encode)",
            variable=self._copy_stream_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)

        # ── Quality preset ────────────────────────────────────────────────────
        tk.Label(
            self.options_target,
            text="Quality Preset:",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=(8, 0))
        quality_menu = ttk.Combobox(
            self.options_target,
            textvariable=self._quality_preset_var,
            state="readonly",
            font=styles.FONT_BODY,
        )
        quality_menu["values"] = QUALITY_PRESETS
        quality_menu.pack(fill="x", pady=3)
        ui_common.GuideLink(
            self.options_target,
            "music_format_converter.quality",
            text="Guide: Quality Options",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # ── Rate mode and bitrate (WP-4; Rate Mode first, D42) ───────────────
        encoding_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        encoding_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            encoding_row,
            text="Rate Mode:",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            encoding_row,
            textvariable=self._rate_mode_var,
            values=RATE_MODES,
            state="readonly",
            width=7,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=(6, 12))
        tk.Label(
            encoding_row,
            text="Bitrate (kbps):",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        tk.Entry(
            encoding_row,
            textvariable=self._bitrate_kbps_var,
            width=7,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(6, 12))
        ui_common.GuideLink(
            encoding_row,
            "music_format_converter.setup.encoding",
            text="Guide: Encoding Options",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT)

        # ── Sample rate ──────────────────────────────────────────────────────
        ui_common.choice_slider_row(
            self.options_target,
            "Sample Rate",
            self._sample_rate_var,
            SAMPLE_RATE_PRESETS,
            range_text="source, 44100 to 192000 Hz",
            label_width=20,
            length=200,
        )
        ui_common.GuideLink(
            self.options_target,
            "music_format_converter.setup.sample_rate",
            text="Guide: Sample Rate",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # ── Resampler (only used when the sample rate changes, D42) ──────────
        resampler_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        resampler_row.pack(fill="x", pady=(6, 0))
        tk.Label(
            resampler_row,
            text="Resampler:",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            resampler_row,
            textvariable=self._resampler_var,
            values=RESAMPLERS,
            state="readonly",
            width=7,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=(6, 0))

        # ── Bit depth (WAV output only) ───────────────────────────────────────
        self._bit_depth_scale = ui_common.choice_slider_row(
            self.options_target,
            "Bit Depth",
            self._bit_depth_var,
            BIT_DEPTH_PRESETS,
            range_text="auto, 16 to 32-bit float",
            label_width=20,
            length=200,
        )

        def _sync_bit_depth_state() -> None:
            # Changed in 3.4.0: the one list of formats that carry a depth.
            enabled = supports_bit_depth(self._output_format_var.get())
            self._bit_depth_scale.config(state="normal" if enabled else "disabled")
            if not enabled and self._bit_depth_var.get() != "auto":
                self._bit_depth_var.set("auto")

        def _on_format_selected(_event: object) -> None:
            _update_format_info()
            _sync_bit_depth_state()

        ui_common.GuideLink(
            self.options_target,
            "music_format_converter.setup.bit_depth",
            text="Guide: Bit Depth",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")
        format_menu.bind("<<ComboboxSelected>>", _on_format_selected)

        tk.Label(
            self.options_target,
            text="Post-Conversion Options:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        tk.Checkbutton(
            self.options_target,
            text="Delete original files after successful conversion",
            variable=self._delete_originals_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=2)
        tk.Label(
            self.options_target,
            text="⚠ Warning: Original files will be permanently deleted!",
            font=styles.FONT_CAPTION,
            fg="#cc0000",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")
        mp3_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        mp3_row.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(
            mp3_row,
            text="Normalize MP3 output to target loudness",
            variable=self._normalize_mp3_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ui_common.GuideLink(
            mp3_row,
            "music_format_converter.setup.mp3_loudness",
            text="Guide: MP3 loudness",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))
        ui_common.slider_row(
            self.options_target,
            "Target Loudness (LUFS)",
            self._target_lufs_var,
            -40.0,
            -5.0,
            0.5,
            label_width=24,
            length=200,
        )
        dither_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        dither_row.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(
            dither_row,
            text="Apply TPDF dither when reducing bit depth",
            variable=self._dither_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ui_common.GuideLink(
            dither_row,
            "music_format_converter.setup.dither",
            text="Guide: Dither (TPDF)",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # ── Injected-callable factories ───────────────────────────────────────
        def update_detected_label(text: str, is_error: bool = False) -> None:
            color = "#cc0000" if is_error else styles.get_main()
            detected_label.config(text=text, fg=color)

        def update_format_menu(formats: list[Any], selected: str) -> None:
            format_menu["values"] = tuple(formats)
            self._output_format_var.set(selected)
            _update_format_info(selected)
            _sync_bit_depth_state()

        self.update_detected_label = update_detected_label
        self.update_format_menu = update_format_menu
        self.update_format_info = _update_format_info
        _sync_bit_depth_state()
