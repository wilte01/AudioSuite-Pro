"""tests/test_rows.py — W4-12 shared Pitch / Time rows and traces.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-12).
"""

from __future__ import annotations

import tkinter as tk
from types import SimpleNamespace

from pitch_time.core import parameters
from pitch_time.ui import rows
from pitch_time.utils import config as prefs


def _descendants(widget: tk.Misc) -> list[tk.Misc]:
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found


def test_mode_row_builds_the_shared_choices_and_label(root: tk.Tk) -> None:
    frame = tk.Frame(root)
    var = tk.StringVar(master=frame, value="tempo")
    try:
        row = rows.mode_row(frame, var)
        radios = [
            child for child in row.winfo_children() if isinstance(child, tk.Radiobutton)
        ]
        labels = [
            child for child in row.winfo_children() if isinstance(child, tk.Label)
        ]

        assert [str(radio.cget("text")) for radio in radios] == ["Tempo", "Pitch"]
        assert [str(radio.cget("value")) for radio in radios] == ["tempo", "pitch"]
        assert str(labels[0].cget("text")) == parameters.MODE.label
        assert int(labels[0].cget("width")) == rows.LABEL_WIDTH

        var.set("pitch")
        assert var.get() == "pitch"
    finally:
        frame.destroy()


def test_slider_rows_use_the_shared_specs(root: tk.Tk) -> None:
    frame = tk.Frame(root)
    variables = {
        "rate": tk.StringVar(master=frame, value="1"),
        "semitones": tk.StringVar(master=frame, value="0"),
    }
    try:
        scales = rows.slider_rows(frame, variables)

        assert list(scales) == ["rate", "semitones"]
        rate = scales["rate"]
        semitones = scales["semitones"]
        assert float(rate.cget("from")) == parameters.RATE.minimum
        assert float(rate.cget("to")) == parameters.RATE.maximum
        assert float(rate.cget("resolution")) == parameters.RATE.step
        assert float(semitones.cget("from")) == parameters.SEMITONES.minimum
        assert float(semitones.cget("to")) == parameters.SEMITONES.maximum
        assert float(semitones.cget("resolution")) == parameters.SEMITONES.step
        labels = [
            widget for widget in _descendants(frame) if isinstance(widget, tk.Label)
        ]
        captions = {str(label.cget("text")): label for label in labels}
        assert parameters.RATE.label in captions
        assert parameters.SEMITONES.label in captions
        assert int(captions[parameters.RATE.label].cget("width")) == rows.LABEL_WIDTH
        assert (
            int(captions[parameters.SEMITONES.label].cget("width")) == rows.LABEL_WIDTH
        )
        assert variables["rate"].get() == "1"
        assert variables["semitones"].get() == "0"
    finally:
        frame.destroy()


def test_the_window_tracer_saves_user_edits(root: tk.Tk) -> None:
    frame = tk.Frame(root)
    state = SimpleNamespace(
        transform_mode=tk.StringVar(master=frame, value="tempo"),
        rate_var=tk.StringVar(master=frame, value="1"),
        semitones_var=tk.StringVar(master=frame, value="0"),
    )
    try:
        rows.trace_window_preferences(state)
        rows.trace_window_preferences(state)
        state.transform_mode.set("pitch")
        state.rate_var.set("1.25")
        state.semitones_var.set("-2")
    finally:
        frame.destroy()

    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.25"
    assert prefs.load_semitones() == "-2"
    assert getattr(state, "_pitch_time_preferences_traced", False) is True


def test_the_card_tracer_saves_user_edits(root: tk.Tk) -> None:
    frame = tk.Frame(root)
    state = SimpleNamespace(
        pitch_time_mode=tk.StringVar(master=frame, value="tempo"),
        pitch_time_rate=tk.StringVar(master=frame, value="1"),
        pitch_time_semitones=tk.StringVar(master=frame, value="0"),
    )
    try:
        rows.trace_card_preferences(state)
        rows.trace_card_preferences(state)
        state.pitch_time_mode.set("pitch")
        state.pitch_time_rate.set("1.5")
        state.pitch_time_semitones.set("-3")
    finally:
        frame.destroy()

    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.5"
    assert prefs.load_semitones() == "-3"
    assert getattr(state, "_pitch_time_preferences_traced", False) is True
