"""Tests for the shared Discogs token window (D50).

Changed in 3.8.0: new module — stores, clears and cancels the Discogs token
through one shared window, without showing the token again.
"""

from __future__ import annotations

import tkinter as tk

import pytest

from audio_suite_shared import discogs_token_window as window_module
from audio_suite_shared.discogs_token_window import (
    CLEARED_ENV_MESSAGE,
    CLEARED_MESSAGE,
    SAVED_ENV_MESSAGE,
    SAVED_MESSAGE,
    ensure_discogs_token,
    open_discogs_token_window,
)
from audio_suite_shared.exceptions import AudioSuiteError


def _widgets(widget: tk.Misc) -> list[tk.Misc]:
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_widgets(child))
    return found


def _label_texts(dialog: tk.Toplevel) -> list[str]:
    return [
        str(widget.cget("text"))
        for widget in _widgets(dialog)
        if isinstance(widget, tk.Label)
    ]


def _button_texts(dialog: tk.Toplevel) -> set[str]:
    return {
        str(widget.cget("text"))
        for widget in _widgets(dialog)
        if isinstance(widget, tk.Button)
    }


@pytest.fixture(autouse=True)
def _isolate_token_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        window_module,
        "describe_discogs_token_state",
        lambda: "No Discogs token is stored yet.",
    )
    monkeypatch.setattr(window_module, "has_stored_discogs_token", lambda: False)
    monkeypatch.setattr(window_module, "discogs_token_env_active", lambda: False)
    monkeypatch.setattr(window_module, "load_discogs_token", lambda: "")


def test_window_shows_masked_entry_help_and_current_status(parent: tk.Frame) -> None:
    dialog = open_discogs_token_window(parent)
    try:
        assert dialog.title() == "Discogs API Token"
        assert str(dialog.entry.cget("show")) == "*"
        assert dialog.status_var.get() == "No Discogs token is stored yet."
        labels = _label_texts(dialog)
        assert any("free Discogs API token" in text for text in labels)
        assert _button_texts(dialog) == {"Save Token", "Cancel"}
        assert dialog.clear_button is None
    finally:
        if dialog.winfo_exists():
            dialog.close()


