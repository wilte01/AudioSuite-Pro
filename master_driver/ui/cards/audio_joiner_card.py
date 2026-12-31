"""Audio Joiner card for the Master Driver UI.

Changed in 2.5.0: new tool (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E5).

Changed in 3.3.0: the gap and crossfade lengths are sliders, so the two numeric
settings are set the same way as every other card's.

Changed in 3.4.0: the output file row is the shared file control, so its Browse
button picks the file the joiner writes instead of leaving the path typed.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).
Changed in 3.7.0: the Output file row follows the segment order and precedes
the gap and crossfade sliders, mirroring the window (D43).

Changed in 4.1.0: every label, bound and default comes from the shared Audio
Joiner parameter definition (W4-4).  The comma Entry is replaced by the
window's ordered segment-list editor (Move up, Move down, Reload), the output
row opens the same save dialog, and every setting saves through the shared
preference store when the user changes it.  Rebuilding the card does not stack
duplicate preference traces.
"""

import os
import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_joiner.core import parameters
from audio_joiner.core.join import available_order
from audio_joiner.ui import rows as joiner_rows
from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_file_row,
    add_spec_slider_row,
    build_card_shell,
)


def _folder_text(state: "AppState") -> str:
    """Return the batch folder the card resolves its segment order against."""
    variable = getattr(state, "dir_path", None)
    if isinstance(variable, tk.Variable):
        return str(variable.get()).strip()
    return ""


def _scan_order(state: "AppState") -> list[str]:
    """Return the card's segment names in editor order.

    A blank or missing folder has no names to list, so the order text is not
    split on commas into bogus rows; the saved order stays in the variable.
    """
    folder = _folder_text(state)
    if not folder or not os.path.isdir(folder):
        return []
    return available_order(folder, str(state.audio_joiner_order.get()).strip())


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "audio_joiner.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        _row, listbox = joiner_rows.segments_row(body, label_width=24, height=7)
        joiner_rows.sync_listbox(listbox, _scan_order(state))
        syncing = [False]

        def _sync_from_state(*_args: object) -> None:
            """Mirror an external order or folder change into the list."""
            if syncing[0]:
                return
            joiner_rows.sync_listbox(listbox, _scan_order(state))

        def _write_order(names: list[str]) -> None:
            """Write names once to the shared variable and sync the list."""
            syncing[0] = True
            try:
                state.audio_joiner_order.set(joiner_rows.segment_names_text(names))
            finally:
                syncing[0] = False
            joiner_rows.sync_listbox(listbox, names)

        def _move(delta: int) -> None:
            """Swap the selected entry with its neighbour."""
            names = joiner_rows.read_listbox(listbox)
            selection = listbox.curselection()
            if not selection:
                return
            index = int(selection[0])
            target = index + delta
            if not 0 <= target < len(names):
                return
            names[index], names[target] = names[target], names[index]
            _write_order(names)
            listbox.selection_clear(0, tk.END)
            listbox.selection_set(target)
            listbox.see(target)

        def _reload() -> None:
            """Re-read the folder, keeping the current list order."""
            folder = _folder_text(state)
            if not folder or not os.path.isdir(folder):
                joiner_rows.sync_listbox(listbox, [])
                return
            current = joiner_rows.segment_names_text(joiner_rows.read_listbox(listbox))
            names = available_order(folder, current)
            joiner_rows.sync_listbox(listbox, names)
            full = joiner_rows.segment_names_text(names)
            if names and full != state.audio_joiner_order.get():
                _write_order(names)

        joiner_rows.button_row(
            body,
            (
                ("Move up", lambda: _move(-1)),
                ("Move down", lambda: _move(1)),
                ("Reload", _reload),
            ),
        )

        order_trace = state.audio_joiner_order.trace_add("write", _sync_from_state)
        folder_var = getattr(state, "dir_path", None)
        folder_trace = ""
        if isinstance(folder_var, tk.Variable):
            folder_trace = folder_var.trace_add("write", _sync_from_state)

        def _cleanup(event: tk.Event[tk.Misc]) -> None:
            """Drop the variable traces when this editor is destroyed."""
            if event.widget is not listbox:
                return
            try:
                state.audio_joiner_order.trace_remove("write", order_trace)
            except tk.TclError:
                pass
            if folder_trace and isinstance(folder_var, tk.Variable):
                try:
                    folder_var.trace_remove("write", folder_trace)
                except tk.TclError:
                    pass

        listbox.bind("<Destroy>", _cleanup, add="+")

        add_file_row(
            body,
            state,
            parameters.OUTPUT.label,
            "audio_joiner_output",
            title=parameters.OUTPUT_DIALOG_TITLE,
            defaultextension=parameters.OUTPUT_DIALOG_EXTENSION,
            filetypes=list(parameters.OUTPUT_DIALOG_FILETYPES),
            label_width=24,
        )

        add_spec_slider_row(
            body,
            state,
            parameters.GAP,
            "audio_joiner_gap_ms",
            label_width=24,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.CROSSFADE,
            "audio_joiner_crossfade_ms",
            label_width=24,
        )

        joiner_rows.stream_copy_switch(body, state.audio_joiner_copy)
        joiner_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Audio Joiner",
        toggle_var=state.module_toggles["audio_joiner"],
        body_builder=_body,
    )
