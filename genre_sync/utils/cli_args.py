"""
cli_args.py — CLI argument parser for Genre Sync.

Master Driver handshake layout:
    argv[1]  - folder path
    argv[2]  - reserved placeholder ('0')
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end' | '--no-end'
    argv[6]  - '--clear-logs' | '--no-clear-logs'     (display only)
    argv[7]  - '--parallel-run' | '--no-parallel-run' (display only)
    argv[8]  - '--recursive' | '--no-recursive'

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

Changed in 3.2.0: the record carries the driver's ``--recursive`` /
``--no-recursive`` choice, so the window mirrors the batch's scan scope.
"""

import os
import sys
from dataclasses import dataclass
from typing import Optional

from audio_suite_shared.cli_dataclasses import BaseCLIArgs
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    print_tool_usage_error,
    read_display_flag_slots,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@dataclass
class GenreSyncArgs(BaseCLIArgs):
    """CLI arguments for Genre Sync (no tool-specific extras)."""

    recursive: bool = DEFAULT_RECURSIVE_SCAN
    clear_logs: bool = False
    parallel_run: bool = False


def validate_args(args: GenreSyncArgs) -> list[str]:
    """Validate CLI arguments and return list of errors."""
    errors: list[str] = []
    if args.folder_path:
        if not os.path.exists(args.folder_path):
            errors.append(f"Folder path does not exist: {args.folder_path}")
        elif not os.path.isdir(args.folder_path):
            errors.append(f"Path is not a directory: {args.folder_path}")
    return errors


def parse(argv: Optional[list[str]] = None) -> GenreSyncArgs:
    if argv is None:
        argv = sys.argv
    args = GenreSyncArgs()
    if len(argv) < 2:
        return args
    args.folder_path = argv[1]
    read_positional_handshake(argv, args, mode_idx=3, start_idx=4, end_idx=5)

    # Display-only driver orchestration state (controls stay inert).
    read_display_flag_slots(argv, args, logs_idx=6, parallel_run_idx=7)
    # The scope pair is a named token after the fixed positional block.
    for token in argv[8:]:
        consume_handshake_token(token, args)

    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("Genre Sync", error)
        raise SystemExit(1)
    return args
