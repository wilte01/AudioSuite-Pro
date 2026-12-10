"""test_ui_rows.py — the shared slider row builders.

The value above a slider is a box the user can type into (2026-12-10, phase 1
of PLAN_2026-12-10_user_experience.md): the suite made every number a slider in
3.3.0, so a fine value took many small drags.  A typed value must be clamped to
the slider's own span and snapped to its own step, and a slider over choice
indices must keep its read-only label - a typed index would name a choice the
tool never offers.

Changed in 3.3.1: the typed value box and its locks.
"""

from __future__ import annotations

import tkinter as tk

from audio_suite_shared import ui_rows


def _entry_of(scale: tk.Scale) -> tk.Entry:
    """Return the value box a slider block packs above its track."""
    block = scale.master.master
    for child in block.winfo_children():
        if isinstance(child, tk.Entry):
            return child
    raise AssertionError("no value box above the slider")


class TestTypedValueBox:
    """A slider's value can be typed as well as dragged."""

    def test_a_typed_value_is_written_to_the_slider_variable(
        self, parent: tk.Frame
    ) -> None:
        var = tk.DoubleVar(parent, value=40.0)
        text = tk.StringVar(parent, value="75")

        ui_rows._apply_typed_value(var, text, 0, 100, 1)

        assert var.get() == 75.0
        assert text.get() == "75"

    def test_a_typed_value_above_the_span_is_clamped(self, parent: tk.Frame) -> None:
        var = tk.DoubleVar(parent, value=40.0)
        text = tk.StringVar(parent, value="250")

        ui_rows._apply_typed_value(var, text, 0, 100, 1)

        assert var.get() == 100.0
        assert text.get() == "100"

    def test_a_typed_value_is_snapped_to_the_step(self, parent: tk.Frame) -> None:
        var = tk.DoubleVar(parent, value=4.0)
        text = tk.StringVar(parent, value="4.4")

        ui_rows._apply_typed_value(var, text, 1, 8, 0.5)

        assert var.get() == 4.5

    def test_an_integer_slider_keeps_an_integer(self, parent: tk.Frame) -> None:
        var = tk.IntVar(parent, value=4)
        text = tk.StringVar(parent, value="7")

        ui_rows._apply_typed_value(var, text, 1, 8, 1)

        assert var.get() == 7
        assert isinstance(var.get(), int)

    def test_text_that_is_not_a_number_leaves_the_value_alone(
        self, parent: tk.Frame
    ) -> None:
        var = tk.DoubleVar(parent, value=40.0)
        text = tk.StringVar(parent, value="loud")

        ui_rows._apply_typed_value(var, text, 0, 100, 1)

        assert var.get() == 40.0
        assert text.get() == "40"

    def test_the_box_follows_a_value_set_elsewhere(self, parent: tk.Frame) -> None:
        """A preset or a saved setting moves the box, not only a drag."""
        var = tk.DoubleVar(parent, value=40.0)
        scale = ui_rows.slider_block(parent, var, 0, 100, 1)

        var.set(60.0)

        assert _entry_of(scale).get() == "60"

    def test_a_choice_slider_keeps_a_read_only_label(self, parent: tk.Frame) -> None:
        """A slider over choice indices must not accept a typed index."""
        var = tk.StringVar(parent, value="Medium")
        scale = ui_rows.choice_slider_row(
            parent, "Size", var, ["Small", "Medium", "Large"]
        )

        block = scale.master.master
        assert not any(isinstance(child, tk.Entry) for child in block.winfo_children())
