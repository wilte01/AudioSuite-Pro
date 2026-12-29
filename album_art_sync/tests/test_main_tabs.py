"""
Tests for album_art_sync.ui.main_tabs.build_setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets. Note: this tool's live mode
label is "Update Artwork" downstream, but the shared panel uses the
suite-wide "Live Update" label (both map to live behaviour in app.py).

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.3.0: the embedded resolution is locked as a slider over the same
four sizes the drop-down offered, and the minimum candidate dimension and the
album match threshold are sliders over their own valid stops, so the tab shows
every option the Master Driver card passes.

Changed in 3.5.1: the *Include subfolders* switch links to its guide section.
Changed in 4.1.0: the tab sits on the shared BaseSetupFrame with flat rows,
the canonical labels and no Configuration group (W3-4).
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from album_art_sync.ui import main_tabs
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "size": tk.StringVar(master=parent, value="800"),
        "min_dim": tk.StringVar(master=parent, value="500"),
        "threshold": tk.StringVar(master=parent, value="0.85"),
        "purge": tk.BooleanVar(master=parent, value=True),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
    }


def _scales(widget: tk.Widget) -> list[tk.Scale]:
    found: list[tk.Scale] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            found.append(child)
        found.extend(_scales(child))
    return found


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "folder_path": vars_["folder_path"],
        "run_mode": vars_["run_mode"],
        "size_var": vars_["size"],
        "min_dim_var": vars_["min_dim"],
        "threshold_var": vars_["threshold"],
        "purge_var": vars_["purge"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_start": MagicMock(),
        "on_browse": MagicMock(),
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    widgets = main_tabs.build_setup_tab(parent, **kwargs)
    return kwargs, widgets


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


@pytest.fixture
def tab_vars(parent: tk.Frame):
    return _make_vars(parent)


class TestWiredWidgets:
    """build_setup_tab() returns every callable/widget the app needs."""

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

    def test_embed_size_and_purge_controls_present(self, parent: tk.Frame) -> None:
        """Tool-specific flat controls must survive the rollout."""
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "Embedded Res:" in texts
        assert "Purge Hidden System Art" in texts

    def test_no_configuration_group_and_canonical_labels(
        self, parent: tk.Frame
    ) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert " Configuration " not in texts
        assert "Configuration" not in texts
        assert "Presets:" in texts
        assert "Max Resolution:" not in texts
        assert "Purge existing artwork first" not in texts
        frame = parent.winfo_children()[0]
        assert not any(
            isinstance(child, tk.LabelFrame) for child in frame.winfo_children()
        )

    def test_embedded_resolution_is_a_slider_over_the_four_sizes(
        self, parent: tk.Frame
    ) -> None:
        kwargs, _ = _build(parent)
        scales = _scales(parent)
        assert len(scales) == 3

        parent.tk.call(scales[0].cget("command"), "3")
        assert kwargs["size_var"].get() == "1200"

        parent.tk.call(scales[0].cget("command"), "0")
        assert kwargs["size_var"].get() == "600"

    def test_min_dimension_is_a_slider_over_its_valid_stops(
        self, parent: tk.Frame
    ) -> None:
        kwargs, _ = _build(parent)
        scale = _scales(parent)[1]

        parent.tk.call(scale.cget("command"), "6")
        assert kwargs["min_dim_var"].get() == "1000"

        parent.tk.call(scale.cget("command"), "0")
        assert kwargs["min_dim_var"].get() == "200"

    def test_match_threshold_is_a_slider_over_its_valid_stops(
        self, parent: tk.Frame
    ) -> None:
        kwargs, _ = _build(parent)
        scale = _scales(parent)[2]

        parent.tk.call(scale.cget("command"), "0")
        assert kwargs["threshold_var"].get() == "0.50"

        parent.tk.call(scale.cget("command"), "7")
        assert kwargs["threshold_var"].get() == "1.00"

    def test_the_card_options_are_all_shown(self, parent: tk.Frame) -> None:
        """Every option the Master Driver card passes has a control here."""
        _build(parent, recursive_var=tk.BooleanVar(master=parent, value=False))
        texts = _descendant_texts(parent)
        for label in (
            "Embedded Res:",
            "Min Image Dimension (px):",
            "Album Match Threshold:",
            "Purge Hidden System Art",
            "Include subfolders",
        ):
            assert label in texts

    def test_scope_checkbox_renders_when_a_variable_is_passed(
        self, parent: tk.Frame
    ) -> None:
        """Changed in 3.3.0: *Include subfolders* sits with Purge (Q-2)."""
        scope = tk.BooleanVar(master=parent, value=False)
        _, _ = _build(parent, recursive_var=scope)

        variables: list[str] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                try:
                    variables.append(str(child.cget("variable")))
                except tk.TclError:
                    pass
                _walk(child)

        _walk(parent)
        assert "Include subfolders" in _descendant_texts(parent)
        assert any(str(scope) in v for v in variables)

    def test_scope_checkbox_links_to_its_guide_section(self, parent: tk.Frame) -> None:
        scope = tk.BooleanVar(master=parent, value=False)
        _build(parent, recursive_var=scope)

        links: list[GuideLink] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, GuideLink):
                    links.append(child)
                _walk(child)

        _walk(parent)
        assert any(
            link.target_key == "album_art_sync.setup.recursive"
            and str(link.cget("text")) == "Guide: Include Subfolders"
            for link in links
        )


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
    """Folder row and Execution Mode block are replaced by the shared panel."""

    def test_panel_source_label_present_once_and_legacy_rows_gone(
        self, parent: tk.Frame
    ) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Source Music Directory:") == 1
        assert "Execution Mode:" not in texts
