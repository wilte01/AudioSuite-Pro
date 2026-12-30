"""
cli_args.py - CLI argument parser for Tempo Analyzer with validation.

Master Driver handshake layout:
    argv[1]  - folder path
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end'   | '--no-end'
    argv[6+] - named pairs: --scheme <SchemeName>
               display-only flags: --clear-logs|--no-clear-logs,
               --parallel-run/--no-parallel-run

Changed in 3.2.0: the record carries the driver's ``--recursive`` /
``--no-recursive`` choice, so the window can mirror the batch's scope (REC-2).

Changed in 4.1.0: W3-9 derives the default and allowed schemes from the shared
parameter definitions, validates the scope from them, and records which
options the launcher actually gave so overrides stay run-only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field

from audio_suite_shared.cli_dataclasses import (
    BaseCLIArgs,
    CLIValidationError,
    validate_folder_path,
    validate_tempo_scheme,
)
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    mode_flag_given,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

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


@dataclass
class TempoAnalyzerArgs(BaseCLIArgs):
    """CLI arguments for Tempo Analyzer."""

    scheme: str | None = None  # None = use saved config value
    recursive: bool = bool(parameters.RECURSIVE.default)
    clear_logs: bool = False  # Display only — driver-owned orchestration flag
    parallel_run: bool = False  # Display only — driver-owned orchestration flag
    mode_given: bool = field(default=False, repr=False, compare=False)
    scheme_given: bool = field(default=False, repr=False, compare=False)
    recursive_given: bool = field(default=False, repr=False, compare=False)


def validate_args(args: TempoAnalyzerArgs) -> list[str]:
    """
    Validate CLI arguments.

    Args:
        args: Parsed TempoAnalyzerArgs instance.

    Returns:
        List of human-readable error strings (empty if all valid).
    """
    errors: list[str] = []

    errors.extend(validate_folder_path(args.folder_path))

    if args.scheme:
        valid_schemes = list(parameters.SCHEME.stored_values())
        errors.extend(validate_tempo_scheme(args.scheme, valid_schemes))

    return errors


def parse(argv: list[str] | None = None) -> TempoAnalyzerArgs:
    """
    Parse and validate CLI arguments.

    Args:
        argv: Argument list (defaults to sys.argv).

    Returns:
        Populated TempoAnalyzerArgs instance.

    Raises:
        CLIValidationError: If any argument fails validation.
    """
    if argv is None:
        argv = sys.argv

    args = TempoAnalyzerArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]
    args.mode_given = mode_flag_given(argv)

    i = 2
    while i < len(argv):
        arg = argv[i]

        if consume_handshake_token(arg, args, accepted=ACCEPTED_HANDSHAKE) is True:
            i += 1
        elif arg == "--scheme" and i + 1 < len(argv):
            args.scheme = argv[i + 1]
            args.scheme_given = True
            i += 2
        elif arg == "--recursive":
            args.recursive = True
            args.recursive_given = True
            i += 1
        elif arg == "--no-recursive":
            args.recursive = False
            args.recursive_given = True
            i += 1
        else:
            i += 1

    errors = validate_args(args)
    if errors:
        raise CLIValidationError("; ".join(errors))

    return args
