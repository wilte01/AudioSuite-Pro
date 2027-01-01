"""ui/rows.py — Duplicate Finder controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-8).
The exact-matching and disposition choices, similarity slider, disposition
hint, quarantine folder row with its Browse dialog, shared caption and the
preference traces are shared by the standalone window and the Master Driver
card, so their labels, order and behaviour cannot drift apart.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, ttk
from typing import Literal

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    folder_entry_row,
    preference_tracer,
    spec_choice_row,
    spec_slider_row,
    wrapping_caption_label,
)

from ..core import parameters
from ..core.disposition import DEFAULT_DISPOSITION, LABELS, normalize
from ..utils import config as duplicate_config

__all__ = [
    "apply_disposition",
    "bind_disposition",
    "browse_quarantine_folder",
    "disposition_hint",
    "disposition_row",
    "exact_mode_row",
    "quarantine_hint",
    "quarantine_row",
    "threshold_row",
    "trace_card_preferences",
    "trace_window_preferences",
]


def browse_quarantine_folder(var: tk.StringVar) -> None:
    """Pick a quarantine folder with the shared title and store it in *var*."""
    current = str(var.get()).strip()
    folder = filedialog.askdirectory(
        title=parameters.QUARANTINE_DIALOG_TITLE,
        initialdir=(current if current and os.path.isdir(current) else ""),
    )
    if folder:
        var.set(folder)


def exact_mode_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int = 22,
    combo_width: int = 12,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack the shared read-only Exact matching choice row."""
    return spec_choice_row(
        parent,
        parameters.EXACT_MODE,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def threshold_row(
    parent: tk.Misc,
    var: tk.Variable,
    *,
    label_width: int = 22,
    length: int = 120,
) -> tk.Scale:
    """Pack the shared Similarity threshold slider from its spec."""
    return spec_slider_row(
        parent,
        parameters.THRESHOLD,
        var,
        label_width=label_width,
        length=length,
    )


def disposition_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int = 22,
    combo_width: int = 12,
    pady: int | tuple[int, int] = (4, 1),
) -> ttk.Combobox:
    """Pack the shared read-only On duplicate choice row."""
    return spec_choice_row(
        parent,
        parameters.DISPOSITION,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def disposition_hint(
    parent: tk.Misc,
    *,
    pady: int | tuple[int, int] = (0, 4),
) -> tk.Label:
    """Pack the caption that explains the selected disposition."""
    hint = wrapping_caption_label(
        parent,
        text=LABELS[DEFAULT_DISPOSITION],
        fg=styles.FG_SUB,
        pady=pady,
    )
    return hint


def quarantine_row(
    parent: tk.Misc,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = 22,
    entry_width: int | None = 10,
    pady: int | tuple[int, int] = (2, 0),
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the shared quarantine folder field and its Browse button."""
    return folder_entry_row(
        parent,
        parameters.QUARANTINE_DIR.label,
        var,
        on_browse,
        label_width=label_width,
        entry_width=entry_width,
        pady=pady,
    )


def quarantine_hint(
    parent: tk.Misc,
    *,
    pady: int | tuple[int, int] = (0, 4),
) -> tk.Label:
    """Pack the shared quarantine folder explanation caption."""
    return wrapping_caption_label(
        parent,
        text=parameters.QUARANTINE_HINT,
        fg=styles.FG_SUB,
        pady=pady,
    )


def apply_disposition(
    value: str,
    *,
    entry: tk.Entry,
    browse: tk.Button,
    caption: tk.Label,
    hint: tk.Label,
) -> None:
    """Show what *value* does and grey the folder a run would not use.

    A disabled Tk entry keeps its white fill and its black caption, so the
    row also takes the read-only colours.  An empty white box that still looks
    editable would suggest a delete run uses the quarantine folder it ignores.
    """
    try:
        canonical = normalize(value)
    except ValueError:
        canonical = DEFAULT_DISPOSITION
    quarantine = canonical == DEFAULT_DISPOSITION
    face: Literal["normal", "disabled"] = "normal" if quarantine else "disabled"
    entry.config(
        state=face,
        bg=styles.BG_WHITE if quarantine else styles.BG_READONLY,
        disabledbackground=styles.BG_READONLY,
        disabledforeground=styles.FG_SUB,
    )
    browse.config(
        state=face,
        bg=styles.get_main() if quarantine else styles.BG_READONLY,
        disabledforeground=styles.FG_SUB,
    )
    caption.config(fg=styles.FG_MAIN if quarantine else styles.FG_SUB)
    hint.config(text=LABELS[canonical])


def bind_disposition(
    var: tk.StringVar,
    *,
    entry: tk.Entry,
    browse: tk.Button,
    caption: tk.Label,
    hint: tk.Label,
) -> None:
    """Keep the folder row in step with every write to *var*.

    The write trace is removed when the row is destroyed, so a rebuilt card
    against long-lived variables never calls a dead widget.
    """

    def _on_change(*_args: object) -> None:
        apply_disposition(
            var.get(), entry=entry, browse=browse, caption=caption, hint=hint
        )

    trace_id = var.trace_add("write", _on_change)

    def _detach(event: tk.Event) -> None:
        if event.widget is not entry:
            return
        try:
            var.trace_remove("write", trace_id)
        except (tk.TclError, ValueError):
            pass

    entry.bind("<Destroy>", _detach, add="+")
    _on_change()


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    duplicate_config.PREFERENCE_SAVERS,
    flag="_duplicate_finder_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    duplicate_config.PREFERENCE_SAVERS,
    flag="_duplicate_finder_preferences_traced",
)
