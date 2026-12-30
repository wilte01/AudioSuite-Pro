"""CLI command for the Spectral Repair tool.

``audiosuite spectral <path>`` repeats one saved repair across a folder: the
selection is written once (``--op``, ``--band``, ``--db``, the time window) and
applied to every audio file, which is the plan's batch half of the editor
(F-M2 §3.1).  ``--dry`` measures and reports without writing, exactly as the
window's preview does.

The run is one undo batch: every file that is rewritten has its original bytes
stored first, so the Undo Tag Edits window restores the whole folder exactly.

Changed in 3.0.0: new command (F-M2 order #5).
Changed in 3.6.0: --method help names all three heal methods (WP-2).
Changed in 4.1.0: every option default, choice and bound comes from the shared
parameter definition (W4-2), and an out-of-range or off-step attenuation or
FFT size is refused through the shared slider validator.  An omitted option
uses the saved preference from the window; an explicit flag overrides it for
that run only.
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
from audio_suite_shared.parameter_spec import slider_value_error
from spectral_repair.core import parameters
from spectral_repair.core.file_processor import (
    RepairSettings,
    parse_band,
    run_spectral_repair,
)
from spectral_repair.core.stft import DEFAULT_HOP_LENGTH
from spectral_repair.utils import config as prefs


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--op",
    "operation",
    type=click.Choice(parameters.BATCH_OPERATIONS),
    default=parameters.DEFAULT_OPERATION,
    show_default=True,
    help=(
        "The repair to apply. Omitting the flag uses the saved setting; this "
        "value is the fallback."
    ),
)
@click.option(
    "--band",
    default=str(parameters.BAND.default),
    show_default=True,
    help=(
        "The selection's frequency band in hertz, written LOW-HIGH. Omitting "
        "the flag uses the saved setting; this value is the fallback."
    ),
)
@click.option(
    "--db",
    "attenuation_db",
    default=parameters.ATTENUATION.default,
    type=float,
    show_default=True,
    help=(
        "How much the band is lowered by --op attenuate (-60 to -1, steps of "
        "1). Omitting the flag uses the saved setting; this value is the "
        "fallback."
    ),
)
@click.option(
    "--start",
    "start_s",
    default=parameters.DEFAULT_START_S,
    type=click.FloatRange(min=0.0),
    show_default=True,
    help=(
        "Where the selection starts, in seconds. Omitting the flag uses the "
        "saved setting; this value is the fallback."
    ),
)
@click.option(
    "--end",
    "end_s",
    default=parameters.DEFAULT_END_S,
    type=click.FloatRange(min=0.0),
    show_default=True,
    help=(
        "Where the selection ends, in seconds (0 = to the end). Omitting the "
        "flag uses the saved setting; this value is the fallback."
    ),
)
@click.option(
    "--method",
    type=click.Choice(parameters.EDITOR_METHODS),
    default=parameters.DEFAULT_METHOD,
    show_default=True,
    help=(
        "Fill method for --op heal: interpolate, spectral or harmonic. "
        "Omitting the flag uses the saved setting; this value is the "
        "fallback."
    ),
)
@click.option(
    "--source",
    "source_path",
    default=None,
    type=click.Path(exists=True, dir_okay=False),
    help="Donor file --op replace copies the selected cells from.",
)
@click.option(
    "--n-fft",
    default=int(parameters.N_FFT.default),
    type=int,
    show_default=True,
    help=(
        "FFT window size in samples (256 to 16384, steps of 256). Omitting "
        "the flag uses the saved setting; this value is the fallback."
    ),
)
@click.option(
    "--hop-length",
    default=DEFAULT_HOP_LENGTH,
    type=click.IntRange(min=64, max=8192),
    show_default=True,
    help="Samples between successive frames.",
)
def spectral(
    directory: str,
    dry_run: bool,
    json: bool,
    operation: str,
    band: str,
    attenuation_db: float,
    start_s: float,
    end_s: float,
    method: str,
    source_path: str | None,
    n_fft: int,
    hop_length: int,
) -> None:
    """Repair each audio file's spectrogram over one saved selection."""
    from click.core import ParameterSource

    ctx = click.get_current_context()
    # A flag the user did not pass means "what the window last used", not a
    # second default written here: the window and a headless run must let the
    # same files through the same selection and bounds.
    if ctx.get_parameter_source("operation") is ParameterSource.DEFAULT:
        operation = prefs.load_operation()
    if ctx.get_parameter_source("band") is ParameterSource.DEFAULT:
        band = prefs.load_band()
    if ctx.get_parameter_source("attenuation_db") is ParameterSource.DEFAULT:
        attenuation_db = float(prefs.load_attenuation())
    if ctx.get_parameter_source("start_s") is ParameterSource.DEFAULT:
        start_s = float(prefs.load_start())
    if ctx.get_parameter_source("end_s") is ParameterSource.DEFAULT:
        end_s = float(prefs.load_end())
    if ctx.get_parameter_source("method") is ParameterSource.DEFAULT:
        method = prefs.load_method()
    if ctx.get_parameter_source("n_fft") is ParameterSource.DEFAULT:
        n_fft = int(prefs.load_n_fft())

    for spec, value, hint in (
        (parameters.ATTENUATION, attenuation_db, "'--db'"),
        (parameters.N_FFT, n_fft, "'--n-fft'"),
    ):
        problem = slider_value_error(spec, value)
        if problem:
            raise click.BadParameter(problem, param_hint=hint)
    try:
        low_hz, high_hz = parse_band(band)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="'--band'") from exc
    try:
        settings = RepairSettings(
            operation=operation,
            band_low_hz=low_hz,
            band_high_hz=high_hz,
            start_s=start_s,
            end_s=end_s,
            attenuation_db=attenuation_db,
            method=method,
            source_path=source_path or "",
            n_fft=n_fft,
            hop_length=hop_length,
        )
    except ValueError as exc:
        raise click.BadParameter(str(exc)) from exc

    with active_batch("spectral_repair", "spectral_edit"):
        result = _run_tool(
            "Spectral Repair",
            run_spectral_repair,
            dir_path=directory,
            settings=settings,
            is_dry_run=dry_run,
        )

    if json:
        _echo(
            _json_mod.dumps(
                result.to_payload(
                    "spectral",
                    dry_run=dry_run,
                    operation=settings.operation,
                    band_hz=[settings.band_low_hz, settings.band_high_hz],
                    attenuation_db=settings.attenuation_db,
                    method=settings.method,
                    repaired=int(result.extra.get("succeeded", 0)),
                    path=directory,
                ),
                indent=2,
            ),
            required=True,
        )
    else:
        repaired = int(result.extra.get("succeeded", 0))
        _echo(
            f"  Summary: {result.processed} files, {repaired} repaired, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
