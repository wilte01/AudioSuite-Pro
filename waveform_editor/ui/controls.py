"""controls.py — the Waveform Editor's left-hand control panel.

The panel owns no editing logic.  It builds the widgets, exposes them through
:class:`EditorControls`, and calls the window's callbacks.  The window reads
the variables and enables or disables buttons as the document state changes.

Changed in 3.6.0: new module — the Waveform Editor control panel
(PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 3.7.0: the Fade curve choice moves above the Fade in / Fade out
buttons that use it, so edit fields precede the actions they feed (D43).
Changed in 4.1.0: the edit-script row comes from the shared row builder and an
Output group carries the shared in-place switch, output folder, output format
and validation caption (PLAN_2026-12-26_parameter_consistency.md W4-6).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk
from typing import Any, Literal

from audio_suite_shared import styles
from audio_suite_shared.ui_common import GuideLink
from waveform_editor.core import parameters
from waveform_editor.core.edit_script import FADE_CURVES
from waveform_editor.ui import rows as waveform_rows

#: Panel width in pixels.
PANEL_WIDTH = 390

__all__ = ["PANEL_WIDTH", "EditorControls", "build_controls"]


@dataclass(frozen=True)
class EditorControls:
    """Every widget the window reads, enables or disables.

    Attributes:
        path_entry: Entry holding the audio file path.
        start_entry: Selection start in seconds.
        end_entry: Selection end in seconds.
        curve_combo: Fade curve choices.
        gain_entry: Gain in dB.
        normalise_entry: Peak-normalisation target in dBFS.
        script_entry: Saved or typed edit script.
        in_place_check: Rewrite source files in place switch.
        output_dir_entry: Folder for Save As suggestions and the dry-run plan.
        output_dir_browse_button: Opens the shared output folder dialog.
        output_format_combo: Output format choices for copies.
        validation_label: Shared batch-option validation caption.
        open_button: Opens the path entry's file.
        crop_button: Crops to the selection.
        delete_button: Deletes the selection.
        copy_button: Copies the selection to the window clipboard.
        paste_button: Pastes the clipboard.
        fade_in_button: Fades the selection in.
        fade_out_button: Fades the selection out.
        gain_button: Applies the gain entry.
        normalise_button: Applies the normalise entry.
        apply_script_button: Applies the edit script in memory.
        zoom_in_button: Zooms the waveform view in.
        zoom_out_button: Zooms the waveform view out.
        full_view_button: Shows the whole file.
        undo_button: Steps back one edit.
        redo_button: Steps forward one edit.
        play_button: Plays the edited audio from the start.
        play_pointer_button: Plays the edited audio from the playhead.
        stop_button: Stops playback.
        play_original_button: Plays the original for A/B comparison.
        play_edited_button: Plays the edited audio for A/B comparison.
        level_match_check: Turns level-matched A/B on or off.
        audition_label: Caption showing playback state.
        save_as_button: Writes a WAV or FLAC copy.
        save_over_button: Rewrites the original inside an undo batch.
        undo_save_button: Restores the file before the last overwrite.
        dry_run_button: Shows the planned save without writing.
    """

    path_entry: tk.Entry
    start_entry: tk.Entry
    end_entry: tk.Entry
    curve_combo: ttk.Combobox
    gain_entry: tk.Entry
    normalise_entry: tk.Entry
    script_entry: tk.Entry
    in_place_check: tk.Checkbutton
    output_dir_entry: tk.Entry
    output_dir_browse_button: tk.Button
    output_format_combo: ttk.Combobox
    validation_label: tk.Label
    open_button: tk.Button
    crop_button: tk.Button
    delete_button: tk.Button
    copy_button: tk.Button
    paste_button: tk.Button
    fade_in_button: tk.Button
    fade_out_button: tk.Button
    gain_button: tk.Button
    normalise_button: tk.Button
    apply_script_button: tk.Button
    zoom_in_button: tk.Button
    zoom_out_button: tk.Button
    full_view_button: tk.Button
    undo_button: tk.Button
    redo_button: tk.Button
    play_button: tk.Button
    play_pointer_button: tk.Button
    stop_button: tk.Button
    play_original_button: tk.Button
    play_edited_button: tk.Button
    level_match_check: tk.Checkbutton
    audition_label: tk.Label
    save_as_button: tk.Button
    save_over_button: tk.Button
    undo_save_button: tk.Button
    dry_run_button: tk.Button


def _button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    *,
    primary: bool = False,
    state: Literal["normal", "active", "disabled"] = "normal",
) -> tk.Button:
    """Return a themed button with a disabled colour."""
    return tk.Button(
        parent,
        text=text,
        command=command,
        font=styles.FONT_BUTTON,
        bg=styles.get_main() if primary else styles.BG_LIGHT,
        fg="white" if primary else styles.FG_MAIN,
        disabledforeground=(styles.FG_ON_ACCENT_LOCKED if primary else styles.FG_SUB),
        relief="flat",
        padx=8,
        state=state,
    )


def _entry(parent: tk.Misc, variable: tk.StringVar, width: int = 9) -> tk.Entry:
    """Return a small entry bound to *variable*."""
    return tk.Entry(
        parent,
        textvariable=variable,
        width=width,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )


def _caption(parent: tk.Misc, text: str) -> tk.Label:
    """Return a section caption label."""
    return tk.Label(
        parent,
        text=text,
        font=styles.FONT_LABEL,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="w",
    )


def _pack_row(parent: tk.Misc) -> tk.Frame:
    """Return a packed row frame."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)
    return row


