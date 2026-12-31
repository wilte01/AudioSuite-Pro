"""core/parameters.py — Audio Joiner's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
The standalone Setup tab, the Master Driver card, the launcher parser and the
``audiosuite join`` command build every parameter from this definition, so its
label, control, default, bounds, step and saved key cannot drift apart.  The
window, the card and the command line share one saved value for each of the
five settings, and both Browse buttons open the same save dialog.
"""

from __future__ import annotations

from audio_suite_shared.parameter_spec import ParameterSpec, slider_normalizer
from audio_suite_shared.parameter_spec import (
    canonical_slider_text as canonical_slider_text,
)
from audio_suite_shared.parameter_spec import (
    slider_value_error as slider_value_error,
)

from .models import DEFAULT_CROSSFADE_MS, DEFAULT_GAP_MS

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
ORDER_KEY = "audio_joiner_order"
OUTPUT_KEY = "audio_joiner_output"
GAP_KEY = "audio_joiner_gap_ms"
CROSSFADE_KEY = "audio_joiner_crossfade_ms"
COPY_KEY = "audio_joiner_copy"

#: Output Browse dialog settings, shared by the window and the card.
OUTPUT_DIALOG_TITLE = "Select Joined Output File"
OUTPUT_DIALOG_EXTENSION = ".wav"
OUTPUT_DIALOG_FILETYPES: list[tuple[str, str]] = [
    ("WAV files", "*.wav"),
    ("All files", "*.*"),
]

ORDER = ParameterSpec(
    key="order",
    label="Segments:",
    kind="ordered_list",
    default="",
    saved_key=ORDER_KEY,
)

OUTPUT = ParameterSpec(
    key="output",
    label="Output file (optional):",
    kind="folder",
    default="",
    saved_key=OUTPUT_KEY,
)

GAP = ParameterSpec(
    key="gap_ms",
    label="Gap (ms):",
    kind="slider",
    default=DEFAULT_GAP_MS,
    minimum=0,
    maximum=10000,
    step=100,
    saved_key=GAP_KEY,
)

CROSSFADE = ParameterSpec(
    key="crossfade_ms",
    label="Crossfade (ms):",
    kind="slider",
    default=DEFAULT_CROSSFADE_MS,
    minimum=0,
    maximum=10000,
    step=100,
    saved_key=CROSSFADE_KEY,
)

COPY = ParameterSpec(
    key="copy",
    label="Stream-copy when every segment already matches the first file",
    kind="switch",
    default=True,
    saved_key=COPY_KEY,
)

#: The five parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    ORDER,
    OUTPUT,
    GAP,
    CROSSFADE,
    COPY,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "order": "audio_joiner_order",
    "output": "audio_joiner_output",
    "gap_ms": "audio_joiner_gap_ms",
    "crossfade_ms": "audio_joiner_crossfade_ms",
    "copy": "audio_joiner_copy",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "order": "order",
    "output": "output_path",
    "gap_ms": "gap_ms",
    "crossfade_ms": "crossfade_ms",
    "copy": "copy_compatible",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_order(value: object) -> str:
    """Return a saved segment order as trimmed text.

    Args:
        value: Saved or entered order in any form.

    Returns:
        The trimmed string, or ``""`` when *value* is not text.
    """
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_output(value: object) -> str:
    """Return a saved output path as trimmed text.

    Args:
        value: Saved or entered output path in any form.

    Returns:
        The trimmed string, or ``""`` when *value* is not text.
    """
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_copy(value: object) -> bool:
    """Return *value* as the saved stream-copy switch.

    Args:
        value: Saved switch value.

    Returns:
        The boolean when *value* is a real boolean, otherwise the shared
        default.
    """
    if isinstance(value, bool):
        return value
    return bool(COPY.default)


normalize_gap_ms = slider_normalizer(GAP)
normalize_crossfade_ms = slider_normalizer(CROSSFADE)

#: Slider specification -> its normalizer, for the launcher and config.
SLIDER_NORMALIZERS = {
    GAP.key: normalize_gap_ms,
    CROSSFADE.key: normalize_crossfade_ms,
}
