"""core/parameters.py — Music Format Converter's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-5).
The standalone Setup tab and the Master Driver card build their fourteen rows
from these specifications and the shared row helpers, so the label, order,
displayed choices, bounds, step, default and row grouping cannot drift apart.
The choice lists still come from :mod:`music_format_converter.core.encoding_options`
and :mod:`music_format_converter.core.formats`.

The window keeps the interactive ``ask`` overwrite rule because it can prompt
before a live run replaces an existing output.  A Master Driver batch cannot
prompt, so :data:`CARD_OVERWRITE` is the card's declared parity exception: it
offers the three batch rules and defaults to ``replace``.

Changed in 4.1.0: all fourteen settings are declared externally saved under
their shared keys, and the Output Format choices offer only supported outputs
(PLAN_2026-12-26_parameter_consistency.md audit).
"""

from __future__ import annotations

from collections.abc import Iterable

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .encoding_options import (
    BIT_DEPTH_PRESETS,
    GUI_OVERWRITE_RULES,
    OVERWRITE_RULES,
    QUALITY_PRESETS,
    RATE_MODES,
    RESAMPLERS,
    SAMPLE_RATE_PRESETS,
)
from .encoding_options import RESAMPLER as DEFAULT_RESAMPLER
from .formats import ALL_OUTPUT_FORMATS

#: Browse dialog title shown by the window and the card's host dialog.
OUTPUT_DIR_DIALOG_TITLE = "Select Output Directory"

#: Red warning shown under the delete-originals switch on both surfaces.
DELETE_WARNING = "⚠ Warning: Original files will be permanently deleted!"

#: Card note naming the window-only Ask overwrite rule.
OVERWRITE_CARD_NOTE = (
    "Note: If Output Exists offers Replace, Skip and Rename here. Ask is "
    "available in the Music Format Converter window because a batch cannot "
    "prompt."
)

#: Span captions beside the two choice sliders.
SAMPLE_RATE_RANGE_TEXT = "source, 44100 to 192000 Hz"
BIT_DEPTH_RANGE_TEXT = "auto, 16 to 32-bit float"


def _same_label_choices(values: Iterable[str]) -> tuple[Choice, ...]:
    """Return choices whose displayed label is also their stored id."""
    return tuple(Choice(label=value, stored=value) for value in values)


OUTPUT_DIR = ParameterSpec(
    key="output_dir",
    label="Output Directory:",
    kind="folder",
    default="",
    saved_key="converter_output_dir",
)

OUTPUT_FORMAT = ParameterSpec(
    key="output_format",
    label="Output Format:",
    kind="choice",
    default="mp3",
    choices=_same_label_choices(ALL_OUTPUT_FORMATS),
    saved_key="converter_output_format",
)

#: Window overwrite spec: the GUI offers the interactive Ask rule (default).
OVERWRITE = ParameterSpec(
    key="overwrite",
    label="If Output Exists:",
    kind="choice",
    default="ask",
    choices=_same_label_choices(GUI_OVERWRITE_RULES),
    saved_key="converter_overwrite",
)

COPY_STREAM = ParameterSpec(
    key="copy_stream",
    label="Stream copy (remux, no re-encode)",
    kind="switch",
    default=False,
    saved_key="converter_copy_stream",
)

QUALITY = ParameterSpec(
    key="quality",
    label="Quality Preset:",
    kind="choice",
    default="highest",
    choices=_same_label_choices(QUALITY_PRESETS),
    saved_key="converter_quality",
)

RATE_MODE = ParameterSpec(
    key="rate_mode",
    label="Rate Mode:",
    kind="choice",
    default="auto",
    choices=_same_label_choices(RATE_MODES),
    saved_key="converter_rate_mode",
)

BITRATE = ParameterSpec(
    key="bitrate",
    label="Bitrate (kbps):",
    kind="text",
    default="",
    saved_key="converter_bitrate_kbps",
)

SAMPLE_RATE = ParameterSpec(
    key="sample_rate",
    label="Sample Rate:",
    kind="choice_slider",
    default="source",
    choices=_same_label_choices(SAMPLE_RATE_PRESETS),
    saved_key="converter_sample_rate",
)

RESAMPLER = ParameterSpec(
    key="resampler",
    label="Resampler:",
    kind="choice",
    default=DEFAULT_RESAMPLER,
    choices=_same_label_choices(RESAMPLERS),
    saved_key="converter_resampler",
)

BIT_DEPTH = ParameterSpec(
    key="bit_depth",
    label="Bit Depth:",
    kind="choice_slider",
    default="auto",
    choices=_same_label_choices(BIT_DEPTH_PRESETS),
    saved_key="converter_bit_depth",
)

DELETE_ORIGINALS = ParameterSpec(
    key="delete_originals",
    label="Delete original files after successful conversion",
    kind="switch",
    default=False,
    saved_key="converter_delete_originals",
)

NORMALIZE_MP3 = ParameterSpec(
    key="normalize_mp3",
    label="Normalize MP3 output to target loudness",
    kind="switch",
    default=False,
    saved_key="converter_normalize_mp3",
)

TARGET_LUFS = ParameterSpec(
    key="target_lufs",
    label="Target Loudness (LUFS):",
    kind="slider",
    default=-16.0,
    minimum=-40.0,
    maximum=-5.0,
    step=0.5,
    saved_key="converter_target_lufs",
)

DITHER = ParameterSpec(
    key="dither",
    label="Apply TPDF dither when reducing bit depth",
    kind="switch",
    default=True,
    saved_key="converter_dither",
)

#: The fourteen rows both surfaces show, in order.
PARAMETERS: tuple[ParameterSpec, ...] = (
    OUTPUT_DIR,
    OUTPUT_FORMAT,
    OVERWRITE,
    COPY_STREAM,
    QUALITY,
    RATE_MODE,
    BITRATE,
    SAMPLE_RATE,
    RESAMPLER,
    BIT_DEPTH,
    DELETE_ORIGINALS,
    NORMALIZE_MP3,
    TARGET_LUFS,
    DITHER,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {spec.key: spec.saved_key for spec in PARAMETERS}

#: Every card variable this tool saves in its own shared config store.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(STATE_VARIABLES.values())

#: Card variable -> shared key aliases (the names are already the same).
CARD_SETTING_ALIASES: dict[str, str] = {}

#: Card overwrite spec: the named parity exception (a batch cannot prompt).
CARD_OVERWRITE = ParameterSpec(
    key="overwrite",
    label=OVERWRITE.label,
    kind="choice",
    default="replace",
    choices=_same_label_choices(OVERWRITE_RULES),
    saved_key=OVERWRITE.saved_key,
)


def bit_depth_reset_caption(chosen: str, fmt: str) -> str:
    """Return the amber caption both surfaces show after a depth reset.

    Args:
        chosen: The bit-depth id the user had picked before the reset.
        fmt: The chosen output format name, or an empty string.

    Returns:
        The sentence naming the reset depth and why the format forced it.
    """
    return (
        f"Bit depth {chosen} reset to auto \u2014 "
        f"{fmt.upper() or 'this format'} does not store a selectable bit depth."
    )
