# Changed in 4.1.0: adds the W2-1 window parity and saved-value locks.
# Changed in 3.5.1: the Setup-tab Guide link lock moves here from test_setup_tab.py.
"""Tests for the window's settings mapping and callback seams.

No real window: the setup tab's variables are the only state involved, and the
seams are checked by the queue they fill (the widget writes happen in the
poller, which the callback-payload contract covers).

Changed in 2.5.0: new module (F-E4).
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

from audio_suite_shared.exceptions import AudioConfigValueError
from tests.quick_help import guide_link_pairs, iter_widgets
from tests.tk_cleanup import destroy_tk_tree
from track_splitter.app import TrackSplitterApp
from track_splitter.core.models import SplitSettings
from track_splitter.core.parameters import BOUNDARY_LABELS
from track_splitter.core.splitter import REPORT_NAME, run_split

SAMPLE_RATE = 44_100


def _var(value: str) -> MagicMock:
    var = MagicMock()
    var.get.return_value = value
    return var


def _app(**overrides: str) -> TrackSplitterApp:
    app = object.__new__(TrackSplitterApp)
    app.min_silence = _var(overrides.get("min_silence", "700"))
    app.silence_db = _var(overrides.get("silence_db", "-45"))
    app.min_track = _var(overrides.get("min_track", "5000"))
    label = overrides.get("boundary", next(iter(BOUNDARY_LABELS)))
    app.boundary_label = _var(label)
    app.naming = _var(overrides.get("naming", "{track:02d} - {title}"))
    app.write_cue = MagicMock()
    app.write_cue.get.return_value = True
    app._events = queue.SimpleQueue()
    return app


class TestSettings:
    def test_the_widgets_become_the_run_settings(self) -> None:
        app = _app(min_silence="500", silence_db="-40", min_track="2000")
        settings = app._settings()

        assert settings.min_silence_ms == 500
        assert settings.silence_db == -40.0
        assert settings.min_track_ms == 2000
        assert settings.naming_pattern == "{track:02d} - {title}"
        assert settings.write_cue is True

    def test_every_boundary_label_maps_to_its_rule(self) -> None:
        for label, rule in BOUNDARY_LABELS.items():
            assert _app(boundary=label)._settings().boundary == rule

    def test_a_non_number_is_reported_as_a_value_error(self) -> None:
        with pytest.raises(ValueError):
            _app(min_silence="soon")._settings()

    def test_an_unusable_setting_surfaces_the_config_error(self) -> None:
        with pytest.raises(AudioConfigValueError):
            _app(silence_db="0")._settings()

    def test_an_unknown_label_falls_back_to_the_first_rule(self) -> None:
        app = _app(boundary="nonsense")
        assert app._settings().boundary in BOUNDARY_LABELS.values()

    @pytest.mark.parametrize("pattern", ["", "   ", "{unknown}"])
    def test_an_unusable_naming_pattern_is_refused(self, pattern: str) -> None:
        with pytest.raises(AudioConfigValueError):
            _app(naming=pattern)._settings()


class TestCallbackSeams:
    def test_progress_is_queued_not_written(self) -> None:
        app = _app()
        app._on_progress(processed=1, total=2, display_text="[a.wav] 3 tracks")
        assert app._events.get_nowait() == (
            "progress",
            {"processed": 1, "total": 2, "display_text": "[a.wav] 3 tracks"},
        )

    def test_completion_is_queued_not_written(self) -> None:
        app = _app()
        app._on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.4,
            tracks=3,
            output_dir="/out",
        )
        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["tracks"] == 3

    def test_an_error_is_queued_with_its_message(self) -> None:
        app = _app()
        app._on_error("no audio files found")
        assert app._events.get_nowait() == ("error", "no audio files found")


class TestCompletionSeam:
    """The real ``run_split`` publishes into the handler the window binds."""

    @staticmethod
    def _library(folder: Path) -> Path:
        """Write one tone/gap/tone recording and return its folder."""
        times = np.arange(int(SAMPLE_RATE * 0.4)) / SAMPLE_RATE
        tone = (0.3 * np.sin(2 * np.pi * 440 * times) * 32767).astype(np.int16)
        audio = (
            AudioSegment(
                data=tone.tobytes(),
                sample_width=2,
                frame_rate=SAMPLE_RATE,
                channels=1,
            )
            + AudioSegment.silent(duration=800, frame_rate=SAMPLE_RATE)
            + AudioSegment(
                data=tone.tobytes(),
                sample_width=2,
                frame_rate=SAMPLE_RATE,
                channels=1,
            )
        )
        audio.export(str(folder / "gig.wav"), format="wav")
        return folder

    def test_the_published_payload_reaches_the_queued_completion(
        self, tmp_path: Path
    ) -> None:
        self._library(tmp_path)
        app = _app()

        run_split(
            str(tmp_path),
            settings=SplitSettings(
                min_silence_ms=400, silence_db=-40.0, min_track_ms=200
            ),
            on_complete=app._on_complete,
        )

        kind, payload = app._events.get_nowait()
        assert kind == "complete"
        assert payload["total"] == 1
        assert payload["processed"] == 1
        assert payload["skipped"] == 0
        assert payload["tracks"] == 2
        assert payload["files_written"] == 2

        report = tmp_path / REPORT_NAME
        assert report.is_file(), "the run wrote no report for the handler's run"
        text = report.read_text(encoding="utf-8")
        assert text.startswith("TRACK SPLITTER REPORT")
        assert "Tracks: 2" in text

    def test_a_dropped_counter_raises_instead_of_defaulting(self) -> None:
        app = _app()
        with pytest.raises(TypeError):
            app._on_complete(total=1, processed=1, skipped=0, errors=0)

    def test_a_growing_payload_does_not_raise(self) -> None:
        app = _app()
        app._on_complete(
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.5,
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
    def test_boundary_explanation_is_a_guide_link(
        self,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["track_splitter"])
        monkeypatch.setattr(
            "track_splitter.app.suite_config.load_last_directory", lambda: ""
        )
        TrackSplitterApp(app_root)
        widgets = list(iter_widgets(app_root))
        assert ("track_splitter.boundary", "Guide: Boundary Rules") in (
            guide_link_pairs(app_root)
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("Silence is measured by FFmpeg" in text for text in texts)


_BOUNDARY_CHOICES = (
    "Midpoint (half either side)",
    "Cut at silence start",
    "Cut at silence end",
)
_SETUP_LABELS = (
    "Tracks go to:",
    "Minimum silence (ms):",
    "Silence threshold (dBFS):",
    "Minimum track (ms):",
    "Boundary:",
    "Naming pattern:",
    "Write a CUE sheet describing the source's track starts",
)
_OUTPUT_HINT = (
    "Optional. If empty, tracks go to a split folder inside the source folder."
)
_NAMING_REQUIRED = "Required \u2014 enter a naming pattern."
_BROWSE_TITLE = "Select Track Splitter Output Folder"


@pytest.fixture()
def isolated_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Point the shared preference store at a scratch file."""
    import audio_suite_shared.suite_config as suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestSetupParityAndSavedValues:
    """W2-1: the window shows the shared labels and uses the shared store."""

    @staticmethod
    def _build(parent: tk.Frame, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any]:
        monkeypatch.setattr(sys, "argv", ["track_splitter"])
        top = tk.Toplevel(parent)
        top.withdraw()
        return top, TrackSplitterApp(top)

    def test_labels_choices_hint_and_order(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from tkinter import ttk

        top, app = self._build(parent, monkeypatch)
        try:
            widgets = list(iter_widgets(top))
            texts = [
                str(w.cget("text"))
                for w in widgets
                if "text" in w.keys() and str(w.cget("text"))
            ]
            positions = [texts.index(label) for label in _SETUP_LABELS]
            assert positions == sorted(positions)
            assert "Output folder (optional):" not in texts
            assert "Write a CUE sheet beside the tracks" not in texts
            assert _OUTPUT_HINT in texts
            boundary = next(
                w
                for w in widgets
                if isinstance(w, ttk.Combobox)
                and tuple(w.cget("values")) == _BOUNDARY_CHOICES
            )
            assert boundary.get() == _BOUNDARY_CHOICES[0]
            assert app._settings().boundary == "midpoint"
        finally:
            destroy_tk_tree(top)

    def test_required_and_invalid_naming_caption(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top, app = self._build(parent, monkeypatch)
        try:
            app.naming.set("")
            top.update()
            texts = [
                str(w.cget("text")) for w in iter_widgets(top) if "text" in w.keys()
            ]
            assert _NAMING_REQUIRED in texts
            app.naming.set("{unknown}")
            top.update()
            texts = [
                str(w.cget("text")) for w in iter_widgets(top) if "text" in w.keys()
            ]
            assert any("Unknown naming field" in text for text in texts)
            app.naming.set("{track:02d} - {title}")
            top.update()
            texts = [
                str(w.cget("text")) for w in iter_widgets(top) if "text" in w.keys()
            ]
            assert not any("Unknown naming field" in text for text in texts)
            assert _NAMING_REQUIRED not in texts
        finally:
            destroy_tk_tree(top)

    def test_output_browse_uses_shared_title(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        import track_splitter.app as module

        calls: list[dict[str, Any]] = []
        top, _app_obj = self._build(parent, monkeypatch)
        try:
            monkeypatch.setattr(
                module.filedialog,
                "askdirectory",
                lambda **kwargs: calls.append(kwargs) or "",
            )
            buttons = [
                widget
                for widget in iter_widgets(top)
                if isinstance(widget, tk.Button)
                and str(widget.cget("text")) == "Browse"
            ]
            assert buttons
            for button in buttons:
                button.invoke()
            assert any(call.get("title") == _BROWSE_TITLE for call in calls)
        finally:
            destroy_tk_tree(top)

    def test_window_restores_saved_preferences(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        import json

        import audio_suite_shared.suite_config as suite_config

        isolated_preferences.write_text(
            json.dumps(
                {
                    "track_splitter_output_dir": "D:/Split",
                    "track_splitter_min_silence": "900",
                    "track_splitter_silence_db": "-40",
                    "track_splitter_min_track": "3000",
                    "track_splitter_boundary": "end",
                    "track_splitter_naming": "{track} - {title}",
                    "track_splitter_cue": False,
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        top, app = self._build(parent, monkeypatch)
        try:
            assert app.output_path.get() == "D:/Split"
            assert app.min_silence.get() == "900"
            assert app.silence_db.get() == "-40"
            assert app.min_track.get() == "3000"
            assert app.boundary_label.get() == _BOUNDARY_CHOICES[2]
            assert app.naming.get() == "{track} - {title}"
            assert app.write_cue.get() is False
            assert app._settings().boundary == "end"
        finally:
            destroy_tk_tree(top)

    def test_explicit_cli_values_override_saved_preferences(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        import json

        import audio_suite_shared.suite_config as suite_config

        isolated_preferences.write_text(
            json.dumps(
                {
                    "track_splitter_output_dir": "D:/Saved",
                    "track_splitter_cue": False,
                    "track_splitter_boundary": "end",
                    "track_splitter_naming": "{track}",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        monkeypatch.setattr(sys, "argv", ["track_splitter"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = TrackSplitterApp(
                top,
                output_dir="",
                boundary="midpoint",
                naming="{track:02d} - {title}",
                cue=True,
            )
            assert app.output_path.get() == ""
            assert app.boundary_label.get() == _BOUNDARY_CHOICES[0]
            assert app.naming.get() == "{track:02d} - {title}"
            assert app.write_cue.get() is True
        finally:
            destroy_tk_tree(top)

    def test_cli_run_start_leaves_saved_preferences_unchanged(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Path,
    ) -> None:
        import json

        import audio_suite_shared.suite_config as suite_config

        isolated_preferences.write_text(
            json.dumps(
                {
                    "track_splitter_output_dir": "D:/Saved",
                    "track_splitter_min_silence": "700",
                    "track_splitter_silence_db": "-45",
                    "track_splitter_min_track": "5000",
                    "track_splitter_boundary": "midpoint",
                    "track_splitter_naming": "{track}",
                    "track_splitter_cue": True,
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_preferences.read_bytes()
        folder = tmp_path / "music"
        folder.mkdir()
        monkeypatch.setattr(sys, "argv", ["track_splitter"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = TrackSplitterApp(
                top,
                directory=str(folder),
                output_dir="D:/Run",
                min_silence="900",
                silence_db="-40",
                min_track="3000",
                boundary="end",
                naming="{track} - {title}",
                cue=False,
                dry_run=True,
            )
            top.update()
            assert app.min_silence.get() == "900"
            assert app.silence_db.get() == "-40"
            assert app.min_track.get() == "3000"
            assert app.boundary_label.get() == _BOUNDARY_CHOICES[2]
            assert app.naming.get() == "{track} - {title}"
            assert app.write_cue.get() is False
            saved_before = json.loads(before.decode("utf-8"))
            after_open = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after_open.pop("track_splitter_window", None)
            after_open.pop("last_directory", None)
            assert after_open == saved_before
            before_run = isolated_preferences.read_bytes()

            monkeypatch.setattr(app, "_live_write_confirmed", lambda **kwargs: True)
            monkeypatch.setattr("track_splitter.app.threading.Thread", MagicMock())
            monkeypatch.setattr(app, "_poll_events", lambda: None)
            app._start_split()
            assert isolated_preferences.read_bytes() == before_run

            app.min_silence.set("800")
            data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            assert data["track_splitter_min_silence"] == "800"
            assert data["track_splitter_silence_db"] == "-45"
        finally:
            destroy_tk_tree(top)

    def test_decimal_cli_slider_values_become_canonical_window_values(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["track_splitter"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = TrackSplitterApp(
                top,
                min_silence="900.0",
                silence_db="-40.0",
                min_track="3000.0",
            )
            assert app.min_silence.get() == "900"
            assert app.silence_db.get() == "-40"
            assert app.min_track.get() == "3000"
            settings = app._settings()
            assert settings.min_silence_ms == 900
            assert settings.silence_db == -40.0
            assert settings.min_track_ms == 3000
        finally:
            destroy_tk_tree(top)

    def test_driver_handshake_applies_card_defaults_over_saved_preferences(
        self,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Path,
    ) -> None:
        import json

        import audio_suite_shared.suite_config as suite_config
        import track_splitter.app as module

        isolated_preferences.write_text(
            json.dumps(
                {
                    "track_splitter_output_dir": "D:/Saved",
                    "track_splitter_cue": False,
                    "track_splitter_boundary": "end",
                    "track_splitter_naming": "{track}",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        captured: dict[str, Any] = {}

        class _FakeApp:
            def __init__(self, root: Any, **kwargs: Any) -> None:
                captured.update(kwargs)

        class _FakeRoot:
            def mainloop(self) -> None:
                pass

        monkeypatch.setattr(module, "TrackSplitterApp", _FakeApp)
        monkeypatch.setattr(module.tk, "Tk", _FakeRoot)
        monkeypatch.setattr("audio_suite_shared.styles.bootstrap_theme", lambda: None)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Track_Splitter.pyw",
                str(tmp_path),
                "--live",
                "--no-start",
                "--no-end",
                "--min-silence",
                "700",
                "--silence-db",
                "-45",
                "--min-track",
                "5000",
                "--boundary",
                "midpoint",
                "--naming",
                "{track:02d} - {title}",
            ],
        )
        module.main()
        assert captured["output_dir"] is None
        assert captured["boundary"] == "midpoint"
        assert captured["naming"] == "{track:02d} - {title}"
        assert captured["cue"] is None

    def test_window_saves_run_values_for_the_card(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Path,
    ) -> None:
        import json

        top, app = self._build(parent, monkeypatch)
        try:
            app.folder_path.set(str(tmp_path))
            app.output_path.set("D:/Split")
            app.min_silence.set("900")
            app.silence_db.set("-40")
            app.min_track.set("3000")
            app.boundary_label.set(_BOUNDARY_CHOICES[2])
            app.naming.set("{track} - {title}")
            app.write_cue.set(False)
            monkeypatch.setattr(app, "_live_write_confirmed", lambda **kwargs: True)
            monkeypatch.setattr("track_splitter.app.threading.Thread", MagicMock())
            monkeypatch.setattr(app, "_poll_events", lambda: None)
            app._start_split()
            data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            assert data["track_splitter_output_dir"] == "D:/Split"
            assert data["track_splitter_min_silence"] == "900"
            assert data["track_splitter_silence_db"] == "-40"
            assert data["track_splitter_min_track"] == "3000"
            assert data["track_splitter_boundary"] == "end"
            assert data["track_splitter_naming"] == "{track} - {title}"
            assert data["track_splitter_cue"] is False
        finally:
            destroy_tk_tree(top)
