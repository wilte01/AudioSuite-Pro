"""core/parameters.py — Track Splitter's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-1).
The standalone window and the Master Driver card both build their rows from
these specifications, so the label, order, displayed choices, bounds, step,
required caption and saved key cannot drift apart.  The boundary rules and the
default naming pattern still come from :mod:`track_splitter.core.models`.
"""

from __future__ import annotations

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .models import BOUNDARY_RULES, DEFAULT_BOUNDARY, DEFAULT_NAMING
from .naming import pattern_error

#: Optional output-folder hint shown under the row on both surfaces.
OUTPUT_DIR_HINT = (
    "Optional. If empty, tracks go to a split folder inside the source folder."
)

#: Browse dialog title shown by both surfaces.
OUTPUT_DIR_DIALOG_TITLE = "Select Track Splitter Output Folder"

#: Caption shown while the required naming pattern is empty.
NAMING_REQUIRED = "Required \u2014 enter a naming pattern."

OUTPUT_DIR = ParameterSpec(
    key="output_dir",
    label="Tracks go to:",
    kind="folder",
    default="",
    saved_key="track_splitter_output_dir",
)

MIN_SILENCE = ParameterSpec(
    key="min_silence",
    label="Minimum silence (ms):",
    kind="slider",
    default=700,
    minimum=50,
    maximum=5000,
    step=10,
    saved_key="track_splitter_min_silence",
)

SILENCE_DB = ParameterSpec(
    key="silence_db",
    label="Silence threshold (dBFS):",
    kind="slider",
    default=-45,
    minimum=-120,
    maximum=-1,
    step=1,
    saved_key="track_splitter_silence_db",
)

MIN_TRACK = ParameterSpec(
    key="min_track",
    label="Minimum track (ms):",
    kind="slider",
    default=5000,
    minimum=500,
    maximum=60000,
    step=100,
    saved_key="track_splitter_min_track",
)

_BOUNDARY_DISPLAY: dict[str, str] = {
    "midpoint": "Midpoint (half either side)",
    "start": "Cut at silence start",
    "end": "Cut at silence end",
}

BOUNDARY = ParameterSpec(
    key="boundary",
    label="Boundary:",
    kind="choice",
    default=DEFAULT_BOUNDARY,
    choices=tuple(
        Choice(label=_BOUNDARY_DISPLAY[rule], stored=rule) for rule in BOUNDARY_RULES
    ),
    saved_key="track_splitter_boundary",
)

NAMING = ParameterSpec(
    key="naming",
    label="Naming pattern:",
    kind="text",
    default=DEFAULT_NAMING,
    required_hint=NAMING_REQUIRED,
    saved_key="track_splitter_naming",
)

CUE = ParameterSpec(
    key="cue",
    label="Write a CUE sheet describing the source's track starts",
    kind="switch",
    default=True,
    saved_key="track_splitter_cue",
)

#: The seven parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    OUTPUT_DIR,
    MIN_SILENCE,
    SILENCE_DB,
    MIN_TRACK,
    BOUNDARY,
    NAMING,
    CUE,
)

#: Display label -> stored id map, derived from the one definition above.
BOUNDARY_LABELS: dict[str, str] = {
    choice.label: choice.stored for choice in BOUNDARY.choices
}

#: Stored id -> display label map.
BOUNDARY_DISPLAY: dict[str, str] = {
    choice.stored: choice.label for choice in BOUNDARY.choices
}

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "output_dir": "track_splitter_output_dir",
    "min_silence": "track_splitter_min_silence",
    "silence_db": "track_splitter_silence_db",
    "min_track": "track_splitter_min_track",
    "boundary": "track_splitter_boundary",
    "naming": "track_splitter_naming",
    "cue": "track_splitter_cue",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)


def boundary_label(rule: str) -> str:
    """Return the displayed label for a stored boundary rule id.

    Args:
        rule: ``midpoint``, ``start`` or ``end``.

    Returns:
        The friendly boundary label, or the default's label for an unknown id.
    """
    return BOUNDARY.display_for_stored(rule)


def naming_caption(pattern: str) -> str:
    """Return the required/validation caption for a naming pattern.

    Args:
        pattern: The pattern the user typed.

    Returns:
        The required caption while the pattern is blank, the tool's reason
        when the pattern is unusable, or ``""`` when it is valid.
    """
    if not pattern.strip():
        return NAMING_REQUIRED
    return pattern_error(pattern)
