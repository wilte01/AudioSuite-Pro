"""ui/rows.py — Album Art Sync controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-4).
The purge switch and the preference write traces are built here once, so the
standalone window and the Master Driver card show the same switch label and
save every parameter through the same saver table.  The other rows use the
shared parameter-spec row builders directly.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec

from ..utils import config as album_art_config


def switch_button(
    parent: tk.Misc,
    spec: ParameterSpec,
    variable: tk.BooleanVar,
    *,
    font: tuple[Any, ...],
) -> tk.Checkbutton:
    """Create one labelled switch bound to *variable*.

    The caller packs the returned button into its own layout, so the window
    can place it among its flat rows and the card can stack it in its body.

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


def trace_preferences(
    variables: dict[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W3-4).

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
        saver = album_art_config.PREFERENCE_SAVERS[key]
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )
