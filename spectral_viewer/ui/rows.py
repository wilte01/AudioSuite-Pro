"""ui/rows.py — Spectral Viewer controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-7).
The export-folder row, one-row Time (s): window, Max frequency (Hz): row,
colour-range and FFT-size sliders, colour-map choice, validation caption and
export Browse dialog are shared by the standalone window and the Master Driver
card, so their labels, order and behaviour cannot drift apart.  The preference
write traces delegate to the shared helper in ``audio_suite_shared.ui_rows``,
so both surfaces save each of the seven settings through the same saver table.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, ttk

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_rows import (
    caption_label,
    folder_entry_row,
    preference_tracer,
    spec_choice_row,
    traced_caption_label,
)
from audio_suite_shared.ui_rows import (
    slider_row as shared_slider_row,
)

from ..core import parameters
from ..utils import config as spectral_config

__all__ = [
    "browse_export_folder",
    "choice_row",
    "max_freq_row",
    "output_row",
    "slider_row",
    "time_range_row",
    "trace_card_preferences",
    "trace_window_preferences",
    "validation_caption",
]


def browse_export_folder(var: tk.StringVar) -> None:
    """Pick an export folder with the shared title and store it in *var*."""
    current = str(var.get()).strip()
    folder = filedialog.askdirectory(
        title=parameters.OUTPUT_DIALOG_TITLE,
        initialdir=(current if current and os.path.isdir(current) else ""),
    )
    if folder:
        var.set(folder)


def output_row(
    parent: tk.Misc,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = None,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the shared export folder field and its Browse button."""
    # Width 10 leaves room for the Browse button beside the canonical label,
    # both in the window's 360 px panel and in the card's column.
    return folder_entry_row(
        parent,
        parameters.OUTPUT_DIR.label,
        var,
        on_browse,
        label_width=label_width,
        entry_width=10,
        pady=pady,
    )


def time_range_row(
    parent: tk.Misc,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    *,
    label_width: int | None = None,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Entry]:
    """Pack the one-row Time (s): window with its start and end entries."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.START_S.label, width=label_width)
    entries: list[tk.Entry] = []
    for caption, var, padx in (
        ("start", start_var, (4, 8)),
        ("end", end_var, (4, 0)),
    ):
        tk.Label(
            row,
            text=caption,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
        ).pack(side=tk.LEFT)
        entry = tk.Entry(
            row,
            textvariable=var,
            width=6,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        )
        entry.pack(side=tk.LEFT, padx=padx)
        entries.append(entry)
    return entries[0], entries[1]


def max_freq_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int | None = None,
    entry_width: int = 10,
    pady: int | tuple[int, int] = 2,
) -> tk.Entry:
    """Pack the shared Max frequency (Hz): row and return its entry."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.MAX_FREQ.label, width=label_width)
    entry = tk.Entry(
        row,
        textvariable=var,
        width=entry_width,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    entry.pack(side=tk.LEFT, padx=6)
    return entry


def slider_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.Variable,
    *,
    label_width: int = 22,
    length: int = 120,
) -> tk.Scale:
    """Pack a labelled slider whose bounds and step come from *spec*."""
    label = spec.label[:-1] if spec.label.endswith(":") else spec.label
    return shared_slider_row(
        parent,
        label,
        var,
        float(spec.minimum if spec.minimum is not None else 0),
        float(spec.maximum if spec.maximum is not None else 0),
        1.0 if spec.step is None else float(spec.step),
        label_width=label_width,
        length=length,
    )


def choice_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.StringVar,
    *,
    label_width: int = 22,
    combo_width: int = 12,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack the shared read-only choice combobox for *spec*."""
    return spec_choice_row(
        parent,
        spec,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def validation_caption(
    parent: tk.Misc,
    *,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    max_freq_var: tk.StringVar,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack the shared validation caption and keep it current."""
    return traced_caption_label(
        parent,
        message=lambda: parameters.window_error(
            start_var.get(), end_var.get(), max_freq_var.get()
        ),
        variables=[start_var, end_var, max_freq_var],
        fg=styles.COLOR_ERROR,
        pady=pady,
    )


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    spectral_config.PREFERENCE_SAVERS,
    flag="_spectral_viewer_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    spectral_config.PREFERENCE_SAVERS,
    flag="_spectral_viewer_preferences_traced",
)