def _build_edit_actions(
    panel: tk.Misc,
    *,
    gain_var: tk.StringVar,
    normalise_var: tk.StringVar,
    curve_var: tk.StringVar,
    script_var: tk.StringVar,
    on_crop: Callable[[], None],
    on_delete: Callable[[], None],
    on_copy: Callable[[], None],
    on_paste: Callable[[], None],
    on_fade_in: Callable[[], None],
    on_fade_out: Callable[[], None],
    on_gain: Callable[[], None],
    on_normalise: Callable[[], None],
    on_apply_script: Callable[[], None],
) -> dict[str, Any]:
    """Build the edit and script controls and return them by name."""
    _caption(panel, "Edit").pack(anchor="w", pady=(8, 2))
    widgets: dict[str, Any] = {}
    # Changed in 3.7.0: Fade curve sits above the buttons that apply it (D43).
    curve_row = _pack_row(panel)
    tk.Label(
        curve_row,
        text="Fade curve",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=18,
        anchor="w",
    ).pack(side=tk.LEFT)
    widgets["curve_combo"] = ttk.Combobox(
        curve_row,
        textvariable=curve_var,
        state="readonly",
        values=FADE_CURVES,
        width=13,
        font=styles.FONT_BODY,
    )
    widgets["curve_combo"].pack(side=tk.LEFT)

    grid = tk.Frame(panel, bg=styles.BG_WHITE)
    grid.pack(fill="x")
    grid.grid_columnconfigure(0, weight=1)
    grid.grid_columnconfigure(1, weight=1)
    buttons = {
        "crop_button": ("Crop", on_crop),
        "delete_button": ("Delete", on_delete),
        "copy_button": ("Copy", on_copy),
        "paste_button": ("Paste", on_paste),
        "fade_in_button": ("Fade in", on_fade_in),
        "fade_out_button": ("Fade out", on_fade_out),
    }

    for index, (name, (text, command)) in enumerate(buttons.items()):
        button = _button(grid, text, command, state="disabled")
        button.grid(
            row=index // 2,
            column=index % 2,
            sticky="ew",
            padx=(0 if index % 2 == 0 else 3, 0),
            pady=2,
        )
        widgets[name] = button

    gain_row = _pack_row(panel)
    tk.Label(
        gain_row,
        text="Gain (dB)",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=18,
        anchor="w",
    ).pack(side=tk.LEFT)
    widgets["gain_entry"] = _entry(gain_row, gain_var, width=8)
    widgets["gain_entry"].pack(side=tk.LEFT)
    widgets["gain_button"] = _button(gain_row, "Gain", on_gain, state="disabled")
    widgets["gain_button"].pack(side=tk.LEFT, padx=(6, 0))

    normal_row = _pack_row(panel)
    tk.Label(
        normal_row,
        text="Peak target (dBFS)",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=18,
        anchor="w",
    ).pack(side=tk.LEFT)
    widgets["normalise_entry"] = _entry(normal_row, normalise_var, width=8)
    widgets["normalise_entry"].pack(side=tk.LEFT)
    widgets["normalise_button"] = _button(
        normal_row, "Normalise", on_normalise, state="disabled"
    )
    widgets["normalise_button"].pack(side=tk.LEFT, padx=(6, 0))

    script_entry, apply_button = waveform_rows.edit_script_row(
        panel,
        script_var,
        label_width=None,
        on_apply=on_apply_script,
        pady=(4, 2),
    )
    widgets["script_entry"] = script_entry
    widgets["apply_script_button"] = apply_button
    return widgets


