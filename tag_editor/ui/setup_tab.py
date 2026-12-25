"""setup_tab.py — Setup tab for the Tag Editor.

Changed in 2.2.1: extracted from ``ui/app.py`` into the module layout every
peer uses (maintenance item U5).  The tab is a ``BaseSetupFrame``, so the
shared Run Controls strip supplies the source row, the Browse dialog, the
Mode combobox and the driver's orchestration display, and the start button is
the suite's full-width one.  The grid — this tool's editing surface — is
tool-specific and lives in ``_build_options``.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 2.6.0: the Bulk Operations row gains **Copy Fields…** and
**Templates…** (plan F-E7). Each button appears only when the window supplies
its callback, so a skeleton built without one carries neither.

Changed in 3.7.0: the Clear field switch sits above the Value entry it
overrides, so the single-field row reads Field, Clear field, Value, then
Apply to Selection (D42).

Changed in 3.7.0: the Field combobox becomes editable so ``custom:NAME``
can be typed, the grid gains the extended columns and a Custom Fields
summary, and bulk selectors stay on the nine core fields (plan WP-7).

Changed in 3.8.0: the Spreadsheet row gains a Lookup action that opens the
metadata lookup panel (plan WP-8); D52 turns it into the Lookup tick box.

Changed in 3.8.0: the Library Grid panel gains a status line bound to the
window's ``grid_status`` variable and is the panel's own scroll area (a
height-bounded Treeview with vertical and horizontal scrollbars, expanding
inside Setup so the window stays inside the screen).

Changed in 3.8.0: the start button is **EXECUTE TAG REQUESTS** and every
immediate tag action becomes a tick box.  Apply single field edit, Apply bulk
operation, Copy fields, Apply template, Import CSV and Lookup collect their
inputs without writing; the summary line names the ticked requests, and the
start button runs them together in one apply run.

Changed in 3.8.0: the Library Grid adds a read-only ReplayGain column between
Synced Lyrics and Custom Fields (plan WP-11).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame

from ..core.processor import (
    BULK_OPERATION_LABELS,
    CASE_MODE_LABELS,
    CORE_FIELD_LABELS,
    FIELD_LABELS,
    REPLAYGAIN_FIELD,
)


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    field_var: tk.StringVar,
    value_var: tk.StringVar,
    clear_var: tk.BooleanVar,
    bulk_operation_var: tk.StringVar,
    bulk_field_var: tk.StringVar,
    second_field_var: tk.StringVar,
    case_mode_var: tk.StringVar,
    single_request_var: tk.BooleanVar,
    bulk_request_var: tk.BooleanVar,
    copy_request_var: tk.BooleanVar,
    template_request_var: tk.BooleanVar,
    csv_request_var: tk.BooleanVar,
    lookup_request_var: tk.BooleanVar,
    request_summary_var: tk.StringVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    on_stop: Callable[[], None],
    on_request_changed: Callable[[], None],
    on_import_csv: Callable[[], None],
    on_export_csv: Callable[[], None],
    on_tree_select: Callable[[object], None],
    on_copy_fields: Callable[[], None] | None = None,
    on_templates: Callable[[], None] | None = None,
    on_lookup: Callable[[], None] | None = None,
    grid_status: tk.StringVar | None = None,
    driver_locked: bool = False,
    modes: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """
    Populate the Setup tab.

    Args:
        parent:              The tab Frame to populate.
        folder_path:         StringVar bound to the source directory entry.
        run_mode:            StringVar for the Dry Run / Live Update combobox.
        auto_start_var:      BooleanVar bound to the Auto Start checkbox.
        auto_end_var:        BooleanVar bound to the Auto End checkbox.
        clear_logs_var:      Tk variable mirroring the driver's Clear Logs state.
        parallel_var:        Tk variable mirroring the driver's Parallel state.
        field_var:           StringVar holding the selected editable field.
        value_var:           StringVar holding the value to write.
        clear_var:           BooleanVar for the "Clear field" checkbox.
        bulk_operation_var:  StringVar holding the selected bulk operation label.
        bulk_field_var:      StringVar holding the bulk target field.
        second_field_var:    StringVar holding the swap partner field.
        case_mode_var:       StringVar holding the case-conversion mode label.
        single_request_var:  BooleanVar ticking the single-field request.
        bulk_request_var:    BooleanVar ticking the bulk-operation request.
        copy_request_var:    BooleanVar ticking the Copy fields request.
        template_request_var: BooleanVar ticking the Apply template request.
        csv_request_var:     BooleanVar ticking the Import CSV request.
        lookup_request_var:  BooleanVar ticking the Lookup request.
        request_summary_var: StringVar naming the ticked requests.
        on_browse:           Callback for the Browse button.
        on_start:            Callback for the start button (EXECUTE TAG
                             REQUESTS).
        on_stop:             Callback for the Stop button.
        on_request_changed:  Callback after a simple request tick changes.
        on_import_csv:       Callback for the Import CSV tick box (chooses
                             the file, never starts a write).
        on_export_csv:       Callback for "Export CSV...".
        on_tree_select:      Callback for a grid selection change.
        on_copy_fields:      Callback for the Copy fields tick box (chooses
                             the reference, never starts a write).
        on_templates:        Callback for the Apply template tick box.
        on_lookup:           Callback for the Lookup tick box.
        grid_status:         StringVar showing the Library Grid's read state;
                             a static "No tags loaded yet." is shown when None.
        driver_locked:       True when launched via the Master Driver; locks
                             the Run Controls panel to inherited values.
        modes:               Mode labels for the strip; the driver's own strings.

    Returns:
        Dict with keys: setup_frame, start_btn, controls_panel, stop_btn,
        tree, value_entry, grid_panel, grid_status_label, request_summary_label.
    """
    frame = _SetupFrame(
        parent,
        title="Tag Editor",
        start_text="EXECUTE TAG REQUESTS",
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
        field_var=field_var,
        value_var=value_var,
        clear_var=clear_var,
        bulk_operation_var=bulk_operation_var,
        bulk_field_var=bulk_field_var,
        second_field_var=second_field_var,
        case_mode_var=case_mode_var,
        single_request_var=single_request_var,
        bulk_request_var=bulk_request_var,
        copy_request_var=copy_request_var,
        template_request_var=template_request_var,
        csv_request_var=csv_request_var,
        lookup_request_var=lookup_request_var,
        request_summary_var=request_summary_var,
        on_stop=on_stop,
        on_request_changed=on_request_changed,
        on_import_csv=on_import_csv,
        on_export_csv=on_export_csv,
        on_copy_fields=on_copy_fields,
        on_templates=on_templates,
        on_lookup=on_lookup,
        on_tree_select=on_tree_select,
        grid_status=grid_status,
    )
    widgets = frame.get_widgets()
    widgets["setup_frame"] = frame
    return widgets


class _SetupFrame(BaseSetupFrame):
    """Tag Editor Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        field_var: tk.StringVar,
        value_var: tk.StringVar,
        clear_var: tk.BooleanVar,
        bulk_operation_var: tk.StringVar,
        bulk_field_var: tk.StringVar,
        second_field_var: tk.StringVar,
        case_mode_var: tk.StringVar,
        single_request_var: tk.BooleanVar,
        bulk_request_var: tk.BooleanVar,
        copy_request_var: tk.BooleanVar,
        template_request_var: tk.BooleanVar,
        csv_request_var: tk.BooleanVar,
        lookup_request_var: tk.BooleanVar,
        request_summary_var: tk.StringVar,
        on_stop: Callable[[], None],
        on_request_changed: Callable[[], None],
        on_import_csv: Callable[[], None],
        on_export_csv: Callable[[], None],
        on_copy_fields: Callable[[], None] | None = None,
        on_templates: Callable[[], None] | None = None,
        on_lookup: Callable[[], None] | None = None,
        on_tree_select: Callable[[object], None],
        grid_status: tk.StringVar | None = None,
        **kwargs: Any,
    ) -> None:
        # Option state must be bound before super().__init__, which calls
        # _layout() -> _build_options() during construction.
        self._field_var = field_var
        self._value_var = value_var
        self._clear_var = clear_var
        self._bulk_operation_var = bulk_operation_var
        self._bulk_field_var = bulk_field_var
        self._second_field_var = second_field_var
        self._case_mode_var = case_mode_var
        self._single_request_var = single_request_var
        self._bulk_request_var = bulk_request_var
        self._copy_request_var = copy_request_var
        self._template_request_var = template_request_var
        self._csv_request_var = csv_request_var
        self._lookup_request_var = lookup_request_var
        self._request_summary_var = request_summary_var
        self._on_stop = on_stop
        self._on_request_changed = on_request_changed
        self._on_import_csv = on_import_csv
        self._on_export_csv = on_export_csv
        self._on_copy_fields = on_copy_fields
        self._on_templates = on_templates
        self._on_lookup = on_lookup
        self._on_tree_select = on_tree_select
        self._grid_status = grid_status
        #: Filled by ``_build_options`` and handed back by ``get_widgets``.
        self.tree: ttk.Treeview | None = None
        self.value_entry: tk.Entry | None = None
        self.stop_btn: tk.Button | None = None
        self.grid_panel: tk.LabelFrame | None = None
        self.grid_status_label: tk.Label | None = None
        self.request_summary_label: tk.Label | None = None
        super().__init__(parent, **kwargs)

    def get_widgets(self) -> dict[str, Any]:
        """Return the widgets the window drives after construction."""
        widgets = super().get_widgets()
        widgets.update(
            {
                "stop_btn": self.stop_btn,
                "tree": self.tree,
                "value_entry": self.value_entry,
                "grid_panel": self.grid_panel,
                "grid_status_label": self.grid_status_label,
                "request_summary_label": self.request_summary_label,
            }
        )
        return widgets

    def _build_options(self) -> None:
        """Emit the edit controls, the CSV buttons, the grid and Stop."""
        self._build_edit_frame()
        self._build_bulk_frame()
        self._build_csv_row()
        self._build_grid()

        # Stop sits above the shared full-width start button: a library scan is
        # cooperative, so stopping must not require switching tabs.
        stop_row = tk.Frame(self, bg=styles.BG_WHITE)
        stop_row.pack(fill="x", pady=(4, 0))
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

    def _build_edit_frame(self) -> None:
        """Build the single-field edit row."""
        frame = tk.LabelFrame(
            self,
            text="Single Field Edit",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=10,
            pady=8,
        )
        frame.pack(fill="x", pady=(0, 8))

        self._add_checkbutton(
            frame,
            "Apply single field edit",
            self._single_request_var,
            self._on_request_changed,
        ).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(
            frame,
            text="Field:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            frame,
            textvariable=self._field_var,
            values=list(FIELD_LABELS),
            state="normal",
            width=18,
        ).pack(side=tk.LEFT, padx=(5, 10))

        # Changed in 3.7.0: Clear field overrides the value, so the switch sits
        # above the Value entry it makes irrelevant (D42 field-order rule).
        tk.Checkbutton(
            frame,
            text="Clear field",
            variable=self._clear_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            font=styles.FONT_BODY,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(
            frame,
            text="Value:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        # The value entry grows with the window: a comment is written in place,
        # not one character at a time through a fixed-width box.
        self.value_entry = tk.Entry(
            frame,
            textvariable=self._value_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            relief=tk.SOLID,
            borderwidth=1,
        )
        self.value_entry.pack(side=tk.LEFT, fill="x", expand=True, padx=(5, 10))

    @staticmethod
    def _add_checkbutton(
        parent: tk.Misc,
        text: str,
        variable: tk.BooleanVar,
        command: Callable[[], None],
    ) -> tk.Checkbutton:
        """Build one tag-request tick box in the suite's light palette."""
        return tk.Checkbutton(
            parent,
            text=text,
            variable=variable,
            command=command,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
            font=styles.FONT_BODY,
            anchor="w",
            activeforeground=styles.FG_MAIN,
        )

    def _build_bulk_frame(self) -> None:
        """Build the bulk-operation row."""
        frame = tk.LabelFrame(
            self,
            text="Bulk Operations",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=10,
            pady=8,
        )
        frame.pack(fill="x", pady=(0, 8))

        self._add_checkbutton(
            frame,
            "Apply bulk operation",
            self._bulk_request_var,
            self._on_request_changed,
        ).pack(side=tk.LEFT, padx=(0, 8))

        rows: tuple[tuple[str, tk.StringVar, list[str], int], ...] = (
            (
                "Operation:",
                self._bulk_operation_var,
                list(BULK_OPERATION_LABELS.values()),
                26,
            ),
            ("Field:", self._bulk_field_var, list(CORE_FIELD_LABELS), 14),
            ("Swap With:", self._second_field_var, list(CORE_FIELD_LABELS), 14),
            ("Case:", self._case_mode_var, list(CASE_MODE_LABELS.values()), 12),
        )
        for label, var, values, width in rows:
            tk.Label(
                frame,
                text=label,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                font=styles.FONT_BODY,
            ).pack(side=tk.LEFT, padx=(0, 5))
            ttk.Combobox(
                frame,
                textvariable=var,
                values=values,
                state="readonly",
                width=width,
            ).pack(side=tk.LEFT, padx=(0, 10))

        if self._on_copy_fields is not None:
            self._add_checkbutton(
                frame,
                "Copy fields",
                self._copy_request_var,
                self._on_copy_fields,
            ).pack(side=tk.LEFT, padx=(6, 0))
        if self._on_templates is not None:
            self._add_checkbutton(
                frame,
                "Apply template",
                self._template_request_var,
                self._on_templates,
            ).pack(side=tk.LEFT, padx=(6, 0))

    def _build_csv_row(self) -> None:
        """Build the CSV import/export row."""
        row = tk.Frame(self, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(0, 8))
        tk.Label(
            row,
            text="Spreadsheet:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT, padx=(0, 5))
        self._add_checkbutton(
            row,
            "Import CSV",
            self._csv_request_var,
            self._on_import_csv,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(row, text="Export CSV...", command=self._on_export_csv).pack(
            side=tk.LEFT
        )
        if self._on_lookup is not None:
            tk.Label(
                row,
                text="Metadata:",
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                font=styles.FONT_BODY,
            ).pack(side=tk.LEFT, padx=(12, 5))
            self._add_checkbutton(
                row,
                "Lookup",
                self._lookup_request_var,
                self._on_lookup,
            ).pack(side=tk.LEFT, padx=(0, 8))
        self.request_summary_label = tk.Label(
            row,
            textvariable=self._request_summary_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            font=styles.FONT_CAPTION,
            anchor="w",
        )
        self.request_summary_label.pack(side=tk.LEFT, fill="x", expand=True)

    def _build_grid(self) -> None:
        """Build the tag panel: the file rows, their tags and its scroll area."""
        frame = tk.LabelFrame(
            self,
            text="Library Grid",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=6,
            pady=6,
        )
        frame.pack(fill="both", expand=True)
        self.grid_panel = frame

        status_var = (
            self._grid_status
            if self._grid_status is not None
            else tk.StringVar(master=frame, value="No tags loaded yet.")
        )
        self.grid_status_label = tk.Label(
            frame,
            textvariable=status_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            font=styles.FONT_CAPTION,
            anchor="w",
        )
        self.grid_status_label.grid(
            row=0,
            column=0,
            columnspan=2,
            sticky=(tk.W, tk.E),
            padx=2,
            pady=(0, 4),
        )

        columns = ("file", *tuple(FIELD_LABELS), REPLAYGAIN_FIELD, "custom_fields")
        # The Treeview is the tag panel's own scroll area: the row height is
        # bounded and both scrollbars move through rows/columns, so a large
        # library scrolls here and never grows the window past the screen.
        self.tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            selectmode="extended",
            height=8,
        )
        self.tree.heading("file", text="File")
        self.tree.column("file", width=240, stretch=True)
        for field, label in FIELD_LABELS.items():
            self.tree.heading(field, text=label)
            self.tree.column(field, width=110, stretch=True)
        self.tree.heading(REPLAYGAIN_FIELD, text="ReplayGain")
        self.tree.column(REPLAYGAIN_FIELD, width=180, stretch=True)
        self.tree.heading("custom_fields", text="Custom Fields")
        self.tree.column("custom_fields", width=160, stretch=True)
        self.tree.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        yscroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        yscroll.grid(row=1, column=1, sticky=(tk.N, tk.S))
        xscroll = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        xscroll.grid(row=2, column=0, sticky=(tk.W, tk.E))
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=1)
