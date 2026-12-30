"""
cli_args.py
Parses sys.argv for Lyrics Manager and returns a plain dataclass.
No tkinter imports — pure argument extraction.

Changed in 4.1.0: defaults and validation come from the shared parameter
specifications, and the record marks each explicit option as given (W3-8).
Changed in 3.2.0: the record carries the driver's ``--recursive`` /
``--no-recursive`` choice, so the window mirrors the batch's scan scope.
"""

from __future__ import annotations

import logging
import sys
from typing import Optional

from audio_suite_shared.cli_dataclasses import LyricsArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    mode_flag_given,
    print_tool_usage_error,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.parameter_spec import slider_value_error

from ..core import parameters

logger = logging.getLogger(__name__)

# The named-pair tail accepted only the display-only pair (mode/start/end
# live in the fixed positional slots); mirror that token subset byte-exactly.
ACCEPTED_HANDSHAKE = frozenset(
    {
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
        "--recursive",
        "--no-recursive",
    }
)


def parse(argv: Optional[list[str]] = None) -> LyricsArgs:
    """
    Parse command-line arguments for Lyrics Manager.

    Expected positional/flag layout (matches Master Driver handshake):
        argv[1]  – folder path
        argv[3]  – '--live' | '--dry'
        argv[4]  – '--start' | '--no-start'
        argv[5]  – '--end'   | '--no-end'
        argv[6+] – named pairs (--provider NAME, --request-timeout SECS,
                   --workers N), boolean flags (--skip-existing/
                   --no-skip-existing, --plain-fallback/--no-plain-fallback,
                   --parallel/--no-parallel), --recursive/--no-recursive plus
                   display-only flags: --clear-logs/--no-clear-logs,
                   --parallel-run/--no-parallel-run

    Args:
        argv: Argument list to parse. Defaults to sys.argv when None.

    Returns:
        Populated LyricsArgs dataclass.

    Raises:
        SystemExit: If the folder path is invalid or a slider value is out of
            range or off step.
    """
    if argv is None:
        argv = sys.argv

    args = LyricsArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]

    read_positional_handshake(argv, args, mode_idx=3, start_idx=4, end_idx=5)
    args.mode_given = mode_flag_given(argv)

    # Named option pairs and flags from position 6 onwards.
    i = 6
    while i < len(argv):
        token = argv[i]
        if token in ("--provider", "--request-timeout", "--workers") and i + 1 < len(
            argv
        ):
            raw_value = argv[i + 1]
            if token == "--provider":
                args.provider = raw_value
                args.provider_given = True
            elif token == "--request-timeout":
                try:
                    args.request_timeout = float(raw_value)
                    args.request_timeout_given = True
                except ValueError:
                    logger.warning(
                        "cli_args: invalid float value '%s' for flag '%s' - ignored",
                        raw_value,
                        token,
                    )
            elif token == "--workers":
                try:
                    args.max_workers = int(raw_value)
                    args.max_workers_given = True
                except ValueError:
                    logger.warning(
                        "cli_args: invalid integer value '%s' for flag '%s' - ignored",
                        raw_value,
                        token,
                    )
            i += 2
        elif token == "--skip-existing":
            args.skip_existing = True
            args.skip_existing_given = True
            i += 1
        elif token == "--no-skip-existing":
            args.skip_existing = False
            args.skip_existing_given = True
            i += 1
        elif token == "--plain-fallback":
            args.plain_fallback = True
            args.plain_fallback_given = True
            i += 1
        elif token == "--no-plain-fallback":
            args.plain_fallback = False
            args.plain_fallback_given = True
            i += 1
        elif token == "--parallel":
            args.parallel_mode = True
            args.parallel_mode_given = True
            i += 1
        elif token == "--no-parallel":
            args.parallel_mode = False
            args.parallel_mode_given = True
            i += 1
        elif token == "--recursive":
            args.recursive = True
            args.recursive_given = True
            i += 1
        elif token == "--no-recursive":
            args.recursive = False
            args.recursive_given = True
            i += 1
        elif consume_handshake_token(token, args, accepted=ACCEPTED_HANDSHAKE) is True:
            i += 1
        else:
            i += 1

    errors = validate_folder_path(args.folder_path)
    if not errors:
        for spec, value in (
            (parameters.TIMEOUT, args.request_timeout),
            (parameters.WORKERS, args.max_workers),
        ):
            error = slider_value_error(spec, value)
            if error:
                errors.append(error)
    if errors:
        for error in errors:
            print_tool_usage_error("Lyrics Manager", error)
        raise SystemExit(1)

    logger.debug("cli_args parsed: %s", args)
    return args
