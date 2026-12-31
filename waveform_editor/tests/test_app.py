"""Tests for the Waveform Editor window.

The window runs on a withdrawn ``Toplevel`` off the shared hidden Tk root, so
the real widgets, the real matplotlib canvas, the real undo log and the real
save path all run.  Only dialogs and the playback backend are stubbed.

Changed in 3.6.0: new tests for the Waveform Editor window, edits, playback
previews, level matching, Save As, overwrite undo, dry run and Help controls
(PLAN_2026-12-17_feature_roadmap.md WP-1).
Changed in 4.1.0: locks saved preferences, run-only launcher flags, the shared
output controls, no-save startup and browse, and launcher parsing (W4-6).
"""

from __future__ import annotations

import math
import sys
import tkinter
from collections.abc import Generator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
import soundfile as sf

import audio_suite_shared.suite_config as suite_config
import waveform_editor.app as app_module
from audio_suite_shared import styles
from audio_suite_shared.trace_selection import TimeSelection
from audio_suite_shared.waveform_edits import EditError
from tests.quick_help import (
    assert_quick_help_index,
    buttons_by_text,
    packed_button_labels,
)
from tests.tk_cleanup import destroy_tk_tree
from waveform_editor.core import parameters, preview
from waveform_editor.ui import rows as waveform_rows
from waveform_editor.utils import config as prefs


