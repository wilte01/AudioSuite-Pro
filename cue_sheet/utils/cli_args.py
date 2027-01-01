"""cli_args.py — launcher argument parsing for the CUE Sheet Generator.

Master Driver handshake layout::

    argv[1]                   - folder of track files (or one audio file)
    --output <path>           - sheet path (default: album.cue beside the source)
    --album-title <text>      - album title for the sheet
    --album-artist <text>     - album artist for the sheet
    named flags:              --live|--dry, --start|--no-start, --end|--no-end,
    display-only:             --clear-logs|--no-clear-logs,
                              --parallel-run|--no-parallel-run

Changed in 2.6.0: new module (PLAN_2026-11-03_2.6.0_feature_wave_2.md F-E8).
Changed in 4.1.0: W4-11 moves the defaults and flag names to
``cue_sheet.core.parameters`` and records which options the launcher supplied,
so the window applies only those overrides for the run.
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
    }
)

#: Parameter spec, dataclass attribute and flag for the three shared settings.
_VALUE_SPECS: tuple[tuple[ParameterSpec, str, str], ...] = (
    (
        parameters.SHEET_FILE,
        parameters.LAUNCHER_FIELDS[parameters.SHEET_FILE.key],
        parameters.SHEET_FILE_FLAG,
    ),
    (
        parameters.ALBUM_TITLE,
        parameters.LAUNCHER_FIELDS[parameters.ALBUM_TITLE.key],
        parameters.ALBUM_TITLE_FLAG,
    ),
    (
        parameters.ALBUM_ARTIST,
        parameters.LAUNCHER_FIELDS[parameters.ALBUM_ARTIST.key],
        parameters.ALBUM_ARTIST_FLAG,
    ),
)

#: Named options that consume the token following them.
_VALUE_OPTIONS: dict[str, str] = {flag: attr for _spec, attr, flag in _VALUE_SPECS}


@dataclass
class CueSheetArgs(BaseCLIArgs):
    """Parsed CUE Sheet Generator launcher arguments."""

    output: str = str(parameters.SHEET_FILE.default)
    sheet_file_given: bool = False
    album_title: str = str(parameters.ALBUM_TITLE.default)
    album_title_given: bool = False
    album_artist: str = str(parameters.ALBUM_ARTIST.default)
    album_artist_given: bool = False
    run_mode_given: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def parse(argv: list[str] | None = None) -> CueSheetArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`CueSheetArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path is invalid.
    """
    if argv is None:
        argv = sys.argv
    args = CueSheetArgs()
    if len(argv) < 2:
        return args
    handshake = parse_driver_handshake(argv, _VALUE_OPTIONS)
    args.apply_handshake(handshake)
    args.run_mode_given = handshake.mode in ("live", "dry")
    tail = argv[1:]
    values, _ = scan_value_options(tail, _VALUE_OPTIONS)
    apply_str_options(args, values, _VALUE_OPTIONS)
    for spec, attr, flag in _VALUE_SPECS:
        if values.get(flag) is not None:
            setattr(args, f"{spec.key}_given", True)
            setattr(
                args,
                attr,
                parameters.normalize_value(spec.key, getattr(args, attr)),
            )
    errors = validate_folder_path(args.folder_path)
    if errors:
        for error in errors:
            print_tool_usage_error("CUE Sheet Generator", error)
        raise SystemExit(1)
    return args
