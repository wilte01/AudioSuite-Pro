"""
Tests for audio_suite_shared.cli_base

Covers the tkinter-free shims (_NullStringVar, slot helpers), the _Result
collector, and the _run_tool orchestration with terminal callbacks.

Changed in 1.4.0: the slot-helper expectations derive from
``default_max_workers()`` instead of the old fixed 4, and a regression test
asserts the default shims cover every worker slot index a default-sized pool
can hand out.
Changed in 1.4.0: locks the per-run stale-install warning printed by the group
callback.
Changed in 1.4.1: locks ``finish_run`` - a fatal run exits 1 after its payload,
a run whose failures were per-file keeps the command's exit status - and asserts
that every CLI module calling ``_run_tool`` also calls it (PLAN D92).
Changed in 2.1.4: the per-file half of that lock is inverted by the audit's R-06
contract (PLAN D9): a run that reports errors now exits 1, skips alone stay 0,
and ``finish_batch`` applies the same rule to a command that builds its own
payload (D22).  ``TestRunExitStatus`` drives the real group so the status is
observed on a command invocation, not only on the helper.
Changed in 2.9.0: locks the stderr write so an unusable Windows console handle
cannot abort the command before it reads a file.

Changed in 2.9.1: `_run_tool` marks a reported abort that never completed
as one failed item, while a completed run keeps its own error count.
Changed in 3.0.0: a usage error is now presented through `_echo`, and the
no-Click-writer census scans `cli_base.py` and rejects a Click presenter too.
Help pages are routed through `_echo` as well, and a probe shows the patched
Click writer really is the one its own help callback calls.
Changed in 3.0.0: the per-program log records the command line, the file floor
stays at INFO whatever `--log-level` says, and a command Click refuses is
recorded too (D159) but kept off the console, which already presents it.
Changed in 3.0.0: `--version` is the last Click console write routed through
`_echo`, with a probe showing the patched Click writer is the one its own
version callback calls (D160).
Changed in 3.0.0: locks `folder_run_lock`, the shared one-run-per-folder
guard: a launcher that starts a command once per selected file leaves one run
working and refuses the rest before they touch a file.
Changed in 3.0.0: locks the adoption too.  Every in-place tag-writing command
is refused while another run holds the folder, and a CLI module that starts a
``tag_edit`` batch cannot reach the group without adopting the guard.
Changed in 3.0.0: locks ``--end/--no-end``.  A visible terminal gets one
prompt on stderr and one line read; an absent flag, a redirected stdin, a
hidden window and a closed console all return at once, and a usage error under
``--no-end`` keeps exit 2.  Every command the group registers carries the pair
and its ``--noend`` alias, ``spectrogram`` keeps ``--end`` as its float render
window, and the real entry point with stdin closed writes one JSON document
and exits 0 for either spelling.
"""

# Changed in 3.2.0: locks ``_opt_recursive`` - both spellings, the constant's
# default and the help wording (REC-1).
from __future__ import annotations

import ast
import io
import json
import logging
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from queue import Queue
from typing import Any, Callable
from unittest.mock import MagicMock

import click
import pytest
from click.testing import CliRunner

