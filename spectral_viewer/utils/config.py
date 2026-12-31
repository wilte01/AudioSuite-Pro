"""utils/config.py — Spectral Viewer's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-7).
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


(load_output_dir, save_output_dir) = _accessors(
    parameters.OUTPUT_DIR, parameters.normalize_output_dir
)
(load_start_s, save_start_s) = _accessors(
    parameters.START_S, parameters.normalize_start_s
)
(load_end_s, save_end_s) = _accessors(parameters.END_S, parameters.normalize_end_s)
(load_max_freq, save_max_freq) = _accessors(
    parameters.MAX_FREQ, parameters.normalize_max_freq
)
(load_db_range, save_db_range) = _accessors(
    parameters.DB_RANGE, parameters.normalize_db_range
)
(load_n_fft, save_n_fft) = _accessors(parameters.N_FFT, parameters.normalize_n_fft)
(load_cmap, save_cmap) = _accessors(parameters.CMAP, parameters.normalize_cmap)

#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.OUTPUT_DIR.key: save_output_dir,
    parameters.START_S.key: save_start_s,
    parameters.END_S.key: save_end_s,
    parameters.MAX_FREQ.key: save_max_freq,
    parameters.DB_RANGE.key: save_db_range,
    parameters.N_FFT.key: save_n_fft,
    parameters.CMAP.key: save_cmap,
}

#: Typed saved-value loaders for options and batch runs, keyed by spec key.
SAVED_RUN_VALUES: dict[str, Callable[[], Any]] = {
    parameters.OUTPUT_DIR.key: load_output_dir,
    parameters.START_S.key: lambda: float(load_start_s()),
    parameters.END_S.key: lambda: float(load_end_s()),
    parameters.MAX_FREQ.key: lambda: float(load_max_freq()),
    parameters.DB_RANGE.key: lambda: float(load_db_range()),
    parameters.N_FFT.key: lambda: int(float(load_n_fft())),
    parameters.CMAP.key: load_cmap,
}

#: Parameter key -> formatter for the window's Tk variable text.
_WINDOW_TEXT_FORMATTERS: dict[str, Callable[[Any], str]] = {
    parameters.OUTPUT_DIR.key: str,
    parameters.START_S.key: lambda value: f"{float(value):g}",
    parameters.END_S.key: lambda value: f"{float(value):g}",
    parameters.MAX_FREQ.key: lambda value: f"{float(value):g}",
    parameters.DB_RANGE.key: lambda value: f"{float(value):g}",
    parameters.N_FFT.key: lambda value: str(int(value)),
    parameters.CMAP.key: str,
}


def format_window_value(key: str, value: Any) -> str:
    """Return a typed setting as the text its Tk variable holds."""
    return _WINDOW_TEXT_FORMATTERS[key](value)


def resolve_run_settings(
    explicit: dict[str, Any],
    given: set[str] | frozenset[str],
) -> tuple[dict[str, Any], str]:
    """Resolve effective settings and validate their window in one place.

    Args:
        explicit: Values supplied by the caller, keyed by parameter key.
        given: Keys the caller supplied explicitly; the rest read the store.

    Returns:
        ``(values, problem)``: one effective value per parameter, in
        ``parameters.PARAMETERS`` order, and the shared window error message
        for those values, or ``""`` when valid.
    """
    values = {
        spec.key: (
            explicit[spec.key] if spec.key in given else SAVED_RUN_VALUES[spec.key]()
        )
        for spec in parameters.PARAMETERS
    }
    problem = parameters.window_error(
        values[parameters.START_S.key],
        values[parameters.END_S.key],
        values[parameters.MAX_FREQ.key],
    )
    return values, problem
