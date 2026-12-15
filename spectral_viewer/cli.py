"""CLI command for the Spectral Viewer.

``audiosuite spectrogram <path>`` renders one PNG per audio file: the whole
file by default, or the window selected with ``--start``/``--end``. The command
is the batch/export path — the GUI shows one image at a time — and it honours
``--dry`` by printing the exact paths it would write and writing nothing, so a
Master Driver Dry Run cannot leave images behind.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1 / D42).

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 1.4.1: the pre-render failures (unreadable path, no audio files)
raise ``RunFailure`` so ``--json`` publishes the schema's error document
instead of an empty stdout, and still exits 1 (PLAN D91).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 3.4.0: the render loop comes from ``core.spectrogram.render_folder``,
shared with a Master Driver batch that has an export folder.
"""

from __future__ import annotations

import json as _json_mod
import sys
import time

import click

from audio_suite_shared.cli_base import RunFailure, _echo, _opt_dry_run, _opt_json, cli
from audio_suite_shared.cli_schema import build_payload
from spectral_viewer.core.spectrogram import (
    DEFAULT_CMAP,
    DEFAULT_DB_RANGE,
    DEFAULT_HOP_LENGTH,
    DEFAULT_N_FFT,
    iter_audio_files,
    render_folder,
)


@cli.command()
@click.argument("path", type=click.Path(exists=True, readable=True))
@_opt_dry_run
@_opt_json
@click.option(
    "--output-dir",
    default=None,
    type=click.Path(file_okay=False),
    help="Directory for the PNGs. Default: beside each source file.",
)
@click.option(
    "--n-fft",
    default=DEFAULT_N_FFT,
    type=click.IntRange(min=256, max=16384),
    help="FFT window size in samples.",
)
@click.option(
    "--hop-length",
    default=DEFAULT_HOP_LENGTH,
    type=click.IntRange(min=64, max=8192),
    help="Samples between successive frames.",
)
@click.option(
    "--start",
    default=0.0,
    type=click.FloatRange(min=0.0),
    help="Window start in seconds.",
)
@click.option(
    "--end",
    default=0.0,
    type=click.FloatRange(min=0.0),
    help="Window end in seconds (0 = to the end, capped at 600s).",
)
@click.option(
    "--max-freq",
    default=0.0,
    type=click.FloatRange(min=0.0),
    help="Highest frequency to show in Hz (0 = Nyquist).",
)
@click.option(
    "--db-range",
    default=DEFAULT_DB_RANGE,
    type=click.FloatRange(min=10.0, max=140.0),
    help="Colour floor in dB below the peak.",
)
@click.option("--cmap", default=DEFAULT_CMAP, help="Matplotlib colour map name.")
def spectrogram(
    path: str,
    dry_run: bool,
    json: bool,
    output_dir: str | None,
    n_fft: int,
    hop_length: int,
    start: float,
    end: float,
    max_freq: float,
    db_range: float,
    cmap: str,
) -> None:
    """Render FFT spectrograms for an audio file or a directory of them.

    Read-only with respect to the audio: nothing is retagged or re-encoded, and
    the only files ever written are the PNG images. ``--dry`` lists the images
    that would be written and writes none of them.
    """
    start_time = time.monotonic()
    try:
        sources = iter_audio_files(path)
    except OSError as exc:
        # Both failures happen before any payload exists, so ``--json`` used to
        # fail with an empty stdout.  Raising lets the group handler publish the
        # schema's error document while keeping exit 1 (PLAN D91).
        raise RunFailure(f"FATAL: {exc}") from exc

    if not sources:
        raise RunFailure(f"No supported audio files found in {path}")

    images: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    results = render_folder(
        path,
        output_dir,
        dry_run=dry_run,
        start=start,
        end=end,
        n_fft=n_fft,
        hop_length=hop_length,
        max_freq=max_freq,
        dynamic_range_db=db_range,
        cmap=cmap,
    )
    for result in results:
        # Progress lines go to stderr in JSON mode so stdout stays parseable.
        if result.status == "failed":
            errors.append({"source": result.source, "error": result.error})
            _echo(f"  [ERROR] {result.source}: {result.error}", err=True)
        elif result.status == "planned":
            _echo(f"  [DRY] would write {result.destination}", err=json)
            images.append(
                {
                    "source": result.source,
                    "output": result.destination,
                    "status": "planned",
                }
            )
        else:
            _echo(f"  [OK] {result.destination}", err=json)
            images.append(
                {
                    "source": result.source,
                    "output": result.destination,
                    "status": "written",
                }
            )

    elapsed = time.monotonic() - start_time
    written = sum(1 for image in images if image["status"] == "written")

    if json:
        # processed counts everything attempted — planned/written images plus
        # the files that failed — which is the shared schema's rule.
        _echo(
            _json_mod.dumps(
                build_payload(
                    "spectrogram",
                    dry_run=dry_run,
                    total=len(sources),
                    processed=len(images) + len(errors),
                    errors=len(errors),
                    duration_secs=elapsed,
                    log_entries=[],
                    path=path,
                    written=written,
                    images=images,
                    error_messages=errors,
                ),
                indent=2,
            ),
            required=True,
        )
    else:
        _echo("")
        _echo(
            f"  Summary: {len(images)} image(s)"
            + ("" if dry_run else f", {written} written")
            + f", {len(errors)} error(s) in {elapsed:.1f}s"
        )

    if errors:
        sys.exit(1)
