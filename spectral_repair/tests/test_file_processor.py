"""Locks for ``core/file_processor.py``: the band repair, and what it must not touch.

The plan's two acceptance rules live beside the DSP locks in ``test_ops.py``;
these locks cover the layer that turns that theory into a written file:

* a folder run repairs the selected band and leaves the source's tags, bit
  depth and a neighbour band alone;
* a dry run writes nothing at all, and a live run is one undoable batch that a
  single restore reverses byte for byte;
* a file the selection cannot address is skipped, not failed, because a batch
  over a folder contains shorter files than the one that named the band.

Changed in 3.0.0: new locks for the spectral batch repair (F-M2 order #5).
"""
# Changed in 3.3.1: the stop test for this tool's own loop.
# Changed in 3.6.0: locks harmonic segment repair and multi-region reports (WP-2).

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pytest
from pydub import AudioSegment

from spectral_repair.core.file_processor import (
    RepairSettings,
    analyse_segment,
    apply_to_regions,
    apply_to_spectrograms,
    parse_band,
    repair_segment,
    run_spectral_repair,
    save_repair,
)
from spectral_repair.core.selection import SelectionError, TimeFreqSelection
from spectral_repair.core.stft import analyse

SAMPLE_RATE = 44_100


def _tone_samples(frequency: float, *, amplitude: float = 0.4, seconds: float = 1.0):
    """Return a tone's samples at 44.1 kHz."""
    t = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return amplitude * np.sin(2.0 * np.pi * frequency * t)


def _segment(frequencies: tuple[float, ...], *, seconds: float = 1.0) -> AudioSegment:
    """Return a mono 16-bit segment carrying one tone per frequency."""
    samples = sum(_tone_samples(f, seconds=seconds) for f in frequencies)
    pcm = np.clip(np.round(samples * 32767.0), -32768, 32767).astype(np.int16)
    return AudioSegment(
        data=pcm.tobytes(),
        sample_width=2,
        frame_rate=SAMPLE_RATE,
        channels=1,
    )


def _write(path: Path, segment: AudioSegment) -> Path:
    """Write *segment* to *path* as a WAV."""
    segment.export(str(path), format="wav")
    return path


def _samples(segment: AudioSegment) -> np.ndarray:
    """Return a segment's mono samples as floats in [-1, 1)."""
    return np.asarray(segment.get_array_of_samples(), dtype=np.float64) / 32768.0


def _band_energy_db(samples: np.ndarray, low_hz: float, high_hz: float) -> float:
    """Return the energy inside a band, measured on the rendered samples."""
    spec = analyse(samples, SAMPLE_RATE)
    inside = (spec.frequencies >= low_hz) & (spec.frequencies <= high_hz)
    energy = float(np.sum(np.abs(spec.data[inside]) ** 2))
    return 10.0 * np.log10(max(energy, 1e-24))


