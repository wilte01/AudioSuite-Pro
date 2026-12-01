"""Locks for ``core/ops.py`` and the acceptance measurements F-M2 names.

Two of the plan's acceptance rules live here:

* **click removal is band-local and measured** — the selected band loses the
  requested attenuation and a band three octaves away moves by less than
  0.5 dB *in the rendered audio*, not only in the coefficients;
* **a blind gain change cannot pass it** — the same edit applied to the whole
  spectrogram drops the target band just as far, and the neighbouring band by
  the same amount, which is what the 0.5 dB rule refuses.

The hum case is the second acceptance rule: each harmonic of a 50 Hz tone is
attenuated while a 1 kHz tone beside them stays within 0.2 dB.

Changed in 3.0.0: new locks for attenuate, heal, replace and their reports
(F-M2 order #4).
"""

from __future__ import annotations

import numpy as np
import pytest

from spectral_repair.core.ops import (
    HEAL_METHODS,
    OpsError,
    attenuate,
    heal,
    replace_from,
)
from spectral_repair.core.selection import SelectionError, TimeFreqSelection
from spectral_repair.core.stft import Spectrogram, analyse, energy_db, synthesise

SAMPLE_RATE = 44_100


def _tone(frequency: float, seconds: float = 1.0, amplitude: float = 0.3) -> np.ndarray:
    """Return a mono tone."""
    times = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return amplitude * np.sin(2.0 * np.pi * frequency * times)


def _band(spec: Spectrogram, low: float, high: float) -> np.ndarray:
    """Return the coefficients of every bin between *low* and *high* Hz."""
    keep = (spec.frequencies >= low) & (spec.frequencies <= high)
    return spec.data[keep]


def _band_db(spec: Spectrogram, low: float, high: float) -> float:
    """Return the energy between *low* and *high* Hz in dB."""
    return energy_db(_band(spec, low, high))


def _constant(data: np.ndarray) -> Spectrogram:
    """Wrap a coefficient array in a spectrogram grid the tests control."""
    return Spectrogram(
        data=data.astype(np.complex128),
        sample_rate=SAMPLE_RATE,
        n_fft=1024,
        hop_length=512,
        window="hann",
        pad=0,
        length=1024,
    )


