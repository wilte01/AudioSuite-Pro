"""config.py — BPM Analyzer's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-5).
The scan scope, BPM range, analysis duration, parallel mode and worker count
are saved in the shared ``audio_suite_config.json`` under the keys the
parameter definitions name.  The window, the Master Driver card and a fresh
launch read them here, so a surface opens on the value the other surface
saved.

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


def _load_number(spec: ParameterSpec, normalizer: Callable[[object], str]) -> str:
    """Return a saved slider value in canonical text."""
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


def load_bpm_min() -> str:
    """Return the saved minimum BPM as canonical text.

    Returns:
        A whole BPM from 40 to 300; an unusable saved value falls back to the
        default.
    """
    return _load_number(parameters.BPM_MIN, parameters.normalize_bpm_min)


def save_bpm_min(value: object) -> None:
    """Persist the minimum BPM.

    Args:
        value: Lower bound from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.BPM_MIN.saved_key, parameters.normalize_bpm_min(value)
    )


def load_bpm_max() -> str:
    """Return the saved maximum BPM as canonical text.

    Returns:
        A whole BPM from 60 to 400; an unusable saved value falls back to the
        default.
    """
    return _load_number(parameters.BPM_MAX, parameters.normalize_bpm_max)


def save_bpm_max(value: object) -> None:
    """Persist the maximum BPM.

    Args:
        value: Upper bound from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.BPM_MAX.saved_key, parameters.normalize_bpm_max(value)
    )


def load_duration() -> str:
    """Return the saved analysis duration as canonical seconds text.

    Returns:
        A duration on the 10-second step; an unusable saved value falls back
        to the default.
    """
    return _load_number(parameters.DURATION, parameters.normalize_duration)


def save_duration(value: object) -> None:
    """Persist the analysis duration.

    Args:
        value: Duration in seconds from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.DURATION.saved_key, parameters.normalize_duration(value)
    )


def load_parallel() -> bool:
    """Return whether the saved run uses process-level parallelism."""
    return _load_switch(parameters.PARALLEL)


def save_parallel(value: object) -> None:
    """Persist the parallel-processing switch.

    Args:
        value: Whether a run uses the process-based parallel path.
    """
    _save_switch(parameters.PARALLEL, value)


def load_workers() -> str:
    """Return the saved worker count as canonical text.

    Returns:
        A whole worker count from 1 to 8; an unusable saved value falls back
        to the default.
    """
    return _load_number(parameters.WORKERS, parameters.normalize_workers)


def save_workers(value: object) -> None:
    """Persist the worker count.

    Args:
        value: Worker count from a slider, a provider or a saved file.
    """
    suite_config.save_value(
        parameters.WORKERS.saved_key, parameters.normalize_workers(value)
    )


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.BPM_MIN.key: save_bpm_min,
    parameters.BPM_MAX.key: save_bpm_max,
    parameters.DURATION.key: save_duration,
    parameters.PARALLEL.key: save_parallel,
    parameters.WORKERS.key: save_workers,
}
