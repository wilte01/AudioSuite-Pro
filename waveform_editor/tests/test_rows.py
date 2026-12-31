"""Tests for Waveform Editor controls shared by both surfaces.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-6).
The edit script row, in-place switch, output folder row, output format row,
validation caption and preference traces are shared by the window and the
Master Driver card.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Generator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import audio_suite_shared.suite_config as suite_config
from waveform_editor.core import parameters
from waveform_editor.ui import rows
from waveform_editor.utils import config as prefs


@pytest.fixture()
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Point the shared preference store at a scratch file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _texts(root_widget: tk.Misc) -> list[str]:
    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_texts(child))
    return texts


def _buttons(root_widget: tk.Misc) -> dict[str, tk.Button]:
    return {
        str(child.cget("text")): child
        for child in root_widget.winfo_children()
        if isinstance(child, tk.Button)
    }


class TestSharedRows:
    def test_edit_script_row_has_the_shared_label_and_optional_button(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="gain:-3")
        calls: list[str] = []
        entry, button = rows.edit_script_row(
            parent, var, on_apply=lambda: calls.append("apply")
        )

        assert entry.get() == "gain:-3"
        assert parameters.EDIT_SCRIPT.label in _texts(parent)
        assert button is not None
        assert str(button.cget("text")) == "Apply script"
        assert str(button.cget("state")) == "disabled"
        button.config(state="normal")
        button.invoke()
        assert calls == ["apply"]

    def test_card_edit_script_row_has_no_apply_button(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value="")
        entry, button = rows.edit_script_row(parent, var)

        assert entry.get() == ""
        assert button is None

    def test_in_place_switch_uses_the_shared_wording(self, parent: tk.Frame) -> None:
        var = tk.BooleanVar(master=parent, value=False)
        switch = rows.in_place_switch(parent, var)

        assert str(switch.cget("text")) == parameters.IN_PLACE.label
        switch.invoke()
        assert var.get() is True

    def test_output_row_shows_the_shared_label_and_browse(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="")
        calls: list[str] = []
        entry, button, label = rows.output_row(
            parent, var, lambda: calls.append("browse")
        )

        assert str(label.cget("text")) == parameters.OUTPUT_FOLDER.label
        var.set("D:/out")
        assert entry.get() == "D:/out"
        assert str(button.cget("text")) == "Browse"
        button.invoke()
        assert calls == ["browse"]

    def test_format_row_uses_the_shared_choices(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value="auto")
        combo = rows.format_row(parent, var)

        assert parameters.OUTPUT_FORMAT.label in _texts(parent)
        assert tuple(str(value) for value in combo.cget("values")) == (
            "auto",
            "wav",
            "flac",
        )

    def test_validation_caption_follows_the_shared_rule(self, parent: tk.Frame) -> None:
        edits = tk.StringVar(master=parent, value="")
        in_place = tk.BooleanVar(master=parent, value=False)
        output_dir = tk.StringVar(master=parent, value="")
        output_format = tk.StringVar(master=parent, value="auto")
        label = rows.validation_caption(
            parent,
            edits_var=edits,
            in_place_var=in_place,
            output_dir_var=output_dir,
            format_var=output_format,
            require_edits=False,
        )

        assert str(label.cget("text")) == ""
        edits.set("nope:0-1")
        assert "Unknown edit" in str(label.cget("text"))
        edits.set("gain:-3")
        assert str(label.cget("text")) == ""
        in_place.set(True)
        output_dir.set("D:/out")
        assert "output folder" in str(label.cget("text"))
        output_dir.set("")
        output_format.set("flac")
        assert "source format" in str(label.cget("text"))

        card_label = rows.validation_caption(
            parent,
            edits_var=edits,
            in_place_var=in_place,
            output_dir_var=output_dir,
            format_var=output_format,
            require_edits=True,
        )
        edits.set("")
        output_format.set("auto")
        in_place.set(False)
        assert "at least one edit" in str(card_label.cget("text"))


class TestSharedBrowse:
    def test_browse_uses_the_shared_title_and_leaves_cancel_alone(
        self,
        parent: tk.Frame,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        var = tk.StringVar(master=parent, value="")

        rows.browse_output_folder(var)

        assert calls[-1]["title"] == parameters.OUTPUT_DIALOG_TITLE
        assert calls[-1]["initialdir"] == ""
        assert var.get() == ""
        assert prefs.load_output_dir() == ""

    def test_browse_starts_beside_a_real_folder_and_sets_the_choice(
        self,
        parent: tk.Frame,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            rows.filedialog,
            "askdirectory",
            lambda **kwargs: str(tmp_path),
        )
        var = tk.StringVar(master=parent, value="")

        rows.browse_output_folder(var)

        assert var.get() == str(tmp_path)


class TestPreferenceTraces:
    def test_window_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        window = SimpleNamespace(
            script_var=tk.StringVar(master=parent, value=""),
            in_place_var=tk.BooleanVar(master=parent, value=False),
            output_dir_var=tk.StringVar(master=parent, value=""),
            output_format_var=tk.StringVar(master=parent, value="auto"),
        )
        rows.trace_window_preferences(window)
        count = len(window.script_var.trace_info())
        rows.trace_window_preferences(window)
        assert len(window.script_var.trace_info()) == count

        window.script_var.set("crop:0-1")
        window.in_place_var.set(True)
        window.output_dir_var.set("D:/window")
        window.output_format_var.set("flac")

        assert prefs.load_edits() == "crop:0-1"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/window"
        assert prefs.load_format() == "flac"

    def test_card_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        card = SimpleNamespace(
            waveform_edits=tk.StringVar(master=parent, value=""),
            waveform_in_place=tk.BooleanVar(master=parent, value=False),
            waveform_output_dir=tk.StringVar(master=parent, value=""),
            waveform_format=tk.StringVar(master=parent, value="auto"),
        )
        rows.trace_card_preferences(card)
        count = len(card.waveform_edits.trace_info())
        rows.trace_card_preferences(card)
        assert len(card.waveform_edits.trace_info()) == count

        card.waveform_edits.set("gain:-3")
        card.waveform_in_place.set(True)
        card.waveform_output_dir.set("D:/card")
        card.waveform_format.set("wav")

        assert prefs.load_edits() == "gain:-3"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/card"
        assert prefs.load_format() == "wav"
