"""cli_base.py — Shared CLI infrastructure for audiosuite click commands.

Houses the click Group, shared options, the _Result collector, and the
_run_tool helper that every tool CLI handler uses.

Changed in 1.4.0: the headless slot shims are sized from
``default_max_workers()``.  They defaulted to a fixed 4 while the worker
default became the CPU-derived count (PLAN D56), so a CLI run on five or more
files handed a worker ``slot_idx`` 4 and the shim list raised ``IndexError`` —
the file was reported as an unexplained error.  They also grow to an explicit
``--workers`` value above the default, so the count a user asks for always has
a shim for every index (D66).

Changed in 1.0.1: fixes ``_run_tool``'s ``on_progress`` to accept the positional call
form the analysis workflow uses.
Changed in 1.4.0: the console handler now honours ``--log-level`` too, so a
WARNING run no longer prints the DEBUG processing detail and its stack traces.
Changed in 1.4.0: ``_Result.to_payload()`` is the single JSON exit point for
every tool, so all commands publish the core keys defined in
``audio_suite_shared.cli_schema`` (PLAN D82).
Changed in 1.4.0: every command warns once when the installed package
version differs from the checkout, pointing at ``uv run audiosuite``.
Changed in 1.4.1: the JSON contract covers failures too.  A group-level
``main()`` override publishes a schema-valid payload for a usage error
(exit 2) and for any other ``ClickException`` (its exit code), so a
consumer never has to parse stderr; the human line still goes to stderr,
text mode is unchanged, and ``RunFailure(already_reported=True)`` lets a
command that printed its own document exit non-zero without a second one
(PLAN D91).
Changed in 1.4.1: ``--json-schema`` prints the committed document file rather
than regenerating it, so a consumer receives the shipped artifact including
its per-command example payloads and fatal-error documents (PLAN D104, D105).
Changed in 1.4.1: ``finish_run`` gives a *fatal* run exit 1 after its payload
is printed, while a run whose only losses were per-file keeps its command's
exit status (PLAN D92).

Changed in 2.1.0: ``_command_path`` takes any grouped command the schema declares
(``plugins list``), not only ``cue``'s subcommands.
Changed in 2.1.4: ``finish_run`` now exits 1 when the run finished with
per-file errors, not only when it crashed, and ``finish_batch`` applies that
same rule to a command that builds its own payload.  The exit contract is 0 =
clean (skips included), 1 = completed with per-file errors or crashed, 2 =
usage (Click's own); ``--json`` payloads are unchanged (PLAN D9, D22).

Changed in 2.9.1: ``_run_tool`` reports a run that called ``on_error`` and
never completed as the one failed item, so a command that stopped before
doing its work exits 1 and its ``--json`` document carries the reason in
``error``.  A run that reports worker errors and still completes keeps the
completion's own count.

Changed in 2.9.0: every console line goes through ``_echo``, which writes to
``sys.stdout``/``sys.stderr`` instead of ``click.echo`` - Click's Windows
console writer raises ``OSError: Windows error: 6`` for every write in a
PowerShell console.  A failed advisory write is recorded and the run
continues; a ``--json`` payload passes ``required=True``, so an
undeliverable document exits 1 instead of looking like a clean run.

Changed in 3.0.0: a usage error is presented through ``_echo`` too.  The
group handler still called Click's ``ClickException`` presenter - the
last ``click.echo`` path in the CLI - so when Click's Windows console
writer raised inside the handler no other handler could catch it: the
usage message was lost, the exit status became 1 instead of 2, and
``sys.excepthook`` logged a CRITICAL traceback (2026-11-27,
``Directory '...mp3' is a file.``).  Help pages follow the same rule: Click's
own ``--help`` callback ends in ``click.echo`` too, and a help page is a
normal exit rather than a failure, so no handler can see that ``OSError``
either - the group and every command it holds now present ``--help`` through
``_echo``.

Changed in 3.0.0: the per-program log records the command line.  The group
callback logged nothing and ``--log-level``'s WARNING default set the
per-program handler to WARNING, so ``logs/audiosuite_cli.log`` was created
empty and a refused command left no trace of itself (2026-11-28).  The
invocation is now recorded at INFO, the file's floor stays at INFO whatever
the console level, and a command Click refuses before the group callback -
including one it cannot resolve - is recorded at WARNING in both logs (D159).

Changed in 3.0.0: that failure record stays off the console.  It was logged
and also echoed by the console handler, so a default ``--log-level WARNING``
run printed the same refusal twice; the record is marked
``PRESENTED_ON_CONSOLE`` and the console handler drops it, while both log
files keep it (D159).

Changed in 3.0.0: ``--version`` is written through ``_echo`` too.  It was the
last Click console write left in the CLI: ``click.version_option``'s callback
ends in ``click.echo``, and, like a help page, it exits normally, so no handler
in ``GroupedHelpGroup.main`` could catch the Windows console writer's
``OSError: Windows error: 6`` - the version line went with it (D160).  The
option keeps Click's flag, help text, wording (``audiosuite, version <v>``)
and exit status; only its presenter is replaced.

Changed in 3.0.0: ``folder_run_lock`` is the shared one-run-per-folder guard.
A launcher can start a batch command once per selected file - MusicBee's
external application hands every instance the same album folder - and ten
copies then read and write the same tags and query the same service at once
(2026-11-29).  The decorator takes the run lock from
``audio_suite_shared.run_lock`` before the command touches a file, so the
extra launches report why they did nothing instead of duplicating the work.
The lock belongs to the folder, not to one command's name: two different
tools rewriting one album's tags collide exactly as two copies of one tool do,
so every writing command contends for the same lock and the refusal names the
holder.  It lives here, not in one command, so any command with the shared
folder argument adopts it with one line.

Changed in 3.0.0: a launcher's console window is hidden at once and shown
again by the run that starts working.  Windows opened a command window for
every process a player launched once per selected track, so a ten-track
selection showed ten windows; ``_echo`` now shows a hidden window before it
writes, and a run refused by the folder guard keeps its window hidden while
it reports why, so the one window left is the run doing the work
(``audio_suite_shared.console_window``).

Changed in 3.0.0: every command accepts ``--end/--no-end`` for its console
window, so a launcher's window can stay open for the summary to be read.
The flag is a command option like ``--json`` - after the subcommand, as in
``audiosuite bpm "D:/Music" --no-end`` - and the hold runs in
``GroupedHelpGroup.main``'s ``finally``, so every exit status survives it and
the folder lock a command held is already released.  It waits only for a
terminal whose window is visible, so a script, a pipe and a burst's refused
launches (hidden by the same release) return at once.  ``--noend`` is the same
flag under the spelling the pair would derive.  ``spectrogram`` already owns
``--end`` as its render window in seconds, so that one command takes
``--no-end`` alone.

Changed in 3.2.0: adds ``_opt_recursive``, the one ``--recursive/--no-recursive``
switch a per-file tool's command adopts; its default is
``DEFAULT_RECURSIVE_SCAN``, never a literal (REC-1).

Changed in 4.1.0: adds ``slider_option_callback``, the one Click callback
that refuses a bad slider value with the shared message (W4-7).
"""

