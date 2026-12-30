"""ui/rows.py — Tag Field Updater controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-3).
The rule-template row, saved-group row, filename switch, required hint,
multi-line pattern editor, blank-fill switch and dry-run note are shared by the
standalone window and the Master Driver card, so their labels, order and
behaviour cannot drift apart.  The preference write traces delegate to the
shared helper in ``audio_suite_shared.ui_rows``, so both surfaces save each
setting through the same saver table.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping
from tkinter import ttk

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import trace_preferences as _trace_preferences

from ..core import parameters
from ..utils import config as tag_config

__all__ = [
    "dry_run_note",
    "filename_switch",
    "load_group_values",
    "only_fill_blanks_row",
    "pattern_editor",
    "required_hint",
    "rule_template_row",
    "save_group",
    "saved_group_row",
    "split_pattern_lines",
    "trace_preferences",
]


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W4-3)."""
    _trace_preferences(
        variables,
        tag_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )


def _caption(
    row: tk.Misc,
    text: str,
    *,
    width: int | None = None,
    fg: str | None = None,
) -> tk.Label:
    """Return a caption label packed into *row*."""
    label_kwargs: dict[str, object] = {
        "text": text,
        "font": styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN if fg is None else fg,
        "anchor": "w",
    }
    if width is not None:
        label_kwargs["width"] = width
    label = tk.Label(row, **label_kwargs)  # type: ignore[arg-type]
    label.pack(side=tk.LEFT)
    return label


def rule_template_row(
    parent: tk.Misc,
    variable: tk.StringVar,
    *,
    names: list[str],
    on_selected: Callable[[], None],
    on_edit: Callable[[], None],
    label_width: int = 16,
    combo_width: int = 22,
    pady: int | tuple[int, int] = (0, 2),
) -> ttk.Combobox:
    """Pack the shared ``Rule template:`` row with its ``Edit...`` button.

    Args:
        parent: Container frame.
        variable: Variable holding the selected saved template name.
        names: Saved template names for the read-only combobox.
        on_selected: Callback when a template is chosen.
        on_edit: Callback for the ``Edit...`` button.
        label_width: Character width reserved for the label column.
        combo_width: Character width of the combobox.
        pady: Pack padding for the row.

    Returns:
        The read-only Combobox.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    _caption(row, parameters.RULE_TEMPLATE.label, width=label_width)
    combo = ttk.Combobox(
        row,
        textvariable=variable,
        state="readonly",
        width=combo_width,
        font=styles.FONT_BODY,
        values=sorted(names),
    )
    combo.pack(side=tk.LEFT, padx=(6, 0))
    combo.bind("<<ComboboxSelected>>", lambda _event: on_selected())
    ttk.Button(row, text="Edit...", command=on_edit).pack(side=tk.LEFT, padx=(6, 0))
    return combo


def saved_group_row(
    parent: tk.Misc,
    variable: tk.StringVar,
    *,
    names: list[str],
    on_load: Callable[[], None],
    on_save: Callable[[], None],
    label_width: int = 16,
    combo_width: int = 22,
    pady: int | tuple[int, int] = (0, 2),
) -> ttk.Combobox:
    """Pack the shared ``Saved group:`` row with ``Load`` and ``Save as...``.

    Args:
        parent: Container frame.
        variable: Variable holding the selected saved group name.
        names: Saved action-group names for the read-only combobox.
        on_load: Callback for the ``Load`` button.
        on_save: Callback for the ``Save as...`` button.
        label_width: Character width reserved for the label column.
        combo_width: Character width of the combobox.
        pady: Pack padding for the row.

    Returns:
        The read-only Combobox.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    _caption(row, parameters.ACTION_GROUP.label, width=label_width)
    combo = ttk.Combobox(
        row,
        textvariable=variable,
        state="readonly",
        width=combo_width,
        font=styles.FONT_BODY,
        values=sorted(names),
    )
    combo.pack(side=tk.LEFT, padx=(6, 0))
    ttk.Button(row, text="Load", command=on_load).pack(side=tk.LEFT, padx=(6, 0))
    ttk.Button(row, text="Save as...", command=on_save).pack(side=tk.LEFT, padx=(6, 0))
    return combo


