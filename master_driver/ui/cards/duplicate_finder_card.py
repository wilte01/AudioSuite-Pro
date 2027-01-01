# Changed in 2.6.0: adds the Exact matching control (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""duplicate_finder_card.py — Duplicate Finder module card.

Changed in 2.3.0: Duplicate Finder's Master Driver card (F-02).

Changed in 3.3.0: the similarity is a slider and the quarantine folder offers
the shared Browse button.

Changed in 3.4.0: the slider reads ``THRESHOLD_MIN``/``THRESHOLD_MAX`` from the
tool's core models, so the card offers the same range the window does.

Changed in 3.4.0: the quarantine row greys its caption, field and Browse button
for a disposition that does not use a folder, and a write trace keeps it in step
with every route that sets the disposition, not only the combobox event.
Changed in 3.7.0: Exact matching precedes the Similarity slider it governs
(D43).

Changed in 4.1.0: W4-8 uses the shared parameter rows, canonical labels and
captions, disposition greying and preference traces from
``duplicate_finder.ui.rows`` so the card matches the window (D1, D3, D6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from duplicate_finder.ui import rows
from master_driver.ui.cards._card_base import build_card_shell


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        rows.exact_mode_row(
            body,
            state.duplicate_exact_mode,
            label_width=26,
            combo_width=18,
            pady=1,
        )

        rows.threshold_row(
            body,
            state.duplicate_threshold,
            label_width=26,
            length=150,
        )

        rows.disposition_row(
            body,
            state.duplicate_disposition,
            label_width=26,
            combo_width=18,
            pady=(4, 1),
        )
        disposition_hint = rows.disposition_hint(body)

        (
            quarantine_entry,
            quarantine_browse,
            quarantine_caption,
        ) = rows.quarantine_row(
            body,
            state.duplicate_quarantine_dir,
            lambda: rows.browse_quarantine_folder(state.duplicate_quarantine_dir),
            label_width=26,
            entry_width=10,
            pady=(2, 0),
        )
        rows.quarantine_hint(body)
        rows.bind_disposition(
            state.duplicate_disposition,
            entry=quarantine_entry,
            browse=quarantine_browse,
            caption=quarantine_caption,
            hint=disposition_hint,
        )
        rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Duplicate Finder",
        toggle_var=state.module_toggles["duplicate_finder"],
        body_builder=_body,
    )
