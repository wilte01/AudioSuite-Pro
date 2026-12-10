"""launch_failure.py — why a tool launcher refused to start, for the driver.

A ``.pyw`` tool the Master Driver runs validates its argv before it builds a
window.  When that validation refuses — the source folder no longer exists, an
option value is missing — the launcher exits 1, and everything it said went to
stderr: a stream a ``pythonw`` parent never shows.  The driver's dialog could
therefore name only the exit code (``PLAN_feature_expansion.md`` D135), and the
user was left with ``Module failed: Library Statistics Dashboard (exit code
1)`` and no way to know a folder had moved.

This module is the smallest shared channel for that one sentence.
:func:`audio_suite_shared.launcher.parse_cli_args` records the reason it
refused, keyed by the launcher's script name, and
:mod:`master_driver.runner.module_runner` reads it back when a step exits
non-zero.

Design rules:

* It is deliberately separate from :mod:`audio_suite_shared.run_outcome`: that
  note describes a run that *happened* (a caveat on a finished scan), and is
  keyed by manifest id.  This one describes a run that never started, and is
  keyed by the script name the launcher and the driver both hold — no tool
  needs to learn its manifest id to report a startup failure.
* A record never survives its launch: ``parse_cli_args`` clears it before
  parsing, and :class:`~master_driver.batch_orchestrator.BatchOrchestrator`
  clears it again before starting the step, so a stale reason cannot explain a
  later, different failure.
* Records live under ``<logs>/launch_failures/``, so they inherit the
  ``AUDIOSUITE_LOG_DIR`` override and a test run never writes into the shipped
  ``logs/`` tree.
* Recording is best-effort.  The launcher is already on its way out; a
  read-only install or a full disk must not turn a clean ``exit 1`` into a
  traceback.

Changed in 2.5.0: :func:`show_error_dialog` is the one way a launcher shows
an error before any window exists. The three hand-built
Tk-root/withdraw/showerror copies converged onto it, and the reuse lock now
scans ``*.pyw`` so a fourth cannot appear (plan D-42).

Changed in 2.4.3: initial version — a refused launch explains itself
(PLAN_2026-11-03_2.4.3_structure.md D-22).

Changed in 2.9.0: _one_line is the shared text_utils.one_line (C3).
"""
# Changed in 3.3.1: show_notice_dialog() is the launcher notice.

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from .logging_setup import get_logs_dir
from .text_utils import one_line

#: Namespaced like every other shared module, so its records reach the suite
#: log through the ``audio_suite`` logger hierarchy.
logger = logging.getLogger(f"audio_suite.{__name__}")

#: Directory (under the suite logs dir) holding the per-launcher records.
FAILURE_DIR_NAME = "launch_failures"

#: Longest reason kept.  The reason is quoted inside a modal dialog, so a wall
#: of usage text would size the dialog off the screen.
MAX_REASON_CHARS = 300

#: Anything that cannot appear in a file name, collapsed to one underscore.
_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")


def _safe_stem(script_path: str) -> str:
    """Return ``script_path``'s file name reduced to a safe record stem.

    The record is keyed by the script's *stem* because that is the one name the
    launcher (``sys.argv[0]``) and the driver (``BatchStep.script_path``) both
    hold without sharing a manifest id.  Case is folded so a differently-cased
    invocation on a case-insensitive filesystem still finds its record.

    Args:
        script_path: Path to the launcher, as either process sees it.

    Returns:
        A lowercase token of letters, digits, ``_`` and ``-``; ``"launcher"``
        when the path carries no usable stem.
    """
    stem = Path(script_path).stem if script_path else ""
    safe = _UNSAFE.sub("_", stem).strip("_-").lower()
    return safe or "launcher"


def failure_path(script_path: str) -> Path:
    """Return the file holding ``script_path``'s launch-failure reason.

    Args:
        script_path: Path to the launcher script.

    Returns:
        The record's path, whether or not it exists.
    """
    return get_logs_dir() / FAILURE_DIR_NAME / f"{_safe_stem(script_path)}.json"


def _one_line(reason: str) -> str:
    """Collapse ``reason`` to one bounded line.

    Args:
        reason: The text the launcher wrote, possibly spanning lines.

    Returns:
        Whitespace-collapsed text of at most :data:`MAX_REASON_CHARS`
        characters, with an ASCII ellipsis when it was cut.
    """
    return one_line(reason, MAX_REASON_CHARS)


