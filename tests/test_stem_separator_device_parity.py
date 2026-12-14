"""The Stem Separator card shows the window's device sentence and sends it.

Changed in 3.4.0: the card kept its own three device names and showed no status,
so a batch could pick a device and never see whether torch would use it.  Both
surfaces now read the shared ``DEVICE_CHOICES`` and the card shows the same
sentence the window's Setup tab shows.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

from audio_suite_shared.gpu_utils import DEVICE_CHOICES, status_line
from master_driver.runner.arg_builder import _build_utility_tool_args
from master_driver.ui.cards import stem_separator_card
from stem_separator.core.models import MODEL_CHOICES, STEM_NAMES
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
        for stem in STEM_NAMES:
            setattr(
                self,
                f"stem_separator_{stem}",
                tk.BooleanVar(master=parent, value=True),
            )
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
            stem: tk.BooleanVar(master=parent, value=True) for stem in STEM_NAMES
        },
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
