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
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters
from ..core.models import BOUNDARY_RULES
from ..core.naming import pattern_error


def load_output_dir() -> str:
    """Return the saved output folder, or an empty string when unset.

    Returns:
        The stored folder path as text, or ``""`` for a missing or non-text
        value.
    """
    stored = suite_config.load_shared_preference(parameters.OUTPUT_DIR.saved_key, "")
    if isinstance(stored, str):
        return stored
    return ""


def save_output_dir(output_dir: str) -> None:
    """Persist the output folder.

    Args:
        output_dir: The folder text the surface shows; empty is allowed.
    """
    suite_config.save_value(parameters.OUTPUT_DIR.saved_key, str(output_dir))


def _load_slider(spec: ParameterSpec) -> str:
    """Return a saved slider value as text, or the spec's default text."""
    default_text = f"{spec.default:g}"
    stored = suite_config.load_shared_preference(spec.saved_key, default_text)
    if isinstance(stored, bool) or stored is None:
        return default_text
    text = str(stored).strip()
    if not text:
        return default_text
    try:
        number = float(text)
    except ValueError:
        return default_text
    minimum = float(spec.minimum or 0)
    maximum = float(spec.maximum or 0)
    if not minimum <= number <= maximum:
        return default_text
    return text


def _save_slider(spec: ParameterSpec, value: str | int | float) -> None:
    """Persist a slider value as trimmed text, falling back to its default."""
    text = str(value).strip() or f"{spec.default:g}"
    suite_config.save_value(spec.saved_key, text)


def load_min_silence() -> str:
    """Return the saved minimum-silence length as text.

    Returns:
        A value in the spec bounds as text, or ``"700"`` when unusable.
    """
    return _load_slider(parameters.MIN_SILENCE)


def save_min_silence(min_silence: str | int | float) -> None:
    """Persist the minimum-silence length as text."""
    _save_slider(parameters.MIN_SILENCE, min_silence)


def load_silence_db() -> str:
    """Return the saved silence threshold as text.

    Returns:
        A value in the spec bounds as text, or ``"-45"`` when unusable.
    """
    return _load_slider(parameters.SILENCE_DB)


def save_silence_db(silence_db: str | int | float) -> None:
    """Persist the silence threshold as text."""
    _save_slider(parameters.SILENCE_DB, silence_db)


def load_min_track() -> str:
    """Return the saved minimum-track length as text.

    Returns:
        A value in the spec bounds as text, or ``"5000"`` when unusable.
    """
    return _load_slider(parameters.MIN_TRACK)


def save_min_track(min_track: str | int | float) -> None:
    """Persist the minimum-track length as text."""
    _save_slider(parameters.MIN_TRACK, min_track)


def load_boundary() -> str:
    """Return the saved boundary rule id.

    Returns:
        One of ``BOUNDARY_RULES``, or the default ``midpoint`` when unknown.
    """
    stored = suite_config.load_shared_preference(
        parameters.BOUNDARY.saved_key, parameters.BOUNDARY.default
    )
    if isinstance(stored, str) and stored in BOUNDARY_RULES:
        return stored
    return str(parameters.BOUNDARY.default)


def save_boundary(boundary: str) -> None:
    """Persist the stored boundary rule id."""
    suite_config.save_value(parameters.BOUNDARY.saved_key, str(boundary))


def load_naming() -> str:
    """Return the saved naming pattern.

    Returns:
        A valid pattern, or the default when missing or unusable.
    """
    stored = suite_config.load_shared_preference(
        parameters.NAMING.saved_key, parameters.NAMING.default
    )
    if isinstance(stored, str) and stored.strip() and not pattern_error(stored):
        return stored
    return str(parameters.NAMING.default)


def save_naming(naming: str) -> None:
    """Persist the naming pattern."""
    suite_config.save_value(parameters.NAMING.saved_key, str(naming))


def load_cue() -> bool:
    """Return whether the saved run writes a CUE sheet.

    Returns:
        The saved boolean, or the default ``True`` when unusable.
    """
    stored = suite_config.load_shared_preference(
        parameters.CUE.saved_key, parameters.CUE.default
    )
    if isinstance(stored, bool):
        return stored
    return bool(parameters.CUE.default)


def save_cue(cue: bool) -> None:
    """Persist whether the run writes a CUE sheet."""
    suite_config.save_value(parameters.CUE.saved_key, bool(cue))
