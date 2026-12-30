"""cli_args.py — Launcher argument parsing for the Restoration (declip) tool.

The Master Driver appends this tool's options after the shared positional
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

Changed in 4.1.0: each option records whether the argv gave it, bounds and
steps come from the shared parameter definition and are checked through
``slider_value_error``, and defaults come from that definition too (W4-1).
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    mode_flag_given,
    print_tool_usage_error,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import looks_like_driver_argv as _shared_looks_like
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.exceptions import AudioConfigurationError
from audio_suite_shared.parameter_spec import slider_value_error

from ..core import parameters
from ..core.chain import parse_stage_names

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

    recursive: bool = bool(parameters.RECURSIVE.default)
    mode: str = str(parameters.MODE.default)
    threshold: float = float(parameters.THRESHOLD.default)
    run_ms: int | float = parameters.MAX_RUN.default
    crackle_ratio: float = float(parameters.CRACKLE_RATIO.default)
    crackle_max_ms: float = float(parameters.CRACKLE_MAX_MS.default)
    wow_drift_cents: float = float(parameters.WOW_DRIFT.default)
    dereverb_rt60: float = float(parameters.DEREVERB_RT60.default)
    stages: str = str(parameters.STAGES.default)
    diagnose: bool = False
    clear_logs: bool = False
    parallel_run: bool = False
    threshold_given: bool = False
    run_ms_given: bool = False
    mode_given: bool = False
    crackle_ratio_given: bool = False
    crackle_max_ms_given: bool = False
    wow_drift_cents_given: bool = False
    dereverb_rt60_given: bool = False
    stages_given: bool = False
    recursive_given: bool = False
    diagnose_given: bool = False
    live_mode_given: bool = False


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
                    args.mode_given = True
                elif token == "--threshold":
                    args.threshold = float(value)
                    args.threshold_given = True
                elif token == "--max-run-ms":
                    number = float(value)
                    args.run_ms = int(number) if number.is_integer() else number
                    args.run_ms_given = True
                elif token == "--crackle-ratio":
                    args.crackle_ratio = float(value)
                    args.crackle_ratio_given = True
                elif token == "--crackle-max-ms":
                    args.crackle_max_ms = float(value)
                    args.crackle_max_ms_given = True
                elif token == "--wow-drift-cents":
                    args.wow_drift_cents = float(value)
                    args.wow_drift_cents_given = True
                elif token == "--stages":
                    args.stages = value
                    args.stages_given = True
                else:
                    args.dereverb_rt60 = float(value)
                    args.dereverb_rt60_given = True
            except ValueError:
                logger.warning("Ignoring non-numeric %s %r", token, value)
            index += 2
            continue
        if token == "--diagnose":
            args.diagnose = True
            args.diagnose_given = True
        if token in {"--recursive", "--no-recursive"}:
            args.recursive_given = True
        consume_handshake_token(token, args, accepted=ACCEPTED_HANDSHAKE)
        index += 1


def parse(argv: list[str] | None = None) -> RestorationArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        The parsed arguments.

    Raises:
        SystemExit: With code 1 when the folder path is not a directory, an
            option is outside its parameter bounds or step, or a stage name is
            unknown.
    """
    if argv is None:
        argv = sys.argv

    args = RestorationArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]
    read_positional_handshake(argv, args, mode_idx=2, start_idx=3, end_idx=4)
    args.live_mode_given = mode_flag_given(argv)
    _read_options(argv, args)

    errors = validate_folder_path(args.folder_path)
    if args.mode not in parameters.MODE.stored_values():
        errors.append(
            f"--mode must be one of {list(parameters.MODE.stored_values())}, "
            f"got {args.mode!r}"
        )
    for spec, option, value in (
        (parameters.THRESHOLD, "--threshold", args.threshold),
        (parameters.MAX_RUN, "--max-run-ms", args.run_ms),
        (parameters.CRACKLE_RATIO, "--crackle-ratio", args.crackle_ratio),
        (parameters.CRACKLE_MAX_MS, "--crackle-max-ms", args.crackle_max_ms),
        (parameters.WOW_DRIFT, "--wow-drift-cents", args.wow_drift_cents),
        (parameters.DEREVERB_RT60, "--dereverb-rt60", args.dereverb_rt60),
    ):
        error = slider_value_error(spec, value)
        if error:
            errors.append(f"{option}: {error}")
    if args.stages_given:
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
