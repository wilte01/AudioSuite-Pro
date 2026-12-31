"""ui/rows.py — Waveform Editor controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-6).
The edit-script row, in-place switch, output folder row, output format row,
validation caption and output Browse dialog are shared by the standalone
window and the Master Driver card, so their labels, order and behaviour cannot
drift apart.  The preference write traces delegate to the shared helper in
``audio_suite_shared.ui_rows``, so both surfaces save each of the four
settings through the same saver table.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, ttk

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    caption_label,
    folder_entry_row,
    preference_tracer,
    spec_choice_row,
    wrapping_caption_label,
)

from ..core import parameters
from ..core.file_processor import options_error
from ..utils import config as waveform_config

__all__ = [
    "browse_output_folder",
    "edit_script_row",
    "format_row",
    "in_place_switch",
    "output_row",
    "trace_card_preferences",
    "trace_window_preferences",
    "validation_caption",
]


def edit_script_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int | None = None,
    on_apply: Callable[[], None] | None = None,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button | None]:
    """Pack the shared edit-script row and return its Entry and optional button.

    Args:
        parent: Container frame.
        var: String variable holding the edit script.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        on_apply: Callback for the window's Apply script button; ``None`` for
            the card, which runs the script as a batch.
        pady: Pack padding for the row.

    Returns:
        The Entry and the Apply script button, or ``None`` for the card.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    caption_label(row, parameters.EDIT_SCRIPT.label, width=label_width)
    entry = tk.Entry(
        row,
        textvariable=var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    entry.pack(side=tk.LEFT, fill="x", expand=True, padx=6)
    button: tk.Button | None = None
    if on_apply is not None:
        button = tk.Button(
            row,
            text="Apply script",
            command=on_apply,
            font=styles.FONT_BUTTON,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            disabledforeground=styles.FG_SUB,
            relief="flat",
            padx=8,
            state="disabled",
        )
        button.pack(side=tk.LEFT)
    return entry, button


def in_place_switch(
    parent: tk.Misc,
    var: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Checkbutton:
    """Pack the shared in-place switch and return it."""
    button = tk.Checkbutton(
        parent,
        text=parameters.IN_PLACE.label,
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
    button.pack(anchor="w", pady=pady)
    return button


def browse_output_folder(var: tk.StringVar) -> None:
    """Pick an output folder with the shared title and store it in *var*."""
    current = str(var.get()).strip()
    folder = filedialog.askdirectory(
        title=parameters.OUTPUT_DIALOG_TITLE,
        initialdir=(current if current and os.path.isdir(current) else ""),
    )
    if folder:
        var.set(folder)


def output_row(
    parent: tk.Misc,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = 24,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the shared output folder field and its Browse button."""
    return folder_entry_row(
        parent,
        parameters.OUTPUT_FOLDER.label,
        var,
        on_browse,
        label_width=label_width,
        pady=pady,
    )


def format_row(
    parent: tk.Misc,
    var: tk.StringVar,
    *,
    label_width: int = 24,
    combo_width: int = 10,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack the shared output format combobox."""
    return spec_choice_row(
        parent,
        parameters.OUTPUT_FORMAT,
        var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def validation_caption(
    parent: tk.Misc,
    *,
    edits_var: tk.StringVar,
    in_place_var: tk.BooleanVar,
    output_dir_var: tk.StringVar,
    format_var: tk.StringVar,
    require_edits: bool,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack the shared validation caption and keep it current.

    The window passes ``require_edits=False`` because an opened file may be
    edited interactively before a script is typed; the card passes ``True``
    because a batch needs a script.
    """

    def _message() -> str:
        return options_error(
            edits_var.get(),
            output_dir_var.get(),
            format_var.get(),
            bool(in_place_var.get()),
            require_edits=require_edits,
        )

    label = wrapping_caption_label(
        parent,
        text=_message(),
        fg=styles.COLOR_ERROR,
        pady=pady,
    )

    def _refresh(*_args: object) -> None:
        wanted = _message()
        if str(label.cget("text")) != wanted:
            label.config(text=wanted)

    variables: list[tk.Variable] = [
        edits_var,
        in_place_var,
        output_dir_var,
        format_var,
    ]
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


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    waveform_config.PREFERENCE_SAVERS,
    flag="_waveform_editor_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    waveform_config.PREFERENCE_SAVERS,
    flag="_waveform_editor_preferences_traced",
)
