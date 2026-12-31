"""Tests for the Stem Separator rows shared by the window and card.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from typing import Any

import pytest

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.gpu_utils import status_line
from stem_separator.core import parameters
from stem_separator.core.models import SIX_STEM_NAMES
from stem_separator.ui import rows
from stem_separator.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _labels(widget: tk.Misc) -> list[str]:
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                found.append(text)
        found.extend(_labels(child))
    return found


def _comboboxes(widget: tk.Misc) -> list[ttk.Combobox]:
    found: list[ttk.Combobox] = []
    for child in widget.winfo_children():
        if isinstance(child, ttk.Combobox):
            found.append(child)
        found.extend(_comboboxes(child))
    return found


def test_output_row_uses_the_canonical_label_and_browse_callback(
    parent: tk.Frame,
) -> None:
    var = tk.StringVar(master=parent, value="")
    clicked: list[bool] = []
    rows.output_row(parent, var, lambda: clicked.append(True))
    assert "Stem output folder:" in _labels(parent)
    button = next(
        child
        for child in parent.winfo_children()[0].winfo_children()
        if isinstance(child, tk.Button)
    )
    assert str(button.cget("text")) == "Browse"
    button.invoke()
    assert clicked == [True]


def test_choice_rows_use_the_shared_spec_labels_and_choices(
    parent: tk.Frame,
) -> None:
    variables = {
        parameters.FORMAT.key: tk.StringVar(master=parent, value="wav"),
        parameters.BIT_DEPTH.key: tk.StringVar(master=parent, value="16"),
        parameters.SAMPLE_RATE.key: tk.StringVar(master=parent, value="model"),
        parameters.MODEL.key: tk.StringVar(master=parent, value="htdemucs"),
    }
    for spec in (
        parameters.FORMAT,
        parameters.BIT_DEPTH,
        parameters.SAMPLE_RATE,
        parameters.MODEL,
    ):
        rows.choice_row(parent, spec, variables[spec.key])
    labels = _labels(parent)
    for spec in (
        parameters.FORMAT,
        parameters.BIT_DEPTH,
        parameters.SAMPLE_RATE,
        parameters.MODEL,
    ):
        assert spec.label in labels
    offered = [tuple(combo.cget("values")) for combo in _comboboxes(parent)]
    assert offered == [
        parameters.FORMAT.display_values(),
        parameters.BIT_DEPTH.display_values(),
        parameters.SAMPLE_RATE.display_values(),
        parameters.MODEL.display_values(),
    ]


def test_device_row_shows_the_status_and_refreshes_on_change(
    parent: tk.Frame,
) -> None:
    device = tk.StringVar(master=parent, value="cpu")
    status = tk.StringVar(master=parent, value="")
    refreshed: list[bool] = []
    rows.device_row(parent, device, status, lambda: refreshed.append(True))
    assert "Device:" in _labels(parent)
    assert status.get() == status_line("cpu")
    device.set("cuda")
    assert status.get() == status_line("cuda")
    button = next(
        widget
        for widget in parent.winfo_children()[0].winfo_children()
        if isinstance(widget, tk.Button)
    )
    assert str(button.cget("text")) == "Re-check"
    button.invoke()
    assert refreshed == [True]


def test_required_hint_lists_six_stems_and_tracks_the_requirement(
    parent: tk.Frame,
) -> None:
    output_dir = tk.StringVar(master=parent, value="")
    model = tk.StringVar(master=parent, value="htdemucs")
    two_stem = tk.BooleanVar(master=parent, value=False)
    stem_vars = {
        stem: tk.BooleanVar(master=parent, value=True) for stem in SIX_STEM_NAMES
    }
    label = rows.required_caption(
        parent,
        output_dir=output_dir,
        model=model,
        two_stem=two_stem,
        stem_vars=stem_vars,
    )
    assert str(label.cget("text")) == parameters.REQUIRED_HINT

    output_dir.set("D:/stems")
    assert str(label.cget("text")) == ""
    for var in stem_vars.values():
        var.set(False)
    assert str(label.cget("text")) == parameters.REQUIRED_HINT
    stem_vars["piano"].set(True)
    assert str(label.cget("text")) == parameters.REQUIRED_HINT
    model.set("htdemucs_6s")
    assert str(label.cget("text")) == ""
    model.set("htdemucs")
    assert str(label.cget("text")) == parameters.REQUIRED_HINT
    two_stem.set(True)
    assert str(label.cget("text")) == ""
    output_dir.set("")
    assert str(label.cget("text")) == parameters.REQUIRED_HINT


def test_stem_grid_is_three_columns_by_two_rows_and_follows_the_model(
    parent: tk.Frame,
) -> None:
    model = tk.StringVar(master=parent, value="htdemucs")
    two_stem = tk.BooleanVar(master=parent, value=False)
    stem_vars = {
        stem: tk.BooleanVar(master=parent, value=True) for stem in SIX_STEM_NAMES
    }
    buttons = rows.stem_switch_grid(parent, stem_vars, model, two_stem)
    positions = {
        stem: (
            int(button.grid_info()["row"]),
            int(button.grid_info()["column"]),
        )
        for stem, button in buttons.items()
    }
    assert positions == {
        "vocals": (0, 0),
        "drums": (0, 1),
        "bass": (0, 2),
        "other": (1, 0),
        "guitar": (1, 1),
        "piano": (1, 2),
    }
    assert buttons["guitar"].cget("state") == "disabled"
    assert buttons["piano"].cget("state") == "disabled"
    assert buttons["vocals"].cget("state") == "normal"
    model.set("htdemucs_6s")
    assert buttons["guitar"].cget("state") == "normal"
    two_stem.set(True)
    assert all(button.cget("state") == "disabled" for button in buttons.values())


def test_window_and_card_preference_traces_save_once(parent: tk.Frame) -> None:
    window = SimpleNamespace(
        recursive=tk.BooleanVar(master=parent, value=DEFAULT_RECURSIVE_SCAN),
        output_dir=tk.StringVar(master=parent, value=""),
        output_format=tk.StringVar(master=parent, value="wav"),
        bit_depth=tk.StringVar(master=parent, value="16"),
        sample_rate=tk.StringVar(master=parent, value="model"),
        model=tk.StringVar(master=parent, value="htdemucs"),
        device=tk.StringVar(master=parent, value="auto"),
        two_stem=tk.BooleanVar(master=parent, value=False),
        vocals_var=tk.BooleanVar(master=parent, value=True),
        drums_var=tk.BooleanVar(master=parent, value=True),
        bass_var=tk.BooleanVar(master=parent, value=True),
        other_var=tk.BooleanVar(master=parent, value=True),
        guitar_var=tk.BooleanVar(master=parent, value=True),
        piano_var=tk.BooleanVar(master=parent, value=True),
        write_mix=tk.BooleanVar(master=parent, value=False),
    )
    rows.trace_window_preferences(window)
    traces = len(window.output_dir.trace_info())
    rows.trace_window_preferences(window)
    assert len(window.output_dir.trace_info()) == traces

    window.output_dir.set("D:/window")
    window.model.set("htdemucs_6s")
    window.guitar_var.set(False)
    window.two_stem.set(True)
    window.write_mix.set(True)
    window.recursive.set(True)

    assert prefs.load_output_dir() == "D:/window"
    assert prefs.load_model() == "htdemucs_6s"
    assert prefs.load_guitar() is False
    assert prefs.load_two_stem() is True
    assert prefs.load_mix() is True
    assert prefs.load_recursive() is True

    card = SimpleNamespace(
        stem_recursive=tk.BooleanVar(master=parent, value=DEFAULT_RECURSIVE_SCAN),
        stem_separator_output_dir=tk.StringVar(master=parent, value=""),
        stem_separator_format=tk.StringVar(master=parent, value="wav"),
        stem_separator_bit_depth=tk.StringVar(master=parent, value="16"),
        stem_separator_sample_rate=tk.StringVar(master=parent, value="model"),
        stem_separator_model=tk.StringVar(master=parent, value="htdemucs"),
        stem_separator_device=tk.StringVar(master=parent, value="auto"),
        stem_separator_two_stem=tk.BooleanVar(master=parent, value=False),
        stem_separator_vocals=tk.BooleanVar(master=parent, value=True),
        stem_separator_drums=tk.BooleanVar(master=parent, value=True),
        stem_separator_bass=tk.BooleanVar(master=parent, value=True),
        stem_separator_other=tk.BooleanVar(master=parent, value=True),
        stem_separator_guitar=tk.BooleanVar(master=parent, value=True),
        stem_separator_piano=tk.BooleanVar(master=parent, value=True),
        stem_separator_mix=tk.BooleanVar(master=parent, value=False),
    )
    rows.trace_card_preferences(card)
    traces = len(card.stem_separator_output_dir.trace_info())
    rows.trace_card_preferences(card)
    assert len(card.stem_separator_output_dir.trace_info()) == traces

    card.stem_separator_output_dir.set("D:/card")
    card.stem_separator_format.set("flac")
    card.stem_separator_piano.set(False)
    card.stem_separator_mix.set(True)

    assert prefs.load_output_dir() == "D:/card"
    assert prefs.load_format() == "flac"
    assert prefs.load_piano() is False
    assert prefs.load_mix() is True
