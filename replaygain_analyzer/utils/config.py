"""config.py — ReplayGain Analyzer's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-2).
The scan scope, target loudness, Tag format and lossless MP3 gain switch are
saved in the shared ``audio_suite_config.json`` under the keys the parameter
definitions name.  The window, the Master Driver card and a fresh launch read
them here, so a surface opens on the value the other surface saved.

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


def load_target_lufs() -> str:
    """Return the saved target loudness as canonical text.

    Returns:
        A permitted stop such as ``-16.0``; an unusable saved value falls back
        to the default stop.
    """
    stored = suite_config.load_shared_preference(
        parameters.TARGET_LUFS.saved_key,
        None,
        legacy_key=_legacy_card_name(parameters.TARGET_LUFS),
    )
    return parameters.normalize_target_lufs(stored)


def save_target_lufs(value: object) -> None:
    """Persist the target loudness in canonical stop text.

    Args:
        value: Target loudness from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.TARGET_LUFS.saved_key, parameters.normalize_target_lufs(value)
    )


def load_tag_mode() -> str:
    """Return the saved Tag format as its stored CLI id.

    Returns:
        ``auto``, ``replaygain`` or ``r128``; an unknown saved value falls
        back to the default.
    """
    stored = suite_config.load_shared_preference(
        parameters.TAG_MODE.saved_key,
        None,
        legacy_key=_legacy_card_name(parameters.TAG_MODE),
    )
    return parameters.normalize_tag_mode(stored)


def save_tag_mode(value: object) -> None:
    """Persist the Tag format as its stored CLI id.

    Args:
        value: A displayed label such as ``ReplayGain`` or a stored id.
    """
    suite_config.save_value(
        parameters.TAG_MODE.saved_key, parameters.normalize_tag_mode(value)
    )


def load_apply_lossless_gain() -> bool:
    """Return whether the saved run applies track gain losslessly to MP3s."""
    return _load_switch(parameters.APPLY_GAIN)


def save_apply_lossless_gain(value: object) -> None:
    """Persist the lossless MP3 gain switch.

    Args:
        value: Whether a live run bakes track gain into MP3 files.
    """
    _save_switch(parameters.APPLY_GAIN, value)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.TARGET_LUFS.key: save_target_lufs,
    parameters.TAG_MODE.key: save_tag_mode,
    parameters.APPLY_GAIN.key: save_apply_lossless_gain,
}
