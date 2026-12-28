"""cd_ripper/ui/rows.py - the CD Ripper rows the window and card share.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-3).
The format-dependent Quality slider and the dependent-control wiring live here
once, so the standalone window and the Master Driver card cannot drift apart.
"""

import tkinter as tk

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import choice_slider_row, update_choice_slider
from cd_ripper.core import parameters
from cd_ripper.core.cd_ripper_config import normalize_read_attempts
from cd_ripper.core.metadata_resolver import (
    copy_enabled_for_verify_mode,
    read_attempts_enabled,
    verify_mode_for_test_and_copy,
)


def quality_slider_row(
    parent: tk.Misc,
    format_var: tk.StringVar,
    quality_var: tk.StringVar,
    *,
    label_width: int = 22,
    length: int = 180,
    pady: int | tuple[int, int] = 1,
) -> tuple[tk.Frame, tk.Scale]:
    """Pack the Quality row and keep its slider on the format's own levels.

    One slider follows the output format: a format change updates its choices
    in place, so its widget identity and the variable's label text stay the
    same.

    Args:
        parent: Container frame.
        format_var: The output format variable (display name or stored id).
        quality_var: The quality variable, carrying the chosen level label.
        label_width: Character width reserved for the label column.
        length: Track length in pixels.
        pady: Pack padding for the row.

    Returns:
        The row frame and the Scale.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    initial = parameters.quality_choices(str(format_var.get()))
    scale = choice_slider_row(
        row,
        parameters.QUALITY_LABEL,
        quality_var,
        initial,
        range_text=parameters.quality_range_text(initial),
        label_width=label_width,
        length=length,
    )

    def _sync_format(*_args: object) -> None:
        choices = parameters.quality_choices(str(format_var.get()))
        update_choice_slider(
            scale, choices, range_text=parameters.quality_range_text(choices)
        )

    format_var.trace_add("write", _sync_format)
    return row, scale


def bind_dependency_rows(
    verify_var: tk.Variable,
    test_and_copy_var: tk.Variable,
    read_mode_var: tk.Variable,
    attempts_entry: tk.Entry,
) -> None:
    """Keep Verify Rips, Test and Copy and Read Attempts in step.

    Ticking Test and Copy while Verify Rips is Off changes Verify Rips to
    Twice; choosing Verify Rips Off clears Test and Copy; Read Attempts is
    enabled only in Paranoid mode.  The rules themselves live in
    :mod:`cd_ripper.core.metadata_resolver`; this binds both surfaces to them.

    Args:
        verify_var: The Verify Rips mode variable.
        test_and_copy_var: The Test and Copy switch variable.
        read_mode_var: The Read Mode variable.
        attempts_entry: The Read Attempts entry widget to enable or disable.
    """

    def _sync_test_and_copy(*_args: object) -> None:
        mode = str(verify_var.get())
        wanted = verify_mode_for_test_and_copy(bool(test_and_copy_var.get()), mode)
        if wanted != mode:
            verify_var.set(wanted)

    def _sync_verify_mode(*_args: object) -> None:
        current = bool(test_and_copy_var.get())
        wanted = copy_enabled_for_verify_mode(str(verify_var.get()), current)
        if wanted != current:
            test_and_copy_var.set(wanted)

    def _sync_attempts(*_args: object) -> None:
        enabled = read_attempts_enabled(str(read_mode_var.get()))
        attempts_entry.configure(state="normal" if enabled else "disabled")

    test_and_copy_var.trace_add("write", _sync_test_and_copy)
    verify_var.trace_add("write", _sync_verify_mode)
    read_mode_var.trace_add("write", _sync_attempts)
    _sync_test_and_copy()
    _sync_attempts()


def bind_read_attempts_commit(entry: tk.Entry, var: tk.StringVar) -> None:
    """Write the canonical read-attempt count back when the entry commits.

    The write trace saves the normalized value to the shared store, but the
    entry keeps the user's in-progress text until FocusOut or Return; this
    binding then shows the value the store actually holds.

    Args:
        entry: The Read Attempts entry widget.
        var: The StringVar bound to that entry.
    """

    def _commit(_event: object = None) -> None:
        normalized = normalize_read_attempts(var.get())
        if var.get() != normalized:
            var.set(normalized)

    entry.bind("<FocusOut>", _commit, add="+")
    entry.bind("<Return>", _commit, add="+")
