"""Waveform Editor card for Master Driver UI.

Changed in 3.6.0: new card — edit-script, output folder, format and in-place
controls for the Waveform Editor (PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 3.7.0: the in-place switch precedes the output folder and format
fields it overrides (D43).
Changed in 4.1.0: every row comes from the shared Waveform Editor parameter
definition and rows, the interactive editor controls are declared window-only
in a card note, and every edit saves through the shared preference store when
the user changes it (PLAN_2026-12-26_parameter_consistency.md W4-6).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_wrapping_caption,
    build_card_shell,
)
from waveform_editor.core import parameters
from waveform_editor.ui import rows as waveform_rows


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Waveform Editor card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "waveform_editor.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        waveform_rows.edit_script_row(
            body,
            state.waveform_edits,
            label_width=26,
            pady=1,
        )
        waveform_rows.in_place_switch(
            body,
            state.waveform_in_place,
            pady=(4, 0),
        )
        waveform_rows.output_row(
            body,
            state.waveform_output_dir,
            lambda: waveform_rows.browse_output_folder(state.waveform_output_dir),
            label_width=26,
            pady=1,
        )
        waveform_rows.format_row(
            body,
            state.waveform_format,
            label_width=26,
            combo_width=12,
            pady=1,
        )
        waveform_rows.validation_caption(
            body,
            edits_var=state.waveform_edits,
            in_place_var=state.waveform_in_place,
            output_dir_var=state.waveform_output_dir,
            format_var=state.waveform_format,
            require_edits=True,
        )
        add_wrapping_caption(body, parameters.INTERACTIVE_NOTE, pady=(2, 4))
        waveform_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Waveform Editor",
        toggle_var=state.module_toggles["waveform_editor"],
        body_builder=_body,
    )
