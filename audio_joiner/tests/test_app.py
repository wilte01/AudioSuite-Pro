# Changed in 3.5.1: the Setup-tab Guide link lock moves here from test_setup_tab.py.
"""Tests for the window's settings mapping, order and callback seams.

No real window: the setup tab's variables are the only state involved, and the
seams are checked by the queue they fill (the widget writes happen in the
poller, which the callback-payload contract covers).

Changed in 2.5.0: new module (F-E5).
Changed in 4.1.0: locks saved preferences, run-only flags and launcher parsing (W4-4).
"""

from __future__ import annotations

import queue
import sys
import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
from pydub import AudioSegment

from audio_joiner.app import AudioJoinerApp, plan_total
from audio_joiner.core import parameters
from audio_joiner.core.join import REPORT_NAMES, run_join
from audio_joiner.core.models import JoinSettings
from audio_joiner.ui import rows as joiner_rows
from audio_joiner.utils import config as joiner_config
from audio_suite_shared import suite_config
from audio_suite_shared.exceptions import AudioConfigValueError
from tests.quick_help import guide_link_pairs, iter_widgets
from tests.tk_cleanup import destroy_tk_tree

SAMPLE_RATE = 44_100


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _var(value: str) -> MagicMock:
    var = MagicMock()
    var.get.return_value = value
    return var


def _app(**overrides: str) -> AudioJoinerApp:
    app = object.__new__(AudioJoinerApp)
    app.gap_ms = _var(overrides.get("gap_ms", "0"))
    app.crossfade_ms = _var(overrides.get("crossfade_ms", "0"))
    app.copy_compatible = MagicMock()
    app.copy_compatible.get.return_value = True
    app._events = queue.SimpleQueue()
    return app


class TestSettings:
    def test_the_widgets_become_the_run_settings(self) -> None:
        settings = _app(gap_ms="250")._settings()

        assert settings.gap_ms == 250
        assert settings.crossfade_ms == 0
        assert settings.copy_when_compatible is True

    def test_a_gap_and_a_crossfade_surface_the_config_error(self) -> None:
        with pytest.raises(AudioConfigValueError, match="not both"):
            _app(gap_ms="100", crossfade_ms="100")._settings()

    def test_a_non_number_is_reported_as_a_value_error(self) -> None:
        with pytest.raises(ValueError):
            _app(gap_ms="soon")._settings()


class TestOrder:
    @staticmethod
    def _ordered(names: list[str], *, selection: int = 0, delta: int = 1):
        app = object.__new__(AudioJoinerApp)
        app._segments = [Path(name) for name in names]
        app._durations = {}
        app._segment_list = MagicMock()
        app._segment_list.curselection.return_value = (selection,)
        app._planned_label = MagicMock()
        app.order = _var("")
        app.gap_ms = _var("0")
        app.crossfade_ms = _var("0")
        app.copy_compatible = MagicMock()
        app.copy_compatible.get.return_value = True
        app._move(delta)
        return [path.name for path in app._segments]

    def test_moving_down_swaps_with_the_next_entry(self) -> None:
        assert self._ordered(["a.wav", "b.wav"]) == ["b.wav", "a.wav"]

    def test_moving_up_swaps_with_the_previous_entry(self) -> None:
        assert self._ordered(["a.wav", "b.wav"], selection=1, delta=-1) == [
            "b.wav",
            "a.wav",
        ]

    def test_moving_past_either_end_changes_nothing(self) -> None:
        assert self._ordered(["a.wav", "b.wav"], selection=0, delta=-1) == [
            "a.wav",
            "b.wav",
        ]
        assert self._ordered(["a.wav", "b.wav"], selection=1, delta=1) == [
            "a.wav",
            "b.wav",
        ]

    def test_moving_a_segment_saves_the_new_order(self) -> None:
        app = object.__new__(AudioJoinerApp)
        app._segments = [Path("a.wav"), Path("b.wav")]
        app._durations = {}
        app._segment_list = MagicMock()
        app._segment_list.curselection.return_value = (0,)
        app._planned_label = MagicMock()
        app.order = MagicMock()
        app.gap_ms = _var("0")
        app.crossfade_ms = _var("0")
        app.copy_compatible = MagicMock()
        app.copy_compatible.get.return_value = True

        app._move(1)

        app.order.set.assert_called_once_with("b.wav,a.wav")

    def test_the_planned_length_sums_the_measured_segments(self) -> None:
        segments = [Path("a.wav"), Path("b.wav")]
        durations = {segments[0]: 400, segments[1]: 600}

        assert plan_total(durations, segments, JoinSettings(gap_ms=200)) == 1200

    def test_an_unmeasured_segment_is_reported_not_guessed(self) -> None:
        segments = [Path("a.wav"), Path("b.wav")]

        with pytest.raises(AudioConfigValueError, match="could not be measured"):
            plan_total({segments[0]: 400}, segments, JoinSettings())


