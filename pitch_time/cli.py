"""cli.py — ``audiosuite pitchtime``: batch tempo and pitch transforms.

Changed in 2.7.0: new module (PLAN_2026-11-03_2.7.0_feature_wave_3.md F-S4).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 4.1.0: W4-12 derives the bounds and defaults from the shared
parameter definition, resolves omitted options from the shared saved store and
validates given values through the shared slider checks.
"""

from __future__ import annotations

import json as _json
from typing import Any

import click
from click.core import ParameterSource

from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_json,
    _run_tool,
    cli,
    finish_run,
)
from audio_suite_shared.exceptions import AudioConfigValueError
from pitch_time.core import parameters
from pitch_time.core.engine import run_pitch_time
from pitch_time.core.models import PitchTimeSettings
from pitch_time.utils import config as prefs


@cli.command()
@_opt_dir
@_opt_json
@click.option(
    "--rate",
    default=None,
    type=float,
    help=(
        "Tempo mode: playback speed factor. 1.25 plays a 1.000 s file in "
        f"0.800 s at the same pitch; {parameters.RATE.minimum:g}-"
        f"{parameters.RATE.maximum:g} in steps of {parameters.RATE.step:g}."
    ),
)
@click.option(
    "--semitones",
    default=None,
    type=float,
    help=(
        "Pitch mode: shift in semitones, length unchanged. 12 is an octave "
        f"up; {parameters.SEMITONES.minimum:g} to "
        f"{parameters.SEMITONES.maximum:g} in steps of "
        f"{parameters.SEMITONES.step:g}."
    ),
)
@click.option(
    "--dry/--live",
    "dry_run",
    default=False,
    help="Report the measured render without writing audio or tags.",
)
@click.pass_context
def pitchtime(
    ctx: click.Context,
    directory: str,
    json: bool,
    rate: float | None,
    semitones: float | None,
    dry_run: bool,
) -> None:
    """Change a folder's playback speed or pitch, file by file.

    Each file is written beside its source under a name that carries the
    setting (``song_tempo_1.25.wav``, ``song_pitch_-2st.wav``), so a run never
    replaces the audio it read.  The source's sample rate, channel count and,
    for a lossless container, its bit depth are kept, and its tags are copied
    onto the new file.  Omitted options use the saved Pitch / Time setting:
    --rate selects tempo mode and --semitones selects pitch mode; naming both
    is a usage error, and a given option overrides only that run without
    saving.  A setting that asks for no change skips every file and says so.

    Use --dry to read and measure without writing, and --json for the
    machine-readable summary.
    """
    rate_given = (
        rate is not None
        and ctx.get_parameter_source("rate") is not ParameterSource.DEFAULT
    )
    semitones_given = (
        semitones is not None
        and ctx.get_parameter_source("semitones") is not ParameterSource.DEFAULT
    )
    if rate_given and semitones_given:
        raise click.UsageError(
            "Set --rate or --semitones, not both: each one is a mode, and a "
            "run does one of them."
        )
    explicit: dict[str, Any] = {}
    given: set[str] = set()
    if rate_given:
        explicit["mode"] = parameters.MODE_TEMPO
        explicit["rate"] = rate
        given.update({"mode", "rate"})
    elif semitones_given:
        explicit["mode"] = parameters.MODE_PITCH
        explicit["semitones"] = semitones
        given.update({"mode", "semitones"})
    values, problem = prefs.resolve_run_settings(explicit, given)
    if problem:
        raise click.UsageError(problem)
    try:
        settings = PitchTimeSettings(
            mode=str(values["mode"]),
            rate=float(values["rate"]),
            semitones=float(values["semitones"]),
        )
    except (AudioConfigValueError, TypeError, ValueError) as exc:
        message = getattr(exc, "message", None) or str(exc)
        raise click.UsageError(message) from exc

    failures: list[str] = []

    def _on_error(message: str) -> None:
        """Record a run that could not start, so the exit status says so."""
        failures.append(message)
        _echo(f"  ERROR: {message}", err=True)

    result = _run_tool(
        "pitch / time",
        run_pitch_time,
        directory=directory,
        settings=settings,
        dry_run=dry_run,
        on_error=_on_error,
    )
    # A run that never started wrote nothing: it counts as the one failed item
    # so the shared exit contract reports 1, not a clean 0.
    if failures and result.errors == 0:
        result.errors = 1

    if json:
        payload = result.to_payload("pitchtime", dry_run=dry_run)
        _echo(_json.dumps(payload, indent=2, default=str), required=True)
    else:
        _echo(
            f"\n  Setting: {settings.description}"
            f"  Written: {result.extra.get('written', 0)}"
            f"  Skipped: {result.skipped}"
            f"  Errors: {result.errors}"
        )
    finish_run(result)
