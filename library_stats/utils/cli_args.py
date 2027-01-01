"""cli_args.py — Launcher argument parsing for the Library Statistics Dashboard.

Mirrors the Tag Editor launcher contract so the Master Driver's argv reaches
the GUI widgets.

Master Driver handshake layout:
    argv[1]              - music directory (scanned recursively)
    --incremental        - incremental scan using cache
    --refresh            - full re-scan rebuilding the cache
    --direct             - scan without the cache at all
    --camelot            - add the Camelot key column to the CSV/HTML export
    --no-camelot         - turn the Camelot column off for this run
    --export-csv <path>  - export per-file metadata to CSV
    --export-json <path> - export StatsReport as JSON
    --export-m3u <path>  - write the scanned library as an M3U playlist
    --export-html <path> - write the scanned library as an HTML report
    --export-rekordbox <path> - write the library as a Rekordbox XML collection
    named flags:         --live|--dry, --start|--no-start, --end|--no-end,
    display-only:        --clear-logs|--no-clear-logs,
                         --parallel-run|--no-parallel-run

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

Changed in 1.0.1: adds the driver argv parser.

Changed in 2.4.1: reads the driver argv through the shared
``scan_value_options`` / ``parse_driver_handshake`` grammar instead of
its own scanner (WP-4, C-M8).

Changed in 3.4.0: the three scan-mode labels and the Camelot flag live here, so
the window, the parser and the Master Driver card name one set.

Changed in 3.4.0: ``--export-m3u`` and ``--export-html`` join the two export
paths, so the card offers every file the window's own Export dialog writes.

Changed in 3.8.0: ``--export-rekordbox`` joins them for the Rekordbox XML
collection export (WP-10).

Changed in 4.1.0: W4-9 moves the scan-mode constants and defaults to
``library_stats.core.parameters`` and adds ``mode_given`` and per-option
given markers so the window applies only flags the launcher supplied.
``--no-camelot`` joins ``--camelot`` so the switch can be overridden in both
directions for one run.  ``run_mode_given`` records whether the handshake
gave ``--live`` or ``--dry``, so the window opens in Live Update when a
launch is silent about the strip Mode.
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
from ..core.parameters import DIRECT_SCAN as DIRECT_SCAN
from ..core.parameters import FULL_SCAN as FULL_SCAN
from ..core.parameters import INCREMENTAL_SCAN as INCREMENTAL_SCAN
from ..core.parameters import SCAN_MODES as SCAN_MODES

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

#: Mode and export constants live in ``library_stats.core.parameters``; the
#: re-exports above keep the launcher and old imports on that one source.
#: Named options that consume the token following them.
_VALUE_OPTIONS: dict[str, str] = dict(parameters.EXPORT_FLAG_TO_KEY)

#: Scan-mode key -> launcher args field name.
_MODE_ATTRS: dict[str, str] = {
    parameters.INCREMENTAL_SCAN: "incremental",
    parameters.FULL_SCAN: "refresh",
    parameters.DIRECT_SCAN: "direct",
}


@dataclass
class LibraryStatsArgs(BaseCLIArgs):
    """Parsed Library Statistics launcher arguments."""

    incremental: bool = False
    refresh: bool = False
    direct: bool = False
    mode_given: bool = False
    run_mode_given: bool = False
    camelot: bool = bool(parameters.CAMELOT.default)
    camelot_given: bool = False
    export_csv: str = str(parameters.EXPORT_CSV.default)
    export_json: str = str(parameters.EXPORT_JSON.default)
    export_m3u: str = str(parameters.EXPORT_M3U.default)
    export_html: str = str(parameters.EXPORT_HTML.default)
    export_rekordbox: str = str(parameters.EXPORT_REKORDBOX.default)
    export_csv_given: bool = False
    export_json_given: bool = False
    export_m3u_given: bool = False
    export_html_given: bool = False
    export_rekordbox_given: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def parse(argv: list[str] | None = None) -> LibraryStatsArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`LibraryStatsArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path does not exist.
    """
    if argv is None:
        argv = sys.argv
    args = LibraryStatsArgs()
    if len(argv) < 2:
        return args
    handshake = parse_driver_handshake(argv, _VALUE_OPTIONS)
    args.apply_handshake(handshake)
    args.run_mode_given = handshake.mode in ("live", "dry")
    tail = argv[1:]
    for mode, flag in parameters.MODE_FLAGS.items():
        setattr(args, _MODE_ATTRS[mode], flag in tail)
    args.mode_given = any(flag in tail for flag in parameters.MODE_FLAGS.values())
    camelot_flag = next(
        (
            token
            for token in reversed(tail)
            if token in (parameters.CAMELOT_ON_FLAG, parameters.CAMELOT_OFF_FLAG)
        ),
        "",
    )
    if camelot_flag:
        args.camelot = camelot_flag == parameters.CAMELOT_ON_FLAG
        args.camelot_given = True
    else:
        args.camelot = bool(parameters.CAMELOT.default)
    values, _ = scan_value_options(tail, _VALUE_OPTIONS)
    apply_str_options(args, values, _VALUE_OPTIONS)
    for flag, attr in _VALUE_OPTIONS.items():
        if values.get(flag) is not None:
            setattr(args, f"{attr}_given", True)
    errors = validate_folder_path(args.folder_path)
    if errors:
        for error in errors:
            print_tool_usage_error("Library Statistics", error)
        raise SystemExit(1)
    return args
