"""rule_template_dialog.py — editor for saved rule templates (WP-8).

The dialog edits one named, ordered list of conditional field rules at a time.
A template is loaded from the shared config (next to the action groups), its
rules can be added, updated, removed and reordered, and the template can be
saved or deleted.  Preview and the live run use the same rule engine
(``core/rule_templates.py``), so what the list shows is what a run applies.

Changed in 3.8.0: new module — the rule-template editor dialog for WP-8.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

from audio_suite_shared import styles
from audio_suite_shared.tag_helper import EDITABLE_FIELDS

from ..core.rule_templates import (
    CONDITION_KINDS,
    CONDITION_LABELS,
    OPERATION_LABELS,
    RULE_OPERATIONS,
    FieldRule,
    RuleCondition,
    RuleTemplateError,
    validate_rule,
)
from ..utils import config as rule_config


def _label_for(labels: dict[str, str], key: str) -> str:
    """Return the display label for *key* (or the key itself)."""
    return labels.get(key, key)


def _key_for(labels: dict[str, str], label: str, keys: tuple[str, ...]) -> str:
    """Return the key whose label is *label*, or the label if it is a key."""
    for key in keys:
        if labels.get(key) == label:
            return key
    return label


class RuleTemplateDialog(tk.Toplevel):
    """Toplevel editor for saved rule templates.

    Args:
        parent: Parent window.
        on_saved: Optional callback called after a template is saved or
            deleted, so the setup tab can refresh its combobox.
    """

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title("Rule Templates")
        self.configure(bg=styles.BG_WHITE)
        self._on_saved = on_saved
        self._rules: list[FieldRule] = []
        self._saved_templates = rule_config.load_rule_templates()

        self.template_var = tk.StringVar(value="")
        self.saved_var = tk.StringVar(value="")
        self.operation_var = tk.StringVar(
            value=_label_for(OPERATION_LABELS, RULE_OPERATIONS[0])
        )
        self.field_var = tk.StringVar(value=EDITABLE_FIELDS[0])
        self.value_var = tk.StringVar(value="")
        self.find_var = tk.StringVar(value="")
        self.condition_var = tk.StringVar(
            value=_label_for(CONDITION_LABELS, CONDITION_KINDS[0])
        )
        self.condition_field_var = tk.StringVar(value="")
        self.condition_value_var = tk.StringVar(value="")

        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._refresh_saved()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        """Build the template picker, rule list, rule form and buttons."""
        outer = tk.Frame(self, bg=styles.BG_WHITE, padx=10, pady=10)
        outer.pack(fill="both", expand=True)

        top = tk.Frame(outer, bg=styles.BG_WHITE)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(
            top,
            text="Saved template:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        self.saved_combo = ttk.Combobox(
            top,
            textvariable=self.saved_var,
            state="readonly",
            width=24,
            values=[],
        )
        self.saved_combo.pack(side=tk.LEFT, padx=(5, 8))
        self.saved_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self.load_selected()
        )
        tk.Label(
            top,
            text="Name:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        tk.Entry(
            top,
            textvariable=self.template_var,
            width=24,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            relief=tk.SOLID,
            borderwidth=1,
        ).pack(side=tk.LEFT, padx=(5, 0))

        list_frame = tk.LabelFrame(
            outer,
            text="Rules (run in this order)",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=6,
            pady=6,
        )
        list_frame.pack(fill="both", expand=True, pady=(0, 8))
        self.rule_tree = ttk.Treeview(
            list_frame, columns=("index", "rule"), show="headings", height=8
        )
        self.rule_tree.heading("index", text="#")
        self.rule_tree.heading("rule", text="Rule and condition")
        self.rule_tree.column("index", width=40, stretch=False)
        self.rule_tree.column("rule", width=520, stretch=True)
        self.rule_tree.pack(fill="both", expand=True, side=tk.LEFT)
        scrollbar = ttk.Scrollbar(
            list_frame, orient=tk.VERTICAL, command=self.rule_tree.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill="y")
        self.rule_tree.configure(yscrollcommand=scrollbar.set)

        order_row = tk.Frame(outer, bg=styles.BG_WHITE)
        order_row.pack(fill="x", pady=(0, 6))
        self.move_up_btn = ttk.Button(
            order_row, text="Move Up", command=lambda: self.move_rule(-1)
        )
        self.move_up_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.move_down_btn = ttk.Button(
            order_row, text="Move Down", command=lambda: self.move_rule(1)
        )
        self.move_down_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.remove_btn = ttk.Button(
            order_row, text="Remove Rule", command=self.remove_rule
        )
        self.remove_btn.pack(side=tk.LEFT)

        form = tk.LabelFrame(
            outer,
            text="Rule editor",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=8,
            pady=8,
        )
        form.pack(fill="x", pady=(0, 8))
        self._add_combo_row(
            form,
            "Operation:",
            self.operation_var,
            [_label_for(OPERATION_LABELS, key) for key in RULE_OPERATIONS],
            0,
        )
        self._add_combo_row(form, "Field:", self.field_var, list(EDITABLE_FIELDS), 1)
        self._add_entry_row(
            form,
            "Value:",
            self.value_var,
            2,
            hint=(
                "set / prefix / suffix value; replace with; "
                "case mode (title, upper, lower)"
            ),
        )
        self._add_entry_row(
            form, "Find:", self.find_var, 3, hint="replace: text to find"
        )
        self._add_combo_row(
            form,
            "Condition:",
            self.condition_var,
            [_label_for(CONDITION_LABELS, key) for key in CONDITION_KINDS],
            4,
        )
        self._add_entry_row(
            form,
            "Cond. field:",
            self.condition_field_var,
            5,
            hint="empty = the rule's own field",
        )
        self._add_entry_row(
            form,
            "Cond. value:",
            self.condition_value_var,
            6,
            hint="equals / contains / regex / filename glob",
        )
        self.add_btn = ttk.Button(form, text="Add Rule", command=self.add_rule)
        self.add_btn.grid(row=7, column=0, sticky="w", pady=(6, 0))
        self.update_btn = ttk.Button(
            form, text="Update Selected", command=self.update_rule
        )
        self.update_btn.grid(row=7, column=1, sticky="w", pady=(6, 0))
        form.columnconfigure(1, weight=1)

        buttons = tk.Frame(outer, bg=styles.BG_WHITE)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Save Template", command=self.save_template).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(buttons, text="Delete Template", command=self.delete_template).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(buttons, text="Close", command=self._close).pack(side=tk.RIGHT)

    @staticmethod
    def _add_combo_row(
        parent: tk.Misc,
        label: str,
        variable: tk.StringVar,
        values: list[str],
        row: int,
    ) -> None:
        """Add a labelled readonly combobox row."""
        tk.Label(
            parent,
            text=label,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
        ttk.Combobox(
            parent, textvariable=variable, values=values, state="readonly", width=28
        ).grid(row=row, column=1, sticky="w", pady=2)

    @staticmethod
    def _add_entry_row(
        parent: tk.Misc,
        label: str,
        variable: tk.StringVar,
        row: int,
        *,
        hint: str = "",
    ) -> None:
        """Add a labelled entry row with an optional hint label."""
        tk.Label(
            parent,
            text=label,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
        tk.Entry(
            parent,
            textvariable=variable,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            relief=tk.SOLID,
            borderwidth=1,
            width=32,
        ).grid(row=row, column=1, sticky="w", pady=2)
        if hint:
            tk.Label(
                parent,
                text=hint,
                bg=styles.BG_WHITE,
                fg=styles.FG_SUB,
                font=styles.FONT_CAPTION,
            ).grid(row=row, column=2, sticky="w", pady=2, padx=(8, 0))

    # ── Template management ───────────────────────────────────────────────────

    def _refresh_saved(self) -> None:
        """Refresh the saved combobox and the rule tree from memory."""
        self._saved_templates = rule_config.load_rule_templates()
        names = sorted(self._saved_templates)
        self.saved_combo["values"] = names
        self._rebuild_tree()

    def saved_names(self) -> list[str]:
        """Return the saved template names, sorted."""
        return sorted(self._saved_templates)

    def load_selected(self) -> None:
        """Load the template named in the saved combobox into the editor."""
        name = self.saved_var.get().strip()
        if not name:
            return
        template = self._saved_templates.get(name)
        if template is None:
            return
        self.template_var.set(template.name)
        self._rules = list(template.rules)
        self._rebuild_tree()

    def _rebuild_tree(self) -> None:
        """Redraw the rule tree from ``self._rules``."""
        self.rule_tree.delete(*self.rule_tree.get_children())
        for index, rule in enumerate(self._rules, start=1):
            self.rule_tree.insert(
                "", "end", iid=str(index), values=(index, rule.describe())
            )

    def _selected_index(self) -> int | None:
        """Return the zero-based index of the selected rule, or None."""
        selection = self.rule_tree.selection()
        if not selection:
            return None
        try:
            return int(selection[0]) - 1
        except ValueError:
            return None

    def _rule_from_form(self) -> FieldRule:
        """Build and validate a rule from the form controls."""
        operation = _key_for(
            OPERATION_LABELS, self.operation_var.get(), RULE_OPERATIONS
        )
        condition_kind = _key_for(
            CONDITION_LABELS, self.condition_var.get(), CONDITION_KINDS
        )
        condition = RuleCondition(
            kind=condition_kind,
            field=self.condition_field_var.get().strip(),
            value=self.condition_value_var.get().strip(),
        )
        rule = FieldRule(
            operation=operation,
            field=self.field_var.get().strip(),
            value=self.value_var.get().strip(),
            find=self.find_var.get(),
            condition=condition,
        )
        validate_rule(rule)
        return rule

    def add_rule(self) -> None:
        """Append the rule described by the form to the current list."""
        try:
            rule = self._rule_from_form()
        except RuleTemplateError as exc:
            messagebox.showwarning("Rule Template", str(exc), parent=self)
            return
        self._rules.append(rule)
        self._rebuild_tree()
        self._notify_changed()

    def update_rule(self) -> None:
        """Replace the selected rule with the rule described by the form."""
        index = self._selected_index()
        if index is None:
            messagebox.showwarning(
                "Rule Template", "Select a rule to update first.", parent=self
            )
            return
        try:
            rule = self._rule_from_form()
        except RuleTemplateError as exc:
            messagebox.showwarning("Rule Template", str(exc), parent=self)
            return
        self._rules[index] = rule
        self._rebuild_tree()
        self._notify_changed()

    def remove_rule(self) -> None:
        """Remove the selected rule from the current list."""
        index = self._selected_index()
        if index is None:
            messagebox.showwarning(
                "Rule Template", "Select a rule to remove first.", parent=self
            )
            return
        del self._rules[index]
        self._rebuild_tree()
        self._notify_changed()

    def move_rule(self, delta: int) -> None:
        """Move the selected rule up (-1) or down (+1) one position."""
        index = self._selected_index()
        if index is None:
            return
        target = index + delta
        if not (0 <= target < len(self._rules)):
            return
        self._rules[index], self._rules[target] = (
            self._rules[target],
            self._rules[index],
        )
        self._rebuild_tree()
        self.rule_tree.selection_set(str(target + 1))
        self._notify_changed()

    def _notify_changed(self) -> None:
        """Tell the owner that the working list changed (not yet saved)."""
        if self._on_saved is not None:
            self._on_saved()

    def save_template(self) -> bool:
        """Save the current name and rule list to the shared config.

        Returns:
            True when a template was saved, False when saving was refused.
        """
        name = self.template_var.get().strip()
        try:
            saved = rule_config.save_rule_template(name, tuple(self._rules))
        except (RuleTemplateError, OSError) as exc:
            messagebox.showerror("Rule Template", str(exc), parent=self)
            return False
        self.saved_var.set(saved.name)
        self.template_var.set(saved.name)
        self._refresh_saved()
        self._notify_changed()
        return True

    def delete_template(self) -> bool:
        """Delete the template named in the name box, after confirmation.

        Returns:
            True when a template was deleted, False otherwise.
        """
        name = self.template_var.get().strip()
        if not name:
            messagebox.showwarning(
                "Rule Template", "Choose a saved template to delete first.", parent=self
            )
            return False
        if not messagebox.askyesno(
            "Rule Template",
            f"Delete the saved rule template {name!r}?",
            parent=self,
        ):
            return False
        if not rule_config.delete_rule_template(name):
            messagebox.showwarning(
                "Rule Template",
                f"No saved rule template named {name!r}.",
                parent=self,
            )
            return False
        self.template_var.set("")
        self.saved_var.set("")
        self._rules = []
        self._refresh_saved()
        self._notify_changed()
        return True

    def _close(self) -> None:
        """Close the dialog."""
        self.destroy()


__all__ = ["RuleTemplateDialog"]
