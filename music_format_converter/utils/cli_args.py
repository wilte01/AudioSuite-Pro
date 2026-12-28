"""
cli_args.py — CLI argument parser for Music Format Converter.

Positional + named-flag layout:
    argv[1]           - input folder path
    argv[2]           - output format (e.g. 'mp3', '.flac')
    --start           - auto-start processing
    --end/--no-end    - auto-end
    --dry / --live    - run mode
    --quality VALUE   - 'highest' | 'high' | 'medium' | 'low'
    --sample-rate VALUE - 'source' | '44100' | '48000' | ... | '192000'
    --bit-depth VALUE - 'auto' | '16' | '24' | '32' | 'float'
    --delete-originals
    --output-dir PATH
    --normalize-mp3            - losslessly adjust MP3 output to target LUFS
    --target-lufs VALUE        - target loudness (default -16.0)
    --dither / --no-dither     - TPDF dither on bit-depth reduction (default on)
    --bitrate N                - explicit bitrate in kbps for lossy output
    --rate-mode MODE           - 'auto' | 'vbr' | 'cbr'
    --resampler ENGINE         - 'soxr' | 'swr'
    --copy / --no-copy         - remux without re-encoding when possible
    --overwrite RULE           - 'replace' | 'skip' | 'rename'
    display-only flags: --clear-logs|--no-clear-logs,
                        --parallel-run|--no-parallel-run

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

Changed in 3.4.0: the validator and parser read ``QUALITY_PRESETS`` from the
core, so the accepted qualities cannot drift from the window or card.
Changed in 3.6.0: adds the WP-4 encoding options and validates them through
the shared ``EncodingOptions`` set (WP-4).
Changed in 4.1.0: accepts only ``ALL_OUTPUT_FORMATS`` as the positional output
format, excluding unsupported outputs (parameter-consistency audit).
"""

import os
import sys
from dataclasses import dataclass, field
from typing import Optional

from audio_suite_shared.cli_dataclasses import BaseCLIArgs
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    mode_flag_given,
    print_tool_usage_error,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.parameter_spec import slider_value_error

from ..core.encoding_options import (
    BIT_DEPTH_PRESETS,
    QUALITY_PRESETS,
    SAMPLE_RATE_PRESETS,
    EncodingOptions,
    parse_bitrate,
    validation_errors,
)
from ..core.parameters import (
    BIT_DEPTH,
    CARD_OVERWRITE,
    DITHER,
    QUALITY,
    RATE_MODE,
    RESAMPLER,
    SAMPLE_RATE,
    TARGET_LUFS,
)

# Byte-exact per-tool handshake subset: the pre-change ladder handled --start
# but had no --no-start branch (that token skipped the loop), mirrored here so
# "--start --no-start" keeps raising auto_start as before.
ACCEPTED_HANDSHAKE = frozenset(
    {
        "--live",
        "--dry",
        "--start",
        "--end",
        "--no-end",
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
    }
)


@dataclass
class ConverterArgs(BaseCLIArgs):
    """CLI arguments for Music Format Converter."""

    output_format: Optional[str] = None
    quality: Optional[str] = None
    sample_rate: Optional[str] = None
    bit_depth: Optional[str] = None
    delete_originals: bool = False
    output_dir: Optional[str] = None
    normalize_mp3: bool = False
    target_lufs: float = float(TARGET_LUFS.default)
    dither: Optional[bool] = None
    """Tri-state: None = flag absent, so the GUI default (dither on) stands.
    Only an explicit --no-dither resolves to False."""
    bitrate_kbps: Optional[str] = None
    rate_mode: Optional[str] = None
    resampler: Optional[str] = None
    copy: Optional[bool] = None
    """Tri-state: None = flag absent; an explicit --copy/--no-copy wins."""
    overwrite: Optional[str] = None
    clear_logs: bool = False  # Display only — driver-owned orchestration flag
    parallel_run: bool = False  # Display only — driver-owned orchestration flag
    target_lufs_given: bool = field(default=False, repr=False, compare=False)
    mode_given: bool = field(default=False, repr=False, compare=False)


