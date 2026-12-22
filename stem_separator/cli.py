"""CLI command for the Stem Separator.

Changed in 2.0.0: initial version, registering ``audiosuite stems`` (Sprint 6,
Item 6.1).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.2.0: the command offers the shared ``--recursive/--no-recursive``
pair, so a whole tree is separated in one pass.

Changed in 3.7.0: adds ``--two-stem``, ``--format``, ``--bit-depth`` and
``--sample-rate``; ``--stems`` now defaults to every stem of the chosen model
and is validated against that model or two-stem mode (WP-6).
"""

from __future__ import annotations

import json as _json_mod

import click

from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _opt_recursive,
    _run_tool,
    cli,
    finish_run,
)
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    DEFAULT_BIT_DEPTH,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_SAMPLE_RATE,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    StemSeparationParams,
    normalise_stems,
    split_stem_list,
)


def _parse_stems(
    _ctx: click.Context, _param: click.Parameter, value: str | None
) -> tuple[str, ...] | None:
    """Turn ``--stems vocals,bass`` into a tuple; the model check runs later."""
    if value is None:
        return None
    names = split_stem_list(value)
    if not names:
        raise click.BadParameter("choose at least one stem name")
    return names


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@_opt_recursive
@click.option(
    "--output-dir",
    required=True,
    type=click.Path(file_okay=False),
    help="Directory the per-track stem folders are written into.",
)
@click.option(
    "--model",
    type=click.Choice(MODEL_CHOICES),
    default=DEFAULT_MODEL,
    show_default=True,
    help="Demucs model.",
)
@click.option(
    "--stems",
    callback=_parse_stems,
    default=None,
    metavar="LIST",
    help="Comma-separated stems to export (default: every stem of the model).",
)
@click.option(
    "--two-stem",
    is_flag=True,
    default=False,
    help="Export two stems instead: vocals and instrumental (the other stems summed).",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(OUTPUT_FORMATS),
    default=DEFAULT_FORMAT,
    show_default=True,
    help="Output format for the stems and the mix.",
)
@click.option(
    "--bit-depth",
    type=click.Choice(BIT_DEPTH_CHOICES),
    default=DEFAULT_BIT_DEPTH,
    show_default=True,
    help="Output bit depth; 'source' matches the input file.",
)
@click.option(
    "--sample-rate",
    type=click.Choice(SAMPLE_RATE_CHOICES),
    default=DEFAULT_SAMPLE_RATE,
    show_default=True,
    help="Output sample rate; 'source' matches the input, else the model's 44.1 kHz.",
)
@click.option(
    "--mix/--no-mix",
    default=False,
    help="Also write the mix: the sum of the exported stems.",
)
@click.option(
    "--device",
    type=click.Choice(["auto", "cpu", "cuda"]),
    default="auto",
    show_default=True,
    help="Compute device; auto uses CUDA when torch reports it usable.",
)
def stems(
    directory: str,
    dry_run: bool,
    json: bool,
    output_dir: str,
    model: str,
    stems: tuple[str, ...] | None,
    two_stem: bool,
    output_format: str,
    bit_depth: str,
    sample_rate: str,
    mix: bool,
    device: str,
    recursive: bool,
) -> None:
    """Separate audio files into stems with Demucs (four or six stems, or two-stem)."""
    from stem_separator.core.file_processor import run_stem_separation

    try:
        selected = (
            normalise_stems(stems, model=model, two_stem=two_stem)
            if stems is not None
            else ()
        )
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="'--stems'") from exc

    params = StemSeparationParams(
        output_dir=output_dir,
        stems=selected,
        model=model,
        write_mix=mix,
        device=device,
        dry_run=dry_run,
        two_stem=two_stem,
        output_format=output_format,
        bit_depth=bit_depth,
        sample_rate=sample_rate,
    )

    result = _run_tool(
        "Stem Separator",
        run_stem_separation,
        dir_path=directory,
        params=params,
        recursive=recursive,
    )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("stems", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        separated = result.extra.get("separated", 0)
        written = result.extra.get("files_written", 0)
        _echo(
            f"  Summary: {result.processed} files, {separated} separated into "
            f"{written} stem file(s), {result.skipped} skipped, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
        _echo(f"  Output:  {result.extra.get('output_dir', output_dir)}")
    finish_run(result)
