"""Locks for ``app.py``: the window's settings and its saved-step bookkeeping.

The window is driven through ``object.__new__`` with stand-in variables, the
pattern the suite's GUI locks use, so no mainloop is needed and no widget is
built on the shared Tk root by accident.

Changed in 3.0.0: new locks for the editor's settings and dirty state
(F-M2 order #5).
Changed in 3.5.1: Save and the undo-save failure paths are locked, and the
single-item ``with`` in the restore test is simplified. Follow-up locks the
Quick Help button and its section index.
Changed in 3.6.0: locks that the report strip is packed before the spectrogram
so it is never squeezed off the bottom edge.  Adds locks for the ordered region
list, Apply All, per-region reports and the looped preview (WP-2).
Changed in 4.1.0: W4-2 locks the shared preferences, run-only CLI overrides and
real-window/card lifecycle.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tkinter as tk
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from pydub import AudioSegment

from spectral_repair.app import SpectralRepairApp
from spectral_repair.core.file_processor import RepairSettings
from spectral_repair.core.ops import RegionReport, RenderedBand, RepairReport
from spectral_repair.core.selection import TimeFreqSelection
from spectral_repair.core.stft import analyse
from spectral_repair.core.undo import EditHistory
from tests.quick_help import (
    assert_quick_help_index,
    buttons_by_text,
    packed_button_labels,
)
from tests.tk_cleanup import destroy_tk_tree


def _app(**values: str) -> SpectralRepairApp:
    """Return an app whose panel variables hold *values*."""
    app = object.__new__(SpectralRepairApp)
    for name, value in {
        "op_var": "attenuate",
        "band_var": "900-1100",
        "start_var": "0",
        "end_var": "0",
        "db_var": "-18",
        "method_var": "interpolate",
        "n_fft_var": "2048",
        **values,
    }.items():
        variable = MagicMock()
        variable.get.return_value = value
        setattr(app, name, variable)
    return app


class TestSettings:
    def test_the_panel_builds_the_repair_it_shows(self) -> None:
        settings = _app()._settings_from_widgets()

        assert settings.operation == "attenuate"
        assert (settings.band_low_hz, settings.band_high_hz) == (900.0, 1100.0)
        assert settings.attenuation_db == -18.0
        assert settings.n_fft == 2048

    def test_a_malformed_band_names_the_problem(self) -> None:
        with pytest.raises(ValueError, match="band"):
            _app(band_var="60-50")._settings_from_widgets()

    def test_a_text_field_that_is_not_a_number_is_refused(self) -> None:
        with pytest.raises(ValueError):
            _app(db_var="loud")._settings_from_widgets()

    def test_an_edit_is_pinned_to_the_opened_grid(self) -> None:
        app = _app(n_fft_var="1024")
        signal = np.zeros(2048)
        app._history = EditHistory((analyse(signal, 44_100, n_fft=2048),))

        settings = app._document_settings(app._settings_from_widgets())

        assert settings.n_fft == 2048
        assert app._settings_from_widgets().n_fft == 1024


class TestDirtyState:
    def test_a_fresh_document_is_not_dirty(self) -> None:
        app = object.__new__(SpectralRepairApp)
        app._history = EditHistory((analyse(np.zeros(2048), 44_100),))
        app._saved_step = app._history.current

        assert app._history.current is app._saved_step

        app._history.push(app._history.current.spectrograms, "gain")
        assert app._history.current is not app._saved_step

    def test_settings_are_never_required_by_the_dirty_check(self) -> None:
        app = object.__new__(SpectralRepairApp)
        app._history = EditHistory((analyse(np.zeros(512), 44_100),))
        app._saved_step = None

        assert isinstance(app._history.current.spectrograms[0].n_fft, int)
        assert RepairSettings().operation == "attenuate"


# Changed in 3.4.0: Undo Save puts the file back as it was before the last save.
class TestUndoSave:
    """The window's Undo Save asks first and reverts the saved batch."""

    def _app(self, batch: str | None = "batch-1") -> SpectralRepairApp:
        app = object.__new__(SpectralRepairApp)
        app._last_save_batch = batch
        app._source = "song.wav"
        app._results = MagicMock()
        app._open_path = MagicMock()
        return app

    def test_yes_restores_the_file_and_clears_the_save_batch(self) -> None:
        app = self._app()
        restored = SimpleNamespace(failed=0, errors=[])
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr("spectral_repair.app.messagebox.askyesno", lambda *a: True)
            mp.setattr("spectral_repair.app.restore", lambda batch: restored)
            app._undo_save()
        assert app._last_save_batch is None
        app._open_path.assert_called_once_with("song.wav")
        assert "Restored" in app._results.status.call_args.args[0]

    def test_no_keeps_the_save_batch_and_touches_nothing(self) -> None:
        app = self._app()
        called: list[str] = []
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr("spectral_repair.app.messagebox.askyesno", lambda *a: False)
            mp.setattr(
                "spectral_repair.app.restore",
                lambda batch: called.append(batch) or SimpleNamespace(),
            )
            app._undo_save()
        assert app._last_save_batch == "batch-1"
        assert called == []
        app._open_path.assert_not_called()

    def test_without_a_saved_batch_the_button_does_nothing(self) -> None:
        app = self._app(batch=None)
        app._undo_save()
        app._open_path.assert_not_called()

    def test_a_restore_error_shows_a_message_and_keeps_the_batch(
        self, monkeypatch
    ) -> None:
        app = self._app()
        showerror = MagicMock()
        monkeypatch.setattr("spectral_repair.app.messagebox.askyesno", lambda *a: True)
        monkeypatch.setattr(
            "spectral_repair.app.restore",
            MagicMock(side_effect=RuntimeError("locked")),
        )
        monkeypatch.setattr("spectral_repair.app.messagebox.showerror", showerror)

        app._undo_save()

        assert showerror.call_args.args[0] == "Undo Failed"
        assert app._last_save_batch == "batch-1"
        app._open_path.assert_not_called()

    def test_a_partial_restore_keeps_the_batch_and_says_so(self, monkeypatch) -> None:
        app = self._app()
        monkeypatch.setattr("spectral_repair.app.messagebox.askyesno", lambda *a: True)
        monkeypatch.setattr(
            "spectral_repair.app.restore",
            lambda batch: SimpleNamespace(failed=1, errors=["song.wav"]),
        )

        app._undo_save()

        assert app._last_save_batch == "batch-1"
        app._open_path.assert_not_called()
        assert (
            app._results.status.call_args.args[0]
            == "The saved repair could not be fully undone."
        )


