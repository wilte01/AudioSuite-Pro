"""Tests for cd_ripper.ui.worker — the CD Ripper panels' Tk hand-off.

A worker thread only posts to the queue; the poller runs on the calling (Tk)
thread through ``event_pump.pump_events``.  The stub widget records which
thread asks for each scheduled tick, so a worker that touched the widget would
fail the test.

Changed in 3.8.0: new module — the panel worker queue and shared event-pump
drain (D53).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

import pytest

from audio_suite_shared.event_pump import DEFAULT_POLL_MS
from cd_ripper.ui.worker import PanelWorker


class _Widget:
    """Stub Tk widget: records scheduled ticks and their calling thread."""

    def __init__(self, *, exists: bool = True) -> None:
        self.exists = exists
        self.pending: list[Callable[[], None]] = []
        self.delays: list[int] = []
        self.callers: list[int] = []
        self._counter = 0

    def winfo_exists(self) -> bool:
        return self.exists

    def after(self, delay: int, callback: Callable[[], None]) -> str:
        self._counter += 1
        self.delays.append(delay)
        self.callers.append(threading.get_ident())
        self.pending.append(callback)
        return f"tick-{self._counter}"


def _drive_until(
    widget: _Widget,
    until: Callable[[], bool],
    *,
    timeout: float = 2.0,
) -> None:
    """Run scheduled ticks on this thread until *until* is true."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if widget.pending:
            widget.pending.pop(0)()
            time.sleep(0.005)
            continue
        if until():
            return
        time.sleep(0.01)
    raise AssertionError("worker hand-off did not settle")


def test_run_posts_the_result_and_polls_on_the_calling_thread() -> None:
    widget = _Widget()
    seen: list[Any] = []
    dispatch_threads: list[int] = []

    def dispatch(item: Any) -> None:
        dispatch_threads.append(threading.get_ident())
        seen.append(item)

    worker = PanelWorker(widget, dispatch)
    started = threading.Event()
    release = threading.Event()
    worker_threads: list[int] = []

    def target() -> str:
        worker_threads.append(threading.get_ident())
        started.set()
        release.wait(2.0)
        return "value"

    worker.run(target)
    assert started.wait(2.0)
    # The worker is still alive, so the pump must schedule a tick on the
    # calling thread; a broken hand-off that dispatched on the worker thread
    # would leave widget.callers empty or record the worker's thread id.
    assert widget.callers == [threading.get_ident()]
    assert widget.pending
    assert widget.delays == [DEFAULT_POLL_MS]

    release.set()
    _drive_until(widget, lambda: bool(seen))
    assert seen == [("ok", "value")]
    assert dispatch_threads == [threading.get_ident()]
    assert worker_threads and worker_threads[0] != threading.get_ident()
    assert worker._thread is not None
    worker._thread.join(timeout=2.0)
    while widget.pending:
        widget.pending.pop(0)()
    assert widget.pending == []
    assert worker.is_running is False
    assert worker._poll_id == ""
    assert set(widget.callers) == {threading.get_ident()}
    assert set(widget.delays) <= {DEFAULT_POLL_MS}


def test_run_posts_an_error_when_the_thread_cannot_start() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)

    with patch.object(
        threading.Thread,
        "start",
        side_effect=RuntimeError("can't start new thread"),
    ):
        worker.run(lambda: "value")

    assert seen == [("error", "can't start new thread")]
    assert worker.is_running is False
    assert worker._thread is None
    assert widget.pending == []


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (ValueError("bad drive"), "bad drive"),
        (ValueError(), "ValueError"),
    ],
)
def test_run_posts_an_exception_as_an_error_message(
    exc: Exception, expected: str
) -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)

    def boom() -> None:
        raise exc

    worker.run(boom)

    _drive_until(widget, lambda: bool(seen))
    assert seen == [("error", expected)]


def test_a_second_start_while_running_is_ignored() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)
    release = threading.Event()
    started = threading.Event()
    calls: list[int] = []

    def first() -> str:
        calls.append(1)
        started.set()
        release.wait(2.0)
        return "first"

    worker.run(first)
    assert started.wait(2.0)
    assert worker.is_running is True
    worker.run(lambda: "second")
    release.set()

    _drive_until(widget, lambda: bool(seen))
    assert calls == [1]
    assert seen == [("ok", "first")]


def test_a_second_watch_while_running_is_ignored() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)
    running = [True]
    starts: list[int] = []

    def first_start() -> None:
        starts.append(1)
        worker.post(("progress", 1))

    worker.watch(first_start, lambda: running[0])
    assert seen == [("progress", 1)]
    assert widget.pending

    worker.watch(lambda: starts.append(2), lambda: True)
    assert starts == [1]

    running[0] = False
    while widget.pending:
        widget.pending.pop(0)()
    assert worker.is_running is False


def test_watch_drains_messages_posted_before_the_pump_starts() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)

    worker.watch(lambda: worker.post(("done",)), lambda: False)

    assert seen == [("done",)]
    assert widget.pending == []


def test_watch_polls_until_the_external_thread_ends() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)
    release = threading.Event()
    started = threading.Event()

    def session() -> None:
        worker.post(("progress", 1))
        started.set()
        release.wait(2.0)
        worker.post(("done",))

    external = threading.Thread(target=session, daemon=True)
    worker.watch(external.start, lambda: external.is_alive())
    assert started.wait(2.0)
    release.set()

    _drive_until(widget, lambda: ("done",) in seen)
    external.join(timeout=2.0)
    while widget.pending:
        widget.pending.pop(0)()
    assert seen == [("progress", 1), ("done",)]
    assert set(widget.callers) == {threading.get_ident()}


def test_watch_posts_error_and_clears_the_predicate_when_start_fails() -> None:
    widget = _Widget()
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)

    def fail() -> None:
        raise RuntimeError("cannot start thread")

    worker.watch(fail, lambda: True)

    assert seen == [("error", "cannot start thread")]
    assert worker.is_running is False
    assert widget.pending == []


def test_a_destroyed_widget_stops_the_pump_and_leaves_the_queue() -> None:
    widget = _Widget(exists=False)
    seen: list[Any] = []
    worker = PanelWorker(widget, seen.append)
    worker.post(("late",))

    worker._poll()

    assert seen == []
    assert widget.pending == []
    assert not worker._events.empty()
