"""ui/rows.py — Stem Separator controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
The output folder row, choice rows, device row, required caption, group
heading, stem grid and switches are shared by the standalone window and the
Master Driver card, so their labels, order and behaviour cannot drift apart.
The preference write traces delegate to the shared helper in
``audio_suite_shared.ui_rows``, so both surfaces save each of the fifteen
settings through the same saver table.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping
from tkinter import ttk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.gpu_utils import status_line
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_rows import (
    caption_label,
    folder_entry_row,
    preference_tracer,
    spec_choice_row,
)

from ..core import parameters
from ..core.models import SIX_STEM_NAMES, selectable_stems, selected_stems
from ..utils import config as stem_config

__all__ = [
    "choice_row",
    "device_row",
    "group_heading",
    "mix_switch",
    "output_row",
    "required_caption",
    "stem_switch_grid",
    "trace_card_preferences",
    "trace_window_preferences",
    "two_stem_switch",
]

#: Narrowest a wrapped caption uses, so a squeezed label stays readable.
_CAPTION_WRAP_FLOOR = 120


def _wrapping_label(
    parent: tk.Misc,
    *,
    text: str = "",
    textvariable: tk.StringVar | None = None,
    fg: str,
    pady: int | tuple[int, int],
) -> tk.Label:
    """Pack a caption that wraps to the width the surface gives it."""
    kwargs: dict[str, Any] = {
        "font": styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": fg,
        "anchor": "w",
        "justify": tk.LEFT,
        "wraplength": 480,
    }
    if textvariable is None:
        kwargs["text"] = text
    else:
        kwargs["textvariable"] = textvariable
    label = tk.Label(parent, **kwargs)
    label.pack(fill="x", pady=pady)

    def _on_configure(event: "tk.Event[tk.Misc]") -> None:
        wanted = max(_CAPTION_WRAP_FLOOR, event.width - 8)
        if int(str(label.cget("wraplength"))) != wanted:
            label.config(wraplength=wanted)

    label.bind("<Configure>", _on_configure)
    return label


def group_heading(
    parent: tk.Misc,
    title: str,
    *,
    pady: int | tuple[int, int] = (8, 2),
) -> tk.Label:
    """Pack one shared group heading and return its Label."""
    label = tk.Label(
        parent,
        text=title,
        font=styles.FONT_CAPTION_B,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
    )
    label.pack(fill="x", pady=pady)
    return label


def output_row(
    parent: tk.Misc,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = 24,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the shared stem output folder field and its Browse button."""
    return folder_entry_row(
        parent,
        parameters.OUTPUT.label,
        var,
        on_browse,
        label_width=label_width,
        pady=pady,
    )


def choice_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.StringVar,
    *,
    label_width: int = 24,
    combo_width: int = 10,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack a labelled read-only combobox from a shared parameter spec."""
    return spec_choice_row(
        parent,
        spec,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def device_row(
    parent: tk.Misc,
    var: tk.StringVar,
    status_var: tk.StringVar,
    on_refresh: Callable[[], None] | None = None,
    *,
    label_width: int = 24,
    pady: int | tuple[int, int] = 1,
) -> tuple[ttk.Combobox, tk.Button, tk.Label]:
    """Pack the device row, its Re-check button and its status caption.

    The caption tracks the device variable on every write, so a choice made
    here, a saved value or a launcher override all say what torch reports.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.DEVICE.label, width=label_width)
    combo = ttk.Combobox(
        row,
        textvariable=var,
        values=list(parameters.DEVICE.display_values()),
        state="readonly",
        width=8,
        font=styles.FONT_BODY,
    )
    combo.pack(side=tk.LEFT, padx=6)

    def _refresh_status(*_args: object) -> None:
        wanted = status_line(str(var.get()))
        if status_var.get() != wanted:
            status_var.set(wanted)

    button = tk.Button(
        row,
        text="Re-check",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_CAPTION,
        padx=8,
        command=on_refresh if on_refresh is not None else _refresh_status,
    )
    button.pack(side=tk.LEFT, padx=8)
    status = _wrapping_label(
        parent,
        textvariable=status_var,
        fg=styles.FG_SUB,
        pady=(0, 4),
    )
    trace_id = var.trace_add("write", _refresh_status)
    _refresh_status()

    def _detach(event: tk.Event) -> None:
        if event.widget is not row:
            return
        try:
            var.trace_remove("write", trace_id)
        except (tk.TclError, ValueError):
            pass

    row.bind("<Destroy>", _detach, add="+")
    return combo, button, status


