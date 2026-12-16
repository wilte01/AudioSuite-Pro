"""Tests for audio_suite_shared.suite_app — the shell's worker hand-off.

Strategy
--------
A window's own rendering is covered by that window's suite; what belongs to the
shell is the hand-off around it: a fresh queue per run, a daemon thread, and the
``event_pump.pump_events`` poller that drains the queue while the thread lives,
plus the run report whose ``SUMMARY:`` footer every tool's View Log reads.
Each test drives the real methods on an ``object.__new__`` shell with a stub
root, so no Tk display is needed and nothing is mocked that the shell owns.

Changed in 2.9.0: new file.  ``_start_worker``, ``_poll_ui_updates`` and the
base ``_dispatch_ui_message`` moved here from four adopters that had written the
same wrapper byte for byte (D31).
Changed in 2.9.0: covers ``_write_run_report_standard``, the report three
adopters had written for themselves (D32).
Changed in 2.9.0: covers the writer creating its report's folder, and a write
failure the folder creation cannot repair (D33).
Changed in 2.9.0: covers the run controls a preset-carrying window shares -
the config key, the preset trio, the driver's argv mirror, the analysis start
- and the Auto End marker (D56).
Changed in 2.9.0: covers the two adopters the plain trio could not serve - a
window whose saved key differs from its variable's name, and one whose
presets still live under the older per-tool keys (D58).

Changed in 2.9.0: covers the shell's Auto End close - the marker it writes,
the status sentence it shows, and a checkbox-only launch (D60).
Changed in 3.0.0: covers the window side of the one-run-per-folder guard -
the claim a run takes before its worker starts, the refusal that names the
holder, the release when the worker ends, and every tag-writing window's
adoption of the pair (2026-11-29).
Changed in 3.0.0: covers the claim a run gives back when its worker never
starts - a failed spawn, or a ``_start_run`` that raised first - which is what
replaced the in-process sharing rule.
Changed in 3.0.0: covers the refusal a driver-launched window answers with - it
closes with ``run_lock.REFUSED_EXIT_CODE``, so the refused step is reported as
refused instead of completed and the batch is not left waiting on it.
Changed in 3.0.0: the refusal is also driven through a real launcher.  Whether
the window's ``SystemExit`` reaches the interpreter is decided by Tk's own
callback wrapper, not by the window, so a stub root cannot prove it: the test
launches ``Tempo_Analyzer.pyw`` with the Master Driver's argv against a held
folder and reads the status the process really exits with.

Changed in 3.2.0: the tag-writing window census drops the retired window (REC-5).
"""
# Changed in 3.3.1: locks the UX phase 1 change.
# Changed in 3.5.1: the Setup caption lock now checks the Guide link key under
# the heading instead of the removed run_summary sentence (Phase 1).

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from queue import SimpleQueue
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import suite_app, suite_config
from audio_suite_shared.event_pump import DEFAULT_POLL_MS
from audio_suite_shared.run_lock import (
    REFUSED_EXIT_CODE,
    describe_holder,
    single_instance,
)
from audio_suite_shared.suite_app import SuiteApp, releases_folder_run
from audio_suite_shared.ui_common import GuideLink
from tests.launcher_run import prepare_driver_launch


class _Window(SuiteApp):
    """A shell whose dispatch only records, so no Tk root is built."""

    def _dispatch_ui_message(self, message: tuple[Any, ...]) -> None:
        self.rendered.append(message)


def _window() -> _Window:
    """Return a shell with a stub root and nothing running.

    Returns:
        The window, with an empty render log and no run thread.
    """
    app = object.__new__(_Window)
    app.root = MagicMock()
    app.rendered = []
    return app


class TestStartWorker:
    def test_it_builds_the_runs_queue_and_starts_a_daemon_thread(self) -> None:
        app = _window()
        started = threading.Event()
        release = threading.Event()

        def _target(token: str) -> None:
            """Stand in for a run: announce itself and wait to be released."""
            started.set()
            release.wait(5)

        app._start_worker(_target, ("first",))

        assert started.wait(5), "the target never ran"
        try:
            assert isinstance(app._ui_updates, SimpleQueue)
            thread = app._run_thread
            assert thread is not None and thread.daemon and thread.is_alive()
        finally:
            release.set()
            assert app._run_thread is not None
            app._run_thread.join(5)

    def test_it_starts_the_poller_while_the_run_is_live(self) -> None:
        app = _window()
        started = threading.Event()
        release = threading.Event()

        def _target() -> None:
            """Stand in for a run that stays alive until released."""
            started.set()
            release.wait(5)

        app._start_worker(_target, ())

        assert started.wait(5), "the target never ran"
        try:
            app.root.after.assert_called_once()
            delay, callback = app.root.after.call_args.args
            assert delay == DEFAULT_POLL_MS
            assert callback == app._poll_ui_updates
        finally:
            release.set()
            assert app._run_thread is not None
            app._run_thread.join(5)

    def test_every_run_gets_its_own_queue(self) -> None:
        # A message left in a finished run's queue must not reach the next one.
        app = _window()

        app._start_worker(lambda: None, ())
        assert app._run_thread is not None
        app._run_thread.join(5)
        first = app._ui_updates
        first.put(("stale",))

        app._start_worker(lambda: None, ())
        assert app._run_thread is not None
        app._run_thread.join(5)

        assert app._ui_updates is not first
        assert app.rendered == []