def validate_args(args: ConverterArgs) -> list[str]:
    """Validate CLI arguments and return list of errors."""
    errors = []
    if args.folder_path:
        if not os.path.exists(args.folder_path):
            errors.append(f"Folder path does not exist: {args.folder_path}")
        elif not os.path.isdir(args.folder_path):
            errors.append(f"Path is not a directory: {args.folder_path}")
    valid_format = ""
    if args.output_format:
        from music_format_converter.core.formats import ALL_OUTPUT_FORMATS

        if args.output_format not in ALL_OUTPUT_FORMATS:
            errors.append(
                f"Invalid output format: {args.output_format}. "
                f"Valid formats: {', '.join(ALL_OUTPUT_FORMATS)}"
            )
        else:
            valid_format = args.output_format
    if args.quality and args.quality not in QUALITY_PRESETS:
        errors.append(f"Invalid quality: {args.quality}.")
    if args.sample_rate and args.sample_rate not in SAMPLE_RATE_PRESETS:
        errors.append(
            f"Invalid sample rate: {args.sample_rate}. "
            f"Valid: {', '.join(SAMPLE_RATE_PRESETS)}"
        )
    if args.bit_depth and args.bit_depth not in BIT_DEPTH_PRESETS:
        errors.append(
            f"Invalid bit depth: {args.bit_depth}. "
            f"Valid: {', '.join(BIT_DEPTH_PRESETS)}"
        )
    try:
        bitrate = parse_bitrate(args.bitrate_kbps)
    except ValueError as exc:
        errors.append(str(exc))
        bitrate = None
    options = EncodingOptions(
        quality=(
            args.quality if args.quality in QUALITY_PRESETS else str(QUALITY.default)
        ),
        bitrate_kbps=bitrate,
        rate_mode=args.rate_mode if args.rate_mode else str(RATE_MODE.default),
        resampler=args.resampler if args.resampler else str(RESAMPLER.default),
        copy=bool(args.copy),
        overwrite=(args.overwrite if args.overwrite else str(CARD_OVERWRITE.default)),
        sample_rate=(
            args.sample_rate
            if args.sample_rate in SAMPLE_RATE_PRESETS
            else str(SAMPLE_RATE.default)
        ),
        bit_depth=(
            args.bit_depth
            if args.bit_depth in BIT_DEPTH_PRESETS
            else str(BIT_DEPTH.default)
        ),
        dither=bool(DITHER.default) if args.dither is None else args.dither,
    )
    for message in validation_errors(options, valid_format):
        if message not in errors:
            errors.append(message)
    lufs_error = slider_value_error(TARGET_LUFS, args.target_lufs)
    if lufs_error:
        errors.append(lufs_error)
    if args.output_dir:
        if not os.path.exists(args.output_dir):
            errors.append(f"Output directory does not exist: {args.output_dir}")
        elif not os.path.isdir(args.output_dir):
            errors.append(f"Output path is not a directory: {args.output_dir}")
    return errors


def parse(argv: list[str] | None = None) -> ConverterArgs:
    if argv is None:
        argv = sys.argv
    args = ConverterArgs()
    if len(argv) < 2:
        return args
    args.folder_path = argv[1]
    i = 2
    if len(argv) > 2 and not argv[2].startswith("-"):
        # Positional output-format slot: only occupies argv[2] when it's
        # not itself a flag, so a flag in this position (e.g. no format
        # given) still reaches the flag-parsing loop below.
        fmt = argv[2].lower().replace(".", "")
        from music_format_converter.core.formats import ALL_OUTPUT_FORMATS

        if fmt in ALL_OUTPUT_FORMATS:
            args.output_format = fmt
        i = 3
    while i < len(argv):
        arg = argv[i]
        if consume_handshake_token(arg, args, accepted=ACCEPTED_HANDSHAKE) is True:
            i += 1
        elif arg == "--quality" and i + 1 < len(argv):
            q = argv[i + 1].lower()
            if q in QUALITY_PRESETS:
                args.quality = q
            i += 2
        elif arg == "--sample-rate" and i + 1 < len(argv):
            sr = argv[i + 1].lower()
            if sr in SAMPLE_RATE_PRESETS:
                args.sample_rate = sr
            i += 2
        elif arg == "--bit-depth" and i + 1 < len(argv):
            bd = argv[i + 1].lower()
            if bd in BIT_DEPTH_PRESETS:
                args.bit_depth = bd
            i += 2
        elif arg == "--delete-originals":
            args.delete_originals = True
            i += 1
        elif arg == "--output-dir" and i + 1 < len(argv):
            args.output_dir = argv[i + 1]
            i += 2
        elif arg == "--normalize-mp3":
            args.normalize_mp3 = True
            i += 1
        elif arg == "--target-lufs" and i + 1 < len(argv):
            try:
                args.target_lufs = float(argv[i + 1])
                args.target_lufs_given = True
            except ValueError:
                pass
            i += 2
        elif arg == "--dither":
            args.dither = True
            i += 1
        elif arg == "--no-dither":
            args.dither = False
            i += 1
        elif arg == "--bitrate" and i + 1 < len(argv):
            args.bitrate_kbps = argv[i + 1]
            i += 2
        elif arg == "--rate-mode" and i + 1 < len(argv):
            args.rate_mode = argv[i + 1].lower()
            i += 2
        elif arg == "--resampler" and i + 1 < len(argv):
            args.resampler = argv[i + 1].lower()
            i += 2
        elif arg == "--copy":
            args.copy = True
            i += 1
        elif arg == "--no-copy":
            args.copy = False
            i += 1
        elif arg == "--overwrite" and i + 1 < len(argv):
            args.overwrite = argv[i + 1].lower()
            i += 2
        else:
            i += 1
    args.mode_given = mode_flag_given(argv)
    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("Music Format Converter", error)
        raise SystemExit(1)
    return args
