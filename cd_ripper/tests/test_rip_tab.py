"""Tests for cd_ripper.ui.rip_tab — result recording, re-rip and the worker hand-off.

The re-rip action is the D30 half of Item 2.2: it must re-run **only** the
flagged track numbers, and it must replace those tracks' rows rather than
appending duplicates, so the Results tab shows one row per track either way.

The frames are built off the shared hidden root (real widgets, no mainloop);
``RipSession`` is patched so no drive, ffmpeg or thread is involved.

Changed in 1.2.0: new suite for ``re_rip`` / ``_record_result``
(PLAN_feature_expansion.md D30).
Changed in 3.8.0: the session callbacks and CUE split worker post to the
shared event pump, so the tests drive the queue and dispatch instead of
frame.after (D53).
"""

from __future__ import annotations

import threading
import time
import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from cd_ripper.ui import rip_tab as rip_mod
from cd_ripper.ui.rip_tab import RipTab


def _tracks(*numbers: int) -> list[dict[str, Any]]:
    return [{"number": n, "title": f"Track {n:02d}"} for n in numbers]


def _session(**kwargs: Any) -> MagicMock:
    """A finished stand-in session: it never leaves a timer pending."""
    session = MagicMock()
    session.is_running = False
    session.start.side_effect = None
    return session


@pytest.fixture()
def tab(root: tk.Tk) -> Any:
    t = RipTab(
        root,
        {"tracks": _tracks(1, 2, 3), "fmt": "FLAC", "out_dir": "/out"},
        MagicMock(),
    )
    t.frame.pack(fill="both", expand=True)
    t.prepare()
    root.update_idletasks()
    try:
        yield t
    finally:
        t.frame.destroy()


class TestResultRecording:
    def test_first_result_is_appended(self, tab: RipTab) -> None:
        tab.state["rip_results"] = []
        tab._record_result(2, True, "/out/02.flac", "Rip-twice verified")
        assert tab.state["rip_results"] == [
            {
                "number": 2,
                "success": True,
                "path": "/out/02.flac",
                "error": "Rip-twice verified",
            }
        ]

    def test_second_result_for_a_track_replaces_the_first(self, tab: RipTab) -> None:
        tab.state["rip_results"] = []
        tab._record_result(2, False, "", "Read failed")
        tab._record_result(2, True, "/out/02.flac", "Accurate (confidence 9)")

        assert len(tab.state["rip_results"]) == 1
        assert tab.state["rip_results"][0]["success"] is True
        assert tab.state["rip_results"][0]["error"] == "Accurate (confidence 9)"

    def test_other_tracks_are_untouched(self, tab: RipTab) -> None:
        tab.state["rip_results"] = []
        tab._record_result(1, False, "", "Read failed")
        tab._record_result(2, True, "/out/02.flac", "Rip-twice verified")

        tab._record_result(1, True, "/out/01.flac", "Accurate (confidence 4)")

        by_number = {r["number"]: r for r in tab.state["rip_results"]}
        assert by_number[1]["success"] is True
        assert by_number[2]["success"] is True
        assert by_number[2]["error"] == "Rip-twice verified"