class TestPollUiUpdates:
    def test_it_renders_every_queued_message_in_order(self) -> None:
        app = _window()
        app._ui_updates = SimpleQueue()
        for item in (("progress", 1), ("progress", 2), ("complete",)):
            app._ui_updates.put(item)

        app._poll_ui_updates()

        assert app.rendered == [("progress", 1), ("progress", 2), ("complete",)]
        app.root.after.assert_not_called()

    def test_it_re_arms_while_the_run_is_live(self) -> None:
        app = _window()
        app._ui_updates = SimpleQueue()
        app._run_thread = MagicMock()
        app._run_thread.is_alive.return_value = True

        app._poll_ui_updates()

        app.root.after.assert_called_once()
        assert app.root.after.call_args.args[1] == app._poll_ui_updates

    def test_it_stops_once_the_run_has_ended(self) -> None:
        app = _window()
        app._ui_updates = SimpleQueue()
        app._ui_updates.put(("complete",))
        app._run_thread = MagicMock()
        app._run_thread.is_alive.return_value = False

        app._poll_ui_updates()

        assert app.rendered == [("complete",)]
        app.root.after.assert_not_called()


class TestDispatchIsTheToolsOwn:
    def test_the_base_shell_has_no_rendering_of_its_own(self) -> None:
        app = object.__new__(SuiteApp)

        with pytest.raises(NotImplementedError, match="_dispatch_ui_message"):
            app._dispatch_ui_message(("progress", 1))


