"""cli_args.py — the launcher argument grammar the Master Driver speaks.

Master Driver handshake layout::

    argv[1]               - audio file *or* directory
    --op <attenuate|heal|replace>
    --band <LOW-HIGH>     - the selection's frequency band, in hertz
    --db <float>          - the attenuation ``attenuate`` applies
    --start <s>           - where the selection starts
    --end <s>             - where it ends (0 = to the end)
    --method <interpolate|spectral|harmonic>
    --source <path>       - donor file for ``replace``
    --n-fft <int>         - analysis window in samples
    named flags:          --live|--dry, --start|--no-start, --end|--no-end,
    display-only:         --clear-logs|--no-clear-logs,
                          --parallel-run|--no-parallel-run

``BaseCLIArgs.folder_path`` carries the path even when it names one file; the
window accepts both.

Changed in 3.0.0: new module — the spectral repair window's launch arguments
(F-M2 order #5).
Changed in 3.6.0: the handshake lists the harmonic heal method (WP-2).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, CLIValidationError
from audio_suite_shared.cli_helpers import parse_driver_handshake, scan_value_options
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from spectral_repair.core.file_processor import (
    OPERATIONS,
    RepairSettings,
    parse_band,
)
from spectral_repair.core.ops import HEAL_METHODS
from spectral_repair.core.stft import DEFAULT_N_FFT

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

#: Named options that consume the following token, with their coercion.  The
#: band is parsed after this pass, because it is one token holding two numbers.
_VALUE_OPTIONS: tuple[tuple[str, str, type], ...] = (
    ("--op", "operation", str),
    ("--band", "band", str),
    ("--db", "attenuation_db", float),
    ("--start-s", "start_s", float),
    ("--end-s", "end_s", float),
    ("--method", "method", str),
    ("--source", "source_path", str),
    ("--n-fft", "n_fft", int),
)

#: The same option flags as bare names, for the shared scanner.  ``--start`` and
#: ``--end`` are the driver's console pair, so the selection's own edges use
#: ``--start-s``/``--end-s`` and cannot be confused with them.
_VALUE_FLAGS: tuple[str, ...] = tuple(flag for flag, _attr, _caster in _VALUE_OPTIONS)

MIN_N_FFT = 256
MAX_N_FFT = 16384


@dataclass
class SpectralRepairArgs(BaseCLIArgs):
    """Parsed Spectral Repair launcher arguments."""

    operation: str = "attenuate"
    band_low_hz: float = 50.0
    band_high_hz: float = 60.0
    attenuation_db: float = -12.0
    start_s: float = 0.0
    end_s: float = 0.0
    method: str = "interpolate"
    source_path: str = ""
    n_fft: int = DEFAULT_N_FFT
    clear_logs: bool = False
    parallel_run: bool = False

    def settings(self) -> RepairSettings:
        """Return the repair these arguments describe.

        Returns:
            The settings the window opens with.

        Raises:
            ValueError: If the arguments do not describe a usable repair.
        """
        return RepairSettings(
            operation=self.operation,
            band_low_hz=self.band_low_hz,
            band_high_hz=self.band_high_hz,
            attenuation_db=self.attenuation_db,
            start_s=self.start_s,
            end_s=self.end_s,
            method=self.method,
            source_path=self.source_path,
            n_fft=self.n_fft,
        )


def validate_args(args: SpectralRepairArgs) -> list[str]:
    """Return every problem with *args* as a human-readable message.

    Args:
        args: Parsed arguments.

    Returns:
        Empty when the arguments are usable.
    """
    errors: list[str] = []
    if args.folder_path and not Path(args.folder_path).exists():
        errors.append(f"Path does not exist: {args.folder_path}")
    if args.operation not in OPERATIONS:
        errors.append(
            f"Unknown operation {args.operation!r}; use one of {', '.join(OPERATIONS)}."
        )
    if args.method not in HEAL_METHODS:
        errors.append(
            f"Unknown heal method {args.method!r}; use one of "
            f"{', '.join(HEAL_METHODS)}."
        )
    if not MIN_N_FFT <= args.n_fft <= MAX_N_FFT:
        errors.append(
            f"FFT size must be between {MIN_N_FFT} and {MAX_N_FFT}, got {args.n_fft}"
        )
    try:
        args.settings()
    except ValueError as exc:
        errors.append(str(exc))
    return errors


def parse(argv: list[str] | None = None) -> SpectralRepairArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`SpectralRepairArgs` instance.

    Raises:
        CLIValidationError: When a path, a number, a band or an operation is
            invalid.
    """
    if argv is None:
        argv = sys.argv
    args = SpectralRepairArgs()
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
        if flag == "--band":
            try:
                args.band_low_hz, args.band_high_hz = parse_band(raw)
            except ValueError as exc:
                raise CLIValidationError(str(exc)) from exc
            continue
        try:
            setattr(args, attr, caster(raw))
        except ValueError as exc:
            raise CLIValidationError(
                f"{flag} expects a {caster.__name__}, got {raw!r}."
            ) from exc
    errors = validate_args(args)
    if errors:
        raise CLIValidationError("; ".join(errors))
    return args


__all__ = [
    "ACCEPTED_HANDSHAKE",
    "SpectralRepairArgs",
    "parse",
    "validate_args",
    "was_launched_from_driver",
]
