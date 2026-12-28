"""ui/rows.py — Audio Fingerprinter rows shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-6).
The switch rows, masked credential rows, fpcalc Browse row and dependent-switch
wiring are built here once, so the standalone window and the Master Driver card
show the same labels, masking, enabled states and buttons in the same order.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any, cast

from audio_fingerprinter.core import parameters
from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import folder_entry_row


def switch_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    variable: tk.BooleanVar,
    *,
    target_key: str = "",
    link_text: str = "",
    wraplength: int = 0,
    pady: int | tuple[int, int] = (2, 0),
) -> tk.Checkbutton:
    """Pack one labelled switch, with an optional Guide link beside it.

    Args:
        parent: Container frame.
        spec: The shared parameter description.
        variable: The BooleanVar the switch writes.
        target_key: Guide section for the link, or ``""`` for no link.
        link_text: Text of the Guide link.
        wraplength: Wrap width for a long caption, or ``0`` for no wrap.
        pady: Pack padding for the row.

    Returns:
        The Checkbutton.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    button = tk.Checkbutton(
        row,
        text=spec.label,
        variable=variable,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        disabledforeground=styles.FG_SUB,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        font=styles.FONT_BODY,
        wraplength=wraplength,
        justify=tk.LEFT,
    )
    button.pack(side=tk.LEFT)
    if target_key:
        GuideLink(
            row,
            target_key,
            text=link_text,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))
    return button


def bind_dependency_rows(
    write_tags_var: tk.Variable,
    write_mbids_var: tk.Variable,
    musicbrainz_var: tk.Variable,
    write_isrc_var: tk.Variable,
    submit_isrc_var: tk.Variable,
    write_mbids_button: tk.Checkbutton,
    write_isrc_button: tk.Checkbutton,
    submit_isrc_button: tk.Checkbutton,
) -> None:
    """Keep the dependent switches enabled and consistent with their parents.

    The write switches and the ISRC submission switch sit below the switches
    they depend on.  A switch whose prerequisite is off is greyed out, and
    turning a prerequisite off clears any dependent switch that was on.

    Args:
        write_tags_var: The AcoustID tag-writing switch.
        write_mbids_var: The MusicBrainz identifier write switch.
        musicbrainz_var: The direct MusicBrainz lookup switch.
        write_isrc_var: The retrieved-ISRC write switch.
        submit_isrc_var: The ISRC submission switch.
        write_mbids_button: Widget for the MusicBrainz identifier switch.
        write_isrc_button: Widget for the ISRC write switch.
        submit_isrc_button: Widget for the ISRC submission switch.
    """

    def _sync(*_args: object) -> None:
        write_tags = bool(write_tags_var.get())
        musicbrainz = bool(musicbrainz_var.get())
        mbids_ok = parameters.write_mbids_allowed(write_tags)
        isrc_ok = parameters.write_isrc_allowed(write_tags, musicbrainz)
        submit_ok = parameters.submit_isrc_allowed(musicbrainz)
        if not mbids_ok and bool(write_mbids_var.get()):
            write_mbids_var.set(False)
        if not isrc_ok and bool(write_isrc_var.get()):
            write_isrc_var.set(False)
        if not submit_ok and bool(submit_isrc_var.get()):
            submit_isrc_var.set(False)
        write_mbids_button.configure(state="normal" if mbids_ok else "disabled")
        write_isrc_button.configure(state="normal" if isrc_ok else "disabled")
        submit_isrc_button.configure(state="normal" if submit_ok else "disabled")

    write_tags_var.trace_add("write", _sync)
    musicbrainz_var.trace_add("write", _sync)
    _sync()


def secret_row(
    parent: tk.Misc,
    label: str,
    variable: tk.StringVar,
    status_variable: tk.StringVar,
    on_save: Callable[[], None] | None,
    on_clear: Callable[[], None] | None,
    *,
    save_text: str,
    target_key: str = "",
    link_text: str = "",
    pady: int | tuple[int, int] = (8, 0),
) -> None:
    """Pack one masked credential row with Save, Clear and a status caption.

    Args:
        parent: Container frame.
        label: Caption naming the credential.
        variable: StringVar bound to the masked entry.
        status_variable: StringVar printed below the row by the status label.
        on_save: Callback the Save button runs.
        on_clear: Callback the Clear button runs.
        save_text: Text of the Save button.
        target_key: Guide section for the link, or ``""`` for no link.
        link_text: Text of the Guide link.
        pady: Pack padding for the label row.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Label(
        row,
        text=label,
        font=styles.FONT_BODY,
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
    ).pack(side=tk.LEFT, padx=(0, 8))
    tk.Entry(
        row,
        textvariable=variable,
        show="*",
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
    tk.Button(
        row,
        text=save_text,
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        command=cast("Callable[..., Any]", on_save),
    ).pack(side=tk.LEFT, padx=(0, 5))
    tk.Button(
        row,
        text="Clear",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        command=cast("Callable[..., Any]", on_clear),
    ).pack(side=tk.RIGHT)
    tk.Label(
        parent,
        textvariable=status_variable,
        font=styles.FONT_CAPTION,
        fg=styles.FG_SUB,
        bg=styles.BG_WHITE,
        wraplength=700,
    ).pack(anchor="w")
    if target_key:
        GuideLink(
            parent,
            target_key,
            text=link_text,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 0))


def fpcalc_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    variable: tk.StringVar,
    on_browse: Callable[[], None] | None,
    *,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack the fpcalc binary field with the shared Browse button.

    Args:
        parent: Container frame.
        spec: The shared parameter description.
        variable: StringVar holding the chosen binary path.
        on_browse: Callback the Browse button runs.
        pady: Pack padding for the row.

    Returns:
        The entry, the Browse button and the caption label.
    """
    return folder_entry_row(
        parent,
        spec.label,
        variable,
        cast("Callable[..., Any]", on_browse),
        label_width=None,
        pady=pady,
    )
