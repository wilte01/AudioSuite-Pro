"""CLI command for Tag Field Updater.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 2.1.0: ``--no-plugin-tags`` turns off the plugin system's enabled
tag processors, and the payload counts their edits separately (Sprint 7).
Changed in 2.1.4: the command exits 1 when it reports per-file errors, the
same contract ``finish_run`` applies to the ``_run_tool`` commands (PLAN D9).
Changed in 2.2.0: the filename source (functional backlog F-01).  ``--pattern``
(or ``--action-group``) parses each file's name into tag fields and writes
them.  Filename mode **defaults to a dry run** — ``--live`` is required to
write — because a wrong split produces tags that look authoritative, and the
per-file parse is printed so a mis-parse is visible before it is written.  The
JSON payload is unchanged: the per-file detail is text/log output, and adding a
field would change the locked schema for a report no consumer asked for.
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.8.0: rule templates (WP-8).  ``--template NAME`` runs a saved
ordered list of conditional field rules; ``--preview`` prints the file / field /
before / after / rule table without writing; ``--save-template NAME`` with
repeated ``--rule JSON`` stores one; ``--list-templates`` and
``--delete-template NAME`` manage them.  Existing action groups and the slash
rule are unchanged.

Changed in 4.1.0: an omitted option uses the shared saved setting (W4-3).  With
no source flag the saved rule template wins, else a saved filename mode runs
its saved patterns, else the slash rule runs.  An explicit flag overrides the
saved choice for that run only and never writes the store.
"""

from __future__ import annotations

import json as _json_mod
import time
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

import click
from click.core import ParameterSource

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    cli,
    finish_batch,
    folder_run_lock,
)
from audio_suite_shared.cli_schema import build_payload
from tag_field_updater.core import parameters

if TYPE_CHECKING:
    from tag_field_updater.core.processor import ProcessingResult
    from tag_field_updater.utils.config import ActionGroup


