"""Lyrics Manager card for Master Driver UI.

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch
(REC-2), built from the shared default.

Changed in 2.3.1: the card's three option Checkbuttons carry the full palette
(``fg``/``activeforeground``/``selectcolor``/``disabledforeground``), not just a
themed background, so their text follows a Dark or System(Dark) theme instead
of staying Tk's black default (PLAN_restoration_2026-10-31.md T-01).

Changed in 3.3.0: the scope switch leads the body, and the request timeout and
worker count are sliders drawn from the shared card controls, each showing its
current value above the track and its range to the right.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from master_driver.ui.cards._card_base import (
    add_check_slider_row,
    add_scope_row,
    add_slider_row,
    build_card_shell,
)

#: ``MAX_WORKERS_CEILING`` in ``audio_suite_shared.constants``.
_WORKERS_CEILING = 8


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "lyrics_recursive")

        tk.Label(
            body,
            text="Fetches synced and plain lyrics from online sources and embeds "
            "them into audio tags (synced with plain-text fallback).",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            wraplength=680,
            justify="left",
            anchor="w",
        ).pack(anchor="w", pady=(0, 6))

        r0 = tk.Frame(body, bg=styles.BG_WHITE)
        r0.pack(fill="x", pady=1)
        tk.Label(
            r0,
            text="Lyric Source:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r0,
            textvariable=state.lyrics_provider,
            width=16,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        add_slider_row(
            body,
            state,
            "Request Timeout (s):",
            "lyrics_request_timeout",
            from_=1,
            to=60,
            resolution=1,
        )

        tk.Checkbutton(
            body,
            variable=state.lyrics_skip_existing,
            text="Skip files that already have lyrics",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
        ).pack(anchor="w", pady=1)

        tk.Checkbutton(
            body,
            variable=state.lyrics_plain_fallback,
            text="Store plain lyrics when no synced lyrics are available",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            disabledforeground=styles.FG_SUB,
        ).pack(anchor="w", pady=1)

        add_check_slider_row(
            body,
            state,
            "Parallel Processing",
            "lyrics_parallel",
            "Workers:",
            "lyrics_workers",
            from_=1,
            to=_WORKERS_CEILING,
        )

    build_card_shell(
        parent,
        title="Lyrics Manager",
        toggle_var=state.module_toggles["lyrics_manager"],
        body_builder=_body,
    )
