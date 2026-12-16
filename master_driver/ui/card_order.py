"""card_order.py — Format the order line for the batch report.

The Utilities tab's display order is the sequential batch order. The per-card
run-order sentences now live in the Master Driver guide's Run Order Notes
table, and the tab header links to that table.

Changed in 3.4.0: initial version — the run-order notes shown on every card and
the order line the batch report prints.
Changed in 3.5.1: the per-card sentences move to the Master Driver guide; this
module keeps the report's order line (Phase 6).
"""

from __future__ import annotations

from collections.abc import Iterable


def format_run_order(names: Iterable[str]) -> str:
    """Return the batch report's order line for the given step names.

    Args:
        names: Step names in the order the batch runs them.

    Returns:
        ``Order: Name -> Name -> ...`` (empty steps give an empty line).
    """
    ordered = list(names)
    if not ordered:
        return ""
    return "Order: " + " \u2192 ".join(ordered)
