"""
Tests for replaygain_analyzer.ui.setup_tab

Validates the Run Controls panel integration:
  - build() wires every returned widget key
  - standalone launch keeps Source/Browse, Mode and Auto End editable
    while Auto Start stays greyed out (driver-only)
  - driver-launched build locks the whole panel to inherited values
  - legacy folder / mode rows are fully replaced by the shared panel

Changed in 2.9.0: ``parent`` is the test's own container on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.
Changed in 3.2.0: covers the shared *Include subfolders* switch.
Changed in 3.8.0: covers the Tag format choice and its label mapping (WP-11).
Changed in 4.1.0: covers the shared parameter rows, Target LUFS Level label,
the five slider stops and the lossless MP3 switch label (W3-2).
"""

import tkinter as tk

import pytest

from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from replaygain_analyzer.ui import setup_tab


def _container(parent: tk.Misc) -> tk.Frame:
    """A fresh frame to build into, registered for teardown."""
    frame = tk.Frame(parent)
    return frame


def _make_vars(parent):
    # Explicit master keeps every var on the session root's interpreter,
    # immune to other packages' tests disturbing tkinter's default root.
    return {
        "folder_path": tk.StringVar(master=parent, value=""),
        "target_lufs": tk.StringVar(master=parent, value="-16.0"),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "auto_start_var": tk.BooleanVar(master=parent, value=False),
        "auto_end_var": tk.BooleanVar(master=parent, value=False),
        "clear_logs_var": tk.BooleanVar(master=parent, value=False),
        "parallel_var": tk.BooleanVar(master=parent, value=False),
        "apply_lossless_gain_var": tk.BooleanVar(master=parent, value=False),
        "recursive": tk.BooleanVar(master=parent, value=False),
        "tag_mode": tk.StringVar(master=parent, value="Auto"),
    }


def _build(parent, **overrides):
    kwargs = _make_vars(parent)
    callbacks = {
        "on_browse_calls": [],
        "on_start_calls": [],
    }
    controls = setup_tab.build(
        _container(parent),
        folder_path=kwargs["folder_path"],
        target_lufs=kwargs["target_lufs"],
        run_mode=kwargs["run_mode"],
        auto_start_var=kwargs["auto_start_var"],
        auto_end_var=kwargs["auto_end_var"],
        clear_logs_var=kwargs["clear_logs_var"],
        parallel_var=kwargs["parallel_var"],
        apply_lossless_gain_var=kwargs["apply_lossless_gain_var"],
        recursive=kwargs["recursive"],
        tag_mode=kwargs["tag_mode"],
        on_browse=lambda: callbacks["on_browse_calls"].append(True),
        on_start=lambda: callbacks["on_start_calls"].append(True),
        **overrides,
    )
    return kwargs, controls, callbacks


def _walk(widget):
    """Yield every descendant widget, parents before children."""
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


def _descendant_texts(widget):
    """Collect the 'text' option of every descendant widget."""
    texts: list[str] = []
    for child in widget.winfo_children():
        try:
            texts.append(str(child.cget("text")))
        except tk.TclError:
            pass
        texts.extend(_descendant_texts(child))
    return texts


class TestBuildReturnsWiredWidgets:
    def test_returns_all_documented_keys(self, parent):
        _, controls, _ = _build(parent)
        assert set(controls) == {
            "start_btn",
            "preset_combo",
            "refresh_preset_list",
            "controls_panel",
        }

    def test_controls_panel_is_shared_widget(self, parent):
        _, controls, _ = _build(parent)
        assert isinstance(controls["controls_panel"], DriverControlsPanel)

    def test_start_button_invokes_on_start(self, parent):
        _, controls, callbacks = _build(parent)
        controls["start_btn"].invoke()
        assert callbacks["on_start_calls"] == [True]

    def test_browse_button_invokes_on_browse(self, parent):
        _, controls, callbacks = _build(parent)
        panel = controls["controls_panel"]
        assert panel.browse_btn is not None
        assert panel.browse_btn.cget("text") == "Browse"
        panel.browse_btn.invoke()
        assert callbacks["on_browse_calls"] == [True]

    def test_source_entry_bound_to_folder_var(self, parent):
        kwargs, controls, _ = _build(parent)
        kwargs["folder_path"].set("D:/Music")
        assert controls["controls_panel"].source_entry.get() == "D:/Music"

    def test_refresh_preset_list_updates_combo(self, parent):
        _, controls, _ = _build(parent)
        combo = controls["preset_combo"]
        controls["refresh_preset_list"](["Album", "Streaming"])
        assert list(combo["values"]) == ["Album", "Streaming"]
        assert combo.get() == "Album"


