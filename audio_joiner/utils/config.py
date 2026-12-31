"""utils/config.py — Audio Joiner's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
All five Setup-tab settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_tool_preference``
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


def _load_stored(spec: ParameterSpec) -> object:
    """Return a saved value from the shared or legacy store."""
    return suite_config.load_tool_preference(
        spec.saved_key, parameters.STATE_VARIABLES[spec.key]
    )


def _load_text(spec: ParameterSpec, normalizer: Callable[[object], str]) -> str:
    """Return a saved text or slider value, normalized for the surface."""
    return normalizer(_load_stored(spec))


def _load_switch(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = _load_stored(spec)
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_text(
    spec: ParameterSpec, value: object, normalizer: Callable[[object], object]
) -> None:
    """Persist one normalized setting, keeping a failed write non-fatal."""
    suite_config.save_tool_preference(
        spec.saved_key, normalizer(value), label=spec.key, logger=logger
    )


def load_order() -> str:
    """Return the saved segment order as comma-separated text."""
    return _load_text(parameters.ORDER, parameters.normalize_order)


def save_order(value: object) -> None:
    """Persist the segment order."""
    _save_text(parameters.ORDER, value, parameters.normalize_order)


def load_output() -> str:
    """Return the saved output path, or blank when unset."""
    return _load_text(parameters.OUTPUT, parameters.normalize_output)


def save_output(value: object) -> None:
    """Persist the output path."""
    _save_text(parameters.OUTPUT, value, parameters.normalize_output)


def load_gap_ms() -> str:
    """Return the saved gap as canonical text."""
    return _load_text(parameters.GAP, parameters.normalize_gap_ms)


def save_gap_ms(value: object) -> None:
    """Persist the gap."""
    _save_text(parameters.GAP, value, parameters.normalize_gap_ms)


def load_crossfade_ms() -> str:
    """Return the saved crossfade as canonical text."""
    return _load_text(parameters.CROSSFADE, parameters.normalize_crossfade_ms)


def save_crossfade_ms(value: object) -> None:
    """Persist the crossfade."""
    _save_text(parameters.CROSSFADE, value, parameters.normalize_crossfade_ms)


def load_copy() -> bool:
    """Return whether a compatible join may stream-copy."""
    return _load_switch(parameters.COPY)


def save_copy(value: object) -> None:
    """Persist the stream-copy switch."""
    _save_text(parameters.COPY, value, parameters.normalize_copy)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.ORDER.key: save_order,
    parameters.OUTPUT.key: save_output,
    parameters.GAP.key: save_gap_ms,
    parameters.CROSSFADE.key: save_crossfade_ms,
    parameters.COPY.key: save_copy,
}
