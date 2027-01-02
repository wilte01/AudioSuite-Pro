"""ui/rows.py — Pitch / Time controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-12).
The Tempo / Pitch radio row, the two slider rows and preference traces are
shared by the standalone window and the Master Driver card, so their labels,
order, choices and saved-store behaviour cannot drift apart.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    caption_label,
    preference_tracer,
    spec_slider_row,
)

from ..core import parameters
from ..utils import config as pitch_time_config

__all__ = [
    "LABEL_WIDTH",
    "mode_row",
    "slider_rows",
    "trace_card_preferences",
    "trace_window_preferences",
]

#: Character width reserved for the shared caption column.
LABEL_WIDTH = 22


def mode_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    command: Callable[[], None] | None = None,
    label_width: int = LABEL_WIDTH,
    pady: int | tuple[int, int] = 2,
) -> tk.Frame:
    """Pack the shared Tempo / Pitch radio row from its parameter spec.

    Args:
        parent: Container frame.
        var: The ``StringVar`` holding the stored mode id.
        command: Optional callback invoked when the user picks a radio button.
        label_width: Fixed caption width in characters.
        pady: Pack padding for the row.

    Returns:
        The row frame.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.MODE.label, width=label_width)
    for choice in parameters.MODE.choices:
        button = tk.Radiobutton(
            row,
            text=choice.label,
            variable=var,
            value=choice.stored,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        )
        if command is not None:
            button.configure(command=command)
        button.pack(side=tk.LEFT, padx=(0, 12))
    return row


def slider_rows(
    parent: tk.Misc,
    variables: Mapping[str, tk.StringVar],
    *,
    label_width: int = LABEL_WIDTH,
    length: int = 220,
) -> dict[str, tk.Scale]:
    """Pack the rate and semitone sliders in parameter order.

    Args:
        parent: Container frame.
        variables: Parameter key -> ``StringVar`` for the slider values.
        label_width: Fixed caption width in characters.
        length: Track length in pixels, shared by both sliders.

    Returns:
        Parameter key -> Scale for the two slider parameters, in order.
    """
    scales: dict[str, tk.Scale] = {}
    for spec in parameters.PARAMETERS:
        if spec.kind != "slider":
            continue
        scales[spec.key] = spec_slider_row(
            parent,
            spec,
            variables[spec.key],
            label_width=label_width,
            length=length,
        )
    return scales


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    pitch_time_config.PREFERENCE_SAVERS,
    flag="_pitch_time_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    pitch_time_config.PREFERENCE_SAVERS,
    flag="_pitch_time_preferences_traced",
)
