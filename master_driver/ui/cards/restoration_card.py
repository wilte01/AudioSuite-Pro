"""restoration_card.py — Restoration module card.

The card carries the scope switch, the ordered stage-list editor, the mode and
the six numeric settings, because one run applies the stage chain (or the one
mode when the list is empty) and the driver passes all of them to the tool's
parser.  The card keeps the tool's shipped name ("Restoration (Declip)") so
presets, the guide registry and the undo history keep referring to the same
tool.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-2).

Changed in 2.3.0: Restoration (Declip)'s Master Driver card (F-08a).

Changed in 3.3.0: the scope switch leads the body, and every numeric setting is
a slider bounded by the range the tool's own parser accepts.

Changed in 3.4.0: every slider is bounded and stepped exactly as the window's
is, and the mode list is the tool's own ``MODES``, so a batch and a hand run
can select the same repair.

Changed in 3.6.0: an optional ordered Stages field carries ``--stages`` (WP-3).

Changed in 3.7.0: Stages precedes Repair mode, because a stage list decides
which repair runs (D43).

Changed in 4.1.0: every label, choice, default and bound comes from the shared
Restoration parameter definition (W4-1).  The free-text Stages entry is
replaced by the window's ordered stage-list editor (Add Stage, Remove, Up,
Down), Diagnose is declared window-only in a card note, and every setting saves
through the shared preference store when the user changes it.  Rebuilding the
card does not stack duplicate preference traces.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_row,
    add_spec_slider_row,
    add_wrapping_caption,
    build_card_shell,
)
from restoration.core import parameters
from restoration.ui import rows as restoration_rows


def _persist_preferences(state: "AppState") -> None:
    """Save each shared parameter when the card changes it (D3, W4-1).

    Args:
        state: The Master Driver state holding the card variables.
    """
    restoration_rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_restoration_preferences_traced",
    )


def _selected_index(listbox: tk.Listbox, count: int) -> int:
    """Return the selected row index, or the last row when none is selected."""
    selection = listbox.curselection()
    if selection:
        return int(selection[0])
    return count - 1 if count else -1


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(
            body,
            state,
            "restoration_recursive",
            text=parameters.RECURSIVE.label,
        )

        _row, listbox = restoration_rows.ordered_list_row(
            body,
            parameters.STAGES.label,
            label_width=26,
            height=4,
            font=styles.FONT_BODY,
            label_font=styles.FONT_BODY,
        )
        restoration_rows.sync_listbox(
            listbox, restoration_rows.names_from_text(state.restore_stages.get())
        )

        def _read_names() -> list[str]:
            return restoration_rows.names_from_text(state.restore_stages.get())

        def _write_names(names: list[str], select: int | None = None) -> None:
            state.restore_stages.set(restoration_rows.stage_names_text(names))
            restored = restoration_rows.names_from_text(state.restore_stages.get())
            restoration_rows.sync_listbox(listbox, restored)
            if select is not None and restored:
                index = max(0, min(select, len(restored) - 1))
                listbox.selection_clear(0, tk.END)
                listbox.selection_set(index)
                listbox.see(index)
                state.restore_mode.set(restored[index])

        def _sync_from_variable(*_args: object) -> None:
            restoration_rows.sync_listbox(
                listbox,
                restoration_rows.names_from_text(state.restore_stages.get()),
            )

        trace_id = state.restore_stages.trace_add("write", _sync_from_variable)

        def _cleanup(event: tk.Event[tk.Misc]) -> None:
            if event.widget is listbox:
                try:
                    state.restore_stages.trace_remove("write", trace_id)
                except tk.TclError:
                    pass

        listbox.bind("<Destroy>", _cleanup, add="+")

        def _add_stage() -> None:
            names = _read_names()
            names.append(parameters.normalize_mode(state.restore_mode.get()))
            _write_names(names, select=len(names) - 1)

        def _remove_stage() -> None:
            names = _read_names()
            if not names:
                return
            index = _selected_index(listbox, len(names))
            if 0 <= index < len(names):
                names.pop(index)
            _write_names(names, select=min(index, len(names) - 1))

        def _move_stage(delta: int) -> None:
            names = _read_names()
            if not names:
                return
            index = _selected_index(listbox, len(names))
            target = index + delta
            if not (0 <= index < len(names) and 0 <= target < len(names)):
                return
            names[index], names[target] = names[target], names[index]
            _write_names(names, select=target)

        def _on_select(_event: object) -> None:
            selection = listbox.curselection()
            if selection:
                state.restore_mode.set(str(listbox.get(int(selection[0]))))

        listbox.bind("<<ListboxSelect>>", _on_select)

        restoration_rows.button_row(
            body,
            (
                ("Add Stage", _add_stage),
                ("Remove", _remove_stage),
                ("Up", lambda: _move_stage(-1)),
                ("Down", lambda: _move_stage(1)),
            ),
        )

        tk.Label(
            body,
            text=parameters.STAGES_HINT,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        add_spec_choice_row(
            body,
            state,
            parameters.MODE,
            "restore_mode",
            label_width=26,
            combo_width=14,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.THRESHOLD,
            "restore_threshold",
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.MAX_RUN,
            "restore_max_run",
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.CRACKLE_RATIO,
            "restore_crackle_ratio",
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.CRACKLE_MAX_MS,
            "restore_crackle_max_ms",
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.WOW_DRIFT,
            "restore_wow_drift",
            label_width=26,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.DEREVERB_RT60,
            "restore_dereverb_rt60",
            label_width=26,
        )

        add_wrapping_caption(body, parameters.DIAGNOSE_CARD_NOTE, pady=(2, 4))
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Restoration (Declip)",
        toggle_var=state.module_toggles["restoration"],
        body_builder=_body,
    )