from __future__ import annotations

import errno
import functools
import json
import logging
import shlex
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from queue import Queue
from typing import Any, Callable, TypeVar, cast

import click

from audio_suite_shared import console_window
from audio_suite_shared.cli_schema import TOOL_IDS, error_payload
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN, default_max_workers
from audio_suite_shared.logging_setup import (
    PRESENTED_ON_CONSOLE,
    quiet_presented_records,
)
from audio_suite_shared.logging_setup import configure_logging as configure_logging
from audio_suite_shared.parameter_spec import ParameterSpec, slider_value_error
from audio_suite_shared.project_version import declared_version
from audio_suite_shared.run_lock import describe_holder, single_instance

logger = logging.getLogger(f"audio_suite.{__name__}")


def slider_option_callback(
    spec: ParameterSpec | None,
) -> Callable[[click.Context, click.Parameter, object], object] | None:
    """Return a Click callback that refuses a bad shared slider value.

    Args:
        spec: Slider specification that supplies the bounds and step, or
            ``None`` for an option that has no slider spec.

    Returns:
        A Click callback that raises ``click.BadParameter`` with the shared
        validation message when *spec* rejects the value, or ``None`` when
        *spec* is ``None``.
    """
    if spec is None:
        return None

    def _validate(ctx: click.Context, param: click.Parameter, value: object) -> object:
        error = slider_value_error(spec, value)
        if error:
            raise click.BadParameter(error, ctx=ctx, param=param)
        return value

    return _validate


def _echo(
    message: str = "",
    *,
    err: bool = False,
    nl: bool = True,
    required: bool = False,
) -> None:
    """Write one line to stdout or stderr without Click's console writer.

    Click 8.5's Windows console writer raises ``OSError: Windows error: 6``
    (an invalid handle) for every write when the CLI runs in a PowerShell
    console, so ``click.echo`` aborted a run before its first file and lost
    a finished run's summary (2026-11-24/25).  ``sys.stdout`` and
    ``sys.stderr`` - the streams logging already writes to - accept the same
    text, so every CLI line goes through here.

    A write that fails anyway is recorded at ERROR and, unless *required*,
    the command continues: an advisory line must not stop a batch.  A
    *required* payload is one the caller must deliver - the ``--json``
    document - so a consumer never sees exit 0 with an empty stdout: the
    failure is reported on stderr and the run exits 1.  A detached stream
    (``sys.stdout is None`` under a windowless launcher, or a closed
    handle) counts as a failed write.

    Args:
        message: The line to write.
        err: Write to stderr instead of stdout.
        nl: Append a newline.
        required: Fail visibly (exit 1) when the write cannot happen.
    """
    console_window.show_own_console()
    stream = sys.stderr if err else sys.stdout
    try:
        if stream is None:
            raise ValueError("no output stream attached")
        stream.write(message + ("\n" if nl else ""))
        stream.flush()
    except (OSError, ValueError) as exc:
        # One ERROR per line would bury the run it is meant to report, so
        # an advisory failure is DEBUG; an undelivered payload is the ERROR.
        level = logging.ERROR if required else logging.DEBUG
        logger.log(
            level, "Could not write to %s: %s", "stderr" if err else "stdout", exc
        )
        if required:
            _echo(f"ERROR: could not write the payload to stdout: {exc}", err=True)
            raise SystemExit(1) from exc


# ── tkinter-free shims ────────────────────────────────────────────────────


class _NullStringVar:
    """Drop-in for tk.StringVar that discards all values."""

    def set(self, value: Any) -> None:
        pass

    def get(self) -> str:
        return ""


def _make_slot_vars(n: int | None = None) -> list[_NullStringVar]:
    """Return *n* headless slot variables (default: the worker default).

    The count must cover every ``slot_idx`` a default-sized pool can hand out:
    processors derive indices from ``range(max_workers)``, so a shorter list is
    an IndexError waiting for the fifth file.
    """
    count = default_max_workers() if n is None else n
    return [_NullStringVar() for _ in range(count)]


def _make_slot_queue(n: int | None = None) -> Queue[Any]:
    """Return a preloaded slot-id queue (default: the worker default)."""
    count = default_max_workers() if n is None else n
    q: Queue[Any] = Queue()
    for i in range(count):
        q.put(i)
    return q