class TestStandalonePanelState:
    """Standalone: Mode/Auto End editable, Auto Start + driver-only inert."""

    @pytest.fixture
    @staticmethod
    def panel(parent):
        _, controls, _ = _build(parent, driver_locked=False)
        return controls["controls_panel"]

    def test_source_and_browse_editable(self, panel):
        assert str(panel.source_entry.cget("state")) == "normal"
        assert panel.browse_btn is not None
        assert str(panel.browse_btn.cget("state")) == "normal"

    def test_mode_combo_readonly_but_present(self, panel):
        assert str(panel.mode_combo.cget("state")) == "readonly"

    def test_auto_end_enabled_auto_start_disabled(self, panel):
        assert str(panel.auto_end_btn.cget("state")) == "normal"
        assert str(panel.auto_start_btn.cget("state")) == "disabled"

    def test_driver_only_options_inert_with_caption(self, panel):
        assert str(panel.clear_logs_btn.cget("state")) == "disabled"
        assert str(panel.parallel_btn.cget("state")) == "disabled"
        assert "(driver only)" in _descendant_texts(panel)


class TestDrivenPanelState:
    """Driver launch: inherited values visible but fully locked."""

    @pytest.fixture
    @staticmethod
    def panel(parent):
        _, controls, _ = _build(parent, driver_locked=True)
        return controls["controls_panel"]

    def test_source_locked(self, panel):
        assert str(panel.source_entry.cget("state")) == "disabled"
        assert panel.browse_btn is not None
        assert str(panel.browse_btn.cget("state")) == "disabled"

    def test_mode_and_checkbuttons_locked(self, panel):
        assert str(panel.mode_combo.cget("state")) == "disabled"
        assert str(panel.auto_start_btn.cget("state")) == "disabled"
        assert str(panel.auto_end_btn.cget("state")) == "disabled"


class TestLegacyRowsRemoved:
    """The old folder row and mode selector must not coexist with the panel."""

    def test_no_duplicate_folder_or_mode_labels(self, parent):
        # Build inside a fresh container so the widget walk is not
        # polluted by panels created by earlier tests on the shared root.
        container = _container(parent)
        _build(container)
        texts = _descendant_texts(container)
        assert texts.count("Source Music Directory:") == 1
        assert "Music Directory:" not in texts
        assert "Select Mode:" not in texts


class TestLosslessGainCheckbox:
    """apply_lossless_gain_var checkbox renders and binds correctly."""

    def test_checkbox_present_when_var_provided(self, parent):
        container = _container(parent)
        _, controls, _ = _build(container)
        texts = _descendant_texts(container)
        assert any("losslessly" in t.lower() for t in texts)

    def test_checkbox_not_present_when_var_none(self, parent):
        container = _container(parent)
        setup_tab.build(
            container,
            folder_path=tk.StringVar(master=parent),
            target_lufs=tk.StringVar(master=parent),
            run_mode=tk.StringVar(master=parent),
            auto_start_var=tk.BooleanVar(master=parent),
            auto_end_var=tk.BooleanVar(master=parent),
            clear_logs_var=tk.BooleanVar(master=parent),
            parallel_var=tk.BooleanVar(master=parent),
            apply_lossless_gain_var=None,
            on_browse=lambda: None,
            on_start=lambda: None,
        )
        texts = _descendant_texts(container)
        assert not any("losslessly" in t.lower() for t in texts)


class TestDriverOnlyMirrorState:
    """Clear Logs / Parallel checkboxes mirror driver state, stay inert."""

    def test_mirror_vars_bound_and_disabled(self, parent) -> None:
        kwargs, controls, _ = _build(parent, driver_locked=True)
        panel = controls["controls_panel"]
        assert str(panel.clear_logs_btn.cget("state")) == "disabled"
        assert str(panel.parallel_btn.cget("state")) == "disabled"

        # Raw Tcl query — cget("variable") is version-specific on 3.14.
        assert parent.tk.eval(str(panel.clear_logs_btn) + " cget -variable") == str(
            kwargs["clear_logs_var"]
        )
        assert parent.tk.eval(str(panel.parallel_btn) + " cget -variable") == str(
            kwargs["parallel_var"]
        )


