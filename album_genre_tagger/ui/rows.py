"""ui/rows.py — Album Genre Tagger preference traces shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-3).
The standalone window and the Master Driver card install their write traces
through this one helper, so both surfaces save each changed parameter through
the same saver table.
"""

from __future__ import annotations

import tkinter as tk

from ..utils import config as album_genre_config


def trace_preferences(variables: dict[str, tk.Variable]) -> None:
    """Save each shared parameter when the user changes it (D3, W3-3).

    Args:
        variables: Parameter key -> the variable bound to that surface's
            control.
    """
    for key, variable in variables.items():
        saver = album_genre_config.PREFERENCE_SAVERS[key]
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )
