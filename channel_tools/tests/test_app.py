# Changed in 3.5.1: the Setup-tab Guide link lock moves here from test_setup_tab.py.
# Changed in 3.2.0: the recursive scope's save and worker hand-off (REC-2).
# Changed in 2.7.0: a driver launch runs only when Auto Start asked (F-E6).
"""The window's non-display half: settings, and the three callback seams.

The app is built with ``object.__new__`` and mock variables, so no real display
is needed; the widget wiring itself is exercised by the shared shell contract.

Changed in 2.5.0: new file (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E6).
"""

from __future__ import annotations

import queue
import sys
import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import channel_ops
from audio_suite_shared.exceptions import AudioConfigValueError
from channel_tools.app import ChannelToolsApp
from channel_tools.core.models import ChannelSettings
from channel_tools.core.parameters import OPERATION_LABELS
from channel_tools.core.processor import run_channels
from tests.quick_help import guide_link_pairs, iter_widgets
from tests.tk_cleanup import destroy_tk_tree


def _var(value: Any) -> MagicMock:
    var = MagicMock()
    var.get.return_value = value
    return var


def _app(
    *,
    operation: str | None = None,
    width: str = "100",
    channel: str = "Left",
    invert: str = "Both sides",
) -> ChannelToolsApp:
    app = object.__new__(ChannelToolsApp)
    label = operation or next(iter(OPERATION_LABELS))
    app.operation_label = _var(label)
    app.width_percent = _var(width)
    app.channel_label = _var(channel)
    app.invert_label = _var(invert)
    app._events = queue.SimpleQueue()
    app.recursive = _var(False)
    return app


class TestSettings:
    """The combobox labels resolve to the shared operation ids."""

    def test_labels_map_onto_the_shared_ids(self) -> None:
        settings = _app()._settings()
        label = next(iter(OPERATION_LABELS))
        assert settings.operation == OPERATION_LABELS[label]

    def test_the_width_is_read_as_a_number(self) -> None:
        app = _app(
            operation="Stereo width (scale the side signal, then decode)", width="50"
        )
        assert app._settings().width_percent == 50.0

    def test_a_non_numeric_width_is_refused(self) -> None:
        with pytest.raises(ValueError):
            _app(width="wide")._settings()

    def test_a_width_out_of_range_is_refused(self) -> None:
        app = _app(
            operation="Stereo width (scale the side signal, then decode)",
            width="900",
        )
        with pytest.raises(AudioConfigValueError, match="Stereo width"):
            app._settings()

    def test_the_channel_and_invert_labels_resolve(self) -> None:
        app = _app(
            operation="Dual mono (one channel copied to both)",
            channel="Right",
            invert="Left only",
        )
        settings = app._settings()
        assert settings.source_channel == "right"
        assert settings.invert_target == "left"


class TestCompletionPayloads:
    """A payload with extra fields is absorbed, and its extras survive."""

    def test_the_completion_payload_keeps_the_tools_fields(self) -> None:
        app = _app()
        app._on_complete(
            total=2,
            processed=2,
            skipped=1,
            errors=0,
            duration_secs=0.5,
            succeeded=1,
            report="report.txt",
            rule="mono sum: 0.5 x (L + R)",
        )
        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["total"] == 2
        assert payload["succeeded"] == 1
        assert payload["report"] == "report.txt"

    def test_progress_and_error_payloads_cross_the_queue(self) -> None:
        app = _app()
        app._on_progress(
            processed=1,
            total=3,
            succeeded=1,
            skipped=0,
            errors=0,
            display_text="[FIXED] song.wav",
        )
        app._on_error("the folder does not exist")
        assert app._events.get_nowait()[0] == "progress"
        kind, message = app._events.get_nowait()
        assert kind == "error"
        assert message == "the folder does not exist"


class TestCompletionSeam:
    """The real ``run_channels`` publishes into the handler the window binds."""

    def test_the_published_payload_reaches_the_queued_completion(
        self, tmp_path: Path
    ) -> None:
        from pydub import AudioSegment
        from pydub.generators import Sine

        left = Sine(440).to_audio_segment(duration=200, volume=-10)
        right = Sine(220).to_audio_segment(duration=200, volume=-10)
        AudioSegment.from_mono_audiosegments(left, right).export(
            str(tmp_path / "song.wav"), format="wav"
        )
        app = _app()
        run_channels(
            str(tmp_path),
            settings=ChannelSettings(),
            dry_run=False,
            on_complete=app._on_complete,
        )
        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["total"] == 1
        assert payload["succeeded"] == 1
        assert payload["report"].endswith("channel_tools_sync_log.txt")


