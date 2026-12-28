"""core/parameters.py — CD Ripper's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-3).
The standalone Setup tab and the Master Driver card build their shared output
and rip rows from these specifications, so the label, order, displayed choices,
range caption and saved key cannot drift apart.  The format list, quality
presets and verification/read mode lists still come from
:mod:`cd_ripper.core.metadata_resolver`.

The Quality slider's choices are the selected format's own presets, so the row
is described by :data:`QUALITY_LABEL`, :func:`quality_choices` and
:func:`quality_range_text` rather than a fixed choice list.  ``Tracks:`` heads
the window's editable disc track list and the card's batch track filter that
:data:`TRACKS` describes.
"""

from __future__ import annotations

from collections.abc import Sequence

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .metadata_resolver import (
    CD_RIPPER_FORMATS,
    FORMAT_OPTIONS,
    READ_MODES,
    TEST_AND_COPY_LABEL,
    VERIFY_MODES,
    quality_options_for_format,
)

#: Browse dialog title shown by both surfaces.
OUTPUT_DIR_DIALOG_TITLE = "Select CD Ripper Output Directory"

#: Label of the track list in the window and the track filter on the card.
TRACKS_LABEL = "Tracks:"

#: Optional hint under the card's track filter row.
TRACKS_HINT = (
    "Optional \u2014 comma-separated track numbers to rip, e.g. 1,3,5. "
    "Leave empty to rip every track."
)

#: Card note naming the window-only controls a batch cannot set.
INTERACTIVE_NOTE = (
    "Note: CD drive selection, Read Disc, MusicBrainz and Discogs lookups, "
    "album metadata editing and the editable track list are done in the "
    "CD Ripper window."
)

#: Label of the format-dependent quality slider on both surfaces.
QUALITY_LABEL = "Quality"

#: Shared config key of the format-dependent quality choice.
QUALITY_KEY = "cd_ripper_quality"

OUTPUT_DIR = ParameterSpec(
    key="output_dir",
    label="Output Directory:",
    kind="folder",
    default="",
    saved_key="cd_ripper_output_dir",
)

OUTPUT_FORMAT = ParameterSpec(
    key="format",
    label="Output Format:",
    kind="choice",
    default=CD_RIPPER_FORMATS[0],
    choices=tuple(Choice(label=name, stored=name.lower()) for name in FORMAT_OPTIONS),
    saved_key="cd_ripper_format",
)

CUE = ParameterSpec(
    key="cue",
    label="Write CUE sheet alongside ripped tracks",
    kind="switch",
    default=False,
    saved_key="cd_ripper_cue",
)

VERIFY = ParameterSpec(
    key="verify",
    label="Verify Rips:",
    kind="choice",
    default="twice",
    choices=tuple(Choice(label=mode, stored=mode) for mode in VERIFY_MODES),
    saved_key="cd_ripper_verify",
)

TEST_AND_COPY = ParameterSpec(
    key="test_and_copy",
    label=TEST_AND_COPY_LABEL,
    kind="switch",
    default=False,
    saved_key="cd_ripper_test_and_copy",
)

READ_MODE = ParameterSpec(
    key="read_mode",
    label="Read Mode:",
    kind="choice",
    default="secure",
    choices=tuple(Choice(label=mode, stored=mode) for mode in READ_MODES),
    saved_key="cd_ripper_read_mode",
)

READ_ATTEMPTS = ParameterSpec(
    key="read_attempts",
    label="Read Attempts (Paranoid only):",
    kind="text",
    default="4",
    saved_key="cd_ripper_read_attempts",
)

#: The seven fixed-choice controls both surfaces show, in order.  The
#: format-dependent Quality slider sits between OUTPUT_FORMAT and CUE.
PARAMETERS: tuple[ParameterSpec, ...] = (
    OUTPUT_DIR,
    OUTPUT_FORMAT,
    CUE,
    VERIFY,
    TEST_AND_COPY,
    READ_MODE,
    READ_ATTEMPTS,
)

#: The card-only batch track filter: the window's track list needs a disc read.
TRACKS = ParameterSpec(
    key="tracks",
    label=TRACKS_LABEL,
    kind="text",
    default="",
    saved_key="cd_ripper_tracks",
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "output_dir": "cd_ripper_output_dir",
    "format": "cd_ripper_format",
    "quality": "cd_ripper_quality",
    "cue": "cd_ripper_cue",
    "verify": "cd_ripper_verify",
    "test_and_copy": "cd_ripper_test_and_copy",
    "read_mode": "cd_ripper_read_mode",
    "read_attempts": "cd_ripper_read_attempts",
    "tracks": "cd_ripper_tracks",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(STATE_VARIABLES.values())


def quality_choices(fmt: str) -> tuple[str, ...]:
    """Return the quality choices for *fmt*, in display order.

    Args:
        fmt: A format name, in any case (``"FLAC"``, ``"mp3"``, ...).

    Returns:
        The format's own preset labels, or ``("Default",)`` when it has none.
    """
    options = quality_options_for_format(fmt)
    return tuple(options) if options else ("Default",)


def quality_range_text(choices: Sequence[str]) -> str:
    """Return the range caption shown beside the quality slider.

    Args:
        choices: The quality labels the slider currently offers.

    Returns:
        The caption naming how many quality options the format has.
    """
    suffix = "" if len(choices) == 1 else "s"
    return f"{len(choices)} quality option{suffix}"