class TestReRip:
    def test_only_the_flagged_tracks_are_reripped(self, tab: RipTab) -> None:
        sessions: list[Any] = []

        def _fake_session(**kwargs: Any) -> MagicMock:
            session = _session()
            sessions.append(kwargs)
            return session

        with patch.object(rip_mod, "RipSession", side_effect=_fake_session):
            tab.re_rip([2])

        assert len(sessions) == 1
        assert [t["number"] for t in sessions[0]["tracks"]] == [2]

    def test_flagged_order_follows_the_disc_not_the_argument(self, tab: RipTab) -> None:
        sessions: list[Any] = []

        def _fake_session(**kwargs: Any) -> MagicMock:
            sessions.append(kwargs)
            return _session()

        with patch.object(rip_mod, "RipSession", side_effect=_fake_session):
            tab.re_rip([3, 1])

        assert [t["number"] for t in sessions[0]["tracks"]] == [1, 3]

    def test_unknown_numbers_start_nothing(self, tab: RipTab) -> None:
        with patch.object(rip_mod, "RipSession") as session:
            tab.re_rip([99])
        session.assert_not_called()

    def test_progress_totals_count_only_the_flaggged_tracks(self, tab: RipTab) -> None:
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab.re_rip([1, 3])
        assert tab._total == 2
        assert tab._completed == 0

    def test_existing_results_are_kept_while_reripping(self, tab: RipTab) -> None:
        tab.state["rip_results"] = [
            {"number": 1, "success": False, "path": "", "error": "Read failed"},
            {"number": 2, "success": True, "path": "/out/02.flac", "error": "OK"},
        ]
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab.re_rip([1])

        # Unlike a fresh rip, a re-rip must not clear the table: the rows that
        # are not being re-run have to keep their outcomes.
        assert [r["number"] for r in tab.state["rip_results"]] == [1, 2]

    def test_second_re_rip_is_ignored_while_running(self, tab: RipTab) -> None:
        with patch.object(rip_mod, "RipSession", return_value=_session()) as session:
            tab.re_rip([1])
            tab.re_rip([2])
        assert session.call_count == 1

    def test_second_start_while_running_is_ignored(self, tab: RipTab) -> None:
        with patch.object(rip_mod, "RipSession", return_value=_session()) as session:
            tab._start()
            tab._start()
        assert session.call_count == 1

    def test_prepare_while_running_keeps_the_live_session(self, tab: RipTab) -> None:
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab._start()
        assert str(tab._start_btn.cget("state")) == "disabled"

        tab.prepare()

        assert tab._running is True
        assert str(tab._start_btn.cget("state")) == "disabled"
        assert str(tab._cancel_btn.cget("state")) == "normal"
        assert str(tab._split_btn.cget("state")) == "disabled"
        assert tab._overall_lbl.cget("text") == "0 / 3 tracks (verification: twice)"
        assert set(tab._rows) == {1, 2, 3}

    def test_session_start_failure_restores_buttons_and_reports_error(
        self, tab: RipTab
    ) -> None:
        session = _session()
        session.start.side_effect = RuntimeError("can't start new thread")
        with (
            patch.object(rip_mod, "RipSession", return_value=session),
            patch.object(rip_mod, "messagebox") as mb,
        ):
            tab._start()

        assert tab._running is False
        assert str(tab._start_btn.cget("state")) == "normal"
        assert str(tab._cancel_btn.cget("state")) == "disabled"
        assert str(tab._split_btn.cget("state")) == "normal"
        assert tab._overall_lbl.cget("text") == "Could not start the rip session."
        mb.showerror.assert_called_once_with(
            "Rip Failed", "can't start new thread", parent=tab.frame
        )

    def test_session_completion_clears_the_running_guard(self, tab: RipTab) -> None:
        tab.state["rip_results"] = []
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab.re_rip([1])
        assert tab._running is True

        tab._on_session_done()
        tab._session_worker._poll()

        assert tab._running is False

    def test_a_flagged_row_is_marked_active(self, tab: RipTab) -> None:
        row = tab._rows[1]
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab.re_rip([1])
        assert row.status_lbl.cget("text") == "Ripping…"


class TestStartClearsResults:
    def test_fresh_start_clears_previous_results(self, tab: RipTab) -> None:
        tab.state["rip_results"] = [
            {"number": 1, "success": False, "path": "", "error": "Read failed"}
        ]
        with patch.object(rip_mod, "RipSession", return_value=_session()):
            tab._start()
        assert tab.state["rip_results"] == []
        assert tab._total == 3