def test_save_strips_token_calls_callback_and_closes(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[str] = []
    changes: list[str] = []
    monkeypatch.setattr(
        window_module, "save_discogs_token", lambda token: saved.append(token)
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        dialog.entry.insert(0, "  SECRET-TOKEN  ")
        dialog.save_button.invoke()
    finally:
        if dialog.winfo_exists():
            dialog.close()
    assert saved == ["SECRET-TOKEN"]
    assert changes == [SAVED_MESSAGE]
    assert dialog.token_var.get() == ""
    assert not dialog.winfo_exists()


def test_save_with_env_active_reports_env_still_active(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    changes: list[str] = []
    monkeypatch.setattr(window_module, "save_discogs_token", lambda _token: None)
    monkeypatch.setattr(window_module, "discogs_token_env_active", lambda: True)
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        dialog.entry.insert(0, "SECRET-TOKEN")
        dialog.save_button.invoke()
    finally:
        if dialog.winfo_exists():
            dialog.close()
    assert changes == [SAVED_ENV_MESSAGE]


def test_blank_save_keeps_window_open_and_saves_nothing(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[str] = []
    changes: list[str] = []
    monkeypatch.setattr(
        window_module, "save_discogs_token", lambda token: saved.append(token)
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        dialog.entry.insert(0, "   ")
        dialog.save_button.invoke()
        assert dialog.winfo_exists()
        assert saved == []
        assert changes == []
        assert "Paste a Discogs API token" in dialog.hint_var.get()
    finally:
        if dialog.winfo_exists():
            dialog.close()


def test_clear_button_shown_for_stored_token_and_reports_clear(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    cleared: list[bool] = []
    changes: list[str] = []
    monkeypatch.setattr(window_module, "has_stored_discogs_token", lambda: True)
    monkeypatch.setattr(
        window_module, "clear_discogs_token", lambda: cleared.append(True)
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        assert "Clear Saved Token" in _button_texts(dialog)
        assert dialog.clear_button is not None
        dialog.clear_button.invoke()
    finally:
        if dialog.winfo_exists():
            dialog.close()
    assert cleared == [True]
    assert changes == [CLEARED_MESSAGE]
    assert not dialog.winfo_exists()


def test_clear_with_env_active_reports_env_still_active(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    cleared: list[bool] = []
    changes: list[str] = []
    monkeypatch.setattr(window_module, "has_stored_discogs_token", lambda: True)
    monkeypatch.setattr(window_module, "discogs_token_env_active", lambda: True)
    monkeypatch.setattr(
        window_module, "clear_discogs_token", lambda: cleared.append(True)
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        assert dialog.clear_button is not None
        dialog.clear_button.invoke()
    finally:
        if dialog.winfo_exists():
            dialog.close()
    assert cleared == [True]
    assert changes == [CLEARED_ENV_MESSAGE]


def test_clear_error_keeps_window_open_and_shows_message(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> None:
        raise AudioSuiteError("config is read-only")

    changes: list[str] = []
    monkeypatch.setattr(window_module, "has_stored_discogs_token", lambda: True)
    monkeypatch.setattr(window_module, "clear_discogs_token", fail)
    monkeypatch.setattr(
        window_module, "user_message_for", lambda exc: f"Could not clear: {exc}"
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        assert dialog.clear_button is not None
        dialog.clear_button.invoke()
        assert dialog.winfo_exists()
        assert changes == []
        assert dialog.hint_var.get() == "Could not clear: config is read-only"
    finally:
        if dialog.winfo_exists():
            dialog.close()


def test_cancel_clears_typed_secret_and_changes_nothing(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[str] = []
    cleared: list[bool] = []
    changes: list[str] = []
    monkeypatch.setattr(
        window_module, "save_discogs_token", lambda token: saved.append(token)
    )
    monkeypatch.setattr(
        window_module, "clear_discogs_token", lambda: cleared.append(True)
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        dialog.entry.insert(0, "SECRET-TOKEN")
        dialog.cancel_button.invoke()
        assert not dialog.winfo_exists()
    finally:
        if dialog.winfo_exists():
            dialog.close()
    assert dialog.token_var.get() == ""
    assert saved == []
    assert cleared == []
    assert changes == []


def test_save_error_keeps_window_open_and_shows_message(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_token: str) -> None:
        raise AudioSuiteError("config is read-only")

    changes: list[str] = []
    monkeypatch.setattr(window_module, "save_discogs_token", fail)
    monkeypatch.setattr(
        window_module,
        "user_message_for",
        lambda exc: f"Could not save: {exc} " + "details " * 30,
    )
    dialog = open_discogs_token_window(parent, on_change=changes.append)
    try:
        dialog.entry.insert(0, "SECRET-TOKEN")
        dialog.save_button.invoke()
        assert dialog.winfo_exists()
        assert changes == []
        hint = dialog.hint_var.get()
        assert hint.startswith("Could not save: config is read-only")
        assert "SECRET-TOKEN" not in hint
    finally:
        if dialog.winfo_exists():
            dialog.close()


def test_ensure_discogs_token_returns_true_when_already_loaded(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[object] = []
    monkeypatch.setattr(window_module, "load_discogs_token", lambda: "TOKEN-VALUE")
    monkeypatch.setattr(
        window_module,
        "open_discogs_token_window",
        lambda _parent, *, on_change=None: opened.append(on_change),
    )
    assert ensure_discogs_token(parent) is True
    assert opened == []


def test_ensure_discogs_token_opens_window_and_restarts_after_save(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = {"value": ""}
    events: list[str] = []
    opened: list[object] = []
    monkeypatch.setattr(window_module, "load_discogs_token", lambda: token["value"])
    monkeypatch.setattr(
        window_module,
        "open_discogs_token_window",
        lambda _parent, *, on_change=None: opened.append(on_change),
    )
    assert (
        ensure_discogs_token(
            parent,
            on_change=lambda message: events.append(f"change:{message}"),
            on_saved=lambda: events.append("saved"),
        )
        is False
    )
    assert len(opened) == 1
    on_change = opened[0]
    assert callable(on_change)
    on_change(CLEARED_MESSAGE)
    assert events == [f"change:{CLEARED_MESSAGE}"]
    token["value"] = "TOKEN-VALUE"
    events.clear()
    on_change(SAVED_MESSAGE)
    assert events == [f"change:{SAVED_MESSAGE}", "saved"]
