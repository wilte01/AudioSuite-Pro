"""Music Format Converter card for Master Driver UI.

Changed in 2.0.0: renders on the shared card shell instead of a hand-rolled
copy of it, so its open Settings can span both Utilities columns
(PLAN_feature_expansion.md D119).

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).
Changed in 3.3.0: the MP3 loudness target is a slider instead of a typed
field.

Changed in 3.4.0: the sample-rate and bit-depth lists come from the tool's own
presets, so a card launch cannot pick a rate the validator rejects, and the
card has the window's Dither switch, wired to ``--no-dither``.

Changed in 3.4.0: the quality list comes from the tool's own presets, the
bit-depth row follows a write trace on the output format, and the card says
when it resets a depth the chosen format cannot carry.
Changed in 3.6.0: adds Bitrate, Rate Mode, Resampler, Stream copy and If
Output Exists, all read from the tool's shared option lists (WP-4).
Changed in 3.7.0: field order follows dependencies (D43): the card mirrors the
window with Output Directory first, If Output Exists and Stream copy before
the encode settings they govern, Rate Mode before Bitrate, Sample Rate before
Resampler, Delete originals before the loudness settings, and Normalize MP3
loudness before its Target LUFS slider.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Callable, Optional

from audio_suite_shared import styles
from music_format_converter.core.encoding_options import (
    BIT_DEPTH_PRESETS,
    OVERWRITE_RULES,
    QUALITY_PRESETS,
    RATE_MODES,
    RESAMPLERS,
    SAMPLE_RATE_PRESETS,
)
from music_format_converter.core.formats import supports_bit_depth

from ._card_base import (
    add_choice_slider_row,
    add_slider_row,
    add_wrapping_caption,
    build_card_shell,
)

if TYPE_CHECKING:
    from ...state.app_state import AppState


def build(
    parent: tk.Frame,
    state: "AppState",
    on_browse_output: "Callable[[], None]",
    on_toggle: "Optional[Callable[[], None]]" = None,
) -> None:
    def _body(body: tk.Frame) -> None:
        _build_rows(body, state, on_browse_output)

    build_card_shell(
        parent,
        "Music Format Converter",
        state.converter_toggle,
        _body,
        toggle_command=lambda: (
            on_toggle() if on_toggle and state.converter_toggle.get() else None
        ),
    )


def _build_rows(
    body: tk.Frame, state: "AppState", on_browse_output: "Callable[[], None]"
) -> None:
    """Pack the converter's Settings rows into the shell's body frame."""

    # Detected format label
    state._converter_detected_label = tk.Label(
        body,
        text="",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.get_main(),
    )
    state._converter_detected_label.pack(anchor="w", pady=(0, 6))

    # Changed in 3.7.0: the destination leads the body, mirroring the window
    # (D43).
    tk.Label(
        body,
        text="Output Directory (optional):",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w", pady=(8, 2))
    out_f = tk.Frame(body, bg=styles.BG_WHITE)
    out_f.pack(fill="x", pady=(0, 2))
    tk.Entry(
        out_f,
        textvariable=state.converter_output_dir,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
    tk.Button(
        out_f,
        text="Browse",
        command=on_browse_output,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
    ).pack(side=tk.RIGHT)

    r0 = tk.Frame(body, bg=styles.BG_WHITE)
    r0.pack(fill="x", pady=1)
    tk.Label(
        r0,
        text="Output Format:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    state._converter_format_menu = ttk.Combobox(
        r0,
        textvariable=state.converter_output_format,
        state="readonly",
        width=12,
        font=styles.FONT_BODY,
    )
    state._converter_format_menu["values"] = tuple(state.converter_all_formats)
    state._converter_format_menu.pack(side=tk.LEFT, padx=6)

    # Changed in 3.7.0: the overwrite rule and Stream copy come before the
    # encode settings they govern, Rate Mode precedes Bitrate, and Sample Rate
    # precedes Resampler (D43).
    r_over = tk.Frame(body, bg=styles.BG_WHITE)
    r_over.pack(fill="x", pady=1)
    tk.Label(
        r_over,
        text="If Output Exists:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    ttk.Combobox(
        r_over,
        textvariable=state.converter_overwrite,
        state="readonly",
        width=12,
        font=styles.FONT_BODY,
        values=OVERWRITE_RULES,
    ).pack(side=tk.LEFT, padx=6)

    r_copy = tk.Frame(body, bg=styles.BG_WHITE)
    r_copy.pack(fill="x", pady=(2, 1))
    tk.Checkbutton(
        r_copy,
        text="Stream copy (remux, no re-encode)",
        variable=state.converter_copy_stream,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    ).pack(side=tk.LEFT)

    r1 = tk.Frame(body, bg=styles.BG_WHITE)
    r1.pack(fill="x", pady=1)
    tk.Label(
        r1,
        text="Quality:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    ttk.Combobox(
        r1,
        textvariable=state.converter_quality,
        state="readonly",
        width=12,
        font=styles.FONT_BODY,
        values=QUALITY_PRESETS,
    ).pack(side=tk.LEFT, padx=6)

    # Changed in 3.6.0: explicit bitrate and rate mode (WP-4).
    r_rate = tk.Frame(body, bg=styles.BG_WHITE)
    r_rate.pack(fill="x", pady=1)
    tk.Label(
        r_rate,
        text="Rate Mode:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    ttk.Combobox(
        r_rate,
        textvariable=state.converter_rate_mode,
        state="readonly",
        width=8,
        font=styles.FONT_BODY,
        values=RATE_MODES,
    ).pack(side=tk.LEFT, padx=6)

    r_bit = tk.Frame(body, bg=styles.BG_WHITE)
    r_bit.pack(fill="x", pady=1)
    tk.Label(
        r_bit,
        text="Bitrate (kbps):",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    tk.Entry(
        r_bit,
        textvariable=state.converter_bitrate_kbps,
        width=8,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    ).pack(side=tk.LEFT, padx=(6, 6))

    # Changed in 3.4.0: the window's own presets, so the card offers no rate
    # or depth the validator refuses, and the same values the window's sliders
    # can reach.
    add_choice_slider_row(
        body,
        state,
        "Sample Rate",
        "converter_sample_rate",
        tuple(SAMPLE_RATE_PRESETS),
        range_text="source, 44100 to 192000 Hz",
    )

    r_resample = tk.Frame(body, bg=styles.BG_WHITE)
    r_resample.pack(fill="x", pady=1)
    tk.Label(
        r_resample,
        text="Resampler:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=26,
        anchor="w",
    ).pack(side=tk.LEFT)
    ttk.Combobox(
        r_resample,
        textvariable=state.converter_resampler,
        state="readonly",
        width=12,
        font=styles.FONT_BODY,
        values=RESAMPLERS,
    ).pack(side=tk.LEFT, padx=6)

    bit_depth_combo = add_choice_slider_row(
        body,
        state,
        "Bit Depth",
        "converter_bit_depth",
        tuple(BIT_DEPTH_PRESETS),
        range_text="auto, 16 to 32-bit float",
    )
    state._converter_bit_depth_menu = bit_depth_combo

    # Changed in 3.4.0: the card mirrors the standalone window, so a format
    # that cannot carry a chosen depth greys the control instead of leaving a
    # value the run ignores, and it says when it had to reset the depth.
    depth_note = add_wrapping_caption(body, "", pady=(0, 2))
    depth_note.config(fg=styles.AMBER)

    def _sync_bit_depth_state(*_args: object) -> None:
        """Enable Bit Depth only for a format whose output carries one."""
        fmt = state.converter_output_format.get()
        enabled = supports_bit_depth(fmt)
        bit_depth_combo.config(state="normal" if enabled else "disabled")
        if not enabled and state.converter_bit_depth.get() != "auto":
            chosen = state.converter_bit_depth.get()
            state.converter_bit_depth.set("auto")
            depth_note.config(
                text=(
                    f"Bit depth {chosen} reset to auto \u2014 "
                    f"{fmt.upper() or 'this format'} does not store a "
                    "selectable bit depth."
                )
            )
        else:
            depth_note.config(text="")

    state.converter_output_format.trace_add("write", _sync_bit_depth_state)
    _sync_bit_depth_state()

    # Changed in 3.7.0: Delete originals leads the post-conversion options, as
    # in the window (D43).
    r6 = tk.Frame(body, bg=styles.BG_WHITE)
    r6.pack(fill="x", pady=(2, 1))
    tk.Checkbutton(
        r6,
        text="Delete original files after conversion",
        variable=state.converter_delete_originals,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    ).pack(side=tk.LEFT)

    # Changed in 3.7.0: the Normalize MP3 loudness switch precedes the Target
    # LUFS slider it controls (D43).
    r5 = tk.Frame(body, bg=styles.BG_WHITE)
    r5.pack(fill="x", pady=(6, 1))
    tk.Checkbutton(
        r5,
        text="Normalize MP3 loudness",
        variable=state.converter_normalize_mp3,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    ).pack(side=tk.LEFT)

    add_slider_row(
        body,
        state,
        "Target LUFS:",
        "converter_target_lufs",
        from_=-40.0,
        to=-5.0,
        resolution=0.5,
    )

    # Changed in 3.4.0: the window's dither switch. The default is on, so only
    # a cleared switch travels as ``--no-dither``.
    r5b = tk.Frame(body, bg=styles.BG_WHITE)
    r5b.pack(fill="x", pady=(2, 1))
    tk.Checkbutton(
        r5b,
        text="Apply TPDF dither when reducing bit depth (WAV/AIFF)",
        variable=state.converter_dither,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    ).pack(side=tk.LEFT)
