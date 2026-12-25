"""ReplayGain and RFC 7845 R128 gain-tag rules and conversions.

Opus stores its gain comments as ASCII Q7.8 integers named
``R128_TRACK_GAIN`` and ``R128_ALBUM_GAIN`` relative to the -23 LUFS R128
reference.  ReplayGain gains are dB values at the -18 LUFS reference, so the
two differ by a five-decibel offset and the Q7.8 scale.  These pure helpers own
the conversion, the int16 clamp and the per-file tag-mode rules so the writer
and the Vorbis reader cannot drift apart.

Changed in 3.8.0: new module - R128 gain helpers for WP-11.
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping

#: The tag modes ReplayGain Analyzer accepts.
TAG_MODES = ("auto", "replaygain", "r128")
#: The labels both ReplayGain UIs show for the three tag modes.
TAG_MODE_LABELS: tuple[str, ...] = ("Auto", "ReplayGain", "R128")

R128_TRACK_GAIN = "R128_TRACK_GAIN"
R128_ALBUM_GAIN = "R128_ALBUM_GAIN"
REPLAYGAIN_TRACK_GAIN = "REPLAYGAIN_TRACK_GAIN"
REPLAYGAIN_ALBUM_GAIN = "REPLAYGAIN_ALBUM_GAIN"

#: Q7.8 fixed-point scale: one unit is 1/256 dB.
R128_Q78_SCALE = 256
#: R128 is relative to -23 LUFS where ReplayGain is relative to -18 LUFS.
R128_REFERENCE_OFFSET_DB = 5.0
R128_INT16_MIN = -32768
R128_INT16_MAX = 32767


def is_opus_path(path: str) -> bool:
    """Return whether *path* names an Opus file by its extension."""
    return os.path.splitext(path)[1].lower() == ".opus"


def r128_opus_only_message(path: str) -> str:
    """Return the named refusal for R128 tag mode on a non-Opus file."""
    name = os.path.basename(path) or path
    return f"R128 tag mode applies to Opus files only: {name}"


def unknown_tag_mode_message(tag_mode: str) -> str:
    """Return the named error for an unknown ReplayGain tag mode."""
    return f"Unknown ReplayGain tag mode '{tag_mode}'; use auto, replaygain or r128."


def tag_mode_error(path: str, tag_mode: str) -> str | None:
    """Return the preflight error for a tag mode and target file, else None.

    Args:
        path: Audio file the write targets.
        tag_mode: Requested ``auto``, ``replaygain`` or ``r128`` mode.

    Returns:
        A named message when the mode is unknown or ``r128`` is asked for a
        non-Opus file; ``None`` when the write may proceed.
    """
    if tag_mode not in TAG_MODES:
        return unknown_tag_mode_message(tag_mode)
    if tag_mode == "r128" and not is_opus_path(path):
        return r128_opus_only_message(path)
    return None


def tag_mode_label(mode: str) -> str:
    """Return the UI label for a CLI tag-mode value (default ``Auto``)."""
    value = str(mode).strip().lower()
    if value == "replaygain":
        return "ReplayGain"
    if value == "r128":
        return "R128"
    return "Auto"


def tag_mode_argument(label: str) -> str:
    """Return the CLI tag-mode value for a UI label (default ``auto``)."""
    value = str(label).strip().lower()
    return value if value in TAG_MODES else "auto"


def parse_gain_db(value: str | float) -> float:
    """Parse a ReplayGain gain string such as ``'+2.34 dB'`` into dB.

    Raises:
        ValueError: The value is not a finite number of decibels.
    """
    if isinstance(value, bool):
        raise ValueError(f"Gain must be a finite dB value: {value!r}")
    if isinstance(value, (int, float)):
        gain = float(value)
    else:
        text = value.strip()
        if text.lower().endswith("db"):
            text = text[:-2].strip()
        gain = float(text)
    if not math.isfinite(gain):
        raise ValueError(f"Gain must be a finite dB value: {value!r}")
    return gain


def format_r128_gain(value: str | float) -> str:
    """Convert a ReplayGain gain to the ASCII Q7.8 integer Opus stores.

    The result is ``round((gain_dB - 5.0) * 256)`` clamped to the int16 range.
    """
    gain = parse_gain_db(value)
    raw = round((gain - R128_REFERENCE_OFFSET_DB) * R128_Q78_SCALE)
    clamped = max(R128_INT16_MIN, min(R128_INT16_MAX, int(raw)))
    return str(clamped)


def format_replaygain_gain_from_r128(value: str | int) -> str:
    """Convert an Opus R128 Q7.8 integer to a ReplayGain dB string.

    The result is ``value / 256 + 5.0`` dB formatted like the other
    ReplayGain gain values (for example ``'+2.34 dB'``).

    Raises:
        ValueError: The tag is not an int16 base-ten integer.
    """
    if isinstance(value, bool):
        raise ValueError(f"R128 gain tag is not an integer: {value!r}")
    if isinstance(value, int):
        raw = value
    else:
        raw = int(value.strip(), 10)
    if not R128_INT16_MIN <= raw <= R128_INT16_MAX:
        raise ValueError(f"R128 gain tag is outside the int16 range: {raw}")
    gain = raw / R128_Q78_SCALE + R128_REFERENCE_OFFSET_DB
    if abs(gain) < 0.005:
        gain = 0.0
    return f"{gain:+.2f} dB"


def replaygain_gain_from_r128(value: str | None) -> str | None:
    """Return the ReplayGain string for an R128 comment, or ``None``."""
    if value is None:
        return None
    try:
        return format_replaygain_gain_from_r128(value)
    except (TypeError, ValueError):
        return None


def opus_replaygain_fields(
    rg_tags: Mapping[str, str], tag_mode: str
) -> tuple[dict[str, str], tuple[str, ...]]:
    """Return the Opus comments to write and the comment names to remove.

    Args:
        rg_tags: Canonical ReplayGain fields and their values.
        tag_mode: ``auto``, ``replaygain`` or ``r128``.  ``auto`` resolves to
            R128 for an Opus file.

    Returns:
        ``(fields, removals)``: the comments to assign and the existing comment
        names to delete first.  In R128 mode each ReplayGain gain becomes its
        R128 counterpart and the old ReplayGain gain comment is removed; peaks
        stay in ReplayGain form.  In ``replaygain`` mode the four ReplayGain
        fields are written and stale R128 gain comments are removed.

    Raises:
        ValueError: The tag mode is unknown.
    """
    if tag_mode not in TAG_MODES:
        raise ValueError(unknown_tag_mode_message(tag_mode))

    fields: dict[str, str] = {}
    removals: list[str] = []

    if tag_mode == "replaygain":
        for key, value in rg_tags.items():
            fields[key] = value
            upper = key.upper()
            if upper == REPLAYGAIN_TRACK_GAIN:
                removals.append("r128_track_gain")
            elif upper == REPLAYGAIN_ALBUM_GAIN:
                removals.append("r128_album_gain")
    else:
        for key, value in rg_tags.items():
            upper = key.upper()
            if upper == REPLAYGAIN_TRACK_GAIN:
                fields[R128_TRACK_GAIN] = format_r128_gain(value)
                removals.append("replaygain_track_gain")
                removals.append("r128_track_gain")
            elif upper == REPLAYGAIN_ALBUM_GAIN:
                fields[R128_ALBUM_GAIN] = format_r128_gain(value)
                removals.append("replaygain_album_gain")
                removals.append("r128_album_gain")
            else:
                fields[key] = value

    return fields, tuple(dict.fromkeys(removals))
