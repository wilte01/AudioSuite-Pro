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
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Iterator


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
    master = widget.master
    if master is not None:
        master.children.pop(widget._name, None)
    if not widget.winfo_exists():
        return
    root_widget = widget._root()
    widget_path = str(widget)
    names: list[str] = []
    for node in _walk(widget):
        if node._tclCommands:
            names.extend(node._tclCommands)
            # Cleared with the rename below, so a later ``destroy()`` of the
            # freed widget cannot ask Tk to delete a command that is gone.
            node._tclCommands = []
        node.children.clear()
    # The Python side no longer lists any child, so this single Tcl command
    # frees the whole tree instead of one widget per round trip.
    root_widget.tk.call("destroy", widget_path)
    if names:
        script = ";".join(f"rename {name} {{}}" for name in names)
        root_widget.tk.call("eval", script)
