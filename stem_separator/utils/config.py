"""utils/config.py — Stem Separator's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
All fifteen Setup settings live in one top-level shared store; an old nested
``card_settings`` copy is read through ``suite_config.load_tool_preference``
until a shared value is saved.  The window and card trace user edits through
``PREFERENCE_SAVERS``, and every loader hands the surface canonical text or a
typed value.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters
from ..core.models import SIX_STEM_NAMES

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


def _stem_accessors(
    stem: str,
) -> tuple[Callable[[], bool], Callable[[object], None]]:
    """Return the load and save functions for one stem switch."""
    spec = parameters.STEM_SPECS[stem]

    def load() -> bool:
        """Return this stem switch's saved value."""
        return parameters.normalize_stem(stem, _load_stored(spec))

    def save(value: object) -> None:
        """Save this stem switch's value."""
        _save(spec, value, lambda stored: parameters.normalize_stem(stem, stored))

    return load, save


# Text settings
(load_output_dir, save_output_dir) = _accessors(
    parameters.OUTPUT, parameters.normalize_output_dir
)
(load_format, save_format) = _accessors(parameters.FORMAT, parameters.normalize_format)
(load_bit_depth, save_bit_depth) = _accessors(
    parameters.BIT_DEPTH, parameters.normalize_bit_depth
)
(load_sample_rate, save_sample_rate) = _accessors(
    parameters.SAMPLE_RATE, parameters.normalize_sample_rate
)
(load_model, save_model) = _accessors(parameters.MODEL, parameters.normalize_model)
(load_device, save_device) = _accessors(parameters.DEVICE, parameters.normalize_device)

# Switch settings
(load_recursive, save_recursive) = _accessors(
    parameters.RECURSIVE, parameters.normalize_recursive
)
(load_two_stem, save_two_stem) = _accessors(
    parameters.TWO_STEM, parameters.normalize_two_stem
)
(load_mix, save_mix) = _accessors(parameters.MIX, parameters.normalize_mix)

# Stem switches
(load_vocals, save_vocals) = _stem_accessors("vocals")
(load_drums, save_drums) = _stem_accessors("drums")
(load_bass, save_bass) = _stem_accessors("bass")
(load_other, save_other) = _stem_accessors("other")
(load_guitar, save_guitar) = _stem_accessors("guitar")
(load_piano, save_piano) = _stem_accessors("piano")


def load_stems() -> tuple[str, ...]:
    """Return the saved ticked stem names in canonical order."""
    loaders: dict[str, Callable[[], bool]] = {
        "vocals": load_vocals,
        "drums": load_drums,
        "bass": load_bass,
        "other": load_other,
        "guitar": load_guitar,
        "piano": load_piano,
    }
    return tuple(stem for stem in SIX_STEM_NAMES if loaders[stem]())


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.OUTPUT.key: save_output_dir,
    parameters.FORMAT.key: save_format,
    parameters.BIT_DEPTH.key: save_bit_depth,
    parameters.SAMPLE_RATE.key: save_sample_rate,
    parameters.MODEL.key: save_model,
    parameters.DEVICE.key: save_device,
    parameters.TWO_STEM.key: save_two_stem,
    parameters.VOCALS.key: save_vocals,
    parameters.DRUMS.key: save_drums,
    parameters.BASS.key: save_bass,
    parameters.OTHER.key: save_other,
    parameters.GUITAR.key: save_guitar,
    parameters.PIANO.key: save_piano,
    parameters.MIX.key: save_mix,
}
