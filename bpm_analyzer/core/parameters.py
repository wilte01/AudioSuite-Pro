"""core/parameters.py — BPM Analyzer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-5).
The standalone Setup tab and the Master Driver card build the scan scope, BPM
range, analysis duration, parallel switch and worker count from these
definitions, so their labels, order, controls, bounds, defaults and saved keys
cannot drift apart.  The window and the card share one saved value for each
setting.
"""

from __future__ import annotations

from audio_suite_shared.constants import (
    BPM_DURATION_CEILING,
    BPM_DURATION_FLOOR,
    BPM_MAX_CEILING,
    BPM_MAX_FLOOR,
    BPM_MIN_CEILING,
    BPM_MIN_FLOOR,
    DEFAULT_BPM_ANALYSIS_SECONDS,
    DEFAULT_BPM_MAX,
    DEFAULT_BPM_MIN,
    DEFAULT_RECURSIVE_SCAN,
    MAX_WORKERS_CEILING,
    default_max_workers,
)
from audio_suite_shared.parameter_spec import ParameterSpec, canonical_slider_text

#: Shared config keys holding the six settings.
RECURSIVE_KEY = "bpm_recursive"
BPM_MIN_KEY = "bpm_min"
BPM_MAX_KEY = "bpm_max"
DURATION_KEY = "bpm_duration"
PARALLEL_KEY = "bpm_parallel_mode"
WORKERS_KEY = "bpm_max_workers"

#: The range label both surfaces show above the two range sliders.
RANGE_LABEL = "BPM Range (Min - Max):"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

BPM_MIN = ParameterSpec(
    key="bpm_min",
    label=RANGE_LABEL,
    kind="slider",
    default=DEFAULT_BPM_MIN,
    minimum=BPM_MIN_FLOOR,
    maximum=BPM_MIN_CEILING,
    step=1,
    saved_key=BPM_MIN_KEY,
)

BPM_MAX = ParameterSpec(
    key="bpm_max",
    label=RANGE_LABEL,
    kind="slider",
    default=DEFAULT_BPM_MAX,
    minimum=BPM_MAX_FLOOR,
    maximum=BPM_MAX_CEILING,
    step=1,
    saved_key=BPM_MAX_KEY,
)

DURATION = ParameterSpec(
    key="duration",
    label="Analysis Duration (s):",
    kind="slider",
    default=DEFAULT_BPM_ANALYSIS_SECONDS,
    minimum=BPM_DURATION_FLOOR,
    maximum=BPM_DURATION_CEILING,
    step=10,
    saved_key=DURATION_KEY,
)

PARALLEL = ParameterSpec(
    key="parallel_mode",
    label="Parallel Processing",
    kind="switch",
    default=False,
    saved_key=PARALLEL_KEY,
)

WORKERS = ParameterSpec(
    key="max_workers",
    label="Workers:",
    kind="slider",
    default=default_max_workers(),
    minimum=1,
    maximum=MAX_WORKERS_CEILING,
    step=1,
    saved_key=WORKERS_KEY,
)

#: The six parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    BPM_MIN,
    BPM_MAX,
    DURATION,
    PARALLEL,
    WORKERS,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "bpm_recursive",
    "bpm_min": "bpm_range_min",
    "bpm_max": "bpm_range_max",
    "duration": "bpm_duration",
    "parallel_mode": "bpm_parallel",
    "max_workers": "bpm_workers",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "bpm_min": "bpm_range_min",
    "bpm_max": "bpm_range_max",
    "duration": "analysis_duration",
    "parallel_mode": "parallel_mode",
    "max_workers": "max_workers",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_bpm_min(value: object) -> str:
    """Return a saved minimum BPM as canonical text inside its slider bounds.

    Args:
        value: Saved or entered minimum BPM in any numeric spelling.

    Returns:
        Canonical whole-BPM text from 40 to 300, or the default ``"75"`` when
        *value* is unusable.
    """
    return canonical_slider_text(BPM_MIN, value)


def normalize_bpm_max(value: object) -> str:
    """Return a saved maximum BPM as canonical text inside its slider bounds.

    Args:
        value: Saved or entered maximum BPM in any numeric spelling.

    Returns:
        Canonical whole-BPM text from 60 to 400, or the default ``"175"`` when
        *value* is unusable.
    """
    return canonical_slider_text(BPM_MAX, value)


def normalize_duration(value: object) -> str:
    """Return a saved analysis duration as canonical seconds text.

    Args:
        value: Saved or entered duration in any numeric spelling.

    Returns:
        Canonical text on the 10-second step from 10 to 300, or the default
        ``"30"`` when *value* is unusable.
    """
    return canonical_slider_text(DURATION, value)


def normalize_workers(value: object) -> str:
    """Return a saved worker count as canonical text inside its bounds.

    Args:
        value: Saved or entered worker count in any numeric spelling.

    Returns:
        Canonical whole-worker text from 1 to 8, or the default when *value*
        is unusable.
    """
    return canonical_slider_text(WORKERS, value)
