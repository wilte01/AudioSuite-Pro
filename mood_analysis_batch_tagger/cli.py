"""CLI command for Mood Analysis Batch Tagger.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 2.1.4: the command exits 1 when it reports per-file errors, the
same contract ``finish_run`` applies to the ``_run_tool`` commands (PLAN D9).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.1.0: an omitted ``--duration`` uses the duration the window last saved,
read through ``utils/config.py``; 90 seconds is the fallback when nothing is saved.
"""

from __future__ import annotations

import json as _json_mod
import queue
import threading
import time
from typing import Any

import click

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _opt_parallel,
    _opt_workers,
    cli,
    finish_batch,
    folder_run_lock,
)
from audio_suite_shared.cli_schema import build_payload


@cli.command("mood-analysis-batch")
@_opt_dir
@_opt_dry_run
@_opt_json
@_opt_parallel
@_opt_workers
@click.option(
    "--duration",
    default=90,
    type=int,
    show_default=True,
    help=(
        "Analysis duration in seconds. Omitting it uses the duration the "
        "window last saved; this value is the fallback."
    ),
)
@folder_run_lock
def mood_analysis_batch_cli(
    directory: str,
    dry_run: bool,
    json: bool,
    duration: int,
    parallel: bool,
    workers: int,
) -> None:
    """Recursively analyse and tag mood from the audio signal itself."""
    from click.core import ParameterSource

    from mood_analysis_batch_tagger.core.batch_analysis_engine import run_batch
    from mood_analysis_batch_tagger.utils.config import load_duration

    ctx = click.get_current_context()
    if ctx.get_parameter_source("duration") is ParameterSource.DEFAULT:
        duration = load_duration()

    out_queue: queue.Queue[Any] = queue.Queue()
    stop_event = threading.Event()
    started = time.monotonic()
    with active_batch("mood_analysis_batch_tagger", "tag_edit"):
        run_batch(
            root=directory,
            out_queue=out_queue,
            stop_event=stop_event,
            live=not dry_run,
            analysis_duration=duration,
            parallel_mode=parallel,
            max_workers=workers,
        )

    tagged = 0
    skipped = 0
    errors = 0
    folders = 0
    log_path = ""

    while True:
        try:
            msg = out_queue.get(timeout=60)
        except queue.Empty:
            break
        kind = msg[0]
        if kind == "done":
            _, tagged, skipped, errors, folders, log_path = msg
            break

    # The batch reports three counts and no raw total; total is what it
    # attempted, and processed follows the shared schema's rule.
    payload = build_payload(
        "mood-analysis-batch",
        dry_run=dry_run,
        total=tagged + skipped + errors,
        processed=tagged + skipped + errors,
        skipped=skipped,
        errors=errors,
        duration_secs=time.monotonic() - started,
        log_entries=[],
        directory=directory,
        duration=duration,
        parallel=parallel,
        workers=workers,
        tagged=tagged,
        folders=folders,
        log_path=log_path,
    )

    if json:
        _echo(_json_mod.dumps(payload, indent=2), required=True)
    else:
        _echo(
            f"  Folders scanned: {folders}\n"
            f"  Files tagged:    {tagged}\n"
            f"  Files skipped:   {skipped}\n"
            f"  Errors:          {errors}"
        )
        if log_path:
            _echo(f"  Log: {log_path}", err=True)
    finish_batch(errors)
