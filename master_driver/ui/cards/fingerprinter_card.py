"""Audio Fingerprinter card for Master Driver UI.

Changed in 1.2.0: adds the MusicBrainz enrichment and ISRC tag-write
toggles.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, above the description, and
the score threshold and analysis window are sliders bounded by the parser's own
accepted ranges.
Changed in 3.5.1: the description becomes a Guide link to the Overview, and the
ISRC switch keeps its control words without the parenthetical hint (Phase 6).
Changed in 3.7.0: the fpcalc Path row leads the options as in the window, and
the AcoustID API Key row follows the Lookup switch it serves (D43).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_slider_row,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "fingerprinter_recursive")

        GuideLink(
            body,
            "audio_fingerprinter.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        # Changed in 3.7.0: fpcalc Path comes first, mirroring the window (D43).
        r4 = tk.Frame(body, bg=styles.BG_WHITE)
        r4.pack(fill="x", pady=1)
        tk.Label(
            r4,
            text="fpcalc Path (optional):",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r4,
            textvariable=state.fingerprinter_fpcalc,
            width=20,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r0b = tk.Frame(body, bg=styles.BG_WHITE)
        r0b.pack(fill="x", pady=1)
        tk.Checkbutton(
            r0b,
            text="Lookup matches via AcoustID",
            variable=state.fingerprinter_lookup,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        # Changed in 3.7.0: the API key belongs to the lookup switch above it
        # (D43).
        r5 = tk.Frame(body, bg=styles.BG_WHITE)
        r5.pack(fill="x", pady=1)
        tk.Label(
            r5,
            text="AcoustID API Key:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        tk.Entry(
            r5,
            textvariable=state.fingerprinter_api_key,
            width=20,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=6)

        r1 = tk.Frame(body, bg=styles.BG_WHITE)
        r1.pack(fill="x", pady=1)
        tk.Checkbutton(
            r1,
            text="Write fingerprint tags to files",
            variable=state.fingerprinter_write_tags,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        r1b = tk.Frame(body, bg=styles.BG_WHITE)
        r1b.pack(fill="x", pady=1)
        tk.Checkbutton(
            r1b,
            text="Enrich matches from MusicBrainz (ISRCs, release facts)",
            variable=state.fingerprinter_musicbrainz,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        r1c = tk.Frame(body, bg=styles.BG_WHITE)
        r1c.pack(fill="x", pady=1)
        tk.Checkbutton(
            r1c,
            text="Write ISRC tags",
            variable=state.fingerprinter_write_isrc,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        add_slider_row(
            body,
            state,
            "Score Threshold:",
            "fingerprinter_threshold",
            from_=0.0,
            to=1.0,
            resolution=0.05,
        )
        add_slider_row(
            body,
            state,
            "Max Analysis Length (s):",
            "fingerprinter_max_length",
            from_=1,
            to=600,
            resolution=5,
        )

    build_card_shell(
        parent,
        title="Audio Fingerprinter",
        toggle_var=state.module_toggles["fingerprinter"],
        body_builder=_body,
    )