class TestCallbackSeams:
    def test_progress_is_queued_not_written(self) -> None:
        app = _app()

        app._on_progress(processed=1, total=2, display_text="[a.wav] read")

        assert app._events.get_nowait() == (
            "progress",
            {"processed": 1, "total": 2, "display_text": "[a.wav] read"},
        )

    def test_completion_is_queued_not_written(self) -> None:
        app = _app()

        app._on_complete(
            total=2,
            processed=2,
            skipped=0,
            errors=0,
            duration_secs=0.2,
            output="/out/joined.wav",
        )

        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["output"] == "/out/joined.wav"

    def test_an_error_is_queued_with_its_message(self) -> None:
        app = _app()

        app._on_error("a join needs two files")

        assert app._events.get_nowait() == ("error", "a join needs two files")


class TestCompletionSeam:
    """The real ``run_join`` publishes into the handler the window binds."""

    def test_the_published_payload_reaches_the_queued_completion(
        self, tmp_path: Path
    ) -> None:
        for name, frequency in (("a.wav", 440), ("b.wav", 880)):
            times = np.arange(int(SAMPLE_RATE * 0.3)) / SAMPLE_RATE
            samples = (0.3 * np.sin(2 * np.pi * frequency * times) * 32767).astype(
                np.int16
            )
            AudioSegment(
                data=samples.tobytes(),
                sample_width=2,
                frame_rate=SAMPLE_RATE,
                channels=1,
            ).export(str(tmp_path / name), format="wav")
        app = _app()

        run_join(
            str(tmp_path),
            order="a.wav,b.wav",
            settings=JoinSettings(),
            on_complete=app._on_complete,
        )

        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["total"] == 2
        assert payload["segments"] == 2
        assert payload["duration_ms"] == 600

        report = tmp_path / REPORT_NAMES[False]
        assert report.is_file(), "the run wrote no report for the handler's run"
        text = report.read_text(encoding="utf-8")
        assert text.startswith("AUDIO JOINER REPORT")
        assert "Planned length: 00:00.600" in text

    def test_a_dropped_counter_raises_instead_of_defaulting(self) -> None:
        with pytest.raises(TypeError):
            _app()._on_complete(total=1, processed=1, skipped=0, errors=0)

    def test_a_growing_payload_does_not_raise(self) -> None:
        app = _app()

        app._on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.1,
            future_field="x",
        )

        _kind, payload = app._events.get_nowait()
        assert payload["future_field"] == "x"


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


