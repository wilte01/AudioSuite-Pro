# Changed in 4.1.0: the card rows come from Channel Tools' one parameter
# definition, matching the window's labels, order, choices, bounds and saved
# store (PLAN_2026-12-26_parameter_consistency.md CT-4, CT-5).
# Changed in 3.2.0: the card's sub-folder switch (REC-2), inside the card body.
"""channel_tools_card.py — Channel Tools module card.

Changed in 2.5.0: Channel Tools' Master Driver card (F-E6).

Changed in 3.3.0: the scope switch leads the body, and the stereo width is a
slider bounded by the percentage range the shared operation validator accepts.
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared.exceptions import AudioConfigValueError
from channel_tools.core import parameters
from channel_tools.core.models import ChannelSettings
from channel_tools.utils import config as channel_preferences
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_choice_row,
    add_spec_slider_row,
    add_wrapping_caption,
    build_card_shell,
)


def _persist_preferences(state: "AppState") -> None:
    """Save each shared choice when the card changes it (D3).

    The five values live in the tool's own shared store, not in the driver's
    nested ``card_settings`` copy, so a fresh window opens on what the card
    last showed.

    Args:
        state: The Master Driver state holding the card variables.
    """
    state.channel_tools_operation.trace_add(
        "write",
        lambda *_: channel_preferences.save_operation(
            str(state.channel_tools_operation.get())
        ),
    )
    state.channel_tools_width.trace_add(
        "write",
        lambda *_: channel_preferences.save_width(str(state.channel_tools_width.get())),
    )
    state.channel_tools_source_channel.trace_add(
        "write",
        lambda *_: channel_preferences.save_source_channel(
            str(state.channel_tools_source_channel.get())
        ),
    )
    state.channel_tools_invert.trace_add(
        "write",
        lambda *_: channel_preferences.save_invert_target(
            str(state.channel_tools_invert.get())
        ),
    )
    state.channel_tools_recursive.trace_add(
        "write",
        lambda *_: channel_preferences.save_recursive(
            bool(state.channel_tools_recursive.get())
        ),
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Channel Tools card into *parent*.

    Args:
        parent: The card container.
        state: The Master Driver state holding the card variables.
    """

    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, parameters.STATE_VARIABLES["recursive"])
        add_spec_choice_row(
            body,
            state,
            parameters.OPERATION,
            parameters.STATE_VARIABLES["operation"],
        )
        add_spec_slider_row(
            body,
            state,
            parameters.WIDTH,
            parameters.STATE_VARIABLES["width"],
            label_width=22,
        )
        add_spec_choice_row(
            body,
            state,
            parameters.SOURCE_CHANNEL,
            parameters.STATE_VARIABLES["source_channel"],
        )
        add_spec_choice_row(
            body,
            state,
            parameters.INVERT_TARGET,
            parameters.STATE_VARIABLES["invert_target"],
        )

        # Changed in 3.4.0: the card says what the chosen rule does, the same
        # sentence the standalone window shows, so a batch picked here is not
        # a set of ids with no description.
        rule_label = add_wrapping_caption(body, pady=(2, 4))

        def _refresh_rule() -> None:
            """Show the rule the card's widgets describe, or why they name none."""
            try:
                settings = ChannelSettings(
                    operation=state.channel_tools_operation.get(),
                    width_percent=float(
                        str(state.channel_tools_width.get()).strip() or "100"
                    ),
                    source_channel=state.channel_tools_source_channel.get(),
                    invert_target=state.channel_tools_invert.get(),
                )
            except ValueError:
                rule_label.config(text=parameters.WIDTH_NUMBER_MESSAGE)
                return
            except AudioConfigValueError as exc:
                rule_label.config(text=exc.message)
                return
            rule_label.config(text=settings.rule)

        for variable in (
            state.channel_tools_operation,
            state.channel_tools_width,
            state.channel_tools_source_channel,
            state.channel_tools_invert,
        ):
            variable.trace_add("write", lambda *_args: _refresh_rule())
        _persist_preferences(state)
        _refresh_rule()

    build_card_shell(
        parent,
        title="Channel Tools",
        toggle_var=state.module_toggles["channel_tools"],
        body_builder=_body,
    )
