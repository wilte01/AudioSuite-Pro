"""
cli_args.py
Command-line argument parsing for the Stem Separator GUI.

Uses ``parse_known_args()`` so that extra arguments injected by GUI launchers
or test harnesses are silently discarded.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.2.0: the parser reads the driver's ``--recursive`` /
``--no-recursive`` pair, so the window mirrors the batch's scan scope.

Changed in 3.7.0: reads ``--two-stem``, ``--format``, ``--bit-depth`` and
``--sample-rate``, leaves ``--stems`` unset by default so a model exports
its own stems, and validates stem names against the selected model (WP-6).
"""

from __future__ import annotations

import argparse

from audio_suite_shared.cli_dataclasses import validate_folder_path
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    DEFAULT_BIT_DEPTH,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_SAMPLE_RATE,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
    normalise_stems,
    split_stem_list,
)


def _stems(value: str) -> tuple[str, ...]:
    """Split a comma-separated stem list; the model check runs after parsing."""
    names = split_stem_list(value)
    if not names:
        raise argparse.ArgumentTypeError(
            f"choose one or more of {', '.join(SIX_STEM_NAMES)}; got {value!r}"
        )
    return names


def parse() -> argparse.Namespace:
    """Parse and validate command-line arguments.

    Returns:
        A Namespace with attributes ``folder_path``, ``live_mode``,
        ``auto_start``, ``auto_end``, ``output_dir``, ``model``, ``stems``,
        ``two_stem``, ``output_format``, ``bit_depth``, ``sample_rate``,
        ``mix``, ``device``, ``recursive``, ``clear_logs`` and ``parallel_run``.

    Raises:
        SystemExit: A value or the folder path is invalid.
    """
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
        help="Live Update: write the separated stems to the output directory.",
    )
    mode_group.add_argument(
        "--dry",
        action="store_false",
        dest="live_mode",
        help="Dry Run: report the stems that would be written (default).",
    )
    parser.set_defaults(live_mode=False)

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
        default="",
        help="Directory the per-track stem folders are written into.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        choices=list(MODEL_CHOICES),
        help=f"Demucs model. Default: {DEFAULT_MODEL}.",
    )
    parser.add_argument(
        "--stems",
        type=_stems,
        default=None,
        metavar="LIST",
        help=(
            "Comma-separated stems to export. Default: every stem of the chosen model."
        ),
    )
    parser.add_argument(
        "--two-stem",
        action="store_true",
        dest="two_stem",
        default=False,
        help="Export two stems instead: vocals and instrumental.",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        default=DEFAULT_FORMAT,
        choices=list(OUTPUT_FORMATS),
        help=f"Output format for the stems and mix. Default: {DEFAULT_FORMAT}.",
    )
    parser.add_argument(
        "--bit-depth",
        dest="bit_depth",
        default=DEFAULT_BIT_DEPTH,
        choices=list(BIT_DEPTH_CHOICES),
        help=f"Output bit depth. Default: {DEFAULT_BIT_DEPTH}.",
    )
    parser.add_argument(
        "--sample-rate",
        dest="sample_rate",
        default=DEFAULT_SAMPLE_RATE,
        choices=list(SAMPLE_RATE_CHOICES),
        help=(
            "Output sample rate; source matches the input. "
            f"Default: {DEFAULT_SAMPLE_RATE}."
        ),
    )
    parser.add_argument(
        "--mix",
        action="store_true",
        dest="mix",
        default=False,
        help="Also write the mix: the sum of the exported stems (mix.wav or mix.flac).",
    )
    parser.add_argument(
        "--device",
        default="auto",
        choices=["auto", "cpu", "cuda"],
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
        default=DEFAULT_RECURSIVE_SCAN,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-recursive",
        action="store_false",
        dest="recursive",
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

    args, _unknown = parser.parse_known_args()

    if args.stems is not None:
        try:
            normalise_stems(args.stems, model=args.model, two_stem=args.two_stem)
        except ValueError as exc:
            parser.error(str(exc))

    errors: list[str] = []
    if args.folder_path:
        errors.extend(validate_folder_path(args.folder_path))
    if errors:
        parser.error("\n".join(errors))

    return args
