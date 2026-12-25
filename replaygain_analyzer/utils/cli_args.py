"""
cli_args.py
CLI argument parser for ReplayGain Analyzer with validation.

Master Driver handshake layout (unique: argv[2] carries target LUFS):
    argv[1]  - folder path
    argv[2]  - target LUFS (float, e.g. -16.0)
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end'   | '--no-end'
    argv[6]  - '--clear-logs' | '--no-clear-logs'   (display only)
    argv[7]  - '--parallel-run' | '--no-parallel-run' (display only)

    Standalone-only flag (never sent by the driver):
    any argv position  - '--apply-gain' | '--no-apply-gain'

Changed in 3.2.0: parses '--recursive' | '--no-recursive' anywhere in argv into
``ReplayGainArgs.recursive``, the Master Driver's *Include subfolders* choice
(REC-2).  The last occurrence wins, like the gain flag.

Changed in 3.8.0: parses '--tag-mode auto|replaygain|r128' (and the
'--tag-mode=VALUE' spelling) anywhere in argv into
``ReplayGainArgs.tag_mode``, the opus/ReplayGain tag-write choice (plan
WP-11).  The last occurrence wins.
"""

import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import (
    BaseCLIArgs,
    validate_folder_path,
    validate_target_lufs,
)
from audio_suite_shared.cli_helpers import (
    print_tool_usage_error,
    read_display_flag_slots,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.replaygain_tags import TAG_MODES


@dataclass
class ReplayGainArgs(BaseCLIArgs):
    """CLI arguments specific to the ReplayGain Analyzer tool."""

    target_lufs: float = -16.0
    recursive: bool = DEFAULT_RECURSIVE_SCAN
    clear_logs: bool = False
    parallel_run: bool = False
    apply_lossless_gain: bool = False
    tag_mode: str = "auto"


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
    if args.tag_mode not in TAG_MODES:
        errors.append(
            f"Tag mode must be auto, replaygain or r128; got '{args.tag_mode}'."
        )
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
        except ValueError:
            pass

    read_positional_handshake(argv, args, mode_idx=3, start_idx=4, end_idx=5)

    # Display-only driver orchestration state (controls stay inert).
    read_display_flag_slots(argv, args, logs_idx=6, parallel_run_idx=7)

    # Standalone-only flag: when the last occurrence of --apply-gain /
    # --no-apply-gain is --apply-gain, bake the track gain into MP3
    # files losslessly after tagging.
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--apply-gain":
            args.apply_lossless_gain = True
        elif token == "--no-apply-gain":
            args.apply_lossless_gain = False
        elif token == "--recursive":
            args.recursive = True
        elif token == "--no-recursive":
            args.recursive = False
        elif token == "--tag-mode":
            if index + 1 < len(argv):
                args.tag_mode = argv[index + 1].strip().lower()
                index += 1
            else:
                args.tag_mode = ""
        elif token.startswith("--tag-mode="):
            args.tag_mode = token.split("=", 1)[1].strip().lower()
        index += 1

    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("ReplayGain Analyzer", error)
        raise SystemExit(1)

    return args