def filename_switch(
    parent: tk.Misc,
    variable: tk.BooleanVar,
    *,
    command: Callable[[], None] | None = None,
    pady: int | tuple[int, int] = (2, 0),
) -> tuple[tk.Frame, tk.Checkbutton]:
    """Pack the shared ``Tag from filenames`` switch.

    Args:
        parent: Container frame.
        variable: Boolean variable bound to the switch.
        command: Optional callback when the user toggles the switch.
        pady: Pack padding for the row.

    Returns:
        The row frame and its Checkbutton, so a surface can add a Guide link.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    kwargs: dict[str, object] = {}
    if command is not None:
        kwargs["command"] = command
    check = tk.Checkbutton(
        row,
        text=parameters.FILENAME_MODE.label,
        variable=variable,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        font=styles.FONT_BODY,
        anchor="w",
        **kwargs,  # type: ignore[arg-type]
    )
    check.pack(side=tk.LEFT)
    return row, check


def required_hint(
    parent: tk.Misc,
    filename_mode: tk.BooleanVar,
    patterns: tk.StringVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Label:
    """Pack the required hint that shows while filename mode needs a pattern.

    Args:
        parent: Container frame.
        filename_mode: Boolean variable for the filename switch.
        patterns: String variable holding the pattern box's text.
        pady: Pack padding for the hint.

    Returns:
        The hint Label; its text is empty while the field is not required.
    """

    def _needed() -> bool:
        return bool(filename_mode.get()) and not patterns.get().strip()

    label = tk.Label(
        parent,
        text=parameters.REQUIRED_HINT if _needed() else "",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.COLOR_ERROR,
        anchor="w",
        justify="left",
        wraplength=460,
    )
    label.pack(fill="x", pady=pady)

    def _refresh(*_args: object) -> None:
        text = parameters.REQUIRED_HINT if _needed() else ""
        if str(label.cget("text")) != text:
            label.config(text=text)

    filename_trace = filename_mode.trace_add("write", _refresh)
    patterns_trace = patterns.trace_add("write", _refresh)

    def _detach(event: tk.Event) -> None:
        """Drop the variable traces when the label is destroyed (W4-3)."""
        if event.widget is not label:
            return
        for variable, trace_id in (
            (filename_mode, filename_trace),
            (patterns, patterns_trace),
        ):
            try:
                variable.trace_remove("write", trace_id)
            except (tk.TclError, ValueError):
                continue

    label.bind("<Destroy>", _detach, add="+")
    return label


def pattern_editor(
    parent: tk.Misc,
    variable: tk.StringVar,
    *,
    expand: bool = False,
    height: int = 5,
    width: int = 60,
    label_width: int = 16,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Text:
    """Pack the shared labelled multi-line pattern editor with a scrollbar.

    The box grows with the window when *expand* is true, scrolls for a long
    list, and wraps only on screen, so a wrapped pattern remains one line.
    The caption and the box share one row frame, so parity readers find the
    ``Filename patterns:`` label as the box's row label.

    Args:
        parent: Container frame.
        variable: String variable the box and the run share.
        expand: Whether the row expands to fill the window height.
        height: Number of visible text lines.
        width: Requested box width in characters.
        label_width: Character width reserved for the label column.
        pady: Pack padding for the row.

    Returns:
        The Text widget.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    if expand:
        row.pack(fill="both", expand=True, pady=pady)
    else:
        row.pack(fill="x", pady=pady)
    label = _caption(row, parameters.PATTERNS.label, width=label_width)
    label.pack_configure(anchor="n")
    box = tk.Text(
        row,
        height=height,
        width=width,
        wrap=tk.WORD,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
        font=styles.FONT_MONO,
        relief=tk.SOLID,
        borderwidth=1,
    )
    scroll = ttk.Scrollbar(row, orient="vertical", command=box.yview)
    box.configure(yscrollcommand=scroll.set)
    box.insert("1.0", variable.get())
    box.edit_modified(False)
    box.pack(side=tk.LEFT, fill="both", expand=True, padx=(6, 0))
    scroll.pack(side=tk.RIGHT, fill="y")
    _bind_pattern_box(box, variable)
    return box