# ── Result collector ──────────────────────────────────────────────────────


@dataclass
class _Result:
    """Collects the on_complete summary from a tool run."""

    total: int = 0
    processed: int = 0
    skipped: int = 0
    errors: int = 0
    duration_secs: float = 0.0
    log_entries: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    #: The run crashed instead of finishing (``_run_tool`` caught an exception).
    #: Kept apart from ``errors`` so the counts stay reportable - a negative
    #: sentinel in ``errors`` reached the text summary as "-1 errors", and the
    #: JSON schema's ``minimum: 0`` could not express it (PLAN D92).
    fatal: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration_str"] = f"{self.duration_secs:.1f}s"
        d.pop("fatal")
        return d

    def to_payload(
        self, command: str, *, dry_run: bool = False, **overrides: Any
    ) -> dict[str, Any]:
        """Serialise this run to its command's locked JSON schema.

        Tool-specific completion fields (BPM's ``skipped_files``, the
        fingerprinter's ``results``) arrive in ``extra`` and are published at
        the top level, next to the core keys.  Building the payload here — not
        in each CLI — is what keeps the core key names identical everywhere.

        Args:
            command:   CLI path, a key of ``cli_schema.TOOL_IDS``.
            dry_run:   Whether the run's ``--dry`` flag was in effect.
            **overrides: Tool-specific fields that must be serialised rather
                       than passed through (the fingerprinter's result objects
                       become dicts), replacing the same key in ``extra``.

        Returns:
            The payload, ready for ``json.dumps``.
        """
        from audio_suite_shared.cli_schema import build_payload, extras_for

        # Only the fields the schema declares are public.  Completion callbacks
        # also carry internal detail (enhancer result objects, log-line lists);
        # publishing it would make every new internal field a JSON change, so it
        # stays out and is noted at DEBUG for anyone debugging a missing field.
        declared = set(extras_for(command)) | {"error"}
        ignored = sorted(set(self.extra) - declared)
        if ignored:
            logger.debug(
                "%s JSON payload omits undeclared completion field(s) %s",
                command,
                ignored,
            )
        fields: dict[str, Any] = {
            key: value for key, value in self.extra.items() if key in declared
        }
        fields.update(overrides)
        return build_payload(
            command,
            dry_run=dry_run,
            total=self.total,
            processed=self.processed,
            skipped=self.skipped,
            errors=self.errors,
            duration_secs=self.duration_secs,
            log_entries=self.log_entries,
            **fields,
        )


# ── Run helper ────────────────────────────────────────────────────────────


def _run_tool(
    tool_name: str,
    run_fn: Callable[..., None],
    **kwargs: Any,
) -> _Result:
    """Execute a tool's run_* function with terminal callbacks."""
    result = _Result()
    # An explicit --workers above the suite default must get shims for every
    # index the pool will hand out, not just the default count (D66).
    requested_workers = kwargs.get("max_workers")
    slot_count = default_max_workers()
    if isinstance(requested_workers, int) and requested_workers > slot_count:
        slot_count = requested_workers
    slot_vars = _make_slot_vars(slot_count)
    slot_queue = _make_slot_queue(slot_count)
    error_msg: list[str] = []
    completed = False

    def on_progress(
        processed: int = 0,
        total: int = 0,
        skipped: int = 0,
        errors: int = 0,
        display_text: str = "",
        **_ignored: Any,
    ) -> None:
        # The documented ProgressCallback contract is
        # ``(processed, total, skipped, errors, display_text)`` and two call
        # styles reach this callback: ``run_parallel_processing`` passes it
        # straight to ``create_progress_tracker`` (keyword call), while
        # ``run_analysis_workflow`` wraps it in a positional lambda.  A
        # positional-or-keyword signature satisfies both; a ``**kwargs``-only
        # signature silently rejected the positional form and crashed every
        # CLI run on the first file.  ``**_ignored`` absorbs the tool-specific
        # counters a callback may also send (the enhancer's ``done=``): a
        # missing parameter made every file fail with "Worker error" in JSON
        # and text mode alike.
        if display_text:
            _echo(f"  {display_text}", err=True)
        elif total:
            _echo(f"  [{processed}/{total}]", err=True)

    def on_complete(**cb_kwargs: Any) -> None:
        nonlocal completed
        completed = True
        result.total = cb_kwargs.get("total", 0)
        result.processed = cb_kwargs.get("processed", 0)
        result.skipped = cb_kwargs.get("skipped", 0)
        result.errors = cb_kwargs.get("errors", 0)
        result.duration_secs = cb_kwargs.get("duration_secs", 0.0)
        result.log_entries = cb_kwargs.get("log_entries", [])
        for k, v in cb_kwargs.items():
            if k not in (
                "total",
                "processed",
                "skipped",
                "errors",
                "duration_secs",
                "log_entries",
            ):
                result.extra[k] = v

    def on_error(msg: str) -> None:
        error_msg.append(msg)
        _echo(f"  ERROR: {msg}", err=True)

    kwargs.setdefault("slot_vars", slot_vars)
    kwargs.setdefault("slot_queue", slot_queue)
    kwargs.setdefault("on_progress", on_progress)
    kwargs.setdefault("on_complete", on_complete)
    kwargs.setdefault("on_error", on_error)

    _echo(f"Starting {tool_name}...", err=True)
    start = time.monotonic()
    try:
        run_fn(**kwargs)
    except Exception as exc:
        logger.error("FATAL error in %s: %s", tool_name, exc, exc_info=True)
        _echo(f"  FATAL: {exc}", err=True)
        # The crash left one run unfinished, so it counts as one failed item:
        # the payload stays schema-valid and the text summary cannot print a
        # negative count.  ``fatal`` is what ``finish_run`` turns into exit 1.
        result.errors = 1
        result.fatal = True
        # The JSON payload must say why the run failed; ``error`` is the one
        # field every command may carry (cli_schema.error_payload), so a
        # consumer needs no separate failure shape.
        result.extra["error"] = str(exc)
        result.duration_secs = time.monotonic() - start
        return result

    result.duration_secs = time.monotonic() - start
    if error_msg and not completed:
        # `on_error` fired and no completion followed: the run stopped
        # before it did its work (an empty folder, a folder of containers
        # the tag layer cannot read, a missing engine), so it is the one
        # failed item the exit contract reports - and the payload must say
        # why, or a `--json` consumer reads a clean zero.  A run that
        # reports worker errors and then completes is already counted by
        # its completion, so it keeps that count and gains no `error`.
        result.errors = max(result.errors, 1)
        result.extra.setdefault("error", "; ".join(error_msg))
    if error_msg:
        _echo(f"Finished with errors: {', '.join(error_msg)}", err=True)
    else:
        _echo(f"Finished in {result.duration_secs:.1f}s.", err=True)
    return result


