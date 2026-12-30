"""utils/config.py — Spectral Repair's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-2).
All seven settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_shared_preference``
until a shared value is saved.  The window and the card trace user edits
through ``PREFERENCE_SAVERS``, and every loader hands the surface canonical
text or a typed value.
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


def _save_text(
    spec: ParameterSpec, value: object, normalizer: Callable[[object], str]
) -> None:
    """Persist one normalized setting, keeping a failed write non-fatal."""
    try:
        suite_config.save_value(spec.saved_key, normalizer(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def load_operation() -> str:
    """Return the saved operation, or ``attenuate`` when unusable."""
    return parameters.normalize_operation(_load_stored(parameters.OPERATION))


def save_operation(value: object) -> None:
    """Persist the operation."""
    _save_text(parameters.OPERATION, value, parameters.normalize_operation)


def load_band() -> str:
    """Return the saved band as ``LOW-HIGH`` text, or ``50-60``."""
    return parameters.normalize_band(_load_stored(parameters.BAND))


def save_band(value: object) -> None:
    """Persist the band."""
    _save_text(parameters.BAND, value, parameters.normalize_band)


def load_start() -> str:
    """Return the saved selection start in seconds, or ``0``."""
    return parameters.normalize_start(_load_stored(parameters.TIME_START))


def save_start(value: object) -> None:
    """Persist the selection start."""
    _save_text(parameters.TIME_START, value, parameters.normalize_start)


def load_end() -> str:
    """Return the saved selection end in seconds, or ``0`` for to-end."""
    return parameters.normalize_end(_load_stored(parameters.TIME_END))


def save_end(value: object) -> None:
    """Persist the selection end."""
    _save_text(parameters.TIME_END, value, parameters.normalize_end)


def load_attenuation() -> str:
    """Return the saved attenuation in canonical text, or ``-12``."""
    return parameters.normalize_attenuation(_load_stored(parameters.ATTENUATION))


def save_attenuation(value: object) -> None:
    """Persist the attenuation."""
    _save_text(parameters.ATTENUATION, value, parameters.normalize_attenuation)


def load_method() -> str:
    """Return the saved heal method, or ``interpolate`` when unusable."""
    return parameters.normalize_method(_load_stored(parameters.METHOD))


def save_method(value: object) -> None:
    """Persist the heal method."""
    _save_text(parameters.METHOD, value, parameters.normalize_method)


def load_n_fft() -> str:
    """Return the saved FFT size in canonical text, or ``2048``."""
    return parameters.normalize_n_fft(_load_stored(parameters.N_FFT))


def save_n_fft(value: object) -> None:
    """Persist the FFT size."""
    _save_text(parameters.N_FFT, value, parameters.normalize_n_fft)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.OPERATION.key: save_operation,
    parameters.BAND.key: save_band,
    parameters.TIME_START.key: save_start,
    parameters.TIME_END.key: save_end,
    parameters.ATTENUATION.key: save_attenuation,
    parameters.METHOD.key: save_method,
    parameters.N_FFT.key: save_n_fft,
}
