# Changed in 3.2.0: the card's sub-folder switch (REC-2), inside the card body.
"""channel_tools_card.py — Channel Tools module card.

Changed in 2.5.0: Channel Tools' Master Driver card (F-E6).

Changed in 3.3.0: the scope switch leads the body, and the stereo width is a
slider bounded by the percentage range the shared operation validator accepts.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import channel_ops, styles
from audio_suite_shared.exceptions import AudioConfigValueError
from channel_tools.core.models import ChannelSettings
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_slider_row,
    add_wrapping_caption,
    build_card_shell,
)


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "channel_tools_recursive")

        r0 = tk.Frame(body, bg=styles.BG_WHITE)
        r0.pack(fill="x", pady=1)
        tk.Label(
            r0,
            text="Channel rule:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=18,
            anchor="w",
        ).pack(side=tk.LEFT)
        operation_combo = ttk.Combobox(
            r0,
            textvariable=state.channel_tools_operation,
            values=list(channel_ops.OPERATION_IDS),
            state="readonly",
            width=18,
            font=styles.FONT_BODY,
        )
        operation_combo.pack(side=tk.LEFT, padx=6)

        add_slider_row(
            body,
            state,
            "Width % (stereo width):",
            "channel_tools_width",
            from_=channel_ops.MIN_WIDTH_PERCENT,
            to=channel_ops.MAX_WIDTH_PERCENT,
            resolution=5,
            label_width=18,
        )

        r2 = tk.Frame(body, bg=styles.BG_WHITE)
        r2.pack(fill="x", pady=1)
        tk.Label(
            r2,
            text="Source / invert side:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=18,
            anchor="w",
        ).pack(side=tk.LEFT)
        source_combo = ttk.Combobox(
            r2,
            textvariable=state.channel_tools_source_channel,
            values=["left", "right"],
            state="readonly",
            width=8,
            font=styles.FONT_BODY,
        )
        source_combo.pack(side=tk.LEFT, padx=4)
        invert_combo = ttk.Combobox(
            r2,
            textvariable=state.channel_tools_invert,
            values=["left", "right", "both"],
            state="readonly",
            width=8,
            font=styles.FONT_BODY,
        )
        invert_combo.pack(side=tk.LEFT, padx=4)

        # Changed in 3.3.1: the card says what the chosen rule does, the same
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
                rule_label.config(text="The width must be a number.")
                return
            except AudioConfigValueError as exc:
                rule_label.config(text=exc.message)
                return
            rule_label.config(text=settings.rule)

        for combo in (operation_combo, source_combo, invert_combo):
            combo.bind("<<ComboboxSelected>>", lambda _event: _refresh_rule())
        state.channel_tools_width.trace_add("write", lambda *_: _refresh_rule())
        _refresh_rule()

    build_card_shell(
        parent,
        title="Channel Tools",
        toggle_var=state.module_toggles["channel_tools"],
        body_builder=_body,
    )