def finish_run(result: _Result) -> None:
    """Apply the run exit contract, after the payload is on stdout.

    The contract is **0** = clean (skips included), **1** = the run completed
    with per-file errors or crashed, **2** = usage (Click's own).  Every command
    calls this *after* it has printed its JSON or text payload, so a caller
    sees the reason and the status together.

    ``_run_tool`` flags a caught exception with ``fatal`` because the tool never
    produced a completion summary, but the exit status is the same: a scheduler
    cannot act on "0 with 3 errors in the payload" any more than it can on "0
    with a FATAL line" - which is exactly what ``convert`` did when it
    converted none of its input (audit R-06).  A skipped file is not an error,
    so an all-skipped tree still exits 0.

    Args:
        result: The collector ``_run_tool`` returned.

    Raises:
        SystemExit: With status 1 when the run failed fatally or finished with
            per-file errors.
    """
    finish_batch(1 if result.fatal else result.errors)


def finish_batch(errors: int) -> None:
    """Apply the run exit contract to a command that builds its own payload.

    A command that reports a per-file ``errors`` count without going through
    ``_run_tool`` must reach the same status; this is that single rule, so a
    future command cannot invent a third reading of the same number (PLAN D22).

    Args:
        errors: The error count the command published in its payload.

    Raises:
        SystemExit: With status 1 when *errors* is non-zero.
    """
    if errors > 0:
        raise SystemExit(1)


# ── Shared CLI options ────────────────────────────────────────────────────


_opt_dry_run = click.option(
    "--dry/--live", "dry_run", default=False, help="Analyse only, do not write tags."
)
_opt_json = click.option("--json/--text", default=False, help="Output results as JSON.")
_opt_parallel = click.option(
    "--parallel/--no-parallel",
    default=False,
    help="Use process-level parallelism for CPU-bound stages (bypasses GIL).",
)
_opt_workers = click.option(
    "--workers",
    default=None,
    type=int,
    help=f"Number of parallel workers (default: {default_max_workers()}).",
)
_opt_recursive = click.option(
    "--recursive/--no-recursive",
    "recursive",
    default=DEFAULT_RECURSIVE_SCAN,
    help=(
        "Also scan sub-folders, keeping each file's path relative to the "
        f"scanned folder (default: {'on' if DEFAULT_RECURSIVE_SCAN else 'off'})."
    ),
)
_opt_dir = click.argument("directory", type=click.Path(exists=True, file_okay=False))


# ── One run per folder ─────────────────────────────────────────────────────

_F = TypeVar("_F", bound=Callable[..., Any])


