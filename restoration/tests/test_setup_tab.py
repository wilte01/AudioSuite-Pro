"""Tests for restoration.ui.setup_tab — the scrolling Setup tab (3.3.0).

Changed in 3.3.0: the four mode groups, their sliders and their explanations
needed 1331 pixels at this display's 1.33 scale, more than a 1152-pixel desktop
shows, so the settings live in the shared skeleton's scrolling column.  These
tests pin that the tab now fits the window it opens at, that every mode group
is inside the column, and that the start button and the *Include subfolders*
switch stay outside it where they cannot scroll away.

Changed in 3.5.1: Phase 5 locks the Repair modes, Plateau rules, De-crackle,
Wow and flutter, De-reverb and Defaults Guide links.
Changed in 3.6.0: the optional chain controls inside the Repair mode group
(WP-3).
Changed in 3.7.0: locks the stage list and its controls sitting above the Mode
selector inside the Repair mode group, with the four settings groups below it
(D42).
Changed in 4.1.0: W4-1 removes the five non-dependency groups (D6), puts the
shared ordered stage editor and flat spec-driven controls in the scrolling
column, and removes chain presets from the window.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from audio_suite_shared.suite_app import SuiteApp
from restoration.ui import setup_tab
from tests.quick_help import guide_link_pairs, iter_widgets

CANONICAL_LABELS = (
    "Include subfolders",
    "Stages:",
    "Mode:",
    "Clipping threshold:",
    "Max plateau width (ms):",
    "Click ratio over median:",
    "Max click width (ms):",
    "Minimum drift (cents):",
    "Reverb time (s):",
)


def _build(parent: tk.Misc) -> dict[str, Any]:
    """Build the Restoration Setup tab into *parent*, as the window does."""
    return setup_tab.build(
        parent,
        folder_path=tk.StringVar(master=parent),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        threshold=tk.DoubleVar(master=parent, value=0.98),
        max_run=tk.IntVar(master=parent, value=50),
        on_browse=lambda: None,
        on_start=lambda: None,
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        preset_names=[],
        on_save_preset=lambda name: None,
        on_delete_preset=lambda name: None,
        on_preset_selected=lambda name: None,
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        mode=tk.StringVar(master=parent, value="declip"),
        crackle_ratio=tk.DoubleVar(master=parent, value=4.0),
        crackle_max=tk.DoubleVar(master=parent, value=2.0),
        wow_drift=tk.DoubleVar(master=parent, value=3.0),
        dereverb_rt60=tk.DoubleVar(master=parent, value=0.6),
        recursive=tk.BooleanVar(master=parent, value=False),
    )


class TestRestorationSetupHeight:
    """The Setup tab fits the window it opens at (3.3.0)."""

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        """1331 px of settings used to be 381 px taller than a 950 px window."""
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        assert isinstance(frame, tk.Frame)
        frame.update_idletasks()
        assert frame.winfo_reqheight() <= SuiteApp.window_size[1]
        # The settings themselves still need more than the tab now asks for,
        # so the column is what carries them.
        assert frame.scrolled_body is not None

    def test_the_controls_are_flat_inside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets, _mode = _build_chain(parent)
        frame = widgets["setup_frame"]
        body = frame.scrolled_body
        assert body is not None
        groups = [
            child
            for child in body.inner.winfo_children()
            if isinstance(child, tk.LabelFrame)
        ]
        assert groups == []
        labels = {
            str(widget.cget("text"))
            for widget in _widgets_of(body.inner.winfo_children())
            if isinstance(widget, tk.Label)
        }
        assert set(CANONICAL_LABELS) - {"Include subfolders"} <= labels

    def test_the_start_button_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        start = widgets["start_btn"]
        assert isinstance(start, tk.Button)
        assert start.master is frame
        body = frame.scrolled_body
        assert body is not None
        assert frame.pack_slaves().index(start) < frame.pack_slaves().index(body)

    def test_the_scope_switch_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        body = frame.scrolled_body
        assert body is not None
        switches = [
            child
            for row in frame.winfo_children()
            if row is not body
            for child in row.winfo_children()
            if isinstance(child, tk.Checkbutton)
            and str(child.cget("text")) == "Include subfolders"
        ]
        assert len(switches) == 1


def _build_chain(parent: tk.Misc) -> tuple[dict[str, Any], tk.StringVar]:
    """Build the Setup tab with the chain controls shown, as the window does."""
    mode = tk.StringVar(master=parent, value="declip")
    widgets = setup_tab.build(
        parent,
        folder_path=tk.StringVar(master=parent),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        threshold=tk.DoubleVar(master=parent, value=0.98),
        max_run=tk.IntVar(master=parent, value=50),
        on_browse=lambda: None,
        on_start=lambda: None,
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        preset_names=[],
        on_save_preset=lambda name: None,
        on_delete_preset=lambda name: None,
        on_preset_selected=lambda name: None,
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        mode=mode,
        crackle_ratio=tk.DoubleVar(master=parent, value=4.0),
        crackle_max=tk.DoubleVar(master=parent, value=2.0),
        wow_drift=tk.DoubleVar(master=parent, value=3.0),
        dereverb_rt60=tk.DoubleVar(master=parent, value=0.6),
        recursive=tk.BooleanVar(master=parent, value=False),
        chain_ui=True,
        on_stage_add=lambda: None,
        on_stage_remove=lambda: None,
        on_stage_up=lambda: None,
        on_stage_down=lambda: None,
        on_stage_selected=lambda index: None,
        on_diagnose=lambda: None,
    )
    return widgets, mode


class TestFieldOrder:
    """Selecting a stage decides which mode and settings are edited (D42)."""

    def test_stage_list_precedes_the_mode_selector(self, parent: tk.Frame) -> None:
        widgets, mode = _build_chain(parent)
        frame = widgets["setup_frame"]
        body = frame.scrolled_body
        assert body is not None
        stage_list = widgets["stage_list"]
        assert isinstance(stage_list, tk.Listbox)
        ordered = _widgets_of(body.inner.winfo_children())
        labels = [
            str(widget.cget("text")).strip()
            for widget in ordered
            if isinstance(widget, tk.Label)
        ]
        assert labels.count("Stages:") == 1
        assert labels.count("Mode:") == 1
        assert labels.index("Stages:") < labels.index("Mode:")
        mode_combo = next(
            widget
            for widget in ordered
            if isinstance(widget, ttk.Combobox)
            and str(widget.cget("textvariable")) == str(mode)
        )
        assert ordered.index(stage_list) < ordered.index(mode_combo)
        assert not any(
            isinstance(child, tk.LabelFrame) for child in body.inner.winfo_children()
        )


class TestChainControls:
    """The shared ordered editor and Diagnose sit in the flat column (W4-1)."""

    def test_chain_controls_use_the_shared_editor(self, parent: tk.Frame) -> None:
        from restoration.core import parameters

        widgets, _mode = _build_chain(parent)
        frame = widgets["setup_frame"]
        body = frame.scrolled_body
        assert body is not None
        stage_list = widgets["stage_list"]
        assert isinstance(stage_list, tk.Listbox)
        assert stage_list.master.winfo_children()[0].cget("text") == "Stages:"
        descendants = _widgets_of(body.inner.winfo_children())
        buttons = [
            str(child.cget("text"))
            for child in descendants
            if isinstance(child, tk.Button)
        ]
        assert {"Add Stage", "Remove", "Up", "Down", "Diagnose"} <= set(buttons)
        diagnose_btn = widgets["diagnose_btn"]
        assert isinstance(diagnose_btn, tk.Button)
        assert str(diagnose_btn.cget("text")) == "Diagnose"
        texts = [
            str(child.cget("text"))
            for child in descendants
            if isinstance(child, tk.Label)
        ]
        assert parameters.STAGES_HINT in texts
        assert not any("Chain presets" in text for text in texts)
        assert "chain_preset_combo" not in widgets


def _widgets_of(children: list[tk.Misc]) -> list[tk.Misc]:
    """Return every widget under *children*, depth first."""
    found: list[tk.Misc] = []
    for child in children:
        found.append(child)
        found.extend(_widgets_of(child.winfo_children()))
    return found


class TestGuideLinks:
    """The mode and settings explanations are single-line Guide links."""

    def test_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent)
        widgets = list(iter_widgets(parent))
        links = dict(guide_link_pairs(parent))
        assert links["restoration.overview.modes"] == "Guide: Repair modes"
        assert links["restoration.declip.plateau"] == "Guide: Plateau rules"
        assert links["restoration.decrackle"] == "Guide: De-crackle"
        assert links["restoration.wow_flutter"] == "Guide: Wow and flutter"
        assert links["restoration.dereverb"] == "Guide: De-reverb"
        assert links["restoration.setup.defaults"] == "Guide: Defaults"
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("Defaults: threshold" in text for text in texts)
        assert not any("A plateau is only repaired" in text for text in texts)
        assert not any("One run applies one mode" in text for text in texts)
