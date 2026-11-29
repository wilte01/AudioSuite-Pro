"""CLI command for ReplayGain Analyzer.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).

Changed in 2.9.0: --target-lufs uses the shared Click callback (A2).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.
"""

from __future__ import annotations

import json as _json_mod
from typing import Any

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
    folder_run_lock,
)
from audio_suite_shared.cli_dataclasses import validate_lufs_callback


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--target-lufs",
    default=-16.0,
    type=float,
    callback=validate_lufs_callback,
    help="Target LUFS (default -16; one of -12, -14, -16, -18, -23).",
)
@click.option(
    "--apply-gain/--no-apply-gain",
    default=False,
    help="Bake the track gain into MP3 files losslessly after tagging.",
)
@folder_run_lock
def replaygain(
    directory: str,
    dry_run: bool,
    json: bool,
    target_lufs: float,
    apply_gain: bool,
) -> None:
    """Measure and write ReplayGain tags."""
    from replaygain_analyzer.core.file_processor import run_analysis

    def on_folder_complete(**kw: Any) -> None:
        _echo(f"  Folder done: {kw.get('folder_path', '?')}", err=True)

    with active_batch("replaygain_analyzer", "tag_edit"):
        result = _run_tool(
            "ReplayGain Analyzer",
            run_analysis,
            dir_path=directory,
            target_lufs=target_lufs,
            is_dry_run=dry_run,
            apply_lossless_gain=apply_gain,
            on_folder_complete=on_folder_complete,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("replaygain", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
