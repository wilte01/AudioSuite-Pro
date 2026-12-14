"""
master_driver/ui/cards/album_art_normalizer_card.py

Changed in 3.2.0: the card carries the batch's *Include subfolders*
switch (REC-2), built from the shared default.

Changed in 3.3.0: the scope switch leads the body, above the description and
the tool's own options.  The Target Size drop-down is a slider over the same
four stops the window's own slider offers, read from the shared size list.

Changed in 3.4.0: the size row and the caption carry the window's own words, so
the card and the window describe one setting.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared.constants import ART_EMBED_SIZE_TEXT
from master_driver.ui.cards._card_base import (
    CardCaption,
    CardChoiceSliderRow,
    SimpleCardSpec,
    build_simple_card,
)

_ALBUM_ART_NORM_SPEC = SimpleCardSpec(
    toggle="module_toggles:album_art_normalizer",
    title="Album Art Normalizer",
    scope_attr="art_normalizer_recursive",
    description=("Centre-crops and resizes embedded artwork to a standard resolution."),
    rows=(
        CardChoiceSliderRow(
            label="Embedded Image Resolution",
            var_attr="art_normalizer_size",
            choices=ART_EMBED_SIZE_TEXT,
            range_text="600 to 1200 px",
        ),
        CardCaption(
            text=(
                "Artwork that does not match the chosen size will be "
                "centre-cropped and resized. folder.jpg (if present) is always "
                "normalised to 1000\u00d71000."
            ),
            pady=(4, 0),
        ),
        CardCaption(
            text="Note: Uses its own mode setting, not the Master Driver Mode option",
            amber=True,
            pady=(8, 0),
        ),
    ),
)


def build(parent: tk.Frame, state: "AppState") -> None:
    build_simple_card(parent, state, _ALBUM_ART_NORM_SPEC)
