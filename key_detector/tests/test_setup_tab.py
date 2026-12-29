"""
Tests for key_detector.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.2.0: the sub-folder scope switch is asserted to be offered,
bound and pre-filled from the window's own variable (REC-2).

Changed in 3.5.1: the *Include subfolders* switch links to its guide section.

Changed in 3.5.1: Phase 4 locks the parallel row Guide link and asserts the
old caption is gone.
Changed in 4.1.0: a duration Guide link and the shared slider controls for
duration and workers are asserted alongside the parallel row (W3-6).
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from key_detector.ui import setup_tab


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "analysis_duration": tk.IntVar(master=parent, value=90),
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
        "analysis_duration": vars_["analysis_duration"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_browse": MagicMock(),
        "on_start": MagicMock(),
        "parallel_mode": vars_["parallel_mode"],
        "max_workers": vars_["max_workers"],
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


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

    def test_refresh_preset_list_updates_combo(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        widgets["refresh_preset_list"](["X", "Y"])
        assert list(widgets["preset_combo"]["values"]) == ["X", "Y"]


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
            max_workers=tab_vars["max_workers"],
        )
        texts = _descendant_texts(widgets["start_btn"].master)
        assert "Parallel Processing" in texts
        assert "Workers:" in texts


class TestScopeGuideLink:
    def test_scope_switch_links_to_its_guide_section(self, parent: tk.Frame) -> None:
        _build(parent, recursive=tk.BooleanVar(master=parent, value=False))
        links: list[GuideLink] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, GuideLink):
                    links.append(child)
                _walk(child)

        _walk(parent)
        assert any(
            link.target_key == "key_detector.setup.recursive"
            and str(link.cget("text")) == "Guide: Include Subfolders"
            for link in links
        )

    def test_parallel_row_links_to_its_guide_section(self, parent: tk.Frame) -> None:
        _build(
            parent,
            parallel_mode=tk.BooleanVar(master=parent, value=True),
            max_workers=tk.IntVar(master=parent, value=4),
        )
        links: list[GuideLink] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, GuideLink):
                    links.append(child)
                _walk(child)

        _walk(parent)
        assert any(
            link.target_key == "key_detector.setup.parallel"
            and str(link.cget("text")) == "Guide: Parallel Processing"
            for link in links
        )
        texts = _descendant_texts(parent)
        assert "(ProcessPoolExecutor bypasses GIL for chroma CQT)" not in texts


class TestDurationGuideAndSharedSliders:
    def test_duration_row_uses_the_canonical_label_and_guide(self, parent) -> None:
        _build(parent)
        links: list[GuideLink] = []
        scales: list[tk.Scale] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, GuideLink):
                    links.append(child)
                if isinstance(child, tk.Scale):
                    scales.append(child)
                _walk(child)

        _walk(parent)
        assert any(
            link.target_key == "key_detector.setup.duration"
            and str(link.cget("text")) == "Guide: Analysis Duration"
            for link in links
        )
        assert "Analysis Duration (s):" in _descendant_texts(parent)
        assert len(scales) == 2
        assert [
            (
                float(scale.cget("from")),
                float(scale.cget("to")),
                float(scale.cget("resolution")),
            )
            for scale in scales
        ] == [(10.0, 600.0, 10.0), (1.0, 8.0, 1.0)]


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
