"""cli_args.py — Launcher argument parsing for the Restoration (declip) tool.

The Master Driver appends this tool's two options after the shared positional
block, so the parser reads the fixed slots and then the option pairs:

    argv[0]  - program name
    argv[1]  - music directory
    argv[2]  - '--live' | '--dry'
    argv[3]  - '--start' | '--no-start'
    argv[4]  - '--end'   | '--no-end'
    argv[5+] - '--mode' <declip|decrackle|wowflutter|dereverb>, '--threshold'
               <float>, '--max-run-ms' <int>, '--crackle-ratio' <float>,
               '--crackle-max-ms' <float>, '--wow-drift-cents' <float>,
               '--dereverb-rt60' <float>, and the display-only
               --clear-logs/--parallel-run pair

The option spellings are the click command's own (``restoration/cli.py``), so a
user reading ``audiosuite declip --help`` sees the same names the driver emits.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.

Changed in 2.4.1: ``looks_like_driver_argv`` delegates to the one
shared implementation, which requires a mode flag plus an
orchestration token (WP-4, C-M8).

Changed in 3.2.0: the record carries the driver's ``--recursive`` /
``--no-recursive`` choice, so the window mirrors the batch's scan scope.

Changed in 3.0.0: ``--mode`` and the de-crackle settings are read and
validated here, so a bad value is refused before a run starts (F-M4
order #6).
Changed in 3.6.0: ``--stages`` and ``--diagnose`` are read and validated
here (WP-3).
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
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.exceptions import AudioConfigurationError

from ..core.chain import parse_stage_names
from ..core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from ..core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from ..core.dereverb import DEFAULT_RT60_S
from ..core.file_processor import MODES
from ..core.wow_flutter import DEFAULT_DRIFT_CENTS

logger = logging.getLogger(__name__)

#: Display-only flags the driver appends after the option block.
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


@dataclass
class RestorationArgs(BaseCLIArgs):
    """Parsed Restoration launcher arguments."""

    recursive: bool = DEFAULT_RECURSIVE_SCAN
    mode: str = "declip"
    threshold: float = DEFAULT_THRESHOLD
    run_ms: int = DEFAULT_MAX_RUN_MS
    crackle_ratio: float = DEFAULT_RATIO
    crackle_max_ms: float = DEFAULT_MAX_WIDTH_MS
    wow_drift_cents: float = DEFAULT_DRIFT_CENTS
    dereverb_rt60: float = DEFAULT_RT60_S
    stages: str = ""
    diagnose: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def looks_like_driver_argv(argv: list[str] | None = None) -> bool:
    """Return whether *argv* carries the Master Driver's handshake layout.

    Args:
        argv: Full argument vector; defaults to ``sys.argv``.

    Returns:
        True when the argv has a driver-shaped mode slot.
    """
    if argv is None:
        argv = sys.argv
    return _shared_looks_like(argv)


def _read_options(argv: list[str], args: RestorationArgs) -> None:
    """Read this tool's options and the display pair from *argv*.

    Args:
        argv: Full argument vector.
        args: The object whose fields are written.
    """
    index = 5
    while index < len(argv):
        token = argv[index]
        if token in {
            "--mode",
            "--threshold",
            "--max-run-ms",
            "--crackle-ratio",
            "--crackle-max-ms",
            "--wow-drift-cents",
            "--dereverb-rt60",
            "--stages",
        } and index + 1 < len(argv):
            value = argv[index + 1]
            try:
                if token == "--mode":
                    args.mode = value
                elif token == "--threshold":
                    args.threshold = float(value)
                elif token == "--max-run-ms":
                    args.run_ms = int(float(value))
                elif token == "--crackle-ratio":
                    args.crackle_ratio = float(value)
                elif token == "--crackle-max-ms":
                    args.crackle_max_ms = float(value)
                elif token == "--wow-drift-cents":
                    args.wow_drift_cents = float(value)
                elif token == "--stages":
                    args.stages = value
                else:
                    args.dereverb_rt60 = float(value)
            except ValueError:
                logger.warning("Ignoring non-numeric %s %r", token, value)
            index += 2
            continue
        if token == "--diagnose":
            args.diagnose = True
        consume_handshake_token(token, args, accepted=ACCEPTED_HANDSHAKE)
        index += 1


def parse(argv: list[str] | None = None) -> RestorationArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        The parsed arguments.

    Raises:
        SystemExit: With code 1 when the folder path is not a directory, the
            threshold is outside ``(0.0, 1.0]``, or the run width is below 1 ms.
    """
    if argv is None:
        argv = sys.argv

    args = RestorationArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]
    read_positional_handshake(argv, args, mode_idx=2, start_idx=3, end_idx=4)
    _read_options(argv, args)

    errors = validate_folder_path(args.folder_path)
    if not 0.0 < args.threshold <= 1.0:
        errors.append(f"--threshold must be in (0.0, 1.0], got {args.threshold}")
    if args.run_ms < 1:
        errors.append(f"--max-run-ms must be >= 1, got {args.run_ms}")
    if args.mode not in MODES:
        errors.append(f"--mode must be one of {list(MODES)}, got {args.mode!r}")
    if args.crackle_ratio <= 1.0:
        errors.append(f"--crackle-ratio must be > 1.0, got {args.crackle_ratio}")
    if args.crackle_max_ms <= 0.0:
        errors.append(f"--crackle-max-ms must be > 0, got {args.crackle_max_ms}")
    if args.wow_drift_cents <= 0.0:
        errors.append(f"--wow-drift-cents must be > 0, got {args.wow_drift_cents}")
    if args.dereverb_rt60 <= 0.0:
        errors.append(f"--dereverb-rt60 must be > 0, got {args.dereverb_rt60}")
    if args.stages:
        try:
            parse_stage_names(args.stages)
        except AudioConfigurationError as exc:
            errors.append(f"--stages: {exc}")
    if errors:
        for error in errors:
            print_tool_usage_error("Restoration", error)
        raise SystemExit(1)

    logger.debug("cli_args parsed: %s", args)
    return args
