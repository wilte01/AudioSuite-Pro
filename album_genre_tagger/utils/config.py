"""config.py — Album Genre Tagger's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-3).
The scan scope and minimum coverage are saved in the shared
``audio_suite_config.json`` under the keys the parameter definitions name.  The
window, the Master Driver card and a fresh launch read them here, so a surface
opens on the value the other surface saved.

An old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared key is saved.
"""

from __future__ import annotations

from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters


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
    suite_config.save_value(spec.saved_key, bool(value))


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


def load_min_coverage() -> str:
    """Return the saved minimum coverage as canonical whole-percent text.

    Returns:
        A percentage such as ``"50"``; an unusable saved value falls back to
        the default.
    """
    stored = suite_config.load_shared_preference(
        parameters.MIN_COVERAGE.saved_key,
        None,
        legacy_key=_legacy_card_name(parameters.MIN_COVERAGE),
    )
    return parameters.normalize_min_coverage(stored)


def save_min_coverage(value: object) -> None:
    """Persist the minimum coverage as canonical whole-percent text.

    Args:
        value: Coverage from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.MIN_COVERAGE.saved_key,
        parameters.normalize_min_coverage(value),
    )


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.MIN_COVERAGE.key: save_min_coverage,
}