def record_launch_failure(script_path: str, reason: str) -> str:
    """Record *why* the launcher refuses to start, for the driver to show.

    The write is atomic (a temporary file replaced into position), so a driver
    reading the record can never see a half-written document.  Failure to write
    is logged and swallowed: the caller is already exiting, and the exit code
    is the contract that survives.

    Args:
        script_path: Path to the launcher script (``sys.argv[0]`` in the tool).
        reason: The reason as the tool worded it.  Blank text records nothing.

    Returns:
        The reason now stored, or ``""`` when there was nothing to store or the
        record could not be written.
    """
    cleaned = _one_line(reason)
    if not cleaned:
        # A blank reason records nothing *and* drops any earlier one: a record
        # that outlived its launch is exactly what must not explain a failure.
        clear_launch_failure(script_path)
        return ""

    path = failure_path(script_path)
    payload: dict[str, Any] = {
        "launcher": Path(script_path).name,
        "reason": cleaned,
        "recorded": datetime.now().isoformat(timespec="seconds"),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)
    except OSError:
        logger.debug("Could not record the launch failure", exc_info=True)
        return ""
    return cleaned


def read_launch_failure(script_path: str) -> str:
    """Return the reason ``script_path`` last refused to start, or ``""``.

    Args:
        script_path: Path to the launcher script.

    Returns:
        The recorded reason, or ``""`` when none was recorded, the file cannot
        be read, or its content is not a record.  Never raises: this feeds a
        failure dialog, and a damaged file must not replace the real error with
        a traceback.
    """
    try:
        payload = json.loads(failure_path(script_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    reason = payload.get("reason") if isinstance(payload, dict) else None
    return _one_line(reason) if isinstance(reason, str) else ""


def clear_launch_failure(script_path: str) -> None:
    """Forget ``script_path``'s reason; safe when nothing was recorded.

    Args:
        script_path: Path to the launcher script.
    """
    try:
        failure_path(script_path).unlink()
    except OSError:
        return


def show_error_dialog(title: str, message: str) -> None:
    """Show a blocking error dialog before any window exists.

    A ``pythonw`` launcher that fails before its entry point has no root to
    parent a message to, so it builds a withdrawn one for the duration of the
    call. The sequence is short and easy to get subtly wrong - a root left
    alive when the dialog itself fails - so it lives here once and the
    launchers call it.

    ``tkinter`` is imported inside the call: this module is imported by the
    guard path and by the CLI, and neither may need a display.

    Args:
        title: The dialog's title.
        message: The text to show.

    Raises:
        Exception: Whatever Tk raised. Deliberately not swallowed: the launcher
            logs it beside the failure it was trying to report, because the
            traceback is the only evidence that the dialog was the broken part.
    """
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    try:
        root.withdraw()
        messagebox.showerror(title, message)
    finally:
        root.destroy()


def show_notice_dialog(
    title: str,
    message: str,
    *,
    on_dismiss: Callable[[], None] | None = None,
) -> None:
    """Show a launcher notice the user can copy from and switch off.

    A message box cannot be copied from, so a new user on a fresh machine met
    the missing-tool report in every program and could not copy the install
    command out of it.  This window keeps the same blocking place in the launch
    sequence and adds **Copy** for the text and **Do not show this again** for
    the repeat; the caller owns what that tick means.

    ``tkinter`` is imported inside the call: this module is imported by the
    guard path and by the CLI, and neither may need a display.

    Args:
        title: The window title.
        message: The text to show, wrapped and read-only.
        on_dismiss: Called once when the window closes with the tick set.
    """
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    window = tk.Toplevel(root)
    window.title(title)
    window.geometry("580x340")

    body = tk.Text(window, wrap="word", height=12, bg="white", fg="black")
    body.insert("1.0", message)
    body.configure(state="disabled")
    body.pack(fill="both", expand=True, padx=12, pady=(12, 6))

    dismiss = tk.BooleanVar(window, value=False)
    copied = tk.StringVar(window, value="")

    def _copy() -> None:
        """Put the whole report on the clipboard, command included."""
        root.clipboard_clear()
        root.clipboard_append(message)
        copied.set("Copied.")

    def _close() -> None:
        """Close, remembering the dismissal when it was ticked."""
        if dismiss.get() and on_dismiss is not None:
            on_dismiss()
        root.destroy()

    row = tk.Frame(window)
    row.pack(fill="x", padx=12, pady=(0, 12))
    tk.Checkbutton(row, text="Do not show this again", variable=dismiss).pack(
        side="left"
    )
    tk.Label(row, textvariable=copied).pack(side="left", padx=(8, 0))
    tk.Button(row, text="Close", command=_close).pack(side="right")
    tk.Button(row, text="Copy", command=_copy).pack(side="right", padx=(0, 6))

    window.protocol("WM_DELETE_WINDOW", _close)
    window.grab_set()
    root.mainloop()


__all__ = [
    "FAILURE_DIR_NAME",
    "MAX_REASON_CHARS",
    "clear_launch_failure",
    "failure_path",
    "read_launch_failure",
    "record_launch_failure",
    "show_error_dialog",
    "show_notice_dialog",
]
