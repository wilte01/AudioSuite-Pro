"""tests/test_ui_presets.py — the shared per-tool preset store.

``load_tool_preset`` / ``save_tool_preset`` / ``delete_tool_preset`` are what
the analyse-and-tag windows read and write, and the keys they build are the
ones those windows wrote before they moved onto ``SuiteApp``: a renamed key
would orphan every preset a user had saved.  These tests pin the keys and the
name-list behaviour, so the store has a lock of its own rather than riding on
one window's app tests.

Changed in 2.9.0: the store's own lock (C1 stage 2).
"""
# Changed in 3.3.1: locks the UX phase 1 change.

from __future__ import annotations

import json
import tkinter as tk
from tkinter import ttk
from typing import Any

import pytest

from audio_suite_shared import ui_presets


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Back ``suite_config`` with a dict for the duration of one test."""
    values: dict[str, Any] = {}

    def load_value(key: str, default: Any = None) -> Any:
        return values.get(key, default)

    def save_value(key: str, value: Any) -> None:
        values[key] = value

    monkeypatch.setattr("audio_suite_shared.suite_config.load_value", load_value)
    monkeypatch.setattr("audio_suite_shared.suite_config.save_value", save_value)
    return values


class TestLoadToolPreset:
    """A preset's settings come back as a dict, or not at all."""

    def test_returns_the_stored_settings(self, store: dict[str, Any]) -> None:
        store["lyrics_preset_Night Mix"] = json.dumps({"max_workers": 4})

        assert ui_presets.load_tool_preset("lyrics", "Night Mix") == {"max_workers": 4}

    def test_returns_none_when_the_preset_is_absent(
        self, store: dict[str, Any]
    ) -> None:
        assert ui_presets.load_tool_preset("lyrics", "Missing") is None

    def test_returns_none_for_unreadable_json(self, store: dict[str, Any]) -> None:
        store["lyrics_preset_Broken"] = "not json"

        assert ui_presets.load_tool_preset("lyrics", "Broken") is None

    def test_returns_none_when_the_payload_is_not_a_mapping(
        self, store: dict[str, Any]
    ) -> None:
        store["lyrics_preset_List"] = json.dumps(["a", "b"])

        assert ui_presets.load_tool_preset("lyrics", "List") is None


class TestSaveToolPreset:
    """Saving writes the settings and registers the name once."""

    def test_writes_the_settings_under_the_legacy_key(
        self, store: dict[str, Any]
    ) -> None:
        ui_presets.save_tool_preset("lyrics", "Night Mix", {"max_workers": 4})

        assert store["lyrics_preset_Night Mix"] == json.dumps({"max_workers": 4})
        assert store["lyrics_presets_list"] == json.dumps(["Night Mix"])

    def test_an_existing_name_is_not_duplicated(self, store: dict[str, Any]) -> None:
        store["lyrics_presets_list"] = json.dumps(["Night Mix"])

        ui_presets.save_tool_preset("lyrics", "Night Mix", {"max_workers": 2})

        assert store["lyrics_presets_list"] == json.dumps(["Night Mix"])

    def test_a_second_preset_is_appended(self, store: dict[str, Any]) -> None:
        store["lyrics_presets_list"] = json.dumps(["First"])

        ui_presets.save_tool_preset("lyrics", "Second", {"max_workers": 2})

        assert store["lyrics_presets_list"] == json.dumps(["First", "Second"])


class TestDeleteToolPreset:
    """Deleting unlists the preset and leaves its stored values alone."""

    def test_drops_the_name_from_the_list(self, store: dict[str, Any]) -> None:
        store["lyrics_presets_list"] = json.dumps(["A", "B"])
        store["lyrics_preset_A"] = json.dumps({"max_workers": 2})

        ui_presets.delete_tool_preset("lyrics", "A")

        assert store["lyrics_presets_list"] == json.dumps(["B"])
        # The values stay: a re-saved preset of the same name is not half-lost.
        assert store["lyrics_preset_A"] == json.dumps({"max_workers": 2})

    def test_an_unknown_name_leaves_the_list_unchanged(
        self, store: dict[str, Any]
    ) -> None:
        store["lyrics_presets_list"] = json.dumps(["A"])

        ui_presets.delete_tool_preset("lyrics", "Missing")

        assert store["lyrics_presets_list"] == json.dumps(["A"])


