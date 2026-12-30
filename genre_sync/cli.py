"""CLI command for Genre Sync.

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

Changed in 3.2.0: the command offers the shared ``--recursive/--no-recursive``
pair, so a whole tree is synced in one pass.

Changed in 4.1.0: W3-10 derives the recursive default from the shared parameter
definition, and omitting ``--recursive`` uses the scope the window or card
last saved; off applies only when nothing is saved.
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

from .core import parameters


@cli.command(name="genre-sync")
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--recursive/--no-recursive",
    "recursive",
    default=bool(parameters.RECURSIVE.default),
    help=(
        "Also scan sub-folders, keeping each file's path relative to the "
        "scanned folder. Omitting the flag uses the saved setting; this value "
        "is the fallback."
    ),
)
@folder_run_lock
def genre_sync(directory: str, dry_run: bool, json: bool, recursive: bool) -> None:
    """Sync genre tags from custom field hierarchy."""
    from click.core import ParameterSource

    from genre_sync.core.file_processor import run_processing
    from genre_sync.utils.config import load_recursive

    ctx = click.get_current_context()
    if ctx.get_parameter_source("recursive") is ParameterSource.DEFAULT:
        recursive = load_recursive()

    with active_batch("genre_sync", "tag_edit"):
        result = _run_tool(
            "Genre Sync",
            run_processing,
            dir_path=directory,
            is_dry_run=dry_run,
            recursive=recursive,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("genre-sync", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        updated = result.extra.get("updated", 0)
        no_genre = result.extra.get("no_genre", 0)
        _echo(
            f"  Summary: {result.processed} files, {updated} updated, "
            f"{result.skipped} skipped, "
            f"{no_genre} no genre, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
