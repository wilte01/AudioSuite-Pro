"""Shared checks for Quick Help buttons and section indexes.

Changed in 3.5.1: new helper for the remaining-windows Quick Help review. It
removes repeated Tk walks and window assertions from the window tests. Phase 5
adds ``guide_link_pairs`` for the Setup-tab Guide link checks.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterator

from audio_suite_shared.guide_links import quick_help_targets
from audio_suite_shared.ui_common import GuideLink


def iter_widgets(widget: tk.Misc) -> Iterator[tk.Misc]:
    """Yield *widget* and every widget below it."""
    yield widget
    for child in widget.winfo_children():
        yield from iter_widgets(child)


def guide_link_pairs(root: tk.Misc) -> list[tuple[str, str]]:
    """Return ``(target key, label)`` for every Guide link under *root*."""
    return [
        (widget.target_key, str(widget.cget("text")))
        for widget in iter_widgets(root)
        if isinstance(widget, GuideLink)
    ]


def buttons_by_text(root: tk.Misc) -> dict[str, tk.Button]:
    """Return every button under *root*, keyed by its text."""
    return {
        str(widget.cget("text")): widget
        for widget in iter_widgets(root)
        if isinstance(widget, tk.Button)
    }


def packed_button_labels(row: tk.Misc) -> list[str]:
    """Return a packed row's button labels in left-to-right order."""
    buttons = [child for child in row.winfo_children() if isinstance(child, tk.Button)]
    if buttons and str(buttons[0].pack_info().get("side")) == tk.RIGHT:
        buttons.reverse()
    return [str(button.cget("text")) for button in buttons]


def assert_quick_help_index(
    parent: tk.Misc,
    trigger: Callable[[], None],
    *,
    title: str,
    guide_file: str,
) -> None:
    """Open Quick Help from *parent* and check its index against the registry."""
    before = set(parent.winfo_children())
    trigger()
    windows = [
        child
        for child in parent.winfo_children()
        if child not in before and isinstance(child, tk.Toplevel)
    ]
    assert len(windows) == 1, "Quick Help did not open one window"
    window = windows[0]
    try:
        assert window.title() == f"{title} - Quick Help"
        links = [
            widget for widget in iter_widgets(window) if isinstance(widget, GuideLink)
        ]
        assert [(link.cget("text"), link.target_key) for link in links] == list(
            quick_help_targets(guide_file)
        )
    finally:
        window.destroy()