def _build_output(
    panel: tk.Misc,
    *,
    script_var: tk.StringVar,
    in_place_var: tk.BooleanVar,
    output_dir_var: tk.StringVar,
    output_format_var: tk.StringVar,
    on_browse_output: Callable[[], None],
) -> dict[str, Any]:
    """Build the shared batch output controls and validation caption."""
    _caption(panel, parameters.GROUP_OUTPUT).pack(anchor="w", pady=(8, 2))
    widgets: dict[str, Any] = {}
    widgets["in_place_check"] = waveform_rows.in_place_switch(
        panel, in_place_var, pady=(2, 0)
    )
    (
        widgets["output_dir_entry"],
        widgets["output_dir_browse_button"],
        _label,
    ) = waveform_rows.output_row(
        panel,
        output_dir_var,
        on_browse_output,
        label_width=None,
        pady=2,
    )
    widgets["output_format_combo"] = waveform_rows.format_row(
        panel,
        output_format_var,
        label_width=16,
        combo_width=9,
        pady=2,
    )
    widgets["validation_label"] = waveform_rows.validation_caption(
        panel,
        edits_var=script_var,
        in_place_var=in_place_var,
        output_dir_var=output_dir_var,
        format_var=output_format_var,
        require_edits=False,
    )
    return widgets


def _build_playback(
    panel: tk.Misc,
    *,
    level_match_var: tk.BooleanVar,
    audition_var: tk.StringVar,
    on_play: Callable[[], None],
    on_play_pointer: Callable[[], None],
    on_stop: Callable[[], None],
    on_play_original: Callable[[], None],
    on_play_edited: Callable[[], None],
) -> dict[str, Any]:
    """Build the playback and A/B controls and return them by name."""
    _caption(panel, "Playback and A/B").pack(anchor="w", pady=(8, 2))
    widgets: dict[str, Any] = {}
    match_row = _pack_row(panel)
    widgets["level_match_check"] = tk.Checkbutton(
        match_row,
        text="Level match original and edited",
        variable=level_match_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
    )
    widgets["level_match_check"].pack(side=tk.LEFT)
    grid = tk.Frame(panel, bg=styles.BG_WHITE)
    grid.pack(fill="x")
    grid.grid_columnconfigure(0, weight=1)
    grid.grid_columnconfigure(1, weight=1)
    buttons = {
        "play_button": ("Play", on_play),
        "play_pointer_button": ("Play from pointer", on_play_pointer),
        "play_original_button": ("Play original", on_play_original),
        "play_edited_button": ("Play edited", on_play_edited),
    }
    for index, (name, (text, command)) in enumerate(buttons.items()):
        button = _button(grid, text, command, state="disabled")
        button.grid(
            row=index // 2,
            column=index % 2,
            sticky="ew",
            padx=(0 if index % 2 == 0 else 3, 0),
            pady=2,
        )
        widgets[name] = button
    stop_row = _pack_row(panel)
    widgets["stop_button"] = _button(stop_row, "Stop", on_stop, state="disabled")
    widgets["stop_button"].pack(side=tk.LEFT)
    widgets["audition_label"] = tk.Label(
        panel,
        textvariable=audition_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
        wraplength=PANEL_WIDTH - 8,
        justify="left",
    )
    widgets["audition_label"].pack(anchor="w", pady=(2, 0))
    return widgets


