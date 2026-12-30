"""CLI command for Tempo Analyzer.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 1.4.1: an unknown ``--scheme`` raises ``click.UsageError`` (exit 2)
instead of exiting 1 after an echo, so ``--json`` gets the schema's error
document (PLAN D91).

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

Changed in 3.1.0: omitting ``--scheme`` uses the scheme the window last saved, read
through ``utils/config.py``; Italian applies only when nothing is saved.

Changed in 3.2.0: the command offers the shared ``--recursive/--no-recursive``
pair, so a whole tree is scanned in one pass (REC-2).

Changed in 4.1.0: W3-9 derives the scheme choices and the recursive default
from the shared parameter definitions, and omitting ``--recursive`` uses the
scope the window or card last saved; off applies only when nothing is saved.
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


@cli.command()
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
@click.option(
    "--scheme",
    default=None,
    help=(
        "Tempo naming scheme: "
        + ", ".join(parameters.SCHEME.display_values())
        + ". Omit it to use the scheme the window or card last saved, else "
        + f"{parameters.SCHEME.default}."
    ),
)
@folder_run_lock
def tempo(
    directory: str,
    dry_run: bool,
    json: bool,
    scheme: str | None,
    recursive: bool,
) -> None:
    """Derive tempo markings from existing BPM tags."""
    from click.core import ParameterSource

    from tempo_analyzer.core.file_processor import run_analysis
    from tempo_analyzer.core.tempo_schemes import TEMPO_SCHEMES
    from tempo_analyzer.utils.config import load_recursive, load_scheme

    ctx = click.get_current_context()
    scheme_name = load_scheme() if scheme is None else scheme
    if ctx.get_parameter_source("recursive") is ParameterSource.DEFAULT:
        recursive = load_recursive()
    markings = TEMPO_SCHEMES.get(scheme_name)
    if not markings:
        # A bad ``--scheme`` value is a usage error, so ``--json`` gets the
        # schema's error document instead of an empty stdout (PLAN D91).
        known = ", ".join(parameters.SCHEME.display_values())
        raise click.UsageError(f"Unknown scheme '{scheme_name}'. Known: {known}")

    with active_batch("tempo_analyzer", "tag_edit"):
        result = _run_tool(
            "Tempo Analyzer",
            run_analysis,
            dir_path=directory,
            is_dry_run=dry_run,
            markings=markings,
            scheme_name=scheme_name,
            recursive=recursive,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("tempo", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
