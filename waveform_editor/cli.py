"""CLI command for the Waveform Editor.

``audiosuite waveform <path> --edit SPEC`` applies one edit script to a file or
a folder.  Output copies default to ``<stem>_edited.<wav|flac>`` beside the
source or in ``--output-dir``; ``--in-place`` rewrites WAV and FLAC sources
with an undo snapshot first.  ``--dry`` decodes, validates and measures without
writing anything, and ``--json`` publishes the run in the shared schema.

Changed in 3.6.0: new command (PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 4.1.0: the format choices and defaults come from the shared
parameter definition, omitted flags use the saved output folder, format and
in-place switch, and ``--in-place/--no-in-place`` overrides only this run
(PLAN_2026-12-26_parameter_consistency.md W4-6).
"""

from __future__ import annotations

import json as _json_mod
import sys
import time

import click

from audio_suite_shared.cli_base import (
    RunFailure,
    _echo,
    _opt_dry_run,
    _opt_json,
    cli,
)
from audio_suite_shared.cli_schema import build_payload
from waveform_editor.core import parameters
from waveform_editor.core.edit_script import parse_edit_text
from waveform_editor.core.file_processor import (
    BatchOptions,
    iter_audio_files,
    process_edit_files,
)
from waveform_editor.utils import config as prefs
from waveform_editor.utils.cli_args import edit_error, options_error


@cli.command()
@click.argument("path", type=click.Path(exists=True, readable=True))
@click.option(
    "--edit",
    "edits",
    multiple=True,
    help=(
        "Edit to apply: crop:START-END, delete:START-END, copy:START-END, "
        "paste:AT, fade-in:START-END[:linear|equal_power], fade-out:..., "
        "gain:DB[:START-END], normalise:TARGET_DB[:START-END]. Repeat the "
        "option or separate edits with commas."
    ),
)
@_opt_dry_run
@_opt_json
@click.option(
    "--output-dir",
    default=None,
    type=click.Path(file_okay=False),
    help=(
        "Directory for output copies. Omitting the flag uses the saved setting; "
        "a blank setting writes beside each source file."
    ),
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(parameters.OUTPUT_FORMAT.stored_values()),
    default=str(parameters.OUTPUT_FORMAT.default),
    show_default=True,
    help=(
        "Output format for copies. Auto keeps WAV/FLAC and writes others as "
        "FLAC. Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--in-place/--no-in-place",
    default=bool(parameters.IN_PLACE.default),
    show_default=True,
    help=(
        "Rewrite WAV and FLAC sources in place, recording an undo snapshot. "
        "Omitting the flag uses the saved setting."
    ),
)
def waveform(
    path: str,
    dry_run: bool,
    json: bool,
    edits: tuple[str, ...],
    output_dir: str | None,
    output_format: str,
    in_place: bool,
) -> None:
    """Edit audio on a waveform: trim, delete, paste, fade, gain, normalise."""
    from click.core import ParameterSource

    ctx = click.get_current_context()
    if ctx.get_parameter_source("output_dir") is ParameterSource.DEFAULT:
        output_dir = prefs.load_output_dir()
    if ctx.get_parameter_source("output_format") is ParameterSource.DEFAULT:
        output_format = prefs.load_format()
    if ctx.get_parameter_source("in_place") is ParameterSource.DEFAULT:
        in_place = prefs.load_in_place()

    edit_text = ",".join(edits)
    edit_problem = edit_error(edit_text)
    if edit_problem:
        raise click.BadParameter(edit_problem, param_hint="--edit")
    resolved_output_dir = output_dir or ""
    format_choice = (output_format or "").strip().lower()
    option_problem = options_error(
        edit_text, resolved_output_dir, format_choice, in_place
    )
    if option_problem:
        raise click.BadParameter(option_problem, param_hint="--in-place")

    start_time = time.monotonic()
    try:
        sources = iter_audio_files(path)
    except OSError as exc:
        raise RunFailure(f"FATAL: {exc}") from exc
    if not sources:
        raise RunFailure(f"No supported audio files found in {path}")

    specs = parse_edit_text(edit_text)
    options = BatchOptions(
        edits=edit_text,
        output_dir=resolved_output_dir,
        format=format_choice,
        in_place=in_place,
    )
    try:
        result = process_edit_files(sources, options, dry_run=dry_run)
    except OSError as exc:
        raise RunFailure(f"FATAL: {exc}") from exc
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--edit") from exc

    for outcome in result.files:
        if outcome.status == "failed":
            _echo(f"  [ERROR] {outcome.source}: {outcome.error}", err=True)
        elif outcome.status == "planned":
            _echo(f"  [DRY] would write {outcome.output}", err=json)
        else:
            _echo(f"  [OK] {outcome.output}", err=json)

    elapsed = time.monotonic() - start_time
    if json:
        _echo(
            _json_mod.dumps(
                build_payload(
                    "waveform",
                    dry_run=dry_run,
                    total=len(sources),
                    processed=result.processed,
                    skipped=0,
                    errors=result.errors,
                    duration_secs=elapsed,
                    log_entries=[],
                    path=path,
                    edits=[spec.text for spec in specs],
                    output_dir=resolved_output_dir or None,
                    format=format_choice,
                    in_place=bool(in_place),
                    written=result.written,
                    files=[outcome.to_json() for outcome in result.files],
                ),
                indent=2,
            ),
            required=True,
        )
    else:
        _echo("")
        if dry_run:
            done = f"{result.planned} planned"
        else:
            done = f"{result.written} written"
        _echo(
            f"  Summary: {result.total} file(s), {done}, "
            f"{result.errors} error(s) in {elapsed:.1f}s"
        )

    if result.errors:
        sys.exit(1)
