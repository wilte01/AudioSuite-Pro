"""utils/config.py — Waveform Editor's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-6).
All four batch settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_tool_preference``
until a shared value is saved.  The window and the card trace user edits
through ``PREFERENCE_SAVERS``, and every loader hands the surface canonical
text or a typed value.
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


(load_edits, save_edits) = _accessors(
    parameters.EDIT_SCRIPT, parameters.normalize_edits
)
(load_in_place, save_in_place) = _accessors(
    parameters.IN_PLACE, parameters.normalize_in_place
)
(load_output_dir, save_output_dir) = _accessors(
    parameters.OUTPUT_FOLDER, parameters.normalize_output_dir
)
(load_format, save_format) = _accessors(
    parameters.OUTPUT_FORMAT, parameters.normalize_format
)

#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.EDIT_SCRIPT.key: save_edits,
    parameters.IN_PLACE.key: save_in_place,
    parameters.OUTPUT_FOLDER.key: save_output_dir,
    parameters.OUTPUT_FORMAT.key: save_format,
}
