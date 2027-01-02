# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""CLI command for ASX Playlist Extractor.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 2.9.1: a folder with no playlist is reported through
``on_error`` instead of finishing a zero-file run, so `asx-extract`
exits 1 and its ``--json`` document carries the reason.
Changed in 3.3.1: the playlist loop checks the shared stop signal.
Changed in 3.8.0: discovery and the live copy/remove step use the shared
``core.file_ops`` helpers, so removal failures carry the reason from
``remove_asx_file``, including an undo-snapshot refusal (WP-12).
Changed in 4.1.0: W4-14 makes an omitted ``--recursive`` use the shared saved
scope while an explicit flag still overrides it for that run.
"""

from __future__ import annotations

import json as _json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click

from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _run_tool,
    cli,
    finish_run,
)
from audio_suite_shared.run_stop import stop_requested, stopped_note

from .core import parameters

logger = logging.getLogger(__name__)


def _no_op(**kwargs: Any) -> None:
    pass


def _no_op_error(msg: str) -> None:
    pass


def run_cli_extraction(
    dir_path: str,
    is_dry_run: bool = False,
    recursive: bool = bool(parameters.RECURSIVE.default),
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    **kwargs: Any,
) -> None:
    """Run ASX extraction with CLI progress callbacks."""
    from asx_extractor.core.asx_parser import process_asx_file
    from asx_extractor.core.file_ops import (
        discover_asx_files,
        extract_live_successes,
        write_extraction_log,
    )

    if on_progress is None:
        on_progress = _no_op
    if on_complete is None:
        on_complete = _no_op
    if on_error is None:
        on_error = _no_op_error

    start = time.monotonic()
    source_dir = Path(dir_path).resolve()
    log_entries: list[str] = []

    def _log(msg: str) -> None:
        log_entries.append(msg)
        on_progress(display_text=msg)

    try:
        asx_files = discover_asx_files(source_dir, recursive)
        total = len(asx_files)
        _log(f"Found {total} ASX file(s) in {source_dir}")
        on_progress(processed=0, total=total, display_text="Scanning ASX files...")

        if not asx_files:
            # A folder with no playlist is a run that cannot start, so it
            # is reported like every peer's empty input instead of
            # finishing a zero-file run that exits 0 with no reason.
            on_error("No ASX playlists found in the selected directory.")
            return

        failures: list[dict[str, Any]] = []
        successes: list[dict[str, Any]] = []

        for i, asx_file in enumerate(asx_files):
            # The playlist under way finishes; the rest are left untouched.
            if stop_requested():
                _log(stopped_note(total - i).rstrip())
                break
            result = process_asx_file(asx_file, source_dir)
            if result["success"]:
                successes.append(result)
                _log(f"  [OK] {result['asx_fn']} -> {result['audio_path']}")
            else:
                failures.append(result)
                _log(f"  [FAIL] {result['asx_fn']}: {result['reason']}")
            on_progress(processed=i + 1, total=total)

        parse_stopped = stop_requested()
        if parse_stopped:
            # Copying and removing a playlist that was parsed before the stop
            # would finish work the user just asked to end, and the run's log
            # would call it complete.  Nothing is copied or removed instead.
            recreated = 0
            _log("STOPPED: no audio was copied and no ASX file was removed")
        elif not is_dry_run:
            successes, live_failures, recreated = extract_live_successes(
                successes, source_dir, log=_log
            )
            failures.extend(live_failures)
        else:
            recreated = 0
            _log("[Dry Run] Would copy audio and remove ASX files")

        log_path = source_dir / "Extraction_Log.txt"
        write_extraction_log(
            log_path=log_path,
            source_dir=source_dir,
            mode_label="Dry Run (Simulated)"
            if is_dry_run
            else "Execute Extraction (Permanent)",
            successes=successes,
            failures=failures,
        )

        elapsed = time.monotonic() - start
        on_complete(
            total=total,
            processed=len(successes),
            skipped=0,
            errors=len(failures),
            duration_secs=elapsed,
            log_entries=log_entries,
            successes=len(successes),
            failures=len(failures),
            recreated=recreated,
        )
    except (OSError, ValueError) as exc:
        elapsed = time.monotonic() - start
        _log(f"FATAL: {exc}")
        on_complete(
            total=0,
            processed=0,
            skipped=0,
            errors=1,
            duration_secs=elapsed,
            log_entries=log_entries,
        )


@cli.command("asx-extract")
@_opt_dir
@_opt_dry_run
@_opt_json
# Changed in 4.1.0: W4-14 keeps the click default canonical and an omitted
# flag uses the saved scope, while an explicit flag overrides it for that run.
@click.option(
    "--recursive/--no-recursive",
    default=bool(parameters.RECURSIVE.default),
    help=(
        "Also process .asx playlists in sub-folders. Omitting the flag uses "
        "the saved setting; this value is the fallback."
    ),
)
def asx_extract(directory: str, dry_run: bool, json: bool, recursive: bool) -> None:
    """Extract audio files from ASX playlists."""
    from click.core import ParameterSource

    from asx_extractor.utils.config import load_recursive

    ctx = click.get_current_context()
    if ctx.get_parameter_source("recursive") is ParameterSource.DEFAULT:
        recursive = load_recursive()
    result = _run_tool(
        "ASX Playlist Extractor",
        run_cli_extraction,
        dir_path=directory,
        is_dry_run=dry_run,
        recursive=recursive,
    )
    if json:
        _echo(
            _json.dumps(result.to_payload("asx-extract", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        ok = result.extra.get("successes", 0)
        fail = result.extra.get("failures", 0)
        recreated = result.extra.get("recreated", 0)
        _echo(
            f"  Summary: {result.total} ASX files, {ok} extracted, "
            f"{recreated} recreated, {fail} failed, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
