"""
cli_args.py
CLI argument parser for ReplayGain Analyzer with validation.

Master Driver handshake layout (unique: argv[2] carries target LUFS):
    argv[1]  - folder path
    argv[2]  - target LUFS (float, e.g. -16.0)
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end'   | '--no-end'
    any argv position  - '--clear-logs' | '--no-clear-logs'   (display only)
    any argv position  - '--parallel-run' | '--no-parallel-run' (display only)

    Standalone-only flag (never sent by the driver):
    any argv position  - '--apply-gain' | '--no-apply-gain'

Changed in 3.2.0: parses '--recursive' | '--no-recursive' anywhere in argv into
``ReplayGainArgs.recursive``, the Master Driver's *Include subfolders* choice
(REC-2).  The last occurrence wins, like the gain flag.

Changed in 3.8.0: parses '--tag-mode auto|replaygain|r128' (and the
'--tag-mode=VALUE' spelling) anywhere in argv into
``ReplayGainArgs.tag_mode``, the opus/ReplayGain tag-write choice (plan
WP-11).  The last occurrence wins.

Changed in 4.1.0: the dataclass defaults and tag-mode validation come from
``core.parameters`` and the parser records ``target_lufs_given``,
``recursive_given``, ``apply_lossless_gain_given`` and ``tag_mode_given`` so
the window applies explicit flags for one run only (W3-2).  The display-only
Clear Logs and Parallel flags are read wherever they appear, because the driver
appends them after the tool's own options.
"""

import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import (
    BaseCLIArgs,
    validate_folder_path,
    validate_target_lufs,
)
from audio_suite_shared.cli_helpers import (
    apply_handshake_segment,
    print_tool_usage_error,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

from ..core import parameters


@dataclass
class ReplayGainArgs(BaseCLIArgs):
    """CLI arguments specific to the ReplayGain Analyzer tool."""

    target_lufs: float = float(parameters.TARGET_LUFS.default)
    recursive: bool = bool(parameters.RECURSIVE.default)
    clear_logs: bool = False
    parallel_run: bool = False
    apply_lossless_gain: bool = bool(parameters.APPLY_GAIN.default)
    tag_mode: str = str(parameters.TAG_MODE.default)
    target_lufs_given: bool = False
    recursive_given: bool = False
    apply_lossless_gain_given: bool = False
    tag_mode_given: bool = False


def validate_args(args: ReplayGainArgs) -> list[str]:
    """
    Validate CLI arguments and return a list of error messages.

    Args:
        args: Parsed ReplayGainArgs dataclass instance.

    Returns:
        List of validation error strings; empty list if all valid.
    """
    errors: list[str] = []
    errors.extend(validate_folder_path(args.folder_path))
    errors.extend(validate_target_lufs(args.target_lufs))
    valid_modes = parameters.TAG_MODE.stored_values()
    if args.tag_mode not in valid_modes:
        expected = ", ".join(valid_modes[:-1])
        expected = f"{expected} or {valid_modes[-1]}" if expected else valid_modes[0]
        errors.append(f"Tag mode must be {expected}; got '{args.tag_mode}'.")
    return errors


def parse(argv: list[str] | None = None) -> ReplayGainArgs:
    """
    Parse command-line arguments into a ReplayGainArgs dataclass.

    Args:
        argv: Argument vector (defaults to sys.argv when None).

    Returns:
        Populated ReplayGainArgs instance.

    Raises:
        SystemExit: If validation errors are found (exit code 1).
    """
    if argv is None:
        argv = sys.argv

    args = ReplayGainArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]

    if len(argv) > 2:
        try:
            args.target_lufs = float(argv[2])
            args.target_lufs_given = True
        except ValueError:
            pass

    read_positional_handshake(argv, args, mode_idx=3, start_idx=4, end_idx=5)
    apply_handshake_segment(
        argv,
        args,
        accepted=frozenset(
            {
                "--clear-logs",
                "--no-clear-logs",
                "--parallel-run",
                "--no-parallel-run",
            }
        ),
    )

    # Standalone-only flag: when the last occurrence of --apply-gain /
    # --no-apply-gain is --apply-gain, bake the track gain into MP3
    # files losslessly after tagging.
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--apply-gain":
            args.apply_lossless_gain = True
            args.apply_lossless_gain_given = True
        elif token == "--no-apply-gain":
            args.apply_lossless_gain = False
            args.apply_lossless_gain_given = True
        elif token == "--recursive":
            args.recursive = True
            args.recursive_given = True
        elif token == "--no-recursive":
            args.recursive = False
            args.recursive_given = True
        elif token == "--tag-mode":
            args.tag_mode_given = True
            if index + 1 < len(argv):
                args.tag_mode = argv[index + 1].strip().lower()
                index += 1
            else:
                args.tag_mode = ""
        elif token.startswith("--tag-mode="):
            args.tag_mode_given = True
            args.tag_mode = token.split("=", 1)[1].strip().lower()
        index += 1

    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("ReplayGain Analyzer", error)
        raise SystemExit(1)

    return args
