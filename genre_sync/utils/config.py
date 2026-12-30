"""utils/config.py — Genre Sync's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md
W3-10). The scope lives under one top-level shared key; an old nested
``card_settings`` copy is read until a shared value is saved, and the saver
table lets the window and card trace user edits through one path.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters

logger = logging.getLogger(__name__)


def _legacy_card_name(spec: ParameterSpec) -> str:
    """Return the old nested ``card_settings`` name for *spec*."""
    return parameters.STATE_VARIABLES[spec.key]


def _load_switch(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=_legacy_card_name(spec)
    )
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_switch(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    try:
        suite_config.save_value(spec.saved_key, bool(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders.

    Returns:
        The saved boolean, or ``DEFAULT_RECURSIVE_SCAN`` when unusable.
    """
    return _load_switch(parameters.RECURSIVE)


def save_recursive(value: object) -> None:
    """Persist the scan scope.

    Args:
        value: Whether discovery also reads the folder's sub-folders.
    """
    _save_switch(parameters.RECURSIVE, value)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
}
