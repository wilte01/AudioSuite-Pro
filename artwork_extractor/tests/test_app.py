"""Tests for the Artwork Extractor window (``artwork_extractor.app``).

Changed in 2.6.0: new module — the Artwork Extractor's window.
Changed in 4.1.0: W4-10 drives the real window through the launcher record,
so the saved store and run-only overrides are tested on the actual widgets.
"""

from __future__ import annotations

import queue
import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from artwork_extractor.app import ArtworkExtractorApp
from artwork_extractor.core.extract import run_extraction
from artwork_extractor.utils import cli_args
from artwork_extractor.utils import config as prefs
from audio_suite_shared.tag_helper_art import embed_artwork
from tests.tk_cleanup import destroy_tk_tree


def _jpeg_bytes() -> bytes:
    """Build JPEG bytes carrying a real APP0 segment and SOF0 frame header."""
    app0 = (
        b"\xff\xe0"
        + (16).to_bytes(2, "big")
        + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    )
    sof = (
        b"\xff\xc0"
        + (17).to_bytes(2, "big")
        + b"\x08"
        + (800).to_bytes(2, "big")
        + (1080).to_bytes(2, "big")
        + b"\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    )
    return b"\xff\xd8" + app0 + sof


def _tagged_flac(path: Path) -> None:
    """Write a real FLAC carrying the test JPEG, or skip without an encoder."""
    import pytest
    from pydub import AudioSegment

    try:
        AudioSegment.silent(duration=500).export(str(path), format="flac")
    except Exception as exc:  # pragma: no cover - host without the encoder
        pytest.skip(f"this host cannot encode FLAC ({type(exc).__name__})")
    embed_artwork(str(path), _jpeg_bytes())


def _bare_app() -> ArtworkExtractorApp:
    """Return an app whose only real state is the worker queue."""
    app = object.__new__(ArtworkExtractorApp)
    app._events = queue.SimpleQueue()  # type: ignore[attr-defined]
    return app


def _new_window(parent: tk.Frame) -> tk.Toplevel:
    """Return an undisplayed Toplevel below the shared test root."""
    top = tk.Toplevel(parent)
    top.withdraw()
    return top


class TestTheDriverHandshake:
    """The real window mirrors every run control the driver's argv carries."""

    def test_the_batch_argv_makes_the_window_start_and_close(
        self,
        parent: tk.Frame,
        monkeypatch: Any,
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(ArtworkExtractorApp, "_start_extraction", MagicMock())
        parsed = cli_args.parse(
            [
                "Artwork_Extractor.pyw",
                str(tmp_path),
                "--live",
                "--start",
                "--end",
                "--name",
                "folder",
                "--force",
                "--recursive",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        top = _new_window(parent)
        try:
            app = ArtworkExtractorApp(top, parsed=parsed)
            top.update_idletasks()

            assert app.folder_path.get() == str(tmp_path)
            assert app.run_mode.get() == "Live Update"
            assert app.sidecar_name.get() == "folder"
            assert app.force_var.get() is True
            assert app.recursive_var.get() is True
            assert app.auto_start_var.get() is True
            assert app.auto_end_var.get() is True
            assert app.clear_logs_var.get() is True
            assert app.parallel_var.get() is True
        finally:
            destroy_tk_tree(top)

    def test_a_launch_without_the_flags_keeps_saved_values(
        self, parent: tk.Frame
    ) -> None:
        prefs.save_sidecar_name("saved")
        prefs.save_force(True)
        prefs.save_recursive(True)
        parsed = cli_args.parse(["Artwork_Extractor.pyw"])
        top = _new_window(parent)
        try:
            app = ArtworkExtractorApp(top, parsed=parsed)
            top.update_idletasks()

            assert app.folder_path.get() == ""
            assert app.run_mode.get() == "Live Update"
            assert app.sidecar_name.get() == "saved"
            assert app.force_var.get() is True
            assert app.recursive_var.get() is True
            assert app.auto_start_var.get() is False
            assert app.auto_end_var.get() is False
            assert app.clear_logs_var.get() is False
            assert app.parallel_var.get() is False
        finally:
            destroy_tk_tree(top)

    def test_an_invalid_sidecar_name_refuses_to_start(
        self, parent: tk.Frame, monkeypatch: Any, tmp_path: Path
    ) -> None:
        import artwork_extractor.app as module

        asked = MagicMock()
        monkeypatch.setattr(module.messagebox, "showwarning", asked)
        top = _new_window(parent)
        try:
            app = ArtworkExtractorApp(top)
            app.folder_path.set(str(tmp_path))
            app.sidecar_name.set("../escape")

            app._start_extraction()

            asked.assert_called_once()
            title, body = asked.call_args.args
            assert title == "Invalid Sidecar Name"
            assert "bare file name" in body
            assert "--name" not in body
            assert app._thread is None
        finally:
            destroy_tk_tree(top)


class TestCompletionSeam:
    """The processor's payload, driven into the handler the window binds.

    This drives the real ``run_extraction`` into the bound ``_on_complete`` and
    asserts the sidecar and the report on disk plus the queued payload — never
    the fields the writer just set.
    """

    def test_the_run_publishes_the_counters_and_the_written_sidecar(
        self, tmp_path: Path
    ) -> None:
        _tagged_flac(tmp_path / "a.flac")
        app = _bare_app()
        received: list[dict[str, Any]] = []

        def handler(**payload: Any) -> None:
            received.append(payload)
            ArtworkExtractorApp._on_complete(app, **payload)

        run_extraction(str(tmp_path), on_complete=handler)

        assert received, "run_extraction published no completion payload"

        kind, queued = app._events.get_nowait()  # type: ignore[attr-defined]
        assert kind == "complete"
        assert queued["total"] == 1
        assert queued["processed"] == 1
        assert queued["skipped"] == 0
        assert queued["errors"] == 0
        assert queued["extracted"] == 1
        assert queued["dry_run"] is False

        assert (tmp_path / "cover.jpg").read_bytes() == _jpeg_bytes()

        report = Path(queued["report_path"])
        assert report.name == "artwork_extractor_sync_log.txt"
        assert "SUMMARY: files=1 extracted=1" in report.read_text(encoding="utf-8")


# Changed in 3.4.0: closing during a run asks first and stops the run on Yes.
class TestClosingDuringARun:
    """The close button asks before a running extraction is interrupted."""

    def _app(self) -> ArtworkExtractorApp:
        app = object.__new__(ArtworkExtractorApp)
        app.root = MagicMock()
        app._thread = MagicMock()
        app._thread.is_alive.return_value = True
        app._poll_id = ""
        app._closing = False
        app._close_when_idle = False
        return app

    def test_no_keeps_the_window_and_the_run(self, monkeypatch: Any) -> None:
        import artwork_extractor.app as module

        app = self._app()
        asked = MagicMock(return_value=False)
        monkeypatch.setattr(module.messagebox, "askyesno", asked)
        stopped = MagicMock()
        monkeypatch.setattr(module, "request_stop", stopped)

        app._on_close()

        asked.assert_called_once()
        assert asked.call_args.args[0] == "Run In Progress"
        stopped.assert_not_called()
        assert app._close_when_idle is False
        app.root.destroy.assert_not_called()

    def test_yes_stops_the_run_and_closes_when_it_ends(self, monkeypatch: Any) -> None:
        import artwork_extractor.app as module

        app = self._app()
        monkeypatch.setattr(module.messagebox, "askyesno", MagicMock(return_value=True))
        stopped = MagicMock()
        monkeypatch.setattr(module, "request_stop", stopped)

        app._on_close()

        stopped.assert_called_once()
        assert app._close_when_idle is True
        app.root.destroy.assert_not_called()

    def test_closing_when_idle_does_not_ask(self, monkeypatch: Any) -> None:
        import artwork_extractor.app as module

        app = self._app()
        app._thread.is_alive.return_value = False
        asked = MagicMock(return_value=False)
        monkeypatch.setattr(module.messagebox, "askyesno", asked)

        app._on_close()

        asked.assert_not_called()
        app.root.destroy.assert_called_once()
        assert app._closing is True

    def test_a_closing_run_closes_when_it_finishes(self) -> None:
        app = self._app()
        app._close_when_idle = True
        app.start_btn = MagicMock()
        app.progress = MagicMock()
        app.summary_label = MagicMock()
        app.auto_end_var = MagicMock()
        app.auto_end_var.get.return_value = False
        app.folder_path = MagicMock()
        app.folder_path.get.return_value = ""
        app.render_completion = MagicMock()  # type: ignore[method-assign]

        app._finish({"total": 1, "processed": 1, "errors": 0})

        app.root.destroy.assert_called_once()
        assert app._closing is True
