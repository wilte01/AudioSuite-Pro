"""core/parameters.py — Stem Separator's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
The standalone Setup tab, the Master Driver card, the launcher parser and the
``audiosuite stems`` command build every parameter from this definition, so its
label, control, default, choices and saved key cannot drift apart.  The window,
the card and the command line share one saved value for each of the fifteen
settings, and both surfaces show the same six-stem required caption and
three-column stem grid.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.gpu_utils import DEVICE_CHOICES
from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .models import (
    BIT_DEPTH_CHOICES,
    DEFAULT_BIT_DEPTH,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_SAMPLE_RATE,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
)

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
RECURSIVE_KEY = "stem_recursive"
OUTPUT_KEY = "stem_separator_output_dir"
FORMAT_KEY = "stem_separator_format"
BIT_DEPTH_KEY = "stem_separator_bit_depth"
SAMPLE_RATE_KEY = "stem_separator_sample_rate"
MODEL_KEY = "stem_separator_model"
DEVICE_KEY = "stem_separator_device"
TWO_STEM_KEY = "stem_separator_two_stem"
MIX_KEY = "stem_separator_mix"

#: Output Browse dialog title, shared by the window and the card.
OUTPUT_DIALOG_TITLE = "Select Stem Output Directory"

#: Group headings shared by the standalone Setup tab and the card.
GROUP_OUTPUT = "Output"
GROUP_MODEL = "Model and device"
GROUP_STEMS = "Stems"
GROUP_TITLES: tuple[str, ...] = (GROUP_OUTPUT, GROUP_MODEL, GROUP_STEMS)


def _join_stem_names(names: tuple[str, ...]) -> str:
    """Return *names* as a comma-separated list with a final ``and``."""
    return f"{', '.join(names[:-1])} and {names[-1]}"


#: The six-stem list as the required caption prints it.
SIX_STEM_LIST = _join_stem_names(SIX_STEM_NAMES)

_REQUIRED_PREFIX = "Required \u2014 each track gets its own subfolder here: "
_REQUIRED_SUFFIX = ". At least one stem must be ticked."
#: Required-field caption shown while no output folder or selectable stem is set.
REQUIRED_HINT = f"{_REQUIRED_PREFIX}{SIX_STEM_LIST}{_REQUIRED_SUFFIX}"

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

OUTPUT = ParameterSpec(
    key="output_dir",
    label="Stem output folder:",
    kind="folder",
    default="",
    required_hint=REQUIRED_HINT,
    saved_key=OUTPUT_KEY,
)

FORMAT = ParameterSpec(
    key="format",
    label="Format:",
    kind="choice",
    default=DEFAULT_FORMAT,
    choices=tuple(Choice(label=name, stored=name) for name in OUTPUT_FORMATS),
    saved_key=FORMAT_KEY,
)

BIT_DEPTH = ParameterSpec(
    key="bit_depth",
    label="Bit depth:",
    kind="choice",
    default=DEFAULT_BIT_DEPTH,
    choices=tuple(Choice(label=name, stored=name) for name in BIT_DEPTH_CHOICES),
    saved_key=BIT_DEPTH_KEY,
)

SAMPLE_RATE = ParameterSpec(
    key="sample_rate",
    label="Sample rate:",
    kind="choice",
    default=DEFAULT_SAMPLE_RATE,
    choices=tuple(Choice(label=name, stored=name) for name in SAMPLE_RATE_CHOICES),
    saved_key=SAMPLE_RATE_KEY,
)

MODEL = ParameterSpec(
    key="model",
    label="Demucs model:",
    kind="choice",
    default=DEFAULT_MODEL,
    choices=tuple(Choice(label=name, stored=name) for name in MODEL_CHOICES),
    saved_key=MODEL_KEY,
)

DEVICE = ParameterSpec(
    key="device",
    label="Device:",
    kind="choice",
    default="auto",
    choices=tuple(Choice(label=name, stored=name) for name in DEVICE_CHOICES),
    saved_key=DEVICE_KEY,
)

TWO_STEM = ParameterSpec(
    key="two_stem",
    label="Two stems: vocals and instrumental",
    kind="switch",
    default=False,
    saved_key=TWO_STEM_KEY,
)

VOCALS = ParameterSpec(
    key="vocals",
    label="Vocals",
    kind="switch",
    default=True,
    saved_key="stem_separator_vocals",
)

DRUMS = ParameterSpec(
    key="drums",
    label="Drums",
    kind="switch",
    default=True,
    saved_key="stem_separator_drums",
)

BASS = ParameterSpec(
    key="bass",
    label="Bass",
    kind="switch",
    default=True,
    saved_key="stem_separator_bass",
)

OTHER = ParameterSpec(
    key="other",
    label="Other",
    kind="switch",
    default=True,
    saved_key="stem_separator_other",
)

GUITAR = ParameterSpec(
    key="guitar",
    label="Guitar",
    kind="switch",
    default=True,
    saved_key="stem_separator_guitar",
)

PIANO = ParameterSpec(
    key="piano",
    label="Piano",
    kind="switch",
    default=True,
    saved_key="stem_separator_piano",
)

MIX = ParameterSpec(
    key="mix",
    label="Also write the mix",
    kind="switch",
    default=False,
    saved_key=MIX_KEY,
)

#: Stem name -> its switch specification.
STEM_SPECS: dict[str, ParameterSpec] = {
    "vocals": VOCALS,
    "drums": DRUMS,
    "bass": BASS,
    "other": OTHER,
    "guitar": GUITAR,
    "piano": PIANO,
}

#: The fifteen parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    OUTPUT,
    FORMAT,
    BIT_DEPTH,
    SAMPLE_RATE,
    MODEL,
    DEVICE,
    TWO_STEM,
    VOCALS,
    DRUMS,
    BASS,
    OTHER,
    GUITAR,
    PIANO,
    MIX,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "stem_recursive",
    "output_dir": "stem_separator_output_dir",
    "format": "stem_separator_format",
    "bit_depth": "stem_separator_bit_depth",
    "sample_rate": "stem_separator_sample_rate",
    "model": "stem_separator_model",
    "device": "stem_separator_device",
    "two_stem": "stem_separator_two_stem",
    "vocals": "stem_separator_vocals",
    "drums": "stem_separator_drums",
    "bass": "stem_separator_bass",
    "other": "stem_separator_other",
    "guitar": "stem_separator_guitar",
    "piano": "stem_separator_piano",
    "mix": "stem_separator_mix",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "output_dir": "output_dir",
    "format": "output_format",
    "bit_depth": "bit_depth",
    "sample_rate": "sample_rate",
    "model": "model",
    "device": "device",
    "two_stem": "two_stem",
    "vocals": "vocals_var",
    "drums": "drums_var",
    "bass": "bass_var",
    "other": "other_var",
    "guitar": "guitar_var",
    "piano": "piano_var",
    "mix": "write_mix",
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
    """Return a saved output folder as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def _normalize_choice(value: object, spec: ParameterSpec) -> str:
    """Return a saved choice as a stored id, or the spec default."""
    if isinstance(value, str):
        stored = spec.to_stored(value.strip())
        if stored is not None:
            return stored
    return str(spec.default)


