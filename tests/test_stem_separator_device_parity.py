"""The Stem Separator card shows the window's device sentence and sends it.

Changed in 3.4.0: the card kept its own three device names and showed no status,
so a batch could pick a device and never see whether torch would use it.  Both
surfaces now read the shared ``DEVICE_CHOICES`` and the card shows the same
sentence the window's Setup tab shows.

Changed in 3.7.0: both surfaces hold the six stem switches, the two-stem
switch and the format, bit-depth and sample-rate lists, and the card's chosen
model, stems and output options parse back through the window's own argv
parser (WP-6).
Changed in 4.1.0: the card emits explicit ``--no-two-stem`` and ``--no-mix``
switches so a false card value overrides a saved true (W4-5).
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

from audio_suite_shared.gpu_utils import DEVICE_CHOICES, status_line
from master_driver.runner.arg_builder import _build_utility_tool_args
from master_driver.ui.cards import stem_separator_card
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
    STEM_NAMES,
)
from stem_separator.ui import setup_tab
from stem_separator.utils import cli_args as stem_cli


class _State:
    """The card's variables plus the two the builder reads for display flags."""

    def __init__(self, parent: tk.Misc) -> None:
        self.module_toggles = {
            "stem_separator": tk.BooleanVar(master=parent, value=True)
        }
        self.stem_separator_output_dir = tk.StringVar(master=parent, value="")
        self.stem_separator_model = tk.StringVar(master=parent, value=MODEL_CHOICES[0])
        # "cpu" resolves without importing torch, so this test stays fast.
        self.stem_separator_device = tk.StringVar(master=parent, value="cpu")
        self.stem_separator_device_status = tk.StringVar(master=parent, value="")
        self.stem_separator_mix = tk.BooleanVar(master=parent, value=False)
        for stem in SIX_STEM_NAMES:
            setattr(
                self,
                f"stem_separator_{stem}",
                tk.BooleanVar(master=parent, value=True),
            )
        self.stem_separator_two_stem = tk.BooleanVar(master=parent, value=False)
        self.stem_separator_format = tk.StringVar(master=parent, value="wav")
        self.stem_separator_bit_depth = tk.StringVar(master=parent, value="16")
        self.stem_separator_sample_rate = tk.StringVar(master=parent, value="model")
        self.stem_recursive = tk.BooleanVar(master=parent, value=False)
        self.util_clear_logs_var = tk.BooleanVar(master=parent, value=False)
        self.parallel_var = tk.BooleanVar(master=parent, value=False)


def _find(widget: tk.Misc, cls: type) -> list[tk.Misc]:
    """Return every descendant of *cls* under *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(_find(child, cls))
    return found


def _window_values(parent: tk.Frame) -> tuple[str, ...]:
    """Build the window's Setup tab and return its Device drop-down values."""
    frame = tk.Frame(parent)
    frame.pack()
    setup_tab.build(
        frame,
        folder_path=tk.StringVar(master=parent, value=""),
        output_dir=tk.StringVar(master=parent, value=""),
        model=tk.StringVar(master=parent, value=MODEL_CHOICES[0]),
        stem_vars={
            stem: tk.BooleanVar(master=parent, value=True) for stem in SIX_STEM_NAMES
        },
        two_stem=tk.BooleanVar(master=parent, value=False),
        output_format=tk.StringVar(master=parent, value="wav"),
        bit_depth=tk.StringVar(master=parent, value="16"),
        sample_rate=tk.StringVar(master=parent, value="model"),
        write_mix=tk.BooleanVar(master=parent, value=False),
        device=tk.StringVar(master=parent, value="cpu"),
        device_status=tk.StringVar(master=parent, value=""),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        on_browse=MagicMock(),
        on_browse_output=MagicMock(),
        on_refresh_device=MagicMock(),
        on_start=MagicMock(),
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
    )
    (device_combo,) = [
        widget
        for widget in _find(frame, ttk.Combobox)
        if list(widget.cget("values")) == list(DEVICE_CHOICES)
    ]
    return tuple(device_combo.cget("values"))