@cli.command("tag-update")
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--no-plugin-tags",
    is_flag=True,
    default=False,
    help="Skip tag processors contributed by enabled plugins.",
)
@click.option(
    "--pattern",
    "patterns",
    multiple=True,
    help=(
        "Filename pattern tried in order, e.g. '%track%. %artist% - %title%'. "
        "Repeat for a fallback list; using one switches to the filename source. "
        "Omitting the flag uses the saved filename mode and patterns."
    ),
)
@click.option(
    "--action-group",
    default=None,
    help=(
        "Load a named pattern set saved in the suite config. Omitting the flag "
        "uses the saved active source."
    ),
)
@click.option(
    "--save-action-group",
    default=None,
    help="Save the patterns used by this run under this name.",
)
@click.option(
    "--list-action-groups",
    is_flag=True,
    default=False,
    help="List the saved action groups and exit.",
)
@click.option(
    "--only-fill-blanks/--overwrite",
    "only_fill_blanks",
    default=parameters.DEFAULT_ONLY_FILL_BLANKS,
    help=(
        "In filename mode, keep a tag that already has a value (default). "
        "Omitting the flag uses the saved setting."
    ),
)
@click.option(
    "--template",
    "rule_template",
    default=None,
    help=(
        "Run a saved rule template of conditional field rules. Omitting the "
        "flag uses the saved active source."
    ),
)
@click.option(
    "--preview",
    is_flag=True,
    default=False,
    help="With --template, print the file / field / before / after / rule table only.",
)
@click.option(
    "--list-templates",
    is_flag=True,
    default=False,
    help="List the saved rule templates and exit.",
)
@click.option(
    "--delete-template",
    default=None,
    help="Delete a saved rule template and exit.",
)
@click.option(
    "--save-template",
    default=None,
    help="Save the rules given with --rule under this name and exit.",
)
@click.option(
    "--rule",
    "rule_specs",
    multiple=True,
    help=(
        "Rule JSON object for --save-template, e.g. "
        '{"operation":"set","field":"genre","value":"Rock"}.'
    ),
)
@folder_run_lock
def tag_update_cli(
    directory: str,
    dry_run: bool,
    json: bool,
    no_plugin_tags: bool,
    patterns: tuple[str, ...],
    action_group: str | None,
    save_action_group: str | None,
    list_action_groups: bool,
    only_fill_blanks: bool,
    rule_template: str | None,
    preview: bool,
    list_templates: bool,
    delete_template: str | None,
    save_template: str | None,
    rule_specs: tuple[str, ...],
) -> None:
    """Scan and update tag fields from a filename pattern or the slash rule.

    Without a pattern the run applies the tool's original rule: bare '/' in
    tag values becomes '; '.  With ``--pattern`` (or ``--action-group``) each
    file's name is parsed into tag fields and those fields are written; that
    mode reports the parse for every file and runs as a **dry run** unless
    ``--live`` is passed.

    With ``--dry`` the rewrites are computed and reported but nothing is
    written: no file is saved and no undo record is created.

    \b
    Examples:
        audiosuite tag-update /Music --dry
        audiosuite tag-update /Music --live
        audiosuite tag-update /Music --no-plugin-tags
        audiosuite tag-update /Music --pattern "%track%. %artist% - %title%"
        audiosuite tag-update /Music --action-group "Bandcamp" --live
        audiosuite tag-update /Music --pattern "%artist% - %title%" \\
            --save-action-group "Plain"
        audiosuite tag-update /Music --list-action-groups
        audiosuite tag-update /Music --json
    """
    from tag_field_updater.core.filename_patterns import PatternError
    from tag_field_updater.core.processor import TagProcessor
    from tag_field_updater.core.rule_templates import (
        RuleTemplateError,
        parse_rule_specs,
    )
    from tag_field_updater.utils import config as action_config

    if list_action_groups:
        _echo_action_groups(action_config.load_action_groups())
        return

    if list_templates:
        _echo_rule_templates(action_config.load_rule_templates())
        return

    if delete_template is not None:
        if action_config.delete_rule_template(delete_template):
            _echo(f"Deleted rule template {delete_template!r}.")
        else:
            _echo(f"No saved rule template named {delete_template!r}.", err=True)
        return

    if save_template is not None:
        try:
            rules_to_save = parse_rule_specs(rule_specs)
            saved_template = action_config.save_rule_template(
                save_template, rules_to_save
            )
        except RuleTemplateError as exc:
            raise click.UsageError(str(exc)) from exc
        _echo(
            f"Saved rule template {saved_template.name!r} "
            f"({len(saved_template.rules)} rule(s)).",
            err=True,
        )
        return
    if rule_specs:
        raise click.UsageError("--rule needs --save-template.")

    ctx = click.get_current_context()
    patterns_given = ctx.get_parameter_source("patterns") is not ParameterSource.DEFAULT
    source_explicit = (
        patterns_given or action_group is not None or rule_template is not None
    )
    if rule_template is not None and (patterns_given or action_group is not None):
        raise click.UsageError(
            "--template cannot be combined with --pattern or --action-group."
        )
    # Changed in 4.1.0: no source flag means the saved active source, in the
    # same order the window resolves it: rule template, then filename mode
    # with its saved patterns, then the slash rule (D3, W4-3).
    if not source_explicit:
        saved_template_name = action_config.load_selected_template()
        if saved_template_name:
            rule_template = saved_template_name
        elif action_config.load_filename_mode():
            patterns = parameters.split_pattern_lines(action_config.load_patterns())
    if preview and rule_template is None:
        raise click.UsageError("--preview needs --template.")

    effective_patterns, effective_fill = _resolve_patterns(
        ctx,
        patterns=patterns,
        action_group=action_group,
        only_fill_blanks=only_fill_blanks,
    )

    template_obj = None
    if rule_template is not None:
        template_obj = action_config.get_rule_template(rule_template)
        if template_obj is None:
            saved_names = ", ".join(sorted(action_config.load_rule_templates()))
            raise click.UsageError(
                f"unknown rule template {rule_template!r}; saved templates: "
                f"{saved_names or 'none'}"
            )
        if preview:
            dry_run = True
        elif ctx.get_parameter_source("dry_run") == ParameterSource.DEFAULT:
            dry_run = True
            _echo(
                "Rule template mode defaults to a dry run; pass --live to "
                "write the matching rules.",
                err=True,
            )

    filename_mode = bool(effective_patterns) and template_obj is None
    if filename_mode and ctx.get_parameter_source("dry_run") == ParameterSource.DEFAULT:
        # The parse is the risky half: a wrong split writes plausible wrong
        # tags and the file looks tagged afterwards.  Writing therefore needs
        # a deliberate --live, not merely the absence of --dry.
        dry_run = True
        _echo(
            "Filename mode defaults to a dry run; pass --live to write the "
            "parsed values.",
            err=True,
        )

    if save_action_group is not None:
        if not filename_mode:
            raise click.UsageError(
                "--save-action-group needs --pattern (or --action-group) to "
                "save: there is nothing to store otherwise."
            )
        saved = action_config.save_action_group(
            save_action_group,
            effective_patterns,
            only_fill_blanks=effective_fill,
        )
        _echo(
            f"Saved action group {saved.name!r} ({len(saved.patterns)} pattern(s)).",
            err=True,
        )

    try:
        processor = TagProcessor(
            plugins=not no_plugin_tags,
            patterns=effective_patterns,
            only_fill_blanks=effective_fill,
            rule_template=template_obj,
        )
    except PatternError as exc:
        # A bad pattern is a usage error, reported before any file is touched:
        # a half-tagged library is worse than a refused run.
        raise click.UsageError(str(exc)) from exc

    started = time.monotonic()
    with active_batch("tag_field_updater", "tag_edit"):
        results = processor.scan_directory(directory, dry_run=dry_run)

    stats = processor.stats

    # processed_files counts every file the scan attempted, so skipped and
    # failed files are already inside it (the shared schema's rule).
    payload = build_payload(
        "tag-update",
        dry_run=dry_run,
        total=stats.processed_files,
        processed=stats.processed_files,
        skipped=stats.skipped_files,
        errors=stats.error_files,
        duration_secs=time.monotonic() - started,
        log_entries=[],
        directory=directory,
        updated=stats.updated_files,
        plugin_updates=processor.plugin_changes,
        plugin_errors=processor.plugin_errors,
    )

    if json:
        _echo(_json_mod.dumps(payload, indent=2), required=True)
    else:
        if filename_mode:
            _echo_parses(results, dry_run=dry_run)
        if template_obj is not None and preview:
            _echo_rule_preview(results)
        updated_label = "would update" if dry_run else "updated"
        _echo(
            f"  Files processed: {stats.processed_files}\n"
            f"  Files {updated_label}: {stats.updated_files}\n"
            f"  Files skipped:   {stats.skipped_files}\n"
            f"  Errors:          {stats.error_files}"
        )
    # The payload's ``errors`` is what the status reports; a plugin failure is
    # counted in ``plugin_errors`` and is never fatal by contract.
    finish_batch(stats.error_files)


