"""Locks for ``ui/setup_tab.py``: the panel exposes the controls the window drives.

Changed in 3.0.0: new locks for the editor's parameter panel (F-M2 order #5).
"""

from __future__ import annotations

import tkinter as tk

from spectral_repair.ui.setup_tab import (
    EDITOR_METHODS,
    EDITOR_OPERATIONS,
    build_controls,
)


def _panel(parent) -> object:
    """Build the panel with a fresh set of variables."""
    return build_controls(
        parent,
        path_var=tk.StringVar(value=""),
        op_var=tk.StringVar(value=EDITOR_OPERATIONS[0]),
        band_var=tk.StringVar(value="50-60"),
        start_var=tk.StringVar(value="0"),
        end_var=tk.StringVar(value="0"),
        db_var=tk.StringVar(value="-12"),
        method_var=tk.StringVar(value=EDITOR_METHODS[0]),
        n_fft_var=tk.StringVar(value="2048"),
        on_open=lambda: None,
        on_apply=lambda: None,
        on_save=lambda: None,
        on_undo=lambda: None,
        on_redo=lambda: None,
        on_toggle=lambda: None,
        on_zoom=lambda: None,
    )


class TestPanel:
    def test_the_operation_choices_are_the_ones_the_window_edits(self, parent) -> None:
        controls = _panel(parent)

        assert tuple(controls.op_combo["values"]) == EDITOR_OPERATIONS
        assert tuple(controls.method_combo["values"]) == EDITOR_METHODS

    def test_save_starts_disabled_and_so_does_history(self, parent) -> None:
        controls = _panel(parent)

        assert controls.save_button["state"] == "disabled"
        assert controls.undo_button["state"] == "disabled"
        assert controls.redo_button["state"] == "disabled"

    def test_the_actions_are_labelled_for_a_user(self, parent) -> None:
        controls = _panel(parent)

        assert controls.apply_button["text"] == "Apply"
        assert controls.save_button["text"] == "Save"
        assert controls.toggle_button["text"] == "Before"
