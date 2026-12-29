"""config.py — Album Art Sync's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-4).
The scan scope, embedded resolution, minimum image dimension, album match
threshold and purge switch are saved in the shared ``audio_suite_config.json``
under the keys the parameter definitions name.  The window, the Master Driver
card and a fresh launch read them here, so a surface opens on the value the
other surface saved.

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


def _load_choice(spec: ParameterSpec, normalizer: Callable[[object], str]) -> str:
    """Return a saved choice-slider value in canonical text."""
    stored = suite_config.load_shared_preference(
        spec.saved_key,
        None,
        legacy_key=_legacy_card_name(spec),
    )
    return normalizer(stored)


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


def load_embed_size() -> str:
    """Return the saved embedded resolution as canonical pixel text.

    Returns:
        A stop such as ``"800"``; an unusable saved value falls back to the
        default.
    """
    return _load_choice(parameters.EMBED_SIZE, parameters.normalize_embed_size)


def save_embed_size(value: object) -> None:
    """Persist the embedded resolution as canonical pixel text.

    Args:
        value: Resolution from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.EMBED_SIZE.saved_key,
        parameters.normalize_embed_size(value),
    )


def load_min_dimension() -> str:
    """Return the saved minimum image dimension as canonical pixel text.

    Returns:
        A stop such as ``"500"``; an unusable saved value falls back to the
        default.
    """
    return _load_choice(parameters.MIN_DIMENSION, parameters.normalize_min_dimension)


def save_min_dimension(value: object) -> None:
    """Persist the minimum image dimension as canonical pixel text.

    Args:
        value: Dimension from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.MIN_DIMENSION.saved_key,
        parameters.normalize_min_dimension(value),
    )


def load_match_threshold() -> str:
    """Return the saved album match threshold as canonical two-decimal text.

    Returns:
        A stop such as ``"0.85"``; an unusable saved value falls back to the
        default.
    """
    return _load_choice(
        parameters.MATCH_THRESHOLD, parameters.normalize_match_threshold
    )


def save_match_threshold(value: object) -> None:
    """Persist the album match threshold as canonical two-decimal text.

    Args:
        value: Threshold from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.MATCH_THRESHOLD.saved_key,
        parameters.normalize_match_threshold(value),
    )


def load_purge() -> bool:
    """Return whether the saved run purges hidden system artwork files."""
    return _load_switch(parameters.PURGE)


def save_purge(value: object) -> None:
    """Persist the purge switch.

    Args:
        value: Whether a run removes hidden system artwork before embedding.
    """
    _save_switch(parameters.PURGE, value)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.EMBED_SIZE.key: save_embed_size,
    parameters.MIN_DIMENSION.key: save_min_dimension,
    parameters.MATCH_THRESHOLD.key: save_match_threshold,
    parameters.PURGE.key: save_purge,
}
