"""CLI command for Music Format Converter.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 1.4.1: an unknown ``--preset`` or an unsupported ``--format``
raises ``click.UsageError`` (exit 2) instead of exiting 1 after an echo, so
``--json`` gets the schema's error document (PLAN D91).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 3.5.1: an empty ``--quality`` value is refused like any other
unsupported value instead of silently selecting highest.
Changed in 3.6.0: adds ``--bitrate``, ``--rate-mode``, ``--resampler``,
``--copy/--no-copy`` and ``--overwrite``, validated through the shared
``EncodingOptions`` set (WP-4).
Changed in 4.1.0: validates ``--format`` against the shared
``ALL_OUTPUT_FORMATS`` list, excluding unsupported outputs
(parameter-consistency audit).

Changed in 4.1.0: ``--format`` defaults to the shared ``mp3`` default and
``--target-lufs`` validates the slider bounds and half-point step, matching
the window and card (parameter-consistency audit).
"""

from __future__ import annotations

import json as _json_mod

import click

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _run_tool,
    cli,
    finish_run,
)
from audio_suite_shared.parameter_spec import ParameterSpec, slider_value_error
from audio_suite_shared.suite_config import list_presets, load_preset
from music_format_converter.core.encoding_options import (
    EncodingOptions,
    parse_bitrate,
    validation_errors,
)
from music_format_converter.core.parameters import (
    BIT_DEPTH,
    CARD_OVERWRITE,
    COPY_STREAM,
    DELETE_ORIGINALS,
    DITHER,
    NORMALIZE_MP3,
    OUTPUT_FORMAT,
    QUALITY,
    RATE_MODE,
    RESAMPLER,
    SAMPLE_RATE,
    TARGET_LUFS,
)


