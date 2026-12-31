"""cli.py — ``audiosuite join``: join a folder's segments into one file.

Changed in 2.5.0: new module (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E5).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 4.1.0: defaults, bounds and steps come from the shared parameter
definition, every slider is checked through ``slider_value_error``, and an
omitted option uses the saved preference from the window.  An explicit flag
overrides that preference for this run only and is never saved (W4-4).
"""

from __future__ import annotations

import json as _json
from pathlib import Path

import click

from audio_joiner.core import parameters
from audio_joiner.core.join import available_order, run_join
from audio_joiner.core.models import JoinSettings
from audio_joiner.utils import config as prefs
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_json,
    _run_tool,
    cli,
    finish_run,
)
from audio_suite_shared.parameter_spec import ParameterSpec, slider_value_error


def _slider_callback(spec: ParameterSpec) -> object:
    """Return a Click callback that refuses a bad shared slider value."""

    def _validate(ctx: click.Context, param: click.Parameter, value: object) -> object:
        error = slider_value_error(spec, value)
        if error:
            raise click.BadParameter(error, ctx=ctx, param=param)
        return value

    return _validate


@cli.command()
@_opt_dir
@_opt_json
@click.option(
    "--order",
    default=str(parameters.ORDER.default),
    help=(
        "Comma-separated file names inside DIRECTORY, in join order. A name "
        "may itself contain a comma. Default: every supported file, sorted "
        "by name. Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--output",
    default=str(parameters.OUTPUT.default),
    type=click.Path(file_okay=True, dir_okay=False),
    help=(
        "File the join is written to (default: <first segment>_joined<ext>). "
        "Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--gap-ms",
    default=int(parameters.GAP.default),
    show_default=True,
    type=int,
    callback=_slider_callback(parameters.GAP),
    help=(
        "Silence inserted at every boundary, in ms (0 to 10000 in steps of "
        "100). Omitting the flag uses the saved setting, or 0 when none is "
        "saved."
    ),
)
@click.option(
    "--crossfade-ms",
    default=int(parameters.CROSSFADE.default),
    show_default=True,
    type=int,
    callback=_slider_callback(parameters.CROSSFADE),
    help=(
        "Equal-power overlap at every boundary, in ms (0 to 10000 in steps "
        "of 100). Omitting the flag uses the saved setting, or 0 when none is "
        "saved."
    ),
)
@click.option(
    "--copy/--no-copy",
    "copy_when_compatible",
    default=bool(parameters.COPY.default),
    show_default=True,
    help=(
        "Stream-copy when every segment already matches the first file. "
        "Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--dry/--live",
    "dry_run",
    default=False,
    help="Report the plan without writing the joined file.",
)
def join(
    directory: str,
    json: bool,
    order: str,
    output: str,
    gap_ms: int,
    crossfade_ms: int,
    copy_when_compatible: bool,
    dry_run: bool,
) -> None:
    """Join the segments in DIRECTORY into one file.

    A straight join is a stream copy when every segment shares the first
    file's codec and stream parameters, so nothing is re-encoded; otherwise
    every segment is re-encoded to the first file's rate and channel count and
    the run report says so.  ``--gap-ms`` inserts silence at each boundary and
    ``--crossfade-ms`` overlaps them with an equal-power fade; a run may ask
    for one or the other, never both.  The joined file carries the first
    segment's tags.

    Use --dry to see the planned length without writing anything, and --json
    for the machine-readable summary.
    """
    from click.core import ParameterSource

    ctx = click.get_current_context()
    # A flag the user did not pass means "what the window last used", not a
    # second default written here: the window and a headless run must let the
    # same segments through the same settings.
    if ctx.get_parameter_source("order") is ParameterSource.DEFAULT:
        order = prefs.load_order()
        if order:
            order = ",".join(available_order(Path(directory), order))
    if ctx.get_parameter_source("output") is ParameterSource.DEFAULT:
        output = prefs.load_output()
    if ctx.get_parameter_source("gap_ms") is ParameterSource.DEFAULT:
        gap_ms = int(float(prefs.load_gap_ms()))
    if ctx.get_parameter_source("crossfade_ms") is ParameterSource.DEFAULT:
        crossfade_ms = int(float(prefs.load_crossfade_ms()))
    if ctx.get_parameter_source("copy_when_compatible") is ParameterSource.DEFAULT:
        copy_when_compatible = prefs.load_copy()

    for spec, value, hint in (
        (parameters.GAP, gap_ms, "'--gap-ms'"),
        (parameters.CROSSFADE, crossfade_ms, "'--crossfade-ms'"),
    ):
        error = slider_value_error(spec, value)
        if error:
            raise click.BadParameter(error, param_hint=hint)

    if gap_ms and crossfade_ms:
        raise click.UsageError(
            "Set a crossfade or a gap, not both: they describe the same "
            "boundary two ways."
        )
    settings = JoinSettings(
        gap_ms=gap_ms,
        crossfade_ms=crossfade_ms,
        copy_when_compatible=copy_when_compatible,
    )
    failures: list[str] = []

    def _on_error(message: str) -> None:
        """Record a run that could not start, so the exit status says so."""
        failures.append(message)
        _echo(f"  ERROR: {message}", err=True)

    result = _run_tool(
        "audio joiner",
        run_join,
        directory=directory,
        order=order,
        output=output,
        settings=settings,
        dry_run=dry_run,
        on_error=_on_error,
    )
    # A run that never started wrote nothing: it counts as the one failed item
    # so the shared exit contract (`finish_run`) reports 1, not a clean 0.
    if failures and result.errors == 0:
        result.errors = 1

    if json:
        payload = result.to_payload("join", dry_run=dry_run)
        _echo(_json.dumps(payload, indent=2, default=str), required=True)
    else:
        duration_ms = result.extra.get("duration_ms", 0)
        minutes, rest = divmod(int(duration_ms), 60_000)
        seconds, millis = divmod(rest, 1000)
        _echo(
            f"\n  Segments: {result.extra.get('segments', 0)}"
            f"  Length: {minutes:02d}:{seconds:02d}.{millis:03d}"
            f"  Errors: {result.errors}"
        )
        _echo(f"  Output: {result.extra.get('output', '')}")
    finish_run(result)
