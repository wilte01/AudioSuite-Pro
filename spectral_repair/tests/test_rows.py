"""Tests for spectral_repair.ui.rows shared control rows.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-2).
Locks the shared ``Time (s):`` row: one caption, inline start and end fields
and the ``0 = to end`` rule beside them.
"""

from __future__ import annotations

import tkinter as tk

from spectral_repair.core import parameters
from spectral_repair.ui import rows


def _labels(widget: tk.Misc) -> list[str]:
    """Return every Label text under *widget* in creation order."""
    found: list[str] = []

    def _walk(node: tk.Misc) -> None:
        for child in node.winfo_children():
            if isinstance(child, tk.Label):
                found.append(str(child.cget("text")))
            _walk(child)

    _walk(widget)
    return found


class TestTimeRangeRow:
    def test_it_packs_one_row_with_both_fields_and_the_rule(self, parent) -> None:
        start_var = tk.StringVar(master=parent, value="0")
        end_var = tk.StringVar(master=parent, value="0")

        start_entry, end_entry = rows.time_range_row(parent, start_var, end_var)

        frame = start_entry.master
        assert end_entry.master is frame
        assert _labels(frame) == [
            parameters.TIME_START.label,
            "start",
            "end",
            parameters.TIME_RANGE_HINT,
        ]

    def test_the_fields_follow_their_variables(self, parent) -> None:
        start_var = tk.StringVar(master=parent, value="0")
        end_var = tk.StringVar(master=parent, value="0")
        start_entry, end_entry = rows.time_range_row(parent, start_var, end_var)

        assert start_entry.get() == "0"
        assert end_entry.get() == "0"
        start_var.set("1.25")
        end_var.set("2.5")
        assert start_entry.get() == "1.25"
        assert end_entry.get() == "2.5"
