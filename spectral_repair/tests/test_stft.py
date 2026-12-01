"""Locks for ``core/stft.py``: the transform inverts, and it says what grid it used.

The inverse is the whole item (F-M2 §3.3): a windowed overlap-add with the
wrong normalisation sounds fine on a tone and destroys real material, so the
round trip is measured on a tone *and* on broadband noise at two window sizes,
and the error is asserted in absolute sample units rather than "sounds fine".

Changed in 3.0.0: new locks for the STFT/iSTFT (F-M2 order #4).
"""

from __future__ import annotations

import numpy as np
import pytest

from spectral_repair.core.stft import (
    DEFAULT_HOP_LENGTH,
    DEFAULT_N_FFT,
    WINDOWS,
    StftError,
    analyse,
    energy_db,
    magnitude,
    synthesise,
    window_values,
)

SAMPLE_RATE = 44_100


def _tone(frequency: float = 440.0, seconds: float = 1.0) -> np.ndarray:
    """Return a mono tone at 0.4 full scale."""
    times = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return 0.4 * np.sin(2.0 * np.pi * frequency * times)


def _noise(seconds: float = 1.0) -> np.ndarray:
    """Return deterministic broadband noise (a fixed seed, so the lock is stable)."""
    generator = np.random.default_rng(2026)
    return generator.normal(0.0, 0.2, int(SAMPLE_RATE * seconds))


class TestRoundTrip:
    """``synthesise(analyse(x))`` returns ``x``, measured."""

    def test_a_tone_survives_the_transform_at_the_default_grid(self) -> None:
        signal = _tone()
        rebuilt = synthesise(analyse(signal, SAMPLE_RATE))
        assert rebuilt.shape == signal.shape
        assert np.max(np.abs(rebuilt - signal)) < 1e-9

    @pytest.mark.parametrize(
        ("n_fft", "hop_length", "window"),
        [
            (1024, 256, "hann"),
            (512, 128, "hamming"),
            (DEFAULT_N_FFT, DEFAULT_HOP_LENGTH, "hann"),
        ],
    )
    def test_noise_survives_every_window_and_hop(
        self, n_fft: int, hop_length: int, window: str
    ) -> None:
        """Broadband material catches a normalisation that a tone would hide."""
        signal = _noise()
        rebuilt = synthesise(
            analyse(
                signal,
                SAMPLE_RATE,
                n_fft=n_fft,
                hop_length=hop_length,
                window=window,
            )
        )
        assert np.max(np.abs(rebuilt - signal)) < 1e-9

    def test_a_signal_shorter_than_the_window_still_round_trips(self) -> None:
        signal = np.array([0.1, -0.2, 0.3, -0.4, 0.5], dtype=np.float64)
        rebuilt = synthesise(analyse(signal, SAMPLE_RATE, n_fft=1024))
        assert rebuilt.shape == signal.shape
        assert np.max(np.abs(rebuilt - signal)) < 1e-12

    def test_a_mono_row_still_counts_as_one_channel(self) -> None:
        signal = _tone(seconds=0.1)
        stereo_shaped = signal.reshape(1, -1)
        rebuilt = synthesise(analyse(stereo_shaped, SAMPLE_RATE))
        assert rebuilt.shape == signal.shape
        assert np.max(np.abs(rebuilt - signal)) < 1e-9


class TestGrid:
    """The reported bins, frames and times are the transform's own."""

    def test_the_bin_and_frame_counts_follow_the_arguments(self) -> None:
        signal = _tone(seconds=1.0)
        spec = analyse(signal, SAMPLE_RATE, n_fft=1024, hop_length=256)
        assert spec.bins == 1024 // 2 + 1
        expected_frames = 1 + (signal.size + 2 * (1024 // 2) - 1024) // 256
        assert spec.frames == expected_frames

    def test_the_frequencies_span_dc_to_nyquist(self) -> None:
        spec = analyse(_tone(), SAMPLE_RATE)
        frequencies = spec.frequencies
        assert frequencies.shape == (spec.bins,)
        assert frequencies[0] == pytest.approx(0.0)
        assert frequencies[-1] == pytest.approx(SAMPLE_RATE / 2)

    def test_the_first_frame_is_centred_on_the_first_sample(self) -> None:
        spec = analyse(_tone(), SAMPLE_RATE, n_fft=1024, hop_length=256)
        assert spec.times[0] == pytest.approx(-(1024 // 2) / SAMPLE_RATE)
        assert spec.times[1] - spec.times[0] == pytest.approx(256 / SAMPLE_RATE)

    def test_the_analysed_length_is_returned_unchanged(self) -> None:
        signal = _tone(seconds=0.5)
        assert analyse(signal, SAMPLE_RATE).length == signal.size


class TestParameters:
    """A transform that cannot be described is refused by name."""

    def test_an_unknown_window_lists_the_known_ones(self) -> None:
        with pytest.raises(StftError, match="blackman"):
            analyse(_tone(), SAMPLE_RATE, window="blackman")
        with pytest.raises(StftError, match="hann"):
            window_values("blackman", 256)

    def test_every_declared_window_builds(self) -> None:
        for window in WINDOWS:
            assert window_values(window, 256).shape == (256,)

    def test_a_hop_longer_than_the_window_is_refused(self) -> None:
        with pytest.raises(StftError, match="cannot exceed"):
            analyse(_tone(), SAMPLE_RATE, n_fft=256, hop_length=512)

    def test_a_zero_hop_or_rate_is_refused(self) -> None:
        with pytest.raises(StftError, match="hop length must be positive"):
            analyse(_tone(), SAMPLE_RATE, hop_length=0)
        with pytest.raises(StftError, match="sample rate must be positive"):
            analyse(_tone(), 0)

    def test_a_stereo_array_is_refused_by_shape(self) -> None:
        with pytest.raises(StftError, match="mono"):
            analyse(np.zeros((2, 1024)), SAMPLE_RATE)

    def test_a_negative_synthesis_length_is_refused(self) -> None:
        with pytest.raises(StftError, match="must not be negative"):
            synthesise(analyse(_tone(), SAMPLE_RATE), length=-1)

    def test_synthesis_can_trim_or_extend_the_result(self) -> None:
        spec = analyse(_tone(seconds=0.2), SAMPLE_RATE)
        short = synthesise(spec, length=100)
        long = synthesise(spec, length=spec.length + 50)
        assert short.size == 100
        assert long.size == spec.length + 50
        assert np.all(long[spec.length :] == 0.0)


class TestMeasurement:
    """The report helpers these operations are measured with."""

    def test_magnitude_and_energy_describe_the_same_signal(self) -> None:
        spec = analyse(_tone(), SAMPLE_RATE)
        assert magnitude(spec).shape == spec.data.shape
        assert energy_db(spec.data) > -40.0

    def test_silence_is_floored_instead_of_minus_infinity(self) -> None:
        spec = analyse(np.zeros(1024), SAMPLE_RATE)
        assert energy_db(spec.data) == pytest.approx(-240.0)
        assert np.isfinite(energy_db(np.zeros(0)))
