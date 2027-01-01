# Changed in 3.5.1: the Setup-tab Guide link lock moves here from test_setup_tab.py.
"""Tests for the CUE Sheet Generator window (``cue_sheet.app``).

Changed in 2.6.0: new module (PLAN_2026-11-03_2.6.0_feature_wave_2.md F-E8).
Changed in 4.1.0: W4-11 locks the shared layout, saved store and run-only
launcher overrides.
"""

from __future__ import annotations

import queue
import sys
import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from cue_sheet.app import CueSheetApp
from cue_sheet.core.export import run_export
from cue_sheet.utils import cli_args
from tests.quick_help import guide_link_pairs, iter_widgets
from tests.tk_cleanup import destroy_tk_tree


def _silent_wav(path: Path) -> None:
    """Write a short silent WAV so the folder scan finds one track."""
    import wave

    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\x00\x00" * 800)


def _bare_app() -> CueSheetApp:
    """Return an app whose only real state is the worker queue."""
    app = object.__new__(CueSheetApp)
    app._events = queue.SimpleQueue()  # type: ignore[attr-defined]
    return app


class TestTheDriverHandshake:
    """The real window mirrors every run control the driver's argv carries.

    A batch step *is* this window: ``--start`` decides whether the run begins on
    its own and ``--end`` whether the window closes when it finishes.  A dropped
    flag does not fail loudly — the step waits for a user who is not there — so
    the mapping is locked here rather than left to the batch run.  W4-11 also
    locks that a silent launch keeps saved settings and every launcher option
    overrides them for one run only.
    """

    def test_the_batch_argv_makes_the_window_start_and_close(
        self, root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(CueSheetApp, "_start_export", MagicMock())
        parsed = cli_args.parse(
            [
                "CUE_Sheet_Generator.pyw",
                str(tmp_path),
                "--live",
                "--start",
                "--end",
                "--output",
                str(tmp_path / "run.cue"),
                "--album-title",
                "Run Album",
                "--album-artist",
                "Run Artist",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            app = CueSheetApp(top, parsed=parsed)
            top.update_idletasks()

            assert app.folder_path.get() == str(tmp_path)
            assert app.run_mode.get() == "Live Update"
            assert app.run_mode_given is True
            assert app.output_path.get() == str(tmp_path / "run.cue")
            assert app.album_title.get() == "Run Album"
            assert app.album_artist.get() == "Run Artist"
            assert app.auto_start_var.get() is True
            assert app.auto_end_var.get() is True
            assert app.clear_logs_var.get() is True
            assert app.parallel_var.get() is True
        finally:
            destroy_tk_tree(top)

    def test_a_silent_launch_keeps_saved_values_and_live_mode(
        self, root: tk.Tk
    ) -> None:
        from cue_sheet.utils import config as prefs

        prefs.save_sheet_file("D:/saved/album.cue")
        prefs.save_album_title("Saved Album")
        prefs.save_album_artist("Saved Artist")
        parsed = cli_args.parse(["Cue_Sheet_Generator.pyw"])
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            app = CueSheetApp(top, parsed=parsed)
            top.update_idletasks()

            assert app.output_path.get() == "D:/saved/album.cue"
            assert app.album_title.get() == "Saved Album"
            assert app.album_artist.get() == "Saved Artist"
            assert app.run_mode.get() == "Live Update"
            assert app.auto_start_var.get() is False
            assert app.auto_end_var.get() is False
        finally:
            destroy_tk_tree(top)

    def test_a_given_blank_clears_a_saved_value_for_this_run(self, root: tk.Tk) -> None:
        from cue_sheet.utils import config as prefs

        prefs.save_sheet_file("D:/saved/album.cue")
        prefs.save_album_title("Saved Album")
        prefs.save_album_artist("Saved Artist")
        parsed = cli_args.parse(
            [
                "Cue_Sheet_Generator.pyw",
                "--output",
                "",
                "--album-title",
                "",
                "--album-artist",
                "",
            ]
        )
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            app = CueSheetApp(top, parsed=parsed)
            top.update_idletasks()

            assert app.output_path.get() == ""
            assert app.album_title.get() == ""
            assert app.album_artist.get() == ""
        finally:
            destroy_tk_tree(top)
        assert prefs.load_sheet_file() == "D:/saved/album.cue"
        assert prefs.load_album_title() == "Saved Album"
        assert prefs.load_album_artist() == "Saved Artist"


class TestCompletionSeam:
    """The processor's payload, driven into the handler the window binds.

    The processor owns the payload and the handler mirrors it by hand, so this
    drives the real ``run_export`` into the bound ``_on_complete`` and asserts
    the sheet on disk plus the queued payload -- never the fields the writer
    just set.
    """

    def test_the_run_publishes_the_counters_and_the_written_sheet(
        self, tmp_path: Path
    ) -> None:
        _silent_wav(tmp_path / "01 - First.wav")
        _silent_wav(tmp_path / "02 - Second.wav")
        app = _bare_app()
        received: list[dict[str, Any]] = []

        def handler(**payload: Any) -> None:
            received.append(payload)
            CueSheetApp._on_complete(app, **payload)

        run_export(str(tmp_path), on_complete=handler)

        assert received, "run_export published no completion payload"

        kind, queued = app._events.get_nowait()  # type: ignore[attr-defined]
        assert kind == "complete"
        assert queued["total"] == 2
        assert queued["processed"] == 2
        assert queued["skipped"] == 0
        assert queued["errors"] == 0
        assert queued["tracks"] == 2
        assert queued["dry_run"] is False

        sheet = Path(queued["output"])
        assert sheet == tmp_path / "album.cue"
        text = sheet.read_text(encoding="utf-8")
        assert text.count("  TRACK ") == 2

        report = Path(queued["report_path"])
        assert report.name == "cue_sheet_sync_log.txt"
        assert "SUMMARY: tracks=2" in report.read_text(encoding="utf-8")

    def test_a_dry_run_publishes_without_writing_the_sheet(
        self, tmp_path: Path
    ) -> None:
        _silent_wav(tmp_path / "01 - Only.wav")
        app = _bare_app()

        run_export(
            str(tmp_path),
            dry_run=True,
            on_complete=lambda **payload: CueSheetApp._on_complete(app, **payload),
        )

        _kind, queued = app._events.get_nowait()  # type: ignore[attr-defined]
        assert queued["dry_run"] is True
        assert not Path(queued["output"]).exists(), "a dry run wrote the sheet"
        report = Path(queued["report_path"])
        assert report.name == "cue_sheet_dry_run_log.txt"
        assert "Mode: DRY RUN" in report.read_text(encoding="utf-8")


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


class TestGuideLinks:
    def test_sheet_explanation_is_a_guide_link(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["cue_sheet"])
        monkeypatch.setattr(
            "cue_sheet.app.suite_config.load_last_directory", lambda: ""
        )
        CueSheetApp(app_root)
        widgets = list(iter_widgets(app_root))
        assert ("cue_sheet.overview_content", "Guide: CUE sheet") in (
            guide_link_pairs(app_root)
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("One FILE block is written per track" in t for t in texts)
