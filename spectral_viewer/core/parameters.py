"""core/parameters.py — Spectral Viewer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-7).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite spectrogram`` command build every parameter from this definition,
so its label, control, default, choices and saved key cannot drift apart.  The
window and the card share one saved value for each of the seven settings, and
the validation caption and launcher rule both call :func:`window_error`.
"""

from __future__ import annotations

import math

from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    slider_normalizer,
)

from .spectrogram import (
    CMAP_CHOICES,
    DEFAULT_CMAP,
    DEFAULT_DB_RANGE,
    DEFAULT_N_FFT,
    MAX_ANALYSIS_SECONDS,
)

#: Bounds the GUI and the launcher enforce so an out-of-range value cannot
#: reach the FFT (a 4-sample window is not a spectrogram).
MIN_N_FFT = 256
MAX_N_FFT = 16384
MIN_DB_RANGE = 10.0
MAX_DB_RANGE = 140.0

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
OUTPUT_DIR_KEY = "spectral_output_dir"
START_S_KEY = "spectral_start_s"
END_S_KEY = "spectral_end_s"
MAX_FREQ_KEY = "spectral_max_freq"
DB_RANGE_KEY = "spectral_db_range"
N_FFT_KEY = "spectral_n_fft"
CMAP_KEY = "spectral_cmap"

#: Export folder Browse dialog title, shared by the window and the card.
OUTPUT_DIALOG_TITLE = "Select Spectrogram Export Folder"

OUTPUT_DIR = ParameterSpec(
    key="output_dir",
    label="Export folder (optional):",
    kind="folder",
    default="",
    saved_key=OUTPUT_DIR_KEY,
)

START_S = ParameterSpec(
    key="start_s",
    label="Time (s):",
    kind="text",
    default="0",
    saved_key=START_S_KEY,
)

END_S = ParameterSpec(
    key="end_s",
    label="Time (s):",
    kind="text",
    default="0",
    saved_key=END_S_KEY,
)

MAX_FREQ = ParameterSpec(
    key="max_freq",
    label="Max frequency (Hz):",
    kind="text",
    default="0",
    saved_key=MAX_FREQ_KEY,
)

DB_RANGE = ParameterSpec(
    key="db_range",
    label="Colour range (dB):",
    kind="slider",
    default=DEFAULT_DB_RANGE,
    minimum=MIN_DB_RANGE,
    maximum=MAX_DB_RANGE,
    step=5,
    saved_key=DB_RANGE_KEY,
)

N_FFT = ParameterSpec(
    key="n_fft",
    label="FFT size (samples):",
    kind="slider",
    default=DEFAULT_N_FFT,
    minimum=float(MIN_N_FFT),
    maximum=float(MAX_N_FFT),
    step=256,
    saved_key=N_FFT_KEY,
)

CMAP = ParameterSpec(
    key="cmap",
    label="Colour map:",
    kind="choice",
    default=DEFAULT_CMAP,
    choices=tuple(Choice(label=name, stored=name) for name in CMAP_CHOICES),
    saved_key=CMAP_KEY,
)

#: The seven parameters in the order the window and the card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    OUTPUT_DIR,
    START_S,
    END_S,
    MAX_FREQ,
    DB_RANGE,
    N_FFT,
    CMAP,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "output_dir": "spectral_output_dir",
    "start_s": "spectral_start_s",
    "end_s": "spectral_end_s",
    "max_freq": "spectral_max_freq",
    "db_range": "spectral_db_range",
    "n_fft": "spectral_n_fft",
    "cmap": "spectral_cmap",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "output_dir": "output_dir_var",
    "start_s": "start_var",
    "end_s": "end_var",
    "max_freq": "max_freq_var",
    "db_range": "db_range_var",
    "n_fft": "n_fft_var",
    "cmap": "cmap_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_output_dir(value: object) -> str:
    """Return a saved export folder as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def _normalize_window_text(value: object) -> str:
    """Return finite-number text in canonical form, or ``"0"``."""
    if isinstance(value, bool) or value is None:
        return str(START_S.default)
    raw = value.strip() if isinstance(value, str) else str(value)
    if not raw:
        return str(START_S.default)
    try:
        number = float(raw)
    except ValueError:
        return str(START_S.default)
    if not math.isfinite(number):
        return str(START_S.default)
    return f"{number:g}"


normalize_start_s = _normalize_window_text
normalize_end_s = _normalize_window_text
normalize_max_freq = _normalize_window_text

normalize_db_range = slider_normalizer(DB_RANGE)
normalize_n_fft = slider_normalizer(N_FFT)


def normalize_cmap(value: object) -> str:
    """Return a saved colour map, falling back to the spec default."""
    if isinstance(value, str):
        stored = CMAP.to_stored(value.strip())
        if stored is not None:
            return stored
    return str(CMAP.default)


def window_error(
    start_s: float | str,
    end_s: float | str,
    max_freq: float | str,
) -> str:
    """Return why a typed time window or frequency is invalid, or ``""``.

    The viewer accepts a start and an end from 0 to the analysis cap, an end
    of 0 meaning "to the end", an end later than a non-zero start, and a
    non-negative frequency ceiling where 0 means Nyquist.  The card, the
    argument builder, the launcher parser, the command and the window all
    call this one function.

    Args:
        start_s: Typed window start in seconds.
        end_s: Typed window end in seconds (0 = to the end).
        max_freq: Typed frequency ceiling in Hz (0 = Nyquist).

    Returns:
        The user-facing reason, or ``""`` when all three are usable.
    """
    try:
        start = float(start_s)
        end = float(end_s)
        max_freq_value = float(max_freq)
    except (TypeError, ValueError):
        return "Start, end and max frequency must be numbers."
    if not all(math.isfinite(v) for v in (start, end, max_freq_value)):
        return "Start, end and max frequency must be finite numbers."
    if start < 0:
        return "Start must be 0 or greater."
    if end < 0:
        return "End must be 0 or greater."
    if start > MAX_ANALYSIS_SECONDS:
        return f"Start must be {MAX_ANALYSIS_SECONDS} seconds or less."
    if end > MAX_ANALYSIS_SECONDS:
        return f"End must be {MAX_ANALYSIS_SECONDS} seconds or less."
    if end > 0 and end <= start:
        return "End must be later than start."
    if max_freq_value < 0:
        return "Max frequency must be 0 or greater."
    return ""