def build_controls(
    parent: tk.Misc,
    *,
    path_var: tk.StringVar,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    curve_var: tk.StringVar,
    gain_var: tk.StringVar,
    normalise_var: tk.StringVar,
    script_var: tk.StringVar,
    in_place_var: tk.BooleanVar,
    output_dir_var: tk.StringVar,
    output_format_var: tk.StringVar,
    level_match_var: tk.BooleanVar,
    playhead_var: tk.StringVar,
    audition_var: tk.StringVar,
    on_open: Callable[[], None],
    on_crop: Callable[[], None],
    on_delete: Callable[[], None],
    on_copy: Callable[[], None],
    on_paste: Callable[[], None],
    on_fade_in: Callable[[], None],
    on_fade_out: Callable[[], None],
    on_gain: Callable[[], None],
    on_normalise: Callable[[], None],
    on_apply_script: Callable[[], None],
    on_browse_output: Callable[[], None],
    on_zoom_in: Callable[[], None],
    on_zoom_out: Callable[[], None],
    on_full_view: Callable[[], None],
    on_undo: Callable[[], None],
    on_redo: Callable[[], None],
    on_play: Callable[[], None],
    on_play_pointer: Callable[[], None],
    on_stop: Callable[[], None],
    on_play_original: Callable[[], None],
    on_play_edited: Callable[[], None],
    on_save_as: Callable[[], None],
    on_save_over: Callable[[], None],
    on_undo_save: Callable[[], None],
    on_dry_run: Callable[[], None],
) -> EditorControls:
    """Build the left-hand Waveform Editor panel.

    Returns:
        An :class:`EditorControls` holding the widgets the window reads.
    """
    panel = tk.Frame(parent, bg=styles.BG_WHITE, width=PANEL_WIDTH)
    panel.pack(side=tk.LEFT, fill="y", padx=(0, 10))
    panel.pack_propagate(False)

    GuideLink(
        panel,
        "waveform_editor.overview",
        text="Guide: Overview",
        bg=styles.BG_WHITE,
    ).pack(anchor="w", pady=(0, 4))

    _caption(panel, "Audio file").pack(anchor="w")
    path_row = _pack_row(panel)
    path_entry = tk.Entry(
        path_row,
        textvariable=path_var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    path_entry.pack(side=tk.LEFT, fill="x", expand=True)
    open_row = _pack_row(panel)
    open_button = _button(open_row, "Open", on_open, primary=True)
    open_button.pack(side=tk.LEFT, pady=(3, 0))

    _caption(panel, "Selection (seconds)").pack(anchor="w", pady=(8, 2))
    selection_row = _pack_row(panel)
    tk.Label(
        selection_row,
        text="start",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    start_entry = _entry(selection_row, start_var, width=7)
    start_entry.pack(side=tk.LEFT, padx=(4, 8))
    tk.Label(
        selection_row,
        text="end",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    end_entry = _entry(selection_row, end_var, width=7)
    end_entry.pack(side=tk.LEFT, padx=(4, 8))
    tk.Label(
        selection_row,
        textvariable=playhead_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT)

    edit_widgets = _build_edit_actions(
        panel,
        gain_var=gain_var,
        normalise_var=normalise_var,
        curve_var=curve_var,
        script_var=script_var,
        on_crop=on_crop,
        on_delete=on_delete,
        on_copy=on_copy,
        on_paste=on_paste,
        on_fade_in=on_fade_in,
        on_fade_out=on_fade_out,
        on_gain=on_gain,
        on_normalise=on_normalise,
        on_apply_script=on_apply_script,
    )

    output_widgets = _build_output(
        panel,
        script_var=script_var,
        in_place_var=in_place_var,
        output_dir_var=output_dir_var,
        output_format_var=output_format_var,
        on_browse_output=on_browse_output,
    )

    _caption(panel, "View and history").pack(anchor="w", pady=(8, 2))
    view_row = _pack_row(panel)
    zoom_out_button = _button(view_row, "Zoom -", on_zoom_out, state="disabled")
    zoom_out_button.pack(side=tk.LEFT)
    zoom_in_button = _button(view_row, "Zoom +", on_zoom_in, state="disabled")
    zoom_in_button.pack(side=tk.LEFT, padx=(4, 0))
    full_view_button = _button(view_row, "Full view", on_full_view, state="disabled")
    full_view_button.pack(side=tk.LEFT, padx=(4, 0))
    history_row = _pack_row(panel)
    undo_button = _button(history_row, "Undo", on_undo, state="disabled")
    undo_button.pack(side=tk.LEFT)
    redo_button = _button(history_row, "Redo", on_redo, state="disabled")
    redo_button.pack(side=tk.LEFT, padx=(4, 0))

    playback_widgets = _build_playback(
        panel,
        level_match_var=level_match_var,
        audition_var=audition_var,
        on_play=on_play,
        on_play_pointer=on_play_pointer,
        on_stop=on_stop,
        on_play_original=on_play_original,
        on_play_edited=on_play_edited,
    )

    _caption(panel, "Save").pack(anchor="w", pady=(8, 2))
    save_row = _pack_row(panel)
    save_as_button = _button(
        save_row, "Save As...", on_save_as, primary=True, state="disabled"
    )
    save_as_button.pack(side=tk.LEFT)
    save_over_button = _button(
        save_row, "Save over original", on_save_over, state="disabled"
    )
    save_over_button.pack(side=tk.LEFT, padx=(4, 0))
    save_row_two = _pack_row(panel)
    undo_save_button = _button(
        save_row_two, "Undo save", on_undo_save, state="disabled"
    )
    undo_save_button.pack(side=tk.LEFT)
    dry_run_button = _button(save_row_two, "Dry run", on_dry_run, state="disabled")
    dry_run_button.pack(side=tk.LEFT, padx=(4, 0))

    return EditorControls(
        path_entry=path_entry,
        start_entry=start_entry,
        end_entry=end_entry,
        curve_combo=edit_widgets["curve_combo"],
        gain_entry=edit_widgets["gain_entry"],
        normalise_entry=edit_widgets["normalise_entry"],
        script_entry=edit_widgets["script_entry"],
        in_place_check=output_widgets["in_place_check"],
        output_dir_entry=output_widgets["output_dir_entry"],
        output_dir_browse_button=output_widgets["output_dir_browse_button"],
        output_format_combo=output_widgets["output_format_combo"],
        validation_label=output_widgets["validation_label"],
        open_button=open_button,
        crop_button=edit_widgets["crop_button"],
        delete_button=edit_widgets["delete_button"],
        copy_button=edit_widgets["copy_button"],
        paste_button=edit_widgets["paste_button"],
        fade_in_button=edit_widgets["fade_in_button"],
        fade_out_button=edit_widgets["fade_out_button"],
        gain_button=edit_widgets["gain_button"],
        normalise_button=edit_widgets["normalise_button"],
        apply_script_button=edit_widgets["apply_script_button"],
        zoom_in_button=zoom_in_button,
        zoom_out_button=zoom_out_button,
        full_view_button=full_view_button,
        undo_button=undo_button,
        redo_button=redo_button,
        play_button=playback_widgets["play_button"],
        play_pointer_button=playback_widgets["play_pointer_button"],
        stop_button=playback_widgets["stop_button"],
        play_original_button=playback_widgets["play_original_button"],
        play_edited_button=playback_widgets["play_edited_button"],
        level_match_check=playback_widgets["level_match_check"],
        audition_label=playback_widgets["audition_label"],
        save_as_button=save_as_button,
        save_over_button=save_over_button,
        undo_save_button=undo_save_button,
        dry_run_button=dry_run_button,
    )
