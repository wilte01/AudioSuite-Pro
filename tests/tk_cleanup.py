"""Destroy a Tk widget tree in one Tcl call.

Changed in 3.3.0: new module.  ``tkinter.Misc.destroy`` walks a widget's
children in Python and issues one Tcl call per widget, so tearing down a built
window one level deep costs a round trip for every widget inside it.  Measured
on the Master Driver's window (2,450 widgets) that was ~2.7 s per test, and the
GUI-heavy band of the suite spent more time tearing windows down than running
its tests - it is what pushed the floor CI leg past its 60-minute deadline.
Tk's own ``destroy`` command frees the whole tree in C in a single call, so
this helper empties the Python-side bookkeeping first, then makes that one
call, then removes every Tcl callback command the old tree registered.

What it must keep: a widget's Python callbacks (a Scale's ``command``, a
binding) are registered as interpreter-level Tcl commands, and Tk's destroy
does not remove those.  ``Misc.destroy`` removes them one ``deletecommand`` at
a time; this module collects the names from the tree first and removes them all
in one ``eval`` call, so nothing is left behind in the interpreter.  The
destroyed widget is also taken out of its parent's Python ``children`` map, as
tkinter's own ``BaseWidget.destroy`` does, so a later ``destroy()`` of a shared
root cannot walk into the dead subtree.
``tests/test_tk_cleanup.py`` locks both halves of that.

Changed in 3.3.1: the detach is the one line ``tkinter.BaseWidget.destroy``
writes - ``master.children.pop(widget._name, None)`` - in place of the
identity loop that looked the entry up by the widget's path, which tkinter
never uses as a key.  Behaviour is unchanged; the lock lands with this edit.

Changed in 3.4.0: the helper also cancels the tree's pending ``after`` timers,
because Tk's ``destroy`` does not.  ``widget.after`` schedules a timer that
names the Tcl command tkinter made for the callback, and that command is
removed below, so a surviving timer fires into a freed name - and tkinter
names those commands by Python object address, so a later callback can be
registered under the same name and the old timer runs it.  That is how a
message box from one window opened inside a later test's window: the suite
hung on a modal dialog nothing could answer.  ``_pending_after_ids`` finds
the timers that name a command this tree registered and cancels them.

Changed in 3.4.0: ``armed_after_ids`` and ``cancel_after_timers`` let the root
``conftest.py`` cancel every timer a test left armed, and fail the test whose
timer names a command Tk no longer knows - instead of waiting for that timer to
fire into a later test.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Iterable, Iterator
from typing import Any


def armed_after_ids(tk_root: tk.Misc) -> set[str]:
    """Return the ids of every timer Tk still has armed on this interpreter.

    ``after info`` is Tk's own list, so a caller can read it before and after a
    test body and act on the timers the test scheduled and never cancelled -
    ``destroy`` does not touch a timer, so a window that is gone can still leave
    one armed.

    Args:
        tk_root: Any widget on the interpreter that owns the timers.

    Returns:
        The armed timer ids; empty when the interpreter has none or is gone.
    """
    try:
        pending = tk_root.tk.call("after", "info")
    except tk.TclError:  # pragma: no cover - an interpreter already gone
        return set()
    return {str(after_id) for after_id in pending}


def _after_words(tk_root: tk.Misc, after_id: str) -> list[str]:
    """Return the words of one timer's script, whichever shape Tk returned.

    Tk answers with one string, or with a tuple of script and kind on Tk 9, so
    both shapes are read as a word list.  A timer's script is its callback's Tcl
    command name, possibly followed by arguments, so callers compare whole
    tokens - a substring test would act on an unrelated command whose name
    merely contains this one.

    Args:
        tk_root: Any widget on the interpreter that owns the timer.
        after_id: The id ``after info`` reported.

    Returns:
        The script's words, the first of which is the callback's command name;
        empty when the timer fired between the two reads.
    """
    try:
        script: Any = tk_root.tk.call("after", "info", after_id)
    except tk.TclError:  # pragma: no cover - fired between the two reads
        return []
    if isinstance(script, tuple):
        return [str(part) for part in script]
    try:
        return [str(part) for part in tk_root.tk.splitlist(script)]
    except tk.TclError:  # pragma: no cover - a script Tk cannot split
        return str(script).split()


def _pending_after_ids(tk_root: tk.Misc, names: list[str]) -> list[str]:
    """Return the ids of every pending timer that names one of *names*.

    Args:
        tk_root: Any widget on the interpreter that owns the timers.
        names: The Tcl command names the freed tree registered.

    Returns:
        The timer ids to cancel; empty when the tree scheduled none.
    """
    if not names:
        return []
    registered = set(names)
    return [
        after_id
        for after_id in sorted(armed_after_ids(tk_root))
        if registered.intersection(_after_words(tk_root, after_id))
    ]


def cancel_after_timers(tk_root: tk.Misc, after_ids: Iterable[str]) -> list[str]:
    """Cancel timers, and describe each one whose callback command is gone.

    Tk's ``destroy`` command does not cancel a timer, and a widget's own
    ``destroy`` deletes the command its timer names - so a timer armed on a
    freed widget holds a name nothing answers to.  tkinter names each command by
    Python object address, a later window can register the same name, and the
    old timer then runs that callback: it is how a message box from one test's
    window opened inside a later test and blocked the run.

    Args:
        tk_root: Any widget on the interpreter that owns the timers.
        after_ids: The timer ids to cancel.

    Returns:
        One description per timer whose command no longer exists; empty when
        every cancelled timer still ran a live command.
    """
    dangling: list[str] = []
    for after_id in after_ids:
        words = _after_words(tk_root, after_id)
        if words and not tk_root.tk.call("info", "commands", words[0]):
            dangling.append(f"{after_id} ({words[0]!r})")
        try:
            tk_root.tk.call("after", "cancel", after_id)
        except tk.TclError:  # pragma: no cover - fired while being cancelled
            continue
    return dangling


def _walk(widget: tk.Misc) -> Iterator[tk.Misc]:
    """Yield *widget* and every descendant it still knows about."""
    yield widget
    for child in list(widget.children.values()):
        yield from _walk(child)


def destroy_tk_tree(widget: tk.Misc) -> None:
    """Destroy *widget* and its whole subtree with one Tcl call.

    Args:
        widget: The window or frame to destroy.  Anything still packed inside
            it goes with it.
    """
    # tkinter's own ``BaseWidget.destroy`` takes the widget out of this map,
    # keyed by the child's name ("!toplevel") - not by its path
    # (".!toplevel"); Tk's ``destroy`` command does not, so the entry is
    # removed here or the parent keeps a dead child in its walk.
    # ``_name``, ``_root`` and ``_tclCommands`` are where tkinter keeps its own
    # bookkeeping; the stubs omit them, and the root ``conftest.py`` imports
    # this module, so they are read by name rather than behind a ``type:
    # ignore``.
    master = widget.master
    if master is not None:
        master.children.pop(getattr(widget, "_name"), None)
    if not widget.winfo_exists():
        return
    root_widget: tk.Misc = getattr(widget, "_root")()
    widget_path = str(widget)
    names: list[str] = []
    for node in _walk(widget):
        commands: list[str] = getattr(node, "_tclCommands")
        if commands:
            names.extend(commands)
            # Cleared with the rename below, so a later ``destroy()`` of the
            # freed widget cannot ask Tk to delete a command that is gone.
            setattr(node, "_tclCommands", [])
        node.children.clear()
    for after_id in _pending_after_ids(root_widget, names):
        root_widget.tk.call("after", "cancel", after_id)
    # The Python side no longer lists any child, so this single Tcl command
    # frees the whole tree instead of one widget per round trip.
    root_widget.tk.call("destroy", widget_path)
    if names:
        script = ";".join(f"rename {name} {{}}" for name in names)
        root_widget.tk.call("eval", script)
