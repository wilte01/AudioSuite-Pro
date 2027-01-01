# Changed in 2.6.0: reads ``--exact off|only|also`` (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""cli_args.py — Launcher argument parsing for the Duplicate Finder.

The Master Driver's argv layout is the shared positional one every folder tool
reads, with this tool's two options appended after the positional block:

    argv[0]  - program name
    argv[1]  - music directory (scanned recursively)
    argv[2]  - '--live' | '--dry'
    argv[3]  - '--start' | '--no-start'
    argv[4]  - '--end'   | '--no-end'
    argv[5+] - '--threshold' <float>, '--quarantine-dir' <path>,
               '--on-duplicate' <quarantine|delete|asx-stub>,
               '--exact' <off|only|also>, and the display-only
               --clear-logs/--parallel-run pair

The slots match the argument list ``master_driver.runner.arg_builder`` emits for
this utility (``[path, mode, start, end, --threshold, value]``).  Reading fixed
slots rather than scanning tokens is what makes a shifted argv fail like its
peers instead of being silently read as "no mode passed".

Changed in 2.3.0: new duplicate-detection tool (backlog F-02): fingerprint distance,
clustering, cache and quarantine.

Changed in 2.4.1: ``looks_like_driver_argv`` delegates to the one
shared implementation, which requires a mode flag plus an
orchestration token (WP-4, C-M8).

Changed in 4.1.0: defaults, choices and bounds come from the shared parameter
definition, each option records whether the launcher gave it (run-only
overrides), and the slider values are checked through the shared validator
instead of being clamped (W4-8).
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    print_tool_usage_error,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import looks_like_driver_argv as _shared_looks_like
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

from ..core import parameters
from ..core.disposition import normalize

logger = logging.getLogger(__name__)

#: Display-only flags the driver appends after the option block.
ACCEPTED_HANDSHAKE = frozenset(
    {
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
    }
)


@dataclass
class DuplicateFinderArgs(BaseCLIArgs):
    """Parsed Duplicate Finder launcher arguments."""

    threshold: float = float(parameters.THRESHOLD.default)
    quarantine_dir: str = str(parameters.QUARANTINE_DIR.default)
    disposition: str = str(parameters.DISPOSITION.default)
    exact_mode: str = str(parameters.EXACT_MODE.default)
    clear_logs: bool = False
    parallel_run: bool = False
    exact_mode_given: bool = False
    threshold_given: bool = False
    disposition_given: bool = False
    quarantine_dir_given: bool = False


def looks_like_driver_argv(argv: list[str] | None = None) -> bool:
    """Return whether *argv* carries the Master Driver's handshake layout.

    ``parse`` validates the folder it is handed and exits 1 when it is not a
    directory, which is right for a handshake and wrong for any other argv the
    process may see.

    Args:
        argv: Full argument vector; defaults to ``sys.argv``.

    Returns:
        True when the argv has a driver-shaped mode slot.
    """
    if argv is None:
        argv = sys.argv
    return _shared_looks_like(argv)


def _read_options(argv: list[str], args: DuplicateFinderArgs) -> None:
    """Read this tool's options and the display pair from *argv*.

    Args:
        argv: Full argument vector.
        args: The object whose fields are written.
    """
    index = 5
    while index < len(argv):
        token = argv[index]
        if token in {
            "--threshold",
            "--quarantine-dir",
            "--on-duplicate",
            "--exact",
        } and index + 1 < len(argv):
            value = argv[index + 1]
            if token == "--threshold":
                try:
                    args.threshold = float(value)
                except ValueError:
                    logger.warning("Ignoring non-numeric --threshold %r", value)
                else:
                    args.threshold_given = True
            elif token == "--exact":
                args.exact_mode = value.strip().lower()
                args.exact_mode_given = True
            elif token == "--on-duplicate":
                try:
                    args.disposition = normalize(value)
                except ValueError:
                    # Keep the raw value so validation below reports it once,
                    # with the allowed set, instead of exiting here.
                    args.disposition = value
                args.disposition_given = True
            else:
                args.quarantine_dir = value
                args.quarantine_dir_given = True
            index += 2
            continue
        consume_handshake_token(token, args, accepted=ACCEPTED_HANDSHAKE)
        index += 1


def parse(argv: list[str] | None = None) -> DuplicateFinderArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        The parsed arguments.

    Raises:
        SystemExit: With code 1 when the folder path is not a directory or an
            option is outside the shared bounds, off step or not a known
            choice.
    """
    if argv is None:
        argv = sys.argv

    args = DuplicateFinderArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]
    read_positional_handshake(argv, args, mode_idx=2, start_idx=3, end_idx=4)
    _read_options(argv, args)

    errors = validate_folder_path(args.folder_path)
    errors.extend(
        parameters.option_errors(args.threshold, args.disposition, args.exact_mode)
    )
    if errors:
        for error in errors:
            print_tool_usage_error("Duplicate Finder", error)
        raise SystemExit(1)

    logger.debug("cli_args parsed: %s", args)
    return args