class TestTheKeysAreTheLegacyOnes:
    """A window's prefix is all that separates one tool's presets from another."""

    def test_the_bpm_prefix_reproduces_the_bpm_keys(
        self, store: dict[str, Any]
    ) -> None:
        ui_presets.save_tool_preset("bpm", "Fast", {"bpm_min": 120})

        assert store["bpm_preset_Fast"] == json.dumps({"bpm_min": 120})
        assert store["bpm_presets_list"] == json.dumps(["Fast"])
        assert ui_presets.load_tool_preset("bpm", "Fast") == {"bpm_min": 120}


class TestSavePresetDialog:
    """A blank name, an existing name and Cancel each say what happens.

    The dialog used to close on a blank name and overwrite a saved preset with
    no question (2026-12-10, phase 1).
    """

    @pytest.fixture(autouse=True)
    def _no_grab(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A hidden root cannot take a grab; the dialog only needs its buttons."""
        monkeypatch.setattr(tk.Toplevel, "grab_set", lambda self: None)

    def _combo(self, parent: tk.Frame) -> "ttk.Combobox":
        return ttk.Combobox(parent, values=["Night Mix"])

    def _dialog_of(self, combo: "ttk.Combobox") -> tk.Toplevel:
        root = combo.winfo_toplevel()
        dialogs = [
            child for child in root.winfo_children() if isinstance(child, tk.Toplevel)
        ]
        assert dialogs, "the dialog was not built"
        return dialogs[-1]

    def _button(self, dialog: tk.Toplevel, text: str) -> tk.Button:
        pending: list[tk.Misc] = [dialog]
        while pending:
            widget = pending.pop(0)
            if isinstance(widget, tk.Button) and widget.cget("text") == text:
                return widget
            pending.extend(widget.winfo_children())
        raise AssertionError(f"no {text} button")

    def test_a_blank_name_keeps_the_dialog_open(self, parent: tk.Frame) -> None:
        saved: list[str] = []
        combo = self._combo(parent)

        ui_presets.save_preset_dialog(combo, saved.append)
        dialog = self._dialog_of(combo)
        self._button(dialog, "Save").invoke()

        assert saved == []
        assert dialog.winfo_exists()
        dialog.destroy()

    def test_an_existing_name_asks_before_it_is_replaced(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        saved: list[str] = []
        combo = self._combo(parent)
        ui_presets.save_preset_dialog(combo, saved.append)
        dialog = self._dialog_of(combo)
        entry = next(
            widget for widget in dialog.winfo_children() if isinstance(widget, tk.Entry)
        )
        entry.insert(0, "Night Mix")
        monkeypatch.setattr("tkinter.messagebox.askyesno", lambda *a, **k: False)

        self._button(dialog, "Save").invoke()

        assert saved == []
        assert dialog.winfo_exists()
        dialog.destroy()

    def test_confirming_the_replace_saves_the_preset(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        saved: list[str] = []
        combo = self._combo(parent)
        ui_presets.save_preset_dialog(combo, saved.append)
        dialog = self._dialog_of(combo)
        entry = next(
            widget for widget in dialog.winfo_children() if isinstance(widget, tk.Entry)
        )
        entry.insert(0, "Night Mix")
        monkeypatch.setattr("tkinter.messagebox.askyesno", lambda *a, **k: True)

        self._button(dialog, "Save").invoke()

        assert saved == ["Night Mix"]
        assert combo.get() == "Night Mix"

    def test_cancel_saves_nothing(self, parent: tk.Frame) -> None:
        saved: list[str] = []
        combo = self._combo(parent)

        ui_presets.save_preset_dialog(combo, saved.append)
        dialog = self._dialog_of(combo)
        self._button(dialog, "Cancel").invoke()

        assert saved == []
        assert not dialog.winfo_exists()