@contextmanager
def _batch(batch_id: str = "batch-1234"):
    """Stand-in for the shared undo batch context manager."""
    yield batch_id


# Changed in 3.5.1: Save success, missing file and failure are locked.
class TestSave:
    """The window's Save writes over the source and records the batch."""

    def _app(self, *, history=None, audio="audio") -> SpectralRepairApp:
        app = object.__new__(SpectralRepairApp)
        app._history = history
        app._audio = audio
        app._source = "song.wav"
        app._showing_before = False
        app._saved_step = None
        app._last_save_batch = None
        app._results = MagicMock()
        app._refresh_buttons = MagicMock()
        return app

    def test_a_save_records_the_batch_and_its_step(self, monkeypatch) -> None:
        step = SimpleNamespace(
            spectrograms=["grid"], settings=RepairSettings(), report=None
        )
        app = self._app(history=SimpleNamespace(current=step))
        saved = SimpleNamespace(rendered=SimpleNamespace(change_db=3.5))
        save = MagicMock(return_value=saved)
        monkeypatch.setattr("spectral_repair.app.open_batch", _batch)
        monkeypatch.setattr("spectral_repair.app.save_repair", save)

        app._save()

        save.assert_called_once_with("song.wav", "audio", ["grid"], step.settings)
        assert app._saved_step is step
        assert app._last_save_batch == "batch-1234"
        app._refresh_buttons.assert_called_once()
        status = app._results.status.call_args.args[0]
        assert "Saved song.wav" in status
        assert "-3.5 dB in the audio" in status
        assert "batch-12" in status

    def test_a_multi_region_save_reports_the_aggregate_audio_figure(
        self, monkeypatch
    ) -> None:
        report = RepairReport(
            operation="attenuate",
            cells_changed=10,
            bins_changed=2,
            frames_changed=5,
            band_before_db=-20.0,
            band_after_db=-34.0,
            neighbour_change_db=0.0,
            rendered=RenderedBand(before_db=-10.0, after_db=-24.0),
            regions=(
                RegionReport(
                    label="Region 1: 100-200 Hz, 0.100-0.200 s",
                    cells_changed=5,
                    bins_changed=1,
                    frames_changed=5,
                    band_before_db=-20.0,
                    band_after_db=-34.0,
                    neighbour_change_db=0.0,
                ),
                RegionReport(
                    label="Region 2: 300-400 Hz, 0.400-0.500 s",
                    cells_changed=5,
                    bins_changed=1,
                    frames_changed=5,
                    band_before_db=-20.0,
                    band_after_db=-34.0,
                    neighbour_change_db=0.0,
                ),
            ),
        )
        step = SimpleNamespace(
            spectrograms=["grid"], settings=RepairSettings(), report=report
        )
        app = self._app(history=SimpleNamespace(current=step))
        save = MagicMock(return_value=SimpleNamespace(rendered=None))
        monkeypatch.setattr("spectral_repair.app.open_batch", _batch)
        monkeypatch.setattr("spectral_repair.app.save_repair", save)

        app._save()

        save.assert_called_once_with("song.wav", "audio", ["grid"], None)
        status = app._results.status.call_args.args[0]
        assert "2 regions, band -14.0 dB in the audio" in status

    def test_save_without_a_file_warns_and_writes_nothing(self, monkeypatch) -> None:
        app = self._app(history=None, audio=None)
        warning = MagicMock()
        monkeypatch.setattr("spectral_repair.app.messagebox.showwarning", warning)

        app._save()

        warning.assert_called_once_with("No File", "Open an audio file first.")
        app._refresh_buttons.assert_not_called()

    def test_a_failed_save_reports_it_and_keeps_the_saved_state(
        self, monkeypatch
    ) -> None:
        step = SimpleNamespace(
            spectrograms=["grid"], settings=RepairSettings(), report=None
        )
        app = self._app(history=SimpleNamespace(current=step))
        error = OSError("disk full")
        reported = MagicMock()
        monkeypatch.setattr("spectral_repair.app.open_batch", _batch)
        monkeypatch.setattr(
            "spectral_repair.app.save_repair", MagicMock(side_effect=error)
        )
        monkeypatch.setattr("spectral_repair.app.show_error_from_exception", reported)

        app._save()

        reported.assert_called_once_with(error, title="Save Error")
        assert app._last_save_batch is None
        assert app._saved_step is None
        app._refresh_buttons.assert_not_called()
        assert (
            app._results.status.call_args.args[0] == "The repair could not be written."
        )


