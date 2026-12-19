"""setup_tab.py — the editor's parameter panel.

The panel owns no logic: it builds the widgets and exposes them, and the window
supplies every callback.  Keeping it that way is what lets ``test_setup_tab``
assert the wiring without a mainloop, and it keeps the window's actions in one
place.

Changed in 3.0.0: new module — the selection, operation and history controls
(F-M2 order #5).

Changed in 3.3.0: the attenuation and FFT size are sliders bounded by the
ranges the command validates, each printing its value above the track and its
range to the right; the band and the absolute time window stay typed fields.

Changed in 3.4.0: adds the Undo Save button beside Apply and Save.

Changed in 3.5.1: Phase 4 replaces the selection and save hint with a Guide
link to Making a Selection.

Changed in 3.6.0: the panel sizes itself to its widest control row instead of a
fixed 340 px, so the sliders, range captions and Full view button stay visible
at every display scaling.  Adds the region list with Add Region and Remove
Region, Apply All, and the looped Play Before, Play After and Stop preview
buttons (WP-2).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk

from audio_suite_shared import styles, ui_common

#: The operations the window offers.  ``replace`` copies a donor file's cells,
#: which needs a donor to be chosen; the batch command offers it (`--source`),
#: and the window does not pretend to have a file picker for one.
EDITOR_OPERATIONS: tuple[str, ...] = ("attenuate", "heal")

#: Fill directions offered for ``heal``.
EDITOR_METHODS: tuple[str, ...] = ("interpolate", "spectral", "harmonic")


@dataclass(frozen=True)
class EditorControls:
    """The widgets the window reads or enables.

    Attributes:
        path_entry: The audio file being edited.
        op_combo: The operation to apply.
        band_entry: The selection's band, ``LOW-HIGH`` hertz.
        start_entry: The selection's start in seconds.
        end_entry: The selection's end in seconds (0 = to the end).
        db_slider: The attenuation.
        method_combo: The fill direction for ``heal``.
        n_fft_slider: Analysis window size in samples.
        open_button: Opens the path entry's file.
        apply_button: Applies the operation to the selection.
        save_button: Writes the edited audio over the source.
        undo_button: Steps back one edit.
        undo_save_button: Puts the file back before the last save.
        redo_button: Steps forward one edit.
        toggle_button: Shows the file as it was opened.
        zoom_button: Returns the canvas to the whole file.
        region_list: The ordered regions the editor holds.
        add_region_button: Adds the panel's region to the list.
        remove_region_button: Removes the active region.
        apply_all_button: Applies the operation to every region.
        play_before_button: Plays the selection before the pending repair.
        play_after_button: Plays the selection after the pending repair.
        stop_button: Stops the looped preview.
    """

    path_entry: tk.Entry
    op_combo: ttk.Combobox
    band_entry: tk.Entry
    start_entry: tk.Entry
    end_entry: tk.Entry
    db_slider: tk.Scale
    method_combo: ttk.Combobox
    n_fft_slider: tk.Scale
    open_button: tk.Button
    apply_button: tk.Button
    save_button: tk.Button
    undo_button: tk.Button
    undo_save_button: tk.Button
    redo_button: tk.Button
    toggle_button: tk.Button
    zoom_button: tk.Button
    region_list: tk.Listbox
    add_region_button: tk.Button
    remove_region_button: tk.Button
    apply_all_button: tk.Button
    play_before_button: tk.Button
    play_after_button: tk.Button
    stop_button: tk.Button


def _row(parent: tk.Misc, text: str) -> tk.Frame:
    """Return a labelled row frame with a right-aligned caption."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)
    tk.Label(
        row,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=18,
        anchor="w",
    ).pack(side=tk.LEFT)
    return row


def _button(
    parent: tk.Misc, text: str, command: Callable[[], None], *, primary: bool
) -> tk.Button:
    """Return a themed button."""
    return tk.Button(
        parent,
        text=text,
        command=command,
        font=styles.FONT_BUTTON,
        bg=styles.get_main() if primary else styles.BG_LIGHT,
        fg="white" if primary else styles.FG_MAIN,
        disabledforeground=styles.FG_ON_ACCENT_LOCKED,
        relief="flat",
        padx=10,
    )


