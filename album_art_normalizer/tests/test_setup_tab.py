# Changed in 3.2.0: the *Include subfolders* switch (REC-2).
"""
Tests for album_art_normalizer.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.3.0: the resolution selector is locked as a slider over the same
four sizes the drop-down offered.
Changed in 4.1.0: the range span under the slider is locked too (W2-4).
"""

import tkinter as tk
from unittest.mock import MagicMock

from album_art_normalizer.ui import setup_tab
from audio_suite_shared.ui_driver_controls import DriverControlsPanel


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "resolution": tk.StringVar(master=parent, value="800×800"),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
        "recursive": tk.BooleanVar(master=parent, value=False),
    }


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "folder_path": vars_["folder_path"],
        "resolution": vars_["resolution"],
        "run_mode": vars_["run_mode"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "recursive": vars_["recursive"],
        "on_browse": MagicMock(),
        "on_start": MagicMock(),
        "driver_locked": False,
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


def _checkbutton_variables(widget: tk.Widget) -> list[str]:
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(str(child.cget("variable")))
        found.extend(_checkbutton_variables(child))
    return found


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


def _scales(widget: tk.Widget) -> list[tk.Scale]:
    found: list[tk.Scale] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            found.append(child)
        found.extend(_scales(child))
    return found


class TestWiredWidgets:
    """build() returns every callable/widget the app needs."""

    def test_returns_expected_keys(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert isinstance(widgets["start_btn"], tk.Button)
        assert isinstance(widgets["controls_panel"], DriverControlsPanel)

    def test_start_button_invokes_on_start(self, parent: tk.Frame) -> None:
        kwargs, widgets = _build(parent)
        widgets["start_btn"].invoke()
        kwargs["on_start"].assert_called_once()

    def test_browse_button_invokes_on_browse(self, parent: tk.Frame) -> None:
        kwargs, widgets = _build(parent)
        assert widgets["controls_panel"].browse_btn is not None
        widgets["controls_panel"].browse_btn.invoke()
        kwargs["on_browse"].assert_called_once()

    def test_standard_mode_values_offered(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        values = widgets["controls_panel"].mode_combo.cget("values")
        assert "Dry Run" in values
        assert "Live Update" in values

    def test_tool_controls_present(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "BEGIN ARTWORK NORMALIZATION" in texts
        assert "Embedded Image Resolution:" in texts

    def test_resolution_is_a_slider_over_the_four_sizes(self, parent: tk.Frame) -> None:
        """The selector can only land on a size the drop-down offered."""
        kwargs, _ = _build(parent)
        scales = _scales(parent)
        assert len(scales) == 1

        parent.tk.call(scales[0].cget("command"), "3")
        assert kwargs["resolution"].get() == "1200×1200"

        parent.tk.call(scales[0].cget("command"), "0")
        assert kwargs["resolution"].get() == "600×600"

    def test_resolution_slider_carries_the_shared_span_caption(
        self, parent: tk.Frame
    ) -> None:
        """Changed in 4.1.0: W2-4 uses the window's range span."""
        _build(parent)
        texts = _descendant_texts(parent)
        assert "600 to 1200 px" in texts


class TestStandaloneMode:
    """Standalone launch: Source/Mode editable, Auto Start greyed."""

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

    def test_display_checkbuttons_inert_standalone(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert panel.clear_logs_btn.cget("state") == "disabled"
        assert panel.parallel_btn.cget("state") == "disabled"


class TestDrivenMode:
    """Driver launch: whole Run Controls panel locked to inherited values."""

    def test_all_controls_locked(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=True)
        panel = widgets["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "disabled"
        assert str(panel.mode_combo.cget("state")) == "disabled"
        assert str(panel.browse_btn.cget("state")) == "disabled"
        assert panel.auto_start_btn.cget("state") == "disabled"
        assert panel.auto_end_btn.cget("state") == "disabled"


class TestDriverOnlyMirrorState:
    """Clear Logs / Parallel mirror driver state but stay inert."""

    def test_mirror_vars_bound_and_disabled(self, parent: tk.Frame) -> None:
        vars_ = _make_vars(parent)
        overrides = {
            "clear_logs_var": vars_["clear_logs"],
            "parallel_var": vars_["parallel"],
        }
        _, widgets = _build(parent, driver_locked=True, **overrides)
        panel = widgets["controls_panel"]
        # Raw Tcl query — cget("variable") is version-specific on 3.14.
        assert parent.tk.eval(str(panel.clear_logs_btn) + " cget -variable") == str(
            vars_["clear_logs"]
        )
        assert parent.tk.eval(str(panel.parallel_btn) + " cget -variable") == str(
            vars_["parallel"]
        )


class TestLegacyRowsRemoved:
    """Old path_row is replaced by the panel."""

    def test_legacy_rows_gone_and_panel_label_unique(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Source Music Directory:") == 1
        assert "Music Directory:" not in texts or texts.count("Music Directory:") == 0


class TestIncludeSubfolders:
    """The tab offers the scope switch bound to the window's variable."""

    def test_the_switch_is_bound_to_the_window_variable(self, parent: tk.Frame) -> None:
        vars_ = _make_vars(parent)
        _build(parent, recursive=vars_["recursive"])
        assert str(vars_["recursive"]) in _checkbutton_variables(parent)

    def test_the_switch_is_captioned(self, parent: tk.Frame) -> None:
        _build(parent)
        assert "Include subfolders" in _descendant_texts(parent)

    def test_no_switch_without_a_variable(self, parent: tk.Frame) -> None:
        _build(parent, recursive=None)
        assert "Include subfolders" not in _descendant_texts(parent)