class TestAttenuate:
    """The band loses what was asked for, and nothing beside it moves."""

    def test_the_selected_band_drops_by_the_requested_amount(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        mask = TimeFreqSelection(-0.1, 2.0, 900.0, 1100.0).mask(spec)
        edited, report = attenuate(spec, mask, -12.0)

        assert report.operation == "attenuate"
        assert report.removed_db == pytest.approx(12.0, abs=0.01)
        assert report.cells_changed == int(mask.sum())
        assert report.bins_changed > 0 and report.frames_changed == spec.frames
        assert report.neighbour_change_db == pytest.approx(0.0)

        untouched = ~mask
        assert np.array_equal(edited.data[untouched], spec.data[untouched])
        assert not np.array_equal(edited.data[mask], spec.data[mask])

    def test_the_rendered_audio_is_repaired_and_the_neighbour_survives(self) -> None:
        """Click removal, measured on the audio rather than on the coefficients."""
        signal = _tone(1000.0, amplitude=0.5) + _tone(3000.0, amplitude=0.2)
        spec = analyse(signal, SAMPLE_RATE)
        mask = TimeFreqSelection(-0.1, 2.0, 900.0, 1100.0).mask(spec)
        edited, _report = attenuate(spec, mask, -12.0)
        rendered = analyse(synthesise(edited), SAMPLE_RATE)

        target_before = _band_db(spec, 900.0, 1100.0)
        target_after = _band_db(rendered, 900.0, 1100.0)
        neighbour_change = abs(
            _band_db(rendered, 2900.0, 3100.0) - _band_db(spec, 2900.0, 3100.0)
        )

        assert target_after - target_before <= -10.0, "the click band was not removed"
        assert neighbour_change < 0.5, "the repair was not band-local"

    def test_a_blind_gain_change_cannot_pass_the_band_local_rule(self) -> None:
        """The negative control the acceptance rule exists for (F-M2 D-4)."""
        signal = _tone(1000.0, amplitude=0.5) + _tone(3000.0, amplitude=0.2)
        spec = analyse(signal, SAMPLE_RATE)
        everywhere = np.ones(spec.data.shape, dtype=np.bool_)
        blinded, _report = attenuate(spec, everywhere, -12.0)

        assert _band_db(blinded, 900.0, 1100.0) - _band_db(spec, 900.0, 1100.0) <= -11.9
        assert (
            abs(_band_db(blinded, 2900.0, 3100.0) - _band_db(spec, 2900.0, 3100.0))
            > 11.9
        ), "a blind gain change moved the neighbour too, so the 0.5 dB rule rejects it"

    def test_harmonics_are_attenuated_and_a_tone_between_them_survives(self) -> None:
        """The hum acceptance rule: 50 Hz harmonics go, 1 kHz stays within 0.2 dB."""
        signal = _tone(1000.0, amplitude=0.1)
        for harmonic in range(50, 501, 50):
            signal = signal + _tone(float(harmonic), amplitude=0.1)
        spec = analyse(signal, SAMPLE_RATE)

        masks = [
            TimeFreqSelection(-0.1, 2.0, harmonic - 43.0, harmonic + 43.0).mask(spec)
            for harmonic in range(50, 501, 50)
        ]
        combined = np.logical_or.reduce(masks)
        edited, _report = attenuate(spec, combined, -18.0)
        rendered = analyse(synthesise(edited), SAMPLE_RATE)

        for harmonic in range(50, 501, 50):
            low, high = harmonic - 43.0, harmonic + 43.0
            drop = _band_db(rendered, low, high) - _band_db(spec, low, high)
            assert drop <= -12.0, (
                f"the {harmonic} Hz harmonic only dropped {drop:.1f} dB"
            )

        kept = abs(_band_db(rendered, 957.0, 1043.0) - _band_db(spec, 957.0, 1043.0))
        assert kept < 0.2, f"the 1 kHz tone moved by {kept:.2f} dB"

    def test_a_boost_or_a_nonsense_gain_is_refused(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        mask = TimeFreqSelection(-0.1, 2.0, 900.0, 1100.0).mask(spec)
        with pytest.raises(OpsError, match="cannot boost"):
            attenuate(spec, mask, 3.0)
        with pytest.raises(OpsError, match="finite"):
            attenuate(spec, mask, float("nan"))

    def test_an_empty_selection_is_refused(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        empty = np.zeros(spec.data.shape, dtype=np.bool_)
        with pytest.raises(SelectionError, match="covers no cells"):
            attenuate(spec, empty, -6.0)


class TestHeal:
    """The hole is filled from its surroundings, and only the hole changes."""

    def _constant_field(self) -> np.ndarray:
        """Return a coefficient field that is the same everywhere."""
        return np.full((8, 6), 2.0 + 1.0j, dtype=np.complex128)

    def test_interpolating_across_time_reproduces_a_constant_field(self) -> None:
        spec = _constant(self._constant_field())
        mask = np.zeros(spec.data.shape, dtype=np.bool_)
        mask[2:4, 2:4] = True
        edited, report = heal(spec, mask, method="interpolate")

        assert np.allclose(edited.data[mask], 2.0 + 1.0j)
        assert report.operation == "heal"
        assert np.array_equal(edited.data[~mask], spec.data[~mask])

    def test_interpolating_across_frequency_reproduces_a_linear_ramp(self) -> None:
        ramp = np.arange(8, dtype=np.float64)[:, None] * (1.0 + 0.5j) * np.ones((1, 6))
        spec = _constant(ramp)
        mask = np.zeros(spec.data.shape, dtype=np.bool_)
        mask[3:5, 1:5] = True
        edited, _report = heal(spec, mask, method="spectral")

        assert np.allclose(edited.data[3, 1:5], 3.0 * (1.0 + 0.5j))
        assert np.allclose(edited.data[4, 1:5], 4.0 * (1.0 + 0.5j))
        assert np.array_equal(edited.data[~mask], spec.data[~mask])

    def test_a_fully_masked_bin_is_filled_from_its_neighbouring_bin(self) -> None:
        spec = _constant(self._constant_field())
        mask = np.zeros(spec.data.shape, dtype=np.bool_)
        mask[4, :] = True
        edited, _report = heal(spec, mask, method="interpolate")
        assert np.allclose(edited.data[4, :], 2.0 + 1.0j)

    def test_an_unknown_method_lists_the_known_ones(self) -> None:
        spec = _constant(self._constant_field())
        mask = np.zeros(spec.data.shape, dtype=np.bool_)
        mask[1, 1] = True
        with pytest.raises(OpsError, match=HEAL_METHODS[0]):
            heal(spec, mask, method="guess")


class TestReplaceFrom:
    """The selected cells take the source's values and nothing else does."""

    def test_only_the_selection_is_copied(self) -> None:
        target = _constant(np.ones((8, 6), dtype=np.complex128))
        source = _constant(np.full((8, 6), 3.0 - 2.0j))
        mask = np.zeros(target.data.shape, dtype=np.bool_)
        mask[1:3, 2:5] = True

        edited, report = replace_from(target, mask, source)

        assert np.allclose(edited.data[mask], 3.0 - 2.0j)
        assert np.array_equal(edited.data[~mask], target.data[~mask])
        assert report.operation == "replace"
        assert report.cells_changed == 6

    def test_a_source_on_a_different_grid_is_refused(self) -> None:
        target = _constant(np.ones((8, 6), dtype=np.complex128))
        other = Spectrogram(
            data=np.ones((4, 3), dtype=np.complex128),
            sample_rate=SAMPLE_RATE,
            n_fft=1024,
            hop_length=512,
            window="hann",
            pad=0,
            length=1024,
        )
        mask = np.zeros(target.data.shape, dtype=np.bool_)
        mask[0, 0] = True
        with pytest.raises(OpsError, match="not on the same grid"):
            replace_from(target, mask, other)
