"""
tests/test_app.py - unit tests for LibraryStatsApp (GUI dashboard).

Stage 3 item D2 (audit A4): ``library_stats/app.py`` is the largest GUI gap
(342 statements at 12%). The tests drive the scan / export / completeness
flows through the app object against the **real core engine**: the walk +
aggregation of ``file_processor.scan_directory``, the completeness analysis
and its CSV/JSON writers, and the ``LibraryCache`` SQLite backend (always)
run for real; only the per-file tag readers are mocked, matching the
established ``test_file_processor.py`` convention. The constructor runs on a
withdrawn ``Toplevel`` off the shared hidden Tk root - no real ``tk.Tk()``.

Chart rendering is exercised for real since Sprint 3 (PLAN_feature_expansion.md
D37): matplotlib is a declared dependency now, so ``TestChartRendering`` builds
the four-panel figure through the real ``_update_charts`` and asserts what the
axes actually contain, rather than trusting that a canvas object exists. A
separate test asserts ``HAVE_MPL`` is True so a half-installed interpreter fails
loudly instead of silently taking the fallback branch.

Changed in 1.3.0: adds the real chart-rendering locks and makes the cache-scan
test build its scan on the main thread (a real worker thread calling
``root.after`` is a race, not a scenario the suite controls).
Changed in 2.2.0: the export failure stub takes ``export_csv``'s new
keyword-only ``camelot`` argument, because the GUI now passes the Camelot
checkbox through (functional backlog F-05/F-06).

Changed in 1.4.0: the scan and export fixtures patch the tag-handler factory,
so the real single-pass ``_read_file_tags`` read stays in the loop, and a
load-count test locks the one-load-per-file contract (PLAN D55).

Changed in 2.4.3: the window runs on the shared shell (WP-8 order #3), so the
scan tests drive ``_scan_thread`` + ``_poll_events`` (the worker posts its
result; it never calls ``root.after``), the tab list is the shell's three plus
the dashboard's four, and a finished scan is asserted to leave the run report
View Log opens on disk.

Changed in 3.3.0: the Setup tab's two optional export paths and their Browse
button are locked, including the argv prefill a Master Driver launch uses.

Changed in 3.4.0: the batch CSV honours the Camelot tick, so a driver scan and
a hand export write the same columns.

Changed in 3.5.1: Phase 4 locks the read-only Setup Guide link.
Changed in 3.7.0: locks the Camelot column checkbox in the Export group above
the Export button (D43).

Changed in 4.1.0: W4-9 locks the canonical labels, the shared saved store,
run-only launcher overrides and user-edit saving on the Setup tab, and the
follow-up locks the strip's Dry Run/Live Update Mode above a Scan Mode row of
its own, the Dry Run export skip and the unclipped caption column.
"""

from __future__ import annotations

import csv
import json
import tkinter
from collections.abc import Generator
from pathlib import Path
from tkinter import ttk
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

import library_stats.app as app_module
from audio_suite_shared.ui_common import GuideLink
from library_stats.core.artwork_gaps import (
    STATUS_EXTRACTED,
    AlbumArtworkGap,
    AlbumCoverResult,
    CoverRun,
    missing_artwork_albums,
)
from library_stats.core.completeness import (
    TAG_FIELDS,
    CompletenessReport,
    analyse_completeness,
)
from library_stats.core.file_processor import StatsReport, _FileTags, scan_directory
from library_stats.library_cache import LibraryCache
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture()
def app_root(root: tkinter.Tk) -> Generator[tkinter.Toplevel, None, None]:
    """A fresh withdrawn ``Toplevel`` off the shared hidden Tk root."""
    top = tkinter.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture()
def fake_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """Neutralise the suite-config directory memory during the test."""
    monkeypatch.setattr(app_module.suite_config, "load_last_directory", lambda: "")
    monkeypatch.setattr(app_module.suite_config, "save_last_directory", MagicMock())


@pytest.fixture()
def isolated_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Generator[LibraryCache, None, None]:
    """Bind the app's default-path cache constructor to a scratch database.

    The database is closed on teardown: the app keeps using the injected
    instance, so nothing else would ever close its SQLite handle.
    """
    cache = LibraryCache(str(tmp_path / "library_cache.db"))

    def _factory(cache_path: str | Path | None = None) -> LibraryCache:
        assert cache_path is None, "the app must use the default-path constructor"
        return cache

    monkeypatch.setattr(app_module, "LibraryCache", _factory)
    try:
        yield cache
    finally:
        cache.close()


def _make_app(
    app_root: tkinter.Toplevel, isolated_cache: LibraryCache
) -> app_module.LibraryStatsApp:
    return app_module.LibraryStatsApp(app_root)


@pytest.fixture()
def app(
    app_root: tkinter.Toplevel, fake_config: None, isolated_cache: LibraryCache
) -> app_module.LibraryStatsApp:
    """The real app on an isolated root, config and cache."""
    return _make_app(app_root, isolated_cache)


@pytest.fixture()
def library(tmp_path: Path) -> Path:
    """A two-file ``.mp3`` library (walked by the real engine)."""
    (tmp_path / "a.mp3").write_bytes(b"\x00" * 8)
    (tmp_path / "b.mp3").write_bytes(b"\x00" * 8)
    return tmp_path


_A_TAGS = _FileTags(
    artist_album=("Alice", "Sunnydays"),
    album_artist="Alice",
    bpm=128,
    key="Cm",
    genre="House",
    mood="Uplifting",
    tempo_marking="Andante",
    year=2008,
)

_EMPTY_TAGS = _FileTags(
    artist_album=None,
    album_artist=None,
    bpm=None,
    key=None,
    genre=None,
    mood=None,
    tempo_marking=None,
    year=None,
)


def _handler_for(tags: _FileTags) -> MagicMock:
    """A tag handler reporting *tags*, shaped like a real loaded handler."""
    handler = MagicMock()
    handler.read_artist_album.return_value = tags.artist_album
    handler.read_album_artist.return_value = tags.album_artist
    handler.read_bpm.return_value = tags.bpm
    handler.read_key.return_value = tags.key
    handler.read_genre.return_value = tags.genre
    handler.read_mood.return_value = tags.mood
    handler.read_tempo_marking.return_value = tags.tempo_marking
    raw: dict[str, str] = {}
    if tags.year is not None:
        raw["TDRC"] = str(tags.year)
    handler.get_raw_tags.return_value = raw
    return handler


@pytest.fixture()
def scan_reads(monkeypatch: pytest.MonkeyPatch, library: Path) -> MagicMock:
    """Patch the tag-handler factory: one tagged file, one untagged.

    Stubbing the factory rather than ``_read_file_tags`` keeps the real
    single-pass reader in the loop, so the scan still exercises the shape the
    production path uses (PLAN D55). The returned factory records the loads.
    """
    handlers = {
        str(library / "a.mp3"): _handler_for(_A_TAGS),
        str(library / "b.mp3"): _handler_for(_EMPTY_TAGS),
    }

    factory = MagicMock(side_effect=lambda path: handlers[str(Path(path))])
    monkeypatch.setattr(
        "library_stats.core.file_processor.TagHandlerFactory.get_handler", factory
    )
    return factory


