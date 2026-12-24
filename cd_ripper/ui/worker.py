"""cd_ripper/ui/worker.py — CD Ripper panels' worker-to-Tk hand-off.

The drive, Discogs metadata and Rip panels start background work off the Tk
thread: a disc read, C2 and read-offset diagnostics, a Discogs search, a CUE
split and a ``RipSession``.  A raw worker thread must not call ``frame.after``
or touch a widget (AGENTS.md, GUI Callback Contract), so a worker only puts
messages on a ``queue.SimpleQueue`` and the Tk thread drains them through
``audio_suite_shared.event_pump.pump_events``.

``PanelWorker`` is the one wrapper around the queue, its daemon thread and the
pump for the CD Ripper panels.  Each panel supplies only its dispatch method.

Changed in 3.8.0: new module — the CD Ripper panels hand results to the window
through the shared event pump instead of calling ``frame.after`` from worker
threads (D53).
"""

from __future__ import annotations

import threading
import tkinter as tk
from collections.abc import Callable
from queue import SimpleQueue
from typing import Any

from audio_suite_shared.event_pump import pump_events


class PanelWorker:
    """Run one panel action off the Tk thread and render it through the pump.

    ``run`` starts a daemon thread for a callable that returns its result and
    posts ``("ok", value)``, or catches an exception into
    ``("error", message)``.  ``watch`` polls a thread the panel started
    elsewhere (a :class:`~cd_ripper.core.ripper.RipSession`) until its
    ``is_running`` predicate turns false.  In both shapes a start failure is
    posted as ``("error", message)`` rather than raised to the Tk caller, so
    the panel can restore its controls.  The worker only posts messages with
    :meth:`post`; the Tk thread drains them through
    ``event_pump.pump_events`` and calls the panel's dispatch method.
    """

    def __init__(self, widget: tk.Misc, dispatch: Callable[[Any], None]) -> None:
        self._widget = widget
        self._dispatch = dispatch
        self._events: SimpleQueue[Any] = SimpleQueue()
        self._thread: threading.Thread | None = None
        self._external_running: Callable[[], bool] | None = None
        self._poll_id = ""

    @property
    def is_running(self) -> bool:
        """Whether this worker's thread, or the watched thread, is active."""
        if self._external_running is not None:
            return self._external_running()
        return self._thread is not None and self._thread.is_alive()

    def post(self, item: Any) -> None:
        """Queue one message for the Tk-thread dispatch (worker-thread safe)."""
        self._events.put(item)

    def run(self, target: Callable[..., Any], *args: Any) -> None:
        """Run *target(*args)* on a daemon thread and post its outcome.

        A second start while the worker is still running is ignored, so a
        double click cannot put two results on one queue.
        """
        if self.is_running:
            return
        self._external_running = None
        self._events = SimpleQueue()

        def _worker() -> None:
            try:
                result = target(*args)
            except Exception as exc:  # noqa: BLE001 - posted to the panel
                self._events.put(("error", str(exc) or type(exc).__name__))
            else:
                self._events.put(("ok", result))

        self._thread = threading.Thread(target=_worker, daemon=True)
        try:
            self._thread.start()
        except Exception as exc:  # noqa: BLE001 - posted to the panel
            self._thread = None
            self._events.put(("error", str(exc) or type(exc).__name__))
        self._start_polling()

    def watch(
        self,
        start: Callable[[], None],
        is_running: Callable[[], bool],
    ) -> None:
        """Poll a thread that *start* launches, until *is_running* is false.

        A second start while the worker or watched thread is active is
        ignored.  The queue is replaced before *start* runs, so a message
        posted as the thread starts still lands in this run.  A raised *start*
        clears the predicate and posts ``("error", message)``.
        """
        if self.is_running:
            return
        self._thread = None
        self._external_running = is_running
        self._events = SimpleQueue()
        try:
            start()
        except Exception as exc:  # noqa: BLE001 - posted to the panel
            self._external_running = None
            self._events.put(("error", str(exc) or type(exc).__name__))
        self._start_polling()

    def _start_polling(self) -> None:
        """Start the pump unless a tick is already scheduled."""
        if self._poll_id:
            return
        self._poll()

    def _poll(self) -> None:
        """Drain the queue on the Tk thread through the shared event pump."""
        self._poll_id = ""
        self._poll_id = pump_events(
            self._widget,
            self._events,
            self._dispatch,
            is_running=lambda: self.is_running,
            next_tick=self._poll,
            is_active=self._widget_alive,
        )

    def _widget_alive(self) -> bool:
        """Whether the panel's widget still exists, so a closed tab stops."""
        try:
            return bool(self._widget.winfo_exists())
        except tk.TclError:  # pragma: no cover - destroyed mid-poll
            return False
