"""One similarity range for the Duplicate Finder's window and card.

Changed in 3.4.0: the window's slider offered 0.02-0.40 while the Master Driver
card's offered 0.01-1.00. Both now read ``THRESHOLD_MIN``/``THRESHOLD_MAX`` from
``duplicate_finder.core.models``, and this test builds both controls so a future
edit to either surface fails here instead of shipping two ranges.
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

from duplicate_finder.core.disposition import DEFAULT_DISPOSITION
from duplicate_finder.core.models import (
    DEFAULT_EXACT_MODE,
    DEFAULT_THRESHOLD,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
)
from duplicate_finder.ui import setup_tab
from master_driver.ui.cards import duplicate_finder_card


def _scales(widget: tk.Misc) -> list[tk.Scale]:
    """Return every slider below *widget*."""
    found = [widget] if isinstance(widget, tk.Scale) else []
    for child in widget.winfo_children():
        found.extend(_scales(child))
    return found


def _bounds(scale: tk.Scale) -> tuple[float, float]:
    """Return the slider's lowest and highest selectable value."""
    return float(scale.cget("from")), float(scale.cget("to"))


def test_the_window_and_the_card_offer_one_similarity_range(
    parent: tk.Frame,
) -> None:
    """Both surfaces read the one declared band, and they agree."""
    window_frame = tk.Frame(parent)
    window_frame.pack()
    setup_tab.build(
        window_frame,
        folder_path=tk.StringVar(master=parent),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        threshold=tk.DoubleVar(master=parent, value=DEFAULT_THRESHOLD),
        quarantine_dir=tk.StringVar(master=parent),
        disposition=tk.StringVar(master=parent, value=DEFAULT_DISPOSITION),
        exact_mode=tk.StringVar(master=parent, value=DEFAULT_EXACT_MODE),
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        on_browse=MagicMock(),
        on_browse_quarantine=MagicMock(),
        on_disposition_changed=MagicMock(),
        on_start=MagicMock(),
    )

    card_frame = tk.Frame(parent)
    card_frame.pack()
    state = MagicMock()
    state.module_toggles = {
        "duplicate_finder": tk.BooleanVar(master=parent, value=False)
    }
    state.duplicate_threshold = tk.StringVar(
        master=parent, value=f"{DEFAULT_THRESHOLD:.2f}"
    )
    state.duplicate_disposition = tk.StringVar(master=parent, value=DEFAULT_DISPOSITION)
    state.duplicate_exact_mode = tk.StringVar(master=parent, value=DEFAULT_EXACT_MODE)
    state.duplicate_quarantine_dir = tk.StringVar(master=parent, value="")
    duplicate_finder_card.build(card_frame, state)

    (window_slider,) = _scales(window_frame)
    (card_slider,) = _scales(card_frame)

    assert _bounds(window_slider) == (THRESHOLD_MIN, THRESHOLD_MAX)
    assert _bounds(card_slider) == _bounds(window_slider)