def folder_run_lock(func: _F) -> _F:
    """Let only one run of this command process a folder at a time.

    Apply it directly above ``def`` in a command that takes the shared
    ``DIRECTORY`` argument - after ``@cli.command()`` and the options::

        @cli.command()
        @_opt_dir
        @folder_run_lock
        def bpm(directory: str, ...) -> None:
            ...

    A launcher that starts a command once per selected file - MusicBee's
    external application does, and ten selected tracks therefore start ten
    processes over one album - hands every instance the same folder.  The
    first run takes the lock from :mod:`audio_suite_shared.run_lock` under the
    command's own name and does the work; the others raise a
    ``ClickException`` before touching a file, which the run-exit contract
    already turns into exit 1, a reason on stderr, and a schema-valid fatal
    document under ``--json``.

    The lock is the folder's, not this command's: a ``lyrics`` run and a
    ``bpm`` run over one album save the whole tag block each, so the later
    write silently drops the other's frames.  Every writing command therefore
    contends for the same lock, and the refusal names the holder so the user
    can see what is working the folder.  A command whose whole job is reading
    (a library scan) must not adopt this decorator - the guard protects files
    that are being rewritten.  A writing command's ``--dry`` run still takes
    it: the flag is threaded by hand through every layer, so treating it as
    proof that no write can happen is the assumption a broken dry run
    violates.

    Args:
        func: The command callback Click registered.

    Returns:
        The wrapped callback.  A callback called without a ``directory`` - a
        direct call in a test, say - runs unguarded rather than failing.
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> None:
        directory = kwargs.get("directory")
        if directory is None and args:
            directory = args[0]
        if directory is None:
            func(*args, **kwargs)
            return
        ctx = click.get_current_context(silent=True)
        # A command's own name is the scope, so two different commands over one
        # folder never refuse each other.  Click's name is optional; the
        # callback's falls back for a direct call outside a Click context.
        command = (ctx.command.name if ctx is not None else None) or func.__name__
        with single_instance(directory, command=command) as is_only_run:
            if not is_only_run:
                # Another process holds this folder - this command or another
                # writing one, since a tag save rewrites the whole block.  It
                # reads and writes the same files, so this run would only
                # duplicate its work, its requests and its tag writes: report
                # that, naming the holder when it can be read, and leave it.
                holder = describe_holder(directory)
                detail = f": {holder}" if holder else ""
                console_window.suppress_console_restore()
                logger.warning(
                    "Another audiosuite run is already processing %s%s; this "
                    "run did nothing",
                    directory,
                    detail,
                )
                raise click.ClickException(
                    "Another audiosuite run is already processing this folder"
                    f"{detail}; this run did nothing."
                )
            console_window.show_own_console()
            func(*args, **kwargs)

    return cast(_F, wrapper)


# ── Grouped help rendering (plan G2) ────────────────────────────────────

#: Human-readable headings for the manifest's ``category`` values.  The
#: grouping itself is *not* re-declared here: the categories come from
#: ``tool_plugin`` (the single source of truth) and only the wording is
#: local.  Order here is the order the sections appear in ``--help``.
_CATEGORY_HEADINGS: tuple[tuple[str, str], ...] = (
    ("enrich", "Analysis and tag enrichment"),
    ("refinery", "Multi-stage DSP pipeline"),
    ("utility", "Library and conversion utilities"),
)

_OTHER_HEADING = "Other commands"


def _command_groups(
    group: click.Group, ctx: click.Context
) -> list[tuple[str, list[str]]]:
    """Bucket the group's commands into the sections of ``--help``.

    Args:
        group: The Click group whose commands should be bucketed.
        ctx: The active context, which Click's ``list_commands`` requires.

    Returns:
        ``(heading, commands)`` pairs in display order.  Commands with no
        manifest entry land in a trailing "Other commands" section, so a
        newly registered command can never be silently dropped from the help
        (the contract test asserts every command appears in exactly one
        bucket).
    """
    from audio_suite_shared.tool_plugin import get_registry

    buckets: dict[str, list[str]] = {key: [] for key, _ in _CATEGORY_HEADINGS}
    claimed: set[str] = set()
    for manifest in get_registry().all:
        if not manifest.cli_command:
            continue
        claimed.add(manifest.cli_command)
        buckets.setdefault(manifest.category, []).append(manifest.cli_command)

    sections: list[tuple[str, list[str]]] = []
    for category, heading in _CATEGORY_HEADINGS:
        commands = sorted(set(buckets.pop(category, [])))
        if commands:
            sections.append((heading, commands))

    remaining = sorted(set(group.list_commands(ctx)) - claimed)
    if remaining:
        sections.append((_OTHER_HEADING, remaining))
    return sections


# ── Failure reporting (S5-1 / D91) ────────────────────────────────────────


class RunFailure(click.ClickException):
    """A run failure whose JSON document the command already printed.

    ``_run_tool``-based commands publish their summary and return, so they
    never raise.  The few commands that must print a failure document *and*
    exit non-zero (cd-rip's drive and session failures) raise this with
    ``already_reported=True``: the group handler still shows the human line
    and exits 1, but does not publish a second document.
    """

    def __init__(self, message: str, *, already_reported: bool = False) -> None:
        super().__init__(message)
        self.already_reported = already_reported


_JSON_ON = "--json"
_JSON_OFF = "--text"
_DRY_ON = "--dry"
_DRY_OFF = "--live"
#: The tools' handshake spells the flag ``--no-end``; ``--noend`` is the name
#: Click's pair derives, and both reach the same option.
_HOLD_ON = ("--no-end", "--noend")
_HOLD_OFF = "--end"


def _last_flag(
    argv: Sequence[str], *, on: str | Sequence[str], off: str | Sequence[str]
) -> bool:
    """Return the effective value of an ``--on/--off`` pair.

    Click applies the last occurrence, so ``--json --text`` is text.  Either
    side may name several spellings of one flag, which is how ``--no-end``
    and ``--noend`` decide together.
    """
    on_tokens = (on,) if isinstance(on, str) else tuple(on)
    off_tokens = (off,) if isinstance(off, str) else tuple(off)
    value = False
    for token in argv:
        if token in on_tokens:
            value = True
        elif token in off_tokens:
            value = False
    return value


def _argv_wants_json(argv: Sequence[str]) -> bool:
    """Return whether this invocation asked for JSON output."""
    return _last_flag(argv, on=_JSON_ON, off=_JSON_OFF)


def _argv_is_dry_run(argv: Sequence[str]) -> bool:
    """Return whether this invocation asked for a dry run."""
    return _last_flag(argv, on=_DRY_ON, off=_DRY_OFF)


def _argv_keeps_window_open(argv: Sequence[str]) -> bool:
    """Return whether this invocation asked to keep its console window open.

    Both spellings count: ``--no-end`` is what the tools' handshake calls the
    flag, and ``--noend`` is the spelling Click's pair derives from it.
    """
    return _last_flag(argv, on=_HOLD_ON, off=_HOLD_OFF)


def _stdin_is_a_terminal() -> bool:
    """Return whether stdin is a terminal the user can type in."""
    stream = sys.stdin
    if stream is None:
        return False
    try:
        return bool(stream.isatty())
    except (AttributeError, OSError, ValueError):
        return False


def _hold_console_open(argv: Sequence[str]) -> None:
    """Wait for the user before a launcher's console window closes.

    A player that starts ``audiosuite`` closes the command window it created
    when the process exits, so a finished summary disappeared before it could
    be read.  ``--no-end`` keeps that window (``--noend`` is accepted for it):
    one line goes to stderr, stdout stays a parseable ``--json`` document, and
    the process waits for Enter or for the user to close the window.
    ``--end``, the default, exits as before.

    It returns at once when the flag is absent, when stdin is not a terminal
    (a script, a pipe, CI), and when this launch's window is hidden (a burst's
    refused launches), so it can never wait where nobody can see the prompt.

    Args:
        argv: The argv this invocation was given.
    """
    if not _argv_keeps_window_open(argv):
        return
    if not _stdin_is_a_terminal() or console_window.window_is_hidden():
        return
    _echo(
        "Press Enter to close this window (--end closes it automatically).",
        err=True,
    )
    try:
        sys.stdin.readline()
    except (EOFError, KeyboardInterrupt, OSError, ValueError):
        # A closed or interrupted console has nothing left to wait for.
        return


def _command_path(argv: Sequence[str]) -> str | None:
    """Return the command path named in *argv* (``bpm``, ``cue parse``).

    Group options come before the command: ``--log-level`` takes a value in
    either spelling and the remaining flags are boolean.  A command that lives
    in a group (``cue parse``, ``plugins list``) needs its subcommand because
    the schema keys the payload by the full path: the pair is taken only when
    it is itself a declared command, so a group's own arguments are not
    mistaken for a subcommand.
    """
    tokens = list(argv)
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "--log-level":
            index += 2
            continue
        if token.startswith("--log-level=") or token.startswith("-"):
            index += 1
            continue
        command = token
        if index + 1 < len(tokens):
            subcommand = tokens[index + 1]
            nested = f"{command} {subcommand}"
            if not subcommand.startswith("-") and nested in TOOL_IDS:
                command = nested
        return command
    return None


def _failure_document(
    argv: Sequence[str], exc: click.ClickException
) -> dict[str, Any] | None:
    """Return the payload to publish for *exc*, or None for text behaviour.

    A document is published only when the invocation asked for JSON, named a
    command the schema knows, and the failing command has not already printed
    its own (``RunFailure(already_reported=True)``).
    """
    if isinstance(exc, RunFailure) and exc.already_reported:
        return None
    if not _argv_wants_json(argv):
        return None
    command = _command_path(argv)
    if command is None or command not in TOOL_IDS:
        return None
    return error_payload(
        command,
        exc.format_message(),
        dry_run=_argv_is_dry_run(argv),
    )


def _show_click_failure(exc: click.ClickException) -> None:
    """Present *exc* through ``_echo``, never Click's console writer.

    Click writes a failure with ``click.echo``, whose Windows console writer
    raises ``OSError: Windows error: 6`` in a PowerShell console.  Raised from
    inside the ``except click.ClickException`` branch below, that error
    escaped every handler: a plain usage error lost its message and its exit
    status 2 and reached ``sys.excepthook`` as CRITICAL (2026-11-27,
    ``Directory '...' is a file.``).  The wording is ``UsageError.show``'s -
    the usage line and its help hint, then ``Error: <message>`` - written
    where every other line goes.
    """

    if isinstance(exc, click.exceptions.NoArgsIsHelpError):
        # This subclass overrides Click's presenter to print the help page
        # alone; the generic branch would wrap it in "Error:" under a second
        # usage line.  Not an extra case - the subclass's own override.
        _echo(exc.format_message(), err=True)
        return
    ctx = exc.ctx if isinstance(exc, click.UsageError) else None
    if ctx is not None:
        hint = ""
        if ctx.command.get_help_option(ctx) is not None:
            hint = f"Try '{ctx.command_path} {ctx.help_option_names[0]}' for help.\n"
        _echo(f"{ctx.get_usage()}\n{hint}", err=True)
    _echo(f"Error: {exc.format_message()}", err=True)


def _show_help_through_echo(
    ctx: click.Context, _param: click.Parameter, value: bool
) -> None:
    """Show the help page for *ctx* through ``_echo``, then exit.

    Click's own ``--help`` callback ends in ``click.echo``, which reaches the
    same Windows console writer a usage error did (D158).  A help page is a
    normal exit, not an exception, so the group's handlers never see that
    ``OSError``: the page and its exit status went with it.
    """

    if not value or ctx.resilient_parsing:
        return
    _echo(ctx.get_help(), required=True)
    ctx.exit()


def _route_help_option(option: click.Option | None) -> click.Option | None:
    """Swap Click's own presenter on *option*, when the command has one."""

    if option is not None:
        option.callback = _show_help_through_echo
    return option