class TestSessionWorkerHandOff:
    """Session callbacks queue on the worker; the pump renders on the Tk thread."""

    def test_progress_callback_queues_without_touching_widgets(
        self, tab: RipTab
    ) -> None:
        tab.frame.after = MagicMock()  # type: ignore[method-assign]
        tab._on_progress(2, 40, "Ripping")
        assert tab._session_worker._events.get_nowait() == (
            "progress",
            2,
            40,
            "Ripping",
        )
        tab.frame.after.assert_not_called()

    def test_track_done_callback_queues_without_touching_widgets(
        self, tab: RipTab
    ) -> None:
        tab.frame.after = MagicMock()  # type: ignore[method-assign]
        tab._on_track_done(2, True, "/out/02.flac", "Rip-twice verified")
        assert tab._session_worker._events.get_nowait() == (
            "track_done",
            2,
            True,
            "/out/02.flac",
            "Rip-twice verified",
        )
        tab.frame.after.assert_not_called()

    def test_session_done_callback_queues_without_touching_widgets(
        self, tab: RipTab
    ) -> None:
        tab.frame.after = MagicMock()  # type: ignore[method-assign]
        tab._on_session_done()
        assert tab._session_worker._events.get_nowait() == ("session_done",)
        tab.frame.after.assert_not_called()

    def test_dispatch_progress_updates_the_row(self, tab: RipTab) -> None:
        tab._dispatch_session_message(("progress", 1, 55, "Reading"))
        assert tab._rows[1].prog["value"] == 55
        assert tab._rows[1].status_lbl.cget("text") == "Reading"

    def test_dispatch_track_done_updates_row_progress_and_result(
        self, tab: RipTab
    ) -> None:
        tab.state["rip_results"] = []
        tab._total = 3
        tab._completed = 0

        tab._dispatch_session_message(
            ("track_done", 2, True, "/out/02.flac", "Rip-twice verified")
        )

        assert "Rip-twice verified" in tab._rows[2].status_lbl.cget("text")
        assert tab._rows[2].prog["value"] == 100
        assert tab._completed == 1
        assert tab._overall_prog["value"] == 33
        assert tab._overall_lbl.cget("text") == "1 / 3 tracks"
        assert tab.state["rip_results"] == [
            {
                "number": 2,
                "success": True,
                "path": "/out/02.flac",
                "error": "Rip-twice verified",
            }
        ]

    def test_dispatch_session_done_restores_buttons_and_calls_done_cb(
        self, tab: RipTab
    ) -> None:
        tab._running = True
        done_cb = tab.done_cb

        tab._dispatch_session_message(("session_done",))

        assert tab._running is False
        assert str(tab._start_btn.cget("state")) == "disabled"
        assert str(tab._cancel_btn.cget("state")) == "disabled"
        assert str(tab._split_btn.cget("state")) == "normal"
        assert tab._overall_lbl.cget("text") == "Complete!"
        done_cb.assert_called_once()

    def test_session_callbacks_render_through_the_shared_pump(
        self, tab: RipTab
    ) -> None:
        callbacks: dict[str, Any] = {}
        session = _session()

        def factory(**kwargs: Any) -> MagicMock:
            callbacks.update(
                progress=kwargs["progress_cb"],
                track_done=kwargs["track_done_cb"],
                session_done=kwargs["session_done_cb"],
            )
            return session

        def start() -> None:
            callbacks["progress"](1, 50, "Reading")
            callbacks["track_done"](1, True, "/out/01.flac", "OK")
            callbacks["session_done"]()

        session.start.side_effect = start
        tab.state["rip_results"] = []
        with patch.object(rip_mod, "RipSession", side_effect=factory):
            tab._start()

        assert tab._running is False
        assert tab._rows[1].status_lbl.cget("text") == "✓  OK"
        assert tab._rows[1].prog["value"] == 100
        assert tab.state["rip_results"] == [
            {"number": 1, "success": True, "path": "/out/01.flac", "error": "OK"}
        ]
        assert tab._overall_lbl.cget("text") == "Complete!"
        tab.done_cb.assert_called_once()

    def test_session_callbacks_render_through_the_real_tk_pump(
        self, tab: RipTab
    ) -> None:
        callbacks: dict[str, Any] = {}

        class FakeSession:
            def __init__(self, **kwargs: Any) -> None:
                callbacks.update(
                    progress=kwargs["progress_cb"],
                    track_done=kwargs["track_done_cb"],
                    session_done=kwargs["session_done_cb"],
                )
                self._thread: threading.Thread | None = None

            @property
            def is_running(self) -> bool:
                return self._thread is not None and self._thread.is_alive()

            def start(self) -> None:
                def run() -> None:
                    time.sleep(0.03)
                    callbacks["progress"](1, 40, "Reading")
                    time.sleep(0.03)
                    callbacks["track_done"](1, True, "/out/01.flac", "OK")
                    callbacks["session_done"]()

                self._thread = threading.Thread(target=run, daemon=True)
                self._thread.start()

            def cancel(self) -> None:
                pass

        tab.state["rip_results"] = []
        with patch.object(rip_mod, "RipSession", FakeSession):
            tab._start()
            deadline = time.monotonic() + 3.0
            while (
                not tab.done_cb.called or tab._session_worker._poll_id
            ) and time.monotonic() < deadline:
                tab.frame.update()
                time.sleep(0.01)

        assert tab.done_cb.called
        assert tab._running is False
        assert tab._rows[1].status_lbl.cget("text") == "✓  OK"
        assert tab._rows[1].prog["value"] == 100
        assert tab.state["rip_results"] == [
            {"number": 1, "success": True, "path": "/out/01.flac", "error": "OK"}
        ]
        assert tab._overall_lbl.cget("text") == "Complete!"