class TestQuickHelp:
    """Changed in 3.5.1: Quick Help opens the repair guide section index."""

    def test_the_quick_help_button_opens_the_section_index(self, root) -> None:
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            app = SpectralRepairApp(top)
            buttons = buttons_by_text(top)
            assert "Quick Help" in buttons, "Spectral Repair has no Quick Help button"
            assert packed_button_labels(buttons["Quick Help"].master) == [
                "Glossary",
                "Help",
                "Quick Help",
            ]
            assert_quick_help_index(
                top,
                buttons["Quick Help"].invoke,
                title="Spectral Repair",
                guide_file=app.HELP_GUIDE,
            )
        finally:
            destroy_tk_tree(top)


class TestLayout:
    """Changed in 3.6.0: the report strip keeps its rows below the canvas."""

    def test_the_report_strip_is_packed_before_the_canvas(self, root) -> None:
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            app = SpectralRepairApp(top)
            results_frame = app._results.status_label.master
            canvas_frame = app._canvas.widget.master
            right = results_frame.master
            slaves = right.pack_slaves()

            assert slaves.index(results_frame) < slaves.index(canvas_frame)
            assert str(results_frame.pack_info()["side"]) == "bottom"
            assert str(canvas_frame.pack_info()["side"]) == "top"
            assert int(str(canvas_frame.pack_info()["expand"])) == 1
        finally:
            destroy_tk_tree(top)


