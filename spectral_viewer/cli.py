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
Changed in 4.1.0: defaults and choices come from the shared parameter
definition, omitted flags use the saved window/card values, explicit flags
override them for this run only, and off-step slider values are refused
(PLAN_2026-12-26_parameter_consistency.md W4-7).
"""

from __future__ import annotations

import json as _json_mod
import sys
import time
from typing import Any

import click

from audio_suite_shared.cli_base import (
    RunFailure,
    _echo,
    _opt_dry_run,
    _opt_json,
    cli,
    slider_option_callback,
)
from audio_suite_shared.cli_schema import build_payload
from spectral_viewer.core import parameters
from spectral_viewer.core.spectrogram import (
    DEFAULT_HOP_LENGTH,
    iter_audio_files,
    render_folder,
)
from spectral_viewer.utils import config as prefs

_WINDOW_HINTS: tuple[tuple[str, str], ...] = (
    ("Start", "--start"),
    ("End", "--end"),
    ("Max frequency", "--max-freq"),
)

#: Parameter key -> Click parameter name.
_CLICK_PARAM_NAMES: dict[str, str] = {
    parameters.OUTPUT_DIR.key: "output_dir",
    parameters.START_S.key: "start",
    parameters.END_S.key: "end",
    parameters.MAX_FREQ.key: "max_freq",
    parameters.DB_RANGE.key: "db_range",
    parameters.N_FFT.key: "n_fft",
    parameters.CMAP.key: "cmap",
}


class _WindowEndRange(click.FloatRange):
    """Float range whose refusal uses the shared window message."""

    def convert(
        self,
        value: Any,
        param: click.Parameter | None,
        ctx: click.Context | None,
    ) -> Any:
        """Convert *value*, reporting a negative end with ``window_error``."""
        try:
            return super().convert(value, param, ctx)
        except click.BadParameter:
            try:
                number = float(str(value))
            except ValueError:
                raise
            error = parameters.window_error(0.0, number, 0.0)
            if error:
                self.fail(error, param, ctx)
            raise


def _window_param_hint(problem: str) -> str:
    """Return the Click option hint that matches *problem*."""
    if problem.startswith("Start, end and max frequency"):
        return ""
    for prefix, hint in _WINDOW_HINTS:
        if problem.startswith(prefix):
            return hint
    return ""


@cli.command()
@click.argument("path", type=click.Path(exists=True, readable=True))
@_opt_dry_run
@_opt_json
@click.option(
    "--output-dir",
    default=None,
    type=click.Path(file_okay=False),
    help=(
        "Directory for the PNGs. Omitting the flag uses the saved export "
        "folder; a blank saved folder writes beside each source file."
    ),
)
@click.option(
    "--n-fft",
    default=int(parameters.N_FFT.default),
    type=click.INT,
    callback=slider_option_callback(parameters.N_FFT),
    help=("FFT window size in samples. Omitting the flag uses the saved setting."),
)
@click.option(
    "--hop-length",
    default=DEFAULT_HOP_LENGTH,
    type=click.IntRange(min=64, max=8192),
    help="Samples between successive frames.",
)
@click.option(
    "--start",
    default=float(parameters.START_S.default),
    type=click.FLOAT,
    help="Window start in seconds. Omitting the flag uses the saved setting.",
)
@click.option(
    "--end",
    default=float(parameters.END_S.default),
    type=_WindowEndRange(min=0.0),
    help=(
        "Window end in seconds (0 = to the end, capped at 600s). Omitting "
        "the flag uses the saved setting."
    ),
)
@click.option(
    "--max-freq",
    default=float(parameters.MAX_FREQ.default),
    type=click.FLOAT,
    help=(
        "Highest frequency to show in Hz (0 = Nyquist). Omitting the flag "
        "uses the saved setting."
    ),
)
@click.option(
    "--db-range",
    default=float(parameters.DB_RANGE.default),
    type=click.FLOAT,
    callback=slider_option_callback(parameters.DB_RANGE),
    help="Colour floor in dB below the peak. Omitting the flag uses the saved setting.",
)
@click.option(
    "--cmap",
    default=str(parameters.CMAP.default),
    type=click.Choice(parameters.CMAP.stored_values()),
    show_default=True,
    help="Matplotlib colour map name. Omitting the flag uses the saved setting.",
)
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
    from click.core import ParameterSource

    ctx = click.get_current_context()
    explicit = {
        parameters.OUTPUT_DIR.key: output_dir,
        parameters.START_S.key: start,
        parameters.END_S.key: end,
        parameters.MAX_FREQ.key: max_freq,
        parameters.DB_RANGE.key: db_range,
        parameters.N_FFT.key: n_fft,
        parameters.CMAP.key: cmap,
    }
    given = {
        spec.key
        for spec in parameters.PARAMETERS
        if ctx.get_parameter_source(_CLICK_PARAM_NAMES[spec.key])
        is not ParameterSource.DEFAULT
    }
    values = prefs.resolve_run_values(explicit, given)
    output_dir = values[parameters.OUTPUT_DIR.key] or None
    n_fft = values[parameters.N_FFT.key]
    start = values[parameters.START_S.key]
    end = values[parameters.END_S.key]
    max_freq = values[parameters.MAX_FREQ.key]
    db_range = values[parameters.DB_RANGE.key]
    cmap = values[parameters.CMAP.key]
    window_problem = parameters.window_error(start, end, max_freq)
    if window_problem:
        raise click.BadParameter(
            window_problem, param_hint=_window_param_hint(window_problem) or None
        )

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
