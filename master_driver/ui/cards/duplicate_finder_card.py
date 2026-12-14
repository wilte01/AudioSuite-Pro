# Changed in 2.6.0: adds the Exact matching control (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""duplicate_finder_card.py — Duplicate Finder module card.

Changed in 2.3.0: Duplicate Finder's Master Driver card (F-02).

Changed in 3.3.0: the similarity is a slider and the quarantine folder offers
the shared Browse button.

Changed in 3.3.1: the slider reads ``THRESHOLD_MIN``/``THRESHOLD_MAX`` from the
tool's core models, so the card offers the same range the window does.

Changed in 3.3.1: the quarantine row greys its caption, field and Browse button
for a disposition that does not use a folder, and a write trace keeps it in step
with every route that sets the disposition, not only the combobox event.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from duplicate_finder.core.disposition import (
    DEFAULT_DISPOSITION,
    DISPOSITIONS,
    LABELS,
    normalize,
)
from duplicate_finder.core.models import EXACT_MODES, THRESHOLD_MAX, THRESHOLD_MIN
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_slider_row,
    add_wrapping_caption,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_slider_row(
            body,
            state,
            f"Similarity ({THRESHOLD_MIN:.2f}\u2013{THRESHOLD_MAX:.2f}):",
            "duplicate_threshold",
            from_=THRESHOLD_MIN,
            to=THRESHOLD_MAX,
            resolution=0.01,
        )

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=(4, 1))
        tk.Label(
            r2,
            text="On duplicate:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r2,
            textvariable=state.duplicate_disposition,
            state="readonly",
            width=18,
            font=styles.FONT_BODY,
            values=DISPOSITIONS,
        ).pack(side=tk.LEFT, padx=6)

        # Changed in 3.3.1: the card explains the chosen disposition and greys
        # the quarantine folder when a run would not use it, exactly as the
        # standalone window's tab does through ``apply_disposition``.
        disposition_hint = add_wrapping_caption(
            body, LABELS[DEFAULT_DISPOSITION], pady=(0, 4)
        )

        r3 = tk.Frame(body, bg=styles.BG_WHITE)
        r3.pack(fill="x", pady=(4, 1))
        tk.Label(
            r3,
            text="Exact matching:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=26,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            r3,
            textvariable=state.duplicate_exact_mode,
            state="readonly",
            width=18,
            font=styles.FONT_BODY,
            values=EXACT_MODES,
        ).pack(side=tk.LEFT, padx=6)

        quarantine_entry, quarantine_browse = add_folder_row(
            body,
            state,
            "Quarantine folder (blank: default):",
            "duplicate_quarantine_dir",
            title="Select Quarantine Folder",
        )
        # The shared row packs one caption first, so this finds the row's label
        # without a second copy of the row.
        quarantine_caption = next(
            child
            for child in quarantine_entry.master.winfo_children()
            if isinstance(child, tk.Label)
        )

        def _apply_disposition(value: str) -> None:
            """Show what *value* does and grey the folder a run would not use.

            A disabled Tk entry keeps its white fill and its black caption, so
            the row also takes the read-only colours.  An empty white box that
            still looks editable is how a delete run appeared to have a
            quarantine folder the run ignores.
            """
            try:
                canonical = normalize(value)
            except ValueError:
                canonical = DEFAULT_DISPOSITION
            quarantine = canonical == DEFAULT_DISPOSITION
            face: Literal["normal", "disabled"] = "normal" if quarantine else "disabled"
            quarantine_entry.config(
                state=face,
                bg=styles.BG_WHITE if quarantine else styles.BG_READONLY,
                disabledbackground=styles.BG_READONLY,
                disabledforeground=styles.FG_SUB,
            )
            quarantine_browse.config(
                state=face,
                bg=styles.get_main() if quarantine else styles.BG_READONLY,
                disabledforeground=styles.FG_SUB,
            )
            quarantine_caption.config(
                fg=styles.FG_MAIN if quarantine else styles.FG_SUB
            )
            disposition_hint.config(text=LABELS[canonical])

        # One update route: the combobox sets the variable, and so does every
        # pre-fill, so the trace covers both.
        state.duplicate_disposition.trace_add(
            "write",
            lambda *_args: _apply_disposition(state.duplicate_disposition.get()),
        )
        _apply_disposition(state.duplicate_disposition.get())

    build_card_shell(
        parent,
        title="Duplicate Finder",
        toggle_var=state.module_toggles["duplicate_finder"],
        body_builder=_body,
    )
