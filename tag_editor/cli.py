"""CLI command for the Tag Editor.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 2.6.0: ``tag-edit`` gains ``--copy-from REF --fields a,b``, which
applies the shared ``tag_templates`` copy path to one file or a whole folder
under one undo batch, with the same ``--dry``/``--live`` gate as the edit modes.
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.7.0: ``--field`` accepts a free field name (including
``disc``, ``artwork``, ``lyrics``, ``synced_lyrics`` and ``custom:NAME``)
so the CLI matches the extended Tag Editor field list (plan WP-7).

Changed in 3.8.0: ``--lookup {musicbrainz,discogs,both}`` searches the
metadata providers for one file and prints candidates with current versus
proposed fields; ``--candidate N`` with optional ``--fields`` applies that
candidate through the normal validated dry-run/undo path (plan WP-8).
"""

from __future__ import annotations

import json as json_mod
import sys
from pathlib import Path

import click

from audio_suite_shared.cli_base import _echo, _opt_dry_run, _opt_json, cli
from audio_suite_shared.cli_schema import build_payload, error_payload
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.tag_templates import (
    apply_template,
    result_line,
    supported_audio_files,
    template_from_file,
)
from tag_editor.core.csv_io import CsvImportPlan, build_import_plan
from tag_editor.core.lookup import (
    apply_lookup_fields,
    candidate_field_lines,
    candidate_line,
    lookup_file,
    select_fields,
)
from tag_editor.core.processor import (
    EditResult,
    FieldEdit,
    TagEditorProcessor,
    normalize_field,
    summarize_results,
)


def _echo_error(message: str, as_json: bool, dry_run: bool = False) -> None:
    """Report a fatal error in the requested output format.

    JSON mode still emits the shared schema's core keys (with ``errors`` at 1)
    so a script has one parser for success and failure.
    """
    if as_json:
        _echo(
            json_mod.dumps(
                error_payload("tag-edit", message, dry_run=dry_run), indent=2
            ),
            required=True,
        )
    else:
        _echo(f"  ERROR: {message}", err=True)


def _run_import(
    directory: str,
    csv_path: str,
    dry_run: bool,
    as_json: bool,
) -> int:
    """Import a CSV of per-file edits against a library directory.

    Args:
        directory: Library directory used to resolve relative CSV file values.
        csv_path: CSV file holding a file column plus one column per field.
        dry_run: Report planned changes without writing.
        as_json: Emit machine-readable output.

    Returns:
        Process exit code.
    """
    processor = TagEditorProcessor()
    try:
        plan = build_import_plan(csv_path, directory)
        results = processor.apply_edits(plan.edits, dry_run=dry_run)
    except AudioSuiteError as exc:
        _echo_error(str(exc), as_json, dry_run)
        return 1
    return _report_import(plan, results, csv_path, dry_run, as_json)


def _report_import(
    plan: CsvImportPlan,
    results: list[EditResult],
    csv_path: str,
    dry_run: bool,
    as_json: bool,
) -> int:
    """Print the CSV import summary and return the exit code."""
    stats = summarize_results(results)
    failures = stats.errors + len(plan.row_errors)
    if as_json:
        # One shape for both edit modes: the single-file fields are null here,
        # so a consumer reads the same keys from --csv and --field runs.
        payload = build_payload(
            "tag-edit",
            dry_run=dry_run,
            total=len(plan.edits) + len(plan.row_errors),
            processed=len(plan.edits),
            errors=failures,
            log_entries=[],
            path=None,
            field=None,
            old_value=None,
            new_value=None,
            changed=stats.changed,
            written=stats.written,
            error=None,
            csv=csv_path,
            rows_read=plan.row_count,
            edits_planned=len(plan.edits),
            unchanged=stats.unchanged,
            row_errors=plan.row_errors,
            ignored_columns=plan.ignored_columns,
        )
        _echo(json_mod.dumps(payload, indent=2), required=True)
    else:
        mode = "Dry run" if dry_run else "Live update"
        _echo(f"  Mode:      {mode}")
        _echo(f"  Rows read: {plan.row_count}")
        _echo(f"  Edits:     {len(plan.edits)}")
        _echo(f"  Changed:   {stats.changed}")
        _echo(f"  Written:   {stats.written}")
        _echo(f"  Errors:    {failures}")
        for row_error in plan.row_errors:
            _echo(f"  ERROR: {row_error}", err=True)
        for result in results:
            if result.error is not None:
                _echo(f"  ERROR: {result.error}", err=True)
    return 1 if failures else 0


