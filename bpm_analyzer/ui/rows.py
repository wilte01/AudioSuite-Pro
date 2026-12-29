"""ui/rows.py — BPM Analyzer controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-5).
The BPM range pair, the parallel-processing row and the preference write
traces are built here once, so the standalone window and the Master Driver
card show the same labels, controls and bounds and save every parameter
through the same saver table.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_rows import (
    level_label,
    ordered_pair_command,
    slider_block,
)

from ..core import parameters
from ..utils import config as bpm_config


def range_pair_row(
    parent: tk.Misc,
    low_spec: ParameterSpec,
    high_spec: ParameterSpec,
    low_var: tk.Variable,
    high_var: tk.Variable,
    *,
    font: tuple[Any, ...],
    label_width: int | None = None,
    length: int = 220,
    pady: int | tuple[int, int] = 1,
) -> tuple[tk.Scale, tk.Scale]:
    """Pack the two-ended BPM range from its shared parameter specifications.

    Args:
        parent: Container widget.
        low_spec: Shared description of the minimum-BPM slider.
        high_spec: Shared description of the maximum-BPM slider.
        low_var: Variable the minimum slider writes.
        high_var: Variable the maximum slider writes.
        font: Font tuple for the row label.
        label_width: Fixed label width in characters, or ``None`` to size it.
        length: Track length of each slider in pixels.
        pady: Pack padding for the row.

    Returns:
        The ``(low, high)`` Scale pair.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)

    label_kwargs: dict[str, Any] = {
        "text": low_spec.label,
        "font": font,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "anchor": "w",
    }
    if label_width is not None:
        label_kwargs["width"] = label_width
    tk.Label(row, **label_kwargs).pack(side=tk.LEFT, anchor="n")

    keep_ordered = ordered_pair_command(low_var, high_var)
    low = slider_block(
        row,
        low_var,
        float(low_spec.minimum if low_spec.minimum is not None else 0),
        float(low_spec.maximum if low_spec.maximum is not None else 0),
        1.0 if low_spec.step is None else float(low_spec.step),
        length=length,
        caption=False,
    )
    low.configure(command=keep_ordered)
    level_label(row, "to", fg=styles.FG_MAIN)
    high = slider_block(
        row,
        high_var,
        float(high_spec.minimum if high_spec.minimum is not None else 0),
        float(high_spec.maximum if high_spec.maximum is not None else 0),
        1.0 if high_spec.step is None else float(high_spec.step),
        length=length,
        caption=False,
    )
    high.configure(command=keep_ordered)
    low_minimum = float(low_spec.minimum if low_spec.minimum is not None else 0)
    high_maximum = float(high_spec.maximum if high_spec.maximum is not None else 0)
    level_label(row, f"{low_minimum:g} to {high_maximum:g}", padx=(8, 0))
    return low, high


def parallel_row(
    parent: tk.Misc,
    parallel_var: tk.BooleanVar,
    workers_var: tk.Variable,
    *,
    font: tuple[Any, ...],
    length: int = 220,
    pady: int | tuple[int, int] = (10, 0),
) -> tk.Scale:
    """Pack the shared parallel-processing switch and workers slider.

    Args:
        parent: Container widget.
        parallel_var: BooleanVar the switch writes.
        workers_var: Numeric variable the workers slider writes.
        font: Font tuple for the switch and label.
        length: Track length of the workers slider in pixels.
        pady: Pack padding for the row.

    Returns:
        The workers Scale.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Checkbutton(
        row,
        text=parameters.PARALLEL.label,
        variable=parallel_var,
        font=font,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        disabledforeground=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    tk.Label(
        row,
        text=parameters.WORKERS.label,
        font=font,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="e",
    ).pack(side=tk.LEFT, padx=(12, 2), anchor="n")
    return slider_block(
        row,
        workers_var,
        float(parameters.WORKERS.minimum or 0),
        float(parameters.WORKERS.maximum or 0),
        1.0 if parameters.WORKERS.step is None else float(parameters.WORKERS.step),
        length=length,
    )


def trace_preferences(
    variables: dict[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W3-5).

    Args:
        variables: Parameter key -> the variable bound to that surface's
            control.
        owner: Object that remembers whether the traces are already installed.
        flag: Attribute name marking that *owner* has been traced.
    """
    if owner is not None and flag:
        if getattr(owner, flag, False) is True:
            return
        setattr(owner, flag, True)
    for key, variable in variables.items():
        saver = bpm_config.PREFERENCE_SAVERS[key]
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )
