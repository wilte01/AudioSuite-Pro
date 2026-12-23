"""Tag Field Updater card for Master Driver UI.

Changed in 3.4.0: the card carries the window's Tag from Filenames block — the
mode switch, the pattern box and the only-fill-blanks choice — so a batch tags
the same fields from names a hand run does.

Changed in 3.4.0: the box holds several patterns, one per line, and a saved
action group fills it.  A single pattern could describe one naming convention
only, while the window tries each line in turn and reloads a saved set by name.

Changed in 3.4.0: a ticked filename source with an empty box says a pattern is
required, and the batch builder returns an empty list for that state, so the
launch gate reports the module instead of opening a window that warns.

Changed in 3.4.0: the required hint uses the shared self-wrapping caption and
hides until the filename source is ticked with an empty box.
Changed in 3.5.1: the description becomes a Guide link to the Overview, and the
pattern label keeps only its control words (Phase 6).
Changed in 3.7.0: the Saved group selector precedes the filename switch, pattern
box and blank-fill choice that it fills (D43).

Changed in 3.8.0: adds the Rule template selector; choosing one sends
``--template`` instead of the filename source (plan WP-8).
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import (
    add_required_caption,
    build_card_shell,
)
from tag_field_updater.utils import config as action_config


def _bind_pattern_box(box: tk.Text, state: "AppState") -> None:
    """Keep the pattern box and its state variable equal, whichever changes.

    The prefill route and the typing route write the same variable, so a batch
    sends what the box shows.  The re-entrancy flag stops one direction's write
    from bouncing back through the other.
    """
    syncing = [False]

    def _from_box(_event: object = None) -> None:
        if syncing[0]:
            return
        text = box.get("1.0", "end-1c")
        if text == state.tag_field_updater_patterns.get():
            return
        syncing[0] = True
        try:
            state.tag_field_updater_patterns.set(text)
        finally:
            syncing[0] = False

    def _from_var(*_args: object) -> None:
        if syncing[0]:
            return
        text = state.tag_field_updater_patterns.get()
        if box.get("1.0", "end-1c") == text:
            return
        syncing[0] = True
        try:
            box.delete("1.0", "end")
            box.insert("1.0", text)
            box.edit_modified(False)
        finally:
            syncing[0] = False

    def _on_modified(_event: object) -> None:
        if box.edit_modified():
            box.edit_modified(False)
            _from_box()

    box.bind("<<Modified>>", _on_modified)
    state.tag_field_updater_patterns.trace_add("write", _from_var)
    _from_var()


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "tag_field_updater.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        # Changed in 3.8.0: a saved rule template runs its conditional field
        # rules in order; choosing one turns the filename source off (WP-8).
        template_row = tk.Frame(body, bg=styles.BG_WHITE)
        template_row.pack(fill="x", pady=1)
        tk.Label(
            template_row,
            text="Rule template:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=16,
            anchor="w",
        ).pack(side=tk.LEFT)
        template_combo = ttk.Combobox(
            template_row,
            textvariable=state.tag_field_updater_rule_template,
            state="readonly",
            width=20,
            font=styles.FONT_BODY,
            values=sorted(action_config.load_rule_templates()),
        )
        template_combo.pack(side=tk.LEFT, padx=6)

        def _load_template(_event: object = None) -> None:
            if state.tag_field_updater_rule_template.get().strip():
                state.tag_field_updater_filename_mode.set(False)

        template_combo.bind("<<ComboboxSelected>>", _load_template)

        # Changed in 3.7.0: the saved group fills the filename switch, pattern
        # box and blank-fill choice below it, so it comes first (D43).
        group_row = tk.Frame(body, bg=styles.BG_WHITE)
        group_row.pack(fill="x", pady=1)
        tk.Label(
            group_row,
            text="Saved group:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=16,
            anchor="w",
        ).pack(side=tk.LEFT)
        combo = ttk.Combobox(
            group_row,
            textvariable=state.tag_field_updater_action_group,
            state="readonly",
            width=20,
            font=styles.FONT_BODY,
            values=sorted(action_config.load_action_groups()),
        )
        combo.pack(side=tk.LEFT, padx=6)

        def _load_group(_event: object = None) -> None:
            name = state.tag_field_updater_action_group.get().strip()
            group = action_config.get_action_group(name) if name else None
            if group is None:
                return
            state.tag_field_updater_patterns.set("\n".join(group.patterns))
            state.tag_field_updater_only_fill_blanks.set(group.only_fill_blanks)
            state.tag_field_updater_rule_template.set("")
            state.tag_field_updater_filename_mode.set(True)

        combo.bind("<<ComboboxSelected>>", _load_group)

        tk.Checkbutton(
            body,
            text="Tag from filenames (patterns below)",
            variable=state.tag_field_updater_filename_mode,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w")

        add_required_caption(
            body,
            (
                "Required when Tag from filenames is ticked \u2014 at least one "
                "filename pattern:"
            ),
            lambda: (
                bool(state.tag_field_updater_filename_mode.get())
                and not state.tag_field_updater_patterns.get().strip()
            ),
            [
                state.tag_field_updater_filename_mode,
                state.tag_field_updater_patterns,
            ],
            pady=(4, 0),
        )

        tk.Label(
            body,
            text="Filename patterns:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))
        box = tk.Text(
            body,
            height=3,
            width=44,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            wrap=tk.NONE,
        )
        box.pack(anchor="w", pady=(2, 4))
        _bind_pattern_box(box, state)

        tk.Checkbutton(
            body,
            text="Only fill blank tags",
            variable=state.tag_field_updater_only_fill_blanks,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

        tk.Label(
            body,
            text=(
                "A filename parse runs as a dry run until the Mode row is Live Update."
            ),
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))

    build_card_shell(
        parent,
        title="Tag Field Updater",
        toggle_var=state.module_toggles["tag_field_updater"],
        body_builder=_body,
    )