class TestOperationTable:
    """The combobox lists every shared operation exactly once."""

    def test_every_operation_has_one_label(self) -> None:
        assert set(OPERATION_LABELS.values()) == set(channel_ops.OPERATION_IDS)
        assert len(OPERATION_LABELS) == len(channel_ops.OPERATIONS)


class TestAutoStartHandshake:
    """A driver launch runs only when its Auto Start asked it to (F-E6)."""

    def test_parse_reads_the_start_flags(self, tmp_path: Path) -> None:
        from channel_tools.utils.cli_args import parse

        folder = str(tmp_path)
        assert parse(["prog", folder, "--no-start"]).auto_start is False
        assert parse(["prog", folder, "--start"]).auto_start is True

    def _app(
        self, folder: str, *, from_driver: bool, auto_start: bool
    ) -> ChannelToolsApp:
        app = object.__new__(ChannelToolsApp)
        setattr(app, "folder_path", MagicMock())
        app.folder_path.get.return_value = folder
        app._launched_from_driver = from_driver
        app._auto_start = auto_start
        return app

    def test_a_driver_launch_without_auto_start_waits(self) -> None:
        app = self._app("D:/music", from_driver=True, auto_start=False)

        assert app._should_auto_run() is False

    def test_a_driver_launch_with_auto_start_runs(self) -> None:
        app = self._app("D:/music", from_driver=True, auto_start=True)

        assert app._should_auto_run() is True

    def test_a_standalone_launch_never_runs_by_itself(self) -> None:
        app = self._app("D:/music", from_driver=False, auto_start=True)

        assert app._should_auto_run() is False

    def test_an_empty_folder_never_runs(self) -> None:
        app = self._app("", from_driver=True, auto_start=True)

        assert app._should_auto_run() is False

    def _main_kwargs(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        flag: str,
    ) -> dict[str, Any]:
        import audio_suite_shared.styles as styles_module
        import channel_tools.app as module

        folder = str(tmp_path)
        captured: dict[str, Any] = {}

        class _FakeApp:
            def __init__(self, root: object, **kwargs: Any) -> None:
                captured.update(kwargs)

        monkeypatch.setattr(module, "ChannelToolsApp", _FakeApp)
        monkeypatch.setattr(
            module,
            "parse_cli_args",
            lambda parse: parse(["prog", folder, flag]),
        )
        monkeypatch.setattr(module.tk, "Tk", lambda: MagicMock())
        monkeypatch.setattr(styles_module, "bootstrap_theme", lambda: None)

        module.main()
        return captured

    def test_main_forwards_no_start(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        kwargs = self._main_kwargs(monkeypatch, tmp_path, "--no-start")

        assert kwargs["auto_start"] is False

    def test_main_forwards_start(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        kwargs = self._main_kwargs(monkeypatch, tmp_path, "--start")

        assert kwargs["auto_start"] is True


class TestRecursiveScope:
    """The scope is saved and handed to the worker thread (REC-2)."""

    def test_the_worker_forwards_the_scope(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import channel_tools.app as module

        app = _app()
        seen: dict[str, Any] = {}
        monkeypatch.setattr(
            module,
            "run_channels",
            lambda folder, **kwargs: seen.update(kwargs),
        )
        from channel_tools.core.models import ChannelSettings

        app._worker(str(tmp_path), ChannelSettings(), True, False)
        assert seen["recursive"] is False

    def test_start_does_not_save_and_forwards_the_scope(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import channel_tools.app as module

        app = _app()
        app.folder_path = _var(str(tmp_path))
        app.run_mode = _var("Live Update")
        app.recursive = _var(True)
        app.start_btn = MagicMock()
        app.progress = MagicMock()
        app.stats_label = MagicMock()
        app._thread = None
        app._settings = MagicMock(return_value=ChannelSettings())
        app._refresh_rule = MagicMock()
        app._poll_events = MagicMock()
        saved = MagicMock()
        monkeypatch.setattr(module.config, "save_operation", MagicMock())
        monkeypatch.setattr(module.config, "save_recursive", saved)
        monkeypatch.setattr(module.config, "save_width", MagicMock())
        monkeypatch.setattr(module.config, "save_source_channel", MagicMock())
        monkeypatch.setattr(module.config, "save_invert_target", MagicMock())
        thread = MagicMock()
        monkeypatch.setattr(module.threading, "Thread", thread)

        app._start_channels()

        saved.assert_not_called()
        assert thread.call_args.kwargs["args"][-1] is True


# Changed in 3.4.0: the GUI run records its undo batch for Undo This Run.
class TestUndoThisRun:
    """The window runs inside an undo batch and remembers the baseline."""

    def test_worker_opens_and_closes_a_channel_tools_batch(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import channel_tools.app as module
        from audio_suite_shared.batch_undo import get_active_batch_id
        from channel_tools.core.models import ChannelSettings

        app = _app()
        seen: dict[str, Any] = {}
        monkeypatch.setattr(
            module,
            "run_channels",
            lambda folder, **kwargs: seen.setdefault("batch", get_active_batch_id()),
        )
        app._worker(str(tmp_path), ChannelSettings(), False, False)
        assert seen["batch"]
        assert get_active_batch_id() is None

    def test_start_records_the_undo_baseline(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import channel_tools.app as module
        from channel_tools.core.models import ChannelSettings

        app = _app()
        app.folder_path = _var(str(tmp_path))
        app.run_mode = _var("Live Update")
        app.start_btn = MagicMock()
        app.progress = MagicMock()
        app.stats_label = MagicMock()
        app._thread = None
        app._settings = MagicMock(return_value=ChannelSettings())
        app._refresh_rule = MagicMock()
        app._poll_events = MagicMock()
        app._record_undo_baseline = MagicMock()
        monkeypatch.setattr(module.config, "save_operation", MagicMock())
        monkeypatch.setattr(module.config, "save_recursive", MagicMock())
        monkeypatch.setattr(module.config, "save_width", MagicMock())
        monkeypatch.setattr(module.config, "save_source_channel", MagicMock())
        monkeypatch.setattr(module.config, "save_invert_target", MagicMock())
        thread = MagicMock()
        monkeypatch.setattr(module.threading, "Thread", thread)

        app._start_channels()

        app._record_undo_baseline.assert_called_once()
        assert app._undo_batch_id is None


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


class TestGuideLinks:
    def test_in_place_rules_explanation_is_a_guide_link(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["channel_tools"])
        monkeypatch.setattr(
            "channel_tools.app.suite_config.load_last_directory", lambda: ""
        )
        ChannelToolsApp(app_root, operation="mono_mean", recursive=False)
        widgets = list(iter_widgets(app_root))
        assert ("channel_tools.setup.intro", "Guide: In-place rules") in (
            guide_link_pairs(app_root)
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("rewritten in place through the shared" in t for t in texts)


class TestSetupRows:
    """Changed in 4.1.0: the Setup rows come from one shared definition."""

    @staticmethod
    def _build(app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch, **kwargs: Any):
        monkeypatch.setattr(sys, "argv", ["channel_tools"])
        return ChannelToolsApp(app_root, **kwargs)

    @staticmethod
    def _labels(app_root: tk.Tk) -> list[str]:
        return [
            str(widget.cget("text"))
            for widget in iter_widgets(app_root)
            if isinstance(widget, tk.Label)
        ]

    @staticmethod
    def _combo(app_root: tk.Tk, label: str) -> Any:
        from tkinter import ttk

        for widget in iter_widgets(app_root):
            if isinstance(widget, ttk.Combobox):
                row = widget.master
                texts = [
                    str(child.cget("text"))
                    for child in row.winfo_children()
                    if isinstance(child, tk.Label)
                ]
                if label in texts:
                    return widget
        raise AssertionError(f"no combobox under label {label!r}")

    def test_the_rows_use_the_canonical_labels_in_order(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._build(
            app_root,
            monkeypatch,
            operation="mono_mean",
            width="100",
            source_channel="left",
            invert_target="both",
            recursive=False,
        )
        labels = self._labels(app_root)
        expected = [
            "Operation:",
            "Width (percent):",
            "Dual-mono source:",
            "Invert target:",
        ]
        positions = [labels.index(label) for label in expected]
        assert positions == sorted(positions)
        for old in (
            "Channel rule:",
            "Width % (stereo width):",
            "Source / invert side:",
        ):
            assert old not in labels

    def test_each_choice_lists_the_canonical_display_labels(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tkinter import ttk

        self._build(
            app_root,
            monkeypatch,
            operation="mono_mean",
            width="100",
            source_channel="left",
            invert_target="both",
            recursive=False,
        )
        operation = self._combo(app_root, "Operation:")
        assert tuple(operation.cget("values")) == tuple(OPERATION_LABELS)
        assert operation.get() == next(iter(OPERATION_LABELS))
        source = self._combo(app_root, "Dual-mono source:")
        assert tuple(source.cget("values")) == ("Left", "Right")
        assert source.get() == "Left"
        invert = self._combo(app_root, "Invert target:")
        assert tuple(invert.cget("values")) == (
            "Both sides",
            "Left only",
            "Right only",
        )
        assert invert.get() == "Both sides"
        scales = [
            widget
            for widget in iter_widgets(app_root)
            if isinstance(widget, ttk.Combobox) is False
            and isinstance(widget, tk.Scale)
        ]
        assert len(scales) == 1
        assert float(scales[0].cget("from")) == 0.0
        assert float(scales[0].cget("to")) == 400.0
        assert float(scales[0].cget("resolution")) == 5.0

    def test_a_driver_prefill_shows_labels_and_runs_the_stored_ids(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = self._build(
            app_root,
            monkeypatch,
            operation="invert_phase",
            width="150",
            source_channel="right",
            invert_target="left",
            recursive=False,
        )
        assert app._settings().operation == "invert_phase"
        assert app._settings().width_percent == 150.0
        assert app._settings().source_channel == "right"
        assert app._settings().invert_target == "left"

    def test_the_window_restores_every_saved_parameter(
        self,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from channel_tools.core import parameters
        from channel_tools.utils import config as channel_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        channel_config.save_operation("width")
        channel_config.save_width("150")
        channel_config.save_source_channel("right")
        channel_config.save_invert_target("left")
        channel_config.save_recursive(True)

        app = self._build(app_root, monkeypatch)

        assert app.operation_label.get() == parameters.operation_label("width")
        assert app.width_percent.get() == "150"
        assert app.channel_label.get() == "Right"
        assert app.invert_label.get() == "Left only"
        assert app.recursive.get() is True
        assert app._settings().operation == "width"
        assert app._settings().source_channel == "right"
        assert app._settings().invert_target == "left"
        suite_config._invalidate_cache()

    def test_cli_values_stay_run_only_and_user_edits_still_save(
        self,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from channel_tools.core import parameters
        from channel_tools.utils import config as channel_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        channel_config.save_operation("mono_mean")
        channel_config.save_width("150")
        channel_config.save_source_channel("right")
        channel_config.save_invert_target("left")
        channel_config.save_recursive(True)
        before = config_file.read_bytes()

        app = self._build(
            app_root,
            monkeypatch,
            directory=str(tmp_path),
            operation="invert_phase",
            width="200",
            source_channel="left",
            invert_target="both",
            dry_run=True,
            recursive=False,
        )
        app_root.update()

        assert app.operation_label.get() == parameters.operation_label("invert_phase")
        assert app.width_percent.get() == "200"
        assert app.channel_label.get() == "Left"
        assert app.invert_label.get() == "Both sides"
        assert app.recursive.get() is False
        import json

        before_data = json.loads(before.decode("utf-8"))
        after_data = json.loads(config_file.read_text(encoding="utf-8"))
        after_data.pop("channel_tools_window", None)
        assert after_data == before_data
        assert channel_config.load_operation() == "mono_mean"
        assert channel_config.load_width() == "150"
        assert channel_config.load_source_channel() == "right"
        assert channel_config.load_invert_target() == "left"
        assert channel_config.load_recursive() is True

        app.operation_label.set(parameters.operation_label("width"))
        assert channel_config.load_operation() == "width"
        suite_config._invalidate_cache()
