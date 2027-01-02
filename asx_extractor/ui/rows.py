"""ui/rows.py — ASX Playlist Extractor controls shared by both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-14).
The preference write traces delegate to the shared helper in
``audio_suite_shared.ui_rows``, so the standalone window and the Master Driver
card save the scope through the same saver table.
"""

from __future__ import annotations

from audio_suite_shared.ui_rows import preference_tracer

from ..core import parameters
from ..utils import config as asx_config

__all__ = [
    "trace_card_preferences",
    "trace_window_preferences",
]

trace_window_preferences = preference_tracer(
    parameters.WINDOW_VARIABLES,
    asx_config.PREFERENCE_SAVERS,
    flag="_asx_preferences_traced",
)
trace_card_preferences = preference_tracer(
    parameters.STATE_VARIABLES,
    asx_config.PREFERENCE_SAVERS,
    flag="_asx_preferences_traced",
)
