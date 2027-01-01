"""ui/rows.py — CUE Sheet Generator controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-11).
The Sheet file (optional) row, the two album fields, the shared save dialog
and preference traces are shared by the standalone window and the Master
Driver card, so their labels, order and behaviour cannot drift apart.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable, Mapping
from pathlib import Path
from tkinter import filedialog

from audio_suite_shared.ui_rows import (
    folder_entry_row,
    preference_tracer,
    spec_text_row,
)

from ..core import parameters
from ..utils import config as cue_config

__all__ = [
    "album_rows",
    "browse_sheet_file",
    "sheet_file_row",
    "trace_card_preferences",
    "trace_window_preferences",
]


def browse_sheet_file(var: tk.StringVar, *, folder: str = "") -> None:
    """Pick a sheet target with the shared title, extension and filter.

    Args:
        var: The ``StringVar`` holding the sheet path.
        folder: Source folder offered as the starting directory when no sheet
            path is set yet.
    """
    current = str(var.get()).strip()
    if current:
        initialdir = str(Path(current).parent)
        initialfile = Path(current).name
    else:
        initialdir = folder if folder else ""
        initialfile = parameters.DEFAULT_SHEET_NAME
    dialog = parameters.SHEET_FILE_DIALOG
    chosen = filedialog.asksaveasfilename(
        title=dialog.title,
        initialdir=initialdir if initialdir and os.path.isdir(initialdir) else "",
        initialfile=initialfile,
        defaultextension=dialog.extension,
        filetypes=list(dialog.filetypes),
    )
    if chosen:
        var.set(chosen)


def sheet_file_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    folder: Callable[[], str] | None = None,
    entry_width: int | None = None,
    pady: int | tuple[int, int] = 2,
) -> tk.Entry:
    """Pack the shared Sheet file (optional) row with its Browse button.

    Args:
        parent: Container frame.
        var: The ``StringVar`` holding the sheet path.
        folder: Optional callable returning the source folder for the dialog.
        entry_width: Fixed entry width in characters, or ``None``.
        pady: Pack padding for the row.

    Returns:
        The Entry.
    """

    def _browse() -> None:
        """Pick a sheet target, starting from the current source folder."""
        browse_sheet_file(var, folder=folder() if folder is not None else "")

    entry, _button, _caption = folder_entry_row(
        parent,
        parameters.SHEET_FILE.label,
        var,
        _browse,
        entry_width=entry_width,
        pady=pady,
    )
    return entry


def album_rows(
    parent: tk.Misc,
    variables: Mapping[str, tk.StringVar],
    *,
    entry_width: int = 14,
    pady: int | tuple[int, int] = 2,
) -> dict[str, tk.Entry]:
    """Pack the Album title and Album artist rows from their specs.

    Args:
        parent: Container frame.
        variables: Parameter key -> ``StringVar`` for the text parameters.
        entry_width: Character width of each entry before it fills the row.
        pady: Pack padding for each row.

    Returns:
        Parameter key -> Entry for the two text parameters, in order.
    """
    entries: dict[str, tk.Entry] = {}
    for spec in parameters.PARAMETERS:
        if spec.kind != "text":
            continue
        entry = spec_text_row(
            parent,
            spec,
            variables[spec.key],
            entry_width=entry_width,
            pady=pady,
        )
        entry.pack_configure(fill="x", expand=True)
        entries[spec.key] = entry
    return entries


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    cue_config.PREFERENCE_SAVERS,
    flag="_cue_sheet_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    cue_config.PREFERENCE_SAVERS,
    flag="_cue_sheet_preferences_traced",
)
