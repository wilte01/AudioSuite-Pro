"""Tests for the Waveform Editor control panel.

Changed in 3.6.0: new tests for the Waveform Editor controls (WP-1).
Changed in 3.7.0: locks the Fade curve and value fields above the buttons that
use them through visible pack/grid layout order (D43).
Changed in 4.1.0: covers the shared edit-script row and the Output group
(in-place switch, output folder, output format) and their order (W4-6).
"""

from __future__ import annotations

import tkinter
from collections.abc import Generator
from typing import Any

import pytest

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from tests.layout_order import layout_widgets
from tests.tk_cleanup import destroy_tk_tree
from waveform_editor.core.edit_script import FADE_CURVES
from waveform_editor.ui.controls import EditorControls, build_controls


@pytest.fixture()
def panel_parent(root: tkinter.Tk) -> Generator[tkinter.Toplevel, None, None]:
    top = tkinter.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


def _build(
    parent: tkinter.Toplevel, calls: list[str]
) -> tuple[EditorControls, dict[str, Any]]:
    def record(name: str) -> Any:
        return lambda: calls.append(name)

    variables: dict[str, Any] = {
        "path_var": tkinter.StringVar(value=""),
        "start_var": tkinter.StringVar(value=""),
        "end_var": tkinter.StringVar(value=""),
        "curve_var": tkinter.StringVar(value=FADE_CURVES[0]),
        "gain_var": tkinter.StringVar(value="-3"),
        "normalise_var": tkinter.StringVar(value="-1"),
        "script_var": tkinter.StringVar(value=""),
        "in_place_var": tkinter.BooleanVar(value=False),
        "output_dir_var": tkinter.StringVar(value=""),
        "output_format_var": tkinter.StringVar(value="auto"),
        "level_match_var": tkinter.BooleanVar(value=False),
        "playhead_var": tkinter.StringVar(value="Playhead: -"),
        "audition_var": tkinter.StringVar(value="Ready."),
    }
    callbacks = {
        "on_open": record("open"),
        "on_crop": record("crop"),
        "on_delete": record("delete"),
        "on_copy": record("copy"),
        "on_paste": record("paste"),
        "on_fade_in": record("fade_in"),
        "on_fade_out": record("fade_out"),
        "on_gain": record("gain"),
        "on_normalise": record("normalise"),
        "on_apply_script": record("apply_script"),
        "on_browse_output": record("browse_output"),
        "on_zoom_in": record("zoom_in"),
        "on_zoom_out": record("zoom_out"),
        "on_full_view": record("full_view"),
        "on_undo": record("undo"),
        "on_redo": record("redo"),
        "on_play": record("play"),
        "on_play_pointer": record("play_pointer"),
        "on_stop": record("stop"),
        "on_play_original": record("play_original"),
        "on_play_edited": record("play_edited"),
        "on_save_as": record("save_as"),
        "on_save_over": record("save_over"),
        "on_undo_save": record("undo_save"),
        "on_dry_run": record("dry_run"),
    }
    controls = build_controls(parent, **variables, **callbacks)
    return controls, variables


