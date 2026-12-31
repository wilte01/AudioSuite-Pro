"""Tests for the Audio Joiner rows shared by the window and the card.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any

import pytest

from audio_joiner.core import parameters
from audio_joiner.ui import rows as joiner_rows
from audio_joiner.utils import config as prefs
from audio_suite_shared import suite_config
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture()
def parent(root: tk.Tk) -> Any:
    frame = tk.Frame(root)
    frame.pack()
    try:
        yield frame
    finally:
        destroy_tk_tree(frame)


class TestNameHelpers:
    def test_names_become_comma_separated_text(self) -> None:
        assert (
            joiner_rows.segment_names_text([" a.wav ", "", "b.wav", "  "])
            == "a.wav,b.wav"
        )

    def test_text_becomes_the_entry_names(self) -> None:
        assert joiner_rows.names_from_text(" b.wav, a.wav ,") == ["b.wav", "a.wav"]
        assert joiner_rows.names_from_text(None) == []

    def test_the_listbox_keeps_a_comma_name_whole(self, parent: tk.Frame) -> None:
        names = ["1-03 Johnny, Don't Do It.mp3", "1-04 Sand In My Face.mp3"]
        box = tk.Listbox(parent)
        joiner_rows.sync_listbox(box, names)

        assert joiner_rows.read_listbox(box) == names

    def test_syncing_an_unchanged_list_keeps_the_selection(
        self, parent: tk.Frame
    ) -> None:
        box = tk.Listbox(parent)
        joiner_rows.sync_listbox(box, ["a.wav", "b.wav"])
        box.selection_set(1)

        joiner_rows.sync_listbox(box, ["a.wav", "b.wav"])

        assert box.curselection() == (1,)


class TestSharedRows:
    def test_the_segment_row_shows_the_shared_caption_height_and_scrollbar(
        self, parent: tk.Frame
    ) -> None:
        row, box = joiner_rows.segments_row(parent, label_width=24, height=7)
        label = next(
            child for child in row.winfo_children() if isinstance(child, tk.Label)
        )
        scroll = next(
            child for child in row.winfo_children() if isinstance(child, ttk.Scrollbar)
        )

        assert str(label.cget("text")) == "Segments:"
        assert int(label.cget("width")) == 24
        assert int(box.cget("height")) == 7
        assert str(box.cget("yscrollcommand")) != ""
        assert str(scroll.cget("command")) != ""

    def test_the_scrollbar_moves_a_long_segment_list(self, parent: tk.Frame) -> None:
        _row, box = joiner_rows.segments_row(parent, label_width=24, height=7)
        joiner_rows.sync_listbox(box, [f"{index}.wav" for index in range(12)])
        parent.update_idletasks()

        box.yview_moveto(1.0)
        parent.update_idletasks()

        assert box.yview()[1] == pytest.approx(1.0)

    def test_the_output_row_shows_the_shared_caption_and_browse(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(parent, value="")
        entry, button, label = joiner_rows.output_row(
            parent, var, lambda: None, label_width=24
        )

        assert str(label.cget("text")) == "Output file (optional):"
        assert int(label.cget("width")) == 24
        assert str(button.cget("text")) == "Browse"
        assert entry.cget("textvariable") == str(var)

    def test_the_stream_copy_switch_shows_the_full_caption(self, parent) -> None:
        var = tk.BooleanVar(parent, value=True)
        button = joiner_rows.stream_copy_switch(parent, var)

        assert str(button.cget("text")) == parameters.COPY.label
        assert str(button.cget("variable")) == str(var)

    def test_the_button_row_returns_its_buttons_in_order(self, parent) -> None:
        clicked: list[str] = []
        buttons = joiner_rows.button_row(
            parent,
            (
                ("Move up", lambda: clicked.append("up")),
                ("Move down", lambda: clicked.append("down")),
                ("Reload", lambda: clicked.append("reload")),
            ),
        )

        assert list(buttons) == ["Move up", "Move down", "Reload"]
        buttons["Reload"].invoke()
        assert clicked == ["reload"]


class TestSegmentEditor:
    @staticmethod
    def _editor(parent: tk.Frame):
        names = ["a.wav", "b.wav"]
        applied: list[list[str]] = []
        rescans: list[list[str]] = []
        cleared: list[bool] = []
        folder = [""]
        rescan_names = [["a.wav", "b.wav"]]

        def apply_order(order: list[str]) -> None:
            applied.append(list(order))
            names[:] = order
            joiner_rows.sync_listbox(editor.listbox, order)

        def rescan(order: list[str]) -> list[str]:
            rescans.append(list(order))
            return list(rescan_names[0])

        def clear() -> None:
            cleared.append(True)
            names.clear()
            joiner_rows.sync_listbox(editor.listbox, [])

        editor = joiner_rows.SegmentEditor(
            parent,
            folder=lambda: folder[0],
            names=lambda: list(names),
            apply_order=apply_order,
            rescan=rescan,
            clear=clear,
        )
        joiner_rows.sync_listbox(editor.listbox, names)
        return editor, folder, rescan_names, applied, rescans, cleared

    def test_the_editor_builds_the_three_buttons_in_order(
        self, parent: tk.Frame
    ) -> None:
        editor, *_ = self._editor(parent)

        assert list(editor.buttons) == ["Move up", "Move down", "Reload"]

    def test_move_down_swaps_and_keeps_the_selection(self, parent: tk.Frame) -> None:
        editor, _folder, _rescan_names, applied, _rescans, _cleared = self._editor(
            parent
        )
        editor.listbox.selection_set(0)

        editor.buttons["Move down"].invoke()

        assert applied == [["b.wav", "a.wav"]]
        assert joiner_rows.read_listbox(editor.listbox) == ["b.wav", "a.wav"]
        assert editor.listbox.curselection() == (1,)

    def test_move_up_swaps_and_keeps_the_selection(self, parent: tk.Frame) -> None:
        editor, _folder, _rescan_names, applied, _rescans, _cleared = self._editor(
            parent
        )
        editor.listbox.selection_set(1)

        assert editor.move(-1) is True

        assert applied == [["b.wav", "a.wav"]]
        assert editor.listbox.curselection() == (0,)

    def test_move_outside_the_list_or_without_a_selection_writes_nothing(
        self, parent: tk.Frame
    ) -> None:
        editor, _folder, _rescan_names, applied, _rescans, _cleared = self._editor(
            parent
        )

        assert editor.move(1) is False
        editor.listbox.selection_set(0)
        assert editor.move(-1) is False
        editor.listbox.selection_clear(0, tk.END)
        editor.listbox.selection_set(1)
        assert editor.move(1) is False

        assert applied == []

    def test_reload_passes_the_kept_order_and_writes_the_full_list(
        self, parent: tk.Frame, tmp_path: Path
    ) -> None:
        editor, folder, rescan_names, applied, rescans, cleared = self._editor(parent)
        folder[0] = str(tmp_path)
        rescan_names[0] = ["b.wav", "a.wav"]

        assert editor.reload() is True

        assert rescans == [["a.wav", "b.wav"]]
        assert applied == [["b.wav", "a.wav"]]
        assert cleared == []
        assert joiner_rows.read_listbox(editor.listbox) == ["b.wav", "a.wav"]

    def test_reload_for_a_missing_folder_clears_without_saving(
        self, parent: tk.Frame, tmp_path: Path
    ) -> None:
        editor, folder, _rescan_names, applied, rescans, cleared = self._editor(parent)
        folder[0] = str(tmp_path / "missing")

        assert editor.reload() is False

        assert rescans == []
        assert applied == []
        assert cleared == [True]
        assert joiner_rows.read_listbox(editor.listbox) == []

    def test_reload_with_no_names_clears_without_saving(
        self, parent: tk.Frame, tmp_path: Path
    ) -> None:
        editor, folder, rescan_names, applied, _rescans, cleared = self._editor(parent)
        folder[0] = str(tmp_path)
        rescan_names[0] = []

        assert editor.reload() is False

        assert applied == []
        assert cleared == [True]
        assert joiner_rows.read_listbox(editor.listbox) == []


class TestBrowseDialog:
    def test_the_dialog_uses_the_shared_title_extension_and_filters(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            joiner_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "picked.wav",
        )

        chosen = joiner_rows.browse_output_dialog("D:/Music", "start.wav")

        assert chosen == "picked.wav"
        assert calls[-1] == {
            "title": parameters.OUTPUT_DIALOG_TITLE,
            "initialdir": "D:/Music",
            "initialfile": "start.wav",
            "defaultextension": parameters.OUTPUT_DIALOG_EXTENSION,
            "filetypes": list(parameters.OUTPUT_DIALOG_FILETYPES),
        }


class TestPreferenceTraces:
    def test_the_window_trace_saves_each_setting_once(self, root: tk.Tk) -> None:
        target = type("Window", (), {})()
        target.order = tk.StringVar(root, value="")
        target.output_path = tk.StringVar(root, value="")
        target.gap_ms = tk.StringVar(root, value="0")
        target.crossfade_ms = tk.StringVar(root, value="0")
        target.copy_compatible = tk.BooleanVar(root, value=True)

        joiner_rows.trace_window_preferences(target)
        before = len(target.order.trace_info())
        joiner_rows.trace_window_preferences(target)
        assert len(target.order.trace_info()) == before

        target.order.set("b.wav,a.wav")
        target.output_path.set("out.wav")
        target.gap_ms.set("300")
        target.crossfade_ms.set("0")
        target.copy_compatible.set(False)

        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == "out.wav"
        assert prefs.load_gap_ms() == "300"
        assert prefs.load_copy() is False

    def test_the_card_trace_uses_the_state_variable_names(self, root: tk.Tk) -> None:
        target = type("State", (), {})()
        target.audio_joiner_order = tk.StringVar(root, value="")
        target.audio_joiner_output = tk.StringVar(root, value="")
        target.audio_joiner_gap_ms = tk.StringVar(root, value="0")
        target.audio_joiner_crossfade_ms = tk.StringVar(root, value="0")
        target.audio_joiner_copy = tk.BooleanVar(root, value=True)

        joiner_rows.trace_card_preferences(target)
        before = len(target.audio_joiner_order.trace_info())
        joiner_rows.trace_card_preferences(target)
        assert len(target.audio_joiner_order.trace_info()) == before

        target.audio_joiner_order.set("a.wav")
        assert prefs.load_order() == "a.wav"
