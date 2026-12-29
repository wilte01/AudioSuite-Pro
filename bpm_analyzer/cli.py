"""CLI command for BPM Analyzer.

Changed in 1.4.0: ``--json`` flattens the collector's tool-specific fields so
``skipped_files`` (filename, reason, onset-periodicity score) is a top-level
key next to the processed/skipped/errors counts.

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).

Changed in 2.6.0: ``--duration`` defaults to the shared
``DEFAULT_BPM_ANALYSIS_SECONDS`` (30 s), the value the GUI and the Master
Driver now start at too, so one file gets one verdict whichever entry point
runs it (D139).

Changed in 1.4.1: ``--bpm-min``/``--bpm-max`` default to 75/175, matching the
GUI and ``BPMArgs``; the band chooses between octave-equivalent readings and no
longer overwrites a measurement, so a 60 BPM track is tagged 60 rather than
120 (PLAN D108). The text summary counts the files whose tempo landed
outside that band, and ``--json`` publishes them as ``outside_range_files``
(D109).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.2.0: the command offers the shared ``--recursive/--no-recursive``
pair, so a whole tree can be analysed in one pass (REC-2).
Changed in 4.1.0: the BPM range, duration and worker defaults come from the
shared parameter definitions (W3-5).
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
    _opt_parallel,
    _opt_recursive,
    _run_tool,
    cli,
    finish_run,
    folder_run_lock,
)
from bpm_analyzer.core import parameters


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@_opt_parallel
@click.option(
    "--workers",
    default=int(parameters.WORKERS.default),
    type=int,
    help=(f"Number of parallel workers (default: {int(parameters.WORKERS.default)})."),
)
@_opt_recursive
@click.option(
    "--bpm-min",
    default=int(parameters.BPM_MIN.default),
    type=int,
    help=(
        "Lower bound for choosing between octave readings "
        f"(default {int(parameters.BPM_MIN.default)})."
    ),
)
@click.option(
    "--bpm-max",
    default=int(parameters.BPM_MAX.default),
    type=int,
    help=(
        "Upper bound for choosing between octave readings "
        f"(default {int(parameters.BPM_MAX.default)})."
    ),
)
@click.option(
    "--duration",
    default=int(parameters.DURATION.default),
    type=int,
    help=(
        f"Analysis duration in seconds (default {int(parameters.DURATION.default)})."
    ),
)
@folder_run_lock
def bpm(
    directory: str,
    dry_run: bool,
    json: bool,
    bpm_min: int,
    bpm_max: int,
    duration: int,
    parallel: bool,
    workers: int,
    recursive: bool,
) -> None:
    """Detect and tag BPM for audio files."""
    from bpm_analyzer.core.file_processor import run_analysis

    with active_batch("bpm_analyzer", "tag_edit"):
        result = _run_tool(
            "BPM Analyzer",
            run_analysis,
            dir_path=directory,
            is_dry_run=dry_run,
            min_bpm=bpm_min,
            max_bpm=bpm_max,
            analysis_duration=duration,
            parallel_mode=parallel,
            max_workers=workers,
            recursive=recursive,
        )
    if json:
        # ``extra`` carries ``skipped_files`` / ``error_files``; to_payload
        # publishes them at the top level under the shared CLI schema.
        _echo(
            _json_mod.dumps(result.to_payload("bpm", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
        outside = result.extra.get("outside_range_files") or []
        if outside:
            # A measured tempo outside the band was still tagged, so it is
            # neither a skip nor an error: it gets its own line, so nobody has
            # to diff the log to notice the band did not match the library.
            first = outside[0]
            low = first.get("min_bpm")
            high = first.get("max_bpm")
            has_band = low is not None and high is not None
            band = f" (band {low}-{high})" if has_band else ""
            _echo(
                f"  Outside BPM range: {len(outside)} of {result.processed} files{band}"
            )
    finish_run(result)