def _run_copy(
    reference: str,
    target: str,
    fields_text: str,
    dry_run: bool,
    as_json: bool,
) -> int:
    """Copy fields from *reference* onto a file or a directory tree.

    Args:
        reference: The file whose values are copied.
        target: The file or directory to write.
        fields_text: Comma-separated canonical field names.
        dry_run: Report the diff without writing.
        as_json: Emit machine-readable output.

    Returns:
        Process exit code.
    """
    try:
        template = template_from_file(reference, fields_text)
        results = apply_template(
            template, supported_audio_files(target), dry_run=dry_run
        )
    except AudioSuiteError as exc:
        _echo_error(str(exc), as_json, dry_run)
        return 1

    changed = sum(1 for result in results if result.changes)
    written = sum(1 for result in results if result.written)
    errors = sum(1 for result in results if result.error is not None)
    if as_json:
        payload = build_payload(
            "tag-edit",
            dry_run=dry_run,
            total=len(results),
            processed=len(results),
            errors=errors,
            log_entries=[],
            path=target,
            field=None,
            old_value=None,
            new_value=None,
            changed=changed,
            written=written,
            error=None,
            csv=None,
            rows_read=0,
            edits_planned=len(results),
            unchanged=len(results) - changed - errors,
            row_errors=[],
            ignored_columns=[],
        )
        _echo(json_mod.dumps(payload, indent=2), required=True)
    else:
        mode = "Dry run" if dry_run else "Live update"
        _echo(f"  Mode:      {mode}")
        _echo(f"  Reference: {reference}")
        _echo(f"  Fields:    {', '.join(template.fields)}")
        _echo(f"  Files:     {len(results)}")
        _echo(f"  Changed:   {changed}")
        _echo(f"  Written:   {written}")
        _echo(f"  Errors:    {errors}")
        for result in results:
            _echo(
                result_line(result, is_dry_run=dry_run).rstrip("\n"),
                err=result.error is not None,
            )
    return 1 if errors else 0


