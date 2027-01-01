"""ui/rows.py — Artwork Extractor controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-10).
The Include subfolders switch, Sidecar name field, Replace an existing sidecar
switch and preference traces are shared by the standalone window and the
Master Driver card, so their labels, order and behaviour cannot drift apart.
"""

from __future__ import annotations

import tkinter as tk

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_rows import preference_tracer, spec_text_row

from ..core import parameters
from ..utils import config as artwork_config

#: Caption column width in characters, shared by the window and card.
LABEL_WIDTH: int = 22

__all__ = [
    "LABEL_WIDTH",
    "force_row",
    "include_subfolders_row",
    "sidecar_name_row",
    "trace_card_preferences",
    "trace_window_preferences",
]


def _switch_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int],
) -> tk.Checkbutton:
    """Pack one canonical switch row from its parameter spec."""
    switch = tk.Checkbutton(
        parent,
        text=spec.label,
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


def include_subfolders_row(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (0, 2),
) -> tk.Checkbutton:
    """Pack the shared Include subfolders switch."""
    return _switch_row(parent, parameters.RECURSIVE, var, pady=pady)


def sidecar_name_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int = LABEL_WIDTH,
    entry_width: int = 24,
    pady: int | tuple[int, int] = 2,
) -> tk.Entry:
    """Pack the shared Sidecar name field from its parameter spec."""
    return spec_text_row(
        parent,
        parameters.SIDECAR_NAME,
        var,
        label_width=label_width,
        entry_width=entry_width,
        pady=pady,
    )


def force_row(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (2, 0),
) -> tk.Checkbutton:
    """Pack the shared Replace an existing sidecar switch."""
    return _switch_row(parent, parameters.FORCE, var, pady=pady)


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    artwork_config.PREFERENCE_SAVERS,
    flag="_artwork_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    artwork_config.PREFERENCE_SAVERS,
    flag="_artwork_preferences_traced",
)
