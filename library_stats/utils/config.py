"""utils/config.py — Library Statistics' shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-9).
All seven settings live in one top-level shared store; an old nested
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


(load_mode, save_mode) = _accessors(parameters.SCAN_MODE, parameters.normalize_mode)
(load_export_csv, save_export_csv) = _accessors(
    parameters.EXPORT_CSV, parameters.normalize_export_path
)
(load_export_json, save_export_json) = _accessors(
    parameters.EXPORT_JSON, parameters.normalize_export_path
)
(load_export_m3u, save_export_m3u) = _accessors(
    parameters.EXPORT_M3U, parameters.normalize_export_path
)
(load_export_html, save_export_html) = _accessors(
    parameters.EXPORT_HTML, parameters.normalize_export_path
)
(load_export_rekordbox, save_export_rekordbox) = _accessors(
    parameters.EXPORT_REKORDBOX, parameters.normalize_export_path
)
(load_camelot, save_camelot) = _accessors(
    parameters.CAMELOT, parameters.normalize_camelot
)

#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.SCAN_MODE.key: save_mode,
    parameters.EXPORT_CSV.key: save_export_csv,
    parameters.EXPORT_JSON.key: save_export_json,
    parameters.EXPORT_M3U.key: save_export_m3u,
    parameters.EXPORT_HTML.key: save_export_html,
    parameters.EXPORT_REKORDBOX.key: save_export_rekordbox,
    parameters.CAMELOT.key: save_camelot,
}

#: Typed saved-value loaders for options and batch runs, keyed by spec key.
SAVED_RUN_VALUES: dict[str, Callable[[], Any]] = {
    parameters.SCAN_MODE.key: load_mode,
    parameters.EXPORT_CSV.key: load_export_csv,
    parameters.EXPORT_JSON.key: load_export_json,
    parameters.EXPORT_M3U.key: load_export_m3u,
    parameters.EXPORT_HTML.key: load_export_html,
    parameters.EXPORT_REKORDBOX.key: load_export_rekordbox,
    parameters.CAMELOT.key: load_camelot,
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
    for spec in parameters.PARAMETERS:
        if spec.key in given:
            value = explicit[spec.key]
            if spec.kind == "folder":
                value = parameters.normalize_export_path(value)
            elif spec.kind == "switch":
                value = parameters.normalize_camelot(value)
        else:
            value = SAVED_RUN_VALUES[spec.key]()
        values[spec.key] = value
    problem = parameters.mode_error(values[parameters.SCAN_MODE.key])
    return values, problem