@pytest.fixture()
def export_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    """Canned tag values so real ``export_csv`` writes every row.

    ``export_csv`` loads one handler per file; on garbage test bytes its
    readers would raise and the row would be skipped, so this fixture returns
    a handler whose readers all report "no tag".
    """
    handler = MagicMock()
    raw = MagicMock()
    raw.get.return_value = None
    handler.get_raw_tags.return_value = raw
    for reader in (
        "read_artist_album",
        "read_album_artist",
        "read_bpm",
        "read_key",
        "read_genre",
        "read_mood",
        "read_tempo_marking",
    ):
        getattr(handler, reader).return_value = None
    monkeypatch.setattr(
        "library_stats.core.file_processor.TagHandlerFactory.get_handler",
        lambda path: handler,
    )


@pytest.fixture()
def engine_report(
    library: Path, scan_reads: None, isolated_cache: LibraryCache
) -> StatsReport:
    """A real ``StatsReport`` from the real engine, cache isolated off."""
    return scan_directory(str(library), use_cache=False)


@pytest.fixture()
def stubbed_dialogs(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[MagicMock, MagicMock], None, None]:
    """Replace the app module's messagebox and filedialog bindings."""
    messagebox = MagicMock()
    filedialog = MagicMock()
    monkeypatch.setattr(app_module, "messagebox", messagebox)
    monkeypatch.setattr(app_module, "filedialog", filedialog)
    return messagebox, filedialog


def assert_bound(callback: Any, name: str, app: app_module.LibraryStatsApp) -> None:
    """Assert *callback* is the bound ``*name*`` method of *app*.

    Bound methods are fresh objects per attribute access, so they must be
    compared via ``__self__`` / ``__name__``, never by identity.
    """
    assert getattr(callback, "__self__", None) is app
    assert callback.__name__ == name


def _patch_after(
    app: app_module.LibraryStatsApp, monkeypatch: pytest.MonkeyPatch
) -> MagicMock:
    """Capture what the worker schedules onto the main thread."""
    after = MagicMock()
    monkeypatch.setattr(app.root, "after", after)
    return after


class TestInitialState:
    def test_summary_tabs_and_buttons(self, app: app_module.LibraryStatsApp) -> None:
        assert app.folder_path.get() == ""
        assert app._report is None
        assert app._completeness_report is None
        assert app._scanning is False
        assert app._use_cache.get() is True
        assert str(app.root.title()) == "Library Statistics Dashboard"
        labels = [
            app._notebook.tab(i, "text") for i in range(len(app._notebook.tabs()))
        ]
        assert labels == list(app_module.LibraryStatsApp.tab_labels)
        assert labels[3:] == [
            " 4. Summary ",
            " 5. Charts ",
            " 6. Missing Data ",
            " 7. Completeness ",
            # Changed in 2.6.0: the Artwork Gaps view is the eighth tab.
            " 8. Artwork Gaps ",
        ]
        # Stat cards render the placeholder until the first scan.
        assert app._summary_labels["total_files"].cget("text") == "\u2014"
        assert str(app._export_btn.cget("state")) == "disabled"
        assert str(app._comp_csv_btn.cget("state")) == "disabled"
        assert str(app._comp_json_btn.cget("state")) == "disabled"
        # The Processing tab's status line is the status the tool writes to.
        assert app._status_var is app.overall_status

    def test_preset_folder_schedules_auto_scan(
        self,
        app_root: tkinter.Toplevel,
        isolated_cache: LibraryCache,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            app_module.suite_config, "load_last_directory", lambda: str(tmp_path)
        )
        after = MagicMock()
        monkeypatch.setattr(app_root, "after", after)
        app = _make_app(app_root, isolated_cache)
        assert app.folder_path.get() == str(tmp_path)
        call = after.call_args
        assert call is not None
        assert call.args[0] == 500
        assert_bound(call.args[1], "_start_scan", app)