def _write_tone(
    path: Path,
    *,
    frames: int = 8000,
    sample_rate: int = 8000,
    channels: int = 1,
    amplitude: float = 0.4,
    subtype: str = "PCM_16",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(frames, dtype=np.float64) / sample_rate
    mono = amplitude * np.sin(2.0 * math.pi * 220.0 * t)
    data = np.tile(mono, (channels, 1))
    fmt = "WAV" if path.suffix.lower() == ".wav" else "FLAC"
    sf.write(str(path), data.T, sample_rate, format=fmt, subtype=subtype)
    return path


def _frames(path: Path) -> int:
    return int(sf.info(str(path)).frames)


class _FakePlayback:
    """Stand-in for ``audio_playback`` that records every request."""

    def __init__(self) -> None:
        self.paths: list[Path] = []
        self.stop_count = 0
        self.result = True

    def play(self, path: str) -> bool:
        self.paths.append(Path(path))
        return self.result

    def stop(self) -> None:
        self.stop_count += 1


@pytest.fixture(autouse=True)
def _neutral_bootstrap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep window geometry and release offers out of the test session."""
    monkeypatch.setattr(
        "audio_suite_shared.app_bootstrap.platform_utils.setup_window",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "audio_suite_shared.app_bootstrap.offer_pending",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])


@pytest.fixture(autouse=True)
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture()
def playback(monkeypatch: pytest.MonkeyPatch) -> _FakePlayback:
    fake = _FakePlayback()
    monkeypatch.setattr(app_module.audio_playback, "play_audio", fake.play)
    monkeypatch.setattr(app_module.audio_playback, "stop_playback", fake.stop)
    monkeypatch.setattr(
        app_module.audio_playback,
        "describe_failure",
        lambda _path: "No playback backend was found.",
    )
    return fake


@pytest.fixture()
def make_app(root: tkinter.Tk, playback: _FakePlayback) -> Generator[Any, None, None]:
    created: list[tuple[tkinter.Toplevel, app_module.WaveformEditorApp]] = []

    def factory(**kwargs: Any) -> app_module.WaveformEditorApp:
        top = tkinter.Toplevel(root)
        top.withdraw()
        window = app_module.WaveformEditorApp(top, **kwargs)
        created.append((top, window))
        return window

    try:
        yield factory
    finally:
        for top, window in created:
            preview.cleanup_previews(window._preview_dir)
            try:
                if top.winfo_exists():
                    destroy_tk_tree(top)
            except tkinter.TclError:
                pass


@pytest.fixture()
def tone(tmp_path: Path) -> Path:
    return _write_tone(tmp_path / "track.wav")


@pytest.fixture()
def dialogs(monkeypatch: pytest.MonkeyPatch) -> tuple[MagicMock, MagicMock]:
    messagebox = MagicMock()
    filedialog = MagicMock()
    monkeypatch.setattr(app_module, "messagebox", messagebox)
    monkeypatch.setattr(app_module, "filedialog", filedialog)
    return messagebox, filedialog


def _open(make_app: Any, path: Path, **kwargs: Any) -> app_module.WaveformEditorApp:
    return make_app(path=str(path), **kwargs)


def _select(
    window: app_module.WaveformEditorApp,
    start: float,
    end: float,
    *,
    total: int = 8000,
) -> None:
    window._on_selection(
        TimeSelection.clamp(int(round(start * 8000)), int(round(end * 8000)), total)
    )


class TestInitialState:
    def test_empty_window_and_initial_button_states(self, make_app: Any) -> None:
        window = make_app()

        assert str(window.root.title()) == "Waveform Editor"
        assert window.path_var.get() == ""
        assert window._history is None
        assert window.status_var.get() == "Open an audio file to edit."
        for button in (
            window._controls.crop_button,
            window._controls.delete_button,
            window._controls.copy_button,
            window._controls.paste_button,
            window._controls.fade_in_button,
            window._controls.fade_out_button,
            window._controls.gain_button,
            window._controls.normalise_button,
            window._controls.apply_script_button,
            window._controls.zoom_in_button,
            window._controls.zoom_out_button,
            window._controls.full_view_button,
            window._controls.undo_button,
            window._controls.redo_button,
            window._controls.play_button,
            window._controls.play_pointer_button,
            window._controls.play_original_button,
            window._controls.play_edited_button,
            window._controls.save_as_button,
            window._controls.save_over_button,
            window._controls.undo_save_button,
            window._controls.dry_run_button,
        ):
            assert str(button.cget("state")) == "disabled", button.cget("text")
        assert str(window._controls.open_button.cget("state")) == "normal"

    def test_default_entry_values(self, make_app: Any) -> None:
        window = make_app()
        assert window.gain_var.get() == "-3"
        assert window.normalise_var.get() == "-1"
        assert window.curve_var.get() == "linear"
        assert window.level_match_var.get() is False
        assert window.playhead_var.get() == "Playhead: -"

    def test_the_status_bar_is_packed_before_the_body(self, make_app: Any) -> None:
        """The status line keeps its row when the canvas asks for more height."""
        window = make_app()
        slaves = window.root.pack_slaves()
        status = [
            widget
            for widget in slaves
            if isinstance(widget, tkinter.Label)
            and str(widget.cget("textvariable")) == str(window.status_var)
        ]

        assert len(status) == 1
        assert slaves[0] is status[0]
        assert str(status[0].pack_info()["side"]) == "bottom"
        assert str(status[0].pack_info()["fill"]) == "x"

    def test_prefilled_edits_wait_in_the_script_box(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone, edits="gain:-3,crop:0-0.5")
        assert window.script_var.get() == "gain:-3,crop:0-0.5"
        assert window._history is not None
        assert _frames(tone) == 8000
        assert window._history.current.audio.shape[1] == 8000
        assert not window._history.can_undo


class TestOpening:
    def test_open_path_loads_the_file_and_enables_controls(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)

        assert window.path_var.get() == str(tone)
        assert window._history is not None
        assert window._history.current.audio.shape == (1, 8000)
        assert window._sample_rate == 8000
        assert window._source == str(tone)
        assert len(window._canvas.axes) == 1
        assert "track.wav" in window.status_var.get()
        assert "1 channel(s)" in window.status_var.get()
        assert "8000 Hz" in window.status_var.get()
        assert "1.00s" in window.status_var.get()
        for button in (
            window._controls.crop_button,
            window._controls.copy_button,
            window._controls.fade_in_button,
            window._controls.gain_button,
            window._controls.normalise_button,
            window._controls.apply_script_button,
            window._controls.zoom_in_button,
            window._controls.full_view_button,
            window._controls.play_button,
            window._controls.play_pointer_button,
            window._controls.play_original_button,
            window._controls.play_edited_button,
            window._controls.save_as_button,
            window._controls.dry_run_button,
        ):
            assert str(button.cget("state")) == "normal", button.cget("text")
        assert str(window._controls.paste_button.cget("state")) == "disabled"
        assert str(window._controls.save_over_button.cget("state")) == "disabled"
        assert str(window._controls.undo_save_button.cget("state")) == "disabled"
        assert str(window._controls.undo_button.cget("state")) == "disabled"
        assert window.playhead_var.get() == "Playhead: 0.000 s"

    def test_folder_opens_the_first_supported_file(
        self, make_app: Any, tmp_path: Path
    ) -> None:
        folder = tmp_path / "library"
        _write_tone(folder / "b.wav")
        first = _write_tone(folder / "a.wav")
        (folder / "notes.txt").write_text("x", encoding="utf-8")

        window = make_app(path=str(folder))

        assert window.path_var.get() == str(first)
        assert window._source == str(first)

    def test_missing_path_reports_an_error(
        self, make_app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        window = make_app()

        window._open_path(str(tmp_path / "missing.wav"))

        showerror.assert_called_once()
        assert window._history is None
        assert window.status_var.get().startswith("Could not open")

    def test_bad_audio_reports_an_error(
        self, make_app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        bad = tmp_path / "bad.wav"
        bad.write_bytes(b"not audio")
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        window = make_app()

        window._open_path(str(bad))

        showerror.assert_called_once()
        assert window._history is None
        assert window.status_var.get().startswith("Could not open")

    def test_empty_folder_reports_an_error(
        self, make_app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        window = make_app()

        window._open_path(str(empty))

        showerror.assert_called_once()
        assert "No supported audio files" in str(showerror.call_args.args[0])
        assert window._history is None

    def test_open_button_uses_the_chosen_file(
        self, make_app: Any, tone: Path, dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        _messagebox, filedialog = dialogs
        filedialog.askopenfilename.return_value = str(tone)
        window = make_app()

        window._open()

        assert window.path_var.get() == str(tone)
        assert window._history is not None

    def test_open_button_cancel_keeps_the_window_empty(
        self, make_app: Any, dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        _messagebox, filedialog = dialogs
        filedialog.askopenfilename.return_value = ""
        window = make_app()

        window._open()

        assert window._history is None

    def test_reopening_resets_history_selection_and_clipboard(
        self, make_app: Any, tone: Path, tmp_path: Path
    ) -> None:
        second = _write_tone(tmp_path / "second.wav")
        window = _open(make_app, tone)
        _select(window, 0.1, 0.2)
        window._copy()
        window._gain()
        assert window._last_save_batch is None
        assert window._history.can_undo

        window._open_path(str(second))

        assert window._source == str(second)
        assert window._clipboard is None
        assert window._selection is None
        assert window.start_var.get() == ""
        assert not window._history.can_undo
        assert str(window._controls.paste_button.cget("state")) == "disabled"


class TestEditing:
    def test_drag_selection_fills_the_entries(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.2)
        assert window.start_var.get() == "0.100"
        assert window.end_var.get() == "0.200"
        assert "Selected 0.100s to 0.200s" in window.status_var.get()

    def test_drag_selection_keeps_exact_frames_at_48k(
        self, make_app: Any, tmp_path: Path
    ) -> None:
        source = _write_tone(tmp_path / "hi.wav", frames=4800, sample_rate=48000)
        window = _open(make_app, source)
        original = window._history.current.audio.copy()

        window._on_selection(TimeSelection.clamp(1001, 2001, 4800))

        assert window.start_var.get() == "0.021"
        assert window.end_var.get() == "0.042"
        window._crop()
        assert window._history.current.audio.shape == (1, 1000)
        assert np.array_equal(window._history.current.audio, original[:, 1001:2001])

    def test_typed_selection_updates_the_canvas_shade(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        assert not window._canvas.axes[0].patches

        window.start_var.set("0.1")
        window.end_var.set("0.2")

        assert window._selection is not None
        assert (window._selection.start_frame, window._selection.end_frame) == (
            800,
            1600,
        )
        assert len(window._canvas.axes[0].patches) == 1
        window.start_var.set("")
        window.end_var.set("")
        assert window._selection is None
        assert not window._canvas.axes[0].patches

    def test_crop_uses_the_typed_selection(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0.1")
        window.end_var.set("0.2")

        window._crop()

        assert window._history.current.audio.shape == (1, 800)
        assert "crop 0.100-0.200s" in window.status_var.get()
        assert window.start_var.get() == ""
        assert window.end_var.get() == ""
        assert str(window._controls.undo_button.cget("state")) == "normal"
        assert str(window._controls.save_over_button.cget("state")) == "normal"

    def test_blank_end_selects_to_the_audio_end(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0.25")

        window._delete()

        assert window._history.current.audio.shape == (1, 2000)
        assert "delete 0.250-1.000s" in window.status_var.get()

    def test_delete_of_the_whole_file_is_refused(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0")
        window.end_var.set("1")

        window._delete()

        assert window._history.current.audio.shape == (1, 8000)
        assert "remove all the audio" in window.status_var.get()
        assert not window._history.can_undo

    def test_crop_without_a_selection_reports_it(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window._crop()
        assert "Select a range first" in window.status_var.get()
        assert not window._history.can_undo

    def test_bad_selection_number_reports_it(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.start_var.set("later")
        window._gain()
        assert "Start and end must be numbers" in window.status_var.get()
        assert not window._history.can_undo

    def test_reversed_selection_reports_it(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0.5")
        window.end_var.set("0.2")
        window._crop()
        assert "later than the start" in window.status_var.get()
        assert not window._history.can_undo

    def test_copy_then_paste_at_the_playhead(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.2)

        window._copy()

        assert window._clipboard is not None
        assert window._clipboard.shape == (1, 800)
        assert str(window._controls.paste_button.cget("state")) == "normal"
        assert "Copied 0.100s from 0.100s." in window.status_var.get()
        window.start_var.set("")
        window.end_var.set("")
        window._on_seek(0.0)

        window._paste()

        assert window._history.current.audio.shape == (1, 8800)
        assert "paste 0.100s at 0.000s" in window.status_var.get()
        assert window.playhead_var.get() == "Playhead: 0.100 s"

    def test_paste_uses_the_selection_start_when_one_exists(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.2)
        window._copy()
        _select(window, 0.5, 0.6)

        window._paste()

        assert window._history.current.audio.shape == (1, 8800)
        assert "paste 0.100s at 0.500s" in window.status_var.get()

    def test_paste_without_a_clipboard_reports_it(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window._paste()
        assert "clipboard is empty" in window.status_var.get()
        assert not window._history.can_undo

    def test_fade_in_and_fade_out(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.3)
        window.curve_var.set("equal_power")

        window._fade_in()

        audio = window._history.current.audio
        assert abs(float(audio[0, 800])) < 1e-6
        assert "fade-in 0.100-0.300s (equal_power)" in window.status_var.get()
        window._undo()
        _select(window, 0.1, 0.3)

        window._fade_out()

        audio = window._history.current.audio
        assert abs(float(audio[0, 2399])) < 1e-6
        assert "fade-out 0.100-0.300s (equal_power)" in window.status_var.get()

    def test_unknown_fade_curve_is_refused(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.3)
        window.curve_var.set("bogus")
        window._fade_in()
        assert "fade curve must be one of" in window.status_var.get()
        assert not window._history.can_undo

    def test_gain_applies_to_the_whole_file(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.gain_var.set("-6")

        window._gain()

        report = window._history.current.report
        assert report is not None
        assert report.peak_dbfs == pytest.approx(-13.95, abs=0.1)
        assert "gain -6 dB" in window.status_var.get()
        assert window.gain_var.get() == "-6"

    def test_gain_applies_to_the_selection(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0.1")
        window.end_var.set("0.2")
        window.gain_var.set("-12")

        window._gain()

        audio = window._history.current.audio
        assert "gain -12 dB 0.100-0.200s" in window.status_var.get()
        assert abs(float(audio[0, 400])) < 0.05
        assert window._history.current.audio.shape == (1, 8000)

    def test_bad_gain_reports_it(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.gain_var.set("loud")
        window._gain()
        assert "Gain must be a number" in window.status_var.get()
        assert not window._history.can_undo

    def test_normalise_reaches_the_target(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.normalise_var.set("-1")

        window._normalise()

        report = window._history.current.report
        assert report is not None
        assert report.peak_dbfs == pytest.approx(-1.0, abs=0.05)
        assert "normalise -1 dBFS" in window.status_var.get()

    def test_normalise_selection(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.start_var.set("0.25")
        window.end_var.set("0.5")
        window.normalise_var.set("-3")

        window._normalise()

        assert "normalise -3 dBFS 0.250-0.500s" in window.status_var.get()

    def test_bad_normalise_targets_report_them(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.normalise_var.set("loud")
        window._normalise()
        assert "peak target must be a number" in window.status_var.get()
        window.normalise_var.set("1")
        window._normalise()
        assert "0 dBFS or lower" in window.status_var.get()
        assert not window._history.can_undo

    def test_apply_script_runs_every_edit(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.script_var.set("gain:-6,delete:0.1-0.2")

        window._apply_script()

        assert window._history.current.audio.shape == (1, 7200)
        assert "script: gain:-6, delete:0.1-0.2" in window.status_var.get()
        assert len(window._history.labels) == 1
        assert str(window._controls.undo_button.cget("state")) == "normal"

    def test_bad_script_reports_it(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window.script_var.set("bad-edit")
        window._apply_script()
        assert "Unknown edit" in window.status_var.get()
        assert not window._history.can_undo
        window.script_var.set("")
        window._apply_script()
        assert "Give at least one edit" in window.status_var.get()

    def test_undo_and_redo_step_through_history(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        _select(window, 0.1, 0.2)
        window._copy()
        window.start_var.set("0.1")
        window.end_var.set("0.2")
        window._gain()
        window.start_var.set("0.1")
        window.end_var.set("0.2")
        window._crop()

        assert window._history.current.audio.shape == (1, 800)
        assert str(window._controls.redo_button.cget("state")) == "disabled"

        window._undo()

        assert window._history.current.audio.shape == (1, 8000)
        assert "Undid one step" in window.status_var.get()
        assert str(window._controls.redo_button.cget("state")) == "normal"

        window._redo()

        assert window._history.current.audio.shape == (1, 800)
        assert "Re-applied: crop" in window.status_var.get()

    def test_undo_to_original_disables_overwrite(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window._gain()
        assert str(window._controls.save_over_button.cget("state")) == "normal"

        window._undo()

        assert str(window._controls.save_over_button.cget("state")) == "disabled"
        assert str(window._controls.undo_button.cget("state")) == "disabled"

    def test_new_edit_after_undo_drops_redo(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window._gain()
        window._undo()
        window.normalise_var.set("-3")
        window._normalise()
        assert not window._history.can_redo
        assert str(window._controls.redo_button.cget("state")) == "disabled"

    def test_undo_and_redo_do_nothing_without_history(self, make_app: Any) -> None:
        window = make_app()
        window._undo()
        window._redo()
        assert window._history is None


class TestViewAndPlayhead:
    def test_zoom_buttons_and_full_view(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        full = window._viewport
        assert full is not None
        assert full.duration_s == pytest.approx(1.0)

        window._zoom_in()

        assert window._viewport is not None
        assert window._viewport.duration_s == pytest.approx(0.8)
        window._zoom_out()
        assert window._viewport.duration_s == pytest.approx(1.0)
        window._zoom_in()
        window._full_view()
        assert window._viewport == full

    def test_zoom_at_the_limit_does_not_fail(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        for _ in range(40):
            window._zoom_in()
        assert window._viewport is not None
        assert window._viewport.duration_s == pytest.approx(0.01)
        window._zoom_in()
        assert window._viewport.duration_s == pytest.approx(0.01)

    def test_scroll_callback_updates_the_viewport(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        assert window._viewport is not None
        viewport = window._viewport.zoomed(0.5, 0.5, 1.0)
        window._on_view_change(viewport)
        assert window._viewport == viewport
        assert window._canvas.viewport == viewport

    def test_click_sets_the_playhead(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window._on_seek(0.5)
        assert window.playhead_var.get() == "Playhead: 0.500 s"
        assert "Playhead at 0.500s." in window.status_var.get()
        window._on_seek(9.0)
        assert window._playhead_frame == 7999
        assert window.playhead_var.get() == "Playhead: 1.000 s"

    def test_playhead_is_clamped_after_crop(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window._on_seek(0.9)
        window.start_var.set("0.0")
        window.end_var.set("0.1")
        window._crop()
        assert window._playhead_frame == 799
        assert window.playhead_var.get() == "Playhead: 0.100 s"


class TestPlayback:
    def test_play_writes_a_preview_and_calls_the_backend(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)

        window._play()

        assert len(playback.paths) == 1
        path = playback.paths[0]
        assert path.is_file()
        info = sf.info(str(path))
        assert info.format == "WAV"
        assert info.subtype == "PCM_16"
        assert info.frames == 8000
        assert info.samplerate == 8000
        assert window.audition_var.get() == "Playing edited audio."
        assert window._preview_dir

    def test_play_from_pointer_starts_at_the_playhead(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window._on_seek(0.25)

        window._play_from_pointer()

        assert len(playback.paths) == 1
        info = sf.info(str(playback.paths[0]))
        assert info.frames == 6000
        assert "from 0.250s" in window.audition_var.get()

    def test_each_preview_gets_a_new_file(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window._play()
        window._play()
        assert len(playback.paths) == 2
        assert playback.paths[0] != playback.paths[1]

    def test_preview_folder_keeps_only_the_last_two_previews(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window._play()
        window._play()
        window._play()
        previews = {str(path) for path in Path(window._preview_dir).glob("*.wav")}
        assert previews == {str(path) for path in playback.paths[-2:]}

    def test_play_original_survives_more_than_fifty_edits(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        base = window._history.current.audio.copy()
        for step in range(1, 56):
            window._history.push(base * (0.9**step), f"edit {step}")
        assert window._history.original.label != "original"

        window._play_original()

        data, _rate = sf.read(str(playback.paths[0]))
        assert float(np.max(np.abs(data))) == pytest.approx(0.4, abs=0.02)
        window.level_match_var.set(True)
        original_gain, edited_gain = window._ab_gains()
        assert original_gain < -20.0
        assert edited_gain == 0.0

    def test_stop_calls_the_backend(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        before = playback.stop_count
        window._stop()
        assert playback.stop_count == before + 1
        assert window.audition_var.get() == "Stopped."
        assert window.status_var.get() == "Playback stopped."

    def test_backend_failure_is_reported(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        playback.result = False
        window._play()
        assert window.audition_var.get() == "No playback backend was found."

    def test_preview_write_error_is_reported(
        self,
        make_app: Any,
        tone: Path,
        monkeypatch: pytest.MonkeyPatch,
        playback: _FakePlayback,
    ) -> None:
        window = _open(make_app, tone)

        def _fail(*args: Any, **kwargs: Any) -> Path:
            raise OSError("disk full")

        monkeypatch.setattr(app_module.preview, "write_preview", _fail)
        window._play()
        assert window.status_var.get() == "disk full"
        assert playback.paths == []

    def test_missing_file_play_reports_it(self, make_app: Any) -> None:
        window = make_app()
        window._play()
        assert "Open an audio file first." in window.status_var.get()
        window._play_from_pointer()
        window._play_original()
        window._play_edited()
        assert window.status_var.get() == "Open an audio file first."

    def test_ab_play_uses_original_and_edited_sides(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window.gain_var.set("-6")
        window._gain()

        window._play_original()
        assert "original" in window.audition_var.get()
        window._play_edited()

        assert len(playback.paths) == 2
        assert sf.info(str(playback.paths[0])).frames == 8000
        assert sf.info(str(playback.paths[1])).frames == 8000
        original_data, _ = sf.read(str(playback.paths[0]))
        edited_data, _ = sf.read(str(playback.paths[1]))
        assert np.max(np.abs(original_data)) == pytest.approx(0.4, abs=0.01)
        assert np.max(np.abs(edited_data)) == pytest.approx(0.2, abs=0.01)
        assert "edited" in window.audition_var.get()

    def test_level_match_attenuates_only_the_louder_side(
        self, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window.gain_var.set("-6")
        window._gain()
        window.level_match_var.set(True)

        original_gain, edited_gain = window._ab_gains()
        assert original_gain == pytest.approx(-6.0, abs=0.15)
        assert edited_gain == 0.0

        window._play_original()
        window._play_edited()

        original_data, _ = sf.read(str(playback.paths[0]))
        edited_data, _ = sf.read(str(playback.paths[1]))
        assert np.max(np.abs(original_data)) == pytest.approx(0.2, abs=0.02)
        assert np.max(np.abs(edited_data)) == pytest.approx(0.2, abs=0.02)
        assert "level matched" in window.audition_var.get()

    def test_silent_edit_skips_level_matching(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone)
        window._history.push(np.zeros((1, 8000), dtype=np.float64), "silence")
        window.level_match_var.set(True)
        assert window._ab_gains() == (0.0, 0.0)

    def test_close_stops_playback_removes_previews_and_destroys(
        self, root: tkinter.Tk, make_app: Any, tone: Path, playback: _FakePlayback
    ) -> None:
        window = _open(make_app, tone)
        window._play()
        preview_dir = window._preview_dir
        assert Path(preview_dir).is_dir()

        window._close_window()
        for after_id in root.tk.call("after", "info"):
            root.tk.call("after", "cancel", after_id)

        assert playback.stop_count >= 1
        assert not Path(preview_dir).exists()
        assert window._preview_dir == ""
        assert not window.root.winfo_exists()


class TestDryRun:
    def test_dry_run_reports_the_plan_without_writing(
        self, make_app: Any, tone: Path, tmp_path: Path
    ) -> None:
        source_before = tone.read_bytes()
        window = _open(
            make_app, tone, output_dir=str(tmp_path / "out"), output_format="flac"
        )
        window.gain_var.set("-6")
        window._gain()

        window._dry_run()

        status = window.status_var.get()
        assert "Dry run: would write" in status
        assert str(tmp_path / "out" / "track_edited.flac") in status
        assert "Nothing was written" in status
        assert "peak" in status
        assert not (tmp_path / "out").exists()
        assert tone.read_bytes() == source_before

    def test_dry_run_without_a_file_reports_it(self, make_app: Any) -> None:
        window = make_app()
        window._dry_run()
        assert window.status_var.get() == "Open an audio file first."

    def test_in_place_launch_hint_reports_the_source_and_changes_nothing(
        self, make_app: Any, tone: Path
    ) -> None:
        before = tone.read_bytes()
        window = _open(make_app, tone, in_place=True)
        assert "In-place is ticked: use Save over original." in window.status_var.get()

        window._dry_run()

        status = window.status_var.get()
        assert "Dry run: would write over" in status
        assert str(tone) in status
        assert "in place" in status
        assert tone.read_bytes() == before
        assert window._last_save_batch is None

    def test_dry_run_launch_hint_is_visible(self, make_app: Any, tone: Path) -> None:
        window = _open(make_app, tone, dry_run=True)
        assert "Dry Run launch" in window.status_var.get()
        assert window._last_save_batch is None

    def test_dry_run_defaults_beside_the_source_and_auto_format(
        self, make_app: Any, tone: Path
    ) -> None:
        window = _open(make_app, tone)
        window._dry_run()
        assert str(tone.parent / "track_edited.wav") in window.status_var.get()


class TestSaveAs:
    def test_save_as_writes_a_wav_copy(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _messagebox, filedialog = dialogs
        destination = tmp_path / "out" / "copy.wav"
        filedialog.asksaveasfilename.return_value = str(destination)
        source_before = tone.read_bytes()
        window = _open(make_app, tone)
        window.gain_var.set("-6")
        window._gain()

        window._save_as()

        assert destination.is_file()
        assert _frames(destination) == 8000
        info = sf.info(str(destination))
        assert info.format == "WAV"
        assert info.subtype == "PCM_16"
        assert info.samplerate == 8000
        assert tone.read_bytes() == source_before
        assert "Saved copy.wav (WAV, 8000 Hz)." in window.status_var.get()

    def test_save_as_writes_a_flac_copy(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _messagebox, filedialog = dialogs
        destination = tmp_path / "copy.flac"
        filedialog.asksaveasfilename.return_value = str(destination)
        window = _open(make_app, tone)
        window._gain()

        window._save_as()

        assert destination.is_file()
        assert sf.info(str(destination)).format == "FLAC"
        assert "Saved copy.flac (FLAC, 8000 Hz)." in window.status_var.get()

    def test_save_as_adds_the_suggested_suffix_when_missing(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _messagebox, filedialog = dialogs
        destination = tmp_path / "copy"
        filedialog.asksaveasfilename.return_value = str(destination)
        window = _open(make_app, tone)

        window._save_as()

        assert (tmp_path / "copy.wav").is_file()
        assert "Saved copy.wav" in window.status_var.get()

    def test_save_as_defaults_follow_the_launcher_options(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _messagebox, filedialog = dialogs
        out = tmp_path / "output"
        out.mkdir()
        filedialog.asksaveasfilename.return_value = ""
        window = _open(make_app, tone, output_dir=str(out), output_format="flac")

        window._save_as()

        kwargs = filedialog.asksaveasfilename.call_args.kwargs
        assert Path(kwargs["initialdir"]) == out
        assert kwargs["initialfile"] == "track_edited.flac"
        assert kwargs["defaultextension"] == ".flac"

    def test_save_as_cancel_writes_nothing(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _messagebox, filedialog = dialogs
        filedialog.asksaveasfilename.return_value = ""
        window = _open(make_app, tone)
        window._save_as()
        assert list(tmp_path.glob("**/track_edited.*")) == []

    def test_save_as_refuses_other_extensions(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, filedialog = dialogs
        destination = tmp_path / "copy.mp3"
        filedialog.asksaveasfilename.return_value = str(destination)
        window = _open(make_app, tone)

        window._save_as()

        messagebox.showwarning.assert_called_once()
        assert not destination.exists()
        assert "WAV and FLAC" in window.status_var.get()

    def test_save_as_refuses_the_open_source_path(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, filedialog = dialogs
        filedialog.asksaveasfilename.return_value = str(tone)
        before = tone.read_bytes()
        window = _open(make_app, tone)
        window._gain()

        window._save_as()

        messagebox.showwarning.assert_called_once()
        assert tone.read_bytes() == before
        assert window._last_save_batch is None
        assert "Save As cannot overwrite the open source" in window.status_var.get()

    def test_save_as_write_error_is_reported(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _messagebox, filedialog = dialogs
        filedialog.asksaveasfilename.return_value = str(tmp_path / "copy.wav")
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        window = _open(make_app, tone)

        def _fail(*args: Any, **kwargs: Any) -> Path:
            raise EditError("Could not write")

        monkeypatch.setattr(app_module, "save_copy", _fail)
        window._save_as()

        showerror.assert_called_once()
        assert window.status_var.get() == "The edit could not be written."

    def test_save_as_without_a_file_warns(
        self, make_app: Any, dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        messagebox, _filedialog = dialogs
        window = make_app()
        window._save_as()
        messagebox.showwarning.assert_called_once()


class TestSaveOverAndUndo:
    def test_save_over_original_replaces_the_file_inside_an_undo_batch(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        original = tone.read_bytes()
        window = _open(make_app, tone)
        window.gain_var.set("-6")
        window._gain()

        window._save_over_original()

        assert tone.read_bytes() != original
        assert _frames(tone) == 8000
        assert window._last_save_batch is not None
        assert window._saved_step is window._history.current
        assert str(window._controls.save_over_button.cget("state")) == "disabled"
        assert str(window._controls.undo_save_button.cget("state")) == "normal"
        assert "Saved over track.wav" in window.status_var.get()

    def test_undo_save_restores_the_original_bytes(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        original = tone.read_bytes()
        window = _open(make_app, tone)
        window.start_var.set("0.1")
        window.end_var.set("0.2")
        window._delete()
        window._save_over_original()
        assert tone.read_bytes() != original
        assert _frames(tone) == 7200

        window._undo_save()

        assert tone.read_bytes() == original
        assert _frames(tone) == 8000
        assert window._last_save_batch is None
        assert window._history.current.audio.shape == (1, 8000)
        assert window._source == str(tone)
        assert str(window._controls.undo_save_button.cget("state")) == "disabled"
        assert "Restored track.wav" in window.status_var.get()

    def test_second_save_over_rewrites_after_another_edit(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        window = _open(make_app, tone)
        window._gain()
        window._save_over_original()
        assert str(window._controls.save_over_button.cget("state")) == "disabled"

        window.gain_var.set("3")
        window._gain()

        assert str(window._controls.save_over_button.cget("state")) == "normal"

    def test_save_over_requires_confirmation(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = False
        before = tone.read_bytes()
        window = _open(make_app, tone)
        window._gain()

        window._save_over_original()

        assert tone.read_bytes() == before
        assert window._last_save_batch is None
        assert window._saved_step is not window._history.current

    def test_save_over_does_nothing_when_not_modified(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        window = _open(make_app, tone)
        window._save_over_original()
        messagebox.askyesno.assert_not_called()
        assert window._last_save_batch is None

    def test_save_over_refuses_other_containers(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, _filedialog = dialogs
        save_in_place = MagicMock()
        monkeypatch.setattr(app_module, "save_in_place", save_in_place)
        window = _open(make_app, tone)
        window._gain()
        window._source = str(tone.with_suffix(".mp3"))

        window._save_over_original()

        messagebox.showwarning.assert_called_once()
        save_in_place.assert_not_called()
        assert window._last_save_batch is None

    def test_save_over_write_error_is_reported(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        window = _open(make_app, tone)
        window._gain()

        def _fail(*args: Any, **kwargs: Any) -> str:
            raise OSError("permission denied")

        monkeypatch.setattr(app_module, "save_in_place", _fail)
        window._save_over_original()

        showerror.assert_called_once()
        assert window._last_save_batch is None
        assert window.status_var.get() == "The edit could not be written."

    def test_save_over_without_a_file_warns(
        self, make_app: Any, dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        messagebox, _filedialog = dialogs
        window = make_app()
        window._save_over_original()
        messagebox.showwarning.assert_called_once()

    def test_undo_save_cancel_keeps_batch(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        window = _open(make_app, tone)
        window._gain()
        window._save_over_original()
        batch = window._last_save_batch

        messagebox.askyesno.return_value = False
        window._undo_save()

        assert window._last_save_batch == batch
        assert str(window._controls.undo_save_button.cget("state")) == "normal"

    def test_undo_save_without_a_batch_does_nothing(
        self, make_app: Any, tone: Path, dialogs: tuple[MagicMock, MagicMock]
    ) -> None:
        messagebox, _filedialog = dialogs
        window = _open(make_app, tone)
        window._undo_save()
        messagebox.askyesno.assert_not_called()

    def test_undo_save_reports_a_partial_failure(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        window = _open(make_app, tone)
        window._gain()
        window._save_over_original()
        batch = window._last_save_batch

        class _Result:
            failed = 1
            errors = ["locked file"]

        monkeypatch.setattr(app_module, "restore_in_place", lambda _batch: _Result())
        window._undo_save()

        assert window._last_save_batch == batch
        assert window.status_var.get() == "The saved edit could not be fully undone."
        assert str(window._controls.undo_save_button.cget("state")) == "normal"

    def test_undo_save_reports_an_exception(
        self,
        make_app: Any,
        tone: Path,
        dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        messagebox, _filedialog = dialogs
        messagebox.askyesno.return_value = True
        window = _open(make_app, tone)
        window._gain()
        window._save_over_original()

        def _fail(_batch: str) -> Any:
            raise OSError("database locked")

        monkeypatch.setattr(app_module, "restore_in_place", _fail)
        window._undo_save()

        messagebox.showerror.assert_called_once()
        assert window._last_save_batch is not None


class TestHelp:
    def test_quick_help_button_opens_the_section_index(self, make_app: Any) -> None:
        window = make_app()
        buttons = buttons_by_text(window.root)
        assert "Quick Help" in buttons
        assert "Help" in buttons
        assert "Glossary" in buttons
        assert packed_button_labels(buttons["Quick Help"].master) == [
            "Glossary",
            "Help",
            "Quick Help",
        ]
        assert_quick_help_index(
            window.root,
            buttons["Quick Help"].invoke,
            title="Waveform Editor",
            guide_file=window.HELP_GUIDE,
        )

    def test_help_and_glossary_buttons_call_the_ui_helpers(
        self, make_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import platform_utils, ui_helpers

        window = make_app()
        buttons = buttons_by_text(window.root)
        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )

        buttons["Help"].invoke()
        buttons["Glossary"].invoke()

        assert opened == [
            (window.HELP_GUIDE, None),
            (platform_utils.GLOSSARY_GUIDE, None),
        ]

    def test_help_guide_is_shipped(self, make_app: Any) -> None:
        window = make_app()
        repo_root = Path(__file__).resolve().parents[2]
        guide = (
            repo_root
            / "documentation"
            / "user_guides"
            / "individual_programs"
            / "waveform_editor"
            / window.HELP_GUIDE
        )
        assert guide.is_file(), f"{guide} is missing"


class TestWindowPreferences:
    """W4-6: the window opens on saved values and saves user edits."""

    def test_saved_values_seed_a_fresh_window(
        self, make_app: Any, isolated_preferences: Path
    ) -> None:
        prefs.save_edits("crop:0-1")
        prefs.save_in_place(True)
        prefs.save_output_dir("D:/saved-out")
        prefs.save_format("flac")

        window = make_app()

        assert window.script_var.get() == "crop:0-1"
        assert window.in_place_var.get() is True
        assert window.output_dir_var.get() == "D:/saved-out"
        assert window.output_format_var.get() == "flac"

    def test_path_launch_opens_with_transitional_saved_options(
        self,
        make_app: Any,
        tone: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        prefs.save_edits("crop:0-")
        prefs.save_in_place(True)
        prefs.save_output_dir("D:/saved-out")
        prefs.save_format("auto")
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(tone)])

        window = make_app()

        assert window.path_var.get() == str(tone)
        assert window.script_var.get() == "crop:0-"
        assert window.in_place_var.get() is True
        assert window.output_dir_var.get() == "D:/saved-out"
        caption = str(window._controls.validation_label.cget("text"))
        assert "crop needs a START-END range" in caption
        window.script_var.set("gain:-3")
        caption = str(window._controls.validation_label.cget("text"))
        assert "output folder" in caption

    def test_user_edits_save_to_the_shared_store(
        self, make_app: Any, isolated_preferences: Path
    ) -> None:
        window = make_app()

        window.script_var.set("gain:-3")
        window.in_place_var.set(True)
        window.output_dir_var.set("D:/window-out")
        window.output_format_var.set("wav")

        assert prefs.load_edits() == "gain:-3"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/window-out"
        assert prefs.load_format() == "wav"

    def test_driver_flags_override_for_the_run_and_do_not_save(
        self,
        make_app: Any,
        tone: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        prefs.save_edits("crop:0-1")
        prefs.save_in_place(True)
        prefs.save_output_dir("D:/saved-out")
        prefs.save_format("auto")
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Waveform_Editor.pyw",
                str(tone),
                "--edit",
                "gain:-3",
                "--output-dir",
                str(tmp_path / "run-out"),
                "--format",
                "wav",
                "--no-in-place",
                "--dry",
            ],
        )

        window = make_app()

        assert window.script_var.get() == "gain:-3"
        assert window.in_place_var.get() is False
        assert window.output_dir_var.get() == str(tmp_path / "run-out")
        assert window.output_format_var.get() == "wav"
        assert "Dry Run launch" in window.status_var.get()
        assert prefs.load_edits() == "crop:0-1"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/saved-out"
        assert prefs.load_format() == "auto"

    def test_omitted_launcher_flags_keep_saved_values(
        self,
        make_app: Any,
        tone: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        prefs.save_edits("crop:0-1")
        prefs.save_in_place(False)
        prefs.save_output_dir("D:/saved-out")
        prefs.save_format("auto")
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(tone)])

        window = make_app()

        assert window.script_var.get() == "crop:0-1"
        assert window.in_place_var.get() is False
        assert window.output_dir_var.get() == "D:/saved-out"
        assert window.output_format_var.get() == "auto"
        assert prefs.load_edits() == "crop:0-1"
        assert prefs.load_in_place() is False

    def test_omitted_in_place_switch_keeps_saved_true(
        self,
        make_app: Any,
        tone: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        prefs.save_edits("crop:0-1")
        prefs.save_in_place(True)
        prefs.save_output_dir("")
        prefs.save_format("auto")
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(tone)])

        window = make_app()

        assert window.in_place_var.get() is True
        assert window.output_dir_var.get() == ""
        assert window.output_format_var.get() == "auto"
        assert prefs.load_in_place() is True

    def test_browse_output_uses_the_shared_title_without_saving(
        self,
        make_app: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            waveform_rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        window = make_app()

        window._browse_output()

        assert calls[-1]["title"] == parameters.OUTPUT_DIALOG_TITLE
        assert window.output_dir_var.get() == ""
        assert prefs.load_output_dir() == ""

    def test_startup_and_driver_launch_save_no_preferences(
        self,
        make_app: Any,
        tone: Path,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Path,
    ) -> None:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Waveform_Editor.pyw",
                str(tone),
                "--edit",
                "gain:-3",
                "--dry",
            ],
        )
        make_app()

        assert not isolated_preferences.exists()


class TestLauncher:
    """W4-6: a refused launch is recorded before any window exists."""

    def test_a_refused_launch_is_recorded_before_tk_starts(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import launcher

        recorded: list[tuple[str, str]] = []
        monkeypatch.setattr(
            launcher,
            "record_launch_failure",
            lambda script, reason: recorded.append((script, reason)),
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["Waveform_Editor.pyw", str(tmp_path), "--edit", "nope:0-1"],
        )
        monkeypatch.setattr(app_module.tk, "Tk", lambda: pytest.fail("Tk started"))

        with pytest.raises(SystemExit) as exc:
            app_module.main()

        assert exc.value.code == 1
        assert recorded and "Unknown edit" in recorded[0][1]


class TestMain:
    @pytest.fixture(autouse=True)
    def _fake_theme(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(styles, "bootstrap_theme", lambda: None)

    def test_path_launch_with_saved_partial_and_conflict_starts_window(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tone: Path,
        isolated_preferences: Path,
    ) -> None:
        import sys

        prefs.save_edits("crop:0-")
        prefs.save_in_place(True)
        prefs.save_output_dir("D:/saved-out")
        prefs.save_format("auto")
        opened: list[dict[str, object]] = []

        class _FakeRoot:
            def mainloop(self) -> None:
                opened.append({"mainloop": True})

        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(tone)])
        monkeypatch.setattr(app_module.tk, "Tk", lambda: _FakeRoot())
        monkeypatch.setattr(
            app_module,
            "WaveformEditorApp",
            lambda root, **kwargs: opened.append(kwargs),
        )

        app_module.main()

        assert opened[0]["path"] == str(tone)
        assert opened[0]["apply_argv"] is False
        assert any(item.get("mainloop") is True for item in opened)

    def test_no_arguments_opens_an_empty_window(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import sys

        opened: list[dict[str, object]] = []

        class _FakeRoot:
            def mainloop(self) -> None:
                opened.append({"mainloop": True})

        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])
        monkeypatch.setattr(app_module.tk, "Tk", lambda: _FakeRoot())
        monkeypatch.setattr(
            app_module,
            "WaveformEditorApp",
            lambda root, **kwargs: opened.append(kwargs),
        )

        app_module.main()

        assert opened[0]["path"] == ""
        assert opened[0]["apply_argv"] is False
        parsed = opened[0]["parsed"]
        assert parsed.folder_path == ""
        assert parsed.edits == ""
        assert parsed.dry_run is False
        assert any(item.get("mainloop") is True for item in opened)

    def test_driver_dry_run_and_live_handshake_reach_the_window(
        self, monkeypatch: pytest.MonkeyPatch, tone: Path
    ) -> None:
        import sys

        opened: list[dict[str, object]] = []

        class _FakeRoot:
            def mainloop(self) -> None:
                opened.append({"mainloop": True})

        monkeypatch.setattr(app_module.tk, "Tk", lambda: _FakeRoot())
        monkeypatch.setattr(
            app_module,
            "WaveformEditorApp",
            lambda root, **kwargs: opened.append(kwargs),
        )
        argv = [
            "Waveform_Editor.pyw",
            str(tone),
            "--edit",
            "gain:-3",
            "--output-dir",
            str(tone.parent / "out"),
            "--format",
            "flac",
            "--dry",
            "--start",
            "--end",
        ]
        monkeypatch.setattr(sys, "argv", argv)

        app_module.main()

        assert opened[0]["path"] == str(tone)
        parsed = opened[0]["parsed"]
        assert parsed.edits == "gain:-3"
        assert parsed.output_dir == str(tone.parent / "out")
        assert parsed.format == "flac"
        assert parsed.in_place is False
        assert parsed.dry_run is True
        assert parsed.edits_given is True
        assert parsed.output_dir_given is True
        assert parsed.format_given is True

        opened.clear()
        monkeypatch.setattr(
            sys,
            "argv",
            ["Waveform_Editor.pyw", str(tone), "--edit", "gain:-3", "--live"],
        )
        app_module.main()
        assert opened[0]["parsed"].dry_run is False

    def test_invalid_arguments_exit_with_code_one(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        import sys

        monkeypatch.setattr(app_module.tk, "Tk", lambda: pytest.fail("no window"))
        monkeypatch.setattr(
            sys, "argv", ["Waveform_Editor.pyw", str(tmp_path), "--edit", "bad"]
        )
        with pytest.raises(SystemExit) as excinfo:
            app_module.main()
        assert excinfo.value.code == 1

    def test_missing_path_exits_before_opening_a_window(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        import sys

        monkeypatch.setattr(app_module.tk, "Tk", lambda: pytest.fail("no window"))
        monkeypatch.setattr(
            sys,
            "argv",
            ["Waveform_Editor.pyw", str(tmp_path / "nope"), "--edit", "gain:-3"],
        )
        with pytest.raises(SystemExit) as excinfo:
            app_module.main()
        assert excinfo.value.code == 1
