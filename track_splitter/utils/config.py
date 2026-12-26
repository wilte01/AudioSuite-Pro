"""config.py — Track Splitter's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-1).
All seven Track Splitter settings are saved in the shared
``audio_suite_config.json`` under the ``track_splitter_*`` keys the parameter
definitions name.  The window, the Master Driver card and a fresh launch read
them here, so a surface opens on the value the other surface saved.

An old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared key is saved.
"""

from __future__ import annotations

from audio_suite_shared import suite_config

from ..core import parameters
from ..core.models import BOUNDARY_RULES
from ..core.naming import pattern_error

#: Shared-config keys holding the seven preferences.
OUTPUT_DIR_KEY = parameters.OUTPUT_DIR.saved_key
MIN_SILENCE_KEY = parameters.MIN_SILENCE.saved_key
SILENCE_DB_KEY = parameters.SILENCE_DB.saved_key
MIN_TRACK_KEY = parameters.MIN_TRACK.saved_key
BOUNDARY_KEY = parameters.BOUNDARY.saved_key
NAMING_KEY = parameters.NAMING.saved_key
CUE_KEY = parameters.CUE.saved_key

#: Default slider texts, matching the window and card values.
_DEFAULT_MIN_SILENCE_TEXT = f"{parameters.MIN_SILENCE.default:g}"
_DEFAULT_SILENCE_DB_TEXT = f"{parameters.SILENCE_DB.default:g}"
_DEFAULT_MIN_TRACK_TEXT = f"{parameters.MIN_TRACK.default:g}"


def load_output_dir() -> str:
    """Return the saved output folder, or an empty string when unset.

    Returns:
        The stored folder path as text, or ``""`` for a missing or non-text
        value.
    """
    stored = suite_config.load_shared_preference(OUTPUT_DIR_KEY, "")
    if isinstance(stored, str):
        return stored
    return ""


def save_output_dir(output_dir: str) -> None:
    """Persist the output folder.

    Args:
        output_dir: The folder text the surface shows; empty is allowed.
    """
    suite_config.save_value(OUTPUT_DIR_KEY, str(output_dir))


def _load_slider_text(
    key: str,
    default_text: str,
    minimum: float,
    maximum: float,
) -> str:
    """Return a saved slider value as text, or *default_text* when unusable."""
    stored = suite_config.load_shared_preference(key, default_text)
    if isinstance(stored, bool) or stored is None:
        return default_text
    text = str(stored).strip()
    if not text:
        return default_text
    try:
        number = float(text)
    except ValueError:
        return default_text
    if not (minimum <= number <= maximum):
        return default_text
    return text


def load_min_silence() -> str:
    """Return the saved minimum-silence length as text.

    Returns:
        A value in the spec bounds as text, or ``"700"`` when unusable.
    """
    return _load_slider_text(
        MIN_SILENCE_KEY,
        _DEFAULT_MIN_SILENCE_TEXT,
        float(parameters.MIN_SILENCE.minimum or 0),
        float(parameters.MIN_SILENCE.maximum or 0),
    )


def save_min_silence(min_silence: str | int | float) -> None:
    """Persist the minimum-silence length as text."""
    text = str(min_silence).strip() or _DEFAULT_MIN_SILENCE_TEXT
    suite_config.save_value(MIN_SILENCE_KEY, text)


def load_silence_db() -> str:
    """Return the saved silence threshold as text.

    Returns:
        A value in the spec bounds as text, or ``"-45"`` when unusable.
    """
    return _load_slider_text(
        SILENCE_DB_KEY,
        _DEFAULT_SILENCE_DB_TEXT,
        float(parameters.SILENCE_DB.minimum or 0),
        float(parameters.SILENCE_DB.maximum or 0),
    )


def save_silence_db(silence_db: str | int | float) -> None:
    """Persist the silence threshold as text."""
    text = str(silence_db).strip() or _DEFAULT_SILENCE_DB_TEXT
    suite_config.save_value(SILENCE_DB_KEY, text)


def load_min_track() -> str:
    """Return the saved minimum-track length as text.

    Returns:
        A value in the spec bounds as text, or ``"5000"`` when unusable.
    """
    return _load_slider_text(
        MIN_TRACK_KEY,
        _DEFAULT_MIN_TRACK_TEXT,
        float(parameters.MIN_TRACK.minimum or 0),
        float(parameters.MIN_TRACK.maximum or 0),
    )


def save_min_track(min_track: str | int | float) -> None:
    """Persist the minimum-track length as text."""
    text = str(min_track).strip() or _DEFAULT_MIN_TRACK_TEXT
    suite_config.save_value(MIN_TRACK_KEY, text)


def load_boundary() -> str:
    """Return the saved boundary rule id.

    Returns:
        One of ``BOUNDARY_RULES``, or the default ``midpoint`` when unknown.
    """
    stored = suite_config.load_shared_preference(
        BOUNDARY_KEY, parameters.BOUNDARY.default
    )
    if isinstance(stored, str) and stored in BOUNDARY_RULES:
        return stored
    return str(parameters.BOUNDARY.default)


def save_boundary(boundary: str) -> None:
    """Persist the stored boundary rule id."""
    suite_config.save_value(BOUNDARY_KEY, str(boundary))


def load_naming() -> str:
    """Return the saved naming pattern.

    Returns:
        A valid pattern, or the default when missing or unusable.
    """
    stored = suite_config.load_shared_preference(NAMING_KEY, parameters.NAMING.default)
    if isinstance(stored, str) and stored.strip() and not pattern_error(stored):
        return stored
    return str(parameters.NAMING.default)


def save_naming(naming: str) -> None:
    """Persist the naming pattern."""
    suite_config.save_value(NAMING_KEY, str(naming))


def load_cue() -> bool:
    """Return whether the saved run writes a CUE sheet.

    Returns:
        The saved boolean, or the default ``True`` when unusable.
    """
    stored = suite_config.load_shared_preference(CUE_KEY, parameters.CUE.default)
    if isinstance(stored, bool):
        return stored
    return bool(parameters.CUE.default)


def save_cue(cue: bool) -> None:
    """Persist whether the run writes a CUE sheet."""
    suite_config.save_value(CUE_KEY, bool(cue))
