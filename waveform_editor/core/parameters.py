"""core/parameters.py — Waveform Editor's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-6).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite waveform`` command build every parameter from this definition, so
its label, control, default, choices and saved key cannot drift apart.  The
window and the card share one saved value for each of the four settings, and
the card states that the interactive editing controls live in the window.
"""

from __future__ import annotations

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .edit_script import EditError, parse_edit_text

#: Output format choices: keep the source format, or force WAV or FLAC.
FORMAT_CHOICES: tuple[str, ...] = ("auto", "wav", "flac")

#: Default output format choice.
DEFAULT_FORMAT = "auto"

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
EDIT_SCRIPT_KEY = "waveform_edits"
IN_PLACE_KEY = "waveform_in_place"
OUTPUT_FOLDER_KEY = "waveform_output_dir"
OUTPUT_FORMAT_KEY = "waveform_format"

#: Output Browse dialog title, shared by the window and the card.
OUTPUT_DIALOG_TITLE = "Select Waveform Output Folder"

#: Group heading the standalone window gives its batch output controls.
GROUP_OUTPUT = "Output"

#: Card note declaring the interactive editor controls window-only.
INTERACTIVE_NOTE = (
    "Note: the edit actions, selection, fade curve, gain, peak target, "
    "playback and Save actions are in the Waveform Editor window."
)

EDIT_SCRIPT = ParameterSpec(
    key="edits",
    label="Edit script:",
    kind="text",
    default="",
    saved_key=EDIT_SCRIPT_KEY,
)

IN_PLACE = ParameterSpec(
    key="in_place",
    label="Rewrite source files in place",
    kind="switch",
    default=False,
    saved_key=IN_PLACE_KEY,
)

OUTPUT_FOLDER = ParameterSpec(
    key="output_dir",
    label="Output folder (optional):",
    kind="folder",
    default="",
    saved_key=OUTPUT_FOLDER_KEY,
)

OUTPUT_FORMAT = ParameterSpec(
    key="format",
    label="Output format:",
    kind="choice",
    default=DEFAULT_FORMAT,
    choices=tuple(Choice(label=name, stored=name) for name in FORMAT_CHOICES),
    saved_key=OUTPUT_FORMAT_KEY,
)

#: The four parameters in the order the card and the window share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    EDIT_SCRIPT,
    IN_PLACE,
    OUTPUT_FOLDER,
    OUTPUT_FORMAT,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "edits": "waveform_edits",
    "in_place": "waveform_in_place",
    "output_dir": "waveform_output_dir",
    "format": "waveform_format",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "edits": "script_var",
    "in_place": "in_place_var",
    "output_dir": "output_dir_var",
    "format": "output_format_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def normalize_edits(value: object) -> str:
    """Return a saved edit script as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_in_place(value: object) -> bool:
    """Return a saved in-place switch, or its spec default."""
    if isinstance(value, bool):
        return value
    return bool(IN_PLACE.default)


def normalize_output_dir(value: object) -> str:
    """Return a saved output folder as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_format(value: object) -> str:
    """Return a saved output format, falling back to the spec default."""
    if isinstance(value, str):
        stored = OUTPUT_FORMAT.to_stored(value.strip())
        if stored is not None:
            return stored
    return str(OUTPUT_FORMAT.default)


def _rules_error(output_dir: str, fmt: str, in_place: bool) -> str:
    """Return why the output options conflict, or ``""``."""
    format_value = (fmt or "").strip().lower()
    if format_value not in FORMAT_CHOICES:
        return f"Format must be one of {', '.join(FORMAT_CHOICES)}, not {fmt!r}."
    if in_place and str(output_dir).strip():
        return "In-place rewriting cannot be combined with an output folder."
    if in_place and format_value != DEFAULT_FORMAT:
        return (
            "In-place rewriting keeps the source format; set Format to auto "
            "or untick In-place."
        )
    return ""


def options_error(
    edits: str,
    output_dir: str = "",
    fmt: str = DEFAULT_FORMAT,
    in_place: bool = False,
    *,
    require_edits: bool = True,
) -> str:
    """Return why a batch's edits and options are invalid, or ``""``.

    The card, the argument builder, the launcher parser and the file
    processor all call this one function, so a batch cannot be blocked in one
    place and allowed in another.  A window launch allows a blank edit
    script, so it passes ``require_edits=False``; a non-blank script is
    still checked in that case.

    Args:
        edits: Comma-separated edit script.
        output_dir: Output folder for copies; empty writes beside the source.
        fmt: Output format choice.
        in_place: Whether the run rewrites sources in place.
        require_edits: Whether a blank edit script is an error.

    Returns:
        The user-facing reason, or ``""`` when the options are usable.
    """
    if require_edits or (edits or "").strip():
        try:
            parse_edit_text(edits)
        except EditError as exc:
            return str(exc)
    return _rules_error(output_dir, fmt, in_place)
