"""A launcher's burst of runs keeps one console window.

A player that starts the CLI once per selected track - MusicBee's external
application does - gets a console window from Windows for every launched
process.  :mod:`audio_suite_shared.console_window` hides the windows that exist
only for one launch and lets the run doing the work show its own again.  These
tests replace the two Windows calls, so they assert the rule rather than the
platform: which console counts as the launch's, when a window is hidden, and
when it is shown again.

Changed in 3.0.0: new file - the launcher console rule and the folder guard's
part in it (2026-11-29).
Changed in 3.0.0: locks ``window_is_hidden``, which the ``--no-end`` hold reads
before it waits: a window hidden for a refused launch never prompts.
Changed in 3.3.1: the three tests that expect a hidden window now pin the
parent image.  They replaced ``_attached_process_ids`` but read the real parent,
so a run started from a shell (Git Bash starts pytest from ``bash.exe``) made
``hide_launcher_console`` refuse to hide the user's terminal and the tests
failed - correctly, and for the wrong reason.  The parent is now stated, so the
verdict follows the rule and not the shell that started pytest.
"""

from __future__ import annotations

import os

import click
import pytest
from click.testing import CliRunner

from audio_suite_shared import cli_base, console_window
from audio_suite_shared.run_lock import single_instance


@pytest.fixture(autouse=True)
def _console_visibility(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """Record every visibility change and start from a visible console."""
    visibility: list[bool] = []

    def _record(visible: bool) -> bool:
        visibility.append(visible)
        return True

    monkeypatch.setattr(console_window, "_hidden", False)
    monkeypatch.setattr(console_window, "_restore_suppressed", False)
    monkeypatch.setattr(console_window, "_set_visibility", _record)
    return visibility


def _guarded_command(name: str, calls: list[str]) -> click.Command:
    """Build a standalone command guarded by the folder run lock."""

    @click.command(name)
    @click.argument("directory", type=click.Path(exists=True, file_okay=False))
    @cli_base.folder_run_lock
    def command(directory: str) -> None:
        calls.append(directory)

    return command


class TestWhichConsoleIsHidden:
    """Only a console Windows created for this launch alone is hidden."""

    def test_a_launchs_own_console_is_hidden(
        self,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The launcher and this process are the only two attached."""
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid()],
        )
        # The parent image is stated, not read: pytest may be started from a
        # shell, and a shell's console is never hidden.
        monkeypatch.setattr(
            console_window, "_parent_process_name", lambda: "audiosuite.exe"
        )

        assert console_window.hide_launcher_console() is True
        assert _console_visibility == [False]

    def test_a_terminal_console_is_left_alone(
        self,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A shell is attached too, so someone is watching this window."""
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid(), 4242],
        )

        assert console_window.hide_launcher_console() is False
        assert _console_visibility == [], "the user's terminal window was hidden"

    def test_a_shell_that_started_this_run_is_left_alone(
        self,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Shell and launcher both add one process; only the shell is a person."""
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid()],
        )
        monkeypatch.setattr(console_window, "_parent_process_name", lambda: "cmd.exe")

        assert console_window.hide_launcher_console() is False
        assert _console_visibility == [], (
            "the shell the user is typing in lost its window"
        )

    def test_a_launcher_that_started_this_run_is_hidden(
        self,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid()],
        )
        monkeypatch.setattr(
            console_window, "_parent_process_name", lambda: "audiosuite.exe"
        )

        assert console_window.hide_launcher_console() is True
        assert _console_visibility == [False]

    def test_no_console_means_nothing_to_hide(
        self,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(console_window, "_attached_process_ids", lambda: None)

        assert console_window.hide_launcher_console() is False
        assert _console_visibility == []

    def test_hiding_twice_changes_nothing(
        self, _console_visibility: list[bool]
    ) -> None:
        assert console_window.hide_own_console() is True
        assert console_window.hide_own_console() is True
        assert _console_visibility == [False]


class TestShowingTheWindowAgain:
    """The run doing the work is the one the user can watch."""

    def test_showing_restores_a_hidden_window(
        self, _console_visibility: list[bool]
    ) -> None:
        console_window.hide_own_console()

        assert console_window.show_own_console() is True
        assert _console_visibility == [False, True]

    def test_a_visible_window_is_not_shown_again(
        self, _console_visibility: list[bool]
    ) -> None:
        assert console_window.show_own_console() is False
        assert _console_visibility == []

    def test_a_suppressed_restore_keeps_the_window_hidden(
        self, _console_visibility: list[bool]
    ) -> None:
        """A refusal has nothing to show: nobody watches a launcher's console."""
        console_window.hide_own_console()
        console_window.suppress_console_restore()

        assert console_window.show_own_console() is False
        assert _console_visibility == [False]

    def test_echo_shows_the_window_before_it_writes(
        self, _console_visibility: list[bool], capsys: pytest.CaptureFixture[str]
    ) -> None:
        console_window.hide_own_console()

        cli_base._echo("Processing 3 files")

        assert _console_visibility == [False, True]
        assert "Processing 3 files" in capsys.readouterr().out

    def test_the_window_is_shown_once_not_per_line(
        self, _console_visibility: list[bool], capsys: pytest.CaptureFixture[str]
    ) -> None:
        console_window.hide_own_console()

        cli_base._echo("first")
        cli_base._echo("second")

        assert _console_visibility == [False, True]
        capsys.readouterr()


class TestAskingWhetherTheWindowIsHidden:
    """The ``--no-end`` hold must not wait where nobody can see its prompt."""

    def test_a_visible_window_is_not_hidden(self) -> None:
        assert console_window.window_is_hidden() is False

    def test_a_hidden_window_reports_itself(self) -> None:
        console_window.hide_own_console()

        assert console_window.window_is_hidden() is True

    def test_showing_the_window_again_clears_it(self) -> None:
        console_window.hide_own_console()
        console_window.show_own_console()

        assert console_window.window_is_hidden() is False

    def test_a_refused_launch_stays_hidden(self) -> None:
        console_window.hide_own_console()
        console_window.suppress_console_restore()
        console_window.show_own_console()

        assert console_window.window_is_hidden() is True


class TestTheFolderGuardAndTheWindow:
    """The guard decides which launch keeps its window."""

    def test_the_run_that_takes_the_folder_shows_its_window(
        self,
        tmp_path,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid()],
        )
        # The parent image is stated, not read: pytest may be started from a
        # shell, and a shell's console is never hidden.
        monkeypatch.setattr(
            console_window, "_parent_process_name", lambda: "audiosuite.exe"
        )
        calls: list[str] = []
        console_window.hide_launcher_console()

        result = CliRunner().invoke(_guarded_command("probe", calls), [str(tmp_path)])

        assert result.exit_code == 0, result.output
        assert calls == [str(tmp_path)]
        assert _console_visibility == [False, True]

    def test_a_refused_run_stays_hidden_while_it_reports(
        self,
        tmp_path,
        _console_visibility: list[bool],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The refusal is logged; its window must not join the one working."""
        monkeypatch.setattr(
            console_window,
            "_attached_process_ids",
            lambda: [os.getpid(), os.getppid()],
        )
        # The parent image is stated, not read: pytest may be started from a
        # shell, and a shell's console is never hidden.
        monkeypatch.setattr(
            console_window, "_parent_process_name", lambda: "audiosuite.exe"
        )
        calls: list[str] = []
        console_window.hide_launcher_console()

        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            result = CliRunner().invoke(
                _guarded_command("other_probe", calls), [str(tmp_path)]
            )

        # The group presents a refusal through _echo; it must stay hidden.
        cli_base._echo("Error: another run has this folder", err=True)

        assert result.exit_code == 1, result.output
        assert "already processing this folder" in result.stderr
        assert calls == []
        assert _console_visibility == [False], (
            "the refused run reopened the window it was given"
        )
