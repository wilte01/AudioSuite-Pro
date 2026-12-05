"""CLI command for Album Art Normalizer.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.2.0: the command offers the shared ``--recursive`` /
``--no-recursive`` pair, so a batch can normalise a library's sub-folders.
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
    folder_run_lock,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--size", default=800, type=int, help="Embedded image size in pixels (default 800)."
)
@click.option(
    "--recursive/--no-recursive",
    "recursive",
    default=DEFAULT_RECURSIVE_SCAN,
    help="Also read sub-folders of the selected directory.",
)
@folder_run_lock
def artnormalize(
    directory: str, dry_run: bool, json: bool, size: int, recursive: bool
) -> None:
    """Normalise embedded album artwork in MP3, FLAC, OGG, Opus, M4A, MP4, WAV,
    AIFF and AIF files."""
    from album_art_normalizer.core.file_processor import run_normalization

    target_size = (size, size)

    with active_batch("album_art_normalizer", "tag_edit"):
        result = _run_tool(
            "Album Art Normalizer",
            run_normalization,
            dir_path=directory,
            target_size=target_size,
            is_dry_run=dry_run,
            recursive=recursive,
        )
    if json:
        _echo(
            _json_mod.dumps(
                result.to_payload("artnormalize", dry_run=dry_run), indent=2
            ),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
