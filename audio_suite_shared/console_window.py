"""console_window.py — one console window for a launcher's burst of runs.

A launcher that starts a command once per selected file - MusicBee's external
application does - has Windows create a console window for *every* launched
program, because the player is a windowed program starting a console one.
Ten selected tracks therefore opened ten command windows over one album.  Since
3.0.0 only the first launch does the work (``folder_run_lock`` refuses the
others), but every refused launch still showed its own window for as long as
its interpreter took to start - measured at about two seconds on 2026-11-29 -
so several were open at once and the album's work was lost among them.

The window is created before any Python code runs, so it cannot be prevented
from inside; it can, however, be hidden the moment the process knows it was
launched for this run alone.  :func:`hide_launcher_console` does that at the
point the CLI module is imported, before the tool packages are imported, and
the run that actually starts working shows its window again:

* a console shared with the shell a user is typing in hosts the shell too, so
  an interactive ``audiosuite`` run is left exactly as it was;
* a console a launcher created for this process hosts only this process and
  the launcher that started it, so it is hidden at once;
* a run that ends up doing nothing (refused by the folder lock) keeps its
  window hidden while it presents its refusal - nobody is watching a launcher's
  console, and the refusal is in ``logs/audiosuite_cli.log`` either way.

Nothing here is Windows-specific in effect: every function is a no-op
elsewhere, and a platform where ``ctypes`` cannot reach the console simply
leaves the window visible.

Changed in 3.0.0: new module - the burst's extra launches stop opening a
command window each.
Changed in 3.0.0: ``window_is_hidden`` reports the hidden state, so a held
window (``--no-end``) never waits for a user who cannot see its prompt.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from typing import Any

logger = logging.getLogger(f"audio_suite.{__name__}")

#: ``ShowWindow``'s commands for the two states this module sets.
_SW_HIDE = 0
_SW_SHOW = 5

#: ``GetConsoleProcessList`` fills this many entries; a console with more
#: attached processes than this is a shell's, which is never hidden.
_MAX_CONSOLE_PROCESSES = 64

#: ``OpenProcess``'s right to read an image's path without full access.
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

#: ``QueryFullProcessImageNameW``'s buffer length, in characters.
_MAX_PATH = 260

#: The programs a user types in.  A console they own is never hidden, and
#: their image - not the number of attached processes - is what says so: a
#: launcher and this process are two attached processes exactly as a shell and
#: this process are, but only one of the two consoles belongs to a person.
_SHELL_IMAGES = frozenset(
    {
        "bash.exe",
        "cmd.exe",
        "fish.exe",
        "mintty.exe",
        "powershell.exe",
        "pwsh.exe",
        "sh.exe",
        "tmux.exe",
        "wt.exe",
        "zsh.exe",
    }
)

#: Whether this process hid its own console window and has not shown it since.
_hidden = False

#: Whether a run that did no work keeps its window hidden while it reports why.
_restore_suppressed = False

#: The cached DLL handles; ``None`` until first use.
_kernel32: Any = None
_user32: Any = None


def hide_launcher_console() -> bool:
    """Hide this process's console when Windows created it for this launch.

    A console shared with the shell a user is typing in hosts the shell itself,
    so the attached processes are more than this process and its launcher.  A
    console created for a launcher's single invocation hosts only those two,
    and hiding it is what keeps a burst of launches to one window.

    Returns:
        True when this launch's window was hidden.
    """
    attached = _attached_process_ids()
    if attached is None:
        return False
    if not set(attached) <= {os.getpid(), os.getppid()}:
        logger.debug(
            "Console hosts %d processes; leaving its window visible", len(attached)
        )
        return False
    parent = _parent_process_name()
    if parent in _SHELL_IMAGES:
        logger.debug("Console belongs to %s; leaving its window visible", parent)
        return False
    return hide_own_console()


def hide_own_console() -> bool:
    """Hide this process's console window.

    Returns:
        True when the window is hidden, including when it already was.
    """
    global _hidden
    if _hidden:
        return True
    if not _set_visibility(False):
        return False
    _hidden = True
    logger.debug("Console window hidden for this launch")
    return True


def window_is_hidden() -> bool:
    """Return whether this process hid its console window.

    A launch a burst refused keeps its window hidden while it reports why, so
    a ``--no-end`` prompt would wait where nobody can see it.  The hold reads
    this before it writes anything, because every console line goes through
    :func:`audio_suite_shared.cli_base._echo`, which shows the window again.

    Returns:
        True when this process hid its console and has not shown it since.
    """
    return _hidden


def show_own_console() -> bool:
    """Show the console window this process hid.

    Called by the run that starts doing the work, so the one window a burst
    keeps is the one the user can watch.  A run that is refusing to do anything
    calls :func:`suppress_console_restore` first and stays hidden.

    Returns:
        True when a hidden window was made visible again.
    """
    global _hidden
    if not _hidden or _restore_suppressed:
        return False
    if not _set_visibility(True):
        return False
    _hidden = False
    logger.debug("Console window shown for the run that is doing the work")
    return True


def suppress_console_restore() -> None:
    """Keep this launch's console hidden while it reports why it did nothing."""
    global _restore_suppressed
    _restore_suppressed = True


def _set_visibility(visible: bool) -> bool:
    """Set this console window's visibility, reporting whether there is one."""
    window = _console_window_handle()
    if not window:
        return False
    try:
        _user32_dll().ShowWindow(window, _SW_SHOW if visible else _SW_HIDE)
    except (AttributeError, OSError) as exc:
        logger.debug("Console window visibility unchanged: %s", exc)
        return False
    return True


def _console_window_handle() -> int:
    """Return this console's window handle, or 0 when there is no console."""
    if sys.platform != "win32":
        return 0
    try:
        return int(_kernel32_dll().GetConsoleWindow())
    except (AttributeError, OSError) as exc:
        logger.debug("No console window to change: %s", exc)
        return 0


def _attached_process_ids() -> list[int] | None:
    """Return the PIDs sharing this console, or None when it has none."""
    if sys.platform != "win32":
        return None
    try:
        kernel32 = _kernel32_dll()
        buffer = (ctypes.c_uint32 * _MAX_CONSOLE_PROCESSES)()
        count = int(kernel32.GetConsoleProcessList(buffer, _MAX_CONSOLE_PROCESSES))
    except (AttributeError, OSError) as exc:
        logger.debug("Console processes unreadable: %s", exc)
        return None
    if count <= 0:
        return None
    return [int(pid) for pid in buffer[:count]]


def _parent_process_name() -> str | None:
    """Return the file name of this process's parent, lower-cased, or None."""
    if sys.platform != "win32":
        return None
    try:
        kernel32 = _kernel32_dll()
        handle = kernel32.OpenProcess(
            _PROCESS_QUERY_LIMITED_INFORMATION, False, os.getppid()
        )
        if not handle:
            return None
        try:
            size = ctypes.c_uint32(_MAX_PATH)
            buffer = ctypes.create_unicode_buffer(_MAX_PATH)
            if not kernel32.QueryFullProcessImageNameW(
                handle, 0, buffer, ctypes.byref(size)
            ):
                return None
            return os.path.basename(buffer.value).lower()
        finally:
            kernel32.CloseHandle(handle)
    except (AttributeError, OSError) as exc:
        logger.debug("Parent process unreadable: %s", exc)
        return None


def _kernel32_dll() -> Any:
    """Return the cached ``kernel32`` handle."""
    global _kernel32
    if _kernel32 is None:
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    return _kernel32


def _user32_dll() -> Any:
    """Return the cached ``user32`` handle."""
    global _user32
    if _user32 is None:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
    return _user32
