"""core/parameters.py — Spectral Repair's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-2).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite spectral`` command build every parameter from this definition, so
its label, control, default, choices, bounds and step cannot drift apart.  The
time range shares one row shape and the ``0 = to end`` rule on both surfaces.
The Regions list stays window-only because the batch applies one selection to
every file.  The window, the card and the command line share one saved value
for each of the seven settings through ``utils/config.py``.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    canonical_slider_text,
)

from .file_processor import OPERATIONS, RepairSettings, parse_band
from .ops import HEAL_METHODS

#: The operations the window and the card offer.  ``replace`` copies a donor
#: file's cells, which needs a donor file the card cannot name; the batch
#: command offers it with ``--source``.
EDITOR_OPERATIONS: tuple[str, ...] = tuple(
    name for name in OPERATIONS if name != "replace"
)

#: Every operation the batch command accepts, including ``replace``.
BATCH_OPERATIONS: tuple[str, ...] = OPERATIONS

#: Fill directions offered for ``heal``; the engine validates the same list.
EDITOR_METHODS: tuple[str, ...] = HEAL_METHODS

#: The engine's default repair supplies every default value once.
_ENGINE_DEFAULTS = RepairSettings()

DEFAULT_OPERATION: str = _ENGINE_DEFAULTS.operation
DEFAULT_BAND: str = _ENGINE_DEFAULTS.band_text
DEFAULT_BAND_LOW_HZ: float = _ENGINE_DEFAULTS.band_low_hz
DEFAULT_BAND_HIGH_HZ: float = _ENGINE_DEFAULTS.band_high_hz
DEFAULT_ATTENUATION_DB: float = _ENGINE_DEFAULTS.attenuation_db
DEFAULT_START_S: float = _ENGINE_DEFAULTS.start_s
DEFAULT_END_S: float = _ENGINE_DEFAULTS.end_s
DEFAULT_METHOD: str = _ENGINE_DEFAULTS.method
DEFAULT_N_FFT: int = int(_ENGINE_DEFAULTS.n_fft)

#: Bounds and step shared by both surfaces and the command line.
MIN_ATTENUATION_DB = -60.0
MAX_ATTENUATION_DB = -1.0
ATTENUATION_STEP_DB = 1.0
MIN_N_FFT = 256
MAX_N_FFT = 16384
N_FFT_STEP = 256

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
OPERATION_KEY = "spectral_repair_op"
BAND_KEY = "spectral_repair_band"
START_KEY = "spectral_repair_start"
END_KEY = "spectral_repair_end"
ATTENUATION_KEY = "spectral_repair_db"
METHOD_KEY = "spectral_repair_method"
N_FFT_KEY = "spectral_repair_n_fft"

OPERATION = ParameterSpec(
    key="operation",
    label="Operation:",
    kind="choice",
    default=DEFAULT_OPERATION,
    choices=tuple(Choice(name, name) for name in EDITOR_OPERATIONS),
    saved_key=OPERATION_KEY,
)

BAND = ParameterSpec(
    key="band",
    label="Band (Hz):",
    kind="text",
    default=DEFAULT_BAND,
    saved_key=BAND_KEY,
)

TIME_START = ParameterSpec(
    key="start_s",
    label="Time (s):",
    kind="text",
    default=f"{DEFAULT_START_S:g}",
    saved_key=START_KEY,
)

TIME_END = ParameterSpec(
    key="end_s",
    label="Time (s):",
    kind="text",
    default=f"{DEFAULT_END_S:g}",
    saved_key=END_KEY,
)

ATTENUATION = ParameterSpec(
    key="attenuation_db",
    label="Attenuation (dB):",
    kind="slider",
    default=DEFAULT_ATTENUATION_DB,
    minimum=MIN_ATTENUATION_DB,
    maximum=MAX_ATTENUATION_DB,
    step=ATTENUATION_STEP_DB,
    saved_key=ATTENUATION_KEY,
)

METHOD = ParameterSpec(
    key="method",
    label="Heal method:",
    kind="choice",
    default=DEFAULT_METHOD,
    choices=tuple(Choice(name, name) for name in EDITOR_METHODS),
    saved_key=METHOD_KEY,
)

N_FFT = ParameterSpec(
    key="n_fft",
    label="FFT size (samples):",
    kind="slider",
    default=DEFAULT_N_FFT,
    minimum=MIN_N_FFT,
    maximum=MAX_N_FFT,
    step=N_FFT_STEP,
    saved_key=N_FFT_KEY,
)

#: The seven parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    OPERATION,
    BAND,
    TIME_START,
    TIME_END,
    ATTENUATION,
    METHOD,
    N_FFT,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "operation": "spectral_repair_op",
    "band": "spectral_repair_band",
    "start_s": "spectral_repair_start",
    "end_s": "spectral_repair_end",
    "attenuation_db": "spectral_repair_db",
    "method": "spectral_repair_method",
    "n_fft": "spectral_repair_n_fft",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "operation": "op_var",
    "band": "band_var",
    "start_s": "start_var",
    "end_s": "end_var",
    "attenuation_db": "db_var",
    "method": "method_var",
    "n_fft": "n_fft_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}

#: Rule shown beside the end field of the time row on both surfaces.
TIME_RANGE_HINT = "0 = to end"

#: Card note for the interactive-only Regions editor.
REGIONS_CARD_NOTE = (
    "Note: The Regions list, Add Region and Remove Region are available in "
    "the Spectral Repair window; a batch run applies the selection above to "
    "every file."
)


def _choice_normalizer(spec: ParameterSpec) -> Callable[[object], str]:
    """Return a normalizer that keeps *spec*'s value on a stored choice id."""

    def _normalize(value: object) -> str:
        if isinstance(value, str):
            stored = spec.to_stored(value.strip())
            if stored:
                return stored
        return str(spec.default)

    return _normalize


def _time_normalizer(default: str) -> Callable[[object], str]:
    """Return a normalizer for a non-negative time in seconds."""

    def _normalize(value: object) -> str:
        if isinstance(value, bool) or value is None:
            return default
        try:
            number = float(str(value).strip())
        except (TypeError, ValueError):
            return default
        if not math.isfinite(number) or number < 0.0:
            return default
        return f"{number:g}"

    return _normalize


def _slider_normalizer(spec: ParameterSpec) -> Callable[[object], str]:
    """Return a normalizer that keeps *spec*'s value on canonical text."""

    def _normalize(value: object) -> str:
        return canonical_slider_text(spec, value)

    return _normalize


normalize_operation = _choice_normalizer(OPERATION)
normalize_method = _choice_normalizer(METHOD)
normalize_start = _time_normalizer(str(TIME_START.default))
normalize_end = _time_normalizer(str(TIME_END.default))
normalize_attenuation = _slider_normalizer(ATTENUATION)
normalize_n_fft = _slider_normalizer(N_FFT)


def normalize_band(value: object) -> str:
    """Return *value* as a canonical ``LOW-HIGH`` band, or the default.

    Args:
        value: Saved band text or an unusable object.

    Returns:
        Canonical band text, or the shared default when *value* is malformed.
    """
    if isinstance(value, str) and value.strip():
        try:
            low_hz, high_hz = parse_band(value.strip())
        except ValueError:
            return str(BAND.default)
        return f"{low_hz:g}-{high_hz:g}"
    return str(BAND.default)


#: Slider specification -> its normalizer, for the launcher and config.
SLIDER_NORMALIZERS = {
    ATTENUATION.key: normalize_attenuation,
    N_FFT.key: normalize_n_fft,
}
