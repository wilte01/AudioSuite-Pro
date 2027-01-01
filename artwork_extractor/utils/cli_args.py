"""cli_args.py — launcher argument parsing for the Artwork Extractor.

Master Driver handshake layout::

    argv[1]                         - music directory (one level by default)
    --name <stem>                   - sidecar base name (default: cover)
    --force / --no-force            - replace an existing sidecar
    --recursive / --no-recursive    - include subfolders
    named flags:                    --live|--dry, --start|--no-start,
                                    --end|--no-end
    display-only:                   --clear-logs|--no-clear-logs,
                                    --parallel-run|--no-parallel-run

The folder, the mode and the auto-start/auto-end pair are read by the shared
grammar; the three job options are this tool's own, and the last spelling of a
pair wins so an argv that repeats one reads the way it is written.

Changed in 2.6.0: new module — the Artwork Extractor's driver handshake.
Changed in 3.2.0: the recursive default is the shared constant (REC-6).
Changed in 4.1.0: W4-10 moves the defaults and flag names to
``artwork_extractor.core.parameters`` and records which options the launcher
supplied, so the window applies only those overrides for the run.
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

from ..core import parameters
from ..core.parameters import DEFAULT_SIDECAR_NAME as DEFAULT_SIDECAR_NAME

#: Named options that consume the token following them.
_VALUE_OPTIONS: dict[str, str] = {parameters.NAME_FLAG: "sidecar_name"}

#: Pairs whose last spelling wins, as ``(on token, off token, key, default)``.
_FLAG_PAIRS: tuple[tuple[str, str, str, bool], ...] = (
    (
        parameters.FORCE_ON_FLAG,
        parameters.FORCE_OFF_FLAG,
        parameters.FORCE.key,
        bool(parameters.FORCE.default),
    ),
    (
        parameters.RECURSIVE_ON_FLAG,
        parameters.RECURSIVE_OFF_FLAG,
        parameters.RECURSIVE.key,
        bool(parameters.RECURSIVE.default),
    ),
)


@dataclass
class ArtworkArgs(BaseCLIArgs):
    """Parsed Artwork Extractor launcher arguments."""

    sidecar_name: str = parameters.DEFAULT_SIDECAR_NAME
    sidecar_name_given: bool = False
    force: bool = bool(parameters.FORCE.default)
    force_given: bool = False
    recursive: bool = bool(parameters.RECURSIVE.default)
    recursive_given: bool = False
    run_mode_given: bool = False


def parse(argv: list[str] | None = None) -> ArtworkArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        An :class:`ArtworkArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path or the sidecar name is
            invalid.
    """
    if argv is None:
        argv = sys.argv
    args = ArtworkArgs()
    if len(argv) < 2:
        return args
    handshake = parse_driver_handshake(argv, _VALUE_OPTIONS)
    args.apply_handshake(handshake)
    args.run_mode_given = handshake.mode in ("live", "dry")
    tail = argv[1:]
    values, _ = scan_value_options(tail, _VALUE_OPTIONS)
    apply_str_options(args, values, _VALUE_OPTIONS)
    if values.get(parameters.NAME_FLAG) is not None:
        args.sidecar_name_given = True
    for on, off, key, default in _FLAG_PAIRS:
        token = next((item for item in reversed(tail) if item in (on, off)), "")
        if token:
            setattr(args, key, token == on)
            setattr(args, f"{key}_given", True)
        else:
            setattr(args, key, default)
    problem = parameters.sidecar_name_error(args.sidecar_name)
    if problem:
        print_tool_usage_error("Artwork Extractor", problem)
        raise SystemExit(1)
    args.sidecar_name = parameters.normalize_sidecar_name(args.sidecar_name)
    errors = validate_folder_path(args.folder_path)
    if errors:
        for error in errors:
            print_tool_usage_error("Artwork Extractor", error)
        raise SystemExit(1)
    return args
