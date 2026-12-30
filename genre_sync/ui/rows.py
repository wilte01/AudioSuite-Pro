"""ui/rows.py — Genre Sync controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md
W3-10). The preference write traces delegate to the shared helper in
``audio_suite_shared.ui_rows``, so the standalone window and the Master Driver
card save the scope through the same saver table.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Mapping

from audio_suite_shared.ui_rows import trace_preferences as _trace_preferences

from ..utils import config as genre_sync_config


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it (D3, W3-10)."""
    _trace_preferences(
        variables,
        genre_sync_config.PREFERENCE_SAVERS,
        owner=owner,
        flag=flag,
    )
