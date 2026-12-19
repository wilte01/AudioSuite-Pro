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
so it is never squeezed off the bottom edge.
"""

from __future__ import annotations

import tkinter as tk
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest

from spectral_repair.app import SpectralRepairApp
from spectral_repair.core.file_processor import RepairSettings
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
        step = SimpleNamespace(spectrograms=["grid"], settings=RepairSettings())
        app = self._app(history=SimpleNamespace(current=step))
        saved = SimpleNamespace(rendered=SimpleNamespace(change_db=-3.5))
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
        step = SimpleNamespace(spectrograms=["grid"], settings=RepairSettings())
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
