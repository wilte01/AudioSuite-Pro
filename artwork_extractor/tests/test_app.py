"""Tests for the Artwork Extractor window (``artwork_extractor.app``).

Changed in 2.6.0: new module — the Artwork Extractor's window.
"""

from __future__ import annotations

import queue
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from artwork_extractor.app import ArtworkExtractorApp
from artwork_extractor.core.extract import run_extraction
from artwork_extractor.utils import cli_args
from audio_suite_shared.tag_helper_art import embed_artwork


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


def _controls_app() -> ArtworkExtractorApp:
    """Return an app whose run-control variables are mocks, not Tk variables."""
    app = object.__new__(ArtworkExtractorApp)
    for name in (
        "folder_path",
        "sidecar_name",
        "force_var",
        "recursive_var",
        "run_mode",
        "auto_start_var",
        "auto_end_var",
        "clear_logs_var",
        "parallel_var",
    ):
        setattr(app, name, MagicMock())
    return app


class TestTheDriverHandshake:
    """The window mirrors every run control the driver's argv carries."""

    def test_the_batch_argv_makes_the_window_start_and_close(
        self, tmp_path: Path
    ) -> None:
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
        app = _controls_app()

        ArtworkExtractorApp._apply_cli_args(
            app,
            directory=parsed.folder_path,
            sidecar_name=parsed.sidecar_name,
            force=parsed.force,
            recursive=parsed.recursive,
            dry_run=not parsed.live_mode,
            auto_start=parsed.auto_start,
            auto_end=parsed.auto_end,
            clear_logs=parsed.clear_logs,
            parallel=parsed.parallel_run,
        )

        app.folder_path.set.assert_called_once_with(str(tmp_path))  # type: ignore[attr-defined]
        app.sidecar_name.set.assert_called_once_with("folder")  # type: ignore[attr-defined]
        app.force_var.set.assert_called_once_with(True)  # type: ignore[attr-defined]
        app.recursive_var.set.assert_called_once_with(True)  # type: ignore[attr-defined]
        app.auto_start_var.set.assert_called_once_with(True)  # type: ignore[attr-defined]
        app.auto_end_var.set.assert_called_once_with(True)  # type: ignore[attr-defined]

    def test_a_launch_without_the_flags_leaves_them_off(self) -> None:
        app = _controls_app()

        ArtworkExtractorApp._apply_cli_args(
            app,
            directory="",
            sidecar_name="",
            force=False,
            recursive=False,
            dry_run=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel=False,
        )

        assert not app.auto_start_var.set.called  # type: ignore[attr-defined]
        assert not app.auto_end_var.set.called  # type: ignore[attr-defined]
        assert not app.run_mode.set.called  # type: ignore[attr-defined]
        assert not app.force_var.set.called  # type: ignore[attr-defined]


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