class TestTagModeChoice:
    """The Tag format combobox selects auto, ReplayGain or R128 (WP-11)."""

    def test_combobox_is_shown_and_bound(self, parent) -> None:
        from tkinter import ttk

        kwargs, controls, _callbacks = _build(parent)
        frame = controls["controls_panel"].master
        combos = [child for child in _walk(frame) if isinstance(child, ttk.Combobox)]
        tag_combos = [
            combo
            for combo in combos
            if str(combo.cget("textvariable")) == str(kwargs["tag_mode"])
        ]
        assert len(tag_combos) == 1
        combo = tag_combos[0]
        assert tuple(combo["values"]) == ("Auto", "ReplayGain", "R128")
        assert str(combo.cget("state")) == "readonly"
        assert kwargs["tag_mode"].get() == "Auto"

    def test_tag_format_sits_between_target_and_mp3_gain(self, parent) -> None:
        container = _container(parent)
        _build(container)
        texts = _descendant_texts(container)
        assert texts.index("Target LUFS Level:") < texts.index("Tag format:")
        assert texts.index("Tag format:") < texts.index(
            "Apply track gain losslessly to MP3 files"
        )

    @pytest.mark.parametrize(
        ("mode", "label"),
        [("auto", "Auto"), ("replaygain", "ReplayGain"), ("r128", "R128")],
    )
    def test_label_and_argument_mapping(self, mode, label) -> None:
        assert setup_tab.tag_mode_label(mode) == label
        assert setup_tab.tag_mode_argument(label) == mode
        assert setup_tab.tag_mode_argument("unknown") == "auto"
        assert setup_tab.tag_mode_label("unknown") == "Auto"


class TestRecursiveSwitch:
    """The *Include subfolders* switch binds the run's scan scope (REC-2)."""

    def test_switch_is_shown_and_bound(self, parent) -> None:
        kwargs, controls, _callbacks = _build(parent)
        texts = _descendant_texts(controls["controls_panel"].master)
        frame = controls["controls_panel"].master

        buttons = [
            child
            for child in _walk(frame)
            if isinstance(child, tk.Checkbutton)
            and str(child.cget("text")) == "Include subfolders"
        ]
        assert len(buttons) == 1
        assert str(buttons[0].cget("variable")) == str(kwargs["recursive"])
        assert "Include subfolders" in texts


class TestSharedParameterRows:
    """W3-2: the window rows come from the shared ReplayGain parameters."""

    def test_target_lufs_row_has_the_canonical_label_stops_and_span(
        self, parent
    ) -> None:
        from replaygain_analyzer.core import parameters

        container = _container(parent)
        kwargs, controls, _ = _build(container)
        frame = controls["controls_panel"].master
        texts = _descendant_texts(container)
        assert texts.count("Target LUFS Level:") == 1
        assert "Reference LUFS:" not in texts
        assert parameters.TARGET_LUFS_RANGE_TEXT in texts

        scale = next(child for child in _walk(frame) if isinstance(child, tk.Scale))
        assert str(scale.cget("variable")) != str(kwargs["target_lufs"])
        assert getattr(scale, "_bound_stored_variable", None) is kwargs["target_lufs"]
        assert tuple(float(scale.cget(key)) for key in ("from", "to")) == (0.0, 4.0)
        assert float(scale.cget("resolution")) == 1.0
        assert kwargs["target_lufs"].get() == "-16.0"
        block = scale.master.master
        value_label = block.winfo_children()[0]
        assert isinstance(value_label, tk.Label)
        shown = value_label.cget("textvariable")
        assert str(container.getvar(str(shown))) == "-16.0"

        container.tk.call(scale.cget("command"), "4")
        assert kwargs["target_lufs"].get() == "-23.0"
        assert str(container.getvar(str(shown))) == "-23.0"

    def test_lossless_switch_uses_the_shared_label(self, parent) -> None:
        from replaygain_analyzer.core import parameters

        container = _container(parent)
        kwargs, controls, _ = _build(container)
        buttons = [
            child
            for child in _walk(controls["controls_panel"].master)
            if isinstance(child, tk.Checkbutton)
            and str(child.cget("text")) == parameters.APPLY_GAIN.label
        ]
        assert len(buttons) == 1
        assert str(buttons[0].cget("variable")) == str(
            kwargs["apply_lossless_gain_var"]
        )
