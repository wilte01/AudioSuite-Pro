"""CLI command for Album Art Sync.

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

Changed in 3.3.0: offers the shared ``--recursive/--no-recursive`` pair, off by
default (Q-2's album-grouping item). With it on, every folder holding audio is
resolved and written as its own album.

Changed in 4.1.0: option defaults come from ``core.parameters``, the one
definition both surfaces also build from (W3-4).
"""

from __future__ import annotations

import json as _json
import logging
from collections.abc import Callable
from typing import Any

import click

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _opt_recursive,
    _run_tool,
    cli,
    finish_run,
    folder_run_lock,
)

from .core import parameters

logger = logging.getLogger(__name__)


def run_cli_art_sync(
    dir_path: str,
    is_dry_run: bool = False,
    size: int = int(parameters.EMBED_SIZE.default),
    purge: bool = bool(parameters.PURGE.default),
    min_dimension: int = int(parameters.MIN_DIMENSION.default),
    match_threshold: float = float(parameters.MATCH_THRESHOLD.default),
    recursive: bool | None = None,
    on_progress: Callable[..., Any] | None = None,
    on_complete: Callable[..., Any] | None = None,
    on_error: Callable[..., Any] | None = None,
    **kwargs: Any,
) -> None:
    """Run album art sync with CLI progress callbacks.

    Delegates to ``resolve_and_apply()`` which handles filtering, ranking,
    and audit logging uniformly across all run modes.
    """
    from .core.pipeline import resolve_and_apply

    if on_progress is None:

        def _no_op(**_: Any) -> None:
            pass

        on_progress = _no_op
    if on_complete is None:

        def _on_complete(**_: Any) -> None:
            pass

        on_complete = _on_complete
    if on_error is None:

        def _on_error(msg: str) -> None:
            pass

        on_error = _on_error

    log_entries: list[str] = []

    def _log(display_text: str) -> None:
        log_entries.append(display_text + "\n")
        on_progress(display_text=display_text)

    with active_batch("album_art_sync", "tag_edit"):
        report = resolve_and_apply(
            directory=dir_path,
            embed_size=size,
            purge=purge,
            auto_select=True,
            dry_run=is_dry_run,
            min_art_dimension=min_dimension,
            album_match_threshold=match_threshold,
            recursive=recursive,
            progress_callback=on_progress,
            log_callback=_log,
        )

    on_complete(
        total=report.total_files,
        processed=report.processed,
        skipped=report.skipped,
        errors=report.errors,
        duration_secs=report.duration_secs,
        log_entries=report.log_entries,
        source=report.source or "none",
        selection_audit=report.selection_audit,
    )


@cli.command("album-art")
@_opt_dir
@click.option(
    "--embed-size",
    "size",
    default=int(parameters.EMBED_SIZE.default),
    type=int,
    help="Embedded resolution (px)",
)
@click.option(
    "--purge/--no-purge",
    default=bool(parameters.PURGE.default),
    help="Purge hidden thumbnails",
)
@click.option(
    "--min-dimension",
    default=int(parameters.MIN_DIMENSION.default),
    type=int,
    help="Minimum image dimension (px); smaller candidates rejected",
)
@click.option(
    "--match-threshold",
    default=float(parameters.MATCH_THRESHOLD.default),
    type=float,
    help="Album name fuzzy-match threshold (0.0–1.0)",
)
@_opt_dry_run
@_opt_json
@_opt_recursive
@folder_run_lock
def album_art(
    directory: str,
    size: int,
    purge: bool,
    min_dimension: int,
    match_threshold: float,
    dry_run: bool,
    json: bool,
    recursive: bool,
) -> None:
    """Fetch and embed album artwork from multiple sources.

    Candidates are automatically filtered by album-name fuzzy matching and
    quality-ranked by resolution.  The best match is selected without user
    interaction.
    """
    result = _run_tool(
        "Album Art Sync",
        run_cli_art_sync,
        dir_path=directory,
        is_dry_run=dry_run,
        size=size,
        purge=purge,
        min_dimension=min_dimension,
        match_threshold=match_threshold,
        recursive=recursive,
    )
    if json:
        _echo(
            _json.dumps(result.to_payload("album-art", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        source = result.extra.get("source", "unknown")
        _echo(
            f"  Summary: {result.processed} files, from {source}, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