@contextmanager
def _window(root, tmp_path):
    """Open a real Spectral Repair window on a tone file."""
    top = tk.Toplevel(root)
    top.withdraw()
    app = SpectralRepairApp(top)
    source = tmp_path / "source.wav"
    times = np.arange(44_100) / 44_100
    samples = 0.3 * np.sin(2 * np.pi * 440.0 * times) + 0.2 * np.sin(
        2 * np.pi * 660.0 * times
    )
    pcm = np.clip(np.round(samples * 32767.0), -32768, 32767).astype(np.int16)
    AudioSegment(
        data=pcm.tobytes(), sample_width=2, frame_rate=44_100, channels=1
    ).export(str(source), format="wav")
    try:
        app._open_path(str(source))
        yield app, source
    finally:
        app._clear_previews()
        destroy_tk_tree(top)


class TestRegionsAndPreview:
    """Changed in 3.6.0: the window keeps regions, applies them and loans previews."""

    def test_drag_and_add_keep_ordered_regions_and_active_selection(
        self, root, tmp_path
    ) -> None:
        with _window(root, tmp_path) as (app, _source):
            app._on_selection(TimeFreqSelection(0.2, 0.4, 400.4, 500.6))

            assert len(app._regions) == 1
            assert app._regions.active_index == 0
            assert app._controls.region_list.size() == 1
            assert app._controls.region_list.get(0) == (
                "1. 400.4-500.6 Hz, 0.200-0.400 s"
            )
            assert app.band_var.get() == "400.4-500.6"
            assert len(app._canvas._markers) == 1

            app.band_var.set("600-700")
            app.start_var.set("0.600")
            app.end_var.set("0.800")
            app._add_region()

            assert len(app._regions) == 2
            assert app._regions.active_index == 1
            assert app._controls.region_list.size() == 2
            assert app._controls.region_list.get(1) == "2. 600-700 Hz, 0.600-0.800 s"
            assert len(app._canvas._markers) == 2

            app._controls.region_list.selection_clear(0, tk.END)
            app._controls.region_list.selection_set(0)
            app._on_region_select()

            assert app._regions.active_index == 0
            assert app.band_var.get() == "400.4-500.6"
            assert app.start_var.get() == "0.200"
            assert str(app._controls.remove_region_button["state"]) == "normal"

            app._remove_region()
            assert len(app._regions) == 1
            assert app._regions.active_index == 0
            assert app.band_var.get() == "600-700"
            app._remove_region()
            assert len(app._regions) == 0
            assert app._regions.active is None
            assert str(app._controls.remove_region_button["state"]) == "disabled"

    def test_apply_all_repairs_every_region_and_undo_redo_walk_the_edit(
        self, root, tmp_path
    ) -> None:
        with _window(root, tmp_path) as (app, source):
            before_digest = hashlib.sha256(source.read_bytes()).hexdigest()
            before_mtime = source.stat().st_mtime_ns
            app._on_selection(TimeFreqSelection(0.2, 0.4, 400.0, 500.0))
            app.band_var.set("600-700")
            app.start_var.set("0.600")
            app.end_var.set("0.800")
            app.db_var.set("-18")
            app._add_region()
            app.band_var.set("not-a-band")
            app.start_var.set("not-a-time")

            app._apply_all()

            current = app._history.current
            assert current.report is not None
            assert len(current.report.regions) == 2
            assert current.report.regions[0].label.startswith("Region 1:")
            assert current.report.regions[1].label.startswith("Region 2:")
            assert all(item.rendered is not None for item in current.report.regions)
            assert current.report.rendered is not None
            shown = app._results.report_text.get("1.0", tk.END)
            assert shown.splitlines()[0] == "Operation: Attenuate 2 regions by -18.0 dB"
            assert "Regions repaired: 2" in shown
            assert "Region 1: 400-500 Hz, 0.200-0.400 s" in shown
            assert "Region 2: 600-700 Hz, 0.600-0.800 s" in shown
            assert hashlib.sha256(source.read_bytes()).hexdigest() == before_digest
            assert source.stat().st_mtime_ns == before_mtime

            app._undo()
            assert app._history.current is app._saved_step
            app._redo()
            assert app._history.current.report is not None
            assert len(app._history.current.report.regions) == 2

            app._on_selection(TimeFreqSelection(0.3, 0.5, 450.0, 550.0))
            before_overlap = app._history.current
            app._apply_all()
            assert app._history.current is before_overlap
            assert "overlaps Region 1" in app._results.status_label.cget("text")

            app.band_var.set("not-a-band")
            app.start_var.set("not-a-time")
            app._remove_region()
            app._remove_region()
            app._remove_region()
            assert len(app._regions) == 0
            app._apply_all()
            assert app._history.current is before_overlap
            assert "Add at least one region" in app._results.status_label.cget("text")

    def test_apply_uses_typed_fields_after_a_drag(self, root, tmp_path) -> None:
        with _window(root, tmp_path) as (app, _source):
            app._on_selection(TimeFreqSelection(0.2, 0.4, 400.0, 500.0))
            app.band_var.set("600-700")
            app.start_var.set("0.600")
            app.end_var.set("0.800")
            app._add_region()
            app._controls.region_list.selection_clear(0, tk.END)
            app._controls.region_list.selection_set(0)
            app._on_region_select()
            before = app._history.current.spectrograms
            app.band_var.set("600-700")
            app.start_var.set("0.100")
            app.end_var.set("0.150")

            app._apply()

            current = app._history.current
            assert current.report is not None
            assert current.report.regions == ()
            typed = TimeFreqSelection(0.1, 0.15, 600.0, 700.0).mask(before[0])
            first = TimeFreqSelection(0.2, 0.4, 400.0, 500.0).mask(before[0])
            second = TimeFreqSelection(0.6, 0.8, 600.0, 700.0).mask(before[0])
            assert not np.array_equal(
                current.spectrograms[0].data[typed], before[0].data[typed]
            )
            assert np.array_equal(
                current.spectrograms[0].data[first], before[0].data[first]
            )
            assert np.array_equal(
                current.spectrograms[0].data[second], before[0].data[second]
            )
            shown = app._results.report_text.get("1.0", tk.END)
            assert "Regions repaired:" not in shown
            assert "Cells changed:" in shown

    def test_preview_before_and_after_loop_without_touching_the_source(
        self, root, tmp_path, monkeypatch
    ) -> None:
        with _window(root, tmp_path) as (app, source):
            app._on_selection(TimeFreqSelection(0.2, 0.4, 400.0, 500.0))
            before_digest = hashlib.sha256(source.read_bytes()).hexdigest()
            before_mtime = source.stat().st_mtime_ns
            calls: list[tuple[Path, dict[str, object]]] = []
            stops: list[bool] = []
            playing = [True]

            def _play(path, *args, **kwargs):
                calls.append((Path(path), kwargs))
                return playing[0]

            monkeypatch.setattr("spectral_repair.app.audio_playback.play_audio", _play)
            monkeypatch.setattr(
                "spectral_repair.app.audio_playback.stop_playback",
                lambda: stops.append(True),
            )

            app._preview_audio(after=False)
            assert len(calls) == 1
            before_path, before_kwargs = calls[-1]
            assert before_kwargs == {"loop": True}
            assert before_path.name == "preview_before.wav"
            assert before_path.is_file()
            assert abs(len(AudioSegment.from_file(before_path)) - 200) <= 5
            source_audio = AudioSegment.from_file(source)
            expected = source_audio[200:400]
            actual = AudioSegment.from_file(before_path)
            assert np.array_equal(
                np.asarray(actual.get_array_of_samples()),
                np.asarray(expected.get_array_of_samples()),
            )

            app._preview_audio(after=True)
            assert len(calls) == 2
            after_path, after_kwargs = calls[-1]
            assert after_kwargs == {"loop": True}
            assert after_path.name == "preview_after.wav"
            assert after_path.is_file()
            assert abs(len(AudioSegment.from_file(after_path)) - 200) <= 5
            assert before_path.read_bytes() != after_path.read_bytes()
            assert len(stops) == 2
            assert app._history.current is app._saved_step
            assert hashlib.sha256(source.read_bytes()).hexdigest() == before_digest
            assert source.stat().st_mtime_ns == before_mtime

            app._stop_preview()
            assert len(stops) == 3
            folder = before_path.parent
            assert not before_path.exists()
            assert not after_path.exists()
            assert not folder.exists()

            playing[0] = False
            app._preview_audio(after=False)
            assert app._preview_dir is None
            assert not folder.exists()
            assert "playback" in app._results.status_label.cget("text").lower()

            with monkeypatch.context() as mp:
                mp.setattr(
                    AudioSegment,
                    "export",
                    MagicMock(side_effect=OSError("disk full")),
                )
                app._preview_audio(after=False)
            assert app._preview_dir is None
            assert not folder.exists()
            status = app._results.status_label.cget("text")
            assert "Could not prepare the preview" in status

            calls_before = len(calls)
            app.band_var.set("30000-40000")
            app.start_var.set("0.200")
            app.end_var.set("0.400")
            for after in (False, True):
                app._preview_audio(after=after)
                status = app._results.status_label.cget("text")
                assert "covers no cells" in status.lower()
            assert len(calls) == calls_before

    def test_close_stops_playback_and_removes_preview_files(
        self, tmp_path, monkeypatch
    ) -> None:
        app = object.__new__(SpectralRepairApp)
        app._preview_dir = tmp_path / "previews"
        app._preview_dir.mkdir()
        leftover = app._preview_dir / "preview_before.wav"
        leftover.write_bytes(b"preview")
        app.root = MagicMock()
        stopped = MagicMock()
        monkeypatch.setattr("spectral_repair.app.audio_playback.stop_playback", stopped)

        app._on_close()

        stopped.assert_called_once()
        app.root.destroy.assert_called_once()
        assert not leftover.exists()
        assert app._preview_dir is None


