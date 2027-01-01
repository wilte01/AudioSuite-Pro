# Changed in 2.6.0: ``--exact off|only|also`` selects exact-duplicate matching
# (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""CLI command for the Duplicate Finder.

A live run moves the duplicates it found into the quarantine folder and records
each move in the suite's undo journal, so the command is reversible; nothing is
deleted at any point.

Changed in 2.3.0: initial version (``PLAN_functional_backlog.md`` item F-02).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 4.1.0: defaults, choices and bounds come from the shared parameter
definition; omitted options read the saved window/card settings for this run
only, explicit flags override them without saving, and off-step slider values
are refused through the shared callback (W4-8).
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
    slider_option_callback,
)

from .core import parameters
from .core.models import ScanSettings
from .utils import config as prefs

#: Click parameter name -> shared parameter key.
_CLICK_PARAM_NAMES: dict[str, str] = {
    parameters.EXACT_MODE.key: "exact_mode",
    parameters.THRESHOLD.key: "threshold",
    parameters.DISPOSITION.key: "on_duplicate",
    parameters.QUARANTINE_DIR.key: "quarantine_dir",
}


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--threshold",
    default=float(parameters.THRESHOLD.default),
    show_default=True,
    type=float,
    callback=slider_option_callback(parameters.THRESHOLD),
    help=(
        "Maximum bit-error rate for two fingerprints to count as one "
        "recording. Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--quarantine-dir",
    default=None,
    type=click.Path(file_okay=False),
    help=(
        "Where a live run moves duplicates. Omitting the flag uses the saved "
        "folder; leave blank to use <folder>/duplicate_quarantine."
    ),
)
@click.option(
    "--on-duplicate",
    "on_duplicate",
    type=click.Choice(parameters.DISPOSITION.stored_values()),
    default=str(parameters.DISPOSITION.default),
    show_default=True,
    help=(
        "What a live run does with each duplicate: move it to quarantine "
        "(default), delete it to the Recycle Bin, or replace it with an "
        "ASX stub that the ASX Playlist Extractor can restore. Omitting the "
        "flag uses the saved setting."
    ),
)
@click.option(
    "--exact",
    "exact_mode",
    type=click.Choice(parameters.EXACT_MODE.stored_values()),
    default=str(parameters.EXACT_MODE.default),
    show_default=True,
    help=(
        "Exact matching: 'off' fingerprints only, 'only' groups identical "
        "bytes or decoded PCM and skips fingerprinting, 'also' reports both. "
        "Hashing decodes each file, so 'only' is exact but not cheap. "
        "Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--cache",
    "cache_path",
    default="",
    help="Fingerprint cache file (default: ~/.audiosuite/duplicate_cache.db).",
)
def duplicates(
    directory: str,
    dry_run: bool,
    json: bool,
    threshold: float,
    quarantine_dir: str | None,
    on_duplicate: str,
    exact_mode: str,
    cache_path: str,
) -> None:
    """Find duplicate recordings by fingerprint and quarantine the extra copies."""
    from click.core import ParameterSource

    from duplicate_finder.core.file_processor import run_duplicate_scan

    ctx = click.get_current_context()
    explicit = {
        parameters.EXACT_MODE.key: exact_mode,
        parameters.THRESHOLD.key: threshold,
        parameters.DISPOSITION.key: on_duplicate,
        parameters.QUARANTINE_DIR.key: quarantine_dir,
    }
    given = {
        key
        for key, click_name in _CLICK_PARAM_NAMES.items()
        if ctx.get_parameter_source(click_name) is not ParameterSource.DEFAULT
    }
    values, _problem = prefs.resolve_run_settings(explicit, given)
    settings = ScanSettings(
        threshold=values[parameters.THRESHOLD.key],
        quarantine_dir=values[parameters.QUARANTINE_DIR.key],
        disposition=values[parameters.DISPOSITION.key],
        exact_mode=values[parameters.EXACT_MODE.key],
    )
    with active_batch("duplicate_finder", "file_reorg"):
        result = _run_tool(
            "Duplicate Finder",
            run_duplicate_scan,
            dir_path=directory,
            is_dry_run=dry_run,
            settings=settings,
            cache_path=cache_path or None,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("duplicates", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.total} files, {result.extra.get('groups', 0)} groups "
            f"({result.extra.get('exact_groups', 0)} exact), "
            f"{result.extra.get('duplicates', 0)} duplicates, "
            f"{result.extra.get('quarantined', 0)} quarantined, "
            f"{result.extra.get('deleted', 0)} deleted, "
            f"{result.extra.get('stubbed', 0)} stubbed, "
            f"{result.skipped} without a fingerprint, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
