"""Tag Editor card for Master Driver UI.

Changed in 3.5.1: the description becomes a Guide link to the Overview (Phase 6).
Changed in 4.1.0: the card keeps no parameter rows and carries the shared note
that Tag Editor has no batch settings and opens for interactive editing
(PLAN_2026-12-26_parameter_consistency.md W4-13).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import add_wrapping_caption, build_card_shell
from tag_editor.core import parameters as tag_parameters


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Tag Editor card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's toggle.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "tag_editor.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))
        add_wrapping_caption(body, tag_parameters.NO_BATCH_SETTINGS_NOTE, pady=(0, 0))

    build_card_shell(
        parent,
        title="Tag Editor",
        toggle_var=state.module_toggles["tag_editor"],
        body_builder=_body,
    )
