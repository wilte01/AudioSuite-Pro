"""utils/config.py — Artwork Extractor's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-10).
All three settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_tool_preference``
until a shared value is saved.  The window and the card trace user edits
through ``PREFERENCE_SAVERS``, and every loader hands the surface canonical
text and types.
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
    spec: ParameterSpec,
    normalizer: Callable[[Any], Any],
    *,
    validator: Callable[[object], str] | None = None,
) -> tuple[Callable[[], Any], Callable[[object], None]]:
    """Return the load and save functions for one parameter *spec*."""

    def load() -> Any:
        """Return this setting's saved, normalized value."""
        return normalizer(_load_stored(spec))

    def save(value: object) -> None:
        """Save this setting's normalized value, refusing invalid text."""
        if validator is not None and validator(value):
            return
        _save(spec, value, normalizer)

    return load, save


def load_recursive() -> bool:
    """Return the saved Include subfolders tick, normalized with its spec."""
    return parameters.normalize_recursive(_load_stored(parameters.RECURSIVE))


def save_recursive(value: object) -> None:
    """Save the Include subfolders tick, normalized with its spec."""
    _save(parameters.RECURSIVE, value, parameters.normalize_recursive)


(load_sidecar_name, save_sidecar_name) = _accessors(
    parameters.SIDECAR_NAME,
    parameters.normalize_sidecar_name,
    validator=parameters.sidecar_name_error,
)
(load_force, save_force) = _accessors(parameters.FORCE, parameters.normalize_force)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.SIDECAR_NAME.key: save_sidecar_name,
    parameters.FORCE.key: save_force,
}

#: Typed saved-value loaders for options and batch runs, keyed by spec key.
SAVED_RUN_VALUES: dict[str, Callable[[], Any]] = {
    parameters.RECURSIVE.key: load_recursive,
    parameters.SIDECAR_NAME.key: load_sidecar_name,
    parameters.FORCE.key: load_force,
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
    values: dict[str, Any] = {}
    problem = ""
    for spec in parameters.PARAMETERS:
        if spec.key not in given:
            values[spec.key] = SAVED_RUN_VALUES[spec.key]()
            continue
        raw = explicit[spec.key]
        if spec.key == parameters.SIDECAR_NAME.key:
            problem = parameters.sidecar_name_error(raw)
            if problem:
                values[spec.key] = raw
                continue
        values[spec.key] = parameters.normalize_value(spec.key, raw)
    return values, problem
