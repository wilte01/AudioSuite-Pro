"""cli_args.py — launcher argument parsing for the Pitch / Time tool.

Master Driver handshake layout::

    argv[1]                   - folder holding the files
    --rate <factor>           - tempo mode
    --semitones <number>      - pitch mode
    named flags:              --live|--dry, --start|--no-start, --end|--no-end,
    display-only:             --clear-logs|--no-clear-logs,
                              --parallel-run|--no-parallel-run

Changed in 2.7.0: new module (PLAN_2026-11-03_2.7.0_feature_wave_3.md F-S4).
Changed in 4.1.0: W4-12 moves the defaults and flag names to
``pitch_time.core.parameters``, records which options the launcher supplied,
and validates through the shared slider checks.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    apply_str_options,
    parse_driver_handshake,
    print_tool_usage_error,
    scan_value_options,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.parameter_spec import ParameterSpec, slider_value_error

from ..core import parameters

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
    }
)

#: Parameter spec, dataclass attribute and flag for the two value settings.
_VALUE_SPECS: tuple[tuple[ParameterSpec, str, str], ...] = (
    (
        parameters.RATE,
        parameters.LAUNCHER_FIELDS[parameters.RATE.key],
        parameters.RATE_FLAG,
    ),
    (
        parameters.SEMITONES,
        parameters.LAUNCHER_FIELDS[parameters.SEMITONES.key],
        parameters.SEMITONES_FLAG,
    ),
)

#: Named options that consume the token following them.
_VALUE_OPTIONS: dict[str, str] = {flag: attr for _spec, attr, flag in _VALUE_SPECS}


@dataclass
class PitchTimeArgs(BaseCLIArgs):
    """Parsed Pitch / Time launcher arguments."""

    rate: str = parameters.DEFAULT_RATE_TEXT
    rate_given: bool = False
    semitones: str = parameters.DEFAULT_SEMITONES_TEXT
    semitones_given: bool = False
    run_mode_given: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def parse(argv: list[str] | None = None) -> PitchTimeArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`PitchTimeArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path is invalid or a value is
            outside the shared slider bounds or step.
    """
    if argv is None:
        argv = sys.argv
    args = PitchTimeArgs()
    if len(argv) < 2:
        return args
    handshake = parse_driver_handshake(argv, _VALUE_OPTIONS)
    args.apply_handshake(handshake)
    args.run_mode_given = handshake.mode in ("live", "dry")
    tail = argv[1:]
    values, _ = scan_value_options(tail, _VALUE_OPTIONS)
    apply_str_options(args, values, _VALUE_OPTIONS)
    errors = list(validate_folder_path(args.folder_path))
    for spec, attr, flag in _VALUE_SPECS:
        if values.get(flag) is None:
            continue
        setattr(args, f"{spec.key}_given", True)
        raw = getattr(args, attr)
        error = slider_value_error(spec, raw)
        if error:
            errors.append(f"{flag}: {error}")
            continue
        setattr(args, attr, parameters.normalize_value(spec.key, raw))
    if errors:
        for error in errors:
            print_tool_usage_error("Pitch / Time", error)
        raise SystemExit(1)
    return args
