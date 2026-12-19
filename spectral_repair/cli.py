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
from spectral_repair.core.file_processor import (
    OPERATIONS,
    RepairSettings,
    parse_band,
    run_spectral_repair,
)
from spectral_repair.core.ops import HEAL_METHODS
from spectral_repair.core.stft import DEFAULT_HOP_LENGTH, DEFAULT_N_FFT


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--op",
    "operation",
    type=click.Choice(OPERATIONS),
    default="attenuate",
    show_default=True,
    help="The repair to apply.",
)
@click.option(
    "--band",
    default="50-60",
    show_default=True,
    help="The selection's frequency band in hertz, written LOW-HIGH.",
)
@click.option(
    "--db",
    "attenuation_db",
    default=-12.0,
    type=float,
    show_default=True,
    help="How much the band is lowered by --op attenuate.",
)
@click.option(
    "--start",
    "start_s",
    default=0.0,
    type=click.FloatRange(min=0.0),
    show_default=True,
    help="Where the selection starts, in seconds.",
)
@click.option(
    "--end",
    "end_s",
    default=0.0,
    type=click.FloatRange(min=0.0),
    show_default=True,
    help="Where the selection ends, in seconds (0 = to the end).",
)
@click.option(
    "--method",
    type=click.Choice(HEAL_METHODS),
    default="interpolate",
    show_default=True,
    help="Fill method for --op heal: interpolate, spectral or harmonic.",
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
    default=DEFAULT_N_FFT,
    type=click.IntRange(min=256, max=16384),
    show_default=True,
    help="FFT window size in samples.",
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
    try:
        low_hz, high_hz = parse_band(band)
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
