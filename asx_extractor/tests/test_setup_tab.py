"""
Tests for asx_extractor.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.

Changed in 3.5.1: the *Include subfolders* switch links to its guide section.

Changed in 4.1.0: W4-14 makes the fallback scope read the shared saved value and
locks the canonical label.
"""

import tkinter as tk
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import audio_suite_shared.suite_config as suite_config
from asx_extractor.ui import setup_tab
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every test away from the developer's real suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "current_folder": tk.StringVar(master=parent),
        "asx_action_mode": tk.StringVar(master=parent, value="Dry Run (Simulated)"),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
    }


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "current_folder": vars_["current_folder"],
        "asx_action_mode": vars_["asx_action_mode"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_browse": MagicMock(),
        "on_start": MagicMock(),
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
        "driver_locked": False,
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


class TestWiredWidgets:
    """build() returns every callable/widget the app needs."""

    def test_returns_expected_keys(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert isinstance(widgets["start_btn"], tk.Button)
        assert callable(widgets["refresh_preset_list"])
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

    def test_domain_mode_values_offered(self, parent: tk.Frame) -> None:
        """Mode dropdown offers the exact strings the driver passes."""
        _, widgets = _build(parent)
        values = widgets["controls_panel"].mode_combo.cget("values")
        assert "Dry Run (Simulated)" in values
        assert "Execute Extraction (Permanent)" in values

    def test_tool_controls_present(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "START EXTRACTION" in texts


class TestStandaloneMode:
    """Standalone launch: Source/Mode/Auto End editable, Auto Start greyed."""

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


class TestScopeGuideLink:
    def test_scope_switch_links_to_its_guide_section(self, parent: tk.Frame) -> None:
        _build(parent)
        links: list[GuideLink] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, GuideLink):
                    links.append(child)
                _walk(child)

        _walk(parent)
        assert any(
            link.target_key == "asx_extractor.setup.recursive"
            and str(link.cget("text")) == "Guide: Include Subfolders"
            for link in links
        )
        assert "find .asx playlists in sub-folders" not in _descendant_texts(parent)


class TestSavedScope:
    def test_scope_switch_uses_the_saved_scope_and_canonical_label(
        self, parent: tk.Frame, isolated_config: Path
    ) -> None:
        isolated_config.write_text('{"asx_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        _build(parent)

        found = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tk.Checkbutton) and str(child.cget("text")) == (
                    "Include subfolders"
                ):
                    found.append(child)
                _walk(child)

        _walk(parent)
        assert len(found) == 1
        assert bool(parent.getvar(str(found[0].cget("variable")))) is True


class TestLegacyRowsRemoved:
    """Target Directory row and standalone mode selector are replaced."""

    def test_legacy_rows_gone_and_panel_label_unique(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Source Music Directory:") == 1
        assert " Target Directory " not in texts
        assert " [ ? ] " not in texts
