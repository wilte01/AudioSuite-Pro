"""Tests for the Master Driver's UNDO tab.

Changed in 3.5.1: new file - the card is open, has no batch checkbox, keeps
both guide links and opens the Undo window once.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from audio_suite_shared.ui_common import GuideLink
from master_driver.state.app_state import AppState
from master_driver.ui import undo_tab


def _find(widget: tk.Misc, kind: type) -> list[Any]:
    found: list[Any] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_find(child, kind))
    return found


class TestUndoTab:
    def test_card_builder_stays_collapsed_by_default(self, parent, root) -> None:
        from master_driver.ui.cards import undo_tag_edits_card

        undo_tag_edits_card.build(parent, AppState(root), on_open=lambda: None)
        button = next(
            button
            for button in _find(parent, tk.Button)
            if str(button.cget("text")) == "Open Undo"
        )
        assert button.master.winfo_manager() == ""

    def test_card_is_open_and_has_no_module_checkbox(self, parent, root) -> None:
        undo_tab.build(parent, AppState(root), on_open=lambda: None)
        parent.update_idletasks()

        assert _find(parent, tk.Checkbutton) == []
        undo_buttons = [
            button
            for button in _find(parent, tk.Button)
            if str(button.cget("text")) == "Open Undo"
        ]
        assert len(undo_buttons) == 1
        # The body is packed because the card starts open on this tab.
        assert undo_buttons[0].master.winfo_manager() == "pack"

    def test_both_guide_links_are_present(self, parent, root) -> None:
        undo_tab.build(parent, AppState(root), on_open=lambda: None)
        links = _find(parent, GuideLink)
        assert {link.target_key for link in links} == {
            "master_driver.undo",
            "undo_tag_edits.overview",
        }

    def test_no_batch_launch_button_is_built(self, parent, root) -> None:
        undo_tab.build(parent, AppState(root), on_open=lambda: None)
        labels = [str(button.cget("text")) for button in _find(parent, tk.Button)]
        assert not any(label.startswith("LAUNCH") for label in labels)

    def test_open_undo_calls_the_callback_once(self, parent, root) -> None:
        calls: list[str] = []
        undo_tab.build(parent, AppState(root), on_open=lambda: calls.append("open"))
        button = next(
            button
            for button in _find(parent, tk.Button)
            if str(button.cget("text")) == "Open Undo"
        )
        button.invoke()
        assert calls == ["open"]
