"""ui/rows.py — Library Statistics controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-9).
The Scan Mode choice, five optional export rows with their save dialogs, the
Camelot switch and the preference traces are shared by the standalone window
and the Master Driver card, so their labels, order and behaviour cannot drift
apart.  ``LABEL_WIDTH`` is the one caption column: it fits the longest label,
so neither surface clips it (W4-9 follow-up).
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Mapping
from functools import partial
from tkinter import filedialog, ttk

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    folder_entry_row,
    preference_tracer,
    spec_choice_row,
)

from ..core import parameters
from ..utils import config as library_config

#: Caption column width in characters: fits the longest shared label.
LABEL_WIDTH: int = max(len(spec.label) for spec in parameters.PARAMETERS) + 1

__all__ = [
    "LABEL_WIDTH",
    "browse_export_file",
    "camelot_row",
    "export_rows",
    "scan_mode_row",
    "trace_card_preferences",
    "trace_window_preferences",
]


def scan_mode_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int = LABEL_WIDTH,
    combo_width: int = 16,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack the shared read-only Scan Mode choice row."""
    return spec_choice_row(
        parent,
        parameters.SCAN_MODE,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def browse_export_file(var: tk.StringVar, spec_key: str) -> None:
    """Pick an export file with the shared dialog title and filter."""
    dialog = parameters.EXPORT_FILES[spec_key]
    current = str(var.get()).strip()
    folder = os.path.dirname(current)
    path = filedialog.asksaveasfilename(
        title=dialog.title,
        initialdir=folder if folder and os.path.isdir(folder) else "",
        initialfile=os.path.basename(current) if current else "",
        defaultextension=dialog.extension,
        filetypes=list(dialog.filetypes),
    )
    if path:
        var.set(path)


def export_rows(
    parent: tk.Misc,
    variables: Mapping[str, tk.StringVar],
    *,
    label_width: int | None = LABEL_WIDTH,
    entry_width: int | None = None,
    pady: int | tuple[int, int] = 2,
) -> list[tuple[tk.Entry, tk.Button, tk.Label]]:
    """Pack the five export path rows in parameter order.

    Args:
        parent: Container frame.
        variables: Parameter key -> StringVar for the five export paths.
        label_width: Fixed caption width in characters, or ``None``.
        entry_width: Fixed entry width in characters, or ``None``.
        pady: Pack padding for each row.

    Returns:
        ``(entry, browse_button, caption)`` for each export row, in order.
    """
    built: list[tuple[tk.Entry, tk.Button, tk.Label]] = []
    for spec in parameters.PARAMETERS:
        if spec.kind != "folder":
            continue
        var = variables[spec.key]
        built.append(
            folder_entry_row(
                parent,
                spec.label,
                var,
                partial(browse_export_file, var, spec.key),
                label_width=label_width,
                entry_width=entry_width,
                pady=pady,
            )
        )
    return built


def camelot_row(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Checkbutton:
    """Pack the shared Camelot column switch."""
    switch = tk.Checkbutton(
        parent,
        text=parameters.CAMELOT.label,
        variable=var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    )
    switch.pack(anchor="w", pady=pady)
    return switch


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    library_config.PREFERENCE_SAVERS,
    flag="_library_stats_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    library_config.PREFERENCE_SAVERS,
    flag="_library_stats_preferences_traced",
)
