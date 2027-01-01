"""tests/test_rows.py — W4-10 shared Artwork Extractor control rows.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-10).
"""

from __future__ import annotations

import inspect
import tkinter as tk
from types import SimpleNamespace

from artwork_extractor.core import parameters
from artwork_extractor.ui import rows
from artwork_extractor.utils import config as prefs
from audio_suite_shared.ui_rows import spec_text_row


def test_the_caption_column_uses_the_shared_text_label_width() -> None:
    default_width = inspect.signature(spec_text_row).parameters["label_width"].default
    text_labels = [
        spec.label for spec in parameters.PARAMETERS if spec.kind != "switch"
    ]
    assert max(len(label) for label in text_labels) <= default_width


def test_include_subfolders_row_shows_the_canonical_switch(parent: tk.Frame) -> None:
    frame = tk.Frame(parent)
    var = tk.BooleanVar(master=parent, value=False)

    switch = rows.include_subfolders_row(frame, var)

    assert isinstance(switch, tk.Checkbutton)
    assert str(switch.cget("text")) == "Include subfolders"
    assert frame.winfo_children()[0] is switch
    switch.invoke()
    assert var.get() is True


def test_sidecar_name_row_uses_the_shared_label_and_caption_width(
    parent: tk.Frame,
) -> None:
    frame = tk.Frame(parent)
    var = tk.StringVar(master=parent, value="cover")

    entry = rows.sidecar_name_row(frame, var)

    assert isinstance(entry, tk.Entry)
    assert entry.get() == "cover"
    var.set("folder")
    assert entry.get() == "folder"
    label = entry.master.winfo_children()[0]  # type: ignore[union-attr]
    assert isinstance(label, tk.Label)
    assert str(label.cget("text")) == "Sidecar name:"
    default_width = inspect.signature(spec_text_row).parameters["label_width"].default
    assert int(label.cget("width")) == default_width


def test_force_row_shows_the_canonical_switch(parent: tk.Frame) -> None:
    frame = tk.Frame(parent)
    var = tk.BooleanVar(master=parent, value=False)

    switch = rows.force_row(frame, var)

    assert isinstance(switch, tk.Checkbutton)
    assert str(switch.cget("text")) == "Replace an existing sidecar"
    switch.invoke()
    assert var.get() is True


def test_the_window_tracer_saves_user_edits(parent: tk.Frame) -> None:
    state = SimpleNamespace(
        recursive_var=tk.BooleanVar(master=parent, value=False),
        sidecar_name=tk.StringVar(master=parent, value="cover"),
        force_var=tk.BooleanVar(master=parent, value=False),
    )

    rows.trace_window_preferences(state)
    rows.trace_window_preferences(state)
    state.recursive_var.set(True)
    state.sidecar_name.set("art")
    state.force_var.set(True)
    state.sidecar_name.set("../escape")

    assert prefs.load_recursive() is True
    assert prefs.load_sidecar_name() == "art"
    assert prefs.load_force() is True
    assert getattr(state, "_artwork_preferences_traced", False) is True


def test_the_card_tracer_saves_user_edits(parent: tk.Frame) -> None:
    state = SimpleNamespace(
        artwork_recursive=tk.BooleanVar(master=parent, value=False),
        artwork_sidecar_name=tk.StringVar(master=parent, value="cover"),
        artwork_force=tk.BooleanVar(master=parent, value=False),
    )

    rows.trace_card_preferences(state)
    rows.trace_card_preferences(state)
    state.artwork_recursive.set(True)
    state.artwork_sidecar_name.set("art")
    state.artwork_force.set(True)
    state.artwork_sidecar_name.set("../escape")

    assert prefs.load_recursive() is True
    assert prefs.load_sidecar_name() == "art"
    assert prefs.load_force() is True
    assert getattr(state, "_artwork_preferences_traced", False) is True
