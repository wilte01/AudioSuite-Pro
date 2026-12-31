"""cli_args.py — launcher argument parsing for the Stem Separator.

Master Driver handshake layout::

    argv[1]                   - folder holding the audio files
    --output-dir <folder>     - directory for the per-track stem folders
    --model <name>            - Demucs model
    --stems a,b               - stems to export
    --two-stem / --no-two-stem - two-stem mode
    --format <fmt>            - wav or flac
    --bit-depth <depth>       - source, 16 or 24
    --sample-rate <rate>      - model or source
    --mix / --no-mix          - also write the mix
    --device <name>           - auto, cpu or cuda
    --recursive / --no-recursive - scan scope
    named flags:              --live|--dry, --start|--no-start, --end|--no-end,
                              --clear-logs|--clear-logs, --parallel-run
    display-only:             --clear-logs|--no-clear-logs,
                              --parallel-run|--no-parallel-run

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.2.0: the parser reads the driver's ``--recursive`` /
``--no-recursive`` pair, so the window mirrors the batch's scan scope.

Changed in 3.7.0: reads ``--two-stem``, ``--format``, ``--bit-depth`` and
``--sample-rate``, leaves ``--stems`` unset by default so a model exports
its own stems, and validates stem names against the selected model (WP-6).

Changed in 4.1.0: returns a typed ``StemSeparatorArgs`` record that marks
which options the launcher actually gave, adds the explicit ``--no-two-stem``
and ``--no-mix`` switches, and takes every default from the shared parameter
definition (W4-5).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Any

from audio_suite_shared.cli_dataclasses import validate_folder_path
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from stem_separator.core import parameters
from stem_separator.core.models import normalise_stems, split_stem_list
from stem_separator.utils import config as prefs


def _stems(value: str) -> tuple[str, ...]:
    """Split a comma-separated stem list; the model check runs after parsing."""
    names = split_stem_list(value)
    if not names:
        raise argparse.ArgumentTypeError(
            f"choose one or more of {', '.join(parameters.STEM_SPECS)}; got {value!r}"
        )
    return names


@dataclass
class StemSeparatorArgs:
    """Parsed Stem Separator launcher arguments."""

    folder_path: str | None = None
    live_mode: bool = False
    auto_start: bool = False
    auto_end: bool = False
    clear_logs: bool = False
    parallel_run: bool = False
    output_dir: str = ""
    model: str = str(parameters.MODEL.default)
    stems: tuple[str, ...] | None = None
    two_stem: bool = bool(parameters.TWO_STEM.default)
    output_format: str = str(parameters.FORMAT.default)
    bit_depth: str = str(parameters.BIT_DEPTH.default)
    sample_rate: str = str(parameters.SAMPLE_RATE.default)
    mix: bool = bool(parameters.MIX.default)
    device: str = str(parameters.DEVICE.default)
    recursive: bool = bool(parameters.RECURSIVE.default)
    live_mode_given: bool = field(default=False, repr=False, compare=False)
    output_dir_given: bool = field(default=False, repr=False, compare=False)
    model_given: bool = field(default=False, repr=False, compare=False)
    stems_given: bool = field(default=False, repr=False, compare=False)
    two_stem_given: bool = field(default=False, repr=False, compare=False)
    output_format_given: bool = field(default=False, repr=False, compare=False)
    bit_depth_given: bool = field(default=False, repr=False, compare=False)
    sample_rate_given: bool = field(default=False, repr=False, compare=False)
    mix_given: bool = field(default=False, repr=False, compare=False)
    device_given: bool = field(default=False, repr=False, compare=False)
    recursive_given: bool = field(default=False, repr=False, compare=False)


def parse(argv: list[str] | None = None) -> StemSeparatorArgs:
    """Parse and validate command-line arguments.

    Args:
        argv: Full argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`StemSeparatorArgs` record whose ``*_given`` fields say
        which settings the launcher gave.

    Raises:
        SystemExit: A value or the folder path is invalid.
    """
    raw = list(sys.argv if argv is None else argv)
    parser = argparse.ArgumentParser(
        description=(
            "Stem Separator — split tracks into stems (vocals, drums, bass, "
            "other, guitar, piano)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "folder_path",
        nargs="?",
        default=None,
        help="Path to the directory containing audio files.",
    )

    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--live",
        action="store_true",
        dest="live_mode",
        default=argparse.SUPPRESS,
        help="Live Update: write the separated stems to the output directory.",
    )
    mode_group.add_argument(
        "--dry",
        action="store_false",
        dest="live_mode",
        default=argparse.SUPPRESS,
        help="Dry Run: report the stems that would be written (default).",
    )

    parser.add_argument(
        "--start",
        action="store_true",
        dest="auto_start",
        default=False,
        help="Begin processing after the GUI launches.",
    )
    parser.add_argument(
        "--end",
        action="store_true",
        dest="auto_end",
        default=False,
        help="Close when processing completes.",
    )

    parser.add_argument(
        "--output-dir",
        dest="output_dir",
        default=argparse.SUPPRESS,
        help="Directory the per-track stem folders are written into.",
    )
    parser.add_argument(
        "--model",
        default=argparse.SUPPRESS,
        choices=list(parameters.MODEL.stored_values()),
        help=f"Demucs model. Default: {parameters.MODEL.default}.",
    )
    parser.add_argument(
        "--stems",
        type=_stems,
        default=argparse.SUPPRESS,
        metavar="LIST",
        help=(
            "Comma-separated stems to export. Default: every stem of the chosen model."
        ),
    )
    parser.add_argument(
        "--two-stem",
        action="store_true",
        dest="two_stem",
        default=argparse.SUPPRESS,
        help="Export two stems instead: vocals and instrumental.",
    )
    parser.add_argument(
        "--no-two-stem",
        action="store_false",
        dest="two_stem",
        default=argparse.SUPPRESS,
        help="Export the model's stems instead of two stems.",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        default=argparse.SUPPRESS,
        choices=list(parameters.FORMAT.stored_values()),
        help=(
            "Output format for the stems and mix. "
            f"Default: {parameters.FORMAT.default}."
        ),
    )
    parser.add_argument(
        "--bit-depth",
        dest="bit_depth",
        default=argparse.SUPPRESS,
        choices=list(parameters.BIT_DEPTH.stored_values()),
        help=f"Output bit depth. Default: {parameters.BIT_DEPTH.default}.",
    )
    parser.add_argument(
        "--sample-rate",
        dest="sample_rate",
        default=argparse.SUPPRESS,
        choices=list(parameters.SAMPLE_RATE.stored_values()),
        help=(
            "Output sample rate; source matches the input. "
            f"Default: {parameters.SAMPLE_RATE.default}."
        ),
    )
    parser.add_argument(
        "--mix",
        action="store_true",
        dest="mix",
        default=argparse.SUPPRESS,
        help="Also write the mix: the sum of the exported stems (mix.wav or mix.flac).",
    )
    parser.add_argument(
        "--no-mix",
        action="store_false",
        dest="mix",
        default=argparse.SUPPRESS,
        help="Do not write the optional mix.",
    )
    parser.add_argument(
        "--device",
        default=argparse.SUPPRESS,
        choices=list(parameters.DEVICE.stored_values()),
        help="Compute device. Default: auto (CUDA when usable).",
    )

    # Master Driver handshake flags
    parser.add_argument(
        "--clear-logs",
        action="store_true",
        dest="clear_logs",
        default=False,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-clear-logs",
        action="store_false",
        dest="clear_logs",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        dest="recursive",
        default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-recursive",
        action="store_false",
        dest="recursive",
        default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--parallel-run",
        action="store_true",
        dest="parallel_run",
        default=False,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-parallel-run",
        action="store_false",
        dest="parallel_run",
        help=argparse.SUPPRESS,
    )

    namespace, _unknown = parser.parse_known_args(raw[1:])
    defaults = StemSeparatorArgs()

    def _take(attr: str, default: object) -> tuple[Any, bool]:
        present = hasattr(namespace, attr)
        return (getattr(namespace, attr) if present else default), present

    args = StemSeparatorArgs(
        folder_path=_take("folder_path", None)[0],
        live_mode=_take("live_mode", False)[0],
        auto_start=_take("auto_start", False)[0],
        auto_end=_take("auto_end", False)[0],
        clear_logs=_take("clear_logs", False)[0],
        parallel_run=_take("parallel_run", False)[0],
    )
    args.live_mode_given = hasattr(namespace, "live_mode")
    values = (
        ("output_dir", "output_dir_given", defaults.output_dir),
        ("model", "model_given", defaults.model),
        ("stems", "stems_given", defaults.stems),
        ("two_stem", "two_stem_given", defaults.two_stem),
        ("output_format", "output_format_given", defaults.output_format),
        ("bit_depth", "bit_depth_given", defaults.bit_depth),
        ("sample_rate", "sample_rate_given", defaults.sample_rate),
        ("mix", "mix_given", defaults.mix),
        ("device", "device_given", defaults.device),
        ("recursive", "recursive_given", defaults.recursive),
    )
    for attr, given_attr, default in values:
        value, given = _take(attr, default)
        setattr(args, attr, value)
        setattr(args, given_attr, given)

    if args.stems is not None:
        effective_model = args.model if args.model_given else prefs.load_model()
        effective_two_stem = (
            bool(args.two_stem) if args.two_stem_given else prefs.load_two_stem()
        )
        try:
            normalise_stems(
                args.stems, model=effective_model, two_stem=effective_two_stem
            )
        except ValueError as exc:
            parser.error(str(exc))

    errors: list[str] = []
    if args.folder_path:
        errors.extend(validate_folder_path(str(args.folder_path)))
    if errors:
        parser.error("\n".join(errors))

    return args
