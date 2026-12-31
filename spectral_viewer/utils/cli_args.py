"""cli_args.py — Launcher argument parsing for the Spectral Viewer.

Mirrors the Library Statistics launcher contract so the Master Driver's argv
reaches the GUI widgets.

Master Driver handshake layout:
    argv[1]               - audio file *or* directory (scanned recursively)
    --output-dir <path>   - where exported PNGs go (default: saved folder,
                            or beside the source when that is blank)
    --n-fft <int>         - FFT window size in samples
    --db-range <float>    - colour floor in dB below the peak
    --cmap <name>         - matplotlib colour map
    --start-s <float>     - window start in seconds
    --end-s <float>       - window end in seconds (0 = to the end)
    --max-freq <float>    - frequency ceiling in Hz (0 = Nyquist)
    named flags:          --live|--dry, --start|--no-start, --end|--no-end,
    display-only:         --clear-logs|--no-clear-logs,
                          --parallel-run|--no-parallel-run

``BaseCLIArgs.folder_path`` carries the path even when it names a single file;
it is the shared handshake's name and the viewer accepts both.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1 / D42).

Changed in 2.4.1: reads the driver argv through the shared
``scan_value_options`` / ``parse_driver_handshake`` grammar instead of
its own scanner (WP-4, C-M8).

Changed in 3.4.0: ``window_error`` is the one check for the time window and
frequency ceiling, shared by the parser and the Master Driver card's builder.

Changed in 4.1.0: defaults, bounds and the window rule come from the shared
parameter definition, each option records whether the launcher gave it
(run-only overrides), and the slider values are checked through
``slider_value_error`` instead of being clamped (W4-7).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, CLIValidationError
from audio_suite_shared.cli_helpers import (
    parse_driver_handshake,
    scan_value_options,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.parameter_spec import slider_value_error
from spectral_viewer.core import parameters
from spectral_viewer.core.parameters import (
    MAX_DB_RANGE as MAX_DB_RANGE,
)
from spectral_viewer.core.parameters import (
    MAX_N_FFT as MAX_N_FFT,
)
from spectral_viewer.core.parameters import (
    MIN_DB_RANGE as MIN_DB_RANGE,
)
from spectral_viewer.core.parameters import (
    MIN_N_FFT as MIN_N_FFT,
)
from spectral_viewer.core.parameters import (
    window_error as window_error,
)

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

#: Named options that consume the token following them, with their coercion.
_VALUE_OPTIONS: tuple[tuple[str, str, type], ...] = (
    ("--output-dir", "output_dir", str),
    ("--n-fft", "n_fft", int),
    ("--db-range", "db_range", float),
    ("--cmap", "cmap", str),
    # Changed in 3.4.0: the window's time window and frequency ceiling. They
    # take the ``-s`` suffix because ``--start``/``--end`` are the driver's
    # auto-start/auto-end handshake tokens.
    ("--start-s", "start_s", float),
    ("--end-s", "end_s", float),
    ("--max-freq", "max_freq", float),
)

#: The same options as bare flag names, for the shared scanner.
_VALUE_FLAGS: tuple[str, ...] = tuple(flag for flag, _attr, _caster in _VALUE_OPTIONS)


@dataclass
class SpectralViewerArgs(BaseCLIArgs):
    """Parsed Spectral Viewer launcher arguments."""

    output_dir: str = parameters.OUTPUT_DIR.default
    n_fft: int = parameters.N_FFT.default
    db_range: float = parameters.DB_RANGE.default
    cmap: str = parameters.CMAP.default
    start_s: float = float(parameters.START_S.default)
    end_s: float = float(parameters.END_S.default)
    max_freq: float = float(parameters.MAX_FREQ.default)
    clear_logs: bool = False
    parallel_run: bool = False
    output_dir_given: bool = False
    n_fft_given: bool = False
    db_range_given: bool = False
    cmap_given: bool = False
    start_s_given: bool = False
    end_s_given: bool = False
    max_freq_given: bool = False


def validate_args(args: SpectralViewerArgs) -> list[str]:
    """Return every problem with *args* as a human-readable message.

    Args:
        args: Parsed arguments.

    Returns:
        Empty when the arguments are usable.
    """
    errors: list[str] = []
    if args.folder_path:
        target = Path(args.folder_path)
        if not target.exists():
            errors.append(f"Path does not exist: {args.folder_path}")
    for spec, value in (
        (parameters.N_FFT, args.n_fft),
        (parameters.DB_RANGE, args.db_range),
    ):
        problem = slider_value_error(spec, value)
        if problem:
            errors.append(problem)
    if str(args.cmap) not in parameters.CMAP.stored_values():
        errors.append(
            "Colour map must be one of "
            f"{', '.join(parameters.CMAP.stored_values())}, not {args.cmap!r}."
        )
    window_problem = window_error(args.start_s, args.end_s, args.max_freq)
    if window_problem:
        errors.append(window_problem)
    return errors


def parse(argv: list[str] | None = None) -> SpectralViewerArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`SpectralViewerArgs` instance.

    Raises:
        CLIValidationError: When a path or a numeric option is invalid.
    """
    if argv is None:
        argv = sys.argv
    args = SpectralViewerArgs()
    if len(argv) < 2:
        return args
    args.apply_handshake(parse_driver_handshake(argv, _VALUE_FLAGS))
    values, _ = scan_value_options(argv[1:], _VALUE_FLAGS)
    for flag, attr, caster in _VALUE_OPTIONS:
        if flag not in values:
            continue
        raw = values[flag]
        if raw is None:
            raise CLIValidationError(f"{flag} requires a value.")
        try:
            setattr(args, attr, caster(raw))
        except ValueError as exc:
            raise CLIValidationError(
                f"{flag} expects a {caster.__name__}, got {raw!r}."
            ) from exc
        setattr(args, f"{attr}_given", True)
    errors = validate_args(args)
    if errors:
        raise CLIValidationError("; ".join(errors))
    return args
