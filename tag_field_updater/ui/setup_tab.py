"""
setup_tab.py
Builds the Setup tab widgets for Tag Field Updater.
Receives parent frame and tk variables; returns a dict of widgets.


Changed in 2.2.1: extracted from ``ui/app.py`` into the module layout every
peer uses (maintenance item U4), with the tool-specific options emitted by
``_SetupFrame._build_options``.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.5.1: the Setup explanations become Guide links to the guide
sections (Phase 2).

Changed in 3.7.0: the Action group selector moves above the filename switch,
pattern box and blank-fill choice it fills (D43).

Changed in 3.8.0: adds the Rule Templates selector and Edit... button for
saved conditional field rule templates (plan WP-8).

Changed in 4.1.0: the Setup tab is flat and uses the shared rows from
``ui/rows.py`` in the same order as the Master Driver card: Rule template,
Saved group, Tag from filenames, required hint, multi-line pattern editor,
Only fill blank tags and the dry-run note (W4-3).  The pattern box shares its
``patterns`` StringVar with the saved preference store.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink

from ..core import parameters
from . import rows


def _noop() -> None:
    """Do nothing; used as the default when an optional callback is omitted."""


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    filename_mode: tk.BooleanVar,
    only_fill_blanks: tk.BooleanVar,
    action_group: tk.StringVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    on_stop: Callable[[], None],
    on_filename_mode_toggled: Callable[[], None],
    on_load_group: Callable[[], None],
    on_save_group: Callable[[], None],
    group_names: list[str],
    driver_locked: bool = False,
    modes: tuple[str, ...] | None = None,
    rule_template: tk.StringVar | None = None,
    rule_template_names: list[str] | None = None,
    on_rule_template_selected: Callable[[], None] | None = None,
    on_edit_rule_templates: Callable[[], None] | None = None,
    patterns: tk.StringVar | None = None,
) -> dict[str, Any]:
    """
    Populate the Setup tab.

    Args:
        parent:                  The tab Frame to populate.
        folder_path:             StringVar bound to the source directory entry.
        run_mode:                StringVar for the Dry Run / Live Update
                                 combobox.
        auto_start_var:          BooleanVar bound to the Auto Start checkbox.
        auto_end_var:            BooleanVar bound to the Auto End checkbox.
        clear_logs_var:          Tk variable mirroring the driver's Clear Logs
                                 state (checkbox stays inert).
        parallel_var:            Tk variable mirroring the driver's Parallel
                                 state (checkbox stays inert).
        filename_mode:           BooleanVar for the filename source (F-01).
        only_fill_blanks:        BooleanVar for the filename source's write mode.
        action_group:            StringVar holding the selected group name.
        on_browse:               Callback for the Browse button.
        on_start:                Callback for the start button.
        on_stop:                 Callback for the Stop button.
        on_filename_mode_toggled: Callback for the filename mode checkbox.
        on_load_group:           Callback for the Load button.
        on_save_group:           Callback for the Save as button.
        group_names:             Saved action-group names for the combobox.
        driver_locked:           True when launched via the Master Driver; locks
                                 the Run Controls panel to inherited values.
        modes:                   Mode labels for the strip; the driver's own
                                 strings.
        rule_template:           StringVar for the selected rule template.
        rule_template_names:     Saved rule-template names for the combobox.
        on_rule_template_selected: Callback when a rule template is chosen.
        on_edit_rule_templates:  Callback for the Edit... button.
        patterns:                StringVar shared by the pattern box and the
                                 saved preference store.

    Returns:
        Dict with keys: setup_frame, start_btn, controls_panel, stop_btn,
        patterns_text, group_combo, rule_template_combo.
    """
    if rule_template is None:
        rule_template = tk.StringVar(value=parameters.DEFAULT_RULE_TEMPLATE)
    if rule_template_names is None:
        rule_template_names = []
    if on_rule_template_selected is None:
        on_rule_template_selected = _noop
    if on_edit_rule_templates is None:
        on_edit_rule_templates = _noop
    if patterns is None:
        patterns = tk.StringVar(value=parameters.DEFAULT_PATTERNS_TEXT)
    frame = _SetupFrame(
        parent,
        title="Tag Field Updater",
        start_text="START SCANNING",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        browse_text="Browse & Scan",
        driver_locked=driver_locked,
        modes=modes,
        filename_mode=filename_mode,
        only_fill_blanks=only_fill_blanks,
        action_group=action_group,
        on_stop=on_stop,
        on_filename_mode_toggled=on_filename_mode_toggled,
        on_load_group=on_load_group,
        on_save_group=on_save_group,
        group_names=group_names,
        rule_template=rule_template,
        rule_template_names=rule_template_names,
        on_rule_template_selected=on_rule_template_selected,
        on_edit_rule_templates=on_edit_rule_templates,
        patterns=patterns,
    )
    widgets = frame.get_widgets()
    widgets["setup_frame"] = frame
    return widgets


class _SetupFrame(BaseSetupFrame):
    """Tag Field Updater Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        filename_mode: tk.BooleanVar,
        only_fill_blanks: tk.BooleanVar,
        action_group: tk.StringVar,
        on_stop: Callable[[], None],
        on_filename_mode_toggled: Callable[[], None],
        on_load_group: Callable[[], None],
        on_save_group: Callable[[], None],
        group_names: list[str],
        rule_template: tk.StringVar,
        rule_template_names: list[str],
        on_rule_template_selected: Callable[[], None],
        on_edit_rule_templates: Callable[[], None],
        patterns: tk.StringVar,
        **kwargs: Any,
    ) -> None:
        # Tool-specific option state must be bound before super().__init__,
        # which calls _layout() -> _build_options() during construction.
        self._filename_mode = filename_mode
        self._only_fill_blanks = only_fill_blanks
        self._action_group = action_group
        self._patterns = patterns
        self._on_stop = on_stop
        self._on_filename_mode_toggled = on_filename_mode_toggled
        self._on_load_group = on_load_group
        self._on_save_group = on_save_group
        self._group_names = group_names
        self._rule_template = rule_template
        self._rule_template_names = rule_template_names
        self._on_rule_template_selected = on_rule_template_selected
        self._on_edit_rule_templates = on_edit_rule_templates
        #: Filled by ``_build_options`` and handed back by ``get_widgets``.
        self.patterns_text: tk.Text | None = None
        self.group_combo: ttk.Combobox | None = None
        self.rule_template_combo: ttk.Combobox | None = None
        self.stop_btn: tk.Button | None = None
        super().__init__(parent, **kwargs)

    def get_widgets(self) -> dict[str, Any]:
        """Return the widgets the window drives after construction."""
        widgets = super().get_widgets()
        widgets.update(
            {
                "stop_btn": self.stop_btn,
                "patterns_text": self.patterns_text,
                "group_combo": self.group_combo,
                "rule_template_combo": self.rule_template_combo,
            }
        )
        return widgets

    def _build_options(self) -> None:
        """Emit the shared source rows, the field pointer and the Stop button."""
        self.rule_template_combo = rows.rule_template_row(
            self,
            self._rule_template,
            names=self._rule_template_names,
            on_selected=self._on_rule_template_selected,
            on_edit=self._on_edit_rule_templates,
        )
        self.group_combo = rows.saved_group_row(
            self,
            self._action_group,
            names=self._group_names,
            on_load=self._on_load_group,
            on_save=self._on_save_group,
        )

        filename_row, _filename_check = rows.filename_switch(
            self,
            self._filename_mode,
            command=self._on_filename_mode_toggled,
        )
        GuideLink(
            filename_row,
            "tag_field_updater.setup.filename",
            text="Guide: Filename patterns",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

        rows.required_hint(self, self._filename_mode, self._patterns)

        # The box grows with the window and scrolls through the shared
        # multi-line editor.
        self.patterns_text = rows.pattern_editor(
            self,
            self._patterns,
            expand=True,
        )

        only_blanks_row, _only_blanks_check = rows.only_fill_blanks_row(
            self, self._only_fill_blanks
        )
        GuideLink(
            only_blanks_row,
            "tag_field_updater.setup.only_fill_blanks",
            text="Guide: Only fill blanks",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

        rows.dry_run_note(self)

        # A pointer at the guide, not a copy of it: the rules and the field
        # list live in one document the Guide link opens.
        GuideLink(
            self,
            "tag_field_updater.setup.fields",
            text="Guide: Tag fields",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(6, 4))

        # Stop sits above the shared full-width start button: a scan is
        # cooperative, so stopping must not require switching tabs.
        stop_row = tk.Frame(self, bg=styles.BG_WHITE)
        stop_row.pack(fill="x", pady=(0, 4))
        self.stop_btn = tk.Button(
            stop_row,
            text="Stop",
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            font=styles.FONT_BUTTON,
            padx=15,
            pady=6,
            state=tk.DISABLED,
            command=self._on_stop,
        )
        self.stop_btn.pack(side=tk.RIGHT)
