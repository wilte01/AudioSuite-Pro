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

Changed in 4.1.0: every row comes from the shared Tag Field Updater parameter
definition and rows (W4-3), in the same order and with the same labels,
required hint, multi-line pattern editor, dry-run note and group/template
management buttons as the window.  Every setting saves through the shared
preference store when the user changes it, and rebuilding the card does not
stack duplicate preference traces.  A filename parse runs as a dry run until
the Mode row is Live Update.
"""

import tkinter as tk
from tkinter import messagebox, simpledialog
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from master_driver.ui.cards._card_base import build_card_shell
from tag_field_updater.core import parameters
from tag_field_updater.ui import rows
from tag_field_updater.ui.rule_template_dialog import RuleTemplateDialog
from tag_field_updater.utils import config as action_config


def _persist_preferences(state: "AppState") -> None:
    """Save each shared setting when the card changes it (D3, W4-3).

    Args:
        state: The Master Driver state holding the card variables.
    """
    rows.trace_preferences(
        {key: getattr(state, attr) for key, attr in parameters.STATE_VARIABLES.items()},
        owner=state,
        flag="_tag_field_updater_preferences_traced",
    )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the Tag Field Updater card body.

    Args:
        parent: Frame the card is built into.
        state: The Master Driver state holding the tool's options.
    """

    def _body(body: tk.Frame) -> None:
        GuideLink(
            body,
            "tag_field_updater.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        def _refresh_templates() -> None:
            """Reload the template names after the editor closes."""
            names = sorted(action_config.load_rule_templates())
            template_combo["values"] = names
            if (
                state.tag_field_updater_rule_template.get()
                and state.tag_field_updater_rule_template.get() not in names
            ):
                state.tag_field_updater_rule_template.set("")

        def _load_template() -> None:
            """Make the chosen template the source and turn filenames off."""
            if state.tag_field_updater_rule_template.get().strip():
                state.tag_field_updater_filename_mode.set(False)

        def _edit_templates() -> None:
            """Open the saved-template editor for this card."""
            RuleTemplateDialog(body.winfo_toplevel(), on_saved=_refresh_templates)

        template_combo = rows.rule_template_row(
            body,
            state.tag_field_updater_rule_template,
            names=sorted(action_config.load_rule_templates()),
            on_selected=_load_template,
            on_edit=_edit_templates,
            pady=(1, 1),
        )

        def _refresh_groups() -> None:
            """Reload the saved group names after a save or missing load."""
            group_combo["values"] = sorted(action_config.load_action_groups())

        def _load_group() -> None:
            """Fill the box and write mode from the selected saved group."""
            name = state.tag_field_updater_action_group.get().strip()
            if not name:
                return
            group = action_config.get_action_group(name)
            if group is None:
                messagebox.showwarning(
                    "Action Group",
                    f"Action group {name!r} is not saved any more.",
                    parent=body.winfo_toplevel(),
                )
                _refresh_groups()
                return
            rows.load_group_values(
                state.tag_field_updater_filename_mode,
                state.tag_field_updater_patterns,
                state.tag_field_updater_only_fill_blanks,
                state.tag_field_updater_rule_template,
                group,
            )

        def _save_group() -> None:
            """Save the pattern box's contents under a chosen name."""
            pattern_text = state.tag_field_updater_patterns.get()
            if not rows.split_pattern_lines(pattern_text):
                messagebox.showwarning(
                    "Action Group",
                    "Add at least one filename pattern first.",
                    parent=body.winfo_toplevel(),
                )
                return
            name = simpledialog.askstring(
                "Save Action Group",
                "Name for this pattern set:",
                parent=body.winfo_toplevel(),
            )
            if not name:
                return
            try:
                saved = rows.save_group(
                    name,
                    pattern_text,
                    bool(state.tag_field_updater_only_fill_blanks.get()),
                )
            except (ValueError, OSError) as exc:
                messagebox.showerror(
                    "Action Group", str(exc), parent=body.winfo_toplevel()
                )
                return
            _refresh_groups()
            state.tag_field_updater_action_group.set(saved.name)

        group_combo = rows.saved_group_row(
            body,
            state.tag_field_updater_action_group,
            names=sorted(action_config.load_action_groups()),
            on_load=_load_group,
            on_save=_save_group,
            pady=(1, 1),
        )

        def _toggle_filename_mode() -> None:
            """Keep one source active on the card, as the window does."""
            if state.tag_field_updater_filename_mode.get():
                state.tag_field_updater_rule_template.set("")

        rows.filename_switch(
            body,
            state.tag_field_updater_filename_mode,
            command=_toggle_filename_mode,
        )

        rows.required_hint(
            body,
            state.tag_field_updater_filename_mode,
            state.tag_field_updater_patterns,
        )

        rows.pattern_editor(body, state.tag_field_updater_patterns, expand=False)

        rows.only_fill_blanks_row(body, state.tag_field_updater_only_fill_blanks)

        rows.dry_run_note(body)

        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Tag Field Updater",
        toggle_var=state.module_toggles["tag_field_updater"],
        body_builder=_body,
    )
