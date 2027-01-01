"""core/parameters.py — CUE Sheet Generator's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-11).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite cue generate`` command derive every label, default, saved key and
flag from this definition, so they cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from audio_suite_shared.parameter_spec import ParameterSpec

#: Default sheet written beside the tracks when no target is named.
DEFAULT_SHEET_NAME = "album.cue"

#: Shared top-level config keys.
SHEET_FILE_KEY = "cue_sheet_output"
ALBUM_TITLE_KEY = "cue_sheet_album_title"
ALBUM_ARTIST_KEY = "cue_sheet_album_artist"

#: Launcher flags for the shared parameters.
SHEET_FILE_FLAG = "--output"
ALBUM_TITLE_FLAG = "--album-title"
ALBUM_ARTIST_FLAG = "--album-artist"

SHEET_FILE = ParameterSpec(
    key="sheet_file",
    label="Sheet file (optional):",
    kind="folder",
    default="",
    saved_key=SHEET_FILE_KEY,
)

ALBUM_TITLE = ParameterSpec(
    key="album_title",
    label="Album title:",
    kind="text",
    default="",
    saved_key=ALBUM_TITLE_KEY,
)

ALBUM_ARTIST = ParameterSpec(
    key="album_artist",
    label="Album artist:",
    kind="text",
    default="",
    saved_key=ALBUM_ARTIST_KEY,
)

#: The three parameters in the order the window and the card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    SHEET_FILE,
    ALBUM_TITLE,
    ALBUM_ARTIST,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "sheet_file": "cue_sheet_output",
    "album_title": "cue_sheet_album_title",
    "album_artist": "cue_sheet_album_artist",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "sheet_file": "output_path",
    "album_title": "album_title",
    "album_artist": "album_artist",
}

#: Parameter key -> launcher dataclass attribute holding its value.
LAUNCHER_FIELDS: dict[str, str] = {
    "sheet_file": "output",
    "album_title": "album_title",
    "album_artist": "album_artist",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


@dataclass(frozen=True)
class SheetFileDialog:
    """The shared save-dialog contract for the optional sheet file."""

    title: str
    extension: str
    filetypes: tuple[tuple[str, str], ...]


#: Dialog title, extension and filters shared by both surfaces.
SHEET_FILE_DIALOG = SheetFileDialog(
    title="Select CUE Sheet File",
    extension=".cue",
    filetypes=(("CUE sheet", "*.cue"), ("All files", "*.*")),
)


def _normalize_text(value: object) -> str:
    """Return trimmed text, or ``""`` for a non-string value."""
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_sheet_file(value: object) -> str:
    """Return a saved sheet path, trimmed, or ``""`` when blank."""
    return _normalize_text(value)


def normalize_album_title(value: object) -> str:
    """Return a saved album title, trimmed, or ``""`` when blank."""
    return _normalize_text(value)


def normalize_album_artist(value: object) -> str:
    """Return a saved album artist, trimmed, or ``""`` when blank."""
    return _normalize_text(value)


#: Parameter key -> canonical normalizer shared by every surface.
NORMALIZERS: dict[str, Callable[[object], Any]] = {
    SHEET_FILE.key: normalize_sheet_file,
    ALBUM_TITLE.key: normalize_album_title,
    ALBUM_ARTIST.key: normalize_album_artist,
}


def normalize_value(key: str, value: object) -> Any:
    """Return *value* normalized by the canonical rule for *key*."""
    return NORMALIZERS[key](value)