def _bind_pattern_box(box: tk.Text, variable: tk.StringVar) -> None:
    """Keep the pattern box and its variable equal, detaching on destroy.

    A card can be rebuilt against the same long-lived variables.  Without
    removing the variable trace when the box dies, the next edit calls a
    destroyed Text widget and Tk reports ``invalid command name`` (W4-3).
    """
    syncing = [False]

    def _from_box(_event: object = None) -> None:
        if syncing[0]:
            return
        try:
            text = box.get("1.0", "end-1c")
        except tk.TclError:
            return
        if text == variable.get():
            return
        syncing[0] = True
        try:
            variable.set(text)
        finally:
            syncing[0] = False

    def _from_var(*_args: object) -> None:
        if syncing[0]:
            return
        try:
            current = box.get("1.0", "end-1c")
        except tk.TclError:
            return
        text = variable.get()
        if current == text:
            return
        syncing[0] = True
        try:
            box.delete("1.0", tk.END)
            box.insert("1.0", text)
            box.edit_modified(False)
        finally:
            syncing[0] = False

    def _on_modified(_event: object) -> None:
        if box.edit_modified():
            box.edit_modified(False)
            _from_box()

    box.bind("<<Modified>>", _on_modified)
    trace_id = variable.trace_add("write", _from_var)

    def _detach(event: tk.Event) -> None:
        if event.widget is not box:
            return
        try:
            variable.trace_remove("write", trace_id)
        except (tk.TclError, ValueError):
            pass

    box.bind("<Destroy>", _detach, add="+")
    _from_var()


def only_fill_blanks_row(
    parent: tk.Misc,
    variable: tk.BooleanVar,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tuple[tk.Frame, tk.Checkbutton]:
    """Pack the shared ``Only fill blank tags`` switch.

    Args:
        parent: Container frame.
        variable: Boolean variable bound to the switch.
        pady: Pack padding for the row.

    Returns:
        The row frame and its Checkbutton, so a surface can add a Guide link.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    check = tk.Checkbutton(
        row,
        text=parameters.ONLY_FILL_BLANKS.label,
        variable=variable,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        font=styles.FONT_BODY,
        anchor="w",
    )
    check.pack(side=tk.LEFT)
    return row, check


def dry_run_note(
    parent: tk.Misc,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Label:
    """Pack the shared dry-run note shown on both surfaces.

    Args:
        parent: Container frame.
        pady: Pack padding for the note.

    Returns:
        The note Label.
    """
    label = tk.Label(
        parent,
        text=parameters.DRY_RUN_NOTE,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
        justify="left",
        wraplength=460,
    )
    label.pack(fill="x", pady=pady)
    return label


def load_group_values(
    filename_mode: tk.BooleanVar,
    patterns: tk.StringVar,
    only_fill_blanks: tk.BooleanVar,
    rule_template: tk.StringVar,
    group: tag_config.ActionGroup,
) -> None:
    """Fill both source controls from a saved action group.

    Args:
        filename_mode: Boolean variable for the filename switch.
        patterns: String variable holding the pattern box's text.
        only_fill_blanks: Boolean variable for the write mode.
        rule_template: String variable holding the selected rule template.
        group: The :class:`ActionGroup` to load.
    """
    patterns.set("\n".join(group.patterns))
    only_fill_blanks.set(group.only_fill_blanks)
    rule_template.set(parameters.DEFAULT_RULE_TEMPLATE)
    filename_mode.set(True)


def split_pattern_lines(value: object) -> tuple[str, ...]:
    """Return the box's non-blank pattern lines, in order."""
    return parameters.split_pattern_lines(value)


def save_group(
    name: str, pattern_text: object, only_fill_blanks: bool
) -> tag_config.ActionGroup:
    """Save the current pattern box under *name* through the shared store."""
    return tag_config.save_action_group(
        name,
        split_pattern_lines(pattern_text),
        only_fill_blanks=only_fill_blanks,
    )
