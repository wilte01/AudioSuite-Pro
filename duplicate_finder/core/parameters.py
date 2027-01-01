"""core/parameters.py — Duplicate Finder's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-8).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite duplicates`` command build every parameter from this definition,
so its label, control, default, choices and saved key cannot drift apart.  The
window and the card share one saved value for each of the four settings, and
the validation rules call :func:`option_errors` for both surfaces.
"""

from __future__ import annotations

from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    slider_normalizer,
    slider_value_error,
)

from .disposition import (
    DEFAULT_DISPOSITION,
    DISPOSITIONS,
    normalize,
)
from .disposition import (
    LABELS as LABELS,
)
from .models import (
    DEFAULT_EXACT_MODE,
    DEFAULT_THRESHOLD,
    EXACT_MODES,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
)

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
EXACT_MODE_KEY = "duplicate_exact_mode"
THRESHOLD_KEY = "duplicate_threshold"
DISPOSITION_KEY = "duplicate_disposition"
QUARANTINE_DIR_KEY = "duplicate_quarantine_dir"

#: Quarantine folder Browse dialog title, shared by the window and the card.
QUARANTINE_DIALOG_TITLE = "Select Quarantine Folder"

#: Shared caption under the quarantine folder row.
QUARANTINE_HINT = (
    "Leave blank to use a duplicate_quarantine folder inside the scanned folder."
)

EXACT_MODE = ParameterSpec(
    key="exact_mode",
    label="Exact matching:",
    kind="choice",
    default=DEFAULT_EXACT_MODE,
    choices=tuple(Choice(label=name, stored=name) for name in EXACT_MODES),
    saved_key=EXACT_MODE_KEY,
)

THRESHOLD = ParameterSpec(
    key="threshold",
    label="Similarity threshold:",
    kind="slider",
    default=DEFAULT_THRESHOLD,
    minimum=THRESHOLD_MIN,
    maximum=THRESHOLD_MAX,
    step=0.01,
    saved_key=THRESHOLD_KEY,
)

DISPOSITION = ParameterSpec(
    key="disposition",
    label="On duplicate:",
    kind="choice",
    default=DEFAULT_DISPOSITION,
    choices=tuple(Choice(label=name, stored=name) for name in DISPOSITIONS),
    saved_key=DISPOSITION_KEY,
)

QUARANTINE_DIR = ParameterSpec(
    key="quarantine_dir",
    label="Quarantine folder:",
    kind="folder",
    default="",
    saved_key=QUARANTINE_DIR_KEY,
)

#: The four parameters in the order the window and the card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    EXACT_MODE,
    THRESHOLD,
    DISPOSITION,
    QUARANTINE_DIR,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "exact_mode": "duplicate_exact_mode",
    "threshold": "duplicate_threshold",
    "disposition": "duplicate_disposition",
    "quarantine_dir": "duplicate_quarantine_dir",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "exact_mode": "exact_mode",
    "threshold": "threshold",
    "disposition": "disposition",
    "quarantine_dir": "quarantine_dir",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_exact_mode(value: object) -> str:
    """Return a saved exact-matching mode, falling back to the spec default."""
    if isinstance(value, str):
        token = value.strip().lower()
        stored = EXACT_MODE.to_stored(token)
        if stored is not None:
            return stored
    return str(EXACT_MODE.default)


normalize_threshold = slider_normalizer(THRESHOLD)


def normalize_disposition(value: object) -> str:
    """Return a saved disposition, falling back to the spec default."""
    if isinstance(value, str):
        try:
            return normalize(value)
        except ValueError:
            return str(DISPOSITION.default)
    return str(DISPOSITION.default)


def normalize_quarantine_dir(value: object) -> str:
    """Return a saved quarantine folder as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def option_errors(
    threshold: float | str | object,
    disposition: object,
    exact_mode: object,
) -> list[str]:
    """Return every invalid option as a user-facing message, in spec order.

    Args:
        threshold: Similarity threshold value to validate.
        disposition: Duplicate disposition value to validate.
        exact_mode: Exact-matching mode to validate.

    Returns:
        Empty when all three values are usable; otherwise one message per
        invalid value in parameter order.
    """
    errors: list[str] = []
    threshold_problem = slider_value_error(THRESHOLD, threshold)
    if threshold_problem:
        errors.append(threshold_problem)
    if disposition not in DISPOSITIONS:
        errors.append(
            "On duplicate must be one of "
            f"{', '.join(DISPOSITIONS)}, not {disposition!r}."
        )
    if exact_mode not in EXACT_MODES:
        errors.append(
            "Exact matching must be one of "
            f"{', '.join(EXACT_MODES)}, not {exact_mode!r}."
        )
    return errors


def options_error(
    threshold: float | str | object,
    disposition: object,
    exact_mode: object,
) -> str:
    """Return the first invalid option message, or ``""`` when all pass."""
    errors = option_errors(threshold, disposition, exact_mode)
    return errors[0] if errors else ""
