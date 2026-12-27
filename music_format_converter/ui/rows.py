"""ui/rows.py — Music Format Converter rows and bindings shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-5).
Rate Mode and Bitrate share one row, the delete-originals warning uses the
shared theme-aware error colour, and the Bit Depth control follows the output
format through one binding, so the standalone window and the Master Driver
card cannot drift apart.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from audio_suite_shared import styles
from music_format_converter.core import parameters
from music_format_converter.core.formats import supports_bit_depth


def encoding_row(
    parent: tk.Misc,
    rate_mode_var: tk.StringVar,
    bitrate_var: tk.StringVar,
    *,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Frame, ttk.Combobox, tk.Entry]:
    """Pack Rate Mode and Bitrate side by side on one row.

    Each control lives in its own cell with its label beside it, so the row
    reads as one line while each label still belongs to its own control.

    Args:
        parent: Container frame.
        rate_mode_var: Variable holding the chosen rate mode.
        bitrate_var: Variable holding the typed bitrate in kbps.
        pady: Pack padding for the row.

    Returns:
        The row frame, the Rate Mode combobox and the Bitrate entry.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)

    rate_cell = tk.Frame(row, bg=styles.BG_WHITE)
    rate_cell.pack(side=tk.LEFT)
    tk.Label(
        rate_cell,
        text=parameters.RATE_MODE.label,
        font=styles.FONT_CAPTION,
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
        anchor="w",
    ).pack(side=tk.LEFT)
    rate_combo = ttk.Combobox(
        rate_cell,
        textvariable=rate_mode_var,
        values=parameters.RATE_MODE.display_values(),
        state="readonly",
        width=7,
        font=styles.FONT_BODY,
    )
    rate_combo.pack(side=tk.LEFT, padx=(6, 12))

    bitrate_cell = tk.Frame(row, bg=styles.BG_WHITE)
    bitrate_cell.pack(side=tk.LEFT)
    tk.Label(
        bitrate_cell,
        text=parameters.BITRATE.label,
        font=styles.FONT_CAPTION,
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
        anchor="w",
    ).pack(side=tk.LEFT)
    bitrate_entry = tk.Entry(
        bitrate_cell,
        textvariable=bitrate_var,
        width=7,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    bitrate_entry.pack(side=tk.LEFT, padx=(6, 0))

    return row, rate_combo, bitrate_entry


def bind_bit_depth_state(
    format_var: tk.StringVar,
    bit_depth_var: tk.StringVar,
    scale: tk.Scale,
    note_label: tk.Label,
) -> None:
    """Keep Bit Depth enabled only for a format that stores one.

    A format change disables the slider when the chosen format cannot carry a
    selectable depth, resets a stale explicit depth to ``auto`` and prints the
    amber caption that names the reset.  Both surfaces call this one binding,
    so the control and its explanation cannot disagree.

    Args:
        format_var: The output-format variable both surfaces write.
        bit_depth_var: The chosen bit-depth variable.
        scale: The Bit Depth slider.
        note_label: The amber caption label beside the slider.
    """

    note_label.config(fg=styles.AMBER)

    def _sync(*_args: object) -> None:
        """Apply the chosen format's bit-depth rule and explain a reset."""
        fmt = str(format_var.get())
        enabled = supports_bit_depth(fmt)
        scale.config(state="normal" if enabled else "disabled")
        if not enabled and str(bit_depth_var.get()) != "auto":
            chosen = str(bit_depth_var.get())
            bit_depth_var.set("auto")
            note_label.config(text=parameters.bit_depth_reset_caption(chosen, fmt))
        else:
            note_label.config(text="")

    trace = format_var.trace_add("write", _sync)

    def _drop_trace(_event: object = None) -> None:
        """Remove the write trace when the slider is rebuilt away."""
        try:
            format_var.trace_remove("write", trace)
        except tk.TclError:
            pass

    scale.bind("<Destroy>", _drop_trace, add="+")
    _sync()