class TestSplitWorkerHandOff:
    """The CUE split runs off the Tk thread and posts progress and outcome."""

    def test_split_progress_callback_queues_without_touching_widgets(
        self, tab: RipTab
    ) -> None:
        tab.frame.after = MagicMock()  # type: ignore[method-assign]
        tab._on_split_progress("Splitting 1 of 2")
        assert tab._split_worker._events.get_nowait() == (
            "split_progress",
            "Splitting 1 of 2",
        )
        tab.frame.after.assert_not_called()

    def test_split_runs_in_the_worker_and_dispatch_reports_progress_and_done(
        self, tab: RipTab, tmp_path: Path
    ) -> None:
        out_dir = tmp_path / "split"
        out_dir.mkdir()
        written = [str(out_dir / "01 - One.flac")]
        seen: list[str] = []

        def fake_split(filename: str, _out_dir: str, *, progress_cb: Any = None):
            progress_cb("Splitting 1 of 2")
            seen.append(filename)
            return written

        tab.state["out_dir"] = str(out_dir)
        tab.frame.after = MagicMock()  # type: ignore[method-assign]
        with (
            patch.object(
                rip_mod.filedialog, "askopenfilename", return_value="album.cue"
            ),
            patch.object(rip_mod, "split_cue_file", side_effect=fake_split),
            patch.object(rip_mod, "messagebox") as mb,
        ):
            tab._split_cue()
            assert tab._split_worker._thread is not None
            tab._split_worker._thread.join(timeout=2.0)
            tab._split_worker._poll()

        assert seen == ["album.cue"]
        assert tab._overall_lbl.cget("text") == "Split complete — 1 tracks"
        assert str(tab._split_btn.cget("state")) == "normal"
        mb.showinfo.assert_called_once()

    def test_split_failure_is_reported_on_the_tk_thread(
        self, tab: RipTab, tmp_path: Path
    ) -> None:
        out_dir = tmp_path / "split"
        out_dir.mkdir()
        tab.state["out_dir"] = str(out_dir)
        tab.frame.after = MagicMock()  # type: ignore[method-assign]

        def failing_split(*_args: Any, **_kwargs: Any) -> list[str]:
            raise ValueError("bad CUE sheet")

        with (
            patch.object(
                rip_mod.filedialog, "askopenfilename", return_value="album.cue"
            ),
            patch.object(rip_mod, "split_cue_file", side_effect=failing_split),
            patch.object(rip_mod, "messagebox") as mb,
        ):
            tab._split_cue()
            assert tab._split_worker._thread is not None
            tab._split_worker._thread.join(timeout=2.0)
            tab._split_worker._poll()

        assert str(tab._split_btn.cget("state")) == "normal"
        assert tab._overall_lbl.cget("text") == ""
        mb.showerror.assert_called_once_with(
            "Split Failed", "bad CUE sheet", parent=tab.frame
        )

    def test_split_renders_through_the_real_tk_pump(
        self, tab: RipTab, tmp_path: Path
    ) -> None:
        out_dir = tmp_path / "split"
        out_dir.mkdir()
        written = [str(out_dir / "01 - One.flac")]

        def slow_split(filename: str, _out_dir: str, *, progress_cb: Any = None):
            assert filename == "album.cue"
            time.sleep(0.03)
            progress_cb("Splitting 1 of 2")
            time.sleep(0.03)
            return written

        tab.state["out_dir"] = str(out_dir)
        with (
            patch.object(
                rip_mod.filedialog, "askopenfilename", return_value="album.cue"
            ),
            patch.object(rip_mod, "split_cue_file", side_effect=slow_split),
            patch.object(rip_mod, "messagebox") as mb,
        ):
            tab._split_cue()
            deadline = time.monotonic() + 3.0
            while (
                not mb.showinfo.called or tab._split_worker._poll_id
            ) and time.monotonic() < deadline:
                tab.frame.update()
                time.sleep(0.01)

        assert mb.showinfo.called
        assert str(tab._split_btn.cget("state")) == "normal"
        assert tab._overall_lbl.cget("text") == "Split complete — 1 tracks"
