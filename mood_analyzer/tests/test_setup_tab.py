"""
Tests for mood_analyzer.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Behaviour-lock (iteration-7 B3): the tool-own labels/defaults must
survive the shared-builder consolidation — if dedup removes a
tool-specific string or default, these tests fail.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.
Changed in 2.9.0: the heading is the window's title, so the shared shell's
"title shown once" lock reads it like every other adopter's (C1 stage 3, D54).

Changed in 3.2.0: the *Include subfolders* switch is bound to the variable it is
built from, and a caller without one renders no switch (REC-2).
Changed in 3.5.1: the analysis-duration hint becomes a Guide link to the guide
section (Phase 1).

Changed in 3.5.1: Phase 4 replaces the mood help paragraph and parallel
caption with Guide links.
Changed in 4.1.0: a duration Guide link and the shared slider controls for
duration and workers are asserted alongside the parallel row (W3-7).
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from mood_analyzer.ui import setup_tab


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
        "recursive": tk.BooleanVar(master=parent, value=True),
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
        "recursive": vars_["recursive"],
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


def _find_checkbuttons(widget: tk.Widget) -> list[tk.Checkbutton]:
    found: list[tk.Checkbutton] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(child)
        found.extend(_find_checkbuttons(child))
    return found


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

    def test_start_button_label_is_mood_specific(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert widgets["start_btn"].cget("text") == "BEGIN MOOD DETECTION"


class TestDistinctToolsurfaces:
    """The tool-specific texts survive consolidation (no over-eager dedup)."""

    def test_title_and_option_labels(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "Mood Analyzer & Tagger" in texts
        assert "Analysis Duration (s):" in texts
        assert "(Lower values = faster processing, less accuracy)" not in texts
        assert "How Mood Is Determined:" not in texts

    def test_duration_and_scope_hints_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent)
        links = [
            child for child in _descendants(parent) if isinstance(child, GuideLink)
        ]
        assert any(link.target_key == "mood_analyzer.setup.duration" for link in links)
        assert any(
            link.target_key == "mood_analyzer.setup.recursive"
            and str(link.cget("text")) == "Guide: Include Subfolders"
            for link in links
        )
        assert any(
            link.target_key == "mood_analyzer.setup.parallel"
            and str(link.cget("text")) == "Guide: Parallel Processing"
            for link in links
        )
        assert any(
            link.target_key == "mood_analyzer.model"
            and str(link.cget("text")) == "Guide: Mood Model"
            for link in links
        )

    def test_help_text_is_a_guide_link(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = "\n".join(_descendant_texts(parent))
        assert "Mood is determined from the audio signal itself" not in texts
        assert "arousal" not in texts
        assert "valence" not in texts

    def test_parallel_row_present_with_guide_link(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        texts = _descendant_texts(widgets["start_btn"].master)
        assert "Parallel Processing" in texts
        assert "Workers:" in texts
        assert "(ProcessPoolExecutor bypasses GIL for CQT / FFT)" not in texts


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
            link.target_key == "mood_analyzer.setup.duration"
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


@pytest.mark.parametrize("driver_locked", [False, True])
def test_build_completes_without_raising(parent: tk.Frame, driver_locked: bool) -> None:
    _, widgets = _build(parent, driver_locked=driver_locked)
    assert widgets["controls_panel"] is not None


class TestIncludeSubfolders:
    """The scope switch is offered, bound and pre-filled from its state (REC-2)."""

    def test_the_switch_is_offered_and_bound(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        boxes = [
            box
            for box in _find_checkbuttons(parent)
            if str(box.cget("text")) == "Include subfolders"
        ]
        assert len(boxes) == 1
        assert str(boxes[0].cget("variable")) == str(kwargs["recursive"])

    def test_it_is_built_from_the_state_it_will_read(self, parent: tk.Frame) -> None:
        """Pre-fill: the widget shows the value it was handed, and writes it back."""
        kwargs, _ = _build(parent)
        assert kwargs["recursive"].get() is True
        box = next(
            box
            for box in _find_checkbuttons(parent)
            if str(box.cget("text")) == "Include subfolders"
        )
        box.invoke()
        assert kwargs["recursive"].get() is False

    def test_a_caller_without_the_switch_gets_none(self, parent: tk.Frame) -> None:
        _build(parent, recursive=None)
        texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert "Include subfolders" not in texts
