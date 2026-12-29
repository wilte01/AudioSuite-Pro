"""core/parameters.py — Album Art Sync's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-4).
The standalone Setup tab and the Master Driver card build the scan scope,
embedded resolution, minimum image dimension, album match threshold and purge
switch from these definitions, so their labels, order, stops, defaults and
saved keys cannot drift apart.  The window and the card share one saved value
for each setting.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from audio_suite_shared.constants import (
    ART_EMBED_SIZE_CHOICES,
    ART_MATCH_THRESHOLD_CHOICES,
    ART_MIN_DIMENSION_CHOICES,
    DEFAULT_RECURSIVE_SCAN,
)
from audio_suite_shared.parameter_spec import Choice, ParameterSpec

#: Shared config keys holding the five settings.
RECURSIVE_KEY = "album_art_sync_recursive"
EMBED_SIZE_KEY = "album_art_sync_embed_size"
MIN_DIMENSION_KEY = "album_art_sync_min_dimension"
MATCH_THRESHOLD_KEY = "album_art_sync_match_threshold"
PURGE_KEY = "album_art_sync_purge"

#: Stored values the sliders open on.
EMBED_SIZE_DEFAULT = "800"
MIN_DIMENSION_DEFAULT = "500"
MATCH_THRESHOLD_DEFAULT = "0.85"

#: The four embedded-resolution stops, shown and stored as their pixel size.
EMBED_SIZE_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=str(size), stored=str(size)) for size in ART_EMBED_SIZE_CHOICES
)

#: The minimum-dimension stops, shown and stored as their pixel size.
MIN_DIMENSION_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=str(size), stored=str(size)) for size in ART_MIN_DIMENSION_CHOICES
)

#: The album-match stops, shown and stored with two decimals.
MATCH_THRESHOLD_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=f"{value:.2f}", stored=f"{value:.2f}")
    for value in ART_MATCH_THRESHOLD_CHOICES
)

#: Caption beside the embedded-resolution slider.
EMBED_SIZE_RANGE_TEXT = "600 to 1200 px"

#: Command-line validation bounds, which are wider than the slider stops.
MIN_DIMENSION_FLOOR = 200
MIN_DIMENSION_CEILING = 2000
MATCH_THRESHOLD_FLOOR = 0.0
MATCH_THRESHOLD_CEILING = 1.0

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

EMBED_SIZE = ParameterSpec(
    key="embed_size",
    label="Embedded Res:",
    kind="choice_slider",
    default=EMBED_SIZE_DEFAULT,
    choices=EMBED_SIZE_CHOICES,
    saved_key=EMBED_SIZE_KEY,
)

MIN_DIMENSION = ParameterSpec(
    key="min_dimension",
    label="Min Image Dimension (px):",
    kind="choice_slider",
    default=MIN_DIMENSION_DEFAULT,
    choices=MIN_DIMENSION_CHOICES,
    saved_key=MIN_DIMENSION_KEY,
)

MATCH_THRESHOLD = ParameterSpec(
    key="match_threshold",
    label="Album Match Threshold:",
    kind="choice_slider",
    default=MATCH_THRESHOLD_DEFAULT,
    choices=MATCH_THRESHOLD_CHOICES,
    saved_key=MATCH_THRESHOLD_KEY,
)

PURGE = ParameterSpec(
    key="purge",
    label="Purge Hidden System Art",
    kind="switch",
    default=True,
    saved_key=PURGE_KEY,
)

#: The five parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    EMBED_SIZE,
    MIN_DIMENSION,
    MATCH_THRESHOLD,
    PURGE,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "art_sync_recursive",
    "embed_size": "art_res",
    "min_dimension": "art_min_dim",
    "match_threshold": "art_match_threshold",
    "purge": "art_purge",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "embed_size": "size_var",
    "min_dimension": "min_dim_var",
    "match_threshold": "match_threshold_var",
    "purge": "purge_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def _normalize_choice(spec: ParameterSpec, value: object) -> str:
    """Return a choice-slider value as its canonical stored text.

    Args:
        spec: Choice-slider specification that supplies the stops and default.
        value: Saved or entered value in any numeric spelling.

    Returns:
        One of the specification's stored values, or the default text when
        *value* is not a finite number matching a stop.
    """
    default = str(spec.default)
    if isinstance(value, bool) or value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    matched = spec.to_stored(text)
    if matched is not None:
        return matched
    try:
        number = Decimal(text)
    except InvalidOperation:
        return default
    if not number.is_finite():
        return default
    for choice in spec.choices:
        try:
            if number == Decimal(choice.stored):
                return choice.stored
        except InvalidOperation:
            continue
    return default


def normalize_embed_size(value: object) -> str:
    """Return an embedded resolution as canonical pixel text.

    Args:
        value: Saved or entered pixel size in any numeric spelling.

    Returns:
        One of ``"600"``, ``"800"``, ``"1000"`` or ``"1200"``, or the default
        when *value* is not one of the four stops.
    """
    return _normalize_choice(EMBED_SIZE, value)


def normalize_min_dimension(value: object) -> str:
    """Return a minimum image dimension as canonical pixel text.

    Args:
        value: Saved or entered pixel size in any numeric spelling.

    Returns:
        One of the slider stops, or the default when *value* is not a stop.
    """
    return _normalize_choice(MIN_DIMENSION, value)


def normalize_match_threshold(value: object) -> str:
    """Return an album match threshold as canonical two-decimal text.

    Args:
        value: Saved or entered threshold in any numeric spelling.

    Returns:
        One of the slider stops (``"0.50"`` through ``"1.00"``), or the
        default when *value* is not a stop.
    """
    return _normalize_choice(MATCH_THRESHOLD, value)


def min_dimension_text(value: int) -> str:
    """Return an explicit minimum dimension as text the run reads unchanged.

    Args:
        value: Validated command-line minimum dimension in pixels.

    Returns:
        Whole-pixel text, including values between the slider stops.
    """
    return str(int(value))


def match_threshold_text(value: float) -> str:
    """Return an explicit match threshold as text the run reads unchanged.

    Two decimals are kept when they round-trip exactly (``0.90``); any other
    valid value keeps its shortest exact spelling (``0.001``) instead of
    snapping to a slider stop.

    Args:
        value: Validated command-line album match threshold.

    Returns:
        Text whose float conversion equals *value*.
    """
    number = float(value)
    two_decimals = f"{number:.2f}"
    if float(two_decimals) == number:
        return two_decimals
    return repr(number)
