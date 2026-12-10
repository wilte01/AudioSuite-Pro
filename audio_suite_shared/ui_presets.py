"""ui_presets.py - the shared preset list, save and delete helpers.

Split out of :mod:`audio_suite_shared.ui_common` in 2.4.3 (WP-9); the facade
re-exports each name, so existing importers are unchanged.

Changed in 2.4.3: split out of ``audio_suite_shared.ui_common``
(PLAN_2026-11-03_2.4.3_structure.md WP-9).
Changed in 2.9.0: the older per-tool preset store (``<prefix>_preset_<name>``
plus the JSON name list at ``<prefix>_presets_list``) moved here, so every
window migrating to ``SuiteApp`` keeps reading the presets the user already
saved (C1 stage 2).  The base it moved out of is deleted, so this store is the
suite's only preset path (D38).
"""
# Changed in 3.3.1: the preset dialog can be cancelled.

import json
import tkinter as tk
from collections.abc import Mapping
from tkinter import ttk
from typing import Any, Callable

from . import styles


def load_preset_names(list_key: str) -> list[str]:
    """Load stored preset names from the shared config.

    Args:
    list_key: The ``suite_config`` key holding the JSON-serialised
    list of preset names (e.g. ``"bpm_presets_list"``).

    Returns:
    The deserialised name list, or an empty list when no entry exists.
    """
    from audio_suite_shared import suite_config

    raw = suite_config.load_value(list_key, None)
    names_json: str | None = raw if isinstance(raw, str) else None
    return json.loads(names_json) if names_json else []


def save_preset_dialog(
    combo: ttk.Combobox,
    on_save: Callable[[str], None] | None,
) -> None:
    """Open the shared "Save Preset" modal dialog.

    The dialog tells the user what is wrong instead of closing silently: a
    blank name keeps the dialog open with one sentence, an existing name asks
    before it is replaced, and Cancel closes it without saving anything.  The
    names already offered by the combobox are the ones it checks, so every
    caller gets the confirmation without passing a list.

    Args:
        combo:   The preset combobox the saved name is written back to.
        on_save: Callback invoked with the typed name when the user confirms;
            None turns the dialog into a no-op confirmation.
    """
    from tkinter import messagebox

    dialog = tk.Toplevel(combo.winfo_toplevel())
    dialog.title("Save Preset")
    dialog.geometry("360x190+400+300")
    dialog.transient(combo.winfo_toplevel())
    dialog.grab_set()
    tk.Label(dialog, text="Preset Name:", font=styles.FONT_BODY).pack(pady=(15, 5))
    name_var = tk.StringVar(dialog)
    entry = tk.Entry(dialog, textvariable=name_var, font=styles.FONT_BODY, width=40)
    entry.pack(padx=20, pady=5)
    entry.focus_set()
    hint = tk.Label(
        dialog, text=" ", font=styles.FONT_CAPTION, fg=styles.FG_SUB, anchor="w"
    )
    hint.pack(fill="x", padx=20)

    def _do_save() -> None:
        name = name_var.get().strip()
        if not name:
            hint.config(text="Type a name, then press Save.")
            entry.focus_set()
            return
        existing = {str(value) for value in combo.cget("values")}
        if name in existing and not messagebox.askyesno(
            "Replace Preset",
            f'A preset named "{name}" already exists. Replace it?',
        ):
            return
        if on_save is not None:
            on_save(name)
        combo.set(name)
        dialog.destroy()

    def _cancel() -> None:
        """Close without saving anything."""
        dialog.destroy()

    entry.bind("<Return>", lambda _event: _do_save())
    dialog.bind("<Escape>", lambda _event: _cancel())
    # The two buttons are the dialog's own children, right-aligned under the
    # hint: Save to the left of Cancel, the order a Windows dialog uses.
    tk.Button(
        dialog,
        text="Cancel",
        command=_cancel,
        font=styles.FONT_BUTTON,
    ).pack(side="right", padx=(0, 14), pady=10)
    tk.Button(
        dialog,
        text="Save",
        command=_do_save,
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
    ).pack(side="right", padx=(0, 4), pady=10)


def delete_preset_action(
    combo: ttk.Combobox,
    on_delete: Callable[[str], None] | None,
) -> None:
    """Confirm then delete the preset currently selected in the combobox.

    Args:
        combo:     The preset combobox holding the selection.
        on_delete: Callback invoked with the preset name once the user
                   confirms the delete prompt.
    """
    name = combo.get()
    if not name:
        return

    from tkinter import messagebox

    if messagebox.askyesno("Delete Preset", f'Delete preset "{name}"?'):
        if on_delete is not None:
            on_delete(name)
        combo.set("")


# ── The per-tool preset store ────────────────────────────────────────────────
# ``{prefix}_preset_{name}`` holds the settings as JSON and
# ``{prefix}_presets_list`` holds the saved names, also JSON.  The keys are the
# ones the analyse-and-tag windows have always written, so moving a window onto
# a new base must keep them: a renamed key would orphan every saved preset.


def load_tool_preset(prefix: str, name: str) -> dict[str, Any] | None:
    """Return a tool's stored preset settings, or None when it has none.

    Args:
        prefix: The tool's preset key prefix (``"bpm"``).
        name: The preset's name as the user saved it.

    Returns:
        The stored settings, or None when the preset is absent or unreadable.
    """
    from audio_suite_shared import suite_config

    raw = suite_config.load_value(f"{prefix}_preset_{name}", None)
    if not isinstance(raw, str):
        return None
    try:
        settings = json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    return settings if isinstance(settings, dict) else None


def save_tool_preset(prefix: str, name: str, settings: Mapping[str, Any]) -> None:
    """Store *settings* under *name* and add the name to the tool's list.

    Args:
        prefix: The tool's preset key prefix.
        name: The preset's name.
        settings: The values to store; must be JSON-serialisable.
    """
    from audio_suite_shared import suite_config

    suite_config.save_value(f"{prefix}_preset_{name}", json.dumps(dict(settings)))
    names = load_preset_names(f"{prefix}_presets_list")
    if name not in names:
        names.append(name)
    suite_config.save_value(f"{prefix}_presets_list", json.dumps(names))


def delete_tool_preset(prefix: str, name: str) -> None:
    """Drop *name* from the tool's preset list, leaving its stored values.

    Args:
        prefix: The tool's preset key prefix.
        name: The preset's name.
    """
    from audio_suite_shared import suite_config

    names = load_preset_names(f"{prefix}_presets_list")
    if name in names:
        names.remove(name)
    suite_config.save_value(f"{prefix}_presets_list", json.dumps(names))
