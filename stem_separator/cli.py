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

Changed in 4.1.0: defaults, choices and saved keys come from the shared
parameter definition, an omitted option uses the saved preference from the
window, and an explicit flag overrides that preference for this run only and
is never saved.  ``--output-dir`` is optional at the syntax level but fails
clearly when neither the flag nor a saved folder gives a destination (W4-5).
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
from stem_separator.core import parameters
from stem_separator.core.models import (
    StemSeparationParams,
    normalise_stems,
    saved_stem_choice,
    split_stem_list,
)
from stem_separator.utils import config as prefs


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
    default="",
    type=click.Path(file_okay=False),
    help=(
        "Directory the per-track stem folders are written into. Omitting the "
        "flag uses the saved setting."
    ),
)
@click.option(
    "--model",
    type=click.Choice(parameters.MODEL.stored_values()),
    default=str(parameters.MODEL.default),
    show_default=True,
    help="Demucs model. Omitting the flag uses the saved setting.",
)
@click.option(
    "--stems",
    callback=_parse_stems,
    default=None,
    metavar="LIST",
    help=(
        "Comma-separated stems to export. Omitting the flag uses the saved "
        "stem selection, or every stem of the model when none is saved."
    ),
)
@click.option(
    "--two-stem/--no-two-stem",
    "two_stem",
    default=bool(parameters.TWO_STEM.default),
    show_default=True,
    help=(
        "Export two stems instead: vocals and instrumental (the other stems "
        "summed). Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(parameters.FORMAT.stored_values()),
    default=str(parameters.FORMAT.default),
    show_default=True,
    help=(
        "Output format for the stems and the mix. Omitting the flag uses the "
        "saved setting."
    ),
)
@click.option(
    "--bit-depth",
    type=click.Choice(parameters.BIT_DEPTH.stored_values()),
    default=str(parameters.BIT_DEPTH.default),
    show_default=True,
    help=(
        "Output bit depth; 'source' matches the input file. Omitting the flag "
        "uses the saved setting."
    ),
)
@click.option(
    "--sample-rate",
    type=click.Choice(parameters.SAMPLE_RATE.stored_values()),
    default=str(parameters.SAMPLE_RATE.default),
    show_default=True,
    help=(
        "Output sample rate; 'source' matches the input, else the model's "
        "44.1 kHz. Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--mix/--no-mix",
    default=bool(parameters.MIX.default),
    show_default=True,
    help=(
        "Also write the mix: the sum of the exported stems. Omitting the flag "
        "uses the saved setting."
    ),
)
@click.option(
    "--device",
    type=click.Choice(parameters.DEVICE.stored_values()),
    default=str(parameters.DEVICE.default),
    show_default=True,
    help=(
        "Compute device; auto uses CUDA when torch reports it usable. "
        "Omitting the flag uses the saved setting."
    ),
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
    from click.core import ParameterSource

    from stem_separator.core.file_processor import run_stem_separation

    ctx = click.get_current_context()

    def _omitted(name: str) -> bool:
        return ctx.get_parameter_source(name) is ParameterSource.DEFAULT

    if _omitted("output_dir"):
        output_dir = prefs.load_output_dir()
    if _omitted("model"):
        model = prefs.load_model()
    if _omitted("two_stem"):
        two_stem = prefs.load_two_stem()
    if _omitted("output_format"):
        output_format = prefs.load_format()
    if _omitted("bit_depth"):
        bit_depth = prefs.load_bit_depth()
    if _omitted("sample_rate"):
        sample_rate = prefs.load_sample_rate()
    if _omitted("mix"):
        mix = prefs.load_mix()
    if _omitted("device"):
        device = prefs.load_device()
    if _omitted("recursive"):
        recursive = prefs.load_recursive()

    if not output_dir.strip():
        raise click.UsageError(
            "--output-dir is required when no output folder is saved."
        )

    try:
        if stems is None:
            selected = saved_stem_choice(
                prefs.load_stems(), model=model, two_stem=two_stem
            )
        else:
            selected = normalise_stems(stems, model=model, two_stem=two_stem)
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
