"""Tests for tag_editor.ui.app.

Stage 3 item D1 (audit A4): ``tag_editor/ui/app.py`` shipped with a grid built
by hand and no shared pieces.  The constructor/wiring tests run against the
session-scoped hidden Tk root; the behavioural tests use the
``object.__new__`` + ``MagicMock`` shell pattern, so nothing here needs a real
display.

Import discipline: ``tag_editor.ui.app`` is imported lazily, inside functions.
Test modules are all imported at *collection* time, before any test runs, and a
module-level import here would put the real module into ``sys.modules`` for the
rest of the session; other tests exist to witness launcher startup failures
with a stubbed package.  Keep it lazy.

Changed in 2.2.1: covers the rebuilt window (maintenance item U5) — the three
shared tabs, the shared Run Controls strip, the shared browse dialog, the
positional argv handshake, the shared progress/completion handlers, and the run
reports the window writes into the scanned folder (the file View Log opens).
The grid, the single-field/bulk apply paths and the CSV import/export keep the
behaviour coverage they had before the rebuild, driven through the new worker
entry points.

Changed in 2.9.0: covers the migration onto ``SuiteApp`` (C1 stage 2, D8's wave
3).  The window writes its own run reports now, and every callback a run
publishes — the progress tick, the run error, the completion, the grid fill,
the row refresh and the CSV warnings — is a queue message a Tk poller drains,
so the completion tests drive ``_poll_ui_updates`` instead of reading
``root.after``.
Changed in 2.9.0: the worker thread is started by ``SuiteApp._start_worker``,
so the tests patch ``suite_app.threading`` rather than this window's module
(D31).
Changed in 3.3.0: the window it builds is torn down through
``tests.tk_cleanup.destroy_tk_tree`` - one Tcl call instead of one per widget -
so suite teardown is shorter and nothing a test asserts changes.
Changed in 3.7.0: locks the single-field edit row's dependency order through
visible pack/grid layout order - the Clear field switch sits above the Value
entry it overrides (D42).
Changed in 3.8.0: covers the in-place Library Grid flow (D51): the automatic
quick read on open and on folder change, page streaming, the grid panel's own
scroll area, free tab clicks during a scan, no automatic tab switch, the
click-only Back to Setup button, and serialised runs.

Changed in 3.8.0: covers the tag-request tick boxes and the EXECUTE TAG
REQUESTS button (D52): every immediate tag action is a tick box that only
queues its request, the start button runs all ticked requests in one apply
run (or the full scan when none is ticked), and Lookup adds its fields to the
request instead of writing at once.

Changed in 3.8.0: the filled grid row carries the read-only ReplayGain summary
before Custom Fields (plan WP-11).
"""

from __future__ import annotations

import tkinter
from collections.abc import Generator
from pathlib import Path
from queue import SimpleQueue
from tkinter import ttk
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import suite_app
from audio_suite_shared.audio_formats import FORMAT_MATRIX
from audio_suite_shared.event_pump import DEFAULT_POLL_MS
from audio_suite_shared.ui_common import BaseSetupFrame
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from tag_editor.core.csv_io import CsvImportPlan
from tag_editor.core.processor import (
    FIELD_LABELS,
    EditResult,
    FieldEdit,
    TagEditorProcessor,
    TagRow,
)
from tests.layout_order import layout_children
from tests.tk_cleanup import destroy_tk_tree


def _ui_app_module():
    """Return the app module (lazily - see the module docstring)."""
    import tag_editor.ui.app as app_module

    return app_module


def _neutral_args(**overrides: Any) -> Any:
    """Return a parsed-argv stand-in with every field at its default."""
    from tag_editor.utils.cli_args import TagEditorArgs

    args = TagEditorArgs()
    for name, value in overrides.items():
        setattr(args, name, value)
    return args


def _make_shell_app() -> Any:
    """Build a TagEditorApp shell with mock attributes."""
    app = object.__new__(_ui_app_module().TagEditorApp)
    app.root = MagicMock()
    app.folder_path = MagicMock()
    app.folder_path.get.return_value = ""
    # The strip's Mode value; the shell runs live so a dry-only assertion
    # cannot pass by accident.
    app.run_mode = MagicMock()
    app.run_mode.get.return_value = "Live Update"
    app.field_var = MagicMock()
    app.field_var.get.return_value = "title"
    app.value_var = MagicMock()
    app.value_var.get.return_value = "New"
    app.clear_var = MagicMock()
    app.clear_var.get.return_value = False
    app.bulk_operation_var = MagicMock()
    app.bulk_operation_var.get.return_value = "Normalize Slashes (TXXX Rule)"
    app.bulk_field_var = MagicMock()
    app.bulk_field_var.get.return_value = "genre"
    app.second_field_var = MagicMock()
    app.second_field_var.get.return_value = "album"
    app.case_mode_var = MagicMock()
    app.case_mode_var.get.return_value = "Title Case"
    app.single_request_var = MagicMock()
    app.single_request_var.get.return_value = False
    app.bulk_request_var = MagicMock()
    app.bulk_request_var.get.return_value = False
    app.copy_request_var = MagicMock()
    app.copy_request_var.get.return_value = False
    app.template_request_var = MagicMock()
    app.template_request_var.get.return_value = False
    app.csv_request_var = MagicMock()
    app.csv_request_var.get.return_value = False
    app.lookup_request_var = MagicMock()
    app.lookup_request_var.get.return_value = False
    app.request_summary_var = MagicMock()
    app._rows = {}
    # The shared Processing tab's status line.
    app.overall_status = MagicMock()
    # Shared window pieces: the notebook, the grid and the two built tabs.
    app.notebook = MagicMock()
    app.tree = MagicMock()
    app.tree.selection.return_value = ()
    app.progress = MagicMock()
    app.file_listbox = MagicMock()
    app.stats_label = MagicMock()
    app.completion_label = MagicMock()
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.processing_frame = "processing-tab"
    app.results_frame = "results-tab"
    app.setup_frame = "setup-tab"
    app.grid_status = MagicMock()
    app._log_path = ""
    app.auto_end = False
    app.start_btn = MagicMock()
    app.stop_btn = MagicMock()
    app._run_kind = "apply"
    app._run_in_flight = False
    app._queued_worker = None
    app._queued_wait_scheduled = False
    app._quick_read_folder = ""
    app._auto_start_scheduled = False
    app.processor = TagEditorProcessor()
    #: A run's messages and its thread: the completion and the poller read them.
    app._ui_updates = SimpleQueue()
    app._run_thread = None
    app._run_mode = "Live Update"
    app._run_folder = ""
    app._pending_extra_entries = ()
    app._pending_extra_summary = ()
    app._pending_warnings = ()
    app._pending_copy = None
    app._pending_template = None
    app._pending_csv = None
    app._pending_lookup = None
    app._lookup_panel = None
    app.error_logger = None
    app._launched_from_driver = False
    return app