def _show_version_through_echo(
    ctx: click.Context, _param: click.Parameter, value: bool
) -> None:
    """Print the version through ``_echo``, then exit.

    ``click.version_option`` builds ``--version`` as an eager option whose
    callback ends in ``click.echo`` - the last Click console write left in the
    CLI.  Like a help page it exits normally (``ctx.exit()``), so the group's
    handlers never see the Windows console writer's ``OSError`` and the
    version line went with it (D160).  Click's wording is kept:
    ``<prog>, version <version>``.

    Args:
        ctx: The active context, which the option's callback receives.
        _param: The option itself; unused, as in Click's own callback.
        value: Whether ``--version`` was given.
    """

    if not value or ctx.resilient_parsing:
        return
    _echo(f"audiosuite, version {declared_version()}", required=True)
    ctx.exit()


class _EchoHelpCommand(click.Command):
    """A command whose ``--help`` page is written through ``_echo`` (D158).

    Click builds ``--help`` as an eager option (``click/decorators.py``) whose
    callback calls ``click.echo``; the option keeps Click's flags, wording and
    exit status, and only its presenter is replaced.
    """

    def get_help_option(self, ctx: click.Context) -> click.Option | None:
        """Return Click's help option with its presenter replaced."""
        return _route_help_option(super().get_help_option(ctx))


