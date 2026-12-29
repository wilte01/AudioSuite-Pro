"""
Tests for bpm_analyzer.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.2.0: the sub-folder scope switch is asserted to be offered,
bound and pre-filled from the window's own variable (REC-2).

Changed in 3.3.0: the BPM range and analysis duration are locked to sliders,
not typed fields.

Changed in 3.5.1: Phase 4 locks the BPM range and duration Guide links and
asserts the stale captions are gone.
Changed in 4.1.0: locks the canonical range label, the shared 1-8 workers
slider and the removed ProcessPoolExecutor caption (W3-5).
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from bpm_analyzer.ui import setup_tab


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "bpm_min": tk.IntVar(master=parent, value=75),
        "bpm_max": tk.IntVar(master=parent, value=175),
        "duration": tk.IntVar(master=parent, value=90),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
        "parallel_mode": tk.BooleanVar(master=parent, value=True),
        "max_workers": tk.IntVar(master=parent, value=4),
    }


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "folder_path": vars_["folder_path"],
        "run_mode": vars_["run_mode"],
        "bpm_range_min": vars_["bpm_min"],
        "bpm_range_max": vars_["bpm_max"],
        "analysis_duration": vars_["duration"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_browse": MagicMock(),
        "on_start": MagicMock(),
        "parallel_mode": vars_["parallel_mode"],
        "max_workers": vars_["max_workers"],
        "on_preset_selected": MagicMock(),
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


def _descendants(widget: tk.Widget) -> list[tk.Widget]:
    found: list[tk.Widget] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


@pytest.fixture
def tab_vars(parent: tk.Frame):
    return _make_vars(parent)


class TestWiredWidgets:
    """build() returns every callable/widget the app needs."""

    def test_returns_expected_keys(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert isinstance(widgets["start_btn"], tk.Button)
        assert isinstance(widgets["preset_combo"], ttk.Combobox)
        assert callable(widgets["refresh_preset_list"])
        assert isinstance(widgets["controls_panel"], DriverControlsPanel)

    def test_start_button_invokes_on_start(self, parent: tk.Frame) -> None:
        kwargs, widgets = _build(parent)
        widgets["start_btn"].invoke()
        kwargs["on_start"].assert_called_once()


class TestStandaloneMode:
    """Standalone launch: Source/Mode editable, Auto Start greyed out."""

    def test_source_and_mode_editable(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "normal"
        assert str(panel.mode_combo.cget("state")) == "readonly"

    def test_auto_start_disabled_auto_end_enabled(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert panel.auto_start_btn.cget("state") == "disabled"
        assert panel.auto_end_btn.cget("state") == "normal"


class TestDrivenMode:
    """Driver launch: whole Run Controls panel locked to inherited values."""

    def test_all_controls_locked(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=True)
        panel = widgets["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "disabled"
        assert str(panel.mode_combo.cget("state")) == "disabled"
        assert panel.auto_start_btn.cget("state") == "disabled"
        assert panel.auto_end_btn.cget("state") == "disabled"

    def test_browse_disabled_when_driven(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=True)
        assert str(widgets["controls_panel"].browse_btn.cget("state")) == "disabled"


class TestDriverOnlyMirrorState:
    """Clear Logs / Parallel mirror driver state but stay inert; the
    tool-specific Parallel Processing checkbox remains functional."""

    def test_mirror_vars_bound_and_disabled(self, parent: tk.Frame, tab_vars) -> None:
        overrides = {
            "clear_logs_var": tab_vars["clear_logs"],
            "parallel_var": tab_vars["parallel"],
        }
        _, widgets = _build(parent, driver_locked=True, **overrides)
        panel = widgets["controls_panel"]
        assert str(panel.clear_logs_btn.cget("state")) == "disabled"
        assert str(panel.parallel_btn.cget("state")) == "disabled"

        # Raw Tcl query — cget("variable") is version-specific on 3.14.
        assert parent.tk.eval(str(panel.clear_logs_btn) + " cget -variable") == str(
            tab_vars["clear_logs"]
        )
        assert parent.tk.eval(str(panel.parallel_btn) + " cget -variable") == str(
            tab_vars["parallel"]
        )

    def test_standalone_still_inert(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert panel.clear_logs_btn.cget("state") == "disabled"
        assert panel.parallel_btn.cget("state") == "disabled"

    def test_tool_parallel_checkbox_remains_functional(self, parent: tk.Frame) -> None:
        """The worker Parallel Processing toggle must NOT be driver-owned."""
        tab_vars = _make_vars(parent)
        _, widgets = _build(
            parent,
            driver_locked=True,
            parallel_mode=tab_vars["parallel_mode"],
        )
        texts = _descendant_texts(widgets["start_btn"].master)
        assert "Parallel Processing" in texts
        assert "Workers:" in texts


class TestLegacyRowsRemoved:
    """Folder row and mode block are replaced by the shared panel."""

    def test_panel_source_label_present_once_and_legacy_rows_gone(
        self, parent: tk.Frame
    ) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Source Music Directory:") == 1
        assert "Music Directory:" not in texts
        assert "Select Mode:" not in texts


def _find_checkbuttons(widget: tk.Widget) -> list[tk.Checkbutton]:
    found: list[tk.Checkbutton] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(child)
        found.extend(_find_checkbuttons(child))
    return found


class TestIncludeSubfolders:
    """The scope switch is offered, bound and pre-filled from its state (REC-2)."""

    def test_the_switch_is_offered_and_bound(self, parent) -> None:
        scope = tk.BooleanVar(master=parent, value=True)
        kwargs, _ = _build(parent, recursive=scope)
        boxes = [
            box
            for box in _find_checkbuttons(parent)
            if str(box.cget("text")) == "Include subfolders"
        ]
        assert len(boxes) == 1
        assert str(boxes[0].cget("variable")) == str(scope)

    def test_it_is_built_from_the_state_it_will_read(self, parent) -> None:
        """Pre-fill: the widget shows the value it was handed, and writes it back."""
        scope = tk.BooleanVar(master=parent, value=True)
        _build(parent, recursive=scope)
        box = next(
            box
            for box in _find_checkbuttons(parent)
            if str(box.cget("text")) == "Include subfolders"
        )
        assert scope.get() is True
        box.invoke()
        assert scope.get() is False

    def test_a_caller_without_the_switch_gets_none(self, parent) -> None:
        _build(parent)
        texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert "Include subfolders" not in texts


def _find_scales(widget: tk.Widget) -> list[tk.Scale]:
    found: list[tk.Scale] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            found.append(child)
        found.extend(_find_scales(child))
    return found


def _find_entries(widget: tk.Widget) -> list[tk.Entry]:
    found: list[tk.Entry] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Entry):
            found.append(child)
        found.extend(_find_entries(child))
    return found


class TestNumericSliders:
    """The BPM range and duration are sliders, not typed fields."""

    def test_the_range_duration_and_workers_bind_to_scales(self, parent) -> None:
        kwargs, _ = _build(parent)
        bound = {str(scale.cget("variable")) for scale in _find_scales(parent)}
        for name in (
            "bpm_range_min",
            "bpm_range_max",
            "analysis_duration",
            "max_workers",
        ):
            assert str(kwargs[name]) in bound, f"{name} is not on a slider"

    def test_no_typed_entry_is_left_for_them(self, parent) -> None:
        kwargs, _ = _build(parent)
        typed = {str(entry.cget("textvariable")) for entry in _find_entries(parent)}
        for name in (
            "bpm_range_min",
            "bpm_range_max",
            "analysis_duration",
            "max_workers",
        ):
            assert str(kwargs[name]) not in typed, f"{name} still has an entry"

    def test_the_range_label_is_the_canonical_one(self, parent) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("BPM Range (Min - Max):") == 1
        assert "Analysis Duration (s):" in texts

    def test_the_workers_scale_matches_the_card_bounds(self, parent) -> None:
        kwargs, _ = _build(parent)
        scale = next(
            widget
            for widget in _find_scales(parent)
            if str(widget.cget("variable")) == str(kwargs["max_workers"])
        )
        assert float(scale.cget("from")) == 1.0
        assert float(scale.cget("to")) == 8.0
        assert float(scale.cget("resolution")) == 1.0
        texts = _descendant_texts(parent)
        assert "Workers:" in texts
        assert "1 to 8" in texts

    def test_the_process_pool_caption_is_gone(self, parent) -> None:
        _build(parent)
        assert not any(
            "ProcessPoolExecutor" in text for text in _descendant_texts(parent)
        )

    def test_the_range_thumbs_cannot_cross(self, parent) -> None:
        kwargs, _ = _build(parent)
        kwargs["bpm_range_min"].set(200)
        kwargs["bpm_range_max"].set(100)
        scale = next(
            widget
            for widget in _find_scales(parent)
            if str(widget.cget("variable")) == str(kwargs["bpm_range_max"])
        )
        scale.tk.call(scale.cget("command"), "100")
        assert int(kwargs["bpm_range_max"].get()) >= int(kwargs["bpm_range_min"].get())


class TestGuideLinks:
    def test_range_and_duration_captions_are_guide_links(self, parent) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert "(Detected BPM will be constrained to this range)" not in texts
        assert "(Lower values = faster processing, less accuracy)" not in texts
        links = [
            child for child in _descendants(parent) if isinstance(child, GuideLink)
        ]
        assert any(
            link.target_key == "bpm_analyzer.setup.bpm_range"
            and str(link.cget("text")) == "Guide: BPM Range"
            for link in links
        )
        assert any(
            link.target_key == "bpm_analyzer.setup.analysis_duration"
            and str(link.cget("text")) == "Guide: Analysis Duration"
            for link in links
        )
