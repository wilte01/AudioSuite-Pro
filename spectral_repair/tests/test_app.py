"""Locks for ``app.py``: the window's settings and its saved-step bookkeeping.

The window is driven through ``object.__new__`` with stand-in variables, the
pattern the suite's GUI locks use, so no mainloop is needed and no widget is
built on the shared Tk root by accident.

Changed in 3.0.0: new locks for the editor's settings and dirty state
(F-M2 order #5).
"""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np
import pytest

from spectral_repair.app import SpectralRepairApp
from spectral_repair.core.file_processor import RepairSettings
from spectral_repair.core.stft import analyse
from spectral_repair.core.undo import EditHistory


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
        from types import SimpleNamespace

        app = self._app()
        restored = SimpleNamespace(failed=0, errors=[])
        with (
            pytest.MonkeyPatch.context() as mp,
        ):
            mp.setattr("spectral_repair.app.messagebox.askyesno", lambda *a: True)
            mp.setattr("spectral_repair.app.restore", lambda batch: restored)
            app._undo_save()
        assert app._last_save_batch is None
        app._open_path.assert_called_once_with("song.wav")
        assert "Restored" in app._results.status.call_args.args[0]

    def test_no_keeps_the_save_batch_and_touches_nothing(self) -> None:
        from types import SimpleNamespace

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
