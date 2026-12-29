"""
cli_args.py — CLI argument parser for Mood Analyzer.

Master Driver handshake layout:
    argv[1]  - folder path
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end' | '--no-end'
    argv[6+] - named pairs: --duration N, --workers N, --parallel|--no-parallel,
               --recursive|--no-recursive
               display-only flags: --clear-logs|--no-clear-logs,
               --parallel-run|--no-parallel-run

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

The handshake, the option tail and the validation are shared with Key Detector
(``audio_suite_shared.analysis_cli``); this module names the tool and its
argument record, nothing more.

Changed in 1.4.0: ``max_workers`` defaults to ``default_max_workers()``.
Changed in 2.6.0: ``analysis_duration`` defaults to
``DEFAULT_ANALYSIS_SECONDS``, the window the GUI and the command line use
(D140).

Changed in 2.9.0: the parser and validation come from analysis_cli (B3).

Changed in 3.2.0: the record carries the driver's ``--recursive`` /
``--no-recursive`` choice, so the window can mirror the batch's scope (REC-2).
Changed in 4.1.0: defaults and validation come from the shared parameter
specifications, and the record marks each explicit option as given (W3-7).
"""

from dataclasses import dataclass, field
from typing import Any

from audio_suite_shared.analysis_cli import ACCEPTED_HANDSHAKE as ACCEPTED_HANDSHAKE
from audio_suite_shared.analysis_cli import (
    AnalysisCLIArgs,
    parse_analysis_args,
    validate_analysis_args,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

from ..core import parameters

_USAGE_LABEL = "Mood Analyzer"


@dataclass
class MoodAnalyzerArgs(AnalysisCLIArgs):
    """CLI arguments for Mood Analyzer."""

    analysis_duration: int = int(parameters.DURATION.default)
    recursive: bool = bool(parameters.RECURSIVE.default)
    parallel_mode: bool = bool(parameters.PARALLEL.default)
    max_workers: int = field(default_factory=lambda: int(parameters.WORKERS.default))


def validate_args(args: MoodAnalyzerArgs) -> list[Any]:
    """Validate CLI arguments and return list of errors."""
    return validate_analysis_args(
        args,
        _USAGE_LABEL,
        duration_spec=parameters.DURATION,
        workers_spec=parameters.WORKERS,
    )


def parse(argv: list[str] | None = None) -> MoodAnalyzerArgs:
    """Parse the Master Driver handshake and this tool's options."""
    return parse_analysis_args(
        MoodAnalyzerArgs,
        _USAGE_LABEL,
        argv,
        duration_spec=parameters.DURATION,
        workers_spec=parameters.WORKERS,
    )
