"""Artwork Extractor card for Master Driver UI.

The card carries the three settings the batch step passes to the window: the
sidecar base name, whether an existing sidecar may be replaced, and whether
sub-folders are read. The extraction itself has no other setting, so the body
stays a caption plus those controls.

Changed in 2.6.0: new card — the Artwork Extractor's batch step.

Changed in 3.3.0: the scope switch leads the body, above the sidecar name and
the description.

Changed in 3.4.0: the replace switch carries the window's own wording, so the
card and the window name the same choice.
Changed in 3.5.1: the description becomes a Guide link to What Gets Written
(Phase 6).

Changed in 4.1.0: W4-10 uses the shared parameter rows and preference trace
from ``artwork_extractor.ui.rows`` so the card matches the window (D1, D3, D6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from artwork_extractor.ui import rows
from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    """Render the Artwork Extractor's toggle, options and caption.

    Args:
        parent: The card cell the window supplies.
        state: The driver's shared state.
    """

    def _body(body: tk.Frame) -> None:
        rows.include_subfolders_row(body, state.artwork_recursive)
        rows.sidecar_name_row(body, state.artwork_sidecar_name, entry_width=14)
        rows.force_row(body, state.artwork_force)

        GuideLink(
            body,
            "artwork_extractor.what_gets_written",
            text="Guide: What gets written",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=2)
        rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Artwork Extractor",
        toggle_var=state.module_toggles["artwork"],
        body_builder=_body,
    )