class TestGuideLinks:
    def test_join_explanation_is_a_guide_link(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["audio_joiner"])
        monkeypatch.setattr(
            "audio_joiner.app.suite_config.load_last_directory", lambda: ""
        )
        AudioJoinerApp(app_root)
        widgets = list(iter_widgets(app_root))
        assert ("audio_joiner.join_behaviour", "Guide: Join behaviour") in (
            guide_link_pairs(app_root)
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("A straight join is a stream copy" in t for t in texts)


class TestLauncher:
    """W4-4: a refused launch is recorded before any window exists."""

    def test_a_refused_launch_is_recorded_before_tk_starts(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import audio_joiner.app as app_module
        from audio_suite_shared import launcher

        recorded: list[tuple[str, str]] = []
        monkeypatch.setattr(
            launcher,
            "record_launch_failure",
            lambda script, reason: recorded.append((script, reason)),
        )
        monkeypatch.setattr(
            sys, "argv", ["Audio_Joiner.pyw", str(tmp_path), "--gap-ms", "150"]
        )
        monkeypatch.setattr(app_module.tk, "Tk", lambda: pytest.fail("Tk started"))

        with pytest.raises(SystemExit) as exc:
            app_module.main()

        assert exc.value.code == 1
        assert recorded and "--gap-ms" in recorded[0][1]


class TestWindowPreferences:
    """W4-4: the window opens on saved values and saves user edits."""

    def test_saved_values_seed_a_fresh_window(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        joiner_config.save_order("b.wav,a.wav")
        joiner_config.save_output("out.wav")
        joiner_config.save_gap_ms("300")
        joiner_config.save_crossfade_ms("0")
        joiner_config.save_copy(False)
        monkeypatch.setattr(sys, "argv", ["audio_joiner"])

        app = AudioJoinerApp(app_root)

        assert app.order.get() == "b.wav,a.wav"
        assert app.output_path.get() == "out.wav"
        assert app.gap_ms.get() == "300"
        assert app.crossfade_ms.get() == "0"
        assert app.copy_compatible.get() is False

    def test_user_edits_save_to_the_shared_store(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["audio_joiner"])
        app = AudioJoinerApp(app_root)

        app.order.set("b.wav,a.wav")
        app.output_path.set("out.wav")
        app.gap_ms.set("400")
        app.crossfade_ms.set("0")
        app.copy_compatible.set(False)

        assert joiner_config.load_order() == "b.wav,a.wav"
        assert joiner_config.load_output() == "out.wav"
        assert joiner_config.load_gap_ms() == "400"
        assert joiner_config.load_copy() is False

    def test_driver_flags_override_for_the_run_and_do_not_save(
        self,
        app_root: tk.Toplevel,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        joiner_config.save_order("a.wav,b.wav")
        joiner_config.save_output("saved.wav")
        joiner_config.save_gap_ms("300")
        joiner_config.save_crossfade_ms("0")
        joiner_config.save_copy(True)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Audio_Joiner.pyw",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--order",
                "b.wav,a.wav",
                "--output",
                "run.wav",
                "--gap-ms",
                "500",
                "--no-copy",
            ],
        )

        app = AudioJoinerApp(app_root)

        assert app.order.get() == "b.wav,a.wav"
        assert app.output_path.get() == "run.wav"
        assert app.gap_ms.get() == "500"
        assert app.copy_compatible.get() is False
        assert app.run_mode.get() == "Dry Run"
        assert joiner_config.load_order() == "a.wav,b.wav"
        assert joiner_config.load_output() == "saved.wav"
        assert joiner_config.load_gap_ms() == "300"
        assert joiner_config.load_copy() is True

    def test_the_segment_editor_follows_the_folder_and_saves_its_order(
        self,
        app_root: tk.Toplevel,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        for name in ("a.wav", "b.wav"):
            (tmp_path / name).write_bytes(b"")
        joiner_config.save_order("b.wav")
        monkeypatch.setattr(
            "audio_joiner.app.measure_durations",
            lambda paths: tuple(1000 for _ in paths),
        )
        monkeypatch.setattr(sys, "argv", ["audio_joiner"])
        app = AudioJoinerApp(app_root)
        app.folder_path.set(str(tmp_path))

        app._refresh_segments()

        assert [path.name for path in app._segments] == ["b.wav", "a.wav"]
        assert app._segment_list is not None
        assert app._segment_list.get(0, tk.END) == (
            "b.wav  00:01.000",
            "a.wav  00:01.000",
        )
        app._segment_list.selection_set(0)
        app._move(1)
        assert app.order.get() == "a.wav,b.wav"
        (tmp_path / "c.wav").write_bytes(b"")
        app._reload_segments()
        assert app.order.get() == "a.wav,b.wav,c.wav"
        assert [path.name for path in app._segments] == [
            "a.wav",
            "b.wav",
            "c.wav",
        ]
        app.folder_path.set(str(tmp_path / "missing"))
        app._reload_segments()
        assert app.order.get() == "a.wav,b.wav,c.wav"

    def test_browse_output_uses_the_shared_dialog_settings(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            joiner_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        stub = object.__new__(AudioJoinerApp)
        stub.output_path = _var(str(tmp_path / "chosen.wav"))
        stub.folder_path = _var(str(tmp_path))

        AudioJoinerApp._browse_output(stub)

        assert calls[-1]["title"] == parameters.OUTPUT_DIALOG_TITLE
        assert calls[-1]["initialdir"] == str(tmp_path)
        assert calls[-1]["initialfile"] == "chosen.wav"
        assert calls[-1]["defaultextension"] == ".wav"
        assert calls[-1]["filetypes"] == [
            ("WAV files", "*.wav"),
            ("All files", "*.*"),
        ]

    def test_browse_output_falls_back_to_the_source_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            joiner_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        stub = object.__new__(AudioJoinerApp)
        stub.output_path = _var("name.wav")
        stub.folder_path = _var(str(tmp_path))

        AudioJoinerApp._browse_output(stub)

        assert calls[-1]["initialdir"] == str(tmp_path)
        assert calls[-1]["initialfile"] == "name.wav"
