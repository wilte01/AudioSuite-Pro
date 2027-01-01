"""utils/config.py — CUE Sheet Generator's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-11).
All three settings live in one top-level shared store; an old nested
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


(load_sheet_file, save_sheet_file) = _accessors(
    parameters.SHEET_FILE, parameters.normalize_sheet_file
)
(load_album_title, save_album_title) = _accessors(
    parameters.ALBUM_TITLE, parameters.normalize_album_title
)
(load_album_artist, save_album_artist) = _accessors(
    parameters.ALBUM_ARTIST, parameters.normalize_album_artist
)

#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.SHEET_FILE.key: save_sheet_file,
    parameters.ALBUM_TITLE.key: save_album_title,
    parameters.ALBUM_ARTIST.key: save_album_artist,
}

#: Typed saved-value loaders for options and batch runs, keyed by spec key.
SAVED_RUN_VALUES: dict[str, Callable[[], Any]] = {
    parameters.SHEET_FILE.key: load_sheet_file,
    parameters.ALBUM_TITLE.key: load_album_title,
    parameters.ALBUM_ARTIST.key: load_album_artist,
}


def resolve_run_settings(
    explicit: dict[str, Any],
    given: set[str] | frozenset[str],
) -> tuple[dict[str, Any], str]:
    """Resolve effective settings for one command-line run.

    Args:
        explicit: Values supplied by the caller, keyed by parameter key.
        given: Keys the caller supplied explicitly; the rest read the store.

    Returns:
        ``(values, problem)``: one effective value per parameter, in
        ``parameters.PARAMETERS`` order, and ``""`` (the three text settings
        have no validation error).
    """
    values: dict[str, Any] = {}
    for spec in parameters.PARAMETERS:
        if spec.key not in given:
            values[spec.key] = SAVED_RUN_VALUES[spec.key]()
            continue
        values[spec.key] = parameters.normalize_value(spec.key, explicit[spec.key])
    return values, ""