@pytest.fixture(autouse=True)
def _neutral_argv(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep pytest's own argv out of the window's handshake.

    ``__init__`` applies the Master-Driver handshake the way every peer's does
    (``cli_args.parse()`` over ``sys.argv``), and under pytest that argv is the
    test run's -- which would both fail folder validation and look like a
    driven launch, locking the strip in every test.
    """
    from audio_suite_shared import suite_config

    cli = _ui_app_module().cli_args
    monkeypatch.setattr(cli, "parse", lambda: _neutral_args())
    monkeypatch.setattr(cli, "was_launched_from_driver", lambda: False)
    # Changed in 3.8.0: the window quick-reads a restored folder on open, so a
    # constructor test must not read the developer's saved last directory.
    monkeypatch.setattr(suite_config, "load_last_directory", lambda: "")


@pytest.fixture(autouse=True)
def _uncache_ui_app() -> Generator[None, None, None]:
    """Undo the ``sys.modules`` entries an executed test introduced.

    Importing ``tag_editor.ui.app`` caches the module for the rest of the
    session; other suites require its absence, so this module restores
    first-party module state after every test.
    """
    import sys

    before = frozenset(sys.modules)
    try:
        yield
    finally:
        added = [name for name in sys.modules if name not in before]
        for name in added:
            if not name.startswith("tag_editor"):
                continue
            module = sys.modules.get(name)
            if module is None:
                continue
            parent_name, _, attr = name.rpartition(".")
            if parent_name:
                parent = sys.modules.get(parent_name)
                if parent is not None and getattr(parent, attr, None) is module:
                    delattr(parent, attr)
            del sys.modules[name]


@pytest.fixture()
def stubbed_dialogs(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[MagicMock, MagicMock]:
    """Replace the module's messagebox and filedialog namespaces."""
    app_module = _ui_app_module()
    messagebox = MagicMock()
    filedialog = MagicMock()
    monkeypatch.setattr(app_module, "messagebox", messagebox)
    monkeypatch.setattr(app_module, "filedialog", filedialog)
    return messagebox, filedialog


@pytest.fixture()
def fake_thread(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Capture the worker thread without running it."""
    thread = MagicMock()
    #: Cleared so a test can assert that no run was started at all; the
    #: attribute would otherwise be an auto-created mock on every access.
    thread.target = None
    thread.args = ()
    threading_ns = MagicMock()
    threading_ns.Thread = lambda *args, **kwargs: (
        setattr(thread, "target", kwargs.get("target")),
        setattr(thread, "args", kwargs.get("args")),
        thread,
    )[-1]
    monkeypatch.setattr(suite_app, "threading", threading_ns)
    return thread


@pytest.fixture()
def app_root(root):
    """A fresh withdrawn ``Toplevel`` off the shared hidden root.

    A dedicated toplevel isolates this app's layout without creating a second
    display: the shared root may already be managed by another suite's widgets.
    """
    top = tkinter.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


def _labels(widget: Any) -> list[str]:
    """Return every label text in *widget*'s tree."""
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, (tkinter.Label, ttk.Label)):
            text = child.cget("text")
            if text:
                found.append(str(text))
        found.extend(_labels(child))
    return found


def _run_scheduled(app: Any, name: str) -> None:
    """Run the ``root.after`` callback named *name*, as the Tk thread would.

    ``render_completion`` marshals the shell's widget writes with
    ``root.after(0, ...)``; a MagicMock root records them instead of running
    them, so a test that reads a Results-tab widget runs that one itself.
    """
    for call in app.root.after.call_args_list:
        callback = call.args[1]
        if getattr(callback, "__name__", "") == name:
            callback(*call.args[2:])
            return
    raise AssertionError(f"{name} was never scheduled: {app.root.after.call_args_list}")


def _widgets(widget: Any, kind: type) -> list[Any]:
    """Return every descendant of *widget* that is an instance of *kind*."""
    found: list[Any] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_widgets(child, kind))
    return found


