"""ui/rows.py — Mood Analyzer controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-7).
The parallel-processing row and the preference write traces delegate to the
shared builders in ``audio_suite_shared.ui_rows``, so the standalone window and
the Master Driver card show the same labels, controls and bounds and save every
parameter through the same saver table as BPM Analyzer and Key Detector.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Mapping
from typing import Any

from audio_suite_shared.ui_rows import spec_parallel_row
from audio_suite_shared.ui_rows import trace_preferences as _trace_preferences

from ..core import parameters
from ..utils import config as mood_config


def parallel_row(
    parent: tk.Misc,
    parallel_var: tk.BooleanVar,
    workers_var: tk.Variable,
    *,
    font: tuple[Any, ...],
    length: int = 220,
    pady: int | tuple[int, int] = (10, 0),
) -> tk.Scale:
    """Pack Mood Analyzer's shared parallel-processing switch and workers slider."""
    return spec_parallel_row(
        parent,
        parameters.PARALLEL,
        parameters.WORKERS,
        parallel_var,
        workers_var,
        font=font,
        length=length,
        pady=pady,
    )


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W3-7)."""
    _trace_preferences(
        variables,
        mood_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )
