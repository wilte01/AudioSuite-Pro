"""ui/rows.py — Audio Joiner controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
The ordered segment-list editor, its name text helpers, the output row, the
stream-copy switch and the output Browse dialog are shared by the standalone
window and the Master Driver card, so their labels, order and behaviour cannot
drift apart.  The preference write traces delegate to the shared helper in
``audio_suite_shared.ui_rows``, so both surfaces save each setting through the
same saver table.  ``SegmentEditor`` owns the Move up, Move down and Reload
logic for both surfaces, and the list has a vertical scrollbar.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable, Mapping, Sequence
from tkinter import filedialog

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import (
    folder_entry_row,
    ordered_list_row,
    preference_tracer,
    spec_slider_row,
)
from audio_suite_shared.ui_rows import trace_preferences as _trace_preferences

from ..core import parameters
from ..utils import config as joiner_config

__all__ = [
    "SegmentEditor",
    "browse_output_dialog",
    "button_row",
    "names_from_text",
    "ordered_list_row",
    "output_row",
    "read_listbox",
    "segment_names_text",
    "segments_row",
    "spec_slider_row",
    "stream_copy_switch",
    "sync_listbox",
    "trace_card_preferences",
    "trace_preferences",
    "trace_window_preferences",
]


def segment_names_text(names: Sequence[str]) -> str:
    """Return ordered segment names as the shared comma-separated text."""
    return ",".join(str(name).strip() for name in names if str(name).strip())


def names_from_text(raw: object) -> list[str]:
    """Return the segment names held in comma-separated *raw*."""
    if not isinstance(raw, str):
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def read_listbox(listbox: tk.Listbox) -> list[str]:
    """Return the names currently shown in *listbox*, each item whole."""
    return [str(listbox.get(index)) for index in range(listbox.size())]


def sync_listbox(listbox: tk.Listbox, names: Sequence[str]) -> None:
    """Show *names* in *listbox*, leaving the widget alone when unchanged."""
    wanted = [str(name) for name in names]
    if read_listbox(listbox) == wanted:
        return
    listbox.delete(0, tk.END)
    for name in wanted:
        listbox.insert(tk.END, name)


def segments_row(
    parent: tk.Misc,
    *,
    label_width: int | None = 24,
    height: int = 7,
) -> tuple[tk.Frame, tk.Listbox]:
    """Pack the labelled ordered segment editor shared by both surfaces."""
    return ordered_list_row(
        parent,
        parameters.ORDER.label,
        label_width=label_width,
        height=height,
        font=styles.FONT_BODY,
        scrollbar=True,
    )


class SegmentEditor:
    """The ordered segment list and its Move up, Move down and Reload buttons.

    Both the window and the Master Driver card build this one editor.  It owns
    the listbox, the button row, selection handling, the move swap and the
    reload path, so the two surfaces cannot drift apart.  The surface supplies
    its current folder, its current names, how to save and display an order,
    how to rescan the folder and how to clear an unavailable folder.
    """

    def __init__(
        self,
        parent: tk.Misc,
        *,
        folder: Callable[[], str],
        names: Callable[[], list[str]],
        apply_order: Callable[[list[str]], None],
        rescan: Callable[[list[str]], list[str]],
        clear: Callable[[], None],
        label_width: int | None = 24,
        height: int = 7,
    ) -> None:
        self.row, self.listbox = segments_row(
            parent, label_width=label_width, height=height
        )
        self._folder = folder
        self._names = names
        self._apply_order = apply_order
        self._rescan = rescan
        self._clear = clear
        self.buttons = button_row(
            parent,
            (
                ("Move up", lambda: self.move(-1)),
                ("Move down", lambda: self.move(1)),
                ("Reload", self.reload),
            ),
        )

    def move(self, delta: int) -> bool:
        """Move the selected entry by *delta* slots; return whether it moved."""
        selection = self.listbox.curselection()
        if not selection:
            return False
        order = list(self._names())
        index = int(selection[0])
        target = index + delta
        if not 0 <= target < len(order):
            return False
        order[index], order[target] = order[target], order[index]
        self._apply_order(order)
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(target)
        self.listbox.see(target)
        return True

    def reload(self) -> bool:
        """Rescan the folder; return whether names remain in the editor."""
        folder = self._folder().strip()
        if not folder or not os.path.isdir(folder):
            self._clear()
            return False
        names = self._rescan(list(self._names()))
        if not names:
            self._clear()
            return False
        self._apply_order(names)
        return True


def button_row(
    parent: tk.Misc,
    actions: Sequence[tuple[str, Callable[[], object] | None]],
    *,
    pady: int | tuple[int, int] = (0, 4),
) -> dict[str, tk.Button]:
    """Pack the shared ordered-list buttons and return them by caption."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    buttons: dict[str, tk.Button] = {}
    for text, callback in actions:
        if callback is None:
            continue
        button = tk.Button(
            row,
            text=text,
            command=callback,
            font=styles.FONT_CAPTION,
            padx=6,
        )
        button.pack(side=tk.LEFT, padx=(0, 4))
        buttons[text] = button
    return buttons


def output_row(
    parent: tk.Misc,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = 24,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the shared output-file field and its Browse button."""
    return folder_entry_row(
        parent,
        parameters.OUTPUT.label,
        var,
        on_browse,
        label_width=label_width,
        pady=pady,
    )


def stream_copy_switch(
    parent: tk.Misc,
    var: tk.Variable,
    *,
    pady: int | tuple[int, int] = (4, 0),
) -> tk.Checkbutton:
    """Pack the shared stream-copy switch and return it."""
    button = tk.Checkbutton(
        parent,
        text=parameters.COPY.label,
        variable=var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    )
    button.pack(anchor="w", pady=pady)
    return button


def browse_output_dialog(initialdir: str = "", initialfile: str = "") -> str:
    """Open the shared output-file save dialog and return the chosen path.

    Args:
        initialdir: Folder the dialog starts in.
        initialfile: File name the dialog starts with.

    Returns:
        The chosen path, or ``""`` when the dialog is cancelled.
    """
    chosen = filedialog.asksaveasfilename(
        title=parameters.OUTPUT_DIALOG_TITLE,
        initialdir=initialdir,
        initialfile=initialfile,
        defaultextension=parameters.OUTPUT_DIALOG_EXTENSION,
        filetypes=list(parameters.OUTPUT_DIALOG_FILETYPES),
    )
    return chosen if isinstance(chosen, str) else ""


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W4-4)."""
    _trace_preferences(
        variables,
        joiner_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )


trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    joiner_config.PREFERENCE_SAVERS,
    flag="_audio_joiner_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    joiner_config.PREFERENCE_SAVERS,
    flag="_audio_joiner_preferences_traced",
)
