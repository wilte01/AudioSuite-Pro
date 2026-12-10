"""run_stop.py — the one "stop after this file" signal a run checks.

A batch window can now stop without killing the process (2026-12-10, phase 2 of
``PLAN_2026-12-10_user_experience.md``).  The rule the user agreed is *stop
after the current file*: the file already being written finishes and keeps its
result, the report is still written, and the files not started are skipped.

The signal is one process-wide event rather than a per-tool flag because a
window runs one batch at a time (the folder claim in ``run_lock`` enforces it),
and because the check has to sit in the shared loops every tool already calls
(``BaseFileProcessor.process_batch``, the parallel pool and the analysis
workflow).  A per-tool flag would have to be threaded through twenty-seven
windows and would drift.

Changed in 3.3.1: the Stop button's signal.
Changed in 3.3.1: a tool with its own loop writes ``stopped_note``.
"""

from __future__ import annotations

import threading

#: Set while the user has asked the current run to stop.
_STOP = threading.Event()


def request_stop() -> None:
    """Ask the running batch to stop after the file it is working on."""
    _STOP.set()


def stop_requested() -> bool:
    """Return ``True`` when the user has asked the current run to stop."""
    return _STOP.is_set()


def clear_stop() -> None:
    """Forget an earlier request, so the next run starts unstoppped."""
    _STOP.clear()


def stopped_note(remaining: int, unit: str = "file") -> str:
    """Return the report line a run writes for the items it did not start.

    A tool with its own loop writes it once, in place of the lines it never
    reached, so a stopped run's report says what is missing instead of ending
    as though the folder were finished.  *unit* is the loop's own word: a
    folder loop stops between albums, so it says ``folder(s)``.
    """
    return f"STOPPED: {remaining} {unit}(s) not started.\n"


__all__ = ["clear_stop", "request_stop", "stop_requested", "stopped_note"]