def _resolve_patterns(
    ctx: click.Context,
    *,
    patterns: tuple[str, ...],
    action_group: str | None,
    only_fill_blanks: bool,
) -> tuple[tuple[str, ...], bool]:
    """Work out which patterns and write mode this run uses.

    Precedence is deliberate: an explicitly typed ``--pattern`` beats the
    saved group's patterns, and an explicitly passed
    ``--only-fill-blanks``/``--overwrite`` beats the group's stored mode.  A
    group is a starting point, not an override of what the user just typed.
    When no fill flag is passed, a named group supplies its stored mode;
    otherwise the saved blank-fill preference supplies it (W4-3).

    Args:
        ctx: The click context, used to tell "passed" from "default".
        patterns: ``--pattern`` values in the order given.
        action_group: Name of a saved group, or None.
        only_fill_blanks: The flag's value as click resolved it.

    Returns:
        ``(patterns, only_fill_blanks)`` for the run.  Empty patterns mean the
        slash rule.

    Raises:
        click.UsageError: If the named group is not saved.
    """
    from tag_field_updater.utils import config as action_config

    effective = tuple(patterns)
    fill_explicit = (
        ctx.get_parameter_source("only_fill_blanks") is not ParameterSource.DEFAULT
    )
    fill = only_fill_blanks if fill_explicit else action_config.load_only_fill_blanks()

    if action_group is not None:
        group = action_config.get_action_group(action_group)
        if group is None:
            saved = ", ".join(sorted(action_config.load_action_groups())) or "none"
            raise click.UsageError(
                f"unknown action group {action_group!r}; saved groups: {saved}"
            )
        if not effective:
            effective = group.patterns
        if not fill_explicit:
            fill = group.only_fill_blanks

    return effective, fill