class TestConstructorWiring:
    """__init__ is exercised against the session-scoped hidden Tk root."""

    def test_wireup(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)

        assert isinstance(app.processor, TagEditorProcessor)
        assert isinstance(app.folder_path.get(), str)
        assert app.overall_status.get() == "Ready"
        # Buttons: start enabled, stop disabled until a run starts.
        assert str(app.start_btn.cget("state")) == "normal"
        assert str(app.stop_btn.cget("state")) == "disabled"

    def test_the_window_is_a_peer_scaffold(self, app_root) -> None:
        """The app is the shared window shell, not its own wiring."""
        from audio_suite_shared.suite_app import SuiteApp

        app = _ui_app_module().TagEditorApp(app_root)

        assert isinstance(app, SuiteApp)
        assert "_build_setup_tab" in type(app).__dict__
        assert app.TOOL_ID == "tag_editor"
        assert app.HELP_GUIDE.endswith(".docx")

    def test_the_window_is_three_standard_tabs(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)

        assert isinstance(app.notebook, ttk.Notebook)
        labels = [app.notebook.tab(tab, "text").strip() for tab in app.notebook.tabs()]
        assert labels == ["1. Setup", "2. Processing", "3. Results"]

    def test_the_tabs_are_the_shared_builders(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)

        assert isinstance(app.progress, ttk.Progressbar)
        assert isinstance(app.file_listbox, tkinter.Listbox)
        assert isinstance(app.stats_label, tkinter.Label)
        for label in (app.completion_label, app.time_label, app.summary_label):
            assert isinstance(label, tkinter.Label)

    def test_the_help_button_opens_the_registered_guide(
        self, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An empty help_guide would make the button a silent no-op."""
        app = _ui_app_module().TagEditorApp(app_root)
        opened: list[str] = []
        monkeypatch.setattr(
            app, "_open_help_standard", lambda guide: opened.append(guide)
        )

        help_buttons = [
            button
            for button in _widgets(app.root, tkinter.Button)
            if button.cget("text") == "Help"
        ]
        assert help_buttons, "the window has no Help button"
        help_buttons[0].invoke()

        assert opened == [app.HELP_GUIDE]

    def test_the_guide_is_shipped_where_the_help_button_looks(self, app_root) -> None:
        """The inherited Help path must resolve a real file, not warn."""
        app = _ui_app_module().TagEditorApp(app_root)
        shipped = (
            Path(__file__).resolve().parents[2]
            / "documentation"
            / "user_guides"
            / "individual_programs"
            / "tag_editor"
            / app.HELP_GUIDE
        )

        assert app.HELP_GUIDE.endswith("_User_Guide.docx")
        assert shipped.is_file(), f"the Help button would find no {shipped}"

    def test_a_long_value_is_usable(self, app_root) -> None:
        """The value entry grows instead of clipping a comment."""
        app = _ui_app_module().TagEditorApp(app_root)

        assert int(app.value_entry.pack_info()["expand"]) == 1


class TestRunControlsStrip:
    """The Setup tab is the shared skeleton with the driver's strip."""

    def test_the_setup_tab_is_the_shared_skeleton(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        panel = app.controls_panel

        assert isinstance(app._setup_frame, BaseSetupFrame)
        assert isinstance(panel, DriverControlsPanel)
        # The suite's primary action is the full-width bottom button.
        assert app.start_btn.pack_info()["fill"] == "x"

    def test_the_mode_offers_the_driver_strings(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        panel = app.controls_panel
        assert panel is not None

        assert tuple(panel.mode_combo["values"]) == ("Dry Run", "Live Update")
        assert app.run_mode.get() == "Dry Run"

    def test_the_source_entry_shares_the_directory_variable(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        panel = app.controls_panel
        assert panel is not None

        app.folder_path.set("D:/Music")

        assert panel.source_entry.get() == "D:/Music"

    def test_the_strip_browses_through_the_shared_dialog(
        self, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Browse is the suite's dialog: initial directory and last-dir memory."""
        app = _ui_app_module().TagEditorApp(app_root)
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            app,
            "_browse_folder_standard",
            lambda **kwargs: calls.append(kwargs),
        )
        panel = app.controls_panel
        assert panel is not None and panel.browse_btn is not None

        panel.browse_btn.invoke()

        assert calls == [
            {
                "title": "Select Music Directory",
                "path_variable": app.folder_path,
                "save_last_dir": True,
            }
        ]


class TestSetupFieldOrder:
    """The single-field edit row follows its dependency order (D42)."""

    def test_clear_field_switch_precedes_the_value_entry(self, app_root) -> None:
        """Clear field overrides the value, so it comes before Value (D42)."""
        app = _ui_app_module().TagEditorApp(app_root)
        frame = app.value_entry.master
        children = layout_children(frame)

        def _only(indexes: list[int]) -> int:
            assert len(indexes) == 1, indexes
            return indexes[0]

        def _labelled(kind: type, text: str) -> int:
            return _only(
                [
                    index
                    for index, child in enumerate(children)
                    if isinstance(child, kind) and str(child.cget("text")) == text
                ]
            )

        request = _labelled(tkinter.Checkbutton, "Apply single field edit")
        field_label = _labelled(tkinter.Label, "Field:")
        field_combo = _only(
            [
                index
                for index, child in enumerate(children)
                if isinstance(child, ttk.Combobox)
            ]
        )
        clear = _labelled(tkinter.Checkbutton, "Clear field")
        value_label = _labelled(tkinter.Label, "Value:")
        value_entry = _only(
            [
                index
                for index, child in enumerate(children)
                if isinstance(child, tkinter.Entry)
                and not isinstance(child, ttk.Combobox)
            ]
        )
        assert request < field_label < field_combo < clear
        assert clear < value_label < value_entry
        assert not [
            child
            for child in children
            if isinstance(child, ttk.Button)
            and str(child.cget("text")) == "Apply to Selection"
        ]


class TestTagRequestTickBoxes:
    """Changed in 3.8.0: every immediate tag action is a tick box (D52)."""

    def test_start_button_reads_execute_tag_requests(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        assert str(app.start_btn.cget("text")) == "EXECUTE TAG REQUESTS"

    def test_every_immediate_tag_action_is_a_tick_box(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        checkbuttons = {
            str(child.cget("text"))
            for child in _widgets(app._setup_frame, tkinter.Checkbutton)
        }
        buttons = {
            str(child.cget("text")) for child in _widgets(app._setup_frame, ttk.Button)
        }

        assert {
            "Apply single field edit",
            "Apply bulk operation",
            "Copy fields",
            "Apply template",
            "Import CSV",
            "Lookup",
        } <= checkbuttons
        assert str(app.start_btn.cget("text")) == "EXECUTE TAG REQUESTS"
        assert "Export CSV..." in buttons
        for removed in (
            "Apply to Selection",
            "Apply Bulk",
            "Copy Fields...",
            "Templates...",
            "Import CSV...",
            "Lookup...",
        ):
            assert removed not in buttons

    def test_default_summary_says_execute_runs_a_full_scan(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)

        assert (
            app.request_summary_var.get()
            == "No tag requests ticked — EXECUTE runs a full scan."
        )
        assert str(app.request_summary_label.cget("textvariable")) == str(
            app.request_summary_var
        )

    def test_ticking_a_request_updates_the_summary(self, app_root) -> None:
        app = _ui_app_module().TagEditorApp(app_root)
        checkboxes = {
            str(child.cget("text")): child
            for child in _widgets(app._setup_frame, tkinter.Checkbutton)
        }

        checkboxes["Apply bulk operation"].invoke()

        assert app.bulk_request_var.get() is True
        assert app.request_summary_var.get() == "Ticked: bulk operation"


class TestLoadRun:
    """The start button loads the library through the shared run seam."""

    def test_start_processing_refuses_a_blank_folder(
        self, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs

        app.start_processing()

        messagebox.showerror.assert_called_once()
        app.root.after.assert_not_called()  # no run was scheduled

    def test_start_processing_sets_the_report_and_starts_the_worker(
        self, tmp_path: Path, stubbed_dialogs: tuple[MagicMock, MagicMock], fake_thread
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)

        app.start_processing()

        messagebox.showerror.assert_not_called()
        assert app._log_path == str(tmp_path / "tag_editor_scan_log.txt")
        assert fake_thread.target == app._run_scan
        assert fake_thread.args[0] == str(tmp_path)
        app.start_btn.config.assert_called_with(state="disabled")
        app.stop_btn.config.assert_called_with(state=tkinter.NORMAL)
        # Changed in 3.8.0: the scan fills the grid in place and never moves
        # the user away from Setup (D51).
        app.notebook.select.assert_not_called()
        assert app._run_kind == "scan"
        assert fake_thread.args[2] is app.processor
        app.grid_status.set.assert_called_with("Reading tags...")

    def test_the_walk_fills_the_grid_and_writes_the_report(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The processor's own run reaches this window's handlers end to end."""
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        (tmp_path / "a.mp3").write_bytes(b"x")
        (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
        monkeypatch.setattr(
            "tag_editor.core.processor.read_editor_fields",
            lambda _path: {"title": "One", "artist": None},
        )

        app._log_path = str(tmp_path / "tag_editor_scan_log.txt")
        app._run_scan(str(tmp_path), ["header\n"])

        report = (tmp_path / "tag_editor_scan_log.txt").read_text(encoding="utf-8")
        assert "header" in report
        assert "[READ]      a.mp3 (title='One')" in report, report
        assert "[SKIPPED]" not in report  # unsupported files are not rows
        assert "SUMMARY:" in report
        assert "Audio files: 1 of 2 files" in report

        # The grid fill is queued for the Tk poller, which writes it.
        app._poll_ui_updates()
        iid = str(tmp_path / "a.mp3")
        app.tree.insert.assert_called_once()
        assert app._rows[iid][1]["title"] == "One"

    def test_a_stop_request_ends_the_walk(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Stop is cooperative: the walk ends after the file it is reading."""
        from tag_editor.core.processor import count_visited_files, run_scan

        (tmp_path / "a.mp3").write_bytes(b"x")
        (tmp_path / "b.mp3").write_bytes(b"x")
        monkeypatch.setattr(
            "tag_editor.core.processor.read_editor_fields", lambda _path: {"title": "T"}
        )
        processor = TagEditorProcessor()
        completed: list[dict[str, Any]] = []

        def _stop_after_first(*_args: Any, **_kwargs: Any) -> None:
            processor.stop()

        assert count_visited_files(tmp_path) == 2
        run_scan(
            str(tmp_path),
            on_progress=_stop_after_first,
            on_complete=lambda **kw: completed.append(kw),
            on_error=lambda message: pytest.fail(message),
            processor=processor,
        )

        assert completed[0]["processed"] == 1
        assert len(completed[0]["rows"]) == 1


class TestApplySelection:
    """Changed in 3.8.0: the single-field tick box runs on Execute (D52)."""

    def _select(self, app: Any, path: Path, values: dict[str, str | None]) -> None:
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, values)

    @staticmethod
    def _tick(app: Any) -> None:
        app.single_request_var.get.return_value = True

    def test_no_selection_warns(
        self, tmp_path: Path, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        self._tick(app)

        app.start_processing()

        messagebox.showwarning.assert_called_once()

    def test_an_unloaded_grid_warns(
        self, tmp_path: Path, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        app.tree.selection.return_value = ("unknown",)
        self._tick(app)

        app.start_processing()

        messagebox.showwarning.assert_called_once()
        assert "Load the grid" in messagebox.showwarning.call_args.args[1]

    def test_the_selection_becomes_field_edits(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})
        self._tick(app)

        app.start_processing()

        edits, is_dry_run, header = fake_thread.args
        assert edits == [FieldEdit(path=path, field="title", value="New")]
        assert is_dry_run is False
        assert "Single field edit: Title" in "".join(header)
        assert fake_thread.target == app._run_apply

    def test_clear_sends_none_and_dry_run_is_honoured(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.clear_var.get.return_value = True
        app.value_var.get.return_value = "ignored"
        app.run_mode.get.return_value = "Dry Run"
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})
        self._tick(app)

        app.start_processing()

        edits = fake_thread.args[0]
        assert [edit.value for edit in edits] == [None]
        assert fake_thread.args[1] is True
        assert app._log_path == str(tmp_path / "tag_editor_dry_run_log.txt")

    def test_an_invalid_field_is_refused_before_the_worker(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        app.field_var.get.return_value = "not_a_field"
        path = tmp_path / "track.mp3"
        self._select(app, path, {})
        self._tick(app)

        app.start_processing()

        messagebox.showerror.assert_called_once()
        assert "Unsupported tag field" in messagebox.showerror.call_args.args[1]
        assert fake_thread.target is None

    def test_the_worker_applies_and_refreshes_the_grid(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The edit reaches the tag API and the row shows the new value."""
        calls: list[tuple[str, str, str | None]] = []
        monkeypatch.setattr(
            "tag_editor.core.processor.read_editable_tags",
            lambda _path: {"title": "Old"},
        )
        monkeypatch.setattr(
            "tag_editor.core.processor.write_editable_tag",
            lambda path, field, value: calls.append((path, field, value)),
        )
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app._log_path = str(tmp_path / "tag_editor_sync_log.txt")
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})

        app._run_apply(
            [FieldEdit(path=path, field="title", value="New")],
            False,
            ["header\n"],
        )

        assert calls == [(str(path), "title", "New")]
        report = (tmp_path / "tag_editor_sync_log.txt").read_text(encoding="utf-8")
        assert "[WRITTEN] track.mp3: title 'Old' -> 'New'" in report, report

        app._poll_ui_updates()
        app.tree.set.assert_called_once_with(str(path), "title", "New")

    def test_a_failed_edit_is_reported_and_leaves_the_row(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tag_editor.core.processor.read_editable_tags",
            lambda _path: {"title": "Old"},
        )

        def _refuse(*_args: Any) -> None:
            raise OSError("disk full")

        monkeypatch.setattr("tag_editor.core.processor.write_editable_tag", _refuse)
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app._log_path = str(tmp_path / "tag_editor_sync_log.txt")
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})

        app._run_apply(
            [FieldEdit(path=path, field="title", value="New")],
            False,
            ["header\n"],
        )

        report = (tmp_path / "tag_editor_sync_log.txt").read_text(encoding="utf-8")
        assert "[FAILED]" in report
        assert "Errors: 1" in report

        app._poll_ui_updates()
        app.tree.set.assert_not_called()


class TestApplyBulk:
    """Changed in 3.8.0: the bulk tick box runs on Execute (D52)."""

    @staticmethod
    def _tick(app: Any) -> None:
        app.bulk_request_var.get.return_value = True

    def test_the_bulk_operation_becomes_field_edits(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, {"genre": "Rock/Pop"})
        self._tick(app)

        app.start_processing()

        edits = fake_thread.args[0]
        assert [(edit.field, edit.value) for edit in edits] == [("genre", "Rock; Pop")]
        assert "Bulk operation: Normalize Slashes" in "".join(fake_thread.args[2])

    def test_a_no_op_bulk_run_says_so(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, {"genre": "Rock; Pop"})
        self._tick(app)

        app.start_processing()

        assert fake_thread.target is None
        app.overall_status.set.assert_called_with(
            "Normalize Slashes (TXXX Rule): no changes — every selected row "
            "already matches."
        )

    def test_a_validation_error_is_shown(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        app.bulk_operation_var.get.return_value = "Swap Fields"
        app.bulk_field_var.get.return_value = "title"
        app.second_field_var.get.return_value = "title"
        path = tmp_path / "track.mp3"
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, {})
        self._tick(app)

        app.start_processing()

        messagebox.showerror.assert_called_once()
        assert fake_thread.target is None

    def test_no_selection_warns(
        self, tmp_path: Path, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        self._tick(app)

        app.start_processing()

        messagebox.showwarning.assert_called_once()


class TestExecuteTagRequests:
    """Changed in 3.8.0: ticked requests run together on Execute (D52)."""

    @staticmethod
    def _select(
        app: Any, path: Path, values: dict[str, str | None] | None = None
    ) -> None:
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, values or {})

    def test_single_and_bulk_requests_run_in_one_apply_batch(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old", "genre": "Rock/Pop"})
        app.single_request_var.get.return_value = True
        app.bulk_request_var.get.return_value = True

        app.start_processing()

        edits, _dry, header = fake_thread.args
        assert [(edit.field, edit.value) for edit in edits] == [
            ("title", "New"),
            ("genre", "Rock; Pop"),
        ]
        assert (
            "Action: Single field edit: Title; Bulk operation: Normalize Slashes"
            in "".join(header)
        )
        assert fake_thread.target == app._run_apply

    def test_copy_fields_tick_queues_and_execute_starts_one_run(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from audio_suite_shared.tag_templates import TagTemplate

        _, filedialog = stubbed_dialogs
        app_module = _ui_app_module()
        filedialog.askopenfilename.return_value = "ref.flac"
        monkeypatch.setattr(
            app_module.simpledialog,
            "askstring",
            lambda *_args, **_kwargs: "title,artist,comment",
        )
        template = TagTemplate(
            name="ref", fields={"title": "Ref Title", "artist": "Ref Artist"}
        )
        monkeypatch.setattr(app_module, "template_from_file", lambda *_args: template)
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})

        assert app.copy_fields() is True

        assert fake_thread.target is None
        assert app._pending_copy is not None
        assert app._pending_copy[0] == Path("ref.flac")
        assert app.copy_request_var.set.call_args.args == (True,)

        # Copy fields uses the rows highlighted at Execute time, not at tick time.
        other = tmp_path / "other.mp3"
        self._select(app, other, {"title": "Other"})
        app.copy_request_var.get.return_value = True
        app.start_processing()

        edits, _dry, header = fake_thread.args
        assert [(edit.field, edit.value) for edit in edits] == [
            ("title", "Ref Title"),
            ("artist", "Ref Artist"),
        ]
        assert all(edit.path == other for edit in edits)
        assert "Copy fields from ref.flac" in "".join(header)
        assert ("Fields not in reference", "comment") in app._pending_extra_summary

    def test_template_request_queues_and_execute_starts_one_run(
        self,
        tmp_path: Path,
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from audio_suite_shared.tag_templates import TagTemplate

        app_module = _ui_app_module()
        saved = TagTemplate(
            name="Clean", fields={"title": "Clean Title", "custom:MOOD": "Calm"}
        )
        monkeypatch.setattr(app_module, "load_templates", lambda: {"Clean": saved})
        monkeypatch.setattr(
            app_module.simpledialog,
            "askstring",
            lambda *_args, **_kwargs: "Clean",
        )
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})

        assert app.templates() is True

        assert fake_thread.target is None
        assert app._pending_template is saved
        assert app.template_request_var.set.call_args.args == (True,)

        other = tmp_path / "other.mp3"
        self._select(app, other, {"title": "Other"})
        app.template_request_var.get.return_value = True
        app.start_processing()

        edits, _dry, header = fake_thread.args
        assert [(edit.field, edit.value) for edit in edits] == [
            ("title", "Clean Title"),
            ("custom:MOOD", "Calm"),
        ]
        assert all(edit.path == other for edit in edits)
        assert "Template: Clean" in "".join(header)

    def test_template_save_does_not_queue_a_request(
        self,
        tmp_path: Path,
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        app_module = _ui_app_module()
        saved_names: list[str] = []
        monkeypatch.setattr(app_module, "load_templates", lambda: {})
        monkeypatch.setattr(
            app_module.simpledialog,
            "askstring",
            lambda *_args, **_kwargs: "save:My Template",
        )
        monkeypatch.setattr(
            app_module.TagEditorApp,
            "save_selection_as_template",
            lambda _self, name: saved_names.append(name) or True,
        )
        app = _make_shell_app()
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "One"})

        assert app.templates() is False

        assert saved_names == ["My Template"]
        assert app._pending_template is None
        app.template_request_var.set.assert_called_with(False)
        assert fake_thread.target is None

    def test_lookup_adds_a_request_instead_of_writing(
        self, tmp_path: Path, fake_thread: MagicMock
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"artist": "Old"})
        candidate = MagicMock()
        candidate.provider = "musicbrainz"
        candidate.provider_id = "mbid-1"

        app._queue_lookup_candidate({"artist": "New Artist"}, candidate)

        assert fake_thread.target is None
        assert app.lookup_request_var.set.call_args.args == (True,)
        assert app._pending_lookup == (
            {"artist": "New Artist"},
            "musicbrainz",
            "mbid-1",
        )

        other = tmp_path / "other.mp3"
        self._select(app, other, {"artist": "Other"})
        app.lookup_request_var.get.return_value = True
        app.start_processing()

        edits, _dry, header = fake_thread.args
        assert edits == [FieldEdit(path=other, field="artist", value="New Artist")]
        assert "Lookup: musicbrainz mbid-1" in "".join(header)

    def test_a_ticked_request_without_its_choice_is_refused(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs
        app.folder_path.get.return_value = str(tmp_path)
        app.copy_request_var.get.return_value = True

        app.start_processing()

        messagebox.showerror.assert_called_once()
        assert "reference file" in messagebox.showerror.call_args.args[1]
        assert fake_thread.target is None

    def test_lookup_open_and_close_keep_summary_and_tick_in_step(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        app_module = _ui_app_module()
        panel = MagicMock()
        monkeypatch.setattr(app_module, "LookupPanel", lambda *_a, **_k: panel)
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"artist": "Old"})
        app.lookup_request_var.get.return_value = True

        assert app.lookup() is panel

        panel.bind.assert_called_once_with(
            "<Destroy>", app._on_lookup_panel_closed, add="+"
        )
        app.request_summary_var.set.assert_called_with("Ticked: lookup")
        assert fake_thread.target is None

        event = MagicMock()
        event.widget = panel
        app.lookup_request_var.get.return_value = False
        app._on_lookup_panel_closed(event)

        assert app._lookup_panel is None
        app.lookup_request_var.set.assert_called_with(False)
        app.request_summary_var.set.assert_called_with(
            "No tag requests ticked — EXECUTE runs a full scan."
        )

    def test_ticking_choice_boxes_calls_their_choosers(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        called: list[str] = []
        for name in ("copy_fields", "templates", "import_csv", "lookup"):
            monkeypatch.setattr(
                app, name, lambda name=name: called.append(name) or True
            )
        app.copy_request_var.get.return_value = True
        app._on_copy_fields_toggled()
        app.template_request_var.get.return_value = True
        app._on_templates_toggled()
        app.csv_request_var.get.return_value = True
        app._on_import_csv_toggled()
        app.lookup_request_var.get.return_value = True
        app._on_lookup_toggled()

        assert called == ["copy_fields", "templates", "import_csv", "lookup"]

    def test_unticking_requests_clears_pending_choices(self) -> None:
        app = _make_shell_app()
        app._pending_copy = (Path("ref.flac"), {"title": "Ref"}, ())
        app.copy_request_var.get.return_value = False
        app._on_copy_fields_toggled()
        assert app._pending_copy is None
        app.copy_request_var.set.assert_called_with(False)

        app._pending_template = MagicMock()
        app.template_request_var.get.return_value = False
        app._on_templates_toggled()
        assert app._pending_template is None
        app.template_request_var.set.assert_called_with(False)

        app._pending_csv = Path("edits.csv")
        app.csv_request_var.get.return_value = False
        app._on_import_csv_toggled()
        assert app._pending_csv is None
        app.csv_request_var.set.assert_called_with(False)

        app._pending_lookup = ({"artist": "A"}, "musicbrainz", "mbid-1")
        app.lookup_request_var.get.return_value = False
        app._on_lookup_toggled()
        assert app._pending_lookup is None
        app.lookup_request_var.set.assert_called_with(False)
        app.request_summary_var.set.assert_called_with(
            "No tag requests ticked — EXECUTE runs a full scan."
        )

    def test_cancelled_choice_prompts_untick_their_box(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        app_module = _ui_app_module()
        _, filedialog = stubbed_dialogs
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        self._select(app, path, {"title": "Old"})
        monkeypatch.setattr(
            app_module.simpledialog, "askstring", lambda *_a, **_k: None
        )

        app.template_request_var.get.return_value = True
        app._on_templates_toggled()
        assert app._pending_template is None
        app.template_request_var.set.assert_called_with(False)

        filedialog.askopenfilename.return_value = "ref.flac"
        app.copy_request_var.get.return_value = True
        app._on_copy_fields_toggled()
        assert app._pending_copy is None
        app.copy_request_var.set.assert_called_with(False)
        assert fake_thread.target is None


class TestCsvImportExport:
    def test_import_builds_the_plan_and_starts_the_run(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.askopenfilename.return_value = "edits.csv"
        plan = CsvImportPlan(
            edits=[FieldEdit(tmp_path / "a.mp3", "title", "New")],
            row_count=1,
            row_errors=["Row 2: file not found: gone.mp3"],
            ignored_columns=["cover"],
        )
        monkeypatch.setattr(_ui_app_module(), "build_import_plan", lambda *_args: plan)
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)

        assert app.import_csv() is True

        # Choosing the CSV queues the request; it does not start a write.
        assert app._pending_csv == Path("edits.csv")
        assert app.csv_request_var.set.call_args.args == (True,)
        assert fake_thread.target is None

        app.csv_request_var.get.return_value = True
        app.start_processing()

        edits, _dry, header = fake_thread.args
        assert edits == plan.edits
        assert "CSV import: edits.csv" in "".join(header)
        assert app._pending_extra_entries == (
            "[SKIPPED]   CSV row: Row 2: file not found: gone.mp3\n",
        )
        assert ("CSV rows read", "1") in app._pending_extra_summary
        assert ("Ignored columns", "cover") in app._pending_extra_summary

    def test_import_reports_row_errors_after_the_run(
        self, tmp_path: Path, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app = _make_shell_app()

        app._pending_warnings = ("Row 2: file not found: gone.mp3",)
        app._finish_apply(
            header=["header\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
            results=[],
            changed=1,
            written=1,
        )

        app._poll_ui_updates()
        messagebox.showwarning.assert_called_once()
        assert "gone.mp3" in messagebox.showwarning.call_args.args[1]

    def test_import_requires_a_directory(
        self, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs

        assert app.import_csv() is False

        messagebox.showerror.assert_called_once()
        app.csv_request_var.set.assert_called_with(False)

    def test_a_cancelled_import_does_nothing(
        self, stubbed_dialogs: tuple[MagicMock, MagicMock], fake_thread: MagicMock
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.askopenfilename.return_value = ""
        app = _make_shell_app()
        app.folder_path.get.return_value = "D:/Music"

        assert app.import_csv() is False

        assert fake_thread.target is None
        assert app._pending_csv is None
        app.csv_request_var.set.assert_called_with(False)

    def test_import_surfaces_a_plan_error(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        fake_thread: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from audio_suite_shared.exceptions import AudioSuiteError

        _, filedialog = stubbed_dialogs
        filedialog.askopenfilename.return_value = "edits.csv"

        def _fail(*_args: Any) -> None:
            raise AudioSuiteError("CSV must contain a file column.")

        monkeypatch.setattr(_ui_app_module(), "build_import_plan", _fail)
        messagebox, _ = stubbed_dialogs
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)

        assert app.import_csv() is True
        app.csv_request_var.get.return_value = True
        app.start_processing()

        messagebox.showerror.assert_called_once()
        assert fake_thread.target is None

    def test_export_writes_the_loaded_rows(
        self,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.asksaveasfilename.return_value = "out.csv"
        exporter = MagicMock(return_value=1)
        monkeypatch.setattr(_ui_app_module(), "export_csv", exporter)
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        path = tmp_path / "track.mp3"
        app._rows[str(path)] = (path, {"title": "One", "artist": None})

        app.export_csv()

        rows = exporter.call_args.args[0]
        assert rows[0].path == path
        assert rows[0].values["title"] == "One"
        assert exporter.call_args.args[2] == tmp_path

    def test_export_requires_a_loaded_grid(
        self, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        app = _make_shell_app()
        messagebox, _ = stubbed_dialogs

        app.export_csv()

        messagebox.showwarning.assert_called_once()


class TestGridInteraction:
    def test_selecting_one_row_fills_the_form(self, tmp_path: Path) -> None:
        app = _make_shell_app()
        path = tmp_path / "track.mp3"
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, {"title": "My Title"})

        app._on_tree_select(None)

        app.value_var.set.assert_called_once_with("My Title")
        app.clear_var.set.assert_called_once_with(False)

    def test_a_multi_row_selection_leaves_the_form_alone(self, tmp_path: Path) -> None:
        app = _make_shell_app()
        app.tree.selection.return_value = ("a", "b")

        app._on_tree_select(None)

        app.value_var.set.assert_not_called()

    def test_invalid_typed_field_clears_the_form_without_raising(
        self, tmp_path: Path
    ) -> None:
        app = _make_shell_app()
        app.field_var.get.return_value = "not_a_field"
        path = tmp_path / "track.mp3"
        app.tree.selection.return_value = (str(path),)
        app._rows[str(path)] = (path, {"title": "My Title"})

        app._on_tree_select(None)

        app.value_var.set.assert_called_once_with("")
        app.clear_var.set.assert_called_once_with(False)

    def test_fill_grid_shows_extended_columns_and_custom_summary(
        self, tmp_path: Path
    ) -> None:
        app = _make_shell_app()
        path = tmp_path / "track.flac"
        app._fill_grid(
            [
                TagRow(
                    path,
                    {
                        "title": "One",
                        "disc": "2/3",
                        "artwork": "data:image/jpeg;base64,AAAA",
                        "replaygain": "Track +2.34 dB; Album -1.50 dB",
                        "custom:MY_FIELD": "custom value",
                    },
                )
            ]
        )

        values = app.tree.insert.call_args.kwargs["values"]
        order = list(FIELD_LABELS)
        assert values[0] == "track.flac"
        assert values[1 + order.index("disc")] == "2/3"
        assert values[1 + order.index("artwork")] == "Embedded (image/jpeg)"
        assert values[-2] == "Track +2.34 dB; Album -1.50 dB"
        assert values[-1] == "MY_FIELD=custom value"
        assert app._rows[str(path)][1]["custom:MY_FIELD"] == "custom value"

    def test_copy_fields_picker_offers_every_taggable_container(
        self, stubbed_dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        """The reference picker follows the shared format matrix, WMA included."""
        _, filedialog = stubbed_dialogs
        filedialog.askopenfilename.return_value = ""
        app = _make_shell_app()
        app.tree.selection.return_value = ("a",)
        app._rows = {"a": (Path("a.mp3"), {})}

        assert app.copy_fields() is False

        filetypes = filedialog.askopenfilename.call_args.kwargs["filetypes"]
        pattern = next(
            pattern for label, pattern in filetypes if label == "Audio files"
        )
        expected = {
            f"*{extension}"
            for extension, capability in FORMAT_MATRIX.items()
            if capability.tag_writable
        }
        assert set(pattern.split()) == expected
        assert "*.wma" in expected

    def test_updating_a_row_refreshes_the_model_and_the_tree(
        self, tmp_path: Path
    ) -> None:
        app = _make_shell_app()
        path = tmp_path / "track.mp3"
        values: dict[str, str | None] = {"title": "Old"}
        app._rows[str(path)] = (path, values)

        app._update_row(
            EditResult(
                path=path,
                field="title",
                old_value="Old",
                new_value="New",
                changed=True,
                written=True,
            )
        )

        assert values["title"] == "New"
        app.tree.set.assert_called_once_with(str(path), "title", "New")

    def test_updating_an_unknown_row_is_a_no_op(self, tmp_path: Path) -> None:
        app = _make_shell_app()

        app._update_row(
            EditResult(
                path=tmp_path / "missing.mp3",
                field="title",
                old_value=None,
                new_value="New",
                changed=True,
                written=True,
            )
        )

        app.tree.set.assert_not_called()


class TestCompletionSeam:
    """The processor's completion payload lands on this window's handler."""

    @staticmethod
    def _complete(app: Any, tmp_path: Path, **overrides: Any) -> None:
        payload: dict[str, Any] = {
            "header": ["header\n"],
            "total": 4,
            "processed": 4,
            "skipped": 1,
            "errors": 0,
            "duration_secs": 65.0,
            "log_entries": ["[WRITTEN] a.mp3: title 'Old' -> 'New'\n"],
            "results": [],
            "changed": 3,
            "written": 3,
        }
        payload.update(overrides)
        app._log_path = str(tmp_path / "report.txt")
        app._finish_apply(**payload)
        app._poll_ui_updates()
        # The poller renders the finish; the shell marshals its Results-tab
        # writes, which a MagicMock root records rather than runs.
        _run_scheduled(app, "_render_completion")

    def test_the_results_panel_reports_the_shared_counters(
        self, tmp_path: Path
    ) -> None:
        app = _make_shell_app()

        self._complete(app, tmp_path)

        summary = str(app.summary_label.config.call_args.kwargs["text"])
        for fragment in ("4", "3", "1", "Files changed", "Tag edits"):
            assert fragment in summary, summary
        app.time_label.config.assert_called_once_with(text="Total Time: 01:05")

    def test_the_mode_decides_the_completion_caption(self, tmp_path: Path) -> None:
        app = _make_shell_app()
        app._run_mode = "Dry Run"

        self._complete(app, tmp_path)

        assert app.completion_label.config.call_args.kwargs["text"] == (
            "Apply Complete!"
        )

    def test_auto_end_closes_the_window(self, tmp_path: Path) -> None:
        """A driven batch blocks on this process, so Auto End must exit."""
        app = _make_shell_app()
        app.auto_end = True

        self._complete(app, tmp_path)

        app.root.after.assert_any_call(2000, app.root.destroy)

    def test_an_unknown_field_does_not_abort_the_completion(
        self, tmp_path: Path
    ) -> None:
        """A processor field the handler ignores must never raise."""
        app = _make_shell_app()

        self._complete(app, tmp_path, plugin_updates=3)

        assert (tmp_path / "report.txt").is_file(), "the completion never ran"

    def test_the_real_run_drives_the_bound_handler(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The processor's own run reaches this window's handlers end to end."""
        from tag_editor.core.processor import run_apply

        monkeypatch.setattr(
            "tag_editor.core.processor.read_editable_tags",
            lambda _path: {"title": "Old"},
        )
        app = _make_shell_app()
        app._run_mode = "Dry Run"
        app._run_folder = str(tmp_path)
        app.folder_path.get.return_value = str(tmp_path)
        app._log_path = str(tmp_path / "tag_editor_dry_run_log.txt")
        path = tmp_path / "a.mp3"
        path.write_bytes(b"x")

        run_apply(
            [FieldEdit(path=path, field="title", value="New")],
            is_dry_run=True,
            on_progress=app._on_progress,
            on_complete=lambda **kw: app._finish_apply(header=["header\n"], **kw),
            on_error=app._on_error,
            processor=app.processor,
        )
        app._poll_ui_updates()

        text = (tmp_path / "tag_editor_dry_run_log.txt").read_text(encoding="utf-8")
        assert "header" in text
        assert "[WOULD WRITE] a.mp3: title 'Old' -> 'New'" in text
        assert "SUMMARY:" in text
        assert "Tag edits: 1 planned, 0 written" in text


class TestQueuedUiUpdates:
    """A run's thread queues its widget writes; the Tk poller applies them.

    The load walk and every apply run are raw ``threading.Thread`` workers, so
    they must not call ``root.after`` or touch a widget (AGENTS.md): every
    callback the processor publishes is a queue message.
    """

    @staticmethod
    def _app() -> Any:
        app = object.__new__(_ui_app_module().TagEditorApp)
        app.root = MagicMock()
        app._ui_updates = SimpleQueue()
        app._run_thread = None
        app.stats_label = MagicMock()
        app.progress = MagicMock()
        app.file_listbox = MagicMock()
        app.start_btn = MagicMock()
        app.stop_btn = MagicMock()
        app.tree = MagicMock()
        app.summary_label = MagicMock()
        app.completion_label = MagicMock()
        app.time_label = MagicMock()
        app.notebook = MagicMock()
        app.results_frame = MagicMock()
        app.overall_status = MagicMock()
        app._rows = {}
        app._run_mode = "Dry Run"
        app._run_folder = "D:/music"
        app.auto_end = False
        return app

    def test_a_progress_tick_is_queued_not_written(self) -> None:
        app = self._app()

        app._on_progress(4, 10, 2, 1, "song.flac")

        app.root.after.assert_not_called()
        app.stats_label.config.assert_not_called()
        assert app._ui_updates.get_nowait() == ("progress", 4, 10, 2, 1, "song.flac")

    def test_a_run_error_is_queued_not_raised(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dialogs = MagicMock()
        monkeypatch.setattr(suite_app, "messagebox", dialogs)
        app = self._app()

        app._on_error("Not a directory: D:/music")

        app.root.after.assert_not_called()
        dialogs.showerror.assert_not_called()
        assert app._ui_updates.get_nowait() == ("error", "Not a directory: D:/music")

    def test_the_poller_writes_the_queued_tick(self) -> None:
        app = self._app()
        app._on_progress(4, 10, 2, 1, "song.flac")

        app._poll_ui_updates()

        assert app.stats_label.config.call_args.kwargs["text"] == (
            "Processed: 4 | Skipped: 2 | Errors: 1"
        )
        assert app.file_listbox.insert.call_args.args[1] == "song.flac"
        # The run's thread is gone, so the poller stops instead of rescheduling.
        app.root.after.assert_not_called()

    def test_the_poller_writes_the_queued_completion(self) -> None:
        app = self._app()
        app._ui_updates.put(
            ("complete", 7, 7, 0, 0, 65.0, (("Tag edits", "2 planned, 1 written"),))
        )

        app._poll_ui_updates()

        text = app.summary_label.config.call_args.kwargs["text"]
        assert text.startswith("Total: 7 files")
        assert "Tag edits: 2 planned, 1 written" in text
        assert app.stop_btn.config.call_args.kwargs["state"] == tkinter.DISABLED
        # ``render_completion`` records the run's folder for Open Folder.
        assert app._out_dir == "D:/music"

    def test_the_poller_fills_the_grid_from_a_queued_scan(self) -> None:
        app = self._app()
        row = TagRow(path=Path("a.mp3"), values={"title": "One"})
        app._ui_updates.put(("grid", [row]))

        app._poll_ui_updates()

        app.tree.insert.assert_called_once()
        assert app._rows[str(row.path)][1]["title"] == "One"

    def test_the_poller_raises_a_queued_error_on_the_tk_thread(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dialogs = MagicMock()
        monkeypatch.setattr(suite_app, "messagebox", dialogs)
        app = self._app()
        app._on_error("Not a directory: D:/music")

        app._poll_ui_updates()

        dialogs.showerror.assert_called_once_with("Error", "Not a directory: D:/music")
        app.start_btn.config.assert_called_once_with(state="normal")
        app.stop_btn.config.assert_called_once_with(state=tkinter.DISABLED)

    def test_the_poller_keeps_polling_while_the_run_thread_lives(self) -> None:
        app = self._app()
        app._run_thread = MagicMock()
        app._run_thread.is_alive.return_value = True

        app._poll_ui_updates()

        app.root.after.assert_called_once_with(DEFAULT_POLL_MS, app._poll_ui_updates)

    def test_a_run_builds_its_queue_and_starts_the_poller(
        self, tmp_path: Path, stubbed_dialogs, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        thread = MagicMock()
        monkeypatch.setattr(suite_app, "threading", MagicMock(Thread=thread))

        app.start_processing()

        assert isinstance(app._ui_updates, SimpleQueue)
        assert app._run_thread is thread.return_value
        app.root.after.assert_called_once_with(DEFAULT_POLL_MS, app._poll_ui_updates)


# Changed in 3.4.0: both Stop buttons reach the load walk and apply runs.
class TestStopButtons:
    def test_processing_tab_stop_button_is_enabled_for_a_run(self) -> None:
        app = _make_shell_app()
        app.stop_button = MagicMock()

        app._prepare_run("Scanning library...")

        app.stop_button.config.assert_called_with(state=tkinter.NORMAL, text="Stop")

    def test_setup_stop_sets_both_stop_signals_and_a_start_clears_them(
        self, tmp_path: Path, fake_thread
    ) -> None:
        from audio_suite_shared.run_stop import clear_stop, stop_requested

        app = _make_shell_app()
        clear_stop()
        try:
            app.stop_processing()
            assert app.processor._stop_requested is True
            assert stop_requested() is True

            app.folder_path.get.return_value = str(tmp_path)
            app.start_processing()
            assert app.processor._stop_requested is False
            assert stop_requested() is False
        finally:
            clear_stop()


class TestInPlaceFlow:
    """Changed in 3.8.0: the Library Grid fills in place inside Setup (D51)."""

    def test_open_starts_a_quick_read_when_last_folder_has_files(
        self, tmp_path: Path, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import suite_config

        (tmp_path / "a.mp3").write_bytes(b"x")
        monkeypatch.setattr(suite_config, "load_last_directory", lambda: str(tmp_path))
        app_module = _ui_app_module()
        started: list[tuple[Any, tuple[Any, ...]]] = []
        monkeypatch.setattr(
            app_module.TagEditorApp,
            "_start_worker",
            lambda self, target, args: started.append((target, args)),
        )

        app = app_module.TagEditorApp(app_root)

        assert len(started) == 1
        assert started[0][0] == app._run_quick_read
        assert started[0][1][0] == str(tmp_path)
        assert app._run_kind == "quick"
        assert app.notebook.index(app.notebook.select()) == 0
        assert str(app.start_btn.cget("state")) == "normal"
        assert str(app.stop_btn.cget("state")) == "normal"

    @pytest.mark.parametrize("kind", ["empty", "missing"])
    def test_open_skips_the_quick_read_without_files(
        self, tmp_path: Path, app_root, monkeypatch: pytest.MonkeyPatch, kind: str
    ) -> None:
        from audio_suite_shared import suite_config

        folder = tmp_path / "empty"
        if kind == "empty":
            folder.mkdir()
        else:
            folder = tmp_path / "missing"
        monkeypatch.setattr(suite_config, "load_last_directory", lambda: str(folder))
        app_module = _ui_app_module()
        started: list[Any] = []
        monkeypatch.setattr(
            app_module.TagEditorApp,
            "_start_worker",
            lambda self, target, args: started.append(target),
        )

        app_module.TagEditorApp(app_root)

        assert started == []

    def test_driver_auto_start_suppresses_the_open_quick_read(
        self, tmp_path: Path, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import suite_config

        (tmp_path / "a.mp3").write_bytes(b"x")
        app_module = _ui_app_module()
        args = _neutral_args(folder_path=str(tmp_path), auto_start=True)
        monkeypatch.setattr(app_module.cli_args, "parse", lambda: args)
        monkeypatch.setattr(suite_config, "load_last_directory", lambda: "")
        after = MagicMock()
        monkeypatch.setattr(app_root, "after", after)
        started: list[Any] = []
        monkeypatch.setattr(
            app_module.TagEditorApp,
            "_start_worker",
            lambda self, target, args: started.append(target),
        )

        built = app_module.TagEditorApp(app_root)
        # Undo the patched ``after`` before the fixture tears the window down.
        monkeypatch.undo()

        assert started == []
        assert built._auto_start_scheduled is True
        assert any(call.args and call.args[0] == 1500 for call in after.call_args_list)

    def test_browse_starts_a_quick_read_for_a_new_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        previous = tmp_path / "old"
        previous.mkdir()
        chosen = tmp_path / "new"
        chosen.mkdir()
        (chosen / "a.mp3").write_bytes(b"x")
        app.folder_path.get.return_value = str(previous)

        def _choose(**_kwargs: Any) -> None:
            app.folder_path.get.return_value = str(chosen)

        monkeypatch.setattr(app, "_browse_folder_standard", _choose)
        monkeypatch.setattr(app, "_start_quick_read", MagicMock())

        app._browse_folder()

        app._start_quick_read.assert_called_once_with()

    def test_committing_the_entry_quick_reads_only_a_changed_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        monkeypatch.setattr(app, "_start_quick_read", MagicMock())

        app._quick_read_folder = str(tmp_path)
        app._on_source_entry_committed()
        app._start_quick_read.assert_not_called()

        app._quick_read_folder = ""
        app._on_source_entry_committed()
        app._start_quick_read.assert_called_once_with()

    def test_the_tag_panel_has_its_own_scroll_area_in_setup(
        self, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import suite_config

        monkeypatch.setattr(suite_config, "load_last_directory", lambda: "")
        app = _ui_app_module().TagEditorApp(app_root)

        assert app.tree.master is app.grid_panel
        assert app.grid_panel.master is app._setup_frame
        assert app._setup_frame.master is app.setup_frame
        assert str(app.grid_panel.cget("text")) == "Library Grid"
        assert app.grid_status_label.master is app.grid_panel
        assert str(app.grid_status_label.cget("textvariable")) == str(app.grid_status)
        assert app.grid_status.get() == "No tags loaded yet."
        scrollbars = [
            child
            for child in app.grid_panel.winfo_children()
            if isinstance(child, ttk.Scrollbar)
        ]
        assert {str(bar.cget("orient")) for bar in scrollbars} == {
            "vertical",
            "horizontal",
        }
        assert int(app.grid_panel.pack_info()["expand"]) == 1
        assert int(app.tree.cget("height")) == 8

    def test_back_to_setup_button_is_click_only(
        self, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import suite_config

        monkeypatch.setattr(suite_config, "load_last_directory", lambda: "")
        app = _ui_app_module().TagEditorApp(app_root)
        app.notebook.select(app.results_frame)
        buttons = [
            button
            for button in _widgets(app_root, tkinter.Button)
            if button.cget("text") == "Back to Setup"
        ]

        assert len(buttons) == 1
        assert buttons[0].master is app.summary_label.master
        assert app.notebook.select() == str(app.results_frame)
        # Refreshing the Results tab without showing it moves nothing.
        app._render_completion(1.0, False)
        assert app.notebook.select() == str(app.results_frame)
        buttons[0].invoke()
        assert app.notebook.select() == str(app.setup_frame)

    def test_tabs_stay_clickable_and_no_auto_switch_during_a_scan(
        self, tmp_path: Path, app_root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import suite_config

        (tmp_path / "a.mp3").write_bytes(b"x")
        monkeypatch.setattr(suite_config, "load_last_directory", lambda: "")
        app = _ui_app_module().TagEditorApp(app_root)
        monkeypatch.setattr(app, "_start_worker", lambda target, args: None)
        app.folder_path.set(str(tmp_path))

        app.start_processing()

        assert app._run_in_flight is True
        assert app.notebook.select() == str(app.setup_frame)
        for frame in (app.processing_frame, app.results_frame, app.setup_frame):
            assert str(app.notebook.tab(frame, "state")) == "normal"
            app.notebook.select(frame)
            assert app.notebook.select() == str(frame)

    def test_a_quick_read_fills_the_grid_without_touching_results(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        for name in ("a.mp3", "b.mp3"):
            (tmp_path / name).write_bytes(b"x")
        (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
        monkeypatch.setattr(
            "tag_editor.core.processor.read_editor_fields",
            lambda path: {"title": Path(path).stem},
        )
        processor = TagEditorProcessor()
        app._run_kind = "quick"

        app._run_quick_read(str(tmp_path), processor)
        app._poll_ui_updates()

        assert set(app._rows) == {str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3")}
        assert app.tree.insert.call_count == 2
        assert app.grid_status.set.call_args.args[0] == "Loaded 2 audio file(s)"
        assert app.overall_status.set.call_args.args[0] == "Loaded 2 audio file(s)"
        app.notebook.select.assert_not_called()
        app.summary_label.config.assert_not_called()
        app.stop_btn.config.assert_called_with(state=tkinter.DISABLED)

    def test_a_scan_page_is_appended_without_clearing_the_grid(self) -> None:
        app = _make_shell_app()
        row1 = TagRow(path=Path("a.mp3"), values={"title": "A"})
        row2 = TagRow(path=Path("b.mp3"), values={"title": "B"})

        app._on_scan_page(rows=[row1], processed=1, total=2)
        app._poll_ui_updates()
        app._on_scan_page(rows=[row2], processed=2, total=2)
        app._poll_ui_updates()

        assert set(app._rows) == {"a.mp3", "b.mp3"}
        assert app.tree.insert.call_count == 2
        app.tree.delete.assert_not_called()

    def test_stop_ends_a_quick_read_and_reports_the_rows_read(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_shell_app()
        for name in ("a.mp3", "b.mp3", "c.mp3"):
            (tmp_path / name).write_bytes(b"x")
        processor = TagEditorProcessor()
        calls: list[str] = []

        def _read(path: Path) -> dict[str, str]:
            calls.append(str(path))
            if len(calls) == 1:
                processor.stop()
            return {"title": Path(path).stem}

        monkeypatch.setattr("tag_editor.core.processor.read_editor_fields", _read)
        app._run_kind = "quick"

        app._run_quick_read(str(tmp_path), processor)
        app._poll_ui_updates()

        assert len(app._rows) == 1
        assert (
            app.grid_status.set.call_args.args[0] == "Reading stopped after 1 file(s)."
        )

    def test_a_full_scan_refreshes_results_without_selecting_the_tab(
        self, tmp_path: Path
    ) -> None:
        app = _make_shell_app()
        app._run_kind = "scan"
        app._run_folder = str(tmp_path)
        app._log_path = str(tmp_path / "tag_editor_scan_log.txt")
        rows = [TagRow(path=Path("a.mp3"), values={"title": "A"})]

        app._finish_scan(
            header=["header\n"],
            total=2,
            processed=2,
            skipped=1,
            errors=0,
            duration_secs=3.0,
            log_entries=["[READ] a.mp3\n"],
            rows=rows,
        )
        app._poll_ui_updates()
        _run_scheduled(app, "_render_completion")

        app.notebook.select.assert_not_called()
        app.completion_label.config.assert_called_with(text="Run Complete!")
        assert app.grid_status.set.call_args.args[0] == "Loaded 1 audio file(s)"
        assert (tmp_path / "tag_editor_scan_log.txt").is_file()
        app.tree.insert.assert_not_called()

    def test_an_apply_completion_still_selects_results(self, tmp_path: Path) -> None:
        app = _make_shell_app()
        app._run_kind = "apply"
        app._run_mode = "Dry Run"
        app._run_folder = str(tmp_path)
        app._log_path = str(tmp_path / "tag_editor_dry_run_log.txt")

        app._finish_apply(
            header=["header\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=["[WOULD WRITE] a.mp3\n"],
            results=[],
            changed=1,
            written=0,
        )
        app._poll_ui_updates()
        _run_scheduled(app, "_render_completion")

        app.notebook.select.assert_called_once_with("results-tab")

    def test_a_quick_read_leaves_the_scan_button_enabled(self) -> None:
        app = _make_shell_app()

        app._prepare_run("Reading tags...", quick=True)

        app.start_btn.config.assert_not_called()
        app.notebook.select.assert_not_called()
        app.stop_btn.config.assert_called_with(state=tkinter.NORMAL)

    def test_a_second_run_waits_for_the_run_in_flight(self) -> None:
        from audio_suite_shared.run_stop import clear_stop, stop_requested

        app = _make_shell_app()
        clear_stop()
        try:
            app._run_in_flight = True
            started: list[str] = []

            def _queued() -> None:
                started.append("queued")

            app._launch_or_queue(_queued)

            assert app._queued_worker is _queued
            assert started == []
            app.root.after.assert_called_with(50, app._start_queued_when_idle)
            assert app.processor._stop_requested is True
            assert stop_requested() is True

            # The in-flight run finishes, then the waiter starts the queue.
            app._run_in_flight = False
            app._run_thread = None
            app._start_queued_when_idle()

            assert started == ["queued"]
            assert app._queued_worker is None
            assert app._run_in_flight is True
        finally:
            clear_stop()

    def test_stop_cancels_a_queued_run(self) -> None:
        from audio_suite_shared.run_stop import clear_stop

        app = _make_shell_app()
        clear_stop()
        try:
            app._queued_worker = lambda: pytest.fail("the queued run must not start")
            app._run_in_flight = True

            app.stop_processing()

            assert app._queued_worker is None
            assert app.processor._stop_requested is True
            app._run_in_flight = False
            app._start_queued_when_idle()
        finally:
            clear_stop()