def required_caption(
    parent: tk.Misc,
    *,
    output_dir: tk.StringVar,
    model: tk.StringVar,
    two_stem: tk.BooleanVar,
    stem_vars: Mapping[str, tk.BooleanVar],
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack the shared six-stem required caption and keep it current.

    The caption shows while the output folder is blank, or while no stem the
    chosen model offers is ticked outside two-stem mode.
    """

    def _needs_required() -> bool:
        if not str(output_dir.get()).strip():
            return True
        switches = {stem: stem_vars[stem].get() for stem in SIX_STEM_NAMES}
        return not selected_stems(switches, str(model.get()), two_stem.get())

    label = _wrapping_label(
        parent,
        text=parameters.REQUIRED_HINT if _needs_required() else "",
        fg=styles.COLOR_ERROR,
        pady=pady,
    )

    def _refresh(*_args: object) -> None:
        wanted = parameters.REQUIRED_HINT if _needs_required() else ""
        if str(label.cget("text")) != wanted:
            label.config(text=wanted)

    variables: list[tk.Variable] = [output_dir, model, two_stem]
    variables.extend(stem_vars[stem] for stem in SIX_STEM_NAMES)
    trace_ids = [var.trace_add("write", _refresh) for var in variables]

    def _detach(event: tk.Event) -> None:
        if event.widget is not label:
            return
        for var, trace_id in zip(variables, trace_ids, strict=True):
            try:
                var.trace_remove("write", trace_id)
            except (tk.TclError, ValueError):
                pass

    label.bind("<Destroy>", _detach, add="+")
    return label


def _switch(
    parent: tk.Misc,
    label: str,
    var: tk.Variable,
) -> tk.Checkbutton:
    """Build one shared Checkbutton without packing it."""
    return tk.Checkbutton(
        parent,
        text=label,
        variable=var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        disabledforeground=styles.FG_SUB,
        anchor="w",
    )


def two_stem_switch(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Checkbutton:
    """Pack the shared Two stems switch and return it."""
    button = _switch(parent, parameters.TWO_STEM.label, var)
    button.pack(anchor="w", pady=pady)
    return button


def mix_switch(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
    pack: bool = True,
) -> tk.Checkbutton:
    """Build or pack the shared Also write the mix switch and return it."""
    button = _switch(parent, parameters.MIX.label, var)
    if pack:
        button.pack(anchor="w", pady=pady)
    return button


def stem_switch_grid(
    parent: tk.Misc,
    stem_vars: Mapping[str, tk.BooleanVar],
    model: tk.StringVar,
    two_stem: tk.BooleanVar,
    *,
    columns: int = 3,
    pady: int | tuple[int, int] = (2, 2),
) -> dict[str, tk.Checkbutton]:
    """Pack the shared three-column stem grid and follow model/two-stem."""
    grid = tk.Frame(parent, bg=styles.BG_WHITE)
    grid.pack(fill="x", pady=pady)
    buttons: dict[str, tk.Checkbutton] = {}
    for index, stem in enumerate(SIX_STEM_NAMES):
        button = _switch(
            grid,
            parameters.STEM_SPECS[stem].label,
            stem_vars[stem],
        )
        button.grid(
            row=index // columns,
            column=index % columns,
            sticky="w",
            padx=(0, 8),
            pady=1,
        )
        buttons[stem] = button

    def _sync(*_args: object) -> None:
        if two_stem.get():
            for button in buttons.values():
                button.config(state="disabled")
            return
        allowed = selectable_stems(str(model.get()))
        for stem, button in buttons.items():
            button.config(state="normal" if stem in allowed else "disabled")

    model_trace = model.trace_add("write", _sync)
    two_stem_trace = two_stem.trace_add("write", _sync)
    _sync()

    def _detach(event: tk.Event) -> None:
        if event.widget is not grid:
            return
        for var, trace_id in (
            (model, model_trace),
            (two_stem, two_stem_trace),
        ):
            try:
                var.trace_remove("write", trace_id)
            except (tk.TclError, ValueError):
                pass

    grid.bind("<Destroy>", _detach, add="+")
    return buttons


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    stem_config.PREFERENCE_SAVERS,
    flag="_stem_separator_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    stem_config.PREFERENCE_SAVERS,
    flag="_stem_separator_preferences_traced",
)