def _echo_rule_templates(groups: Mapping[str, Any]) -> None:
    """Print the saved rule templates and their rules in a readable block.

    Args:
        groups: Name → :class:`RuleTemplate`, as loaded from the shared config.
    """
    if not groups:
        _echo(
            "No rule templates saved.  Save one with --save-template NAME --rule JSON."
        )
        return
    _echo(f"Saved rule templates ({len(groups)}):")
    for name, template in groups.items():
        _echo(f"  {name}")
        for index, rule in enumerate(template.rules, start=1):
            _echo(f"      {index}. {rule.describe()}")


def _echo_rule_preview(results: Sequence[ProcessingResult]) -> None:
    """Print the preview table: file, field, before, after and rule."""
    from tag_field_updater.core.rule_templates import format_preview_row

    rows = 0
    _echo("Rule preview (file | field | before -> after | rule):")
    for result in results:
        if result.error is not None:
            _echo(f"  [ERROR] {result.file_path.name}: {result.error}")
            continue
        for outcome in result.rule_outcomes:
            if not outcome.fired:
                continue
            _echo(f"  {format_preview_row(outcome)}")
            rows += 1
    if rows == 0:
        _echo("  (no rule condition matched any file)")


def _echo_action_groups(groups: Mapping[str, ActionGroup]) -> None:
    """Print the saved action groups in a readable block.

    Args:
        groups: Name → group, as loaded from the shared config.
    """
    if not groups:
        _echo(
            "No action groups saved.  Save one with "
            '--pattern "..." --save-action-group NAME.'
        )
        return
    _echo(f"Saved action groups ({len(groups)}):")
    for name, group in groups.items():
        _echo(f"  {name}")
        for pattern in group.patterns:
            _echo(f"      {pattern}")
        mode = "only fill blanks" if group.only_fill_blanks else "overwrite existing"
        _echo(f"      mode: {mode}")


def _echo_parses(results: Sequence[ProcessingResult], *, dry_run: bool) -> None:
    """Print one line per file: what its name parsed to, and what was done.

    A dry run's whole job is to make a mis-parse visible before it is written,
    so this prints the captured fields, not just the file name.  A file whose
    name matched no pattern is printed too: silence would look like a clean
    library.

    Args:
        results: The scan's per-file results.
        dry_run: Whether the run wrote nothing.
    """
    verb = "would write" if dry_run else "wrote"
    for result in results:
        name = result.file_path.name
        if not result.filename_pattern:
            if result.error is None:
                _echo(f"  [NO MATCH] {name}")
            continue
        rendered = " ".join(
            f"{field}='{value}'" for field, value in result.filename_fields
        )
        _echo(f"  [PARSED] {name} -> {rendered}")
        if result.tags_updated:
            _echo(f"             {verb}: {', '.join(result.tags_updated)}")
        if result.skipped_fields:
            _echo(f"             kept existing: {', '.join(result.skipped_fields)}")
