"""config.py — Metadata Scrubber's saved switch preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-1).
The scan scope and three preservation switches are saved in the shared
``audio_suite_config.json`` under the keys the parameter definitions name.  The
window, the Master Driver card and a fresh launch read them here, so a surface
opens on the value the other surface saved.

An old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared key is saved.
"""

from __future__ import annotations

from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters


def _legacy_card_name(spec: ParameterSpec) -> str:
    """Return the old nested ``card_settings`` name for *spec*."""
    return parameters.STATE_VARIABLES[spec.key]


def _load_switch(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=_legacy_card_name(spec)
    )
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_switch(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    suite_config.save_value(spec.saved_key, bool(value))


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders.

    Returns:
        The saved boolean, or ``DEFAULT_RECURSIVE_SCAN`` when unusable.
    """
    return _load_switch(parameters.RECURSIVE)


def save_recursive(value: object) -> None:
    """Persist the scan scope.

    Args:
        value: Whether discovery also reads the folder's sub-folders.
    """
    _save_switch(parameters.RECURSIVE, value)


def load_preserve_lyrics() -> bool:
    """Return whether the saved run keeps lyrics fields."""
    return _load_switch(parameters.PRESERVE_LYRICS)


def save_preserve_lyrics(value: object) -> None:
    """Persist the lyrics-preservation switch."""
    _save_switch(parameters.PRESERVE_LYRICS, value)


def load_preserve_album_artist() -> bool:
    """Return whether the saved run keeps the Album Artist field."""
    return _load_switch(parameters.PRESERVE_ALBUM_ARTIST)


def save_preserve_album_artist(value: object) -> None:
    """Persist the Album Artist preservation switch."""
    _save_switch(parameters.PRESERVE_ALBUM_ARTIST, value)


def load_preserve_embedded_art() -> bool:
    """Return whether the saved run keeps embedded artwork."""
    return _load_switch(parameters.PRESERVE_EMBEDDED_ART)


def save_preserve_embedded_art(value: object) -> None:
    """Persist the embedded-art preservation switch."""
    _save_switch(parameters.PRESERVE_EMBEDDED_ART, value)


#: Parameter key -> saver for the surface that traces a switch's variable.
SWITCH_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.PRESERVE_LYRICS.key: save_preserve_lyrics,
    parameters.PRESERVE_ALBUM_ARTIST.key: save_preserve_album_artist,
    parameters.PRESERVE_EMBEDDED_ART.key: save_preserve_embedded_art,
}
