"""Read Tk widget trees in visible pack/grid layout order (D43).

Changed in 3.7.0: new helper so order tests follow what the user sees instead
of widget creation order.

``winfo_children()`` lists widgets in creation order, which can differ from
where they appear on screen when a layout repacks them.  These helpers walk
``pack_slaves()`` in packing order and ``grid_slaves()`` sorted by row and
column.  Children that neither manager owns (for example a frame placed in a
canvas window) are still visited, after the managed children, in creation
order.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any


def _grid_key(child: Any) -> tuple[int, int]:
    """Return a widget's grid position as (row, column) integers."""
    info = child.grid_info()
    return (int(info.get("row", 0)), int(info.get("column", 0)))


def layout_children(widget: Any) -> list[Any]:
    """Return *widget*'s direct children in visible pack/grid layout order."""
    packed = list(widget.pack_slaves())
    gridded = sorted(widget.grid_slaves(), key=_grid_key)
    managed = packed + gridded
    if managed:
        return managed + [
            child for child in widget.winfo_children() if child not in managed
        ]
    return list(widget.winfo_children())


def layout_widgets(widget: Any) -> list[Any]:
    """Return every descendant of *widget* in visible layout order."""
    found: list[Any] = []
    for child in layout_children(widget):
        found.append(child)
        found.extend(layout_widgets(child))
    return found


def layout_texts(
    widget: Any,
    kinds: tuple[type, ...] = (tk.Label, tk.Checkbutton),
) -> list[str]:
    """Return the text of *kinds* under *widget* in visible layout order."""
    texts: list[str] = []
    for child in layout_widgets(widget):
        if isinstance(child, kinds) and "text" in child.keys():
            texts.append(str(child.cget("text")))
    return texts
