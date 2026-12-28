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
Changed in 4.1.0: the rows are built from the tool's shared parameter
definitions and shared rows, so the labels, order, one-row Rate Mode and
Bitrate layout, delete warning and amber bit-depth reset caption match the
window.  If Output Exists is the named parity exception: the card offers
Replace, Skip and Rename with Replace as its default because a batch cannot
prompt, and a card note says so (W2-5).
Changed in 4.1.0: every card setting saves to the converter's shared store on
change, so the window opens on what the card last showed (audit).
"""

import tkinter as tk
from typing import TYPE_CHECKING, Callable, Optional

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    folder_entry_row,
    spec_choice_row,
)
from music_format_converter.core import parameters
from music_format_converter.ui import rows as converter_rows
from music_format_converter.utils import config as converter_config

from ._card_base import (
    add_choice_slider_row,
    add_spec_slider_row,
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

    _persist_preferences(state)
    build_card_shell(
        parent,
        "Music Format Converter",
        state.converter_toggle,
        _body,
        toggle_command=lambda: (
            on_toggle() if on_toggle and state.converter_toggle.get() else None
        ),
    )


def _persist_preferences(state: "AppState") -> None:
    """Save each shared setting when the card variable changes (D3)."""
    savers = {
        "converter_output_dir": converter_config.save_output_dir,
        "converter_output_format": converter_config.save_output_format,
        "converter_overwrite": converter_config.save_overwrite,
        "converter_copy_stream": converter_config.save_copy_stream,
        "converter_quality": converter_config.save_quality,
        "converter_rate_mode": converter_config.save_rate_mode,
        "converter_bitrate_kbps": converter_config.save_bitrate,
        "converter_sample_rate": converter_config.save_sample_rate,
        "converter_resampler": converter_config.save_resampler,
        "converter_bit_depth": converter_config.save_bit_depth,
        "converter_delete_originals": converter_config.save_delete_originals,
        "converter_normalize_mp3": converter_config.save_normalize_mp3,
        "converter_target_lufs": converter_config.save_target_lufs,
        "converter_dither": converter_config.save_dither,
    }
    for attr, saver in savers.items():
        variable: tk.Variable = getattr(state, attr)
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )


def _switch_row(
    body: tk.Frame, label: str, variable: tk.Variable, *, pady: int | tuple[int, int]
) -> tk.Checkbutton:
    """Pack one sentence-case switch row on the card."""
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    check = tk.Checkbutton(
        row,
        text=label,
        variable=variable,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    )
    check.pack(side=tk.LEFT)
    return check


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

    folder_entry_row(
        body,
        parameters.OUTPUT_DIR.label,
        state.converter_output_dir,
        on_browse_output,
        label_width=22,
        pady=2,
    )

    state._converter_format_menu = spec_choice_row(
        body,
        parameters.OUTPUT_FORMAT,
        state.converter_output_format,
        label_width=22,
        combo_width=12,
        pady=2,
    )

    # The card cannot prompt, so it offers the three batch overwrite rules and
    # defaults to replace; the note tells the user why Ask is window-only.
    spec_choice_row(
        body,
        parameters.CARD_OVERWRITE,
        state.converter_overwrite,
        label_width=22,
        combo_width=12,
        pady=2,
    )
    add_wrapping_caption(body, parameters.OVERWRITE_CARD_NOTE, pady=(0, 2))

    _switch_row(
        body,
        parameters.COPY_STREAM.label,
        state.converter_copy_stream,
        pady=(2, 1),
    )

    spec_choice_row(
        body,
        parameters.QUALITY,
        state.converter_quality,
        label_width=22,
        combo_width=12,
        pady=2,
    )

    converter_rows.encoding_row(
        body,
        state.converter_rate_mode,
        state.converter_bitrate_kbps,
        pady=(2, 1),
    )

    add_choice_slider_row(
        body,
        state,
        parameters.SAMPLE_RATE.label.rstrip(":"),
        "converter_sample_rate",
        parameters.SAMPLE_RATE.display_values(),
        range_text=parameters.SAMPLE_RATE_RANGE_TEXT,
        label_width=22,
    )

    spec_choice_row(
        body,
        parameters.RESAMPLER,
        state.converter_resampler,
        label_width=22,
        combo_width=12,
        pady=2,
    )

    bit_depth_scale = add_choice_slider_row(
        body,
        state,
        parameters.BIT_DEPTH.label.rstrip(":"),
        "converter_bit_depth",
        parameters.BIT_DEPTH.display_values(),
        range_text=parameters.BIT_DEPTH_RANGE_TEXT,
        label_width=22,
    )
    state._converter_bit_depth_menu = bit_depth_scale
    depth_note = add_wrapping_caption(body, "", pady=(0, 2))
    depth_note.config(fg=styles.AMBER)
    converter_rows.bind_bit_depth_state(
        state.converter_output_format,
        state.converter_bit_depth,
        bit_depth_scale,
        depth_note,
    )

    _switch_row(
        body,
        parameters.DELETE_ORIGINALS.label,
        state.converter_delete_originals,
        pady=(2, 1),
    )
    delete_note = add_wrapping_caption(body, parameters.DELETE_WARNING, pady=(0, 2))
    delete_note.config(fg=styles.COLOR_ERROR)

    _switch_row(
        body,
        parameters.NORMALIZE_MP3.label,
        state.converter_normalize_mp3,
        pady=(6, 1),
    )

    add_spec_slider_row(
        body,
        state,
        parameters.TARGET_LUFS,
        "converter_target_lufs",
        label_width=24,
    )

    _switch_row(
        body,
        parameters.DITHER.label,
        state.converter_dither,
        pady=(2, 1),
    )
