# Changed in 2.3.1: the widget's text colours follow the suite theme instead of
# Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).
# Changed in 3.3.0: the card carries *Include subfolders*, bound to
# ``AppState.art_sync_recursive`` and appended to the card's argv as a pair;
# the scope switch leads the body.
# Changed in 3.3.0: the three numeric drop-downs are sliders over the same
# stops, read from the shared choice lists the tool's own tab offers.
"""Album Art Sync card for Master Driver UI."""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.constants import (
    ART_EMBED_SIZE_TEXT,
    ART_MATCH_THRESHOLD_CHOICES,
    ART_MIN_DIMENSION_CHOICES,
)
from master_driver.ui.cards._card_base import (
    add_choice_slider_row,
    add_discrete_slider_row,
    add_scope_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "art_sync_recursive")

        add_choice_slider_row(
            body,
            state,
            "Max Resolution",
            "art_res",
            ART_EMBED_SIZE_TEXT,
            range_text="600 to 1200 px",
        )
        add_discrete_slider_row(
            body,
            state,
            "Min Image Dimension (px)",
            "art_min_dim",
            [float(size) for size in ART_MIN_DIMENSION_CHOICES],
            value_format="{:.0f}",
        )
        add_discrete_slider_row(
            body,
            state,
            "Album Match Threshold",
            "art_match_threshold",
            list(ART_MATCH_THRESHOLD_CHOICES),
            value_format="{:.2f}",
        )

        # -- Purge toggle --
        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=1)
        tk.Checkbutton(
            r1,
            text="Purge existing artwork first",
            variable=state.art_purge,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

    build_card_shell(
        parent,
        title="Album Art Sync",
        toggle_var=state.module_toggles["art"],
        body_builder=_body,
    )
