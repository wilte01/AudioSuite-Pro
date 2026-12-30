"""test_ui_rows.py — the shared slider row builders.

The value above a slider is a box the user can type into (2026-12-10, phase 1
of PLAN_2026-12-10_user_experience.md): the suite made every number a slider in
3.3.0, so a fine value took many small drags.  A typed value must be clamped to
the slider's own span and snapped to its own step, and a slider over choice
indices must keep its read-only label - a typed index would name a choice the
tool never offers.

Changed in 3.3.1: the typed value box and its locks.
Changed in 4.1.0: adds the spec-driven choice slider row (W2-4).
"""

from __future__ import annotations

import tkinter as tk

import pytest

from audio_suite_shared import styles, ui_rows
from audio_suite_shared.parameter_spec import Choice, ParameterSpec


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

    def test_a_fractional_step_does_not_store_float_noise(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(parent, value="0.5")
        text = tk.StringVar(parent, value="0.7")

        ui_rows._apply_typed_value(var, text, 0, 1, 0.05)

        assert var.get() == "0.7"
        assert text.get() == "0.7"

    def test_a_fractional_typed_value_rounds_to_the_nearest_step(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(parent, value="0.5")
        text = tk.StringVar(parent, value="0.73")

        ui_rows._apply_typed_value(var, text, 0, 1, 0.05)

        assert var.get() == "0.75"
        assert text.get() == "0.75"

    def test_an_integer_slider_keeps_an_integer(self, parent: tk.Frame) -> None:
        var = tk.IntVar(parent, value=4)
        text = tk.StringVar(parent, value="7")

        ui_rows._apply_typed_value(var, text, 1, 8, 1)

        assert var.get() == 7
        assert isinstance(var.get(), int)

    def test_a_typed_whole_value_on_a_string_variable_stays_integer_text(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(parent, value="120")
        text = tk.StringVar(parent, value="180")

        ui_rows._apply_typed_value(var, text, 1, 600, 1)

        assert var.get() == "180"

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


def _resolution_spec() -> ParameterSpec:
    """Return a choice slider shaped like the Album Art Normalizer's."""
    return ParameterSpec(
        key="resolution",
        label="Embedded Image Resolution:",
        kind="choice_slider",
        default="800",
        choices=(
            Choice(label="600×600", stored="600"),
            Choice(label="800×800", stored="800"),
            Choice(label="1000×1000", stored="1000"),
        ),
        saved_key="demo_size",
    )


def _label_texts(widget: tk.Misc) -> list[str]:
    """Return every label text under *widget*."""
    texts: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            texts.append(str(child.cget("text")))
        texts.extend(_label_texts(child))
    return texts


def _shown_choice_text(parent: tk.Frame, scale: tk.Scale) -> str:
    """Return the text printed above a choice slider's track."""
    label = scale.master.master.winfo_children()[0]
    assert isinstance(label, tk.Label)
    return str(parent.getvar(str(label.cget("textvariable"))))


class TestSpecChoiceSliderRow:
    """Changed in 4.1.0: a choice slider shows labels and writes stored ids."""

    def test_a_drag_writes_the_stored_id_and_shows_the_label(
        self, parent: tk.Frame
    ) -> None:
        stored = tk.StringVar(parent, value="800")
        scale = ui_rows.spec_choice_slider_row(parent, _resolution_spec(), stored)

        assert getattr(scale, "_bound_stored_variable", None) is stored
        assert stored.get() == "800"
        assert _shown_choice_text(parent, scale) == "800×800"

        parent.tk.call(scale.cget("command"), "2")
        assert stored.get() == "1000"
        assert _shown_choice_text(parent, scale) == "1000×1000"

        parent.tk.call(scale.cget("command"), "0")
        assert stored.get() == "600"
        assert _shown_choice_text(parent, scale) == "600×600"

    def test_a_stored_id_written_elsewhere_moves_the_label(
        self, parent: tk.Frame
    ) -> None:
        stored = tk.StringVar(parent, value="800")
        scale = ui_rows.spec_choice_slider_row(parent, _resolution_spec(), stored)

        stored.set("600")

        assert _shown_choice_text(parent, scale) == "600×600"
        assert int(float(scale.get())) == 0

    def test_an_unknown_stored_id_falls_back_to_the_default_stop(
        self, parent: tk.Frame
    ) -> None:
        stored = tk.StringVar(parent, value="999")
        scale = ui_rows.spec_choice_slider_row(parent, _resolution_spec(), stored)

        assert stored.get() == "800"
        assert _shown_choice_text(parent, scale) == "800×800"

    def test_the_label_and_range_caption_match_the_window(
        self, parent: tk.Frame
    ) -> None:
        stored = tk.StringVar(parent, value="800")
        scale = ui_rows.spec_choice_slider_row(
            parent, _resolution_spec(), stored, range_text="600 to 1000 px"
        )

        texts = _label_texts(parent)
        assert "Embedded Image Resolution:" in texts
        assert "600 to 1000 px" in texts
        assert _shown_choice_text(parent, scale) == "800×800"

    def test_a_spec_without_choices_is_refused(self, parent: tk.Frame) -> None:
        spec = ParameterSpec(
            key="level",
            label="Level:",
            kind="slider",
            default=0.0,
            minimum=0.0,
            maximum=1.0,
            saved_key="demo_level",
        )
        with pytest.raises(ValueError, match="choices"):
            ui_rows.spec_choice_slider_row(
                parent, spec, tk.StringVar(parent, value="0")
            )


class TestSharedRowHelpers:
    """Changed in 4.1.0: Phase 4 review helpers lock their real behaviour."""

    def test_caption_label_uses_shared_caption_style(self, parent: tk.Frame) -> None:
        label = ui_rows.caption_label(parent, "Time (s):", width=12, fg=styles.FG_SUB)

        assert str(label.cget("text")) == "Time (s):"
        assert int(label.cget("width")) == 12
        assert str(label.cget("fg")) == styles.FG_SUB
        assert str(label.cget("anchor")) == "w"
        assert str(label.pack_info()["side"]) == "left"

    def test_bound_text_box_syncs_and_detaches_on_destroy(self) -> None:
        top = tk.Toplevel()
        errors: list[tuple[object, ...]] = []
        top.report_callback_exception = lambda *exc: errors.append(exc)
        try:
            frame = tk.Frame(top)
            frame.pack()
            var = tk.StringVar(master=top, value="first")
            box = tk.Text(frame)
            box.pack()
            ui_rows.bind_text_and_variable(box, var)
            assert box.get("1.0", "end-1c") == "first"
            var.set("second")
            assert box.get("1.0", "end-1c") == "second"
            box.delete("1.0", tk.END)
            box.insert("1.0", "typed")
            box.edit_modified(True)
            box.event_generate("<<Modified>>")
            assert var.get() == "typed"
            frame.destroy()
            var.set("after")
            top.update()
            assert errors == []
        finally:
            top.destroy()

    def test_preference_tracer_saves_once_per_owner(self, parent: tk.Frame) -> None:
        class _Owner:
            value: tk.StringVar

        owner = _Owner()
        owner.value = tk.StringVar(parent, value="old")
        saved: list[object] = []
        tracer = ui_rows.preference_tracer(
            {"value": "value"}, {"value": saved.append}, flag="_traced"
        )

        tracer(owner)
        tracer(owner)
        owner.value.set("new")

        assert saved == ["new"]
