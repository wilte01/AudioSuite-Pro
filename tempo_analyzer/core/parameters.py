"""core/parameters.py — Tempo Analyzer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-9).
The standalone Setup tab and the Master Driver card build the scan scope and
naming scheme from these definitions, so their labels, order, controls,
choices, defaults and saved keys cannot drift apart.  The window, the card and
the command line share one saved value for each setting.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .tempo_schemes import DEFAULT_SCHEME, TEMPO_SCHEMES

#: Shared config keys holding the two settings.
RECURSIVE_KEY = "tempo_recursive"
SCHEME_KEY = "tempo_scheme"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

SCHEME = ParameterSpec(
    key="scheme",
    label="Tempo Naming Scheme:",
    kind="choice",
    default=DEFAULT_SCHEME,
    choices=tuple(Choice(name, name) for name in TEMPO_SCHEMES),
    saved_key=SCHEME_KEY,
)

#: The two parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (RECURSIVE, SCHEME)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "tempo_recursive",
    "scheme": "tempo_scheme",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "scheme": "tempo_scheme",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_scheme(value: object) -> str:
    """Return a saved scheme name when it is one of the tool's schemes.

    Args:
        value: Saved or entered scheme name.

    Returns:
        The scheme name when it is one of ``TEMPO_SCHEMES``, otherwise the
        default ``"Italian"``.
    """
    if isinstance(value, str) and value in SCHEME.stored_values():
        return value
    return str(SCHEME.default)