def _hold_options(params: Sequence[click.Parameter]) -> list[click.Option]:
    """Return the console-window options a command should carry.

    Every command takes ``--end/--no-end``, so the flag sits where the other
    shared flags do - after the subcommand, as in
    ``audiosuite bpm "D:/Music" --no-end`` - rather than before it like the
    group's own options.  ``--noend`` is the same flag under the spelling the
    pair derives.  ``spectrogram`` already owns ``--end`` as its render window
    in seconds, so that command takes ``--no-end`` alone.

    The alias is a second, hidden option rather than a third spelling on the
    pair: Click warns "The parameter --end is used more than once" when one
    option declares ``--end`` twice, and the hold reads the invocation from
    argv, so the alias only has to be accepted - it never records a value.

    Args:
        params: The command's own parameters, already collected.

    Returns:
        The options to append.
    """
    owns_end = any(
        "--end" in (*param.opts, *param.secondary_opts)
        for param in params
        if isinstance(param, click.Option)
    )
    if owns_end:
        carrying = click.Option(
            ["--no-end"],
            is_flag=True,
            default=False,
            expose_value=False,
            help="Keep this console window open until you close it.",
        )
    else:
        carrying = click.Option(
            ["--end/--no-end"],
            default=True,
            expose_value=False,
            help=(
                "Close this console window when the run finishes (the default), "
                "or keep it open until you close it."
            ),
        )
    alias = click.Option(
        ["--noend"],
        # It means "hold" where the command has no pair, and "end" where
        # ``--end/--no-end`` already says so.
        flag_value=owns_end,
        is_flag=True,
        default=False,
        expose_value=False,
        hidden=True,
    )
    return [carrying, alias]


class _HoldAwareCommand(_EchoHelpCommand):
    """A command that accepts ``--end/--no-end`` for its console window.

    The option is added here rather than in thirty decorator stacks, so a new
    command cannot forget it, and no command's signature changes
    (``expose_value=False``): the invocation is read from argv by
    :func:`_hold_console_open`.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.params = [*self.params, *_hold_options(self.params)]


class _EchoHelpGroup(click.Group):
    """A group whose own *and* whose commands' help goes through ``_echo``.

    A group is itself a command, so its own ``--help`` needs the same override
    as its children; ``command_class``/``group_class`` give every child the
    routed option too.
    """

    command_class = _HoldAwareCommand

    def get_help_option(self, ctx: click.Context) -> click.Option | None:
        """Return Click's help option with its presenter replaced."""
        return _route_help_option(super().get_help_option(ctx))


class GroupedHelpGroup(_EchoHelpGroup):
    """A ``click.Group`` whose help lists commands under functional headings.

    ``list_commands()`` is deliberately left as Click's flat, sorted default:
    the flat list stays available to any caller (and any existing test) that
    depends on ordering, and only the *rendering* is grouped (plan G2).
    """

    # A nested group (``cue``, ``artwork``, ``plugins``) keeps Click's plain
    # flat command list; what it inherits is the routed ``--help`` option, as
    # does every command created from it.
    group_class = _EchoHelpGroup

    #: The argv ``main`` is running, so the group callback can record the
    #: command line once the file logging it writes to has been configured.
    _cli_invocation: Sequence[str] | None = None

    #: Whether this invocation's group callback configured the file handlers.
    #: An existing handler is no proof: an embedder or an earlier invocation in
    #: the same process can have left one pointing at another directory.
    _cli_logging_ready: bool = False

    def format_commands(
        self, ctx: click.Context, formatter: click.HelpFormatter
    ) -> None:
        """Render one sub-command table per functional section."""
        for heading, commands in _command_groups(self, ctx):
            rows: list[tuple[str, str]] = []
            for name in commands:
                command = self.get_command(ctx, name)
                if command is None or command.hidden:
                    continue
                rows.append((name, command.get_short_help_str(limit=90)))
            if not rows:
                continue
            with formatter.section(heading):
                formatter.write_dl(rows)

    def main(
        self,
        args: Sequence[str] | None = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        **extra: Any,
    ) -> Any:
        """Run the CLI, publishing a JSON document when a run fails.

        Click's standalone mode prints a usage error and exits before any
        command code can see it, which left ``--json`` consumers with an empty
        stdout.  This override runs the group non-standalone and reproduces
        Click's own presentation: a failing invocation keeps its exit status
        and its human stderr line, and gains the schema's error document on
        stdout when JSON was requested.  A non-standalone caller (a test, an
        embedder) is delegated unchanged.
        """
        if not standalone_mode:
            return super().main(args, prog_name, complete_var, standalone_mode, **extra)
        argv = list(sys.argv[1:] if args is None else args)
        # The invocation is recorded once logging is configured, which happens
        # in the group callback below; it reads the argv this call was given,
        # not sys.argv, because an embedder can pass its own.
        self._cli_invocation = argv
        self._cli_logging_ready = False
        try:
            try:
                try:
                    return super().main(
                        argv, prog_name, complete_var, standalone_mode=False, **extra
                    )
                except (EOFError, KeyboardInterrupt) as exc:
                    _echo("", err=True)
                    raise click.Abort() from exc
                except click.ClickException as exc:
                    document = _failure_document(argv, exc)
                    if document is not None:
                        _echo(json.dumps(document, indent=2), required=True)
                    _show_click_failure(exc)
                    # After the human line, so a console at WARNING reads the
                    # explanation first and the record second (D159).
                    _log_unparsed_invocation(
                        argv, exc, logging_ready=self._cli_logging_ready
                    )
                    sys.exit(2 if isinstance(exc, click.UsageError) else exc.exit_code)
                except OSError as exc:
                    if exc.errno != errno.EPIPE:
                        raise
                    sys.exit(1)
            except click.exceptions.Exit as exc:
                sys.exit(exc.exit_code)
            except click.Abort:
                _echo("Aborted!", err=True)
                sys.exit(1)
        finally:
            # A launcher's console closes with the process, so --no-end waits
            # here: after the summary, after a refusal, after a usage error,
            # and after the command has released the folder it held.
            _hold_console_open(argv)


