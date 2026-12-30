"""core/parameters.py — Restoration's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-1).
The standalone Setup tab, the Master Driver card, the launcher parser and the
``audiosuite declip`` command build every parameter from this definition, so
its label, control, default, bounds, step and saved key cannot drift apart.
The window, the card and the command line share one saved value for each of
the nine settings.
"""

from __future__ import annotations

from collections.abc import Callable

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
)
from audio_suite_shared.parameter_spec import (
    canonical_slider_text as canonical_slider_text,
)
from audio_suite_shared.parameter_spec import (
    slider_value_error as slider_value_error,
)

from .declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from .decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from .dereverb import DEFAULT_RT60_S
from .wow_flutter import DEFAULT_DRIFT_CENTS

#: The repair modes in the order the window and card offer them.
MODES: tuple[str, ...] = ("declip", "decrackle", "wowflutter", "dereverb")

#: Shared config keys, one per saved preference.
RECURSIVE_KEY = "restoration_recursive"
STAGES_KEY = "restore_stages"
MODE_KEY = "restore_mode"
THRESHOLD_KEY = "restore_threshold"
MAX_RUN_KEY = "restore_max_run"
CRACKLE_RATIO_KEY = "restore_crackle_ratio"
CRACKLE_MAX_MS_KEY = "restore_crackle_max_ms"
WOW_DRIFT_KEY = "restore_wow_drift"
DEREVERB_RT60_KEY = "restore_dereverb_rt60"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

STAGES = ParameterSpec(
    key="stages",
    label="Stages:",
    kind="ordered_list",
    default="",
    saved_key=STAGES_KEY,
)

MODE = ParameterSpec(
    key="mode",
    label="Mode:",
    kind="choice",
    default="declip",
    choices=tuple(Choice(name, name) for name in MODES),
    saved_key=MODE_KEY,
)

THRESHOLD = ParameterSpec(
    key="threshold",
    label="Clipping threshold:",
    kind="slider",
    default=DEFAULT_THRESHOLD,
    minimum=0.50,
    maximum=1.00,
    step=0.01,
    saved_key=THRESHOLD_KEY,
)

MAX_RUN = ParameterSpec(
    key="max_run",
    label="Max plateau width (ms):",
    kind="slider",
    default=DEFAULT_MAX_RUN_MS,
    minimum=1,
    maximum=100,
    step=1,
    saved_key=MAX_RUN_KEY,
)

CRACKLE_RATIO = ParameterSpec(
    key="crackle_ratio",
    label="Click ratio over median:",
    kind="slider",
    default=DEFAULT_RATIO,
    minimum=2.0,
    maximum=10.0,
    step=0.1,
    saved_key=CRACKLE_RATIO_KEY,
)

CRACKLE_MAX_MS = ParameterSpec(
    key="crackle_max_ms",
    label="Max click width (ms):",
    kind="slider",
    default=DEFAULT_MAX_WIDTH_MS,
    minimum=1.0,
    maximum=20.0,
    step=0.5,
    saved_key=CRACKLE_MAX_MS_KEY,
)

WOW_DRIFT = ParameterSpec(
    key="wow_drift",
    label="Minimum drift (cents):",
    kind="slider",
    default=DEFAULT_DRIFT_CENTS,
    minimum=0.5,
    maximum=20.0,
    step=0.5,
    saved_key=WOW_DRIFT_KEY,
)

DEREVERB_RT60 = ParameterSpec(
    key="dereverb_rt60",
    label="Reverb time (s):",
    kind="slider",
    default=DEFAULT_RT60_S,
    minimum=0.2,
    maximum=2.0,
    step=0.1,
    saved_key=DEREVERB_RT60_KEY,
)

#: The nine parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    STAGES,
    MODE,
    THRESHOLD,
    MAX_RUN,
    CRACKLE_RATIO,
    CRACKLE_MAX_MS,
    WOW_DRIFT,
    DEREVERB_RT60,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "restoration_recursive",
    "stages": "restore_stages",
    "mode": "restore_mode",
    "threshold": "restore_threshold",
    "max_run": "restore_max_run",
    "crackle_ratio": "restore_crackle_ratio",
    "crackle_max_ms": "restore_crackle_max_ms",
    "wow_drift": "restore_wow_drift",
    "dereverb_rt60": "restore_dereverb_rt60",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "stages": "stages_var",
    "mode": "mode_var",
    "threshold": "threshold",
    "max_run": "max_run",
    "crackle_ratio": "crackle_ratio",
    "crackle_max_ms": "crackle_max",
    "wow_drift": "wow_drift",
    "dereverb_rt60": "dereverb_rt60",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}

#: Hint beside the ordered stage-list editor on both surfaces.
STAGES_HINT = "Select a stage to edit its settings; stages run in order."

#: Card note for the interactive-only Diagnose action.
DIAGNOSE_CARD_NOTE = (
    "Note: Diagnose is available in the Restoration window or with "
    "audiosuite declip --diagnose."
)


def normalize_recursive(value: object) -> bool:
    """Return *value* as the saved scan-scope boolean.

    Args:
        value: Saved or entered scope in any spelling.

    Returns:
        The boolean scope, or the shared default when *value* is unusable.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "yes", "on"}:
            return True
        if text in {"0", "false", "no", "off", ""}:
            return False
    return bool(RECURSIVE.default)


def normalize_mode(value: object) -> str:
    """Return *value* as a stored repair-mode id.

    Args:
        value: Saved mode id, displayed choice label or unusable object.

    Returns:
        The stored mode id, or the default ``declip`` when unusable.
    """
    if isinstance(value, str):
        stored = MODE.to_stored(value.strip())
        if stored:
            return stored
    return str(MODE.default)


def normalize_stages(value: object) -> str:
    """Return a saved ordered stage list as comma-separated names.

    Args:
        value: A comma-separated string, a sequence of names, or an unusable
            object.

    Returns:
        Canonical comma-separated mode names, or ``""`` when the list is
        empty or names an unknown mode.
    """
    if isinstance(value, str):
        parts = value.split(",")
    elif isinstance(value, (list, tuple)):
        parts = [str(part) for part in value]
    else:
        return ""
    names = [part.strip() for part in parts]
    if not names or any(not name for name in names):
        return ""
    if any(name not in MODES for name in names):
        return ""
    return ",".join(names)


def _slider_normalizer(spec: ParameterSpec) -> Callable[[object], str]:
    """Return a normalizer that keeps *spec*'s value on canonical text."""

    def _normalize(value: object) -> str:
        return canonical_slider_text(spec, value)

    return _normalize


normalize_threshold = _slider_normalizer(THRESHOLD)
normalize_max_run = _slider_normalizer(MAX_RUN)
normalize_crackle_ratio = _slider_normalizer(CRACKLE_RATIO)
normalize_crackle_max_ms = _slider_normalizer(CRACKLE_MAX_MS)
normalize_wow_drift = _slider_normalizer(WOW_DRIFT)
normalize_dereverb_rt60 = _slider_normalizer(DEREVERB_RT60)

#: Slider specification -> its normalizer, for the launcher and config.
SLIDER_NORMALIZERS = {
    THRESHOLD.key: normalize_threshold,
    MAX_RUN.key: normalize_max_run,
    CRACKLE_RATIO.key: normalize_crackle_ratio,
    CRACKLE_MAX_MS.key: normalize_crackle_max_ms,
    WOW_DRIFT.key: normalize_wow_drift,
    DEREVERB_RT60.key: normalize_dereverb_rt60,
}
