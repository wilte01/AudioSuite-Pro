"""Tests for tag_field_updater.ui.rows shared control rows.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-3).
Locks the shared management rows, required hint, pattern editor, blank-fill
row, dry-run note, group loader and preference traces.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import pytest

from audio_suite_shared import styles, suite_config
from tag_field_updater.core import parameters
from tag_field_updater.ui import rows
from tag_field_updater.utils import config as prefs
from tag_field_updater.utils.config import ActionGroup


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Keep preference writes away from the developer's config."""
    path = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", path)
    monkeypatch.setattr(suite_config, "_LOCK_PATH", path.with_suffix(".json.lock"))
    suite_config._invalidate_cache()
    yield path
    suite_config._invalidate_cache()


def _texts(widget: tk.Misc) -> list[str]:
    """Return every Label text under *widget* in creation order."""
    found: list[str] = []

    def _walk(node: tk.Misc) -> None:
        for child in node.winfo_children():
            if isinstance(child, tk.Label):
                found.append(str(child.cget("text")))
            _walk(child)

    _walk(widget)
    return found


def _buttons(widget: tk.Misc) -> list[str]:
    """Return every ttk Button text under *widget* in creation order."""
    found: list[str] = []

    def _walk(node: tk.Misc) -> None:
        for child in node.winfo_children():
            if isinstance(child, ttk.Button):
                found.append(str(child.cget("text")))
            _walk(child)

    _walk(widget)
    return found


class TestManagementRows:
    def test_template_row_has_label_combo_and_edit(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value="")
        selected: list[str] = []
        edited: list[str] = []
        combo = rows.rule_template_row(
            parent,
            var,
            names=["Beta", "Alpha"],
            on_selected=lambda: selected.append("selected"),
            on_edit=lambda: edited.append("edit"),
        )
        frame = combo.master
        assert _texts(frame) == ["Rule template:"]
        assert tuple(combo.tk.splitlist(combo.cget("values"))) == (
            "Alpha",
            "Beta",
        )
        assert str(combo.cget("state")) == "readonly"
        assert _buttons(frame) == ["Edit..."]
        combo.event_generate("<<ComboboxSelected>>")
        next(
            button
            for button in frame.winfo_children()
            if isinstance(button, ttk.Button)
        ).invoke()
        assert selected == ["selected"]
        assert edited == ["edit"]

    def test_saved_group_row_has_label_combo_load_and_save(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="")
        calls: list[str] = []
        combo = rows.saved_group_row(
            parent,
            var,
            names=["Two", "One"],
            on_load=lambda: calls.append("load"),
            on_save=lambda: calls.append("save"),
        )
        frame = combo.master
        assert _texts(frame) == ["Saved group:"]
        assert tuple(combo.tk.splitlist(combo.cget("values"))) == ("One", "Two")
        assert _buttons(frame) == ["Load", "Save as..."]
        for button in frame.winfo_children():
            if isinstance(button, ttk.Button):
                button.invoke()
        assert calls == ["load", "save"]


