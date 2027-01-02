"""utils/config.py — ASX Playlist Extractor's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-14).
The scope lives under one top-level shared key; an old nested ``card_settings``
copy is read through ``suite_config.load_tool_preference`` until a shared value
is saved, and the saver table lets the window and card trace user edits through
one path.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters

logger = logging.getLogger(__name__)


def _load_stored(spec: ParameterSpec) -> object:
    """Return a saved value from the shared or legacy store."""
    return suite_config.load_tool_preference(
        spec.saved_key, parameters.STATE_VARIABLES[spec.key]
    )


def load_recursive() -> bool:
    """Return the saved Include subfolders tick, normalized with its spec."""
    return parameters.normalize_recursive(_load_stored(parameters.RECURSIVE))


def save_recursive(value: object) -> None:
    """Save the Include subfolders tick, normalized with its spec."""
    suite_config.save_tool_preference(
        parameters.RECURSIVE.saved_key,
        parameters.normalize_recursive(value),
        label=parameters.RECURSIVE.key,
        logger=logger,
    )


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
}
