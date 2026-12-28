"""master_driver/ui/cards/cd_ripper_card.py

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.3.0: the output directory gains the shared Browse button, so the
destination is picked rather than typed.

Changed in 3.4.0: the card offers the level and the verification the standalone
window offers. The quality row is rebuilt from the chosen format's own
presets, the Verify Rips row lists the modes the ripper accepts, and both reach
the ripper as ``--quality`` and ``--verify``.

Changed in 3.4.0: the format combo reads the ripper's own format list, and one
quality slider follows a write trace on the format variable; its choices are
updated in place instead of rebuilding the row on every change.
Changed in 3.5.1: the description becomes a Guide link to the Overview
(Phase 6).

Changed in 3.8.0: adds Read Mode, Read Attempts and Test and Copy controls
(WP-9), keeps the same relative row order as the standalone window (Tracks
first, then output rows, then verification and read rows), uses the shared
Test and Copy label and dependency helpers, disables Read Attempts unless
Read Mode is Paranoid and keeps Test and Copy in step with Verify Rips.

Changed in 4.1.0: the rows are built from the shared parameter definitions, so
the labels, choices, order and row grouping match the standalone window; the
format combo shows the window's names while storing the CLI ids, each setting
is loaded from and saved to the shared store, and a card note names the
window-only controls (W2-3).
"""

import tkinter as tk
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import spec_text_row
from cd_ripper.core import cd_ripper_config, parameters
from cd_ripper.ui.rows import (
    bind_dependency_rows,
    bind_read_attempts_commit,
    quality_slider_row,
)
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_spec_choice_row,
    add_wrapping_caption,
    build_card_shell,
)

#: Label column width shared with the standalone window rows.
_LABEL_WIDTH = 22

_PREFERENCE_SAVERS: dict[str, Callable[[Any], None]] = {
    "cd_ripper_output_dir": cd_ripper_config.set_output_dir,
    "cd_ripper_format": cd_ripper_config.save_format,
    "cd_ripper_quality": cd_ripper_config.save_quality,
    "cd_ripper_verify": cd_ripper_config.save_verify,
    "cd_ripper_read_mode": cd_ripper_config.save_read_mode,
    "cd_ripper_read_attempts": cd_ripper_config.save_read_attempts,
    "cd_ripper_test_and_copy": cd_ripper_config.save_test_and_copy,
    "cd_ripper_tracks": cd_ripper_config.save_tracks,
    "cd_ripper_cue": cd_ripper_config.save_cue,
}


def _watch_preference(name: str, variable: tk.Variable, *_args: object) -> None:
    """Save one card variable in the shared store when its trace fires."""
    _PREFERENCE_SAVERS[name](variable.get())


def _persist_preferences(state: "AppState") -> None:
    """Save each shared value when the card changes it (D3, W2-3).

    The nine values live in the CD Ripper's shared store, not in the driver's
    nested ``card_settings`` copy, so a fresh window opens on what the card
    last showed.

    Args:
        state: The Master Driver state holding the card variables.
    """
    for name in parameters.EXTERNAL_CARD_SETTINGS:
        variable = getattr(state, name)
        variable.trace_add("write", partial(_watch_preference, name, variable))


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        row_pady = 3

        GuideLink(
            body,
            "cd_ripper.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, row_pady))

        # The track filter leads the card, mirroring the window's track list
        # before the output rows.
        spec_text_row(
            body,
            parameters.TRACKS,
            state.cd_ripper_tracks,
            label_width=_LABEL_WIDTH,
            entry_width=20,
            pady=row_pady,
        )
        add_wrapping_caption(body, parameters.TRACKS_HINT, pady=(0, row_pady))

        add_folder_row(
            body,
            state,
            parameters.OUTPUT_DIR.label,
            "cd_ripper_output_dir",
            title=parameters.OUTPUT_DIR_DIALOG_TITLE,
            label_width=_LABEL_WIDTH,
            pady=row_pady,
        )

        add_spec_choice_row(
            body,
            state,
            parameters.OUTPUT_FORMAT,
            "cd_ripper_format",
            label_width=_LABEL_WIDTH,
            combo_width=12,
            pady=row_pady,
        )

        # One quality slider the standalone window has. A format's levels
        # change with the format, so its choices are updated in place from the
        # chosen format's own presets (WAV has none, so it offers the one
        # Default the ripper then ignores).
        quality_slider_row(
            body,
            state.cd_ripper_format,
            state.cd_ripper_quality,
            label_width=_LABEL_WIDTH,
            length=180,
            pady=row_pady,
        )

        r_cue = tk.Frame(body, bg=styles.BG_WHITE)
        r_cue.pack(fill="x", pady=row_pady)
        tk.Checkbutton(
            r_cue,
            text=parameters.CUE.label,
            variable=state.cd_ripper_cue,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        add_spec_choice_row(
            body,
            state,
            parameters.VERIFY,
            "cd_ripper_verify",
            label_width=_LABEL_WIDTH,
            combo_width=14,
            pady=row_pady,
        )

        r_test = tk.Frame(body, bg=styles.BG_WHITE)
        r_test.pack(fill="x", pady=row_pady)
        tk.Checkbutton(
            r_test,
            text=parameters.TEST_AND_COPY.label,
            variable=state.cd_ripper_test_and_copy,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        add_spec_choice_row(
            body,
            state,
            parameters.READ_MODE,
            "cd_ripper_read_mode",
            label_width=_LABEL_WIDTH,
            combo_width=12,
            pady=row_pady,
        )

        attempts_entry = spec_text_row(
            body,
            parameters.READ_ATTEMPTS,
            state.cd_ripper_read_attempts,
            label_width=_LABEL_WIDTH,
            entry_width=4,
            pady=row_pady,
        )

        bind_dependency_rows(
            state.cd_ripper_verify,
            state.cd_ripper_test_and_copy,
            state.cd_ripper_read_mode,
            attempts_entry,
        )
        bind_read_attempts_commit(attempts_entry, state.cd_ripper_read_attempts)

        add_wrapping_caption(body, parameters.INTERACTIVE_NOTE, pady=(row_pady, 0))

        tk.Label(
            body,
            text="Note: Uses its own mode setting, not the Master Driver Mode option",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.AMBER,
        ).pack(anchor="w", pady=(row_pady, 0))

        _persist_preferences(state)

    build_card_shell(
        parent,
        title="CD Ripper",
        toggle_var=state.cd_ripper_toggle,
        body_builder=_body,
    )
