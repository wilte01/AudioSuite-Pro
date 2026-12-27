"""core/parameters.py — Album Art Normalizer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-4).
The standalone Setup tab and the Master Driver card build their scope switch
and embedded-image resolution slider from these definitions, so the label,
stops, range caption, default and saved keys cannot drift apart.  The stop
list still comes from :mod:`audio_suite_shared.constants` (one list for every
artwork surface), and the window's resolution map still comes from
:mod:`album_art_normalizer.core.art_processor`.
"""

from __future__ import annotations

from audio_suite_shared.constants import (
    ART_EMBED_SIZE_CHOICES,
    ART_RESOLUTION_LABELS,
    DEFAULT_RECURSIVE_SCAN,
)
from audio_suite_shared.parameter_spec import Choice, ParameterSpec

#: Stored pixel size the resolution slider opens on (800 x 800).
RESOLUTION_DEFAULT = "800"

#: The four resolution stops: label shown (``800×800``) and stored size (``800``).
RESOLUTION_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=label, stored=str(size))
    for label, size in zip(ART_RESOLUTION_LABELS, ART_EMBED_SIZE_CHOICES, strict=True)
)

#: The display labels in slider order (``600×600`` … ``1200×1200``).
RESOLUTION_LABELS: tuple[str, ...] = tuple(
    choice.label for choice in RESOLUTION_CHOICES
)

#: The stored pixel sizes in slider order (``600`` … ``1200``).
RESOLUTION_STOPS: tuple[str, ...] = tuple(
    choice.stored for choice in RESOLUTION_CHOICES
)

#: Caption beside the resolution slider on both surfaces.
RESOLUTION_RANGE_TEXT = "600 to 1200 px"

#: Label of the resolution slider, including the row's colon.
RESOLUTION_LABEL = "Embedded Image Resolution:"

#: Shared config key holding the chosen pixel size.
RESOLUTION_KEY = "art_normalizer_size"

#: Shared config key holding the scan scope.
RECURSIVE_KEY = "art_normalizer_recursive"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

RESOLUTION = ParameterSpec(
    key="resolution",
    label=RESOLUTION_LABEL,
    kind="choice_slider",
    default=RESOLUTION_DEFAULT,
    choices=RESOLUTION_CHOICES,
    saved_key=RESOLUTION_KEY,
)

#: The two parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (RECURSIVE, RESOLUTION)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {spec.key: spec.saved_key for spec in PARAMETERS}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(STATE_VARIABLES.values())

_RESOLUTION_BY_STORED: dict[str, str] = {
    choice.stored: choice.label for choice in RESOLUTION_CHOICES
}
_RESOLUTION_BY_LABEL: dict[str, str] = {
    choice.label: choice.stored for choice in RESOLUTION_CHOICES
}


def resolution_label(size: str) -> str:
    """Return the displayed ``W×H`` label for a stored pixel size.

    Args:
        size: Stored pixel size as text (``"800"``), or its display label.

    Returns:
        The matching display label, or the default stop's label when *size*
        is not one of the four stops.
    """
    text = str(size).strip()
    if text in _RESOLUTION_BY_STORED:
        return _RESOLUTION_BY_STORED[text]
    if text in _RESOLUTION_BY_LABEL:
        return text
    return _RESOLUTION_BY_STORED[RESOLUTION_DEFAULT]


def resolution_stored(label: str) -> str | None:
    """Return the stored pixel size for a displayed resolution label.

    Args:
        label: Display label (``"800×800"``) or a stored pixel size (``"800"``).

    Returns:
        The stored pixel size as text, or ``None`` when *label* is unknown.
    """
    text = str(label).strip()
    if text in _RESOLUTION_BY_LABEL:
        return _RESOLUTION_BY_LABEL[text]
    if text in _RESOLUTION_BY_STORED:
        return text
    return None
