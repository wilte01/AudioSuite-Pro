# Changed in 3.2.0: locks the Setup tab's sub-folder switch.
"""
Tests for album_genre_tagger.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.3.0: the coverage gate is locked to a slider, not a typed field.
Changed in 3.5.1: the moved explanations are locked as Guide links (Phase 2).
Changed in 4.1.0: the coverage row comes from the shared parameter definition
(W3-3).
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from album_genre_tagger.ui import setup_tab
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "min_coverage": tk.IntVar(master=parent, value=50),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
    }


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "folder_path": vars_["folder_path"],
        "run_mode": vars_["run_mode"],
        "min_coverage": vars_["min_coverage"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_browse": MagicMock(),
        "on_start": MagicMock(),
        "preset_names": ["MyPreset"],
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
        if isinstance(child, (tk.Label, tk.Button)):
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

    def test_preset_combo_populated(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert widgets["preset_combo"]["values"] == ("MyPreset",)

    def test_start_button_invokes_on_start(self, parent: tk.Frame) -> None:
        kwargs, widgets = _build(parent)
        widgets["start_btn"].invoke()
        kwargs["on_start"].assert_called_once()

    def test_refresh_preset_list_updates_combo(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        widgets["refresh_preset_list"](["A", "B"])
        assert widgets["preset_combo"]["values"] == ("A", "B")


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
    """Clear Logs / Parallel mirror driver state but stay inert."""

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

    def test_tool_specific_widgets_retained(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "Minimum Coverage (%):" in texts
        assert "Presets:" in texts


def _guide_links(widget: tk.Widget) -> list[GuideLink]:
    found: list[GuideLink] = []
    if isinstance(widget, GuideLink):
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_guide_links(child))
    return found


class TestGuideLinks:
    """The moved coverage and supported-format explanations open their guide."""

    def test_moved_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent)
        links = {
            link.target_key: str(link.cget("text")) for link in _guide_links(parent)
        }
        assert links["album_genre_tagger.setup.min_coverage"] == "Guide: Coverage"
        assert links["album_genre_tagger.supported"] == "Guide: Supported formats"

    def test_old_explanation_text_is_gone(self, parent: tk.Frame) -> None:
        _build(parent)
        info = "\n".join(_descendant_texts(parent))
        assert "every supported audio file" not in info
        assert "TXXX:TITLEGENRE" not in info
        assert "Vorbis TITLEGENRE" not in info
        assert "iTunes freeform TITLEGENRE" not in info


def _checkbuttons(widget: tk.Widget) -> list[tk.Checkbutton]:
    found: list[tk.Checkbutton] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(child)
        found.extend(_checkbuttons(child))
    return found


class TestIncludeSubfolders:
    def test_switch_rendered_and_bound_when_a_variable_is_supplied(
        self, parent: tk.Frame
    ) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        scope_var = tk.BooleanVar(master=parent, value=DEFAULT_RECURSIVE_SCAN)

        _build(parent, recursive=scope_var)

        switches = [
            box
            for box in _checkbuttons(parent)
            if str(box.cget("text")) == "Include subfolders"
        ]
        assert len(switches) == 1
        assert str(switches[0].cget("variable")) == str(scope_var)

    def test_no_switch_without_a_variable(self, parent: tk.Frame) -> None:
        _build(parent)

        texts = [str(box.cget("text")) for box in _checkbuttons(parent)]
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


class TestCoverageSlider:
    """The coverage gate is a slider over the 0-100 range the command accepts."""

    def test_the_coverage_binds_to_a_slider(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        var = kwargs["min_coverage"]
        bound = {str(scale.cget("variable")) for scale in _find_scales(parent)}
        assert str(var) in bound

    def test_the_coverage_has_no_typed_entry(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        var = kwargs["min_coverage"]
        typed = {str(entry.cget("textvariable")) for entry in _find_entries(parent)}
        assert str(var) not in typed

    def test_the_slider_spans_zero_to_one_hundred(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        var = kwargs["min_coverage"]
        scale = next(
            widget
            for widget in _find_scales(parent)
            if str(widget.cget("variable")) == str(var)
        )
        assert int(float(scale.cget("from"))) == 0
        assert int(float(scale.cget("to"))) == 100
        assert float(scale.cget("resolution")) == 1.0

    def test_the_coverage_row_uses_the_shared_parameter_label(
        self, parent: tk.Frame
    ) -> None:
        from album_genre_tagger.core import parameters

        _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count(parameters.MIN_COVERAGE.label) == 1
        assert "Min. Coverage %:" not in texts
