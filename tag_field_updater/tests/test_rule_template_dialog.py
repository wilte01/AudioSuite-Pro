"""Tests for the rule-template editor dialog (WP-8).

Changed in 3.8.0: new module — add, update, reorder, save, reload and delete a
rule template through the dialog, with the shared config redirected.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Any

import pytest

from tag_field_updater.core.rule_templates import FieldRule
from tag_field_updater.ui.rule_template_dialog import RuleTemplateDialog


@pytest.fixture()
def saved(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    store: dict[str, Any] = {}
    monkeypatch.setattr(
        "audio_suite_shared.suite_config.load_value",
        lambda key, default: store.get(key, default),
    )
    monkeypatch.setattr(
        "audio_suite_shared.suite_config.save_value",
        lambda key, value: store.__setitem__(key, value),
    )
    return store


def test_add_update_reorder_save_and_reload(
    parent: tk.Frame, saved: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = RuleTemplateDialog(parent)
    try:
        dialog.template_var.set("Clean Genre")
        dialog.operation_var.set("Set Value")
        dialog.field_var.set("genre")
        dialog.value_var.set("Rock")
        dialog.add_rule()
        dialog.operation_var.set("Add Suffix")
        dialog.field_var.set("genre")
        dialog.value_var.set(" / Indie")
        dialog.add_rule()
        assert [rule.describe() for rule in dialog._rules] == [
            "set genre to 'Rock'",
            "suffix genre with '/ Indie'",
        ]

        # Reorder the second rule above the first.
        dialog.rule_tree.selection_set("2")
        dialog.move_rule(-1)
        assert dialog._rules[0].operation == "suffix"

        # Update the first rule's condition through the form.
        dialog.rule_tree.selection_set("1")
        dialog.operation_var.set("Set Value")
        dialog.field_var.set("genre")
        dialog.value_var.set("Pop")
        dialog.condition_var.set("Field is empty")
        dialog.update_rule()
        assert dialog._rules[0].condition.kind == "field_is_empty"

        assert dialog.save_template() is True
        stored = saved["tag_field_updater_rule_templates"]
        assert "Clean Genre" in stored

        reloaded = RuleTemplateDialog(parent)
        try:
            assert reloaded.saved_names() == ["Clean Genre"]
            reloaded.saved_var.set("Clean Genre")
            reloaded.load_selected()
            assert reloaded.template_var.get() == "Clean Genre"
            assert len(reloaded._rules) == 2
            assert reloaded._rules[0].field == "genre"
        finally:
            reloaded.destroy()
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


def test_invalid_rule_shows_warning_and_is_not_added(
    parent: tk.Frame, saved: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    warnings: list[str] = []
    monkeypatch.setattr(
        messagebox,
        "showwarning",
        lambda _title, message, **_kwargs: warnings.append(message),
    )
    dialog = RuleTemplateDialog(parent)
    try:
        dialog.operation_var.set("Set Value")
        dialog.field_var.set("genre")
        dialog.value_var.set("")
        dialog.add_rule()
        assert dialog._rules == []
        assert warnings and "needs a value" in warnings[0]

        dialog.condition_var.set("Field matches regex")
        dialog.value_var.set("Rock")
        dialog.condition_value_var.set("[")
        dialog.add_rule()
        assert dialog._rules == []
        assert "Invalid regular expression" in warnings[-1]
    finally:
        dialog.destroy()


def test_delete_template_removes_it_after_confirmation(
    parent: tk.Frame, saved: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = RuleTemplateDialog(parent)
    try:
        dialog.template_var.set("Old")
        dialog._rules = [FieldRule("set", "genre", "Rock")]
        assert dialog.save_template() is True
        monkeypatch.setattr(messagebox, "askyesno", lambda *_args, **_kwargs: True)
        assert dialog.delete_template() is True
        assert saved["tag_field_updater_rule_templates"] == {}
        assert dialog.saved_names() == []
    finally:
        dialog.destroy()


def test_remove_and_move_need_a_selection(
    parent: tk.Frame, saved: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    warnings: list[str] = []
    monkeypatch.setattr(
        messagebox,
        "showwarning",
        lambda _title, message, **_kwargs: warnings.append(message),
    )
    dialog = RuleTemplateDialog(parent)
    try:
        dialog._rules = [
            FieldRule("set", "genre", "Rock"),
            FieldRule("set", "genre", "Pop"),
        ]
        dialog._rebuild_tree()
        dialog.remove_rule()
        assert len(dialog._rules) == 2
        assert warnings and "Select a rule" in warnings[0]
        dialog.move_rule(1)  # no selection: no-op
        dialog.rule_tree.selection_set("2")
        dialog.move_rule(1)  # already last: no-op
        assert dialog._rules[0].value == "Rock"
    finally:
        dialog.destroy()
