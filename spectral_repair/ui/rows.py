"""ui/rows.py — Spectral Repair controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-2).
The time-range row and the spec-based control rows are shared by the
standalone window and the Master Driver card, so the label, the inline field
captions and the ``0 = to end`` rule cannot drift apart.  The preference write
traces delegate to the shared helper in ``audio_suite_shared.ui_rows``, so both
surfaces save each setting through the same saver table.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Mapping

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    caption_label,
    preference_tracer,
    spec_choice_row,
    spec_slider_row,
    spec_text_row,
)
from audio_suite_shared.ui_rows import trace_preferences as _trace_preferences

from ..core import parameters
from ..utils import config as spectral_config

__all__ = [
    "spec_choice_row",
    "spec_slider_row",
    "spec_text_row",
    "time_range_row",
    "trace_card_preferences",
    "trace_preferences",
    "trace_window_preferences",
]


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W4-2)."""
    _trace_preferences(
        variables,
        spectral_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    spectral_config.PREFERENCE_SAVERS,
    flag="_spectral_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    spectral_config.PREFERENCE_SAVERS,
    flag="_spectral_repair_preferences_traced",
)


def time_range_row(
    parent: tk.Misc,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    *,
    label_width: int = 26,
    entry_width: int = 6,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Entry]:
    """Pack the shared ``Time (s):`` row with its two fields and the rule.

    Both surfaces show one row: the ``Time (s):`` caption, an inline ``start``
    field, an inline ``end`` field and the ``0 = to end`` rule beside it.  The
    fields stay typed because a time names a position in the file rather than
    a value with fixed bounds.

    Args:
        parent: Container frame.
        start_var: Variable bound to the start field.
        end_var: Variable bound to the end field.
        label_width: Character width reserved for the label column.
        entry_width: Character width of each field.
        pady: Pack padding for the row.

    Returns:
        The start and end Entry widgets.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.TIME_START.label, width=label_width)
    entries: list[tk.Entry] = []
    for text, variable in (("start", start_var), ("end", end_var)):
        caption_label(row, text, fg=styles.FG_SUB)
        entry = tk.Entry(
            row,
            textvariable=variable,
            width=entry_width,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        )
        entry.pack(side=tk.LEFT, padx=(2, 6))
        entries.append(entry)
    caption_label(row, parameters.TIME_RANGE_HINT, fg=styles.FG_SUB)
    return entries[0], entries[1]
