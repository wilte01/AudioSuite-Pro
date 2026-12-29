"""core/parameters.py — Album Genre Tagger's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-3).
The standalone Setup tab and the Master Driver card build the scan scope and
minimum coverage slider from these definitions, so their labels, order,
bounds, default and saved keys cannot drift apart.  The window and the card
share one saved value for each setting.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec, canonical_slider_text

#: Shared config keys holding the two settings.
RECURSIVE_KEY = "album_genre_recursive"
MIN_COVERAGE_KEY = "album_genre_coverage"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

MIN_COVERAGE = ParameterSpec(
    key="min_coverage",
    label="Minimum Coverage (%):",
    kind="slider",
    default=50,
    minimum=0,
    maximum=100,
    step=1,
    saved_key=MIN_COVERAGE_KEY,
)

#: The two parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (RECURSIVE, MIN_COVERAGE)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "album_genre_recursive",
    "min_coverage": "album_genre_coverage",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "min_coverage": "min_coverage",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_min_coverage(value: object) -> str:
    """Return a coverage percentage as its canonical stored text.

    Args:
        value: Saved or entered coverage in any numeric spelling.

    Returns:
        A whole percentage from ``0`` through ``100``, or ``"50"`` when
        *value* is not a finite number inside the slider bounds.
    """
    return canonical_slider_text(MIN_COVERAGE, value)