def normalize_format(value: object) -> str:
    """Return a saved output format, falling back to the spec default."""
    return _normalize_choice(value, FORMAT)


def normalize_bit_depth(value: object) -> str:
    """Return a saved bit depth, falling back to the spec default."""
    return _normalize_choice(value, BIT_DEPTH)


def normalize_sample_rate(value: object) -> str:
    """Return a saved sample rate, falling back to the spec default."""
    return _normalize_choice(value, SAMPLE_RATE)


def normalize_model(value: object) -> str:
    """Return a saved Demucs model, falling back to the spec default."""
    return _normalize_choice(value, MODEL)


def normalize_device(value: object) -> str:
    """Return a saved device, falling back to the spec default."""
    return _normalize_choice(value, DEVICE)


def normalize_recursive(value: object) -> bool:
    """Return a saved scan-scope switch, or its spec default."""
    if isinstance(value, bool):
        return value
    return bool(RECURSIVE.default)


def normalize_two_stem(value: object) -> bool:
    """Return a saved two-stem switch, or its spec default."""
    if isinstance(value, bool):
        return value
    return bool(TWO_STEM.default)


def normalize_mix(value: object) -> bool:
    """Return a saved mix switch, or its spec default."""
    if isinstance(value, bool):
        return value
    return bool(MIX.default)


def normalize_stem(stem: str, value: object) -> bool:
    """Return one saved stem switch, or its spec default.

    Args:
        stem: One of :data:`~stem_separator.core.models.SIX_STEM_NAMES`.
        value: Saved switch value.

    Returns:
        The boolean when *value* is a real boolean, otherwise the stem's
        default.
    """
    if isinstance(value, bool):
        return value
    return bool(STEM_SPECS[stem].default)
