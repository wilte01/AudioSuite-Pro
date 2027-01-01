"""core/parameters.py — Artwork Extractor's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-10).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite artwork`` commands derive every label, default, saved key and flag
from this definition, so they cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec

#: Default sidecar base name; its extension follows the image's own format.
DEFAULT_SIDECAR_NAME = "cover"

#: Shared top-level config keys.
RECURSIVE_KEY = "artwork_recursive"
SIDECAR_NAME_KEY = "artwork_sidecar_name"
FORCE_KEY = "artwork_force"

#: Launcher and command-line flags for the shared parameters.
NAME_FLAG = "--name"
FORCE_ON_FLAG = "--force"
FORCE_OFF_FLAG = "--no-force"
RECURSIVE_ON_FLAG = "--recursive"
RECURSIVE_OFF_FLAG = "--no-recursive"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

SIDECAR_NAME = ParameterSpec(
    key="sidecar_name",
    label="Sidecar name:",
    kind="text",
    default=DEFAULT_SIDECAR_NAME,
    saved_key=SIDECAR_NAME_KEY,
)

FORCE = ParameterSpec(
    key="force",
    label="Replace an existing sidecar",
    kind="switch",
    default=False,
    saved_key=FORCE_KEY,
)

#: The three parameters in the order the window and the card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    SIDECAR_NAME,
    FORCE,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "artwork_recursive",
    "sidecar_name": "artwork_sidecar_name",
    "force": "artwork_force",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive_var",
    "sidecar_name": "sidecar_name",
    "force": "force_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_recursive(value: object) -> bool:
    """Return a saved Include subfolders tick, accepting only a real bool."""
    if isinstance(value, bool):
        return value
    return bool(RECURSIVE.default)


def normalize_force(value: object) -> bool:
    """Return a saved Replace switch, accepting only a real bool."""
    if isinstance(value, bool):
        return value
    return bool(FORCE.default)


def sidecar_name_error(name: object) -> str:
    """Return the user-facing sidecar-name error, or ``""`` when valid.

    A name carrying a path would write outside the album folder, and an empty
    name would produce a bare extension, so both are refused before a run
    starts rather than by the writer once files are already being read.
    """
    if not isinstance(name, str) or not name.strip():
        return "Sidecar name must not be empty."
    trimmed = name.strip()
    if trimmed in {".", ".."} or "/" in trimmed or "\\" in trimmed:
        return f"Sidecar name must be a bare file name, got {name!r}."
    return ""


def normalize_sidecar_name(value: object) -> str:
    """Return a saved sidecar base name, falling back to the spec default."""
    if isinstance(value, str):
        trimmed = value.strip()
        if sidecar_name_error(trimmed) == "":
            return trimmed
    return str(SIDECAR_NAME.default)


#: Parameter key -> canonical normalizer shared by every surface.
NORMALIZERS: dict[str, Callable[[object], Any]] = {
    RECURSIVE.key: normalize_recursive,
    SIDECAR_NAME.key: normalize_sidecar_name,
    FORCE.key: normalize_force,
}


def normalize_value(key: str, value: object) -> Any:
    """Return *value* normalized by the canonical rule for *key*."""
    return NORMALIZERS[key](value)