def _run_lookup(
    path: str,
    provider: str,
    query: str | None,
    candidate_index: int | None,
    fields_text: str | None,
    dry_run: bool,
    as_json: bool,
) -> int:
    """Search providers for one file and optionally apply one candidate.

    Args:
        path: Audio file whose tags prefill the query.
        provider: ``musicbrainz``, ``discogs`` or ``both``.
        query: Optional free-text query override.
        candidate_index: One-based candidate to apply; ``None`` lists only.
        fields_text: Comma-separated proposed fields to apply; ``None``
            applies every proposed field.
        dry_run: Report planned changes without writing.
        as_json: Emit machine-readable output.

    Returns:
        Process exit code.
    """
    try:
        result = lookup_file(
            path,
            providers=("both",) if provider == "both" else (provider,),
            query=query,
        )
    except AudioSuiteError as exc:
        _echo_error(str(exc), as_json, dry_run)
        return 1

    lines: list[str] = [
        f"Query: {result.query_text or '(empty)'}",
        f"Status: {result.status}" + (f" ({result.reason})" if result.reason else ""),
    ]
    for index, candidate in enumerate(result.candidates, start=1):
        lines.append(candidate_line(index, candidate))
        lines.extend(candidate_field_lines(candidate, result.current))

    selected_fields: dict[str, str] = {}
    edit_results: list[EditResult] = []
    apply_error: str | None = None
    if candidate_index is not None:
        if result.fatal:
            _echo_error(result.reason, as_json, dry_run)
            return 1
        if not (1 <= candidate_index <= len(result.candidates)):
            _echo_error(
                f"--candidate must be between 1 and {len(result.candidates)}.",
                as_json,
                dry_run,
            )
            return 1
        chosen = result.candidates[candidate_index - 1]
        requested: list[str] | None = None
        if fields_text is not None:
            try:
                requested = [
                    normalize_field(name)
                    for name in fields_text.split(",")
                    if name.strip()
                ]
            except AudioSuiteError as exc:
                _echo_error(str(exc), as_json, dry_run)
                return 1
        try:
            selected_fields = select_fields(chosen, result.current, requested)
        except ValueError as exc:
            _echo_error(str(exc), as_json, dry_run)
            return 1
        if not selected_fields:
            _echo_error(
                "The chosen candidate proposes no fields to apply.",
                as_json,
                dry_run,
            )
            return 1
        try:
            edit_results = apply_lookup_fields([path], selected_fields, dry_run=dry_run)
        except AudioSuiteError as exc:
            apply_error = str(exc)
            _echo_error(apply_error, as_json, dry_run)
            return 1
        for edit_result in edit_results:
            if edit_result.written:
                state = "WRITTEN"
            elif edit_result.changed:
                state = "WOULD WRITE"
            else:
                state = "UNCHANGED"
            error = f" ({edit_result.error})" if edit_result.error else ""
            lines.append(f"    {edit_result.field}: {state}{error}")

    if as_json:
        applied = bool(candidate_index is not None)
        edit_errors = sum(1 for item in edit_results if item.error is not None)
        json_errors = 1 if apply_error else edit_errors
        if result.fatal and not applied:
            json_errors = max(json_errors, 1)
        payload = build_payload(
            "tag-edit",
            dry_run=dry_run,
            total=max(len(result.candidates), 1),
            processed=max(len(result.candidates), 1),
            skipped=0,
            errors=json_errors,
            log_entries=lines,
            path=path,
            field=(",".join(selected_fields) if applied and selected_fields else None),
            old_value=None,
            new_value=None,
            changed=sum(1 for item in edit_results if item.changed),
            written=sum(1 for item in edit_results if item.written),
            error=(
                apply_error or (result.reason if result.fatal and not applied else None)
            ),
            csv=None,
            rows_read=0,
            edits_planned=len(edit_results),
            unchanged=sum(
                1 for item in edit_results if not item.changed and item.error is None
            ),
            row_errors=[item.error for item in edit_results if item.error is not None],
            ignored_columns=[],
        )
        _echo(json_mod.dumps(payload, indent=2), required=True)
    else:
        _echo(f"  Lookup: {provider}")
        for line in lines:
            _echo(f"  {line}")
        if result.status == "ok":
            _echo(
                f"  Candidates: {len(result.candidates)}; use --candidate N "
                "to apply one."
            )
        elif result.fatal:
            _echo(f"  ERROR: {result.reason}", err=True)
    failures = sum(1 for item in edit_results if item.error is not None)
    if result.fatal and candidate_index is None:
        return 1
    if not result.candidates and candidate_index is None:
        return 0
    return 1 if failures else 0


