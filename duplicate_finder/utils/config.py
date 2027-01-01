"""utils/config.py — Duplicate Finder's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-8).
All four settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_tool_preference``
until a shared value is saved.  The window and the card trace user edits
through ``PREFERENCE_SAVERS``, and every loader hands the surface canonical
text.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters

logger = logging.getLogger(__name__)


def _load_stored(spec: ParameterSpec) -> object:
    """Return a saved value from the shared or legacy store."""
    return suite_config.load_tool_preference(
        spec.saved_key, parameters.STATE_VARIABLES[spec.key]
    )


def _save(spec: ParameterSpec, value: object, normalizer: Callable[[Any], Any]) -> None:
    """Persist one normalized setting, keeping a failed write non-fatal."""
    suite_config.save_tool_preference(
        spec.saved_key, normalizer(value), label=spec.key, logger=logger
    )


def _accessors(
    spec: ParameterSpec, normalizer: Callable[[Any], Any]
) -> tuple[Callable[[], Any], Callable[[object], None]]:
    """Return the load and save functions for one parameter *spec*."""

    def load() -> Any:
        """Return this setting's saved, normalized value."""
        return normalizer(_load_stored(spec))

    def save(value: object) -> None:
        """Save this setting's normalized value."""
        _save(spec, value, normalizer)

    return load, save


(load_exact_mode, save_exact_mode) = _accessors(
    parameters.EXACT_MODE, parameters.normalize_exact_mode
)
(load_threshold, save_threshold) = _accessors(
    parameters.THRESHOLD, parameters.normalize_threshold
)
(load_disposition, save_disposition) = _accessors(
    parameters.DISPOSITION, parameters.normalize_disposition
)
(load_quarantine_dir, save_quarantine_dir) = _accessors(
    parameters.QUARANTINE_DIR, parameters.normalize_quarantine_dir
)

#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.EXACT_MODE.key: save_exact_mode,
    parameters.THRESHOLD.key: save_threshold,
    parameters.DISPOSITION.key: save_disposition,
    parameters.QUARANTINE_DIR.key: save_quarantine_dir,
}

#: Typed saved-value loaders for options and batch runs, keyed by spec key.
SAVED_RUN_VALUES: dict[str, Callable[[], Any]] = {
    parameters.EXACT_MODE.key: load_exact_mode,
    parameters.THRESHOLD.key: lambda: float(load_threshold()),
    parameters.DISPOSITION.key: load_disposition,
    parameters.QUARANTINE_DIR.key: load_quarantine_dir,
}


def resolve_run_settings(
    explicit: dict[str, Any],
    given: set[str] | frozenset[str],
) -> tuple[dict[str, Any], str]:
    """Resolve effective settings and validate them in one place.

    Args:
        explicit: Values supplied by the caller, keyed by parameter key.
        given: Keys the caller supplied explicitly; the rest read the store.

    Returns:
        ``(values, problem)``: one effective value per parameter, in
        ``parameters.PARAMETERS`` order, and the shared option error message
        for those values, or ``""`` when valid.
    """
    values = {
        spec.key: (
            explicit[spec.key] if spec.key in given else SAVED_RUN_VALUES[spec.key]()
        )
        for spec in parameters.PARAMETERS
    }
    values[parameters.QUARANTINE_DIR.key] = parameters.normalize_quarantine_dir(
        values[parameters.QUARANTINE_DIR.key]
    )
    problem = parameters.options_error(
        values[parameters.THRESHOLD.key],
        values[parameters.DISPOSITION.key],
        values[parameters.EXACT_MODE.key],
    )
    return values, problem
