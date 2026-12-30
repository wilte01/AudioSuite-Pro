"""ui/rows.py — Restoration controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-1).
The ordered stage-list editor, its name text helpers and the preference write
trace are shared by the standalone window and the Master Driver card.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping, Sequence

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    ordered_list_row,
    preference_tracer,
    spec_choice_row,
    spec_slider_row,
)
from audio_suite_shared.ui_rows import trace_preferences as _trace

from ..core import parameters
from ..utils import config as restoration_config

__all__ = [
    "button_row",
    "names_from_text",
    "ordered_list_row",
    "read_stage_names",
    "spec_choice_row",
    "spec_slider_row",
    "stage_names_text",
    "sync_listbox",
    "trace_card_preferences",
    "trace_preferences",
    "trace_window_preferences",
]


def stage_names_text(names: Sequence[str]) -> str:
    """Return ordered stage names as the shared comma-separated text."""
    return ",".join(str(name).strip() for name in names if str(name).strip())


def names_from_text(raw: object) -> list[str]:
    """Return the ordered stage names held in comma-separated *raw*."""
    if not isinstance(raw, str):
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def read_stage_names(listbox: tk.Listbox) -> list[str]:
    """Return the names currently shown in *listbox*."""
    return [str(listbox.get(index)) for index in range(listbox.size())]


def sync_listbox(listbox: tk.Listbox, names: Sequence[str]) -> None:
    """Show *names* in *listbox*, leaving the widget alone when unchanged."""
    wanted = [str(name) for name in names]
    if read_stage_names(listbox) == wanted:
        return
    listbox.delete(0, tk.END)
    for name in wanted:
        listbox.insert(tk.END, name)


def button_row(
    parent: tk.Misc,
    actions: Sequence[tuple[str, Callable[[], None] | None]],
    *,
    pady: int | tuple[int, int] = (0, 4),
) -> dict[str, tk.Button]:
    """Pack the shared ordered-list buttons and return them by caption."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    buttons: dict[str, tk.Button] = {}
    for text, callback in actions:
        if callback is None:
            continue
        button = tk.Button(
            row,
            text=text,
            command=callback,
            font=styles.FONT_CAPTION,
            padx=6,
        )
        button.pack(side=tk.LEFT, padx=(0, 4))
        buttons[text] = button
    return buttons


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W4-1)."""
    _trace(
        variables,
        restoration_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    restoration_config.PREFERENCE_SAVERS,
    flag="_restoration_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    restoration_config.PREFERENCE_SAVERS,
    flag="_restoration_preferences_traced",
)