def build_controls(
    parent: tk.Misc,
    *,
    path_var: tk.StringVar,
    op_var: tk.StringVar,
    band_var: tk.StringVar,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    db_var: tk.StringVar,
    method_var: tk.StringVar,
    n_fft_var: tk.StringVar,
    on_open: Callable[[], None],
    on_apply: Callable[[], None],
    on_save: Callable[[], None],
    on_undo_save: Callable[[], None],
    on_undo: Callable[[], None],
    on_redo: Callable[[], None],
    on_toggle: Callable[[], None],
    on_zoom: Callable[[], None],
    on_add_region: Callable[[], None],
    on_remove_region: Callable[[], None],
    on_region_select: Callable[[], None],
    on_apply_all: Callable[[], None],
    on_play_before: Callable[[], None],
    on_play_after: Callable[[], None],
    on_stop: Callable[[], None],
) -> EditorControls:
    """Build the left-hand editor panel.

    Args:
        parent: Frame to build into.
        path_var: The audio file being edited.
        op_var: The selected operation.
        band_var: The selection's band.
        start_var: The selection's start in seconds.
        end_var: The selection's end in seconds.
        db_var: The attenuation.
        method_var: The fill direction for ``heal``.
        n_fft_var: Analysis window size in samples.
        on_open: Called by Open.
        on_apply: Called by Apply.
        on_save: Called by Save.
        on_undo_save: Called by Undo Save.
        on_undo: Called by Undo.
        on_redo: Called by Redo.
        on_toggle: Called by Before / After.
        on_zoom: Called by Full view.
        on_add_region: Called by Add Region.
        on_remove_region: Called by Remove Region.
        on_region_select: Called when the active region changes.
        on_apply_all: Called by Apply All.
        on_play_before: Called by Play Before.
        on_play_after: Called by Play After.
        on_stop: Called by Stop.

    Returns:
        An :class:`EditorControls` holding the widgets the window reads.
    """
    panel = tk.Frame(parent, bg=styles.BG_WHITE)
    panel.pack(side=tk.LEFT, fill="y", padx=(0, 10))

    tk.Label(
        panel,
        text="Audio file",
        font=styles.FONT_LABEL,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w")
    path_row = tk.Frame(panel, bg=styles.BG_WHITE)
    path_row.pack(fill="x", pady=(2, 8))
    path_entry = tk.Entry(
        path_row,
        textvariable=path_var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    path_entry.pack(side=tk.LEFT, fill="x", expand=True)
    open_button = _button(path_row, "Open", on_open, primary=True)
    open_button.pack(side=tk.LEFT, padx=(4, 0))

    tk.Label(
        panel,
        text="Selection and operation",
        font=styles.FONT_LABEL,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w", pady=(6, 0))

    op_row = _row(panel, "Operation:")
    op_combo = ttk.Combobox(
        op_row,
        textvariable=op_var,
        state="readonly",
        values=EDITOR_OPERATIONS,
        width=12,
        font=styles.FONT_BODY,
    )
    op_combo.pack(side=tk.LEFT)

    band_row = _row(panel, "Band (Hz):")
    band_entry = tk.Entry(
        band_row,
        textvariable=band_var,
        width=12,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    )
    band_entry.pack(side=tk.LEFT)

    time_row = _row(panel, "Time (s):")
    tk.Label(
        time_row,
        text="start",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    start_entry = tk.Entry(
        time_row,
        textvariable=start_var,
        width=6,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    )
    start_entry.pack(side=tk.LEFT, padx=(2, 6))
    tk.Label(
        time_row,
        text="end",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    end_entry = tk.Entry(
        time_row,
        textvariable=end_var,
        width=6,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    )
    end_entry.pack(side=tk.LEFT, padx=(2, 6))

    # Bounded by the command's zero-or-negative rule; the track leaves room for
    # the value above it and the range caption beside it.
    db_slider = ui_common.slider_row(
        panel,
        "Attenuation (dB)",
        db_var,
        -60.0,
        -1.0,
        1.0,
        label_width=18,
        length=140,
    )

    method_row = _row(panel, "Heal method:")
    method_combo = ttk.Combobox(
        method_row,
        textvariable=method_var,
        state="readonly",
        values=EDITOR_METHODS,
        width=12,
        font=styles.FONT_BODY,
    )
    method_combo.pack(side=tk.LEFT)

    tk.Label(
        panel,
        text="Regions",
        font=styles.FONT_LABEL,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w", pady=(6, 0))
    region_list = tk.Listbox(
        panel,
        height=4,
        width=26,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectbackground=styles.get_main(),
        selectforeground="white",
        exportselection=False,
        activestyle="none",
    )
    region_list.pack(fill="x", pady=(2, 2))
    region_list.bind("<<ListboxSelect>>", lambda _event: on_region_select())
    region_actions = tk.Frame(panel, bg=styles.BG_WHITE)
    region_actions.pack(fill="x")
    add_region_button = _button(
        region_actions, "Add Region", on_add_region, primary=False
    )
    add_region_button.pack(side=tk.LEFT)
    remove_region_button = _button(
        region_actions, "Remove Region", on_remove_region, primary=False
    )
    remove_region_button.pack(side=tk.LEFT, padx=(6, 0))
    remove_region_button.config(state="disabled")

    n_fft_slider = ui_common.slider_row(
        panel,
        "FFT size (samples)",
        n_fft_var,
        256,
        16384,
        256,
        label_width=18,
        length=140,
    )

    actions = tk.Frame(panel, bg=styles.BG_WHITE)
    actions.pack(fill="x", pady=(10, 0))
    apply_button = _button(actions, "Apply", on_apply, primary=True)
    apply_button.pack(side=tk.LEFT)
    apply_all_button = _button(actions, "Apply All", on_apply_all, primary=False)
    apply_all_button.pack(side=tk.LEFT, padx=(6, 0))
    save_button = _button(actions, "Save", on_save, primary=True)
    save_button.pack(side=tk.LEFT, padx=(6, 0))
    save_button.config(state="disabled")
    undo_save_button = _button(actions, "Undo Save", on_undo_save, primary=False)
    undo_save_button.pack(side=tk.LEFT, padx=(6, 0))
    undo_save_button.config(state="disabled")

    history = tk.Frame(panel, bg=styles.BG_WHITE)
    history.pack(fill="x", pady=(6, 0))
    undo_button = _button(history, "Undo", on_undo, primary=False)
    undo_button.pack(side=tk.LEFT)
    redo_button = _button(history, "Redo", on_redo, primary=False)
    redo_button.pack(side=tk.LEFT, padx=(6, 0))
    toggle_button = _button(history, "Before", on_toggle, primary=False)
    toggle_button.pack(side=tk.LEFT, padx=(6, 0))
    zoom_button = _button(history, "Full view", on_zoom, primary=False)
    zoom_button.pack(side=tk.LEFT, padx=(6, 0))
    undo_button.config(state="disabled")
    redo_button.config(state="disabled")

    preview = tk.Frame(panel, bg=styles.BG_WHITE)
    preview.pack(fill="x", pady=(6, 0))
    tk.Label(
        preview,
        text="Preview (looped):",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(anchor="w")
    preview_actions = tk.Frame(panel, bg=styles.BG_WHITE)
    preview_actions.pack(fill="x", pady=(1, 0))
    play_before_button = _button(
        preview_actions, "Play Before", on_play_before, primary=False
    )
    play_before_button.pack(side=tk.LEFT)
    play_after_button = _button(
        preview_actions, "Play After", on_play_after, primary=False
    )
    play_after_button.pack(side=tk.LEFT, padx=(6, 0))
    stop_button = _button(preview_actions, "Stop", on_stop, primary=False)
    stop_button.pack(side=tk.LEFT, padx=(6, 0))

    ui_common.GuideLink(
        panel,
        "spectral_repair.making_a_selection",
        text="Guide: Making a Selection",
        bg=styles.BG_WHITE,
    ).pack(anchor="w", pady=(12, 0))

    return EditorControls(
        path_entry=path_entry,
        op_combo=op_combo,
        band_entry=band_entry,
        start_entry=start_entry,
        end_entry=end_entry,
        db_slider=db_slider,
        method_combo=method_combo,
        n_fft_slider=n_fft_slider,
        open_button=open_button,
        apply_button=apply_button,
        save_button=save_button,
        undo_button=undo_button,
        undo_save_button=undo_save_button,
        redo_button=redo_button,
        toggle_button=toggle_button,
        zoom_button=zoom_button,
        region_list=region_list,
        add_region_button=add_region_button,
        remove_region_button=remove_region_button,
        apply_all_button=apply_all_button,
        play_before_button=play_before_button,
        play_after_button=play_after_button,
        stop_button=stop_button,
    )


__all__ = [
    "EDITOR_METHODS",
    "EDITOR_OPERATIONS",
    "EditorControls",
    "build_controls",
]