class TestBrowse:
    def test_browse_sets_and_saves(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, filedialog = stubbed_dialogs
        filedialog.askdirectory.return_value = str(Path("D:/Music"))

        app._browse()

        assert app.folder_path.get() == str(Path("D:/Music"))
        app_module.suite_config.save_last_directory.assert_called_once_with(
            str(Path("D:/Music"))
        )
        messagebox.showwarning.assert_not_called()

    def test_cancelled_browse_keeps_path(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.askdirectory.return_value = ""

        app._browse()

        assert app.folder_path.get() == ""


class TestScanValidation:
    def test_invalid_folder_warns_before_scanning(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app.folder_path.set(str(Path("D:/nonexistent_lib")))

        app._start_scan()

        messagebox.showwarning.assert_called_once()
        assert app._scanning is False

    def test_refresh_invalid_folder_warns(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs

        app._start_refresh()

        messagebox.showwarning.assert_called_once()


class TestScanFlow:
    """Real engine (walk + aggregation + SQLite cache), mocked tag reads."""

    def test_scan_loads_one_handler_per_file(
        self, library: Path, scan_reads: MagicMock
    ) -> None:
        """D55: a two-file scan parses each file once, not eight times."""
        report = scan_directory(str(library), use_cache=False)

        assert report.total_files == 2
        assert scan_reads.call_count == 2
        loaded = sorted(Path(call.args[0]).name for call in scan_reads.call_args_list)
        assert loaded == ["a.mp3", "b.mp3"]

    def test_full_scan_flow_renders_dashboard(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fake_threading = MagicMock()
        monkeypatch.setattr(app_module, "threading", fake_threading)
        app.folder_path.set(str(library))
        app.scan_mode.set(app_module.DIRECT_SCAN)

        app._start_scan(refresh=False)

        assert app._scanning is True
        assert str(app._scan_btn.cget("state")) == "disabled"
        assert app._status_var.get().startswith("Scanning...")
        assert app._use_cache.get() is False, "Direct Scan must skip the cache"
        thread = fake_threading.Thread
        assert_bound(thread.call_args.kwargs["target"], "_scan_thread", app)
        thread.return_value.start.assert_called_once()

        # The worker posts its result; only the poller touches a widget.
        app._scan_thread(str(library), refresh=False)
        assert app._report is None, "the worker must not write the dashboard"
        app._poll_events()

        report = app._report
        assert report is not None and report.total_files == 2
        assert app._scanning is False
        assert str(app._export_btn.cget("state")) == "normal"
        # A finished scan leaves the report View Log opens, beside the library.
        written = (library / app_module.REPORT_NAME).read_text(encoding="utf-8")
        assert written.startswith("LIBRARY STATISTICS REPORT\n")
        assert "Mode: LIVE UPDATE\n" in written
        assert "Scan Mode: Direct Scan\n" in written
        assert "SUMMARY:" in written
        assert "Total files: 2\n" in written
        assert app._summary_labels["total_files"].cget("text") == "2"
        assert ".mp3" in app._fmt_text.get("1.0", "end")
        assert "Minor" in app._km_text.get("1.0", "end")  # "Cm" classified
        assert "Alice" in app._art_text.get("1.0", "end")
        assert "Missing BPM" in app._missing_text.get("1.0", "end")
        assert app._status_var.get().startswith("Scanned 2 files")
        # The real completeness analysis ran over the same library.
        completeness = app._completeness_report
        assert completeness is not None and completeness.total_files == 2
        assert app._comp_overall_var.get().startswith("Overall")

    def test_scan_records_one_trend_snapshot(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
        isolated_cache: LibraryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The dashboard writes one trend point per distinct scan (D41)."""
        monkeypatch.setattr(app_module, "threading", MagicMock())
        app.folder_path.set(str(library))

        app._scan_thread(str(library), refresh=False)
        app._poll_events()

        history = isolated_cache.completeness_history(str(library))
        assert len(history) == 1
        assert history[0]["total_files"] == 2

        # Re-scanning unchanged content must not pad the trend series.
        app._scan_thread(str(library), refresh=False)
        app._poll_events()
        assert len(isolated_cache.completeness_history(str(library))) == 1

    def test_uses_cache_when_enabled(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
        isolated_cache: LibraryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # The worker thread is not what this test is about, and a real thread
        # racing the Tk interpreter is not a scenario the suite controls; the
        # scan itself runs below, on this thread, and the poller applies it.
        monkeypatch.setattr(app_module, "threading", MagicMock())
        app.folder_path.set(str(library))

        app._start_scan(refresh=False)
        app._scan_thread(str(library), refresh=False)
        app._poll_events()

        cached_rows = app._cache.row_count(str(library))
        assert cached_rows == 2, "the real cache backend must store both files"
        assert f"{cached_rows} cached" in app._status_var.get()

    def test_refresh_ignores_cache(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
        isolated_cache: LibraryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fake_threading = MagicMock()
        monkeypatch.setattr(app_module, "threading", fake_threading)
        app.folder_path.set(str(library))

        # Seed the cache with a normal scan, then force a full refresh.
        app._start_scan(refresh=False)
        app._scan_thread(str(library), refresh=False)
        app._poll_events()
        cached_rows = app._cache.row_count(str(library))
        assert cached_rows == 2
        assert app._status_var.get().startswith("Scanned 2 files")

        app._start_refresh()

        # Refresh is the Full Scan mode: one decision, carried by the strip.
        assert app.scan_mode.get() == app_module.FULL_SCAN
        assert app._refresh_cache.get() is True
        assert app._status_var.get() == "Scanning... (full scan)"
        thread_args = fake_threading.Thread.call_args.kwargs["args"]
        assert thread_args == (str(library), True), thread_args

        app._scan_thread(str(library), refresh=True)
        app._poll_events()
        assert app._status_var.get().startswith("Scanned 2 files")

    def test_scan_error_resets_ui(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, _ = stubbed_dialogs
        show_error = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", show_error)
        _patch_after(app, monkeypatch)
        fake_threading = MagicMock()
        # The worker has already finished: the poller must not re-arm, so the
        # single queue drain below is the only thing that can report the error.
        fake_threading.Thread.return_value.is_alive.return_value = False
        monkeypatch.setattr(app_module, "threading", fake_threading)
        app.folder_path.set(str(library))

        from audio_suite_shared.exceptions import AudioSuiteError

        def _raise(*_a: Any, **_k: Any) -> Any:
            raise AudioSuiteError("scan exploded")

        monkeypatch.setattr(app_module, "scan_directory", _raise)

        app._start_scan(refresh=False)
        app._scan_thread(str(library), refresh=False)
        assert app._scanning is True, "the worker posts; the poller applies"

        # The Tk thread drains the queue and resets the window.
        app._poll_events()

        assert app._scanning is False
        assert str(app._scan_btn.cget("state")) == "normal"
        assert app._status_var.get().startswith("Scan failed")
        show_error.assert_called_once()
        messagebox.showwarning.assert_not_called()


class TestExport:
    """CSV header + rows and JSON shape, written to real files (read back)."""

    def test_no_report_export_warns(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, filedialog = stubbed_dialogs
        app._report = None

        app._export()

        messagebox.showwarning.assert_called_once()
        filedialog.asksaveasfilename.assert_not_called()

    def test_empty_report_export_warns(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app._report = StatsReport()  # total_files == 0

        app._export()

        messagebox.showwarning.assert_called_once()

    def test_csv_export_writes_header_and_rows(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        out = tmp_path / "export.csv"
        filedialog.asksaveasfilename.return_value = str(out)

        app._export()

        assert out.exists(), "the export button must write a real CSV file"
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        # Changed in 2.6.0: the artwork block is appended after every earlier
        # column (F-E10), so this header is the legacy one plus four columns.
        assert rows[0] == [
            "path",
            "format",
            "bpm",
            "key",
            "genre",
            "mood",
            "tempo_marking",
            "album_artist",
            "artist_album",
            "year",
            "has_art",
            "art_bytes",
            "art_width",
            "art_height",
        ]
        assert len(rows) == 3, "header + one row per walked audio file"
        paths = {row[0] for row in rows[1:]}
        assert paths == {
            str(Path(str(engine_report.scan_path), "a.mp3")),
            str(Path(str(engine_report.scan_path), "b.mp3")),
        }
        assert app._status_var.get() == "Exported to export.csv"

    def test_json_export_shape(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        tmp_path: Path,
    ) -> None:
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        out = tmp_path / "export.json"
        filedialog.asksaveasfilename.return_value = str(out)

        app._export()

        assert out.exists()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["total_files"] == engine_report.total_files
        assert data["duration_str"] == engine_report.to_dict()["duration_str"]
        assert "format_breakdown" in data
        assert app._status_var.get() == "Exported to export.json"

    def test_export_failure_is_surfaced(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, filedialog = stubbed_dialogs
        show_error = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", show_error)

        def _export_error(
            report: StatsReport, path: str, *, camelot: bool = False
        ) -> None:
            # Mirrors export_csv's keyword-only form: the GUI now passes the
            # Camelot checkbox through, so a stub without it cannot stand in.
            raise OSError("cannot find scan path")

        monkeypatch.setattr(app_module, "export_csv", _export_error)

        engine_report.scan_path = str(Path("D:/definitely_gone"))
        app._report = engine_report
        out = tmp_path / "export.csv"
        filedialog.asksaveasfilename.return_value = str(out)

        app._export()

        assert not out.exists()
        messagebox.showwarning.assert_not_called()  # valid report, write attempted
        show_error.assert_called_once()

    def test_playlist_export_dispatches_on_the_extension(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """A ``.m3u`` target writes a playlist, not a CSV with a new name.

        The dialog's filetypes are only a hint: the user can type any name, so
        the extension is what selects the writer.  Without this, choosing
        "M3U playlist" and then editing the name would silently produce CSV.
        """
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        out = tmp_path / "list.m3u"
        filedialog.asksaveasfilename.return_value = str(out)

        app._export()

        page = out.read_text(encoding="utf-8")
        assert page.startswith("#EXTM3U"), page[:80]
        assert page.count("\n") >= 2, "header plus one line per scanned file"
        assert "a.mp3" in page and "b.mp3" in page
        assert app._status_var.get() == "Exported to list.m3u"

    def test_html_export_takes_the_camelot_checkbox(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """The Camelot column follows the checkbox, in both directions."""
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        plain = tmp_path / "plain.html"
        wheel = tmp_path / "wheel.html"
        filedialog.asksaveasfilename.side_effect = [str(plain), str(wheel)]

        app._export()
        app._camelot_var.set(True)
        app._export()

        assert "<th>camelot</th>" not in plain.read_text(encoding="utf-8")
        assert "<th>camelot</th>" in wheel.read_text(encoding="utf-8")

    def test_cancelled_export_writes_nothing(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        tmp_path: Path,
    ) -> None:
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        out = tmp_path / "export.csv"
        filedialog.asksaveasfilename.return_value = ""  # user cancelled

        app._export()

        assert not out.exists()


class TestCompletenessExports:
    def test_no_data_warns(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs

        app._export_completeness_csv()
        app._export_completeness_json()

        assert messagebox.showwarning.call_count == 2

    def test_csv_and_json_export_real_files(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        library: Path,
        scan_reads: None,
        tmp_path: Path,
    ) -> None:
        filedialog = stubbed_dialogs[1]
        completeness = analyse_completeness(str(library))
        app._completeness_report = completeness
        assert completeness.total_files == 2
        csv_out = tmp_path / "comp.csv"
        json_out = tmp_path / "comp.json"
        filedialog.asksaveasfilename.side_effect = [str(csv_out), str(json_out)]

        app._export_completeness_csv()
        app._export_completeness_json()

        assert csv_out.exists() and json_out.exists()
        with open(csv_out, encoding="utf-8", newline="") as f:
            csv_rows = list(csv.reader(f))
        assert csv_rows[0] == [
            "tag",
            "total",
            "present",
            "missing",
            "pct_complete",
        ]
        assert len(csv_rows) == 1 + len(TAG_FIELDS), "one row per tracked field"
        json_data = json.loads(json_out.read_text(encoding="utf-8"))
        assert "tag_results" in json_data
        assert app._status_var.get() == "Exported to comp.json"

    def test_cancelled_save_does_nothing(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, filedialog = stubbed_dialogs
        app._completeness_report = MagicMock(total_files=2)
        filedialog.asksaveasfilename.return_value = ""  # user cancelled

        app._export_completeness_csv()
        app._export_completeness_json()

        assert filedialog.asksaveasfilename.call_count == 2
        messagebox.showwarning.assert_not_called()


class TestCompletenessRendering:
    def test_bar_colour_boundaries_and_unmapped_canvas(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        assert app._colour_for_pct(85.0) == "#22c55e"
        assert app._colour_for_pct(80.0) == "#f59e0b"
        assert app._colour_for_pct(49.9) == "#ef4444"

        canvas = MagicMock()
        canvas.winfo_width.return_value = 1  # not mapped yet
        app._draw_bar(canvas, MagicMock(pct_complete=90.0))
        canvas.create_rectangle.assert_not_called()

        canvas.winfo_width.return_value = 200
        canvas.winfo_height.return_value = 20
        app._draw_bar(canvas, MagicMock(pct_complete=90.0))
        assert canvas.create_rectangle.call_count == 1

    def test_render_and_missing_text(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        completeness = analyse_completeness(str(library))

        app._update_completeness(completeness)

        assert app._comp_overall_var.get().startswith("Overall")
        missing_text = app._comp_missing_text.get("1.0", "end")
        assert "missing" in missing_text

    def test_empty_library_message(
        self,
        app: app_module.LibraryStatsApp,
        tmp_path: Path,
    ) -> None:
        empty = tmp_path / "empty_dir"
        empty.mkdir()
        app._update_completeness(analyse_completeness(str(empty)))

        assert "No audio files found" in app._comp_missing_text.get("1.0", "end")
        assert app._comp_overall_var.get() == ""

    def test_heatmap_is_embedded_in_the_completeness_tab(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        """The per-album heatmap goes here, not in a fifth tab (PLAN D38)."""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        completeness = analyse_completeness(str(library))
        app._update_completeness(completeness)

        assert isinstance(app._comp_heatmap_canvas, FigureCanvasTkAgg)
        heatmap_axes = app._comp_heatmap_canvas.figure.axes[0]
        assert len(heatmap_axes.images) == 1
        assert len(heatmap_axes.get_yticks()) == len(completeness.album_results)
        # The heatmap must not have widened the layout; 2.6.0's Artwork Gaps
        # view is a deliberate eighth tab, not a by-product of the chart.
        assert len(app._notebook.tabs()) == 8

    def test_heatmap_replaces_the_previous_canvas(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        completeness = analyse_completeness(str(library))
        app._update_completeness(completeness)
        first = app._comp_heatmap_canvas
        app._update_completeness(completeness)

        assert app._comp_heatmap_canvas is not first
        assert len(app._comp_heatmap_frame.winfo_children()) == 1


class TestArtworkGapsView:
    """The Artwork Gaps tab: its listing, guard and rendered outcomes."""

    def test_lists_the_albums_missing_artwork(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
    ) -> None:
        """Changed in 2.6.0: the eighth tab is populated from the scan."""
        completeness = analyse_completeness(str(library))

        app._update_artwork_gaps(completeness)

        gaps = missing_artwork_albums(completeness)
        assert app._artwork_gaps == gaps
        assert list(app._art_album_list.get(0, "end")) == [
            f"  {gap.album:<40} {gap.missing_files:>4} of "
            f"{gap.total_files:>4} files without art"
            for gap in gaps
        ]
        expected = "normal" if gaps else "disabled"
        assert str(app._art_extract_btn.cget("state")) == expected
        assert str(app._art_dry_btn.cget("state")) == expected

    def test_the_guard_answers_when_nothing_is_missing(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app._artwork_gaps = ()

        app._start_cover_extraction(dry_run=True)

        messagebox.showinfo.assert_called_once()
        assert app._cover_running is False

    def test_a_finished_pass_renders_and_exposes_its_report(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        app._artwork_gaps = (
            AlbumArtworkGap(
                album="A", folders=("/music/a",), total_files=2, missing_files=1
            ),
        )
        run = CoverRun(
            results=(
                AlbumCoverResult(
                    album="A",
                    folder="/music/a",
                    status="extracted",
                    sidecar="/music/a/cover.jpg",
                ),
            ),
            extracted=1,
            report_path="/music/library_stats_artwork_log.txt",
        )

        app._on_covers_complete(run)

        text = app._art_result_text.get("1.0", "end")
        assert "EXTRACTED" in text
        assert "/music/a/cover.jpg" in text
        assert app._artwork_log_path.endswith("library_stats_artwork_log.txt")
        assert str(app._art_view_log_btn.cget("state")) == "normal"
        assert "1 written" in app._art_status_var.get()

    def test_a_live_pass_drops_the_album_and_the_figure_follows(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """Changed in 2.6.0: the list and chart update without a new scan."""
        report = StatsReport(
            scan_path="/music", total_files=4, missing_data={"no_art": 4}
        )
        app._report = report
        app._update_charts(report)
        app._artwork_gaps = (
            AlbumArtworkGap(
                album="A", folders=("/music/a",), total_files=2, missing_files=2
            ),
            AlbumArtworkGap(
                album="B", folders=("/music/b",), total_files=2, missing_files=2
            ),
        )
        app._render_artwork_rows()
        run = CoverRun(
            results=(
                AlbumCoverResult(
                    album="A",
                    folder="/music/a",
                    status=STATUS_EXTRACTED,
                    sidecar="/music/a/cover.jpg",
                ),
            ),
            extracted=1,
            report_path="/music/library_stats_artwork_log.txt",
        )

        app._on_covers_complete(run)

        assert [gap.album for gap in app._artwork_gaps] == ["B"]
        rows = list(app._art_album_list.get(0, "end"))
        assert len(rows) == 1 and "B" in rows[0]
        widths = [p.get_width() for p in app._chart_canvas.figure.axes[4].patches]
        assert widths == [2.0, 2.0]
        assert "1 album(s) still need a cover." in app._art_status_var.get()

    def test_a_dry_run_leaves_the_list_and_the_figure_alone(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        report = StatsReport(
            scan_path="/music", total_files=4, missing_data={"no_art": 4}
        )
        app._report = report
        app._update_charts(report)
        app._artwork_gaps = (
            AlbumArtworkGap(
                album="A", folders=("/music/a",), total_files=2, missing_files=2
            ),
        )
        app._render_artwork_rows()
        run = CoverRun(
            results=(
                AlbumCoverResult(
                    album="A",
                    folder="/music/a",
                    status=STATUS_EXTRACTED,
                    sidecar="/music/a/cover.jpg",
                ),
            ),
            extracted=1,
            dry_run=True,
            report_path="/music/library_stats_artwork_log.txt",
        )

        app._on_covers_complete(run)

        assert [gap.album for gap in app._artwork_gaps] == ["A"]
        widths = [p.get_width() for p in app._chart_canvas.figure.axes[4].patches]
        assert widths == [4.0, 0.0]

    def test_an_album_split_across_folders_needs_every_cover(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        app._artwork_gaps = (
            AlbumArtworkGap(
                album="Set",
                folders=("/music/disc1", "/music/disc2"),
                total_files=4,
                missing_files=4,
            ),
        )
        run = CoverRun(
            results=(
                AlbumCoverResult(
                    album="Set",
                    folder="/music/disc1",
                    status=STATUS_EXTRACTED,
                    sidecar="/music/disc1/cover.jpg",
                ),
                AlbumCoverResult(
                    album="Set",
                    folder="/music/disc2",
                    status="no_art",
                    detail="no embedded artwork",
                ),
            ),
            extracted=1,
            no_art=1,
        )

        app._on_covers_complete(run)

        assert [gap.album for gap in app._artwork_gaps] == ["Set"]
        assert app._covered_files == 0

    def test_a_new_scan_clears_the_adjustment(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        report = StatsReport(
            scan_path="/music", total_files=4, missing_data={"no_art": 4}
        )
        app._report = report
        app._covered_files = 2

        app._update_artwork_gaps(
            CompletenessReport(directory="/music", total_files=4, album_results=())
        )

        assert app._covered_files == 0
        adjusted = app._chart_report()
        assert adjusted is not None
        assert adjusted.missing_data["no_art"] == 4


class TestChartRendering:
    """The Charts tab against real matplotlib (Sprint 3, PLAN D37)."""

    def test_matplotlib_is_a_declared_dependency(self) -> None:
        """A missing matplotlib fails here instead of degrading silently.

        The gate must run from the project virtualenv, which carries every
        declared dependency; a bare ``python`` on PATH is a partial
        environment. Without this assertion a run there would quietly take
        the ``HAVE_MPL`` fallback branch and still look green.
        """
        assert app_module.HAVE_MPL is True, (
            "matplotlib must be importable for the suite: run the gate from a "
            "virtualenv created with 'uv sync --all-extras'"
        )

    def test_scan_renders_data_panels_and_trend(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        """The fixture library's tags reach the artists, not just the axes."""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        report = scan_directory(str(library), use_cache=False)

        app._update_charts(report)

        assert isinstance(app._chart_canvas, FigureCanvasTkAgg)
        figure = app._chart_canvas.figure
        assert [ax.get_title() for ax in figure.axes] == [
            "Top Genres",
            "BPM Distribution",
            "Top Keys",
            "Year Distribution",
            # Changed in 2.6.0: artwork coverage sits before the trend.
            "Artwork Coverage",
            "Completeness Trend",
        ]
        # One pie wedge for the single genre ("House").
        assert len(figure.axes[0].patches) == 1
        # Only the tagged file carries BPM 128, so the 120-139 bucket (index
        # 4 of the ordered bins) holds the single measured file.
        heights = [patch.get_height() for patch in figure.axes[1].patches]
        assert sum(heights) == 1
        assert heights[4] == 1
        # One horizontal bar for the single key ("Cm").
        assert len(figure.axes[2].patches) == 1
        # The canvas widget is embedded in the Charts frame.
        assert app._charts_frame.winfo_children()

    def test_empty_report_still_renders(self, app: app_module.LibraryStatsApp) -> None:
        """An empty library renders axes with no artists rather than raising."""
        from library_stats.core.file_processor import StatsReport

        app._update_charts(StatsReport(scan_path="", total_files=0))

        assert app._chart_canvas is not None
        figure = app._chart_canvas.figure
        assert len(figure.axes) == 6
        assert len(figure.axes[0].patches) == 0
        # No history yet: the trend panel explains itself instead of being
        # an empty axis a user would read as a rendering failure.
        trend = figure.axes[5]
        assert len(trend.lines) == 0
        assert any("No history" in text.get_text() for text in trend.texts)

    def test_trend_panel_draws_the_history(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        report = scan_directory(str(library), use_cache=False)
        history = [
            {
                "recorded_at": "2026-10-01 10:00:00",
                "total_files": 2,
                "overall_pct": 40.0,
                "tag_pcts": {},
            },
            {
                "recorded_at": "2026-10-02 10:00:00",
                "total_files": 2,
                "overall_pct": 80.0,
                "tag_pcts": {},
            },
        ]

        app._update_charts(report, history)

        figure = app._chart_canvas.figure
        trend = figure.axes[5]
        assert len(trend.lines) == 1
        assert list(trend.lines[0].get_ydata()) == [40.0, 80.0]
        assert [tick.get_text() for tick in trend.get_xticklabels()] == [
            "2026-10-01",
            "2026-10-02",
        ]

    def test_clicking_the_artwork_panel_opens_the_gap_list(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        """Changed in 2.6.0: the coverage figure routes to the albums."""
        report = scan_directory(str(library), use_cache=False)
        app._update_charts(report)
        figure = app._chart_canvas.figure
        app._notebook.select(app._charts_frame)

        app._on_chart_click(
            SimpleNamespace(inaxes=getattr(figure, "artwork_axes")), figure
        )

        assert app._notebook.tab("current", "text").strip() == "8. Artwork Gaps"

    def test_clicking_another_panel_leaves_the_tab_alone(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        report = scan_directory(str(library), use_cache=False)
        app._update_charts(report)
        figure = app._chart_canvas.figure
        app._notebook.select(app._charts_frame)

        app._on_chart_click(SimpleNamespace(inaxes=figure.axes[0]), figure)
        app._on_chart_click(SimpleNamespace(inaxes=None), figure)

        assert app._notebook.tab("current", "text").strip() == "5. Charts"

    def test_second_render_replaces_the_first(
        self,
        app: app_module.LibraryStatsApp,
        library: Path,
        scan_reads: None,
    ) -> None:
        """Re-scanning destroys the previous canvas; frames do not accumulate."""
        report = scan_directory(str(library), use_cache=False)

        app._update_charts(report)
        first = app._chart_canvas
        app._update_charts(report)

        assert app._chart_canvas is not first
        children = app._charts_frame.winfo_children()
        assert len(children) == 1


class TestSetupExportOptions:
    """Changed in 3.3.0: the card's two export paths are Setup-tab fields."""

    @staticmethod
    def _texts(widget: tkinter.Misc) -> list[str]:
        """Collect every caption under *widget* in visible layout order."""
        found: list[str] = []
        packed = list(widget.pack_slaves())
        if packed:
            children = packed
        else:
            gridded = list(widget.grid_slaves())
            gridded.sort(
                key=lambda child: (
                    int(child.grid_info().get("row", 0)),
                    int(child.grid_info().get("column", 0)),
                )
            )
            children = gridded if gridded else list(widget.winfo_children())
        for child in children:
            try:
                found.append(str(child.cget("text")))
            except tkinter.TclError:
                pass
            found.extend(TestSetupExportOptions._texts(child))
        return found

    @staticmethod
    def _find(widget: tkinter.Misc, cls: type) -> list[Any]:
        """Collect every descendant of *cls* under *widget*."""
        found: list[Any] = []
        for child in widget.winfo_children():
            if isinstance(child, cls):
                found.append(child)
            found.extend(TestSetupExportOptions._find(child, cls))
        return found

    def test_the_tab_lists_both_export_paths(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """Every field the Master Driver card passes has a row here."""
        texts = self._texts(app.notebook)

        assert "Scan Mode:" in texts
        assert "Mode:" in texts
        assert "Export (optional)" not in texts
        assert "Export CSV (optional):" in texts
        assert "Export JSON (optional):" in texts
        # Changed in 3.4.0: the two playlist exports the card now offers.
        assert "Export M3U (optional):" in texts
        assert "Export HTML (optional):" in texts
        assert "Export Rekordbox XML (optional):" in texts

    def test_camelot_column_precedes_the_export_button(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """The export option sits in its group, above the button it feeds."""
        widgets: list[Any] = []

        def walk(widget: Any) -> None:
            for child in widget.winfo_children():
                widgets.append(child)
                walk(child)

        walk(app.notebook)
        camelot_at = next(
            i
            for i, widget in enumerate(widgets)
            if isinstance(widget, tkinter.Checkbutton)
            and str(widget.cget("text")) == "Camelot column"
        )
        export_at = next(
            i
            for i, widget in enumerate(widgets)
            if isinstance(widget, tkinter.Button)
            and str(widget.cget("text")) == "Export"
        )
        assert camelot_at < export_at
        camelot = widgets[camelot_at]
        frame = camelot.master
        assert not isinstance(frame, tkinter.LabelFrame)

        rows = frame.pack_slaves()

        def row_texts(row: tkinter.Misc) -> list[str]:
            texts: list[str] = []
            for widget in [row, *row.winfo_children()]:
                try:
                    texts.append(str(widget.cget("text")))
                except tkinter.TclError:
                    pass
            return texts

        export_rows = [
            next(index for index, row in enumerate(rows) if label in row_texts(row))
            for label in (
                "Export CSV (optional):",
                "Export JSON (optional):",
                "Export M3U (optional):",
                "Export HTML (optional):",
                "Export Rekordbox XML (optional):",
            )
        ]
        assert export_rows == sorted(export_rows)
        assert max(export_rows) < rows.index(camelot)

    def test_read_only_note_is_a_guide_link(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        links = self._find(app.notebook, GuideLink)
        assert any(
            link.target_key == "library_stats.setup.read_only"
            and str(link.cget("text")) == "Guide: Read-only scan and report"
            for link in links
        )
        texts = self._texts(app.notebook)
        assert not any(
            "Read-only: the scan reads existing tags" in text for text in texts
        )

    def test_driver_paths_prefill_the_fields(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_cache: LibraryCache,
    ) -> None:
        """A driver launch shows the paths it passed on the Setup tab."""
        made = app_module.LibraryStatsApp(
            app_root,
            export_csv="C:/exports/library.csv",
            export_json="C:/exports/library.json",
            export_m3u="C:/exports/library.m3u",
            export_html="C:/exports/library.html",
            export_rekordbox="C:/exports/library.xml",
        )

        assert made.export_csv_var.get() == "C:/exports/library.csv"
        assert made.export_json_var.get() == "C:/exports/library.json"
        assert made.export_m3u_var.get() == "C:/exports/library.m3u"
        assert made.export_html_var.get() == "C:/exports/library.html"
        assert made.export_rekordbox_var.get() == "C:/exports/library.xml"

    def test_saved_preferences_seed_the_setup_tab(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_cache: LibraryCache,
    ) -> None:
        """W4-9: the window opens on the shared saved values."""
        from library_stats.utils import config as prefs

        prefs.save_mode("Direct Scan")
        prefs.save_export_csv("D:/saved/library.csv")
        prefs.save_export_json("D:/saved/library.json")
        prefs.save_export_m3u("D:/saved/library.m3u")
        prefs.save_export_html("D:/saved/library.html")
        prefs.save_export_rekordbox("D:/saved/library.xml")
        prefs.save_camelot(True)

        made = _make_app(app_root, isolated_cache)

        assert made.scan_mode.get() == "Direct Scan"
        assert made.run_mode.get() == "Live Update"
        assert made._use_cache.get() is False
        assert made._refresh_cache.get() is False
        assert made.export_csv_var.get() == "D:/saved/library.csv"
        assert made.export_json_var.get() == "D:/saved/library.json"
        assert made.export_m3u_var.get() == "D:/saved/library.m3u"
        assert made.export_html_var.get() == "D:/saved/library.html"
        assert made.export_rekordbox_var.get() == "D:/saved/library.xml"
        assert made._camelot_var.get() is True

    def test_opening_the_window_saves_nothing(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_cache: LibraryCache,
    ) -> None:
        """W4-9: opening the window is a read of the shared store only."""
        import json

        from audio_suite_shared import suite_config
        from library_stats.utils import config as prefs

        prefs.save_mode("Full Scan")
        prefs.save_export_csv("D:/saved/library.csv")
        prefs.save_camelot(True)
        before = suite_config.CONFIG_PATH.read_text(encoding="utf-8")

        made = _make_app(app_root, isolated_cache)

        assert made.scan_mode.get() == "Full Scan"
        assert made.run_mode.get() == "Live Update"
        assert made._refresh_cache.get() is True
        after = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
        after.pop("library_stats_window", None)
        assert after == json.loads(before)

    def test_launcher_overrides_are_run_only_and_a_user_edit_saves(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_cache: LibraryCache,
        tmp_path: Path,
    ) -> None:
        """W4-9: given flags override this run; later edits save."""
        import json

        from audio_suite_shared import suite_config
        from library_stats.utils import cli_args
        from library_stats.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_mode("Full Scan")
        prefs.save_export_csv("D:/saved/library.csv")
        prefs.save_export_json("D:/saved/library.json")
        prefs.save_export_m3u("D:/saved/library.m3u")
        prefs.save_export_html("D:/saved/library.html")
        prefs.save_export_rekordbox("D:/saved/library.xml")
        prefs.save_camelot(True)
        before = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
        before.pop("last_directory", None)
        parsed = cli_args.parse(
            [
                "Library_Stats.pyw",
                str(music),
                "--direct",
                "--export-csv",
                "",
                "--export-json",
                "D:/run/library.json",
            ]
        )

        made = app_module.LibraryStatsApp(app_root, parsed=parsed)

        assert made.folder_path.get() == str(music)
        assert made.scan_mode.get() == "Direct Scan"
        assert made.run_mode.get() == "Live Update"
        assert made._use_cache.get() is False
        assert made.export_csv_var.get() == ""
        assert made.export_json_var.get() == "D:/run/library.json"
        assert made.export_m3u_var.get() == "D:/saved/library.m3u"
        assert made.export_html_var.get() == "D:/saved/library.html"
        assert made.export_rekordbox_var.get() == "D:/saved/library.xml"
        assert made._camelot_var.get() is True
        after = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
        after.pop("last_directory", None)
        after.pop("library_stats_window", None)
        assert after == before

        made.scan_mode.set("Incremental Scan")
        made.export_csv_var.set("D:/user/library.csv")
        made.export_m3u_var.set("")
        made._camelot_var.set(False)

        assert prefs.load_mode() == "Incremental Scan"
        assert prefs.load_export_csv() == "D:/user/library.csv"
        assert prefs.load_export_json() == "D:/saved/library.json"
        assert prefs.load_export_m3u() == ""
        assert prefs.load_export_html() == "D:/saved/library.html"
        assert prefs.load_export_rekordbox() == "D:/saved/library.xml"
        assert prefs.load_camelot() is False

    def test_no_camelot_launcher_override_is_run_only(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_cache: LibraryCache,
        tmp_path: Path,
    ) -> None:
        """W4-9: --no-camelot clears a saved tick for this launch only."""
        from library_stats.utils import cli_args
        from library_stats.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_camelot(True)
        parsed = cli_args.parse(["Library_Stats.pyw", str(music), "--no-camelot"])

        made = app_module.LibraryStatsApp(app_root, parsed=parsed)

        assert made._camelot_var.get() is False
        assert prefs.load_camelot() is True

    def test_browse_writes_the_chosen_path(
        self,
        app: app_module.LibraryStatsApp,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Browse opens a save dialog for that field and keeps the answer."""
        from library_stats.ui import rows as library_rows
        from library_stats.utils import config as prefs

        chosen = tmp_path / "library.csv"
        monkeypatch.setattr(
            library_rows.filedialog,
            "asksaveasfilename",
            MagicMock(return_value=str(chosen)),
        )
        entry = next(
            widget
            for widget in self._find(app.notebook, tkinter.Entry)
            if str(widget.cget("textvariable")) == str(app.export_csv_var)
        )
        browse = next(
            child
            for child in entry.master.winfo_children()
            if isinstance(child, tkinter.Button) and str(child.cget("text")) == "Browse"
        )

        browse.invoke()

        assert app.export_csv_var.get() == str(chosen)
        assert prefs.load_export_csv() == str(chosen)

    def test_a_relative_name_lands_beside_the_scan(
        self,
        app: app_module.LibraryStatsApp,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """A typed name with no folder and no extension is completed for you."""
        written: list[str] = []

        # Changed in 3.4.0: the batch writer takes the Camelot checkbox, so a
        # stub without the keyword cannot stand in for it.
        def _export(report: StatsReport, path: str, *, camelot: bool = False) -> None:
            written.append(path)

        monkeypatch.setattr(app_module, "export_csv", _export)
        app.export_csv_var.set("report")
        app._write_exports(StatsReport(scan_path=str(tmp_path), total_files=1))

        assert written == [str(tmp_path / "report.csv")]

    def test_a_full_path_is_written_as_it_stands(
        self,
        app: app_module.LibraryStatsApp,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """A path the user picked keeps its folder and its extension."""
        written: list[str] = []
        monkeypatch.setattr(
            app_module, "export_json", lambda report, path: written.append(path)
        )
        target = tmp_path / "library.json"
        app.export_json_var.set(str(target))
        app._write_exports(StatsReport(scan_path=str(tmp_path), total_files=1))

        assert written == [str(target)]

    def test_the_batch_csv_takes_the_camelot_tick(
        self,
        app: app_module.LibraryStatsApp,
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """Changed in 3.4.0: ``--camelot`` reaches the file the scan writes.

        The tick is the same checkbox the Export dialog reads, so a batch run
        and a hand export write one column set.  Both directions are checked
        against the written header, not the variable the writer read.
        """
        app.export_csv_var.set("wheel")
        app._camelot_var.set(True)
        app._write_exports(engine_report)

        app._camelot_var.set(False)
        app.export_csv_var.set("plain")
        app._write_exports(engine_report)

        wheel = (tmp_path / "wheel.csv").read_text(encoding="utf-8")
        plain = (tmp_path / "plain.csv").read_text(encoding="utf-8")
        assert wheel.splitlines()[0].endswith(",camelot")
        assert not plain.splitlines()[0].endswith(",camelot")

    def test_the_batch_writes_the_m3u_and_html_exports(
        self,
        app: app_module.LibraryStatsApp,
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """Changed in 3.4.0: the two fields the card sends write real files."""
        app.export_m3u_var.set("playlist")
        app.export_html_var.set("summary")
        app._write_exports(engine_report)

        playlist = tmp_path / "playlist.m3u"
        summary = tmp_path / "summary.html"
        assert playlist.exists()
        assert summary.exists()
        assert playlist.read_text(encoding="utf-8").startswith("#EXTM3U")

    def test_the_batch_writes_the_rekordbox_export(
        self,
        app: app_module.LibraryStatsApp,
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """Changed in 3.8.0: the XML field writes a parseable collection."""
        app.export_rekordbox_var.set("collection")
        app._write_exports(engine_report)

        out = tmp_path / "collection.xml"
        assert out.exists()
        assert out.read_text(encoding="utf-8").startswith("<?xml")
        import xml.etree.ElementTree as ET

        assert ET.parse(out).getroot().tag == "DJ_PLAYLISTS"

    def test_the_export_dialog_dispatches_rekordbox_xml(
        self,
        app: app_module.LibraryStatsApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        """Changed in 3.8.0: a .xml target writes the collection."""
        filedialog = stubbed_dialogs[1]
        app._report = engine_report
        out = tmp_path / "dialog.xml"
        filedialog.asksaveasfilename.return_value = str(out)

        app._export()

        assert out.exists()
        assert "DJ_PLAYLISTS" in out.read_text(encoding="utf-8")
        assert app._status_var.get() == "Exported to dialog.xml"


class TestRunModeAndScanMode:
    """W4-9 follow-up: shared strip Mode plus its own Scan Mode row."""

    @staticmethod
    def _find(widget: tkinter.Misc, cls: type) -> list[Any]:
        found: list[Any] = []
        for child in widget.winfo_children():
            if isinstance(child, cls):
                found.append(child)
            found.extend(TestRunModeAndScanMode._find(child, cls))
        return found

    def test_the_control_strip_keeps_the_shared_mode(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """The strip shows Mode: with Dry Run / Live Update, not Scan Mode."""
        panel = app.controls_panel
        assert panel is not None
        labels = [str(w.cget("text")) for w in self._find(panel, tkinter.Label)]
        assert "Mode:" in labels
        assert "Scan Mode:" not in labels
        assert tuple(panel.mode_combo.cget("values")) == (
            app_module.DRY_RUN,
            app_module.LIVE_UPDATE,
        )
        assert str(panel.mode_combo.cget("textvariable")) == str(app.run_mode)
        assert app.run_mode.get() == "Live Update"
        assert app.scan_mode.get() == "Incremental Scan"

    def test_scan_mode_is_its_own_row_like_the_card(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """Scan Mode sits below the strip and above the first export row."""
        panel = app.controls_panel
        assert panel is not None
        combos = [
            widget
            for widget in self._find(app.notebook, ttk.Combobox)
            if str(widget.cget("textvariable")) == str(app.scan_mode)
        ]
        assert len(combos) == 1
        combo = combos[0]
        assert tuple(combo.cget("values")) == app_module.SCAN_MODES
        row = combo.master
        assert row is not panel
        assert row not in self._find(panel, tkinter.Frame)
        row_texts = [
            str(widget.cget("text"))
            for widget in row.winfo_children()
            if isinstance(widget, tkinter.Label)
        ]
        assert "Scan Mode:" in row_texts

    def test_the_export_captions_do_not_clip(
        self, app: app_module.LibraryStatsApp
    ) -> None:
        """The caption column fits the longest label, as on the card."""
        import tkinter.font as tkfont

        label = "Export Rekordbox XML (optional):"
        caption = next(
            widget
            for widget in self._find(app.notebook, tkinter.Label)
            if str(widget.cget("text")) == label
        )
        width = tkfont.Font(font=caption.cget("font")).measure(label)
        assert caption.winfo_reqwidth() >= width
        assert int(caption.cget("width")) >= len(label)

    def test_driver_dry_and_live_seed_the_strip_for_that_run_only(
        self,
        root: tkinter.Tk,
        isolated_cache: LibraryCache,
        tmp_path: Path,
    ) -> None:
        """--dry opens Dry Run and --live Live Update; neither saves."""
        from library_stats.utils import cli_args
        from library_stats.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_mode("Full Scan")
        for flag, expected in (("--dry", "Dry Run"), ("--live", "Live Update")):
            top = tkinter.Toplevel(root)
            top.withdraw()
            try:
                parsed = cli_args.parse(["Library_Stats.pyw", str(music), flag])
                made = app_module.LibraryStatsApp(top, parsed=parsed)
                assert made.run_mode.get() == expected
                assert made.scan_mode.get() == "Full Scan"
                assert prefs.load_mode() == "Full Scan"
            finally:
                destroy_tk_tree(top)

    def test_a_dry_run_writes_no_export_files_but_live_does(
        self,
        app: app_module.LibraryStatsApp,
        engine_report: StatsReport,
        export_reads: None,
        tmp_path: Path,
    ) -> None:
        app.export_csv_var.set("wheel")
        app.run_mode.set(app_module.DRY_RUN)
        app._write_exports(engine_report)
        assert not (tmp_path / "wheel.csv").exists()
        assert app._status_var.get() == "Dry run: export files not written."

        app.run_mode.set(app_module.LIVE_UPDATE)
        app._write_exports(engine_report)
        assert (tmp_path / "wheel.csv").exists()

    def test_a_dry_run_with_no_export_field_keeps_the_status(
        self,
        app: app_module.LibraryStatsApp,
        engine_report: StatsReport,
        tmp_path: Path,
    ) -> None:
        app.run_mode.set(app_module.DRY_RUN)
        before = app._status_var.get()
        app._write_exports(engine_report)
        assert app._status_var.get() == before

    def test_the_report_names_the_strip_and_the_scan_mode(
        self, app: app_module.LibraryStatsApp, tmp_path: Path
    ) -> None:
        app._begin_run(str(tmp_path))
        app._report = StatsReport(scan_path=str(tmp_path), total_files=1)
        app.scan_mode.set(app_module.DIRECT_SCAN)
        app.run_mode.set(app_module.DRY_RUN)
        app._write_run_log()
        written = (tmp_path / app_module.REPORT_NAME).read_text(encoding="utf-8")
        assert "Mode: DRY RUN\n" in written
        assert "Scan Mode: Direct Scan\n" in written

        app.run_mode.set(app_module.LIVE_UPDATE)
        app._write_run_log()
        written = (tmp_path / app_module.REPORT_NAME).read_text(encoding="utf-8")
        assert "Mode: LIVE UPDATE\n" in written
        assert "Scan Mode: Direct Scan\n" in written
