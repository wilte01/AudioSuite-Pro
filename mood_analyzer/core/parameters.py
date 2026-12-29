"""core/parameters.py — Mood Analyzer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-7).
The standalone Setup tab and the Master Driver card build the scan scope,
analysis duration, parallel switch and worker count from these definitions, so
their labels, order, controls, bounds, defaults and saved keys cannot drift
apart.  The window and the card share one saved value for each setting.
"""

from __future__ import annotations

from audio_suite_shared.analysis_cli import (
    MAX_DURATION_SECONDS,
    MIN_DURATION_SECONDS,
)
from audio_suite_shared.constants import (
    DEFAULT_ANALYSIS_SECONDS,
    DEFAULT_RECURSIVE_SCAN,
    MAX_WORKERS_CEILING,
    default_max_workers,
)
from audio_suite_shared.parameter_spec import ParameterSpec, canonical_slider_text

#: Shared config keys holding the four settings.
RECURSIVE_KEY = "mood_recursive"
DURATION_KEY = "mood_duration"
PARALLEL_KEY = "mood_parallel_mode"
WORKERS_KEY = "mood_max_workers"

#: The canonical duration bounds and step both surfaces show.
DURATION_FLOOR = MIN_DURATION_SECONDS
DURATION_CEILING = MAX_DURATION_SECONDS
DURATION_STEP = 10

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

DURATION = ParameterSpec(
    key="duration",
    label="Analysis Duration (s):",
    kind="slider",
    default=DEFAULT_ANALYSIS_SECONDS,
    minimum=DURATION_FLOOR,
    maximum=DURATION_CEILING,
    step=DURATION_STEP,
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

#: The four parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    DURATION,
    PARALLEL,
    WORKERS,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "mood_recursive",
    "duration": "mood_duration",
    "parallel_mode": "mood_parallel",
    "max_workers": "mood_workers",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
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


def normalize_duration(value: object) -> str:
    """Return a saved analysis duration as canonical seconds text.

    Args:
        value: Saved or entered duration in any numeric spelling.

    Returns:
        Canonical text on the 10-second step from 10 to 600, or the default
        ``"90"`` when *value* is unusable.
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