from audio_suite_shared import console_window
from audio_suite_shared.cli_base import (
    _configure_console_logging,
    _hold_console_open,
    _make_slot_queue,
    _make_slot_vars,
    _NullStringVar,
    _opt_recursive,
    _Result,
    _run_tool,
    finish_batch,
    finish_run,
    folder_run_lock,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN, default_max_workers
from audio_suite_shared.run_lock import single_instance


class TestRecursiveOption:
    """The one ``--recursive`` switch REC-2's tools adopt (3.2.0 REC-1)."""

    @staticmethod
    def _probe() -> click.Command:
        @click.command()
        @_opt_recursive
        def _probe_command(recursive: bool) -> None:
            click.echo(str(recursive))

        return _probe_command

    def test_the_default_is_the_shared_constant(self) -> None:
        result = CliRunner().invoke(self._probe(), [])
        assert result.output.strip() == str(DEFAULT_RECURSIVE_SCAN)

    def test_both_spellings_parse(self) -> None:
        runner = CliRunner()
        assert runner.invoke(self._probe(), ["--recursive"]).output.strip() == "True"

    def test_the_negative_spelling_can_turn_it_off(self) -> None:
        result = CliRunner().invoke(self._probe(), ["--no-recursive"])
        assert result.output.strip() == "False"

    def test_the_help_states_the_switch(self) -> None:
        result = CliRunner().invoke(self._probe(), ["--help"])
        assert "sub-folders" in result.output


class TestNullStringVar:
    """tkinter-free StringVar drop-in used by headless CLI runs."""

    def test_get_returns_empty_string(self) -> None:
        var = _NullStringVar()
        assert var.get() == ""

    def test_set_discards_value(self) -> None:
        var = _NullStringVar()
        var.set("anything")
        assert var.get() == ""


class TestConsoleLogLevel:
    """``--log-level`` must filter the console handler, not just the root.

    First-party loggers carry an explicit level, so their DEBUG records
    bypass the root logger's level and reach a NOTSET console handler.  The
    regression: ``audiosuite bpm <dir>`` at the default WARNING printed every
    processing detail and the stack trace logged for a corrupt file.
    """

    def test_warning_level_hides_debug_records_from_the_console(self) -> None:
        root = logging.getLogger()
        previous = [(handler, handler.level) for handler in root.handlers]
        stream = io.StringIO()
        console = logging.StreamHandler(stream)
        root.addHandler(console)
        logger = logging.getLogger("test_console_level_probe")
        previous_logger_level = logger.level
        logger.setLevel(logging.DEBUG)
        try:
            _configure_console_logging(logging.WARNING)
            logger.debug("processing detail")
            logger.error("visible failure")
            err = stream.getvalue()
        finally:
            root.removeHandler(console)
            logger.setLevel(previous_logger_level)
            for handler, level in previous:
                handler.setLevel(level)

        assert "processing detail" not in err
        assert "visible failure" in err


class TestSlotHelpers:
    def test_make_slot_vars_creates_null_vars(self) -> None:
        vars_ = _make_slot_vars()
        assert len(vars_) == default_max_workers()
        assert all(isinstance(v, _NullStringVar) for v in vars_)

    def test_make_slot_vars_custom_count(self) -> None:
        vars_ = _make_slot_vars(n=0)
        assert vars_ == []

    def test_make_slot_queue_preloads_slot_ids(self) -> None:
        q = _make_slot_queue(n=3)
        assert q.qsize() == 3
        assert sorted([q.get(), q.get(), q.get()]) == [0, 1, 2]

    def test_make_slot_queue_default_count(self) -> None:
        assert _make_slot_queue().qsize() == default_max_workers()

    def test_default_slot_shims_cover_every_worker_slot_index(self) -> None:
        """A default-sized pool indexes every shim, not just the first four.

        Regression: the shims were fixed at 4 while ``default_max_workers()``
        became CPU-derived, so a CLI run on five or more files raised
        ``IndexError`` inside the worker and reported the file as an
        unexplained error.
        """
        seen: list[int] = []

        def run_fn(
            *,
            slot_vars: list[_NullStringVar],
            slot_queue: Queue[Any],
            on_progress: Callable[..., None],
            on_complete: Callable[..., None],
            on_error: Callable[[str], None],
        ) -> None:
            del slot_queue, on_progress, on_error
            for idx in range(default_max_workers()):
                slot_vars[idx].set(f"worker {idx}")
                seen.append(idx)
            on_complete(total=default_max_workers())

        result = _run_tool("probe", run_fn)

        assert seen == list(range(default_max_workers()))
        assert result.total == default_max_workers()
        assert result.errors == 0


class TestExplicitWorkerOverride:
    """A ``--workers`` value above the default gets a shim for every index."""

    def test_slot_shims_cover_an_explicit_worker_override(self) -> None:
        """D66: the shims were default-sized while the pool was the override.

        A CLI run with ``--workers 12`` on a 8-worker host handed the ninth
        worker ``slot_vars[8]`` and reported the file as an unexplained error.
        """
        seen: list[int] = []

        def run_fn(
            *,
            slot_vars: list[_NullStringVar],
            slot_queue: Queue[Any],
            on_progress: Callable[..., None],
            on_complete: Callable[..., None],
            on_error: Callable[[str], None],
            max_workers: int,
        ) -> None:
            del slot_queue, on_progress, on_error
            for idx in range(max_workers):
                slot_vars[idx].set(f"worker {idx}")
                seen.append(idx)
            on_complete(total=len(seen))

        result = _run_tool("probe", run_fn, max_workers=12)

        assert seen == list(range(12))
        assert result.errors == 0
        assert result.total == 12

    def test_the_default_count_is_not_enlarged(self) -> None:
        assert len(_make_slot_vars()) == default_max_workers()


class TestResult:
    def test_to_dict_includes_duration_str(self) -> None:
        result = _Result(total=10, processed=7, duration_secs=3.25)
        d = result.to_dict()
        assert d["total"] == 10
        assert d["processed"] == 7
        assert d["duration_str"] == "3.2s"

    def test_defaults_are_zero(self) -> None:
        d = _Result().to_dict()
        assert d["total"] == 0
        assert d["errors"] == 0
        assert d["log_entries"] == []


class TestRunTool:
    def test_forwards_defaults_and_calls_run_fn(self) -> None:
        run_fn = MagicMock()

        captured = {}

        def on_progress(**cb_kwargs):
            captured["on_progress"] = cb_kwargs

        result = _run_tool(
            "test_tool",
            run_fn,
            on_progress=on_progress,
        )

        run_fn.assert_called_once()
        kwargs = run_fn.call_args[1]
        # Default slot vars / queue are injected when not supplied.
        assert "slot_vars" in kwargs
        assert "slot_queue" in kwargs
        assert callable(kwargs["on_complete"])

        # Firing on_complete populates the result collector.
        kwargs["on_complete"](
            total=5, processed=5, skipped=0, errors=0, duration_secs=1.0
        )
        assert result.total == 5

    def test_an_abort_after_on_error_is_one_failed_item(self) -> None:
        """A run that reported an error and never completed failed."""

        def run_fn(*, on_error: Callable[[str], None], **_: object) -> None:
            on_error("No supported audio files found.")

        result = _run_tool("test_tool", run_fn)

        assert result.errors == 1
        assert result.extra["error"] == "No supported audio files found."

    def test_a_completed_run_keeps_its_own_error_count(self) -> None:
        """A worker failure is per-file: the completion's count decides."""

        def run_fn(
            *,
            on_error: Callable[[str], None],
            on_complete: Callable[..., None],
            **_: object,
        ) -> None:
            on_error("Worker error: could not decode track 2.")
            on_complete(total=3, processed=3, errors=1)

        result = _run_tool("test_tool", run_fn)

        assert result.errors == 1
        assert "error" not in result.extra


class TestCliSuiteLogging:
    """cli() must hand the parsed --log-level to the suite file logger (G4.3).

    Audit M1: the CLI only ran ``logging.basicConfig`` (stderr), so
    first-party records never reached ``logs/audio_suite.log`` under a CLI
    run either.  This pins the wiring at the call site — patching the
    ``cli_base`` binding (the namespace ``cli()`` resolves at call time) and
    driving the real group through real click parsing, so a future change
    that drops the ``min_level=`` keyword fails here rather than silently
    reverting to the DEBUG default.
    """

    def test_cli_invocation_wires_suite_logging(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from click.testing import CliRunner

        from audio_suite_shared import cli_app, cli_base

        # cli_app registers the tool subcommands onto cli_base.cli, which is
        # how "stats" exists; without it the group would reject the command
        # before the callback (and this assertion) could run.
        assert cli_app.cli is cli_base.cli

        configure = MagicMock()
        monkeypatch.setattr(cli_base, "configure_logging", configure)

        result = CliRunner().invoke(
            cli_base.cli, ["--log-level", "INFO", "stats", "--help"]
        )

        assert result.exit_code == 0, result.output
        configure.assert_called_once()
        assert configure.call_args.args == ("audiosuite_cli",)
        assert configure.call_args.kwargs["min_level"] == logging.INFO

    @pytest.mark.parametrize(
        ("flag", "expected"),
        [
            ("DEBUG", logging.DEBUG),
            ("INFO", logging.INFO),
            ("WARNING", logging.INFO),
            ("ERROR", logging.INFO),
        ],
    )
    def test_the_file_floor_never_rises_above_info(
        self, monkeypatch: pytest.MonkeyPatch, flag: str, expected: int
    ) -> None:
        """A quiet console must not leave the diagnostic log silent (D159).

        ``--log-level`` used to reach the per-program handler unchanged, and
        the CLI emits no WARNING record, so the default WARNING run created
        ``logs/audiosuite_cli.log`` and wrote nothing to it.
        """
        from click.testing import CliRunner

        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli

        configure = MagicMock()
        monkeypatch.setattr(cli_base, "configure_logging", configure)

        result = CliRunner().invoke(
            cli_base.cli, ["--log-level", flag, "stats", "--help"]
        )

        assert result.exit_code == 0, result.output
        assert configure.call_args.kwargs["min_level"] == expected


class TestCliInvocationLog:
    """The diagnostic log records the command line the CLI ran (D159).

    Reported 2026-11-28: ``logs/audiosuite_cli.log`` was created and stayed
    empty.  The per-program handler inherited ``--log-level``'s WARNING
    default while the CLI emits no WARNING record, and nothing logged the
    invocation at all - so a run left no trace of what it had been asked,
    which is exactly what triage needs when a command is refused.
    """

    @pytest.fixture(autouse=True)
    def _own_log_dir(self, tmp_path: Path) -> Iterator[None]:
        """Write these logs to *tmp_path*, then point logging back.

        The handlers stay open on the directory, so a later test that logged
        without reconfiguring would write into pytest's tidy-up; re-pointing
        at the session's directory in teardown keeps that from happening.
        """
        previous = os.environ.get("AUDIOSUITE_LOG_DIR")
        os.environ["AUDIOSUITE_LOG_DIR"] = str(tmp_path)
        try:
            yield
        finally:
            if previous is None:
                os.environ.pop("AUDIOSUITE_LOG_DIR", None)
            else:
                os.environ["AUDIOSUITE_LOG_DIR"] = previous
            from audio_suite_shared.logging_setup import configure_logging

            configure_logging("audiosuite_cli")

    @staticmethod
    def _log(tmp_path: Path, name: str) -> str:
        return (tmp_path / name).read_text(encoding="utf-8")

    def test_a_successful_command_is_recorded(self, tmp_path: Path) -> None:
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli

        status = cli_base.cli.main(["licences"], standalone_mode=True)

        assert not status
        assert "Command: audiosuite licences" in self._log(
            tmp_path, "audiosuite_cli.log"
        )
        suite = self._log(tmp_path, "audio_suite.log")
        assert "=== audiosuite_cli started ===" in suite
        assert "Command: audiosuite licences" not in suite, (
            "the invocation is per-run detail; the administrator log keeps the "
            "lifecycle line and WARNING-and-above only"
        )

    def test_a_usage_error_is_recorded_with_its_reason(self, tmp_path: Path) -> None:
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        track = tmp_path / "1-01 Shine On You Crazy Diamond, Parts I-V.mp3"
        track.write_bytes(b"")

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main(["bpm", str(track)], standalone_mode=True)

        assert excinfo.value.code == 2
        program = self._log(tmp_path, "audiosuite_cli.log")
        assert "Command: audiosuite bpm" in program
        assert "Command failed: audiosuite bpm" in program
        assert "is a file" in program
        assert "Command failed" in self._log(tmp_path, "audio_suite.log"), (
            "a refused invocation is WARNING, so the administrator log has it too"
        )

    def test_an_unknown_command_is_recorded_at_all(self, tmp_path: Path) -> None:
        """Click resolves the command before the callback, so nothing logged."""
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main(["nosuchcmd"], standalone_mode=True)

        assert excinfo.value.code == 2
        program = self._log(tmp_path, "audiosuite_cli.log")
        assert "Command failed: audiosuite nosuchcmd" in program

    def test_a_bare_invocation_is_not_logged_as_a_failure(self, tmp_path: Path) -> None:
        """The help page is not a failure reason, and must not be logged as one."""
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main([], standalone_mode=True)

        assert excinfo.value.code == 2
        program = self._log(tmp_path, "audiosuite_cli.log")
        assert "Command: audiosuite" in program
        assert "Command failed" not in program

    def test_the_failure_record_stays_off_the_console(self, tmp_path: Path) -> None:
        """Both files keep the reason; the console already presented it (D159).

        The refusal reaches the terminal in Click's usage form, so the logged
        WARNING was a second, differently worded copy of the same sentence.
        The record is marked ``presented_on_console`` and the console handler
        drops it; the files never consult that filter.
        """
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        track = tmp_path / "track.mp3"
        track.write_bytes(b"")

        root = logging.getLogger()
        previous = [(handler, handler.level) for handler in root.handlers]
        console_text = io.StringIO()
        console = logging.StreamHandler(console_text)
        root.addHandler(console)
        try:
            with pytest.raises(SystemExit) as excinfo:
                cli_base.cli.main(["bpm", str(track)], standalone_mode=True)
        finally:
            root.removeHandler(console)
            for handler, level in previous:
                handler.setLevel(level)

        assert excinfo.value.code == 2
        assert "Command failed" not in console_text.getvalue(), (
            "the refusal is already on the console in Click's usage form"
        )
        assert "Command failed: audiosuite bpm" in self._log(
            tmp_path, "audiosuite_cli.log"
        )
        assert "Command failed" in self._log(tmp_path, "audio_suite.log")


class TestStaleInstallWarning:
    """A version gap between the install and the checkout reaches the user."""

    @staticmethod
    def _invoke(monkeypatch, warning: str | None, tmp_path) -> str:
        from click.testing import CliRunner

        from audio_suite_shared import cli_base, runtime_check

        monkeypatch.setattr(runtime_check, "stale_install_warning", lambda: warning)
        result = CliRunner().invoke(cli_base.cli, ["bpm", str(tmp_path), "--help"])
        assert result.exit_code == 0, result.output
        return result.output

    def test_mismatch_is_printed_with_the_locked_runtime(
        self, monkeypatch, tmp_path
    ) -> None:
        message = "Warning: stale install. Run: uv run audiosuite --help"
        output = self._invoke(monkeypatch, message, tmp_path)
        assert message in output
        assert "Could not write to stderr" not in output

    def test_matching_install_prints_no_warning(self, monkeypatch, tmp_path) -> None:
        output = self._invoke(monkeypatch, None, tmp_path)
        assert "Warning: the installed audiosuite-pro" not in output

    def test_a_failed_stderr_write_does_not_abort_the_run(self, monkeypatch) -> None:
        """A diagnostic must never become the run's failure.

        Click's Windows console writer raised ``OSError`` (Windows error 6, an
        invalid handle) for every stderr line in a PowerShell console, which
        killed the CLI before it read a file.  The run's output no longer goes
        through it, and a write that still fails is swallowed at DEBUG rather
        than printed as a WARNING per line.
        """
        from audio_suite_shared import cli_base

        class _BrokenStderr:
            def write(self, _text: str) -> int:
                raise OSError(6, "The handle is invalid")

            def flush(self) -> None:
                raise OSError(6, "The handle is invalid")

        monkeypatch.setattr(cli_base.sys, "stderr", _BrokenStderr())

        cli_base._echo("Starting Lyrics Manager...", err=True)


class TestEchoHelper:
    """Console output bypasses Click, and an undeliverable payload is visible."""

    def test_a_required_payload_failure_exits_1(self, monkeypatch, capsys) -> None:
        """A ``--json`` consumer must never see exit 0 with an empty stdout."""
        from audio_suite_shared import cli_base

        class _BrokenStdout:
            def write(self, _text: str) -> int:
                raise OSError(6, "The handle is invalid")

            def flush(self) -> None:
                raise OSError(6, "The handle is invalid")

        monkeypatch.setattr(cli_base.sys, "stdout", _BrokenStdout())

        with pytest.raises(SystemExit) as excinfo:
            cli_base._echo("{}", required=True)

        assert excinfo.value.code == 1
        assert "could not write the payload" in capsys.readouterr().err

    def test_a_detached_stdout_fails_visibly(self, monkeypatch, capsys) -> None:
        """``pythonw``/a closed handle leaves ``sys.stdout`` as ``None``."""
        from audio_suite_shared import cli_base

        monkeypatch.setattr(cli_base.sys, "stdout", None)

        with pytest.raises(SystemExit) as excinfo:
            cli_base._echo("{}", required=True)

        assert excinfo.value.code == 1
        assert "could not write the payload" in capsys.readouterr().err

    def test_a_detached_stderr_is_swallowed(self, monkeypatch) -> None:
        from audio_suite_shared import cli_base

        monkeypatch.setattr(cli_base.sys, "stderr", None)

        cli_base._echo("progress", err=True)

    def test_no_cli_module_calls_click_echo(self) -> None:
        """Every command's payload goes through the helper, not Click's writer.

        Click 8.5's Windows console writer raises ``OSError: Windows error: 6``
        for every write in a PowerShell console, which lost summaries and JSON
        documents after their audio work had finished.

        The census also scans ``cli_base.py`` itself and counts a Click
        presenter as an offender.  Its absence was the hole D157 left: the
        group handler's ``exc.show()`` was the last ``click.echo`` path in the
        CLI, and the scan never read the module it lives in (2026-11-27).

        ``.show(`` is matched with any arguments because Click's presenters
        take ``file=``: ``exc.show(file=sys.stderr)`` is the same console
        write, and the narrower ``.show()`` pattern let it through.  The match
        is deliberately broad for a CLI module - a presenter call is the only
        ``show`` these modules have - and the failure names the line, so a
        legitimate one is a conversation, not a silent hole.
        """
        root = Path(__file__).resolve().parents[2]
        modules = (
            sorted(root.glob("*/cli.py"))
            + sorted((root / "audio_suite_shared").glob("*_cli.py"))
            + [root / "audio_suite_shared" / "cli_base.py"]
        )
        offenders = [
            f"{path.relative_to(root)}:{number}"
            for path in modules
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1
            )
            if "click.echo(" in line or "click.secho(" in line or ".show(" in line
        ]

        assert len(modules) >= 30, f"only {len(modules)} CLI modules found"
        assert all(path.is_file() for path in modules), (
            "the census must scan real modules: "
            f"{[str(p) for p in modules if not p.is_file()]}"
        )
        assert not offenders, (
            "CLI modules must use cli_base._echo, because Click's Windows console "
            "writer fails in a PowerShell console:\n  " + "\n  ".join(offenders)
        )


class TestUsageFailurePresentation:
    """A failed invocation is presented through ``_echo``, not Click's writer.

    ``GroupedHelpGroup.main`` called the exception's own Click presenter for
    every ``ClickException`` - the last ``click.echo`` path in the CLI.  In a
    PowerShell console Click's Windows console writer raises
    ``OSError("Windows error 6")``, and raised inside that handler no other
    handler could catch it: the usage message and its exit status 2 were lost
    and the traceback reached ``sys.excepthook`` as CRITICAL (2026-11-27
    22:23:56, ``Directory '...1-01 ....mp3' is a file.``).
    """

    @staticmethod
    def _break_click_presenter(monkeypatch: pytest.MonkeyPatch) -> None:
        """Fail Click's presenters the way this console made them fail.

        ``UsageError`` overrides ``ClickException.show``, so both are patched:
        a usage error takes the subclass's method and a plain
        ``ClickException`` the base one.
        """

        def _raise(*_args: Any, **_kwargs: Any) -> None:
            raise OSError("Windows error 6")

        monkeypatch.setattr(click.ClickException, "show", _raise)
        monkeypatch.setattr(click.UsageError, "show", _raise)

    def test_a_usage_error_survives_a_broken_console_writer(
        self, monkeypatch, tmp_path: Path, capsys
    ) -> None:
        """A track passed where a folder is required still explains itself."""
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        track = tmp_path / "1-01 Shine On You Crazy Diamond, Parts I-V.mp3"
        track.write_bytes(b"")
        self._break_click_presenter(monkeypatch)

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main(["bpm", str(track)], standalone_mode=True)

        stderr = capsys.readouterr().err
        assert excinfo.value.code == 2
        assert "Usage:" in stderr
        assert "Error: Invalid value for 'DIRECTORY'" in stderr
        assert "is a file" in stderr

    def test_a_run_failure_keeps_its_message_and_exit_code(
        self, monkeypatch, tmp_path: Path, capsys
    ) -> None:
        """A non-usage ``ClickException`` keeps Click's exit code and wording."""
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli

        def _boom(**_kwargs: Any) -> None:
            raise click.ClickException("the playlist is unreadable")

        monkeypatch.setattr(cli_base.cli.commands["bpm"], "callback", _boom)
        self._break_click_presenter(monkeypatch)

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main(["bpm", str(tmp_path)], standalone_mode=True)

        stderr = capsys.readouterr().err
        assert excinfo.value.code == 1
        assert "Error: the playlist is unreadable" in stderr

    def test_a_bare_invocation_shows_the_help_page(self, monkeypatch, capsys) -> None:
        """Click shows the help page there, not ``Error: <help page>``.

        ``NoArgsIsHelpError`` is a ``UsageError`` with its own presenter, so a
        presenter that only knew ``UsageError`` would wrap the whole help page
        in an ``Error:`` line under a second usage line.
        """
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        self._break_click_presenter(monkeypatch)

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main([], standalone_mode=True)

        stderr = capsys.readouterr().err
        assert excinfo.value.code == 2
        assert "AudioSuite-Pro" in stderr
        assert "Error:" not in stderr


class TestHelpPresentation:
    """A help page is written through ``_echo``, not Click's console writer.

    ``--help`` is Click's own eager option and its callback ends in
    ``click.echo`` (``click/decorators.py``), so a PowerShell console's
    ``OSError("Windows error 6")`` took the page with it and no handler in
    ``GroupedHelpGroup.main`` could see it: help is a normal exit, not a
    failure any ``except`` clause catches (D158 follow-up).
    """

    @staticmethod
    def _break_click_help_writer(monkeypatch: pytest.MonkeyPatch) -> None:
        """Make the writer Click's own help callback calls raise.

        The patch is aimed at the module that callback closes over.  The
        probe below proves it reaches Click's own help page, so a Click
        release that moves the callback fails there instead of leaving these
        tests vacuous.
        """
        from click import decorators as click_decorators

        def _raise(*_args: Any, **_kwargs: Any) -> None:
            raise OSError("Windows error 6")

        monkeypatch.setattr(click_decorators, "echo", _raise)

    def test_the_patch_reaches_clicks_own_help_page(self, monkeypatch) -> None:
        """Click's own presenter fails under the patch, so the lock bites."""
        self._break_click_help_writer(monkeypatch)

        with pytest.raises(OSError, match="Windows error 6"):
            click.Command("probe").main(["--help"], standalone_mode=False)

    @pytest.mark.parametrize(
        ("argv", "marker"),
        [
            (["--help"], "AudioSuite-Pro"),
            (["bpm", "--help"], "--bpm-min"),
            (["cue", "split", "--help"], "--output-dir"),
        ],
    )
    def test_a_help_page_survives_a_broken_console_writer(
        self, monkeypatch, capsys, argv: list[str], marker: str
    ) -> None:
        """The group, a command and a nested command all print their page.

        Click returns the help exit code from ``main`` instead of raising
        ``SystemExit`` there, so the status is asserted on the return value.
        """
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        self._break_click_help_writer(monkeypatch)

        status = cli_base.cli.main(argv, standalone_mode=True)

        stdout = capsys.readouterr().out
        assert status == 0
        assert "Usage:" in stdout
        assert marker in stdout


class TestVersionPresentation:
    """``--version`` is written through ``_echo``, not Click's console writer.

    ``click.version_option`` builds an eager option whose callback ends in
    ``click.echo`` (``click/decorators.py``), so like a help page it exits
    normally and no handler in ``GroupedHelpGroup.main`` could see a PowerShell
    console's ``OSError("Windows error 6")``: the version line went with it
    (D160).
    """

    @staticmethod
    def _break_click_version_writer(monkeypatch: pytest.MonkeyPatch) -> None:
        """Make the writer Click's own version callback calls raise."""
        from click import decorators as click_decorators

        def _raise(*_args: Any, **_kwargs: Any) -> None:
            raise OSError("Windows error 6")

        monkeypatch.setattr(click_decorators, "echo", _raise)

    def test_the_patch_reaches_clicks_own_version_option(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Click's own option fails under the patch, so the lock bites."""

        @click.command()
        @click.version_option("1.2.3", prog_name="probe")
        def probe() -> None:
            raise AssertionError("--version must exit before the body runs")

        self._break_click_version_writer(monkeypatch)

        with pytest.raises(OSError, match="Windows error 6"):
            probe.main(["--version"], standalone_mode=False)

    def test_the_version_line_survives_a_broken_console_writer(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The real CLI still reports the declared version, and exits 0."""
        from audio_suite_shared import cli_app, cli_base
        from audio_suite_shared.project_version import declared_version

        assert cli_app.cli is cli_base.cli
        self._break_click_version_writer(monkeypatch)

        status = cli_base.cli.main(["--version"], standalone_mode=True)

        stdout = capsys.readouterr().out
        assert status == 0
        assert stdout.strip() == f"audiosuite, version {declared_version()}"


class TestFailureDocumentOrder:
    """``--json`` publishes the document before the human explanation.

    A consumer that merges the streams (``audiosuite bpm ... --json 2>&1``)
    must find the payload it parses first and the explanation after it.  The
    D159 invocation record is written between the two, so the order is pinned
    where it can regress rather than left to the reading of ``main``.
    """

    def test_the_document_is_written_first_and_on_stdout(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        from audio_suite_shared import cli_app, cli_base

        assert cli_app.cli is cli_base.cli
        writes: list[tuple[bool, str]] = []
        original = cli_base._echo

        def _record(message: str = "", **kwargs: Any) -> None:
            writes.append((bool(kwargs.get("err")), message))
            original(message, **kwargs)

        monkeypatch.setattr(cli_base, "_echo", _record)
        track = tmp_path / "1-01 Shine On You Crazy Diamond, Parts I-V.mp3"
        track.write_bytes(b"")

        with pytest.raises(SystemExit) as excinfo:
            cli_base.cli.main(["bpm", str(track), "--json"], standalone_mode=True)

        assert excinfo.value.code == 2
        document = next(
            index
            for index, (err, message) in enumerate(writes)
            if not err and message.startswith("{")
        )
        explanation = next(
            index
            for index, (_, message) in enumerate(writes)
            if message.startswith("Error:")
        )
        assert document < explanation
        assert json.loads(writes[document][1])["errors"] == 1


class TestFinishRun:
    """The exit status a command reports once its payload is on stdout."""

    def test_a_fatal_run_exits_1(self) -> None:
        with pytest.raises(SystemExit) as excinfo:
            finish_run(_Result(errors=1, fatal=True))

        assert excinfo.value.code == 1

    @pytest.mark.parametrize("errors", [1, 3])
    def test_a_run_that_reported_errors_exits_1(self, errors: int) -> None:
        """R-06: the payload's ``errors`` governs the status too.

        Before the fix ``convert`` printed ``1 errors`` and returned 0, so a
        scheduler could not tell a clean run from one that converted nothing.
        """
        with pytest.raises(SystemExit) as excinfo:
            finish_run(_Result(total=3, processed=3, errors=errors))

        assert excinfo.value.code == 1

    def test_a_clean_run_returns(self) -> None:
        assert finish_run(_Result(total=2, processed=2, errors=0)) is None

    def test_skips_alone_stay_clean(self) -> None:
        """A skipped file was not a failure: an all-skipped tree exits 0."""
        assert finish_run(_Result(total=4, processed=4, skipped=4, errors=0)) is None

    def test_a_fatal_run_still_counts_one_error(self) -> None:
        """The text summary cannot print a negative count, and JSON forbids it."""
        result = _run_tool("test", MagicMock(side_effect=RuntimeError("boom")))

        assert result.fatal is True
        assert result.errors == 1
        assert result.to_payload("bpm")["errors"] == 1
        assert "fatal" not in result.to_dict()


class TestFinishBatch:
    """The same rule for a command that builds its own payload (D22)."""

    def test_zero_errors_returns(self) -> None:
        assert finish_batch(0) is None

    @pytest.mark.parametrize("errors", [1, 7])
    def test_any_reported_error_exits_1(self, errors: int) -> None:
        with pytest.raises(SystemExit) as excinfo:
            finish_batch(errors)

        assert excinfo.value.code == 1


class TestRunExitStatus:
    """``_run_tool`` commands report a crash and per-file errors through status.

    Before D92 a run that died on its first file printed ``FATAL`` and a
    payload with ``errors: 1``, then exited 0 - a shell couldn't gate on it.
    Before R-06 the *per-file* case was deliberately left at 0, so ``convert``
    exited 0 after converting none of its input; D9 supersedes that.
    """

    @staticmethod
    def _invoke(
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        run_fn: Callable[..., None],
        *argv: str,
    ) -> tuple[int, str, str]:
        from click.testing import CliRunner

        from audio_suite_shared import cli_app, cli_base

        # cli_app is what registers the tool commands onto the group.
        assert cli_app.cli is cli_base.cli
        monkeypatch.setattr("bpm_analyzer.core.file_processor.run_analysis", run_fn)
        result = CliRunner().invoke(cli_base.cli, ["bpm", str(tmp_path), *argv])
        return result.exit_code, result.stdout, result.stderr

    def test_a_fatal_run_exits_1_with_the_reason(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        def _boom(**_kwargs: object) -> None:
            raise RuntimeError("decoder exploded")

        exit_code, stdout, stderr = self._invoke(monkeypatch, tmp_path, _boom, "--json")

        assert exit_code == 1, stderr
        payload = json.loads(stdout)
        assert payload["errors"] == 1
        assert payload["error"] == "decoder exploded"
        assert "FATAL" in stderr

    def test_a_fatal_run_exits_1_in_text_mode(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        def _boom(**_kwargs: object) -> None:
            raise RuntimeError("decoder exploded")

        exit_code, stdout, stderr = self._invoke(monkeypatch, tmp_path, _boom)

        assert exit_code == 1
        # The text summary is the normal display, and it must not leak the
        # failure marker as a count ("-1 errors").
        assert "1 errors" in stdout
        assert "-1" not in stdout
        assert "FATAL" in stderr

    def test_per_file_failures_exit_1_with_the_payload_intact(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """R-06: the document is unchanged and only the status moves."""

        def _three_failures(**kwargs: object) -> None:
            on_complete = kwargs["on_complete"]
            assert callable(on_complete)
            on_complete(total=3, processed=3, skipped=0, errors=3, duration_secs=0.5)

        exit_code, stdout, _ = self._invoke(
            monkeypatch, tmp_path, _three_failures, "--json"
        )

        assert exit_code == 1
        payload = json.loads(stdout)
        assert payload["errors"] == 3
        assert payload["succeeded"] == 0

    def test_a_clean_run_exits_0(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        def _clean(**kwargs: object) -> None:
            on_complete = kwargs["on_complete"]
            assert callable(on_complete)
            on_complete(total=2, processed=2, skipped=0, errors=0, duration_secs=0.5)

        exit_code, _, stderr = self._invoke(monkeypatch, tmp_path, _clean, "--json")

        assert exit_code == 0, stderr

    def test_skips_alone_exit_0(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A tree already in the target format is a clean run, not a failure."""

        def _skipped(**kwargs: object) -> None:
            on_complete = kwargs["on_complete"]
            assert callable(on_complete)
            on_complete(total=3, processed=3, skipped=3, errors=0, duration_secs=0.5)

        exit_code, stdout, stderr = self._invoke(
            monkeypatch, tmp_path, _skipped, "--json"
        )

        assert exit_code == 0, stderr
        payload = json.loads(stdout)
        assert payload["skipped"] == 3
        assert payload["succeeded"] == 0

    def test_every_run_tool_call_site_also_calls_finish_run(self) -> None:
        """A tool that wires ``_run_tool`` but skips the exit check fails here."""
        repo_root = Path(__file__).resolve().parents[2]
        runs: set[str] = set()
        finishes: set[str] = set()
        for cli_file in sorted(repo_root.glob("*/cli.py")):
            calls = {
                node.func.id
                for node in ast.walk(ast.parse(cli_file.read_text(encoding="utf-8")))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            # The package directory, not the file name: every candidate is
            # called ``cli.py``, so keying on the name collapsed both sets to
            # one entry and the scan passed with a call site removed.
            package = cli_file.parent.name
            if "_run_tool" in calls:
                runs.add(package)
            if "finish_run" in calls:
                finishes.add(package)

        assert runs, "no _run_tool call site found - the scan would pass vacuously"
        assert finishes, "no finish_run call site found - the scan would pass vacuously"
        assert not runs - finishes, (
            "CLI modules that use _run_tool without finish_run: "
            f"{sorted(runs - finishes)}"
        )


def _guarded_command(name: str, calls: list[str]) -> click.Command:
    """Build a standalone command guarded by ``folder_run_lock``."""

    @click.command(name)
    @click.argument("directory", type=click.Path(exists=True, file_okay=False))
    @folder_run_lock
    def command(directory: str) -> None:
        calls.append(directory)

    return command


class TestFolderRunLock:
    """One run per folder - of any writing command, not just the same one.

    The guard lives in the shared CLI layer rather than in one command, so
    these locks drive two synthetic commands and assert the rule the real ones
    inherit: a second run over one folder is refused before it does anything
    and the refusal names the holder, a *different* command is refused too
    (two tools rewriting one tag block collide just as two copies do), and a
    run that exits leaves the folder free for the next one.
    """

    def test_a_free_folder_runs_the_command(self, tmp_path: Path) -> None:
        calls: list[str] = []
        result = CliRunner().invoke(_guarded_command("probe", calls), [str(tmp_path)])
        assert result.exit_code == 0, result.output
        assert calls == [str(tmp_path)]

    def test_the_same_commands_second_run_does_nothing(self, tmp_path: Path) -> None:
        calls: list[str] = []
        command = _guarded_command("probe", calls)
        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            result = CliRunner().invoke(command, [str(tmp_path)])
        assert result.exit_code == 1, result.output
        assert "Another audiosuite run is already processing this folder" in (
            result.stderr
        )
        assert "probe, PID " in result.stderr, (
            "the refusal must name the run holding the folder"
        )
        assert calls == [], "the refused run still processed the folder"

    def test_a_different_command_is_refused_too(self, tmp_path: Path) -> None:
        """Command-scoped keying let ``lyrics`` and ``bpm`` rewrite one tag."""
        calls: list[str] = []
        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            result = CliRunner().invoke(
                _guarded_command("other_probe", calls), [str(tmp_path)]
            )
        assert result.exit_code == 1, result.output
        assert "already processing this folder" in result.stderr
        assert "probe, PID " in result.stderr
        assert calls == [], "the second tool rewrote the folder anyway"

    def test_the_command_runs_again_once_the_first_one_ends(
        self, tmp_path: Path
    ) -> None:
        calls: list[str] = []
        command = _guarded_command("probe", calls)
        runner = CliRunner()
        first = runner.invoke(command, [str(tmp_path)])
        second = runner.invoke(command, [str(tmp_path)])
        assert first.exit_code == 0, first.output
        assert second.exit_code == 0, second.output
        assert calls == [str(tmp_path), str(tmp_path)]


#: The commands that rewrite an album's tags in place.  ``refine``, the
#: converters and the splitters write *new* files into their own output folder,
#: so they leave a source album alone and are deliberately absent.
_TAG_WRITING_COMMANDS: tuple[str, ...] = (
    "album-art",
    "album-genre",
    "artnormalize",
    "bpm",
    "fingerprint",
    "genre-sync",
    "key",
    "lyrics",
    "mood-analysis-batch",
    "mood-analyzer",
    "replaygain",
    "scrub",
    "tag-update",
    "tempo",
)


class TestEveryTagWriterAdoptsTheFolderLock:
    """A tag writer without the guard is the cross-tool collision itself.

    The guard is only as good as its adoption: one writing command that skipped
    it could still save the whole tag block over a run holding the folder - the
    very corruption the lock exists to prevent.  These tests drive the real
    group, so a command that loses its decorator fails here rather than in a
    user's album, and they scan the CLI modules so a new ``tag_edit`` command
    cannot arrive unguarded.
    """

    @pytest.mark.parametrize("command_name", _TAG_WRITING_COMMANDS)
    def test_a_held_folder_refuses_the_command(
        self, command_name: str, tmp_path: Path
    ) -> None:
        from audio_suite_shared.cli_app import cli as suite_cli

        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            result = CliRunner().invoke(suite_cli, [command_name, str(tmp_path)])

        assert result.exit_code == 1, (command_name, result.output)
        assert (
            "Another audiosuite run is already processing this folder" in result.stderr
        ), (command_name, result.stderr)
        assert "probe, PID " in result.stderr, (
            f"{command_name} refused without naming the run holding the folder"
        )

    def test_every_tag_edit_batch_module_adopts_the_guard(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        # ``refine`` writes into its own --output folder, so its tag_edit batch
        # never rewrites a source album.
        exempt = {"audio_refinery"}
        guarded: list[str] = []
        unguarded: list[str] = []
        for cli_file in sorted(repo_root.glob("*/cli.py")):
            source = cli_file.read_text(encoding="utf-8")
            package = cli_file.parent.name
            if '"tag_edit"' not in source or package in exempt:
                continue
            if "folder_run_lock" in source:
                guarded.append(package)
            else:
                unguarded.append(package)

        assert guarded, "no guarded tag_edit CLI found - the scan would pass vacuously"
        assert not unguarded, (
            f"CLI modules that write tags in place without folder_run_lock: {unguarded}"
        )
        # Key Detector and Mood Analyzer get their command from the shared
        # builder, so the guard has to be there for either to be covered.
        shared = (repo_root / "audio_suite_shared" / "analysis_cli.py").read_text(
            encoding="utf-8"
        )
        assert '"tag_edit"' in shared
        assert "folder_run_lock" in shared


# ── --end/--no-end: a launcher's window can stay open ────────────────────


class _FakeTerminal:
    """A stdin that reports itself as a terminal and records its reads."""

    def __init__(self, *, tty: bool = True, line: str = "\n") -> None:
        self._tty = tty
        self._line = line
        self.reads = 0

    def isatty(self) -> bool:
        """Report the terminal this double stands for."""
        return self._tty

    def readline(self) -> str:
        """Record the read and return the line the user would have typed."""
        self.reads += 1
        return self._line


class TestHoldConsoleOpen:
    """``--no-end`` waits for the user; every other invocation returns at once.

    The hold lives in the group's ``finally``, so it must never become a way
    to hang a script: only a terminal whose window is visible is waited for,
    and the prompt goes to stderr so a ``--json`` document stays parseable.
    """

    def test_the_absent_flag_does_not_wait(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music"])

        captured = capsys.readouterr()
        assert terminal.reads == 0
        assert captured.err == ""
        assert captured.out == ""

    def test_noend_prompts_on_stderr_and_reads_one_line(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music", "--noend"])

        captured = capsys.readouterr()
        assert terminal.reads == 1
        assert "Press Enter to close this window" in captured.err
        assert captured.out == "", "the --json stream must stay one document"

    def test_the_option_also_works_before_the_folder(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "--noend", "D:/Music"])

        assert terminal.reads == 1

    def test_the_last_flag_wins(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music", "--noend", "--end"])

        assert terminal.reads == 0
        assert capsys.readouterr().err == ""

    def test_a_redirected_stdin_does_not_wait(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        terminal = _FakeTerminal(tty=False)
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music", "--noend"])

        assert terminal.reads == 0
        assert capsys.readouterr().err == ""

    def test_a_window_the_suite_hid_does_not_wait(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # A burst's refused launches keep their window hidden, so a hold there
        # would leave an invisible process waiting for a key nobody can press.
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)
        monkeypatch.setattr(console_window, "window_is_hidden", lambda: True)

        _hold_console_open(["bpm", "D:/Music", "--noend"])

        assert terminal.reads == 0
        assert capsys.readouterr().err == ""

    def test_a_closed_console_is_not_an_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        class _Closed(_FakeTerminal):
            def readline(self) -> str:
                raise EOFError

                monkeypatch.setattr(sys, "stdin", _Closed())

        _hold_console_open(["bpm", "D:/Music", "--noend"])

    def test_the_tools_spelling_holds(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """``--no-end`` is the spelling every tool's handshake already uses."""
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music", "--no-end"])

        assert terminal.reads == 1

    def test_the_spellings_decide_together(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)

        _hold_console_open(["bpm", "D:/Music", "--no-end", "--noend", "--end"])

        assert terminal.reads == 0, "the last spelling must win"

        _hold_console_open(["bpm", "D:/Music", "--end", "--noend"])

        assert terminal.reads == 1

    def test_a_usage_error_keeps_its_status_and_still_holds(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The hold runs in a ``finally``: exit 2 must survive it, not hang."""
        terminal = _FakeTerminal()
        monkeypatch.setattr(sys, "stdin", terminal)
        from audio_suite_shared.cli_app import cli as suite_cli

        with pytest.raises(SystemExit) as caught:
            suite_cli.main(["bpm", "--noend"], prog_name="audiosuite")

        assert caught.value.code == 2
        assert terminal.reads == 1, "the window would have closed on the error"


def _option_spellings(command: click.Command) -> set[str]:
    """Return every long-flag spelling *command* accepts."""
    return {
        flag
        for param in command.params
        if isinstance(param, click.Option)
        for flag in (*param.opts, *param.secondary_opts)
    }


def _registered_commands() -> list[tuple[str, click.Command]]:
    """Return ``(path, command)`` for every command the group registers."""
    from audio_suite_shared.cli_app import cli as suite_cli

    found: list[tuple[str, click.Command]] = []
    for name, command in suite_cli.commands.items():
        nested = getattr(command, "commands", None)
        if isinstance(command, click.Group) and nested:
            found.extend(
                (f"{name} {sub}", sub_command) for sub, sub_command in nested.items()
            )
        else:
            found.append((name, command))
    return found


class TestEveryCommandCarriesTheConsoleOption:
    """A command without ``--no-end`` is one whose window a launcher closes."""

    def test_every_command_accepts_both_spellings(self) -> None:
        commands = _registered_commands()
        missing = [
            name
            for name, command in commands
            if not {"--no-end", "--noend"} <= _option_spellings(command)
        ]
        assert len(commands) >= 33, (
            "the scan found too few commands to prove anything: "
            f"{sorted(name for name, _ in commands)}"
        )
        assert not missing, f"commands that cannot hold their window: {missing}"

    def test_every_command_but_spectrogram_takes_the_end_pair(self) -> None:
        commands = dict(_registered_commands())
        paired = {
            name
            for name, command in commands.items()
            if any(
                "--end" in param.opts and "--no-end" in param.secondary_opts
                for param in command.params
                if isinstance(param, click.Option)
            )
        }
        assert "spectrogram" in commands
        assert "spectrogram" not in paired, (
            "spectrogram's --end is a float, not the console pair"
        )
        assert len(paired) >= 32, f"only {len(paired)} commands take the pair"

    def test_the_alias_stays_out_of_help(self) -> None:
        """Prose documents ``--noend``; a help page keeps one short line."""
        from audio_suite_shared.cli_app import cli as suite_cli

        alias = next(
            param
            for param in suite_cli.commands["bpm"].params
            if isinstance(param, click.Option) and "--noend" in param.opts
        )
        assert alias.hidden is True

    def test_spectrogram_holds_on_the_tools_spelling(self) -> None:
        from audio_suite_shared.cli_app import cli as suite_cli

        spellings = _option_spellings(suite_cli.commands["spectrogram"])
        assert {"--no-end", "--noend"} <= spellings

    def test_spectrogram_keeps_end_as_its_render_window(self) -> None:
        from audio_suite_shared.cli_app import cli as suite_cli

        command = suite_cli.commands["spectrogram"]
        end = next(
            param
            for param in command.params
            if isinstance(param, click.Option) and param.name == "end"
        )
        assert end.is_flag is False, "the render window became a flag"
        assert isinstance(end.type, click.FloatRange), (
            f"the render window's seconds became {end.type!r}"
        )


class TestSharedSpellingsMatchTheHandshake:
    """A shared flag the tools' handshake also carries spells it the same way.

    ``--end`` was ``--noend`` on the CLI alone, so a caller repeating the
    driver's token met "No such option"; ``--dry/--live`` and ``--workers``
    already matched.  ``--parallel`` is deliberately *not* ``--parallel-run``:
    the handshake's token mirrors the Run Controls panel (``parallel_var``,
    described as a display-only driver field) while ``--parallel`` selects the
    worker path (``parallel_mode``, what ``run_analysis`` routes on), and the
    tools' own parsers keep the two apart in one argv.
    """

    #: The one accepted spelling difference is the ``--noend`` alias of
    #: ``--no-end``.  A frozen set, so a new near-miss is a decision.
    NEAR_MISSES: dict[str, set[str]] = {"--noend": {"--no-end"}}

    def _every_spelling(self) -> set[str]:
        spellings: set[str] = set()
        for _, command in _registered_commands():
            spellings |= _option_spellings(command)
        return spellings

    def test_the_tokens_that_share_a_meaning_are_spelled_the_same(self) -> None:
        spellings = self._every_spelling()
        assert {"--dry", "--live", "--end", "--no-end"} <= spellings, (
            "a shared flag the handshake also carries lost its spelling"
        )
        assert "--workers" in spellings

    def test_no_shared_flag_is_spelled_almost_like_its_token(self) -> None:
        from audio_suite_shared.cli_helpers import HANDSHAKE_FLAG_PAIRS

        tokens = {token for pair in HANDSHAKE_FLAG_PAIRS for token in pair}
        by_squashed = {token.replace("-", ""): token for token in tokens}
        near: dict[str, set[str]] = {}
        for spelling in self._every_spelling():
            token = by_squashed.get(spelling.replace("-", ""))
            if token is not None and token != spelling:
                near.setdefault(spelling, set()).add(token)
        assert near == self.NEAR_MISSES, (
            "a CLI-only spelling disagrees with the handshake token: "
            f"{near} != {self.NEAR_MISSES}"
        )

    def test_parallel_stays_the_workers_switch(self) -> None:
        """``--parallel-run`` is the driver's panel mirror, not this switch."""
        spellings = self._every_spelling()
        assert {"--parallel", "--no-parallel"} <= spellings
        assert not {"--parallel-run", "--no-parallel-run"} & spellings, (
            "--parallel-run mirrors the Run Controls panel (a display-only "
            "driver field); the CLI's worker switch is --parallel"
        )


class TestNoEndEndToEnd:
    """The real entry point: no terminal, no wait, one JSON document."""

    @pytest.mark.parametrize("spelling", ["--no-end", "--noend"])
    def test_the_flag_with_a_closed_stdin_returns_at_once(self, spelling: str) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-W",
                "error::UserWarning",
                "-c",
                "from audio_suite_shared.cli_app import cli\ncli()",
                "licences",
                spelling,
                "--json",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            timeout=300,
            check=False,
        )

        assert completed.returncode == 0, completed.stderr
        document = json.loads(completed.stdout)
        assert document["command"] == "licences"
        assert "Press Enter" not in completed.stdout
        assert "used more than once" not in completed.stderr