class TestControls:
    def test_initial_states_and_labels(self, panel_parent: tkinter.Toplevel) -> None:
        calls: list[str] = []
        controls, _variables = _build(panel_parent, calls)

        assert str(controls.open_button.cget("state")) == "normal"
        assert str(controls.path_entry.cget("state")) == "normal"
        assert str(controls.script_entry.cget("state")) == "normal"
        assert str(controls.level_match_check.cget("state")) == "normal"
        assert controls.curve_combo.cget("values") == FADE_CURVES
        assert str(controls.curve_combo.cget("state")) == "readonly"
        assert str(controls.in_place_check.cget("text")) == (
            "Rewrite source files in place"
        )
        assert str(controls.output_dir_browse_button.cget("text")) == "Browse"
        assert tuple(
            str(value) for value in controls.output_format_combo.cget("values")
        ) == ("auto", "wav", "flac")
        assert str(controls.output_format_combo.cget("state")) == "readonly"
        for widget in (
            controls.crop_button,
            controls.delete_button,
            controls.copy_button,
            controls.paste_button,
            controls.fade_in_button,
            controls.fade_out_button,
            controls.gain_button,
            controls.normalise_button,
            controls.apply_script_button,
            controls.zoom_in_button,
            controls.zoom_out_button,
            controls.full_view_button,
            controls.undo_button,
            controls.redo_button,
            controls.play_button,
            controls.play_pointer_button,
            controls.stop_button,
            controls.play_original_button,
            controls.play_edited_button,
            controls.save_as_button,
            controls.save_over_button,
            controls.undo_save_button,
            controls.dry_run_button,
        ):
            assert str(widget.cget("state")) == "disabled", widget.cget("text")

    def test_disabled_button_text_uses_theme_foregrounds(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, _variables = _build(panel_parent, calls)

        assert controls.crop_button.cget("disabledforeground") == styles.FG_SUB
        assert controls.open_button.cget("disabledforeground") == (
            styles.FG_ON_ACCENT_LOCKED
        )

    def test_guide_link_targets_the_overview(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        _controls, _variables = _build(panel_parent, calls)
        links = [
            widget
            for widget in panel_parent.winfo_children()[0].winfo_children()
            if isinstance(widget, GuideLink)
        ]
        assert len(links) == 1
        assert links[0].target_key == "waveform_editor.overview"

    def test_open_button_calls_its_callback(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, _variables = _build(panel_parent, calls)
        controls.open_button.invoke()
        assert calls == ["open"]

    def test_disabled_edit_buttons_do_nothing(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, _variables = _build(panel_parent, calls)
        controls.crop_button.invoke()
        controls.save_as_button.invoke()
        controls.play_button.invoke()
        assert calls == []

    def test_enabled_buttons_call_their_callbacks(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, _variables = _build(panel_parent, calls)
        controls.crop_button.config(state="normal")
        controls.save_as_button.config(state="normal")
        controls.play_button.config(state="normal")
        controls.crop_button.invoke()
        controls.save_as_button.invoke()
        controls.play_button.invoke()
        assert calls == ["crop", "save_as", "play"]

    def test_script_entry_uses_the_script_variable(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, variables = _build(panel_parent, calls)
        variables["script_var"].set("gain:-3")
        assert controls.script_entry.get() == "gain:-3"
        controls.apply_script_button.config(state="normal")
        controls.apply_script_button.invoke()
        assert calls == ["apply_script"]

    def test_edit_fields_precede_the_buttons_that_use_them(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        _build(panel_parent, calls)
        widgets = layout_widgets(panel_parent.winfo_children()[0])

        def index(text: str) -> int:
            return next(
                i
                for i, widget in enumerate(widgets)
                if "text" in widget.keys() and str(widget.cget("text")) == text
            )

        assert index("Fade curve") < index("Fade in")
        assert index("Fade curve") < index("Fade out")
        assert index("Gain (dB)") < index("Gain")
        assert index("Peak target (dBFS)") < index("Normalise")
        assert index("Edit script:") < index("Rewrite source files in place")
        assert index("Rewrite source files in place") < index(
            "Output folder (optional):"
        )
        assert index("Output folder (optional):") < index("Output format:")

    def test_output_controls_update_their_variables(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, variables = _build(panel_parent, calls)

        controls.in_place_check.invoke()
        assert variables["in_place_var"].get() is True
        controls.output_dir_browse_button.invoke()
        variables["output_dir_var"].set("D:/out")
        assert controls.output_dir_entry.get() == "D:/out"
        variables["output_format_var"].set("flac")
        assert controls.output_format_combo.get() == "flac"
        assert calls == ["browse_output"]

    def test_level_match_check_updates_its_variable(
        self, panel_parent: tkinter.Toplevel
    ) -> None:
        calls: list[str] = []
        controls, variables = _build(panel_parent, calls)
        controls.level_match_check.invoke()
        assert variables["level_match_var"].get() is True
