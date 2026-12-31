"""cli_args.py — launcher arguments and shared validation for Waveform Editor.

Master Driver handshake layout::

    argv[1]               - audio file or directory
    --edit <SPEC>         - one edit, repeatable, or comma-separated edits
    --output-dir <path>   - where output copies go (default: beside source)
    --format <auto|wav|flac>
    --in-place            - rewrite WAV/FLAC sources in place
    --no-in-place         - explicit negative, overriding a saved switch
    named flags:          --live|--dry, --start|--no-start, --end|--no-end,
    display-only:         --clear-logs|--no-clear-logs,
                          --parallel-run|--no-parallel-run

``BaseCLIArgs.folder_path`` carries the path.  The parser, the Master Driver
card and the argument builder all call :func:`options_error`, so a batch
refuses the same edits and option combinations the window refuses.

Changed in 3.6.0: new module — the Waveform Editor launcher grammar and shared
option validation (PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 4.1.0: defaults and choices come from the shared parameter definition,
each option records whether the launcher gave it, ``--no-in-place`` is an
explicit negative, and omitted options are validated against the saved
settings (PLAN_2026-12-26_parameter_consistency.md W4-6).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, CLIValidationError
from audio_suite_shared.cli_helpers import (
    parse_driver_handshake,
    scan_value_options,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from waveform_editor.core import parameters
from waveform_editor.core.edit_script import EditError, parse_edit_text
from waveform_editor.core.file_processor import (
    options_error as options_error,
)
from waveform_editor.utils import config as prefs

ACCEPTED_HANDSHAKE = frozenset(
    {
        "--live",
        "--dry",
        "--start",
        "--no-start",
        "--end",
        "--no-end",
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
        "--no-in-place",
    }
)

#: Named options that consume the token following them, with their coercion.
_VALUE_OPTIONS: tuple[tuple[str, str, type], ...] = (
    ("--output-dir", "output_dir", str),
    ("--format", "format", str),
)

#: The same options as bare flag names, for the shared scanner.  ``--edit`` is
#: repeatable, so it joins the scanner's value set but is collected separately.
_VALUE_FLAGS: tuple[str, ...] = ("--edit",) + tuple(
    flag for flag, _attr, _caster in _VALUE_OPTIONS
)


@dataclass
class WaveformEditorArgs(BaseCLIArgs):
    """Parsed Waveform Editor launcher arguments."""

    edits: str = str(parameters.EDIT_SCRIPT.default)
    output_dir: str = str(parameters.OUTPUT_FOLDER.default)
    format: str = str(parameters.OUTPUT_FORMAT.default)
    in_place: bool = bool(parameters.IN_PLACE.default)
    edits_given: bool = False
    output_dir_given: bool = False
    format_given: bool = False
    in_place_given: bool = False
    dry_run: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def edit_error(text: str) -> str:
    """Return why an edit script is invalid, or ``""``.

    Args:
        text: One or more comma-separated edits.

    Returns:
        The user-facing reason, or an empty string when every edit parses.
    """
    try:
        parse_edit_text(text)
    except EditError as exc:
        return str(exc)
    return ""


def validate_args(args: WaveformEditorArgs, *, require_edits: bool = True) -> list[str]:
    """Return every problem with *args* as a human-readable message.

    Args:
        args: Parsed arguments.
        require_edits: Whether a blank edit script is an error.  The window
            launcher passes ``False`` so a path alone opens the file.

    Returns:
        Empty when the arguments are usable.
    """
    errors: list[str] = []
    if args.folder_path and not Path(args.folder_path).exists():
        errors.append(f"Path does not exist: {args.folder_path}")
    problem = options_error(
        args.edits,
        args.output_dir,
        args.format,
        args.in_place,
        require_edits=require_edits,
    )
    if problem:
        errors.append(problem)
    return errors


def _scan_switches(argv: Sequence[str]) -> tuple[list[str], bool, bool]:
    """Collect edits and the last in-place switch in one pass over *argv*.

    Returns:
        The ``--edit`` values in order, the last in-place value, and whether
        an in-place switch was given.
    """
    known = set(_VALUE_FLAGS)
    tail = list(argv[1:])
    edits: list[str] = []
    value = bool(parameters.IN_PLACE.default)
    given = False
    index = 0
    while index < len(tail):
        token = tail[index]
        if token == "--edit":
            if index + 1 >= len(tail) or tail[index + 1].startswith("--"):
                raise CLIValidationError("--edit requires a value.")
            edits.append(tail[index + 1])
            index += 2
            continue
        if token in known:
            following = tail[index + 1] if index + 1 < len(tail) else None
            if following is not None and following not in known:
                index += 2
            else:
                index += 1
            continue
        if token == "--in-place":
            value = True
            given = True
        elif token == "--no-in-place":
            value = False
            given = True
        index += 1
    return edits, value, given


def parse(
    argv: list[str] | None = None, *, require_edits: bool = True
) -> WaveformEditorArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.
        require_edits: Whether a blank edit script is an error.  The window
            launcher passes ``False`` so a path alone opens the file.

    Returns:
        A :class:`WaveformEditorArgs` instance.

    Raises:
        CLIValidationError: When a path, an edit or an option is invalid.
    """
    if argv is None:
        argv = sys.argv
    args = WaveformEditorArgs()
    if len(argv) < 2:
        return args
    handshake = parse_driver_handshake(argv, _VALUE_FLAGS)
    args.apply_handshake(handshake)
    values, _ = scan_value_options(argv[1:], _VALUE_FLAGS)
    for flag, attr, caster in _VALUE_OPTIONS:
        if flag not in values:
            continue
        raw = values[flag]
        if raw is None:
            raise CLIValidationError(f"{flag} requires a value.")
        try:
            setattr(args, attr, caster(raw))
        except ValueError as exc:
            raise CLIValidationError(
                f"{flag} expects a {caster.__name__}, got {raw!r}."
            ) from exc
        setattr(args, f"{attr}_given", True)
    edits, args.in_place, args.in_place_given = _scan_switches(argv)
    if edits:
        args.edits = ",".join(edits)
        args.edits_given = True
    args.dry_run = handshake.mode == "dry"
    errors: list[str] = []
    if require_edits:
        effective = WaveformEditorArgs(
            folder_path=args.folder_path,
            edits=args.edits if args.edits_given else prefs.load_edits(),
            output_dir=(
                args.output_dir if args.output_dir_given else prefs.load_output_dir()
            ),
            format=args.format if args.format_given else prefs.load_format(),
            in_place=args.in_place if args.in_place_given else prefs.load_in_place(),
        )
        errors = validate_args(effective, require_edits=True)
    else:
        # A window launch checks only the path and explicit flags.
        if args.folder_path and not Path(args.folder_path).exists():
            errors.append(f"Path does not exist: {args.folder_path}")
        problem = options_error(
            args.edits if args.edits_given else "",
            args.output_dir if args.output_dir_given else "",
            args.format if args.format_given else str(parameters.OUTPUT_FORMAT.default),
            args.in_place if args.in_place_given else bool(parameters.IN_PLACE.default),
            require_edits=False,
        )
        if problem:
            errors.append(problem)
    if errors:
        raise CLIValidationError("; ".join(errors))
    if args.format_given:
        args.format = parameters.normalize_format(args.format)
    return args


__all__ = [
    "ACCEPTED_HANDSHAKE",
    "WaveformEditorArgs",
    "edit_error",
    "options_error",
    "parse",
    "validate_args",
    "was_launched_from_driver",
]
