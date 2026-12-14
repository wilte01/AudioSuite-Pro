"""tests/test_tk_cleanup.py — the freed window is gone from the root's tree.

``tests/tk_cleanup.destroy_tk_tree`` frees a window's whole subtree with one
Tcl call instead of one round trip per widget, and it must leave the shared
root's Python ``children`` map in a state the session teardown can walk.  The
first version of the helper freed the Toplevel through Tk but left it in its
parent's map, so ``pytest_unconfigure`` walked into the dead window, asked Tk
to delete callback commands the helper had already removed, raised
``TclError: can't delete Tcl command`` and the whole suite exited 1 while every
test passed.  It surfaced at ``tests/test_theme_contrast.py``, whose window is
the first one the helper frees on the shared root.

A first attempt at the detach looked the entry up by the widget's path; tkinter
keys the map by the child's own name (``!toplevel`` against ``.!toplevel``), so
it removed nothing and only the command clearing hid the defect.

These two tests are that lock: the freed window is not in the tree the root
walks, and destroying a container that held it never visits it.

Changed in 3.3.1: new lock for the exit-1 teardown defect above.  The lock
lands after the ``v3.3.0`` tag, so its note names the release that will carry
it rather than the published one.
Changed in 3.4.0: the second lock is the pending-timer leak.  A freed window's
``after`` timer used to stay armed on the shared interpreter, naming a callback
command the helper had already removed; tkinter names those commands by Python
object address, so a later window could register the same name and the old
timer ran it.  That is how a modal message box opened inside a later test and
hung the whole suite.
"""

from __future__ import annotations

import tkinter as tk

import pytest

from tests.tk_cleanup import destroy_tk_tree


def test_the_freed_window_leaves_the_shared_root_tree(root: tk.Tk) -> None:
    """The root's own map no longer holds the window the helper freed.

    The window is built on the shared root, as ``test_theme_contrast`` builds
    its one, so this is the map the session teardown walks.  It carries a real
    Tcl callback: the binding's command must be gone from the interpreter, and
    destroying the window again must not raise - a stale ``destroy()`` that
    still lists the renamed command is the ``TclError`` this defect was.
    """
    window = tk.Toplevel(root)
    window.withdraw()
    command = window.bind("<Configure>", lambda event: None)

    destroy_tk_tree(window)

    assert not window.winfo_exists(), "the helper must free the window itself"
    assert command not in root.tk.call("info", "commands", command), (
        "the binding's Tcl command is still in the interpreter, so the helper "
        "renamed nothing and left interpreter state behind"
    )
    assert window not in root.children.values(), (
        "the shared root still lists the freed window, so its teardown walk "
        "reaches a dead tree - this is the exit-1 defect"
    )
    window.destroy()


def test_a_freed_window_leaves_no_pending_timer_armed(root: tk.Tk) -> None:
    """The window's own ``after`` timer is cancelled with the window.

    Tk's ``destroy`` does not touch timers, and the helper removes the Tcl
    command the timer names, so a survivor used to fire into a freed name - and
    into any later callback registered under that reused name.  The probe here
    is Tk's own list of pending timers, so "cancelled" is measured rather than
    inferred from the callback not running.
    """
    window = tk.Toplevel(root)
    window.withdraw()
    fired: list[str] = []
    after_id = window.after(300, lambda: fired.append("fired"))
    assert after_id in root.tk.call("after", "info"), (
        "the timer was never scheduled, so this lock would prove nothing"
    )

    destroy_tk_tree(window)

    assert after_id not in root.tk.call("after", "info"), (
        "the freed window left a timer armed on the shared interpreter; it now "
        "names a Tcl command the helper removed, so it fires into a freed name "
        "and can run whichever later callback reuses it"
    )
    assert fired == [], "the freed window's timer ran after the window was gone"


def test_destroying_a_container_never_visits_the_freed_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The teardown walk cannot reach the freed window, and cannot raise.

    The spy records every widget ``Misc.destroy`` is called on, so "not
    visited" is measured rather than inferred.  The window carries a real Tcl
    callback, so the walk into it would find the commands the helper has
    already removed - the TclError that ended the run with exit 1.
    """
    holder = tk.Frame(parent)
    window = tk.Toplevel(holder)
    window.withdraw()
    window.bind("<Configure>", lambda event: None)
    destroy_tk_tree(window)

    visited: list[tk.Misc] = []
    destroy = tk.Misc.destroy

    def recording_destroy(widget: tk.Misc) -> None:
        visited.append(widget)
        destroy(widget)

    monkeypatch.setattr(tk.Misc, "destroy", recording_destroy)
    holder.destroy()

    assert visited, "the teardown walk destroyed nothing, so the spy proves nothing"
    assert window not in visited, (
        "destroying the container visited the freed window; Tk then deletes "
        "commands the helper already removed and the session exits 1"
    )