class TestSourceControls:
    def test_filename_switch_uses_the_shared_label(self, parent: tk.Frame) -> None:
        var = tk.BooleanVar(master=parent, value=False)
        row, check = rows.filename_switch(parent, var)
        assert str(check.cget("text")) == "Tag from filenames"
        assert check.master is row

    def test_required_hint_hides_and_shows(self, parent: tk.Frame) -> None:
        mode = tk.BooleanVar(master=parent, value=False)
        patterns = tk.StringVar(master=parent, value=parameters.DEFAULT_PATTERNS_TEXT)
        label = rows.required_hint(parent, mode, patterns)
        assert str(label.cget("text")) == ""
        assert str(label.cget("fg")) == styles.COLOR_ERROR
        mode.set(True)
        patterns.set("")
        assert str(label.cget("text")) == parameters.REQUIRED_HINT
        patterns.set("%artist% - %title%")
        assert str(label.cget("text")) == ""
        patterns.set(" \n")
        assert str(label.cget("text")) == parameters.REQUIRED_HINT
        mode.set(False)
        assert str(label.cget("text")) == ""

    def test_pattern_editor_shares_text_and_scrolls(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value=parameters.DEFAULT_PATTERNS_TEXT)
        box = rows.pattern_editor(parent, var)
        assert box.get("1.0", "end-1c") == "\n".join(parameters.DEFAULT_PATTERNS)
        assert str(box.cget("wrap")) == "word"
        assert int(box.cget("height")) == 5
        assert int(box.cget("width")) == 60
        assert box.cget("yscrollcommand")
        assert any(
            isinstance(child, ttk.Scrollbar) for child in box.master.winfo_children()
        )
        assert _texts(box.master) == ["Filename patterns:"]
        var.set("one\ntwo")
        assert box.get("1.0", "end-1c") == "one\ntwo"
        box.delete("1.0", "end")
        box.insert("1.0", "typed")
        box.edit_modified(True)
        box.event_generate("<<Modified>>")
        assert var.get() == "typed"

    def test_destroyed_rows_detach_their_variable_traces(self) -> None:
        top = tk.Toplevel()
        errors: list[tuple[object, ...]] = []
        top.report_callback_exception = lambda *exc: errors.append(exc)
        try:
            frame = tk.Frame(top)
            frame.pack()
            mode = tk.BooleanVar(master=top, value=False)
            patterns = tk.StringVar(master=top, value="first")
            rows.required_hint(frame, mode, patterns)
            rows.pattern_editor(frame, patterns)
            top.update()
            frame.destroy()
            patterns.set("second")
            mode.set(True)
            top.update()
            assert errors == []
        finally:
            top.destroy()

    def test_blank_fill_row_and_dry_run_note_use_shared_wording(
        self, parent: tk.Frame
    ) -> None:
        var = tk.BooleanVar(master=parent, value=True)
        _row, check = rows.only_fill_blanks_row(parent, var)
        assert str(check.cget("text")) == "Only fill blank tags"
        note = rows.dry_run_note(parent)
        assert str(note.cget("text")) == parameters.DRY_RUN_NOTE


class TestGroupAndPreferenceHelpers:
    def test_loading_a_group_fills_both_sources(self, parent: tk.Frame) -> None:
        mode = tk.BooleanVar(master=parent, value=False)
        patterns = tk.StringVar(master=parent, value="old")
        fill = tk.BooleanVar(master=parent, value=True)
        template = tk.StringVar(master=parent, value="GenreClean")
        group = ActionGroup(
            "Bandcamp",
            ("%artist% - %title%", "%artist%_%title%"),
            only_fill_blanks=False,
        )

        rows.load_group_values(mode, patterns, fill, template, group)

        assert patterns.get() == "%artist% - %title%\n%artist%_%title%"
        assert fill.get() is False
        assert template.get() == ""
        assert mode.get() is True

    def test_save_group_saves_trimmed_lines_and_write_mode(self) -> None:
        saved = rows.save_group(
            "Bandcamp", " %artist% - %title% \n\n%track% %title% ", False
        )
        assert saved.name == "Bandcamp"
        assert saved.patterns == ("%artist% - %title%", "%track% %title%")
        assert saved.only_fill_blanks is False
        stored = prefs.get_action_group("Bandcamp")
        assert stored is not None
        assert stored.patterns == saved.patterns

    def test_trace_preferences_saves_once_and_can_be_owned(
        self, parent: tk.Frame
    ) -> None:
        owner = type("Owner", (), {})()
        patterns = tk.StringVar(master=parent, value="first")
        fill = tk.BooleanVar(master=parent, value=True)
        variables = {"patterns": patterns, "only_fill_blanks": fill}
        rows.trace_preferences(variables, owner=owner, flag="_traced")
        rows.trace_preferences(variables, owner=owner, flag="_traced")
        patterns.set(" second \n\n third ")
        assert prefs.load_patterns() == "second\nthird"
        fill.set(False)
        assert prefs.load_only_fill_blanks() is False
        assert owner._traced is True
