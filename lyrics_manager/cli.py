"""CLI command for Lyrics Manager.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).
Changed in 2.9.0: the summary and the JSON document go through
``cli_base._echo``, so a console that rejects Click's writer still shows the
run's outcome, and a ``--json`` document that cannot be written exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``. A launcher that starts the command once per selected track
- MusicBee's external application does - leaves one run doing the work and
the others refused before they read a file (exit 1, no writes).

Changed in 3.1.0: an omitted ``--provider``, ``--request-timeout``, ``--skip-existing``
or ``--plain-fallback`` uses the value the window last saved; the documented default
applies only when nothing is saved.

Changed in 3.2.0: the command takes the shared ``--recursive`` /
``--no-recursive`` pair; omitting it uses the scope the window last saved.
Changed in 4.1.0: every option's default, type and bounds come from the shared
parameter definitions, an out-of-range or off-step value is refused through
the shared slider check, and omitting ``--parallel`` or ``--workers`` uses the
saved setting too (W3-8).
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
from audio_suite_shared.parameter_spec import ParameterSpec, slider_value_error

from .core import parameters
from .core.providers import get_provider_names
from .utils import config as prefs


def _slider_callback(spec: ParameterSpec) -> object:
    """Return a Click callback that refuses a bad shared slider value."""

    def _validate(ctx: click.Context, param: click.Parameter, value: object) -> object:
        error = slider_value_error(spec, value)
        if error:
            raise click.BadParameter(error, ctx=ctx, param=param)
        return value

    return _validate


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--parallel/--no-parallel",
    default=bool(parameters.PARALLEL.default),
    help=(
        "Use parallel network lookups. Omitting the flag uses the saved "
        "setting; this value is the fallback."
    ),
)
@click.option(
    "--workers",
    default=int(parameters.WORKERS.default),
    type=int,
    callback=_slider_callback(parameters.WORKERS),
    help=(
        f"Number of parallel workers ({int(parameters.WORKERS.minimum or 0)}-"
        f"{int(parameters.WORKERS.maximum or 0)}; default: "
        f"{int(parameters.WORKERS.default)}). Omitting the flag uses the saved "
        "setting; this value is the fallback."
    ),
)
@click.option(
    "--provider",
    default=parameters.PROVIDER.default,
    show_default=True,
    help=(
        "Lyric source provider. Choices: "
        + ", ".join(get_provider_names())
        + ". Omitting the flag uses the provider the window last saved."
    ),
)
@click.option(
    "--request-timeout",
    default=float(parameters.TIMEOUT.default),
    type=float,
    callback=_slider_callback(parameters.TIMEOUT),
    show_default=True,
    help=(
        "Per-request timeout in seconds ("
        f"{int(parameters.TIMEOUT.minimum or 0)}-"
        f"{int(parameters.TIMEOUT.maximum or 0)} in steps of "
        f"{int(parameters.TIMEOUT.step or 1)}; default "
        f"{float(parameters.TIMEOUT.default):g}). Omitting the flag uses the "
        "saved timeout; this value is the fallback."
    ),
)
@click.option(
    "--skip-existing/--no-skip-existing",
    default=bool(parameters.SKIP_EXISTING.default),
    show_default=True,
    help=(
        "Skip files that already contain lyrics. Omitting the flag uses the "
        "saved setting; this value is the fallback."
    ),
)
@click.option(
    "--plain-fallback/--no-plain-fallback",
    default=bool(parameters.PLAIN_FALLBACK.default),
    show_default=True,
    help=(
        "Store unsynced lyrics when no synced lyrics are available. Omitting "
        "the flag uses the saved setting; this value is the fallback."
    ),
)
@click.option(
    "--recursive/--no-recursive",
    "recursive",
    default=bool(parameters.RECURSIVE.default),
    help=(
        "Also read the selected folder's sub-folders. Omitting the flag "
        "uses the saved setting; this value is the fallback."
    ),
)
@folder_run_lock
def lyrics(
    directory: str,
    dry_run: bool,
    json: bool,
    provider: str,
    request_timeout: float,
    skip_existing: bool,
    plain_fallback: bool,
    parallel: bool,
    workers: int,
    recursive: bool,
) -> None:
    """Fetch and embed lyrics for audio files in DIRECTORY.

    Files are matched to the remote lyric source by their artist and title
    tags.  Files whose tags are missing or contain "Unknown" are skipped.
    """
    from click.core import ParameterSource

    from .core.file_processor import run_fetch
    from .core.providers import LyricProviderError, get_provider

    # A flag the user did not pass means "what the Setup tab last used", not a
    # second default written here: the window and a headless run must tag the
    # same files the same way.
    ctx = click.get_current_context()
    if ctx.get_parameter_source("provider") is ParameterSource.DEFAULT:
        provider = prefs.load_provider()
    if ctx.get_parameter_source("request_timeout") is ParameterSource.DEFAULT:
        request_timeout = float(prefs.load_request_timeout())
    if ctx.get_parameter_source("skip_existing") is ParameterSource.DEFAULT:
        skip_existing = prefs.load_skip_existing()
    if ctx.get_parameter_source("plain_fallback") is ParameterSource.DEFAULT:
        plain_fallback = prefs.load_plain_fallback()
    if ctx.get_parameter_source("recursive") is ParameterSource.DEFAULT:
        recursive = prefs.load_recursive()
    if ctx.get_parameter_source("parallel") is ParameterSource.DEFAULT:
        parallel = prefs.load_parallel()
    if ctx.get_parameter_source("workers") is ParameterSource.DEFAULT:
        workers = int(prefs.load_workers())

    try:
        get_provider(provider)
    except LyricProviderError as exc:
        raise click.ClickException(
            f"Unknown lyric provider: '{provider}'. "
            f"Available: {', '.join(get_provider_names())}."
        ) from exc

    with active_batch("lyrics_manager", "tag_edit"):
        result = _run_tool(
            "Lyrics Manager",
            run_fetch,
            dir_path=directory,
            is_dry_run=dry_run,
            provider_name=provider,
            request_timeout=request_timeout,
            skip_existing=skip_existing,
            plain_fallback=plain_fallback,
            parallel_mode=parallel,
            max_workers=workers,
            recursive=recursive,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("lyrics", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
