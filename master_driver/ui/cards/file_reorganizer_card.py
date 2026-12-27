"""Tag-Based File Reorganizer card for Master Driver UI.

Changed in 3.3.0: the output directory gains the shared Browse button, so the
destination is picked rather than typed.

Changed in 3.4.0: the card marks the output directory as required, the way the
Stem Separator card marks its own required fields, and the batch builder returns
an empty list for a blank folder, so the launch gate reports the step instead
of opening a window that stops with "No Destination".

Changed in 3.4.0: the required hint uses the shared self-wrapping caption and
hides once the output directory is filled.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).

Changed in 4.1.0: the card builds its four rows from the shared parameter
definitions and saves each value in the shared store, so its labels, action
choices and multi-line pattern boxes match the window (PLAN_2026-12-26 W2-2).
"""

import tkinter as tk
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import spec_multiline_row
from file_reorganizer.core import parameters
from file_reorganizer.utils import config as file_reorg_preferences
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_required_caption,
    add_spec_choice_row,
    build_card_shell,
)

_PREFERENCE_SAVERS: dict[str, Callable[[str], None]] = {
    "file_reorg_output_dir": file_reorg_preferences.save_dest_dir,
    "file_reorg_action": file_reorg_preferences.save_action,
    "file_reorg_specific_pattern": file_reorg_preferences.save_specific_pattern,
    "file_reorg_various_pattern": file_reorg_preferences.save_various_pattern,
}


def _watch_preference(name: str, variable: tk.Variable, *_args: object) -> None:
    """Save one card variable in the shared store when its trace fires."""
    _PREFERENCE_SAVERS[name](str(variable.get()))


def _persist_preferences(state: "AppState") -> None:
    """Save each shared value when the card changes it (D3).

    The four values live in the File Reorganizer's shared store, not in the
    driver's nested ``card_settings`` copy, so a fresh window opens on what
    the card last showed.

    Args:
        state: The Master Driver state holding the card variables.
    """
    for name in parameters.EXTERNAL_CARD_SETTINGS:
        variable = getattr(state, name)
        variable.trace_add("write", partial(_watch_preference, name, variable))


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "file_reorganizer.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        add_folder_row(
            body,
            state,
            parameters.DESTINATION_DIR.label,
            "file_reorg_output_dir",
            title=parameters.DESTINATION_DIR_DIALOG_TITLE,
            label_width=22,
        )

        add_required_caption(
            body,
            parameters.DESTINATION_REQUIRED,
            lambda: not state.file_reorg_output_dir.get().strip(),
            [state.file_reorg_output_dir],
        )

        add_spec_choice_row(
            body,
            state,
            parameters.ACTION,
            "file_reorg_action",
            label_width=22,
            combo_width=12,
            pady=1,
        )

        spec_multiline_row(
            body,
            parameters.SPECIFIC_PATTERN,
            state.file_reorg_specific_pattern,
            label_width=22,
            height=5,
            width=60,
        )

        spec_multiline_row(
            body,
            parameters.VARIOUS_PATTERN,
            state.file_reorg_various_pattern,
            label_width=22,
            height=5,
            width=60,
        )

        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Tag-Based File Reorganizer",
        toggle_var=state.module_toggles["file_reorganizer"],
        body_builder=_body,
    )