def _choice_values(spec: ParameterSpec) -> tuple[str, ...]:
    """Return a choice specification's stored values for Click."""
    return tuple(choice.stored for choice in spec.choices)


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--format", "output_format", default=OUTPUT_FORMAT.default, help="Output format."
)
@click.option(
    "--quality",
    default=str(QUALITY.default),
    help="Encoding quality: highest, high, medium or low.",
)
@click.option(
    "--sample-rate",
    default=str(SAMPLE_RATE.default),
    type=click.Choice(_choice_values(SAMPLE_RATE)),
    help="Output sample rate (source keeps the input's rate; SPX allows only source).",
)
@click.option(
    "--bit-depth",
    default=str(BIT_DEPTH.default),
    type=click.Choice(_choice_values(BIT_DEPTH)),
    help="Bit depth for WAV output (auto preserves the source depth).",
)
@click.option("--output-dir", default=None, type=click.Path(), help="Output directory.")
@click.option(
    "--normalize-mp3/--no-normalize-mp3",
    default=bool(NORMALIZE_MP3.default),
    help=(
        "Losslessly adjust MP3 output to a target loudness "
        f"(default {TARGET_LUFS.default} LUFS)."
    ),
)
@click.option(
    "--target-lufs",
    default=float(TARGET_LUFS.default),
    type=float,
    help="Target integrated loudness in LUFS when --normalize-mp3 is set.",
)
@click.option(
    "--delete-originals/--keep-originals", default=bool(DELETE_ORIGINALS.default)
)
@click.option(
    "--dither/--no-dither",
    default=bool(DITHER.default),
    show_default=True,
    help=(
        "Apply TPDF dither when the output depth is lower than the source "
        "(WAV/AIFF). Clear only for bit-identical legacy output."
    ),
)
@click.option(
    "--bitrate",
    "bitrate_kbps",
    default=None,
    type=int,
    help="Explicit bitrate in kbps for lossy output (overrides the preset).",
)
@click.option(
    "--rate-mode",
    default=str(RATE_MODE.default),
    type=click.Choice(_choice_values(RATE_MODE)),
    help="Bitrate mode for lossy output: auto, vbr or cbr.",
)
@click.option(
    "--resampler",
    default=str(RESAMPLER.default),
    type=click.Choice(_choice_values(RESAMPLER)),
    help="Resampler used when the job changes the sample rate.",
)
@click.option(
    "--copy/--no-copy",
    default=bool(COPY_STREAM.default),
    help=(
        "Remux audio without re-encoding when the source codec fits the "
        "target container."
    ),
)
@click.option(
    "--overwrite",
    default=str(CARD_OVERWRITE.default),
    type=click.Choice(_choice_values(CARD_OVERWRITE)),
    help="What to do when an output file already exists: replace, skip or rename.",
)
@click.option("--preset", default=None, help="Load settings from a named preset.")
def convert(
    directory: str,
    dry_run: bool,
    json: bool,
    output_format: str,
    quality: str,
    sample_rate: str,
    bit_depth: str,
    output_dir: str | None,
    delete_originals: bool,
    preset: str | None,
    normalize_mp3: bool,
    target_lufs: float,
    dither: bool,
    bitrate_kbps: int | None,
    rate_mode: str,
    resampler: str,
    copy: bool,
    overwrite: str,
) -> None:
    """Convert audio files between formats."""
    from music_format_converter.core.file_processor import run_conversion
    from music_format_converter.core.formats import ALL_FORMATS, ALL_OUTPUT_FORMATS

    if preset:
        settings = load_preset("music_format_converter", preset)
        if settings is None:
            # A bad ``--preset`` value is a usage error, so JSON consumers get
            # the schema's error document rather than an empty stdout (D91).
            known = ", ".join(list_presets("music_format_converter"))
            raise click.UsageError(f"Unknown preset '{preset}'. Known: {known}")
        output_format = settings.get("output_format", output_format)
        quality = settings.get("quality_preset", quality)
        sample_rate = settings.get("sample_rate", sample_rate)
        bit_depth = settings.get("bit_depth", bit_depth)
        delete_originals = settings.get("delete_originals", delete_originals)
        dither = settings.get("dither", dither)
        bitrate_kbps = settings.get("bitrate_kbps", bitrate_kbps)
        rate_mode = settings.get("rate_mode", rate_mode)
        resampler = settings.get("resampler", resampler)
        copy = settings.get("copy_stream", copy)
        overwrite = settings.get("overwrite", overwrite)

    # Changed in 3.4.0: only the four named tiers are accepted, and low is low.
    # Changed in 3.5.1: an empty value is refused, not treated as highest.
    q = (quality or "").lower().strip()
    if q not in _choice_values(QUALITY):
        raise click.UsageError(
            f"Unsupported quality '{quality}'. "
            f"Choose one of: {', '.join(_choice_values(QUALITY))}"
        )
    quality = q

    if output_format not in ALL_OUTPUT_FORMATS:
        raise click.UsageError(
            f"Unsupported format '{output_format}'. "
            f"Supported: {', '.join(sorted(ALL_OUTPUT_FORMATS))}"
        )

    lufs_error = slider_value_error(TARGET_LUFS, target_lufs)
    if lufs_error:
        raise click.UsageError(lufs_error)

    try:
        parsed_bitrate = parse_bitrate(bitrate_kbps)
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc
    overwrite_rule = str(overwrite or CARD_OVERWRITE.default).strip().lower()
    if overwrite_rule == "ask":
        # A preset saved in the GUI stores the interactive default; the CLI
        # has no prompt, so it replaces just as the GUI does when no output
        # file exists.
        overwrite_rule = str(CARD_OVERWRITE.default)
    options = EncodingOptions(
        quality=quality,
        bitrate_kbps=parsed_bitrate,
        rate_mode=str(rate_mode or RATE_MODE.default).strip().lower(),
        resampler=str(resampler or RESAMPLER.default).strip().lower(),
        copy=bool(copy),
        overwrite=overwrite_rule,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        dither=dither,
    )
    option_errors = validation_errors(options, output_format)
    if option_errors:
        raise click.UsageError(option_errors[0])

    out_dir = output_dir or directory
    lossy = [f for f in ALL_FORMATS if f not in ("flac", "wav", "aiff", "aif")]

    with active_batch("music_format_converter", "file_delete"):
        result = _run_tool(
            "Music Format Converter",
            run_conversion,
            input_dir=directory,
            output_dir=out_dir,
            output_format=output_format,
            quality=options.quality,
            delete_originals=delete_originals,
            is_dry_run=dry_run,
            lossy_formats=lossy,
            sample_rate=options.sample_rate,
            bit_depth=options.bit_depth,
            normalize_mp3=normalize_mp3,
            target_lufs=float(target_lufs),
            dither=options.dither,
            bitrate_kbps=options.bitrate_kbps,
            rate_mode=options.rate_mode,
            resampler=options.resampler,
            copy=options.copy,
            overwrite=options.overwrite,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("convert", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        converted = result.extra.get("converted", 0)
        _echo(
            f"  Summary: {result.processed} files, {converted} converted, "
            f"{result.skipped} skipped, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
