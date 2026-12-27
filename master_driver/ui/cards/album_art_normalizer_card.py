"""master_driver/ui/cards/album_art_normalizer_card.py

Changed in 3.2.0: the card carries the batch's *Include subfolders*
switch (REC-2), built from the shared default.

Changed in 3.3.0: the scope switch leads the body, above the description and
the tool's own options.  The Target Size drop-down is a slider over the same
four stops the window's own slider offers, read from the shared size list.

Changed in 3.4.0: the size row and the caption carry the window's own words, so
the card and the window describe one setting.
Changed in 3.5.1: the moved artwork-rules caption becomes a Guide link to the
Image Processing Rules section (Phase 2). Phase 6 removes the description and
points the card's single Guide link at the Overview. The stale own-mode note
is removed because the tool uses the Master Driver Mode option.
Changed in 4.1.0: the scope switch and the resolution slider are built from
Album Art Normalizer's shared parameter definitions and shared rows, so the
card shows the window's labels and stops (`600×600`, `800×800`, `1000×1000`,
`1200×1200`), opens on `800×800` with the `600 to 1200 px` span, and saves the
stored pixel size and scope in the tool's shared store (W2-4).
"""

import tkinter as tk
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, Any

from album_art_normalizer.core import parameters
from album_art_normalizer.utils import config as art_normalizer_config
from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_slider_row,
    build_card_shell,
)

if TYPE_CHECKING:
    from ...state.app_state import AppState

#: Label column width shared with the standalone window's resolution row.
_LABEL_WIDTH = 28

_PREFERENCE_SAVERS: dict[str, Callable[[Any], None]] = {
    parameters.RECURSIVE_KEY: art_normalizer_config.save_recursive,
    parameters.RESOLUTION_KEY: art_normalizer_config.save_size,
}


def _watch_preference(name: str, variable: tk.Variable, *_args: object) -> None:
    """Save one card variable in the shared store when its trace fires."""
    _PREFERENCE_SAVERS[name](variable.get())


def _persist_preferences(state: "AppState") -> None:
    """Save each shared value when the card changes it (D3, W2-4).

    The two values live in Album Art Normalizer's shared store, not in the
    driver's nested ``card_settings`` copy, so a fresh window opens on what
    the card last showed and the other way round.

    Args:
        state: The Master Driver state holding the card variables.
    """
    state.art_normalizer_recursive.trace_add(
        "write",
        partial(
            _watch_preference,
            parameters.RECURSIVE_KEY,
            state.art_normalizer_recursive,
        ),
    )
    state.art_normalizer_size.trace_add(
        "write",
        partial(
            _watch_preference,
            parameters.RESOLUTION_KEY,
            state.art_normalizer_size,
        ),
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, parameters.RECURSIVE_KEY)
        GuideLink(
            body,
            "album_art_normalizer.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))
        add_spec_choice_slider_row(
            body,
            state,
            parameters.RESOLUTION,
            parameters.RESOLUTION_KEY,
            range_text=parameters.RESOLUTION_RANGE_TEXT,
            label_width=_LABEL_WIDTH,
        )
        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Album Art Normalizer",
        toggle_var=state.module_toggles["album_art_normalizer"],
        body_builder=_body,
    )