class TestWriteRunReport:
    def test_it_writes_the_header_the_entries_and_the_summary(
        self, tmp_path: Path
    ) -> None:
        app = _window()
        app._log_path = str(tmp_path / "run_log.txt")
        app.TAGGED_LABEL = "Files read"

        app._write_run_report_standard(
            header=["REPORT\n"],
            log_entries=["[OK] a.mp3\n"],
            rows=(),
            total=2,
            tagged=1,
            skipped=1,
            errors=0,
            duration_secs=75.0,
        )

        lines = (tmp_path / "run_log.txt").read_text(encoding="utf-8").splitlines()
        assert lines[:2] == ["REPORT", "[OK] a.mp3"]
        for expected in (
            "SUMMARY:",
            "Total files: 2",
            "Files read: 1",
            "Skipped: 1",
            "Errors: 0",
            "Time: 01:15",
        ):
            assert expected in lines, lines
        assert lines[-1] == "Time: 01:15"
        assert lines.index("[OK] a.mp3") < lines.index("SUMMARY:")

    def test_the_tools_own_rows_follow_the_shared_counters(
        self, tmp_path: Path
    ) -> None:
        app = _window()
        app._log_path = str(tmp_path / "run_log.txt")
        app.TAGGED_LABEL = "Files scanned"

        app._write_run_report_standard(
            header=[],
            log_entries=[],
            rows=(("Duplicate groups", "2"), ("Files quarantined", "3")),
            total=4,
            tagged=4,
            skipped=0,
            errors=0,
            duration_secs=0.0,
        )

        lines = (tmp_path / "run_log.txt").read_text(encoding="utf-8").splitlines()
        assert lines.index("Errors: 0") < lines.index("Duplicate groups: 2")
        assert lines.index("Duplicate groups: 2") < lines.index("Files quarantined: 3")

    def test_a_failed_write_is_logged_not_raised(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        # The writer creates the folder, so the failure has to be one mkdir
        # cannot repair: the report path is itself a directory.  The run's audio
        # work is already done, so the completion must not raise off-thread.
        app = _window()
        app._log_path = str(tmp_path)
        app.TAGGED_LABEL = "Files read"

        with caplog.at_level(logging.ERROR):
            app._write_run_report_standard(
                header=[],
                log_entries=[],
                rows=(),
                total=1,
                tagged=1,
                skipped=0,
                errors=0,
                duration_secs=0.0,
            )

        assert "Could not write log" in caplog.text

    def test_it_creates_the_reports_folder(self, tmp_path: Path) -> None:
        # A run that writes into a fresh output directory must still leave a
        # report View Log can open, not a logged failure.
        app = _window()
        app._log_path = str(tmp_path / "run" / "nested" / "run_log.txt")
        app.TAGGED_LABEL = "Files read"

        app._write_run_report_standard(
            header=["REPORT\n"],
            log_entries=[],
            rows=(),
            total=1,
            tagged=1,
            skipped=0,
            errors=0,
            duration_secs=0.0,
        )

        assert Path(app._log_path).is_file()


class _ControlsWindow(_Window):
    """A shell with the run controls a preset-carrying analysis window has."""

    SETTINGS_PREFIX = "probe"
    TOOL_ID = "probe"
    STARTING_STATUS = "Probing..."

    started: bool = False

    def _start_run(self) -> None:
        self.started = True


class _AliasWindow(_ControlsWindow):
    """A window whose saved preset keys are not its variables' names."""

    PRESET_ALIASES = {"execution_mode": "run_mode"}


class _LegacyWindow(_ControlsWindow):
    """A window whose presets live under the older per-tool keys."""

    PRESET_KEY_PREFIX = "legacy"

    def _collect_settings(self) -> dict[str, Any]:
        """Collect the one setting this window's presets carry."""
        return {"threshold": 1.0}


def _controls_window(
    window_class: type[_ControlsWindow] = _ControlsWindow,
) -> _ControlsWindow:
    """Return a controls shell with stub Tk variables and a stub start button.

    Args:
        window_class: The adopter whose preset fields seed the stubs.

    Returns:
        The window, with one stub variable per preset field.
    """
    app = object.__new__(window_class)
    app.root = MagicMock()
    app.rendered = []
    for name in window_class.PRESET_FIELDS:
        setattr(app, name, MagicMock(**{"get.return_value": f"{name}-value"}))
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.auto_end = False
    app.start_btn = MagicMock()
    app.file_listbox = MagicMock()
    app.progress = {}
    app.notebook = MagicMock()
    app.processing_frame = MagicMock()
    app.overall_status = MagicMock()
    app._refresh_preset_list = MagicMock()
    app.slot_vars = [MagicMock() for _ in range(6)]
    return app


class TestRunControls:
    def test_a_preset_carries_every_declared_field(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window()
        saved: dict[str, Any] = {}

        def _save(_tool: str, _name: str, settings: dict[str, Any]) -> None:
            saved.update(settings)

        monkeypatch.setattr(suite_config, "save_preset", _save)
        monkeypatch.setattr(suite_config, "list_presets", lambda _tool: ["One"])

        app.store_preset("One")

        assert saved == {
            name: f"{name}-value" for name in _ControlsWindow.PRESET_FIELDS
        }
        app._refresh_preset_list.assert_called_once_with(["One"])

    def test_selecting_a_preset_restores_only_what_it_carries(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window()

        def _load(_tool: str, _name: str) -> dict[str, Any]:
            return {"run_mode": "Live Update"}

        monkeypatch.setattr(suite_config, "load_preset", _load)

        app.use_preset("One")

        app.run_mode.set.assert_called_once_with("Live Update")
        app.max_workers.set.assert_not_called()

    def test_deleting_a_preset_refreshes_the_combo(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window()
        deleted: list[tuple[str, str]] = []
        monkeypatch.setattr(
            suite_config,
            "delete_preset",
            lambda tool, name: deleted.append((tool, name)),
        )
        monkeypatch.setattr(suite_config, "list_presets", lambda _tool: [])

        app.remove_preset("One")

        assert deleted == [("probe", "One")]
        app._refresh_preset_list.assert_called_once_with([])

    def test_a_window_can_store_a_setting_under_another_key(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window(_AliasWindow)
        saved: dict[str, Any] = {}
        monkeypatch.setattr(
            suite_config, "save_preset", lambda _tool, _name, s: saved.update(s)
        )
        monkeypatch.setattr(suite_config, "list_presets", lambda _tool: [])

        app.store_preset("One")

        assert saved["execution_mode"] == "run_mode-value"
        assert "run_mode" not in saved

        monkeypatch.setattr(
            suite_config,
            "load_preset",
            lambda _tool, _name: {"execution_mode": "Live"},
        )

        app.use_preset("One")

        app.run_mode.set.assert_called_once_with("Live")

    def test_a_window_can_keep_the_older_per_tool_preset_keys(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window(_LegacyWindow)
        written: list[tuple[str, str, dict[str, Any]]] = []
        dropped: list[tuple[str, str]] = []
        monkeypatch.setattr(
            suite_app,
            "save_tool_preset",
            lambda prefix, name, settings: written.append((prefix, name, settings)),
        )
        monkeypatch.setattr(
            suite_app,
            "delete_tool_preset",
            lambda prefix, name: dropped.append((prefix, name)),
        )
        monkeypatch.setattr(suite_app, "load_preset_names", lambda _key: ["Old"])

        app.store_preset("Old")
        app.remove_preset("Old")

        assert written == [("legacy", "Old", {"threshold": 1.0})]
        assert dropped == [("legacy", "Old")]
        assert app._refresh_preset_list.call_args_list == [
            ((["Old"],), {}),
            ((["Old"],), {}),
        ]

        monkeypatch.setattr(
            suite_app,
            "load_tool_preset",
            lambda _prefix, _name: {"threshold": 2.0},
        )
        app._apply_preset = MagicMock()

        app.use_preset("Old")

        app._apply_preset.assert_called_once_with({"threshold": 2.0})

    def test_a_missing_legacy_preset_applies_nothing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _controls_window(_LegacyWindow)
        monkeypatch.setattr(suite_app, "load_tool_preset", lambda _prefix, _name: None)
        app._apply_preset = MagicMock()

        app.use_preset("Gone")

        app._apply_preset.assert_not_called()

    def test_a_driver_launch_mirrors_the_handshake_and_auto_starts(self) -> None:
        app = _controls_window()
        parsed = MagicMock(
            folder_path="C:/music",
            live_mode=True,
            auto_start=True,
            auto_end=True,
            clear_logs=True,
            parallel_run=True,
            analysis_duration=45,
            parallel_mode=False,
            max_workers=2,
        )

        app._mirror_cli_args(parsed)

        app.folder_path.set.assert_called_once_with("C:/music")
        app.run_mode.set.assert_called_once_with("Live Update")
        app.analysis_duration.set.assert_called_once_with(45)
        assert app.auto_end is True
        app.root.after.assert_called_once_with(1500, app.start_processing)

    def test_start_processing_snapshots_and_starts_the_run(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        app = _controls_window()
        folder = str(tmp_path)
        app.folder_path = MagicMock(**{"get.return_value": folder})
        app.run_mode = MagicMock(**{"get.return_value": "Live Update"})
        app.analysis_duration = MagicMock(**{"get.return_value": 45})
        app.parallel_mode = MagicMock(**{"get.return_value": True})
        app.max_workers = MagicMock(**{"get.return_value": 6})
        app.slot_vars = [MagicMock() for _ in range(4)]
        app._launched_from_driver = True
        saved: dict[str, object] = {}
        monkeypatch.setattr(
            suite_config,
            "save_value",
            lambda key, value: saved.update({key: value}),
        )

        app.start_processing()

        assert saved == {"probe_parallel_mode": True, "probe_max_workers": 4}
        assert app._dir_path == folder
        assert app._is_dry_run is False
        assert app._analysis_seconds == 45
        assert app._parallel is True
        assert app._workers == 4
        assert app.started is True
        app.overall_status.set.assert_called_once_with("Probing...")

    def test_auto_end_marks_the_report_and_schedules_the_close(
        self, tmp_path: Path
    ) -> None:
        app = _controls_window()
        app._log_path = str(tmp_path / "probe_log.txt")
        Path(app._log_path).write_text("PROBE REPORT\n", encoding="utf-8")

        app.close_for_auto_end()

        text = Path(app._log_path).read_text(encoding="utf-8")
        assert text.startswith("PROBE REPORT\n")
        assert text.endswith("\n[Auto End enabled - closing in 2 seconds...]\n")
        app.root.after.assert_called_once_with(2000, app.root.destroy)

    def test_auto_end_reads_the_flag_or_the_checkbox(self) -> None:
        app = _controls_window()
        app.auto_end_var = MagicMock(**{"get.return_value": False})
        app.auto_end = False
        assert app.auto_end_requested() is False

        app.auto_end_var.get.return_value = True
        assert app.auto_end_requested() is True

        app.auto_end_var.get.return_value = False
        app.auto_end = True
        assert app.auto_end_requested() is True

    def test_a_shell_without_its_checkbox_reads_the_flag(self) -> None:
        app = object.__new__(suite_app.SuiteApp)
        app.auto_end = False
        assert app.auto_end_requested() is False
        app.auto_end = True
        assert app.auto_end_requested() is True

    def test_close_for_auto_end_shows_the_sentence_in_a_status_line(
        self, tmp_path: Path
    ) -> None:
        app = _controls_window()
        app._log_path = str(tmp_path / "probe_log.txt")
        Path(app._log_path).write_text("PROBE REPORT\n", encoding="utf-8")
        status = MagicMock()

        app.close_for_auto_end(status=status)

        status.set.assert_called_once_with("Auto End enabled - closing in 2 seconds...")
        assert (
            Path(app._log_path)
            .read_text(encoding="utf-8")
            .endswith("\n[Auto End enabled - closing in 2 seconds...]\n")
        )
        app.root.after.assert_called_once_with(2000, app.root.destroy)


class _FolderWindow(_Window):
    """A shell whose worker is guarded the way every tag writer's is."""

    #: Set by the test that needs the decorated worker to fail.
    fails: bool = False

    @releases_folder_run
    def work(self) -> None:
        """Stand in for a tag writer's worker: returns, or raises."""
        if self.fails:
            raise RuntimeError("worker crashed")


def _folder_window(folder: Path) -> _FolderWindow:
    """Return a stub shell with a folder and the widgets a claim touches.

    Args:
        folder: The folder the window's run will process.

    Returns:
        The window, with a stub root, a start button and a status line.
    """
    app = object.__new__(_FolderWindow)
    app.root = MagicMock()
    app.folder_path = MagicMock()
    app.folder_path.get.return_value = str(folder)
    app.start_btn = MagicMock()
    app.overall_status = MagicMock()
    return app


class TestOneRunPerFolder:
    """A window's run holds its album, so no other writing surface may.

    The claim is the same folder lock the CLI commands take: a window that
    starts tagging an album stops a ``bpm`` command - or another window - from
    rewriting that album's tag block at the same moment, and a window refused
    the folder leaves its own Start button alone instead of reporting a run it
    never made.
    """

    def test_the_cli_guard_sees_the_windows_claim(self, tmp_path: Path) -> None:
        app = _folder_window(tmp_path)
        assert app.claim_folder_run(str(tmp_path), "bpm") is True

        with single_instance(tmp_path, command="audiosuite bpm") as second:
            assert second is False, (
                "a CLI run may start while the window tags the album"
            )

        app._folder_run_lock.release()
        with single_instance(tmp_path) as freed:
            assert freed is True

    def test_a_spawn_that_fails_gives_the_folder_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A claim with no worker to release it must not outlive the spawn.

        Left behind, it would refuse this window's own next attempt and every
        other process - a CLI run, a Master Driver step, another window - for
        the life of the window, with no run behind it.
        """
        app = _folder_window(tmp_path)
        assert app.claim_folder_run(str(tmp_path), "bpm") is True

        def _cannot_spawn(*_args: object, **_kwargs: object) -> None:
            raise RuntimeError("can't start new thread")

        monkeypatch.setattr(suite_app.threading, "Thread", _cannot_spawn)
        with pytest.raises(RuntimeError):
            app._start_worker(lambda: None, ())

        assert app._folder_run_lock is None, "the failed spawn kept the album"
        with single_instance(tmp_path) as other:
            assert other is True, "every other run is refused for the process's life"

    def test_a_start_run_that_raises_gives_the_folder_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The windows that spawn their own thread inside ``_start_run``."""
        app = _controls_window()
        folder = str(tmp_path)
        app.folder_path = MagicMock(**{"get.return_value": folder})
        app.FOLDER_RUN_COMMAND = "bpm"
        app.run_mode = MagicMock(**{"get.return_value": "Live Update"})
        app.analysis_duration = MagicMock(**{"get.return_value": 45})
        app.parallel_mode = MagicMock(**{"get.return_value": True})
        app.max_workers = MagicMock(**{"get.return_value": 6})
        app.slot_vars = [MagicMock() for _ in range(4)]
        app._launched_from_driver = True
        monkeypatch.setattr(suite_config, "save_value", lambda key, value: None)
        app._start_run = MagicMock(side_effect=RuntimeError("can't start new thread"))

        with pytest.raises(RuntimeError):
            app.start_processing()

        assert app._folder_run_lock is None, "the failed run kept the album"
        with single_instance(tmp_path) as other:
            assert other is True, "every other run is refused for the process's life"

    def test_a_live_worker_keeps_its_claim(self, tmp_path: Path) -> None:
        """Releasing under a running worker would unguard the album it writes."""
        app = _folder_window(tmp_path)
        assert app.claim_folder_run(str(tmp_path), "bpm") is True
        running = MagicMock()
        running.is_alive.return_value = True
        app._run_thread = running

        app._release_unstarted_claim()

        assert app._folder_run_lock is not None, "a running run lost its folder"
        app.release_folder_run()
        with single_instance(tmp_path) as freed:
            assert freed is True

    def test_a_held_folder_refuses_the_run_and_leaves_the_window_idle(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shown = MagicMock()
        monkeypatch.setattr(suite_app.messagebox, "showerror", shown)
        app = _folder_window(tmp_path)

        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            assert app.claim_folder_run(str(tmp_path), "bpm") is False

        assert app._folder_run_lock is None, "a refused run kept the folder"
        title, message = shown.call_args.args
        assert title == "Folder Already In Use"
        assert "Another audiosuite run is already processing this folder" in message
        assert "probe, PID " in message, (
            "the refusal must name the run holding the folder"
        )
        # An interactive refusal leaves the window the user can retry.
        app.root.destroy.assert_not_called()
        app.start_btn.config.assert_called_once_with(state="normal")
        app.overall_status.set.assert_called_once_with(
            "Folder already in use - nothing was changed."
        )

    def test_a_driver_launch_answers_a_refusal_with_its_own_exit_status(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The driver blocks until the step's process ends, so an idle window
        would stall the batch for ever: a driver-launched refusal closes
        instead, with the status the batch reports as refused, not completed."""
        shown = MagicMock()
        monkeypatch.setattr(suite_app.messagebox, "showerror", shown)
        app = _folder_window(tmp_path)
        app._launched_from_driver = True

        with single_instance(tmp_path, command="probe") as held:
            assert held is True
            with pytest.raises(SystemExit) as refused:
                app.claim_folder_run(str(tmp_path), "bpm")

        assert refused.value.code == REFUSED_EXIT_CODE
        shown.assert_not_called()  # nobody is watching a driver-launched window
        app.root.destroy.assert_called_once_with()

    def test_the_command_defaults_to_the_windows_constant(self, tmp_path: Path) -> None:
        app = _folder_window(tmp_path)
        app.FOLDER_RUN_COMMAND = "tag-update"

        assert app.claim_folder_run(str(tmp_path)) is True

        assert describe_holder(tmp_path).startswith("tag-update, PID ")

    def test_a_withdrawn_claim_is_not_written_to_the_album(
        self, tmp_path: Path
    ) -> None:
        """The guard must not leave a file in the album it is protecting."""
        album = tmp_path / "album"
        album.mkdir()
        app = _folder_window(album)

        assert app.claim_folder_run(str(album), "bpm") is True

        assert list(album.iterdir()) == []

    def test_the_worker_releases_the_claim_when_it_returns(
        self, tmp_path: Path
    ) -> None:
        app = _folder_window(tmp_path)
        assert app.claim_folder_run(str(tmp_path), "bpm") is True

        app.work()

        assert app._folder_run_lock is None
        with single_instance(tmp_path) as freed:
            assert freed is True

    def test_the_worker_releases_the_claim_when_it_raises(self, tmp_path: Path) -> None:
        """A crashed run must not keep the album locked until the window closes."""
        app = _folder_window(tmp_path)
        app.fails = True
        assert app.claim_folder_run(str(tmp_path), "bpm") is True

        with pytest.raises(RuntimeError):
            app.work()

        assert app._folder_run_lock is None
        with single_instance(tmp_path) as freed:
            assert freed is True


class TestARealDriverLaunchClosesOnRefusal:
    """The refusal leaves the same status from a real Tk mainloop.

    ``_refuse_folder_run`` raises ``SystemExit`` from the ``after`` callback a
    driver launch auto-starts with, and Tk's callback wrapper is what decides
    whether that reaches the interpreter or is printed and swallowed.  Only a
    real launcher can prove the window the Master Driver waits on closes.
    """

    @pytest.mark.gui
    def test_a_held_album_closes_the_launched_window_with_the_refusal_status(
        self, tmp_path: Path
    ) -> None:
        """Tempo Analyzer, launched the way the driver launches it, exits 75."""
        launch = prepare_driver_launch(tmp_path, Path(__file__).resolve().parents[2])
        env = {**os.environ, "AUDIOSUITE_LOG_DIR": str(launch.log_dir), **launch.env}

        with single_instance(launch.album, command="probe"):
            completed = subprocess.run(
                [sys.executable, str(launch.launcher), *launch.argv],
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
            )

        assert completed.returncode == REFUSED_EXIT_CODE, (
            "a driver-launched window refused the held album but did not exit "
            f"with the refusal status (exit {completed.returncode}), so the "
            "batch would wait on it or count it as completed.\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
        # The status alone could be a crash; the window's own record says the
        # refusal path ran.  A refused run also did nothing to the album.
        recorded = "".join(
            log.read_text(encoding="utf-8") for log in launch.log_dir.glob("*.log")
        )
        assert "Another audiosuite run is already processing" in recorded, (
            "the window exited with the refusal status without recording it: "
            f"{recorded}"
        )
        assert sorted(entry.name for entry in launch.album.iterdir()) == ["track.mp3"]


#: Every GUI window whose run rewrites a source album's tags in place, with the
#: command it records in the folder run lock.  The name is the CLI command's
#: own, so a refusal reads the same whichever surface started the other run.
#: ``audio_refinery`` writes its pipeline's output folder, ``tag_editor`` edits
#: the files the user picked in its grid rather than a folder batch, and the
#: Master Driver starts the tools below - none of them rewrites a source album.
_TAG_WRITING_WINDOWS: tuple[tuple[str, str], ...] = (
    ("album_art_normalizer/app.py", "artnormalize"),
    ("album_art_sync/app.py", "album-art"),
    ("album_genre_tagger/app.py", "album-genre"),
    ("audio_fingerprinter/app.py", "fingerprint"),
    ("bpm_analyzer/app.py", "bpm"),
    ("genre_sync/app.py", "genre-sync"),
    ("key_detector/app.py", "key"),
    ("lyrics_manager/app.py", "lyrics"),
    ("metadata_scrubber/app.py", "scrub"),
    ("mood_analyzer/app.py", "mood-analyzer"),
    ("replaygain_analyzer/app.py", "replaygain"),
    ("tag_field_updater/ui/app.py", "tag-update"),
    ("tempo_analyzer/app.py", "tempo"),
)


class TestEveryTagWritingWindowClaimsItsFolder:
    """A window without the claim is the collision the guard exists for.

    The Master Driver launches these windows with the album on the command
    line, so a GUI run that skipped the lock could still serialise the whole
    tag block over a CLI run holding the folder.  These scans fail when a
    window loses either half of the pair, when it records a command name that
    is not the CLI's, and when a new tag-editing window arrives unlisted.
    """

    def test_every_window_claims_and_releases_the_folder(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        unguarded: list[str] = []
        for relative_path, command in _TAG_WRITING_WINDOWS:
            source = (repo_root / relative_path).read_text(encoding="utf-8")
            claims = "claim_folder_run(" in source or "FOLDER_RUN_COMMAND" in source
            if not claims or "@releases_folder_run" not in source:
                unguarded.append(relative_path)
                continue
            assert f'"{command}"' in source, (
                f"{relative_path} records a command other than {command!r}"
            )

        assert len(_TAG_WRITING_WINDOWS) == 13
        assert not unguarded, (
            f"GUI tag writers that do not claim their folder: {unguarded}"
        )

    def test_a_tag_editing_window_cannot_arrive_unlisted(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        listed = {relative_path for relative_path, _ in _TAG_WRITING_WINDOWS}
        # The window starts a tag_edit batch over a folder, so it is a tag
        # writer by construction; these three write elsewhere and are named
        # deliberately rather than discovered by the scan.
        exempt = {
            "audio_refinery/app.py",
            "master_driver/app.py",
            "tag_editor/ui/app.py",
        }
        candidates = [
            *sorted(repo_root.glob("*/app.py")),
            *sorted(repo_root.glob("*/ui/app.py")),
        ]
        missing: list[str] = []
        for app_file in candidates:
            source = app_file.read_text(encoding="utf-8")
            if "tag_edit" not in source:
                continue
            relative_path = app_file.relative_to(repo_root).as_posix()
            if relative_path in listed or relative_path in exempt:
                continue
            missing.append(relative_path)

        assert candidates, "no window module found - the scan would pass vacuously"
        assert not missing, f"tag-editing windows missing from the scan: {missing}"

    def test_the_shell_provides_the_claim_the_windows_use(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        shell = (repo_root / "audio_suite_shared" / "suite_app.py").read_text(
            encoding="utf-8"
        )
        assert "def claim_folder_run(" in shell
        assert "self.claim_folder_run(" in shell, (
            "the shell's own start does not claim the folder it tags"
        )
        assert "def releases_folder_run(" in shell


class TestSetupGuideLink:
    """A Setup tab opens the tool guide's Overview under its heading."""

    def test_the_link_sits_under_the_heading(self, parent: tk.Frame) -> None:
        heading = tk.Label(parent, text="Tempo Analyzer", bg="#ffffff")
        heading.pack(anchor="w")
        window = object.__new__(_Window)
        window.guide_name = "Tempo_Analyzer_User_Guide.docx"

        SuiteApp._setup_summary(window, parent)

        packed = parent.pack_slaves()
        links = [
            index
            for index, widget in enumerate(packed)
            if isinstance(widget, GuideLink)
        ]
        assert links, "the Overview Guide link was not shown on the Setup tab"
        link = packed[links[0]]
        assert isinstance(link, GuideLink)
        assert link.target_key == "tempo_analyzer.overview"
        assert str(link.cget("text")) == "Guide"
        assert links[0] == packed.index(heading) + 1, (
            "the Guide link must read directly below the heading"
        )

    def test_a_window_without_a_guide_adds_no_link(self, parent: tk.Frame) -> None:
        window = object.__new__(_Window)
        window.guide_name = ""
        before = len(parent.winfo_children())

        SuiteApp._setup_summary(window, parent)

        assert len(parent.winfo_children()) == before


class TestStopButton:
    """Stop asks the run to end after the file it is writing (phase 2)."""

    def test_request_stop_sets_the_signal_and_the_status(self) -> None:
        from audio_suite_shared import run_stop

        try:
            window = _window()
            window.overall_status = MagicMock()
            window.stop_button = MagicMock()

            SuiteApp.request_stop(window)

            assert run_stop.stop_requested() is True
            window.overall_status.set.assert_called_once_with(
                "Stopping after the current file..."
            )
            window.stop_button.config.assert_called_once_with(
                state="disabled", text="Stopping..."
            )
        finally:
            run_stop.clear_stop()

    def test_the_control_returns_for_the_next_run(self) -> None:
        window = _window()
        window.stop_button = MagicMock()

        SuiteApp._end_stop_controls(window)

        window.stop_button.config.assert_called_once_with(state="disabled", text="Stop")


class TestLiveWriteConfirmation:
    """Only a visible, interactive live run asks before it writes."""

    def _shell(
        self, mode: str = "Live Update", visible: bool = True, driver: bool = False
    ) -> _Window:
        app = object.__new__(_Window)
        app.root = MagicMock()
        app.run_mode = MagicMock()
        app.run_mode.get.return_value = mode
        app._launched_from_driver = driver
        app._window_is_viewable = MagicMock(return_value=visible)  # type: ignore[method-assign]
        return app

    def test_a_stand_in_root_never_asks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A mocked root cannot show a dialog, so the question is skipped."""
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)
        window = object.__new__(_Window)
        window.root = MagicMock()
        window.run_mode = MagicMock()
        window.run_mode.get.return_value = "Live Update"
        window._launched_from_driver = False

        assert SuiteApp._live_write_confirmed(window) is True
        asked.assert_not_called()

    def test_a_dry_run_never_asks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert self._shell(mode="Dry Run")._live_write_confirmed() is True
        asked.assert_not_called()

    def test_a_visible_live_run_asks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert self._shell()._live_write_confirmed() is True
        asked.assert_called_once()

    def test_a_driver_launch_never_asks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert self._shell(driver=True)._live_write_confirmed() is True
        asked.assert_not_called()

    def test_a_hidden_window_never_asks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert self._shell(visible=False)._live_write_confirmed() is True
        asked.assert_not_called()

    def test_a_refused_question_stops_the_run(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            suite_app.messagebox, "askyesno", MagicMock(return_value=False)
        )

        assert self._shell()._live_write_confirmed() is False

    # Changed in 3.4.0: a window with its own mode variable passes the flag.
    def test_an_explicit_live_flag_asks_in_a_dry_mode_window(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert self._shell(mode="Dry Run")._live_write_confirmed(is_live=True) is True
        asked.assert_called_once()

    def test_an_explicit_dry_flag_never_asks_in_a_live_mode_window(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked = MagicMock(return_value=True)
        monkeypatch.setattr(suite_app.messagebox, "askyesno", asked)

        assert (
            self._shell(mode="Live Update")._live_write_confirmed(is_live=False) is True
        )
        asked.assert_not_called()


class TestReportFolder:
    """Reports stay in the music folder until a folder is chosen."""

    def _path_for(self, path: str, monkeypatch: pytest.MonkeyPatch, folder: str) -> str:
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.load_value",
            lambda key, default=None: folder,
        )
        window = _window()

        return SuiteApp._report_path_for_run(window, path)

    def test_no_choice_keeps_the_music_folder(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        music = str(tmp_path / "music" / "bpm_dry_run_log.txt")

        assert self._path_for(music, monkeypatch, "") == music

    def test_a_chosen_folder_holds_the_same_file_name(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        reports = tmp_path / "reports"
        reports.mkdir()
        music = str(tmp_path / "music" / "bpm_dry_run_log.txt")

        assert self._path_for(music, monkeypatch, str(reports)) == str(
            reports / "bpm_dry_run_log.txt"
        )

    def test_a_folder_that_is_gone_keeps_the_music_folder(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        music = str(tmp_path / "music" / "bpm_dry_run_log.txt")

        assert self._path_for(music, monkeypatch, str(tmp_path / "gone")) == music


class TestCloseDuringRun:
    """Closing a window mid-run asks first (phase 2)."""

    def test_no_run_closes_at_once(self) -> None:
        window = _window()
        closer = MagicMock()
        window.root.audiosuite_close = closer

        SuiteApp._on_close_requested(window)

        closer.assert_called_once()

    def test_a_refused_question_leaves_the_run_alone(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import run_stop

        try:
            window = _window()
            thread = MagicMock()
            thread.is_alive.return_value = True
            window._run_thread = thread
            closer = MagicMock()
            window.root.audiosuite_close = closer
            monkeypatch.setattr(
                suite_app.messagebox, "askyesno", MagicMock(return_value=False)
            )

            SuiteApp._on_close_requested(window)

            closer.assert_not_called()
            assert run_stop.stop_requested() is False
        finally:
            run_stop.clear_stop()

    def test_a_confirmed_close_stops_the_run_and_waits(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import run_stop

        try:
            window = _window()
            thread = MagicMock()
            thread.is_alive.return_value = True
            window._run_thread = thread
            window.overall_status = MagicMock()
            window.stop_button = MagicMock()
            closer = MagicMock()
            window.root.audiosuite_close = closer
            monkeypatch.setattr(
                suite_app.messagebox, "askyesno", MagicMock(return_value=True)
            )

            SuiteApp._on_close_requested(window)

            assert window._close_when_idle is True
            assert run_stop.stop_requested() is True
            closer.assert_not_called()
        finally:
            run_stop.clear_stop()


class TestUndoThisRun:
    """Undo This Run appears only for a batch this run created."""

    def _batch(self, batch_id: str, tool: str = "bpm_analyzer") -> Any:
        from audio_suite_shared.batch_undo import BatchInfo

        return BatchInfo(
            batch_id=batch_id,
            tool_name=tool,
            operation_type="tag_edit",
            created_at="2026-12-10 10:00:00",
            record_count=3,
        )

    def test_a_new_batch_for_this_tool_enables_the_button(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window = _window()
        window.program_name = "bpm_analyzer"
        window.undo_button = MagicMock()
        window._undo_ids_before = {"old"}
        monkeypatch.setattr(
            suite_app, "list_recent_batches", lambda limit=50: [self._batch("new")]
        )

        SuiteApp._find_run_undo_batch(window)

        assert window._undo_batch_id == "new"
        window.undo_button.config.assert_called_once_with(state="normal")

    def test_an_earlier_batch_leaves_it_disabled(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window = _window()
        window.program_name = "bpm_analyzer"
        window.undo_button = MagicMock()
        window._undo_ids_before = {"old"}
        monkeypatch.setattr(
            suite_app, "list_recent_batches", lambda limit=50: [self._batch("old")]
        )

        SuiteApp._find_run_undo_batch(window)

        assert window._undo_batch_id is None
        window.undo_button.config.assert_called_once_with(state="disabled")


class TestUndoLastRun:
    """Undoing this run reports the revert outcome and keeps failures retryable."""

    def _window(self, batch_id: str = "batch-1") -> _Window:
        window = _window()
        window._undo_batch_id = batch_id
        window.undo_button = MagicMock()
        return window

    def test_a_revert_reports_reverted_and_skipped_files(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared.undo_records import RevertResult

        window = self._window()
        showinfo = MagicMock()
        showwarning = MagicMock()
        monkeypatch.setattr(suite_app.messagebox, "askyesno", lambda *a: True)
        monkeypatch.setattr(suite_app.messagebox, "showinfo", showinfo)
        monkeypatch.setattr(suite_app.messagebox, "showwarning", showwarning)
        monkeypatch.setattr(
            suite_app,
            "revert_batch_by_id",
            lambda batch: RevertResult(batch_id=batch, reverted=2, skipped=1),
        )

        SuiteApp._undo_last_run(window)

        showinfo.assert_called_once_with(
            "Undo Complete", "Restored 2 file(s). 1 skipped."
        )
        showwarning.assert_not_called()
        window.undo_button.config.assert_called_once_with(state=tk.DISABLED)
        assert window._undo_batch_id is None

    def test_failed_records_show_a_warning_and_keep_the_batch(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared.undo_records import RevertResult

        window = self._window()
        errors = ["[record 2] b.mp3: Permission denied"]
        showinfo = MagicMock()
        showwarning = MagicMock()
        monkeypatch.setattr(suite_app.messagebox, "askyesno", lambda *a: True)
        monkeypatch.setattr(suite_app.messagebox, "showinfo", showinfo)
        monkeypatch.setattr(suite_app.messagebox, "showwarning", showwarning)
        monkeypatch.setattr(
            suite_app,
            "revert_batch_by_id",
            lambda batch: RevertResult(
                batch_id=batch, reverted=1, failed=1, errors=errors
            ),
        )

        SuiteApp._undo_last_run(window)

        showinfo.assert_not_called()
        title, message = showwarning.call_args.args
        assert title == "Undo Incomplete"
        assert "Restored 1 file(s). 1 could not be restored." in message
        assert errors[0] in message
        window.undo_button.config.assert_not_called()
        assert window._undo_batch_id == "batch-1"