def _configure_console_logging(level: int) -> None:
    """Send console records at *level* to stderr, and nothing below it.

    ``logging.basicConfig`` sets only the *root logger* level.  The tool
    package loggers carry an explicit level from ``configure_logging``, so
    their DEBUG and INFO records bypass the root level and still reach the
    console handler, which is created with ``NOTSET``.  Without the handler
    level, ``--log-level WARNING`` printed every processing detail — and the
    stack traces logged at DEBUG — while the file logs obeyed the requested
    level.

    A record the CLI has already presented - a refused command's logged
    ``Command failed:`` line - is dropped here, so the console shows the
    failure once; both log files still keep it.

    Args:
        level: Minimum level the console should show.
    """
    logging.basicConfig(
        level=level,
        format="%(levelname)s [%(name)s] %(message)s",
    )
    for handler in logging.getLogger().handlers:
        handler.setLevel(level)
    quiet_presented_records()


def _invocation_text(argv: Sequence[str]) -> str:
    """Return this invocation as it is written to the log."""
    if not argv:
        return "audiosuite"
    return f"audiosuite {shlex.join(argv)}"


def _log_invocation(argv: Sequence[str] | None) -> None:
    """Record the command line in this run's per-program log (D159).

    The suite log carries the lifecycle line; the per-program file is where a
    triage session learns what was actually asked.  On 2026-11-28 it held
    nothing at all: nothing logged the invocation, and ``--log-level``'s
    WARNING default silenced the rest.
    """
    if argv is None:
        return
    logger.info("Command: %s", _invocation_text(argv))


def _log_unparsed_invocation(
    argv: Sequence[str], exc: click.ClickException, *, logging_ready: bool
) -> None:
    """Record an invocation that never reached the group callback (D159).

    Click resolves the command before the callback runs, so a mistyped command
    used to leave no file record of itself: the CLI never configured logging
    and the reason only reached the terminal.  *logging_ready* is the group
    callback's own report that it configured the handlers.  The record is
    marked so the console does not echo it - the refusal is already there in
    Click's usage form - while both log files keep it.
    """
    if not logging_ready:
        configure_logging("audiosuite_cli", min_level=logging.INFO)
    if isinstance(exc, click.exceptions.NoArgsIsHelpError):
        # A bare invocation is Click showing the help page, not a failure;
        # its ``format_message`` is the whole page and must not be logged.
        _log_invocation(argv)
        return
    logger.warning(
        "Command failed: %s -- %s",
        _invocation_text(argv),
        exc.format_message(),
        extra={PRESENTED_ON_CONSOLE: True},
    )


@click.group(
    cls=GroupedHelpGroup,
    # ``--json-schema`` is a flag, not a subcommand: the group callback must run
    # and may exit before Click insists on a command.  ``no_args_is_help``
    # keeps a bare invocation showing help exactly as before.
    invoke_without_command=True,
    no_args_is_help=True,
)
@click.option(
    "--log-level",
    default="WARNING",
    help="Logging level (DEBUG, INFO, WARNING, ERROR).",
)
@click.option(
    "--json-schema",
    "show_json_schema",
    is_flag=True,
    default=False,
    help=(
        "Print the locked JSON output schema (schema v1), with a recorded "
        "payload and fatal-error document per command, and exit."
    ),
)
# Plan G2: the version is read from [project] version in pyproject.toml, so
# it lives in exactly one place.  Resolved when the option runs (not per
# --help render) because a release bump must never require a second edit.
# Click's flag, help text, wording and exit status are kept; only the
# presenter is replaced, so --version cannot reach Click's console writer
# (D160).
@click.option(
    "--version",
    is_flag=True,
    expose_value=False,
    is_eager=True,
    callback=_show_version_through_echo,
    help="Show the version and exit.",
)
@click.pass_context
def cli(ctx: click.Context, log_level: str, show_json_schema: bool) -> None:
    """AudioSuite-Pro — headless audio processing toolkit."""
    if show_json_schema:
        # The committed document is the contract, examples included, so it is a
        # group option: an external consumer fetches the artifact itself without
        # importing Python, and what is printed is the shipped document rather
        # than one regenerated from the imported version.
        from audio_suite_shared.cli_schema import committed_schema_text

        try:
            document = committed_schema_text()
        except OSError as exc:
            raise click.ClickException(
                "The committed JSON Schema (cli_schema.json) is missing from "
                f"this install: {exc}. Reinstall the package."
            ) from exc
        _echo(document, nl=False, required=True)
        ctx.exit(0)
    level = getattr(logging, log_level.upper(), logging.WARNING)
    _configure_console_logging(level)
    # Also route first-party tool-package records to the suite log file.
    # --log-level governs the console; the per-program diagnostic log never
    # drops below INFO, so a default WARNING run still records the command it
    # was asked to run and why one was refused (D159, refining G4.3).
    configure_logging("audiosuite_cli", min_level=min(level, logging.INFO))
    command = ctx.command
    if isinstance(command, GroupedHelpGroup):
        command._cli_logging_ready = True
        _log_invocation(command._cli_invocation)
    # A global `pip install -e .` from an earlier release keeps the command
    # list it was built with; a bare `audiosuite` then dies on a tool import.
    # Warn when the installed version disagrees with this checkout, or when it
    # matches but packages import from another tree, and name the locked
    # runtime rather than letting the mismatch stay hidden.  ``runtime_check``
    # emits it once per process, so this per-command callback cannot repeat it.
    from audio_suite_shared.runtime_check import stale_install_warning

    warning = stale_install_warning()
    if warning:
        _echo(warning, err=True)
