"""core/parameters.py — Pitch / Time's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-12).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite pitchtime`` command derive every label, default, saved key, flag
and validation rule from this definition, so they cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from audio_suite_shared.dsp_time_pitch import (
    MAX_RATE as MAX_RATE,
)
from audio_suite_shared.dsp_time_pitch import (
    MAX_SEMITONES as MAX_SEMITONES,
)
from audio_suite_shared.dsp_time_pitch import (
    MIN_RATE as MIN_RATE,
)
from audio_suite_shared.dsp_time_pitch import (
    MIN_SEMITONES as MIN_SEMITONES,
)
from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    slider_normalizer,
)
from audio_suite_shared.parameter_spec import (
    canonical_slider_text as canonical_slider_text,
)
from audio_suite_shared.parameter_spec import (
    slider_value_error as slider_value_error,
)

#: Play the file faster or slower, pitch unchanged.
MODE_TEMPO = "tempo"

#: Move the pitch, length unchanged.
MODE_PITCH = "pitch"

#: Shared top-level config keys.
MODE_KEY = "pitch_time_mode"
RATE_KEY = "pitch_time_rate"
SEMITONES_KEY = "pitch_time_semitones"

#: Launcher flags for the two value parameters.
RATE_FLAG = "--rate"
SEMITONES_FLAG = "--semitones"

MODE = ParameterSpec(
    key="mode",
    label="Change:",
    kind="choice",
    default=MODE_TEMPO,
    choices=(
        Choice(label="Tempo", stored=MODE_TEMPO),
        Choice(label="Pitch", stored=MODE_PITCH),
    ),
    saved_key=MODE_KEY,
)

RATE = ParameterSpec(
    key="rate",
    label="Tempo rate (factor):",
    kind="slider",
    default=1.0,
    minimum=MIN_RATE,
    maximum=MAX_RATE,
    step=0.05,
    saved_key=RATE_KEY,
)

SEMITONES = ParameterSpec(
    key="semitones",
    label="Pitch shift (semitones):",
    kind="slider",
    default=0.0,
    minimum=int(MIN_SEMITONES),
    maximum=int(MAX_SEMITONES),
    step=0.1,
    saved_key=SEMITONES_KEY,
)

#: The three parameters in the order the window and card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (MODE, RATE, SEMITONES)

#: Every mode, in the order the window lists them.
MODES: tuple[str, ...] = MODE.stored_values()

#: How each mode is labelled in the window, card and run report.
MODE_LABELS: dict[str, str] = {choice.stored: choice.label for choice in MODE.choices}

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "mode": MODE_KEY,
    "rate": RATE_KEY,
    "semitones": SEMITONES_KEY,
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "mode": "transform_mode",
    "rate": "rate_var",
    "semitones": "semitones_var",
}

#: Parameter key -> launcher dataclass attribute holding its value.
LAUNCHER_FIELDS: dict[str, str] = {
    "rate": "rate",
    "semitones": "semitones",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}

#: Canonical text defaults shared by the launcher, window and CLI.
DEFAULT_RATE_TEXT = canonical_slider_text(RATE, RATE.default)
DEFAULT_SEMITONES_TEXT = canonical_slider_text(SEMITONES, SEMITONES.default)


def normalize_mode(value: object) -> str:
    """Return a saved mode id, falling back to the declared default."""
    if isinstance(value, str):
        text = value.strip()
        if text in MODES:
            return text
    return str(MODE.default)


normalize_rate = slider_normalizer(RATE)
normalize_semitones = slider_normalizer(SEMITONES)

#: Parameter key -> canonical normalizer shared by every surface.
NORMALIZERS: dict[str, Callable[[object], Any]] = {
    MODE.key: normalize_mode,
    RATE.key: normalize_rate,
    SEMITONES.key: normalize_semitones,
}


def normalize_value(key: str, value: object) -> Any:
    """Return *value* normalized by the canonical rule for *key*."""
    return NORMALIZERS[key](value)