def test_the_card_offers_the_window_output_choices(parent: tk.Frame) -> None:
    """Both surfaces offer the tool's format, depth and rate lists."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    stem_separator_card.build(frame, state)

    card_lists = {
        tuple(str(value) for value in widget.cget("values"))
        for widget in _find(frame, ttk.Combobox)
    }
    window_lists = _window_choice_lists(parent)
    for choices in (OUTPUT_FORMATS, BIT_DEPTH_CHOICES, SAMPLE_RATE_CHOICES):
        assert choices in card_lists
        assert choices in window_lists
    assert tuple(MODEL_CHOICES) in card_lists
    assert tuple(MODEL_CHOICES) in window_lists


def _window_choice_lists(parent: tk.Frame) -> set[tuple[str, ...]]:
    """Build the window's Setup tab and return every drop-down's values."""
    frame = tk.Frame(parent)
    frame.pack()
    setup_tab.build(
        frame,
        folder_path=tk.StringVar(master=parent, value=""),
        output_dir=tk.StringVar(master=parent, value=""),
        model=tk.StringVar(master=parent, value=MODEL_CHOICES[0]),
        stem_vars={
            stem: tk.BooleanVar(master=parent, value=True) for stem in SIX_STEM_NAMES
        },
        two_stem=tk.BooleanVar(master=parent, value=False),
        output_format=tk.StringVar(master=parent, value="wav"),
        bit_depth=tk.StringVar(master=parent, value="16"),
        sample_rate=tk.StringVar(master=parent, value="model"),
        write_mix=tk.BooleanVar(master=parent, value=False),
        device=tk.StringVar(master=parent, value="cpu"),
        device_status=tk.StringVar(master=parent, value=""),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        on_browse=MagicMock(),
        on_browse_output=MagicMock(),
        on_refresh_device=MagicMock(),
        on_start=MagicMock(),
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
    )
    return {
        tuple(str(value) for value in widget.cget("values"))
        for widget in _find(frame, ttk.Combobox)
    }


def test_six_stem_model_options_reach_the_window_parser(
    parent: tk.Frame, tmp_path, monkeypatch
) -> None:
    """The card's model, stems and output choices round-trip through argv."""
    state = _State(parent)
    state.stem_separator_output_dir.set(str(tmp_path))
    state.stem_separator_model.set("htdemucs_6s")
    state.stem_separator_format.set("flac")
    state.stem_separator_bit_depth.set("24")
    state.stem_separator_sample_rate.set("source")

    argv = _build_utility_tool_args(
        "stem_separator", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    parsed = stem_cli.parse()
    assert parsed.model == "htdemucs_6s"
    assert parsed.stems == SIX_STEM_NAMES
    assert parsed.output_format == "flac"
    assert parsed.bit_depth == "24"
    assert parsed.sample_rate == "source"
    assert parsed.two_stem is False


def test_four_stem_model_ignores_guitar_and_piano(
    parent: tk.Frame, tmp_path, monkeypatch
) -> None:
    state = _State(parent)
    state.stem_separator_output_dir.set(str(tmp_path))
    state.stem_separator_model.set("htdemucs_ft")

    argv = _build_utility_tool_args(
        "stem_separator", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    parsed = stem_cli.parse()
    assert parsed.stems == STEM_NAMES


def test_two_stem_mode_reaches_the_window_parser(
    parent: tk.Frame, tmp_path, monkeypatch
) -> None:
    state = _State(parent)
    state.stem_separator_output_dir.set(str(tmp_path))
    state.stem_separator_two_stem.set(True)

    argv = _build_utility_tool_args(
        "stem_separator", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    assert "--two-stem" in argv
    assert "--no-two-stem" not in argv
    assert "--stems" not in argv
    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    parsed = stem_cli.parse()
    assert parsed.two_stem is True
    assert parsed.stems is None


def test_false_switches_are_explicit_negatives_on_the_command_line(
    parent: tk.Frame, tmp_path, monkeypatch
) -> None:
    """The card's off values must override saved on values."""
    state = _State(parent)
    state.stem_separator_output_dir.set(str(tmp_path))
    state.stem_separator_two_stem.set(False)
    state.stem_separator_mix.set(False)

    argv = _build_utility_tool_args(
        "stem_separator", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    assert "--no-two-stem" in argv
    assert "--no-mix" in argv
    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    parsed = stem_cli.parse()
    assert parsed.two_stem is False and parsed.two_stem_given is True
    assert parsed.mix is False and parsed.mix_given is True


def test_the_card_offers_the_window_device_choices(parent: tk.Frame) -> None:
    """Both surfaces offer the shared list, and the card shows the sentence."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    stem_separator_card.build(frame, state)

    (device_combo,) = [
        widget
        for widget in _find(frame, ttk.Combobox)
        if list(widget.cget("values")) == list(DEVICE_CHOICES)
    ]
    assert _window_values(parent) == tuple(device_combo.cget("values"))

    (status,) = [
        widget
        for widget in _find(frame, tk.Label)
        if str(widget.cget("textvariable")) == str(state.stem_separator_device_status)
    ]
    assert status.cget("text") == status_line("cpu")

    state.stem_separator_device.set("cuda")
    assert status.cget("text") == status_line("cuda")


def test_the_chosen_device_reaches_the_run(
    parent: tk.Frame, tmp_path, monkeypatch
) -> None:
    """The card's device travels as ``--device`` and the tool reads it back."""
    state = _State(parent)
    state.stem_separator_output_dir.set(str(tmp_path))
    state.stem_separator_device.set("cuda")

    argv = _build_utility_tool_args(
        "stem_separator", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    # The tool's parser reads ``sys.argv``, as the launched window does.
    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    parsed = stem_cli.parse()
    assert parsed.device == "cuda"