@pytest.fixture()
def isolated_spectral_prefs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Keep preference reads and writes away from the developer's config."""
    from audio_suite_shared import suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _tone_file(path: Path) -> Path:
    """Write a short WAV the window can open."""
    times = np.arange(11_025) / 44_100.0
    samples = (0.2 * np.sin(2 * np.pi * 440.0 * times) * 32767.0).astype(np.int16)
    AudioSegment(
        data=samples.tobytes(),
        sample_width=2,
        frame_rate=44_100,
        channels=1,
    ).export(str(path), format="wav")
    return path


class TestSharedPreferencesAndRunOnlyOverrides:
    """W4-2: edits save, and CLI overrides never rewrite the saved store."""

    @pytest.fixture(autouse=True)
    def _isolate(self, isolated_spectral_prefs: Path) -> None:
        """Give every lifecycle test its own config file."""

    @staticmethod
    def _build(root: tk.Tk, monkeypatch: pytest.MonkeyPatch, argv: list[str]):
        from spectral_repair.utils import cli_args

        top = tk.Toplevel(root)
        top.withdraw()
        monkeypatch.setattr(sys, "argv", argv)
        parsed = cli_args.parse(argv)
        with patch(
            "spectral_repair.app.bootstrap_tool_app",
            return_value=(MagicMock(), None),
        ):
            try:
                app = SpectralRepairApp(top, path=parsed.folder_path, cli=parsed)
            except Exception:
                top.destroy()
                raise
        root.update()
        return app, top

    @staticmethod
    def _saved_snapshot() -> dict[str, object]:
        from audio_suite_shared import suite_config

        suite_config._invalidate_cache()
        if not suite_config.CONFIG_PATH.exists():
            return {}
        return json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))

    @staticmethod
    def _values(app: SpectralRepairApp) -> dict[str, str]:
        return {
            "op": app.op_var.get(),
            "band": app.band_var.get(),
            "start": app.start_var.get(),
            "end": app.end_var.get(),
            "db": app.db_var.get(),
            "method": app.method_var.get(),
            "n_fft": app.n_fft_var.get(),
        }

    def test_fresh_window_opens_on_the_product_defaults(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app, top = self._build(root, monkeypatch, ["Spectral_Repair.pyw"])
        try:
            assert self._values(app) == {
                "op": "attenuate",
                "band": "50-60",
                "start": "0",
                "end": "0",
                "db": "-12",
                "method": "interpolate",
                "n_fft": "2048",
            }
            assert self._saved_snapshot() == {}
        finally:
            destroy_tk_tree(top)

    def test_standalone_launch_restores_saved_values_without_saving(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair.utils import config as prefs

        prefs.save_operation("heal")
        prefs.save_band("400-480")
        prefs.save_start("0.2")
        prefs.save_end("0.8")
        prefs.save_attenuation(-18)
        prefs.save_method("harmonic")
        prefs.save_n_fft(4096)
        before = self._saved_snapshot()

        app, top = self._build(root, monkeypatch, ["Spectral_Repair.pyw"])
        try:
            assert self._values(app) == {
                "op": "heal",
                "band": "400-480",
                "start": "0.2",
                "end": "0.8",
                "db": "-18",
                "method": "harmonic",
                "n_fft": "4096",
            }
            assert self._saved_snapshot() == before
        finally:
            destroy_tk_tree(top)

    def test_user_edits_save_for_the_card(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from spectral_repair.utils import config as prefs

        app, top = self._build(root, monkeypatch, ["Spectral_Repair.pyw"])
        try:
            app.op_var.set("heal")
            app.band_var.set("1200-2600")
            app.start_var.set("1.200")
            app.end_var.set("1.650")
            app.db_var.set("-18")
            app.method_var.set("spectral")
            app.n_fft_var.set("4096")

            assert prefs.load_operation() == "heal"
            assert prefs.load_band() == "1200-2600"
            assert prefs.load_start() == "1.2"
            assert prefs.load_end() == "1.65"
            assert prefs.load_attenuation() == "-18"
            assert prefs.load_method() == "spectral"
            assert prefs.load_n_fft() == "4096"

            state = AppState(master=top)
            assert state.spectral_repair_op.get() == "heal"
            assert state.spectral_repair_band.get() == "1200-2600"
            assert state.spectral_repair_start.get() == "1.2"
            assert state.spectral_repair_end.get() == "1.65"
            assert state.spectral_repair_db.get() == "-18"
            assert state.spectral_repair_method.get() == "spectral"
            assert state.spectral_repair_n_fft.get() == "4096"
        finally:
            destroy_tk_tree(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self, root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair.utils import config as prefs

        prefs.save_operation("heal")
        prefs.save_band("400-480")
        prefs.save_start("0.2")
        prefs.save_end("0.8")
        prefs.save_attenuation(-18)
        prefs.save_method("harmonic")
        prefs.save_n_fft(4096)
        before = self._saved_snapshot()
        source = _tone_file(tmp_path / "tone.wav")

        app, top = self._build(
            root,
            monkeypatch,
            [
                "Spectral_Repair.pyw",
                str(source),
                "--live",
                "--no-start",
                "--no-end",
                "--clear-logs",
                "--no-parallel-run",
                "--op",
                "attenuate",
                "--band",
                "900-1100",
                "--db",
                "-6",
                "--start-s",
                "0.1",
                "--end-s",
                "0.3",
                "--method",
                "interpolate",
                "--n-fft",
                "1024",
            ],
        )
        try:
            assert self._values(app) == {
                "op": "attenuate",
                "band": "900-1100",
                "start": "0.1",
                "end": "0.3",
                "db": "-6",
                "method": "interpolate",
                "n_fft": "1024",
            }
            assert self._saved_snapshot() == before
        finally:
            destroy_tk_tree(top)

    def test_a_partial_cli_override_keeps_the_other_saved_values(
        self, root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair.utils import config as prefs

        prefs.save_operation("heal")
        prefs.save_band("400-480")
        prefs.save_attenuation(-18)
        before = self._saved_snapshot()
        source = _tone_file(tmp_path / "tone.wav")

        app, top = self._build(
            root,
            monkeypatch,
            ["Spectral_Repair.pyw", str(source), "--db", "-6"],
        )
        try:
            assert app.db_var.get() == "-6"
            assert app.op_var.get() == "heal"
            assert app.band_var.get() == "400-480"
            assert app.method_var.get() == "interpolate"
            assert self._saved_snapshot() == before
        finally:
            destroy_tk_tree(top)

    def test_card_edits_save_for_a_fresh_window(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from master_driver.ui.cards import spectral_repair_card
        from spectral_repair.utils import config as prefs

        top = tk.Toplevel(root)
        top.withdraw()
        frame = tk.Frame(top)
        try:
            state = AppState(master=top)
            spectral_repair_card.build(frame, state)
            state.spectral_repair_op.set("heal")
            state.spectral_repair_band.set("900-1100")
            state.spectral_repair_db.set("-18")
            state.spectral_repair_start.set("0.5")
            state.spectral_repair_end.set("0.9")
            state.spectral_repair_method.set("harmonic")
            state.spectral_repair_n_fft.set("4096")
            frame.destroy()

            assert prefs.load_operation() == "heal"
            assert prefs.load_band() == "900-1100"
            assert prefs.load_attenuation() == "-18"
            assert prefs.load_start() == "0.5"
            assert prefs.load_end() == "0.9"
            assert prefs.load_method() == "harmonic"
            assert prefs.load_n_fft() == "4096"

            app, window = self._build(root, monkeypatch, ["Spectral_Repair.pyw"])
            try:
                assert self._values(app) == {
                    "op": "heal",
                    "band": "900-1100",
                    "start": "0.5",
                    "end": "0.9",
                    "db": "-18",
                    "method": "harmonic",
                    "n_fft": "4096",
                }
            finally:
                destroy_tk_tree(window)
        finally:
            destroy_tk_tree(top)

    def test_card_rebuild_does_not_stack_preference_traces(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.state.app_state import AppState
        from master_driver.ui.cards import spectral_repair_card

        top = tk.Toplevel(root)
        top.withdraw()
        try:
            state = AppState(master=top)
            frame = tk.Frame(top)
            spectral_repair_card.build(frame, state)
            frame.destroy()
            frame = tk.Frame(top)
            spectral_repair_card.build(frame, state)
            calls: list[tuple[object, object]] = []
            with patch(
                "audio_suite_shared.suite_config.save_value",
                side_effect=lambda key, value: calls.append((key, value)),
            ):
                state.spectral_repair_db.set("-18")
            frame.destroy()
            assert calls.count(("spectral_repair_db", "-18")) == 1
        finally:
            destroy_tk_tree(top)
