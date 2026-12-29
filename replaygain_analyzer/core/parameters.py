"""core/parameters.py — ReplayGain Analyzer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-2).
The standalone Setup tab and the Master Driver card build the scan scope,
target loudness, Tag format and lossless MP3 gain controls from these
definitions, so their labels, order, choices, defaults and saved keys cannot
drift apart.
"""

from __future__ import annotations

import math

from audio_suite_shared.cli_dataclasses import VALID_TARGET_LUFS_VALUES
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import Choice, ParameterSpec
from audio_suite_shared.replaygain_tags import TAG_MODE_LABELS, TAG_MODES

#: Shared config keys holding the four settings.
RECURSIVE_KEY = "replaygain_recursive"
TARGET_LUFS_KEY = "replaygain_target_lufs"
TAG_MODE_KEY = "replaygain_tag_mode"
APPLY_GAIN_KEY = "replaygain_apply_gain"

#: The one value the target slider opens on.
TARGET_LUFS_DEFAULT_VALUE = -16.0
TARGET_LUFS_DEFAULT = f"{TARGET_LUFS_DEFAULT_VALUE:.1f}"

#: Target loudness choices shown by the slider, in its stop order.
TARGET_LUFS_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=f"{value:.1f}", stored=f"{value:.1f}")
    for value in VALID_TARGET_LUFS_VALUES
)

#: Caption beside the target slider, derived from the shared permitted stops.
TARGET_LUFS_RANGE_TEXT = (
    f"{min(VALID_TARGET_LUFS_VALUES):g} to {max(VALID_TARGET_LUFS_VALUES):g}"
)

#: Tag format choices shown by the combobox, with their stored CLI ids.
TAG_MODE_CHOICES: tuple[Choice, ...] = tuple(
    Choice(label=label, stored=mode)
    for label, mode in zip(TAG_MODE_LABELS, TAG_MODES, strict=True)
)

#: The default tag mode is the first declared mode (``auto``).
TAG_MODE_DEFAULT = TAG_MODES[0]

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

TARGET_LUFS = ParameterSpec(
    key="target_lufs",
    label="Target LUFS Level:",
    kind="choice_slider",
    default=TARGET_LUFS_DEFAULT,
    choices=TARGET_LUFS_CHOICES,
    saved_key=TARGET_LUFS_KEY,
)

TAG_MODE = ParameterSpec(
    key="tag_mode",
    label="Tag format:",
    kind="choice",
    default=TAG_MODE_DEFAULT,
    choices=TAG_MODE_CHOICES,
    saved_key=TAG_MODE_KEY,
)

APPLY_GAIN = ParameterSpec(
    key="apply_lossless_gain",
    label="Apply track gain losslessly to MP3 files",
    kind="switch",
    default=False,
    saved_key=APPLY_GAIN_KEY,
)

#: The four parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    TARGET_LUFS,
    TAG_MODE,
    APPLY_GAIN,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "rg_recursive",
    "target_lufs": "rg_lufs",
    "tag_mode": "rg_tag_mode",
    "apply_lossless_gain": "rg_apply_gain",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "target_lufs": "target_lufs",
    "tag_mode": "tag_mode",
    "apply_lossless_gain": "apply_lossless_gain_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_target_lufs(value: object) -> str:
    """Return a target loudness as its canonical stored text.

    Args:
        value: Saved or entered target value in any numeric spelling.

    Returns:
        The matching permitted stop as ``-16.0``-style text, or the default
        when *value* is not a permitted target.
    """
    if isinstance(value, bool) or value is None:
        return str(TARGET_LUFS.default)
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return str(TARGET_LUFS.default)
    if not math.isfinite(number):
        return str(TARGET_LUFS.default)
    for choice in TARGET_LUFS_CHOICES:
        if math.isclose(number, float(choice.stored), abs_tol=1e-6):
            return choice.stored
    return str(TARGET_LUFS.default)


def normalize_tag_mode(value: object) -> str:
    """Return a tag mode as its stored CLI id.

    Accepts the displayed labels (``Auto``, ``ReplayGain``, ``R128``) and the
    stored ids, so the window's display variable and the card's id variable
    save the same value.

    Args:
        value: Saved or displayed tag mode.

    Returns:
        One of the stored ids, or the default for an unknown value.
    """
    text = str(value).strip()
    stored = TAG_MODE.to_stored(text)
    if stored is not None:
        return stored
    lowered = text.lower()
    if lowered in TAG_MODE.stored_values():
        return lowered
    return str(TAG_MODE.default)
