"""utils/config.py — Restoration's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-1).
All nine Setup-tab settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_shared_preference``
until a shared value is saved.  The window and card trace user edits through
``PREFERENCE_SAVERS``, and every loader hands the surface canonical text or a
typed value.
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


def _load_stored(spec: ParameterSpec) -> object:
    """Return a saved value from the shared or legacy store."""
    return suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=_legacy_card_name(spec)
    )


def _load_switch(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = _load_stored(spec)
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_switch(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    try:
        suite_config.save_value(spec.saved_key, parameters.normalize_recursive(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def _load_number(spec: ParameterSpec, normalizer: Callable[[object], str]) -> str:
    """Return a saved slider value in canonical text."""
    return normalizer(_load_stored(spec))


def _save_text(
    spec: ParameterSpec, value: object, normalizer: Callable[[object], str]
) -> None:
    """Persist one normalized text setting."""
    try:
        suite_config.save_value(spec.saved_key, normalizer(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders."""
    return _load_switch(parameters.RECURSIVE)


def save_recursive(value: object) -> None:
    """Persist the scan scope."""
    _save_switch(parameters.RECURSIVE, value)


def load_stages() -> str:
    """Return the saved ordered stage list as comma-separated names."""
    return parameters.normalize_stages(_load_stored(parameters.STAGES))


def save_stages(value: object) -> None:
    """Persist the ordered stage list."""
    _save_text(parameters.STAGES, value, parameters.normalize_stages)


def load_mode() -> str:
    """Return the saved repair mode."""
    return parameters.normalize_mode(_load_stored(parameters.MODE))


def save_mode(value: object) -> None:
    """Persist the repair mode."""
    _save_text(parameters.MODE, value, parameters.normalize_mode)


def load_threshold() -> str:
    """Return the saved clipping threshold as canonical text."""
    return _load_number(parameters.THRESHOLD, parameters.normalize_threshold)


def save_threshold(value: object) -> None:
    """Persist the clipping threshold."""
    _save_text(parameters.THRESHOLD, value, parameters.normalize_threshold)


def load_max_run() -> str:
    """Return the saved maximum plateau width as canonical text."""
    return _load_number(parameters.MAX_RUN, parameters.normalize_max_run)


def save_max_run(value: object) -> None:
    """Persist the maximum plateau width."""
    _save_text(parameters.MAX_RUN, value, parameters.normalize_max_run)


def load_crackle_ratio() -> str:
    """Return the saved click ratio over the local median as text."""
    return _load_number(parameters.CRACKLE_RATIO, parameters.normalize_crackle_ratio)


def save_crackle_ratio(value: object) -> None:
    """Persist the click ratio over the local median."""
    _save_text(parameters.CRACKLE_RATIO, value, parameters.normalize_crackle_ratio)


def load_crackle_max_ms() -> str:
    """Return the saved maximum click width as canonical text."""
    return _load_number(parameters.CRACKLE_MAX_MS, parameters.normalize_crackle_max_ms)


def save_crackle_max_ms(value: object) -> None:
    """Persist the maximum click width."""
    _save_text(parameters.CRACKLE_MAX_MS, value, parameters.normalize_crackle_max_ms)


def load_wow_drift() -> str:
    """Return the saved minimum pitch drift as canonical text."""
    return _load_number(parameters.WOW_DRIFT, parameters.normalize_wow_drift)


def save_wow_drift(value: object) -> None:
    """Persist the minimum pitch drift."""
    _save_text(parameters.WOW_DRIFT, value, parameters.normalize_wow_drift)


def load_dereverb_rt60() -> str:
    """Return the saved reverb time as canonical text."""
    return _load_number(parameters.DEREVERB_RT60, parameters.normalize_dereverb_rt60)


def save_dereverb_rt60(value: object) -> None:
    """Persist the reverb time."""
    _save_text(parameters.DEREVERB_RT60, value, parameters.normalize_dereverb_rt60)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.STAGES.key: save_stages,
    parameters.MODE.key: save_mode,
    parameters.THRESHOLD.key: save_threshold,
    parameters.MAX_RUN.key: save_max_run,
    parameters.CRACKLE_RATIO.key: save_crackle_ratio,
    parameters.CRACKLE_MAX_MS.key: save_crackle_max_ms,
    parameters.WOW_DRIFT.key: save_wow_drift,
    parameters.DEREVERB_RT60.key: save_dereverb_rt60,
}