@cli.command("tag-edit")
@click.argument(
    "path",
    type=click.Path(exists=True, path_type=str),
)
@_opt_dry_run
@_opt_json
@click.option(
    "--field",
    type=str,
    help=("Tag field to write: a key or label, or custom:NAME (single-file mode)."),
)
@click.option("--value", default=None, help="New field value.")
@click.option("--clear", is_flag=True, default=False, help="Remove the field.")
@click.option(
    "--csv",
    "csv_path",
    type=click.Path(exists=True, dir_okay=False, path_type=str),
    default=None,
    help="Import a CSV of per-file edits; PATH must be a library directory.",
)
@click.option(
    "--copy-from",
    "copy_from",
    type=click.Path(exists=True, dir_okay=False, path_type=str),
    default=None,
    help="Copy fields from this reference file onto PATH (a file or directory).",
)
@click.option(
    "--fields",
    "fields_text",
    default=None,
    help=(
        "Comma-separated fields to copy (with --copy-from) or apply "
        "(with --lookup --candidate)."
    ),
)
@click.option(
    "--lookup",
    "lookup_provider",
    type=click.Choice(["musicbrainz", "discogs", "both"]),
    default=None,
    help=("Look up metadata candidates for one file from this provider."),
)
@click.option(
    "--query",
    "lookup_query",
    default=None,
    help="Free-text lookup query; defaults to the file's artist, title and album.",
)
@click.option(
    "--candidate",
    "candidate_index",
    type=int,
    default=None,
    help="One-based lookup candidate to apply (with --lookup).",
)
def tag_edit_cli(
    path: str,
    dry_run: bool,
    json: bool,
    field: str | None,
    value: str | None,
    clear: bool,
    csv_path: str | None,
    copy_from: str | None,
    fields_text: str | None,
    lookup_provider: str | None,
    lookup_query: str | None,
    candidate_index: int | None,
) -> None:
    """Edit common tag fields, or import a CSV of per-file edits.

    \b
    Examples:
        audiosuite tag-edit /Music/track.mp3 --field title --value "New Title"
        audiosuite tag-edit /Music/track.mp3 --field comment --clear --dry
        audiosuite tag-edit /Music --csv /Music/edits.csv --dry
        audiosuite tag-edit /Music/track.mp3 --copy-from /Music/ref.flac \\
            --fields title,artist,album
        audiosuite tag-edit /Music/track.mp3 --lookup both
        audiosuite tag-edit /Music/track.mp3 --lookup musicbrainz \\
            --candidate 1 --fields artist,album,year --live
    """
    if lookup_provider is not None:
        if (
            copy_from is not None
            or csv_path is not None
            or field is not None
            or value is not None
            or clear
        ):
            raise click.UsageError(
                "--lookup cannot be combined with --field/--value/--clear/"
                "--csv/--copy-from."
            )
        if Path(path).is_dir():
            raise click.UsageError("--lookup needs a single audio file as PATH.")
        sys.exit(
            _run_lookup(
                path,
                lookup_provider,
                lookup_query,
                candidate_index,
                fields_text,
                dry_run,
                json,
            )
        )
    if candidate_index is not None or lookup_query is not None:
        raise click.UsageError("--candidate and --query need --lookup.")
    if copy_from is not None:
        if field is not None or value is not None or clear or csv_path is not None:
            raise click.UsageError(
                "--copy-from cannot be combined with --field/--value/--clear/--csv."
            )
        if fields_text is None:
            raise click.UsageError("--fields is required with --copy-from.")
        sys.exit(_run_copy(copy_from, path, fields_text, dry_run, json))

    if csv_path is not None:
        if not Path(path).is_dir():
            raise click.UsageError("--csv requires PATH to be a library directory.")
        if field is not None or value is not None or clear:
            raise click.UsageError(
                "--field/--value/--clear cannot be combined with --csv."
            )
        sys.exit(_run_import(path, csv_path, dry_run, json))

    if Path(path).is_dir():
        raise click.UsageError(
            "PATH is a directory; pass --csv FILE to import a batch of edits."
        )
    if field is None:
        raise click.UsageError("--field is required unless --csv is set.")
    if not clear and value is None:
        raise click.UsageError("--value is required unless --clear is set.")

    edit_value = None if clear else value
    processor = TagEditorProcessor()
    try:
        results = processor.apply_edits(
            [FieldEdit(path=Path(path), field=field, value=edit_value)],
            dry_run=dry_run,
        )
    except AudioSuiteError as exc:
        _echo_error(str(exc), json, dry_run)
        sys.exit(1)
    stats = summarize_results(results)
    result = results[0]

    payload = build_payload(
        "tag-edit",
        dry_run=dry_run,
        total=1,
        processed=1,
        errors=stats.errors,
        log_entries=[],
        path=path,
        field=field,
        old_value=result.old_value,
        new_value=result.new_value,
        changed=result.changed,
        written=result.written,
        error=result.error,
        csv=None,
        rows_read=0,
        edits_planned=1,
        unchanged=0,
        row_errors=[],
        ignored_columns=[],
    )
    if json:
        _echo(json_mod.dumps(payload, indent=2), required=True)
    else:
        mode = "Dry run" if dry_run else "Live update"
        _echo(f"  Mode:    {mode}")
        _echo(f"  Changed: {stats.changed}")
        _echo(f"  Written: {stats.written}")
        _echo(f"  Errors:  {stats.errors}")
        if result.error is not None:
            _echo(f"  ERROR: {result.error}", err=True)

    if stats.errors:
        sys.exit(1)
