"""cli_args.py — launcher argument parsing for the Audio Joiner.

Master Driver handshake layout::

    argv[1]                   - folder holding the segments (join order source)
    --order a,b,c             - segment names inside that folder, in join order
    --output <path>           - file the join is written to
    --gap-ms <ms>             - silence inserted at every boundary
    --crossfade-ms <ms>       - equal-power overlap at every boundary
    named flags:              --live|--dry, --start|--no-start, --end|--no-end,
                              --copy|--no-copy,
    display-only:             --clear-logs|--no-clear-logs,
                              --parallel-run|--no-parallel-run

Changed in 2.5.0: new module (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E5).
Changed in 4.1.0: each tool option records whether the argv gave it, bounds and
steps come from the shared parameter definition and are checked through
``slider_value_error``, the last ``--copy`` or ``--no-copy`` wins, and the mode
flag records whether it was given (W4-4).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    apply_str_options,
    mode_flag_given,
    parse_driver_handshake,
    print_tool_usage_error,
    scan_value_options,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.parameter_spec import ParameterSpec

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
        "--copy",
        "--no-copy",
    }
)

#: Named options that consume the token following them.
_VALUE_OPTIONS: dict[str, str] = {
    "--order": "order",
    "--output": "output",
    "--gap-ms": "gap_ms",
    "--crossfade-ms": "crossfade_ms",
}


@dataclass
class AudioJoinerArgs(BaseCLIArgs):
    """Parsed Audio Joiner launcher arguments."""

    order: str = ""
    output: str = ""
    gap_ms: str = ""
    crossfade_ms: str = ""
    copy: bool = True
    clear_logs: bool = False
    parallel_run: bool = False
    order_given: bool = field(default=False, repr=False, compare=False)
    output_given: bool = field(default=False, repr=False, compare=False)
    gap_ms_given: bool = field(default=False, repr=False, compare=False)
    crossfade_ms_given: bool = field(default=False, repr=False, compare=False)
    copy_given: bool = field(default=False, repr=False, compare=False)
    live_mode_given: bool = field(default=False, repr=False, compare=False)


def _copy_choice(tail: list[str]) -> tuple[bool, bool]:
    """Return the last copy switch and whether either copy flag was given.

    Value options are skipped with the same rule the shared option scanner
    uses, so a value that spells ``--no-copy`` is not read as a switch.

    Args:
        tail: The argv without the program name.

    Returns:
        ``(copy, given)`` where *copy* is the last spelling's value.
    """
    copy = True
    given = False
    index = 0
    while index < len(tail):
        token = tail[index]
        if token in _VALUE_OPTIONS:
            following = tail[index + 1] if index + 1 < len(tail) else None
            if following is not None and following not in _VALUE_OPTIONS:
                index += 2
            else:
                index += 1
            continue
        if token == "--copy":
            copy = True
            given = True
        elif token == "--no-copy":
            copy = False
            given = True
        index += 1
    return copy, given


def _boundary_is_set(value: str) -> bool:
    """Return whether a canonical boundary value is nonzero."""
    if not value:
        return False
    try:
        return float(value) != 0.0
    except ValueError:
        return True


def _read_boundary(flag: str, spec: ParameterSpec, raw: str) -> str:
    """Validate and canonicalize one given boundary option.

    Args:
        flag: The option's spelling, for the message.
        spec: Shared slider description for the option.
        raw: The value as parsed from the launcher.

    Returns:
        The canonical text, with an empty value becoming the default.

    Raises:
        SystemExit: With code 1 when the value is outside the slider.
    """
    if raw.strip():
        error = parameters.slider_value_error(spec, raw)
        if error:
            print_tool_usage_error("Audio Joiner", f"{flag}: {error}")
            raise SystemExit(1)
    normalizer = parameters.SLIDER_NORMALIZERS[spec.key]
    return normalizer(raw)


def parse(argv: list[str] | None = None) -> AudioJoinerArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        An :class:`AudioJoinerArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path is invalid, a boundary is
            outside its shared slider, or both a gap and a crossfade are asked
            for.
    """
    if argv is None:
        argv = sys.argv
    args = AudioJoinerArgs()
    if len(argv) < 2:
        return args
    args.apply_handshake(parse_driver_handshake(argv, _VALUE_OPTIONS))
    args.live_mode_given = mode_flag_given(argv, _VALUE_OPTIONS)
    tail = argv[1:]
    values, _ = scan_value_options(tail, _VALUE_OPTIONS)
    apply_str_options(args, values, _VALUE_OPTIONS)
    args.order_given = values.get("--order") is not None
    args.output_given = values.get("--output") is not None
    args.gap_ms_given = values.get("--gap-ms") is not None
    args.crossfade_ms_given = values.get("--crossfade-ms") is not None
    args.copy, args.copy_given = _copy_choice(tail)
    if args.gap_ms_given:
        args.gap_ms = _read_boundary("--gap-ms", parameters.GAP, args.gap_ms)
    if args.crossfade_ms_given:
        args.crossfade_ms = _read_boundary(
            "--crossfade-ms", parameters.CROSSFADE, args.crossfade_ms
        )
    # The driver always sends both options, with ``0`` for "unset", so the
    # mutual exclusion is decided on the numbers, never on the raw strings.
    if _boundary_is_set(args.gap_ms) and _boundary_is_set(args.crossfade_ms):
        print_tool_usage_error(
            "Audio Joiner",
            "Set a gap or a crossfade, not both: they describe the same boundary",
        )
        raise SystemExit(1)
    errors = validate_folder_path(args.folder_path)
    if errors:
        for error in errors:
            print_tool_usage_error("Audio Joiner", error)
        raise SystemExit(1)
    return args
