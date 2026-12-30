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
Changed in 4.1.0: every default, choice and bound comes from the shared
parameter definition (W4-2); each saved setting records whether the argv gave
it, and an out-of-range or off-step attenuation or FFT size is refused through
the shared slider validator.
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
from audio_suite_shared.parameter_spec import slider_value_error
from spectral_repair.core import parameters
from spectral_repair.core.file_processor import RepairSettings, parse_band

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

#: Option flag -> the dataclass field recording that the argv gave it.
_GIVEN_FLAGS: dict[str, str] = {
    "--op": "operation_given",
    "--band": "band_given",
    "--db": "attenuation_db_given",
    "--start-s": "start_s_given",
    "--end-s": "end_s_given",
    "--method": "method_given",
    "--n-fft": "n_fft_given",
}

#: Bounds re-exported for code that imported them from this module.
MIN_N_FFT = parameters.MIN_N_FFT
MAX_N_FFT = parameters.MAX_N_FFT


@dataclass
class SpectralRepairArgs(BaseCLIArgs):
    """Parsed Spectral Repair launcher arguments."""

    operation: str = str(parameters.OPERATION.default)
    band_low_hz: float = float(parameters.DEFAULT_BAND_LOW_HZ)
    band_high_hz: float = float(parameters.DEFAULT_BAND_HIGH_HZ)
    attenuation_db: float = float(parameters.ATTENUATION.default)
    start_s: float = float(parameters.DEFAULT_START_S)
    end_s: float = float(parameters.DEFAULT_END_S)
    method: str = str(parameters.METHOD.default)
    source_path: str = ""
    n_fft: int = int(parameters.N_FFT.default)
    clear_logs: bool = False
    parallel_run: bool = False
    operation_given: bool = False
    band_given: bool = False
    attenuation_db_given: bool = False
    start_s_given: bool = False
    end_s_given: bool = False
    method_given: bool = False
    n_fft_given: bool = False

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
    if args.operation not in parameters.BATCH_OPERATIONS:
        errors.append(
            f"Unknown operation {args.operation!r}; use one of "
            f"{', '.join(parameters.BATCH_OPERATIONS)}."
        )
    if args.method not in parameters.EDITOR_METHODS:
        errors.append(
            f"Unknown heal method {args.method!r}; use one of "
            f"{', '.join(parameters.EDITOR_METHODS)}."
        )
    for spec, value in (
        (parameters.ATTENUATION, args.attenuation_db),
        (parameters.N_FFT, args.n_fft),
    ):
        problem = slider_value_error(spec, value)
        if problem:
            errors.append(problem)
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
            args.band_given = True
            continue
        try:
            setattr(args, attr, caster(raw))
        except ValueError as exc:
            raise CLIValidationError(
                f"{flag} expects a {caster.__name__}, got {raw!r}."
            ) from exc
        given_attr = _GIVEN_FLAGS.get(flag)
        if given_attr:
            setattr(args, given_attr, True)
    errors = validate_args(args)
    if errors:
        raise CLIValidationError("; ".join(errors))
    return args


__all__ = [
    "ACCEPTED_HANDSHAKE",
    "MAX_N_FFT",
    "MIN_N_FFT",
    "SpectralRepairArgs",
    "parse",
    "validate_args",
    "was_launched_from_driver",
]
