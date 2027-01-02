"""core/parameters.py — ASX Playlist Extractor's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md
W4-14). The standalone Setup tab and the Master Driver card build the scan
scope from this definition, so its label, control, default and saved key
cannot drift apart. The window, the card and the command line share one saved
value for the scope.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec

#: Shared config key holding the scan scope.
RECURSIVE_KEY = "asx_recursive"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

#: The parameter in the order both surfaces show it.
PARAMETERS: tuple[ParameterSpec, ...] = (RECURSIVE,)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "asx_recursive",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}

#: Launcher and driver flags for the scan scope.
RECURSIVE_ON_FLAG = "--recursive"
RECURSIVE_OFF_FLAG = "--no-recursive"


def normalize_recursive(value: object) -> bool:
    """Return a saved scope as a real bool, or the canonical default.

    Args:
        value: A stored or supplied scope value.

    Returns:
        The boolean scope when *value* is a real bool, else the parameter's
        canonical default.
    """
    if isinstance(value, bool):
        return value
    return bool(RECURSIVE.default)
