"""ui/rows.py — Metadata Scrubber switch rows shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-1).
The labelled switch buttons are built here once, so the standalone window and
Master Driver card show the same labels and colours. The card's scope row uses
the shared driver ``add_scope_row`` helper, which shows the same label.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec


def switch_button(
    parent: tk.Misc,
    spec: ParameterSpec,
    variable: tk.BooleanVar,
    *,
    font: tuple[Any, ...] = styles.FONT_BODY_B,
) -> tk.Checkbutton:
    """Create one labelled switch bound to *variable*.

    The caller packs the returned button into its own layout, so the window
    can place a Guide link beside it and the card can stack it in its body.

    Args:
        parent: Container widget.
        spec: The shared parameter description.
        variable: The BooleanVar the switch writes.
        font: Font tuple for the checkbutton label.

    Returns:
        The Checkbutton.
    """
    return tk.Checkbutton(
        parent,
        text=spec.label,
        variable=variable,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        font=font,
    )


def trace_switch_preferences(variables: dict[str, tk.Variable]) -> None:
    """Save each shared switch when the user changes it (D3, W3-1).

    Args:
        variables: Parameter key -> the variable bound to that surface's switch.
    """
    from ..utils import config as scrubber_config

    for key, variable in variables.items():
        saver = scrubber_config.SWITCH_SAVERS[key]
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(bool(_v.get())),
        )