def _digest(path: Path) -> str:
    """Return the file's SHA-256 digest."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestParseBand:
    def test_a_band_names_its_two_edges(self) -> None:
        assert parse_band("50-60") == (50.0, 60.0)
        assert parse_band(" 1000 - 2500 ") == (1000.0, 2500.0)

    def test_a_reversed_or_malformed_band_is_refused(self) -> None:
        for text in ("60-50", "50", "50-", "-60", "low-high", "1-2-3"):
            with pytest.raises(ValueError):
                parse_band(text)


class TestRepairSegment:
    def test_the_band_drops_and_a_neighbour_does_not(self) -> None:
        audio = _segment((1000.0, 5000.0))
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            attenuation_db=-18.0,
        )

        result = repair_segment(audio, settings)

        assert result.was_modified
        assert result.report is not None
        source = _samples(audio)
        repaired = _samples(result.audio)
        # Measured on the rendered samples, not on the report: a -18 dB request
        # clears 12 dB of the band once the tone's own leakage is included, and
        # the plan asks for "at least the reduction", which is the bound here.
        drop = _band_energy_db(source, 900.0, 1100.0) - _band_energy_db(
            repaired, 900.0, 1100.0
        )
        assert drop >= 12.0
        assert (
            abs(
                _band_energy_db(repaired, 4800.0, 5200.0)
                - _band_energy_db(source, 4800.0, 5200.0)
            )
            < 0.5
        )

    def test_the_report_shows_the_mask_figure_beside_the_audio_figure(
        self,
    ) -> None:
        audio = _segment((1000.0, 5000.0))
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            attenuation_db=-18.0,
        )

        result = repair_segment(audio, settings)

        assert result.report is not None
        rendered = result.report.rendered
        assert rendered is not None
        # What the mask wrote...
        assert result.report.removed_db == pytest.approx(18.0, abs=0.1)
        # ...and what the audio fell by: less, because the band's own leakage
        # stays in the cells beside the selection.  The gap is pinned, so a
        # report that quotes only the mask figure fails here.
        assert rendered.change_db == pytest.approx(14.7, abs=0.5)
        assert result.report.removed_db - rendered.change_db == pytest.approx(
            3.3, abs=0.6
        )
        # The figure is measured from the rendered samples, not read back from
        # the report that describes the mask.
        assert rendered.after_db == pytest.approx(
            _band_energy_db(_samples(result.audio), 900.0, 1100.0), abs=0.1
        )
        assert "dB in the mask" in result.action
        assert "dB in the audio" in result.action

    def test_a_selection_that_covers_nothing_is_skipped(self) -> None:
        audio = _segment((1000.0,))
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=30_000.0,
            band_high_hz=40_000.0,
        )

        result = repair_segment(audio, settings)

        assert not result.was_modified
        assert "no cells" in result.action.lower()
        assert np.array_equal(_samples(result.audio), _samples(audio))

    def test_heal_fills_the_selected_band_from_its_surroundings(self) -> None:
        audio = _segment((1000.0,))
        settings = RepairSettings(
            operation="heal",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            method="spectral",
        )

        result = repair_segment(audio, settings)

        assert result.was_modified
        source = _samples(audio)
        repaired = _samples(result.audio)
        assert _band_energy_db(repaired, 900.0, 1100.0) < _band_energy_db(
            source, 900.0, 1100.0
        )

    def test_two_disjoint_regions_each_produce_a_measured_region_report(self) -> None:
        audio = _segment((440.0, 880.0, 5000.0))
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=400.0,
            band_high_hz=500.0,
            attenuation_db=-18.0,
        )
        spectrograms = analyse_segment(audio, settings)
        regions = (
            TimeFreqSelection(0.1, 0.3, 400.0, 500.0),
            TimeFreqSelection(0.5, 0.7, 800.0, 960.0),
        )

        edited, report = apply_to_regions(spectrograms, settings, regions)

        assert len(report.regions) == 2
        assert [item.label for item in report.regions] == [
            "Region 1: 400-500 Hz, 0.100-0.300 s",
            "Region 2: 800-960 Hz, 0.500-0.700 s",
        ]
        assert all(item.cells_changed > 0 for item in report.regions)
        assert all(
            item.removed_db == pytest.approx(18.0, abs=0.1) for item in report.regions
        )
        combined = regions[0].mask(spectrograms[0]) | regions[1].mask(spectrograms[0])
        assert np.array_equal(
            edited[0].data[~combined], spectrograms[0].data[~combined]
        )
        assert report.cells_changed == sum(
            item.cells_changed for item in report.regions
        )

    def test_overlapping_regions_are_refused(self) -> None:
        audio = _segment((440.0, 880.0))
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=400.0,
            band_high_hz=500.0,
            attenuation_db=-18.0,
        )
        spectrograms = analyse_segment(audio, settings)
        regions = (
            TimeFreqSelection(0.1, 0.4, 400.0, 500.0),
            TimeFreqSelection(0.3, 0.6, 450.0, 550.0),
        )

        with pytest.raises(SelectionError, match="overlaps Region 1"):
            apply_to_regions(spectrograms, settings, regions)

    def test_harmonic_heal_runs_through_segment_repair(self) -> None:
        audio = _segment((440.0, 660.0))
        settings = RepairSettings(
            operation="heal",
            band_low_hz=0.0,
            band_high_hz=2000.0,
            start_s=0.2,
            end_s=0.4,
            method="harmonic",
        )

        result = repair_segment(audio, settings)

        assert result.was_modified
        assert result.report is not None
        assert "harmonic" in result.action

    def test_a_stereo_source_keeps_both_channels(self) -> None:
        mono = _segment((1000.0, 5000.0))
        stereo = AudioSegment.from_mono_audiosegments(mono, mono)
        assert stereo.channels == 2
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            attenuation_db=-18.0,
        )

        result = repair_segment(stereo, settings)

        assert result.audio.channels == 2
        assert result.audio.frame_rate == SAMPLE_RATE


class TestBatchRun:
    def _folder(self, tmp_path: Path) -> tuple[Path, list[Path]]:
        """Write a two-file folder and return it with the files."""
        folder = tmp_path / "library"
        folder.mkdir()
        first = _write(folder / "one.wav", _segment((1000.0, 5000.0)))
        second = _write(folder / "two.wav", _segment((1000.0, 5000.0)))
        return folder, [first, second]

    def test_a_dry_run_reports_and_writes_nothing(self, tmp_path: Path) -> None:
        folder, files = self._folder(tmp_path)
        before = {path.name: _digest(path) for path in files}
        completed: list[dict[str, object]] = []

        run_spectral_repair(
            str(folder),
            settings=RepairSettings(
                operation="attenuate", band_low_hz=900.0, band_high_hz=1100.0
            ),
            is_dry_run=True,
            on_complete=lambda **payload: completed.append(payload),
        )

        assert completed and completed[0]["total"] == 2
        for path in files:
            assert _digest(path) == before[path.name]

    def test_a_live_run_writes_and_one_undo_restores_the_bytes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair.core.undo import open_batch, restore

        monkeypatch.setenv("AUDIOSUITE_UNDO_DB", str(tmp_path / "undo.db"))
        folder, files = self._folder(tmp_path)
        before = {path.name: _digest(path) for path in files}
        completed: list[dict[str, object]] = []

        with open_batch() as batch_id:
            run_spectral_repair(
                str(folder),
                settings=RepairSettings(
                    operation="attenuate",
                    band_low_hz=900.0,
                    band_high_hz=1100.0,
                    attenuation_db=-18.0,
                ),
                is_dry_run=False,
                on_complete=lambda **payload: completed.append(payload),
            )
            for path in files:
                assert _digest(path) != before[path.name]
            result = restore(batch_id)

        assert result.reverted == 2
        for path in files:
            assert _digest(path) == before[path.name]

    def test_the_written_file_carries_the_repair(self, tmp_path: Path) -> None:
        folder, files = self._folder(tmp_path)
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            attenuation_db=-18.0,
        )

        run_spectral_repair(str(folder), settings=settings, is_dry_run=False)

        repaired = AudioSegment.from_file(str(files[0]))
        assert _band_energy_db(_samples(repaired), 900.0, 1100.0) < _band_energy_db(
            _samples(_segment((1000.0, 5000.0))), 900.0, 1100.0
        )
        assert repaired.frame_rate == SAMPLE_RATE
        assert repaired.sample_width == 2

    def test_saving_the_window_document_keeps_the_file_undoable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair.core.undo import open_batch, restore

        monkeypatch.setenv("AUDIOSUITE_UNDO_DB", str(tmp_path / "undo.db"))
        source = _write(tmp_path / "tone.wav", _segment((1000.0, 5000.0)))
        before = _digest(source)
        settings = RepairSettings(
            operation="attenuate",
            band_low_hz=900.0,
            band_high_hz=1100.0,
            attenuation_db=-18.0,
        )
        audio = AudioSegment.from_file(str(source))
        edited, _report = apply_to_spectrograms(
            analyse_segment(audio, settings), settings
        )

        with open_batch() as batch_id:
            saved = save_repair(source, audio, edited, settings)

        # The save measures the band in the audio it writes, so the figure it
        # reports is the file's, not the mask's request.
        assert saved.path == source
        assert saved.rendered is not None
        assert 0.0 < saved.rendered.change_db < -settings.attenuation_db
        assert _digest(source) != before
        written = AudioSegment.from_file(str(source))
        assert _band_energy_db(_samples(written), 900.0, 1100.0) < _band_energy_db(
            _samples(audio), 900.0, 1100.0
        )
        assert restore(batch_id).reverted == 1
        assert _digest(source) == before
        assert not list(tmp_path.glob("*.spectral_tmp*"))

    def test_a_stop_ends_the_batch_after_the_file_in_flight(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared.file_processor_base import BaseFileProcessor
        from audio_suite_shared.run_stop import clear_stop, request_stop

        folder, _files = self._folder(tmp_path)
        started: list[str] = []

        def _fake(
            _self: BaseFileProcessor, name: str, *_args: object, **_kwargs: object
        ) -> None:
            started.append(name)
            request_stop()

        monkeypatch.setattr(BaseFileProcessor, "process_audio_file_inplace", _fake)
        completed: list[dict[str, object]] = []
        try:
            run_spectral_repair(
                str(folder),
                settings=RepairSettings(),
                is_dry_run=True,
                on_complete=lambda **payload: completed.append(payload),
            )
        finally:
            clear_stop()

        assert len(started) == 1
        assert completed and completed[0]["total"] == 2
        log_entries = completed[0]["log_entries"]
        assert isinstance(log_entries, list)
        assert "STOPPED: 1 file(s) not started.\n" in log_entries

    def test_an_empty_folder_is_reported_not_silently_clean(
        self, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        errors: list[str] = []

        run_spectral_repair(
            str(empty),
            settings=RepairSettings(),
            is_dry_run=True,
            on_error=errors.append,
        )

        assert errors and "No supported audio files" in errors[0]
