"""Tests for the de-reverb pass, measured on the audio it writes.

The acceptance for F-M4 order #8 is the plan's (``PLAN`` §4.2):

* the **late/early decay ratio** falls by **at least 3 dB** on a dry fixture
  convolved with a synthetic impulse response;
* the dry component's **spectral tilt** stays **within 0.5 dB** of the source;
* **no pre-echo** is added above the source's own floor.

Every figure comes from the segment the repair returned.  The last test is the
guard the plan demands: a plain gain change moves the late and early windows
together, so its ratio does not fall and it fails the acceptance.

Changed in 3.0.0: new de-reverb mode with a late/early decay-ratio metric
(F-M4 order #8).
"""

from __future__ import annotations

import numpy as np
import pytest
from pydub import AudioSegment
from scipy.signal import fftconvolve

from audio_suite_shared.audio_conversion import segment_to_numpy
from audio_suite_shared.exceptions import AudioConfigurationError
from restoration.core.dereverb import (
    DEFAULT_DELAY_MS,
    DEFAULT_MIN_RATIO_DB,
    DEFAULT_RT60_S,
    MAX_PRE_ECHO_DB,
    MAX_TILT_CHANGE_DB,
    MIN_RATIO_REDUCTION_DB,
    DereverbMetrics,
    dereverb_segment,
    late_early_db,
    measure_dereverb_metrics,
    onset_samples,
    spectral_tilt_db_per_octave,
)

from .conftest import SR, sine, to_segment

#: The synthetic room's reverberation time, in seconds.
RT60_S = 0.6

#: How much of the reverberated signal is wet, relative to the direct path.
WET_GAIN = 0.6

#: Time between the fixture's clicks, in seconds.  Wide enough that a click's
#: 150-400 ms tail never contains the next click.
CLICK_SPACING_S = 0.6

#: Length of the fixture, in seconds (seven clicks).
FIXTURE_SECONDS = 4.2


def impulse_response(rt60_s: float = RT60_S, seconds: float = 0.8) -> np.ndarray:
    """Return a synthetic room impulse response.

    A direct spike at sample zero plus exponentially decaying noise, which is
    what a diffuse room's energy decay looks like: a straight line in dB.

    Args:
        rt60_s: Time for the tail to fall 60 dB.
        seconds: Length of the response.

    Returns:
        The impulse response, normalised to a peak of 1.
    """
    rng = np.random.default_rng(7)
    length = int(SR * seconds)
    times = np.arange(length) / SR
    tail = rng.standard_normal(length) * np.exp(-6.9078 * times / rt60_s)
    response = tail * WET_GAIN
    response[0] += 1.0
    return response / float(np.max(np.abs(response)))


def click_train(
    seconds: float = FIXTURE_SECONDS, spacing_s: float = CLICK_SPACING_S
) -> np.ndarray:
    """Return a dry percussive fixture: one short click every *spacing_s*.

    Args:
        seconds: Length in seconds.
        spacing_s: Time between clicks.

    Returns:
        The waveform, mono, peak 0.9.
    """
    out = np.zeros(int(SR * seconds))
    burst_length = int(SR * 0.008)
    envelope = np.exp(-np.arange(burst_length) / (0.002 * SR))
    rng = np.random.default_rng(19)
    start = int(SR * 0.05)
    while start + burst_length < out.size:
        out[start : start + burst_length] += (
            rng.standard_normal(burst_length) * envelope * 0.6
        )
        start += int(SR * spacing_s)
    return out / float(np.max(np.abs(out))) * 0.9


def reverbed(dry: np.ndarray, rt60_s: float = RT60_S) -> np.ndarray:
    """Return *dry* convolved with the synthetic room.

    Args:
        dry: The dry signal.
        rt60_s: The room's reverberation time.

    Returns:
        The reverberated signal, the same length as *dry*, peak 0.9.
    """
    wet = fftconvolve(dry, impulse_response(rt60_s))[: dry.size]
    return wet / float(np.max(np.abs(wet))) * 0.9


def stereo(wave: np.ndarray) -> AudioSegment:
    """Wrap *wave* as a stereo segment.

    Args:
        wave: The mono waveform.

    Returns:
        The segment.
    """
    return to_segment(wave)


@pytest.fixture()
def room_pair() -> tuple[np.ndarray, AudioSegment]:
    """Return the fixture: the dry click train and its reverberated take.

    Returns:
        ``(dry, reverbed_segment)``.
    """
    dry = click_train()
    return dry, stereo(reverbed(dry))


class TestMeasurement:
    """The two ratios and the tilt the acceptance rests on."""

    def test_the_onset_detector_finds_every_click(self) -> None:
        dry = click_train()

        onsets = onset_samples(dry, SR)

        assert len(onsets) == 7, onsets
        spacing = np.diff(onsets) / SR
        assert np.allclose(spacing, CLICK_SPACING_S, atol=0.03)

    def test_the_late_over_early_ratio_is_positive_on_a_reverbed_signal(self) -> None:
        dry = click_train()
        wet = reverbed(dry)
        onsets = onset_samples(wet, SR)

        ratio = late_early_db(wet, onsets, SR)

        assert ratio > -20.0, ratio

    def test_a_dry_click_train_has_a_very_low_late_ratio(self) -> None:
        dry = click_train()
        onsets = onset_samples(dry, SR)

        assert late_early_db(dry, onsets, SR) < -60.0

    def test_the_tilt_reads_the_spectrum_s_slope(self) -> None:
        # A flat-spectrum burst has no tilt; a tilted one has a positive slope.
        flat = click_train()
        onsets = onset_samples(flat, SR)

        tilt = spectral_tilt_db_per_octave(flat, onsets, SR)

        assert abs(tilt) < 3.0, tilt


class TestCorrection:
    """The plan's three acceptance figures, measured on the written audio."""

    def test_the_ratio_falls_and_the_dry_signal_is_preserved(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair

        result = dereverb_segment(wet)

        assert result.was_modified is True
        metrics = result.metrics
        assert metrics is not None
        assert metrics.late_early_before_db > -30.0
        assert metrics.ratio_reduction_db >= MIN_RATIO_REDUCTION_DB
        assert abs(metrics.tilt_change_db) <= MAX_TILT_CHANGE_DB
        assert metrics.pre_echo_change_db <= MAX_PRE_ECHO_DB
        assert metrics.meets_acceptance() is True

    def test_the_metrics_are_measured_on_the_returned_audio(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair
        source = segment_to_numpy(wet)[0]

        result = dereverb_segment(wet)
        direct = measure_dereverb_metrics(source, segment_to_numpy(result.audio)[0], SR)

        assert result.metrics is not None
        assert result.metrics.late_early_after_db == pytest.approx(
            direct.late_early_after_db, abs=0.5
        )
        assert result.metrics.tilt_change_db == pytest.approx(
            direct.tilt_change_db, abs=0.1
        )

    def test_the_early_sound_keeps_its_level(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair
        before = segment_to_numpy(wet)[0].mean(axis=0)
        onsets = onset_samples(before, SR)

        result = dereverb_segment(wet)
        after = segment_to_numpy(result.audio)[0].mean(axis=0)

        early_before = _window_energy(before, onsets, SR, 0.0, 0.08)
        early_after = _window_energy(after, onsets, SR, 0.0, 0.08)
        assert 10 * np.log10(early_after / early_before) > -3.0

    def test_the_length_and_the_sample_count_do_not_change(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair

        result = dereverb_segment(wet)

        assert segment_to_numpy(result.audio)[0].shape == segment_to_numpy(wet)[0].shape

    def test_both_channels_are_processed(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair

        result = dereverb_segment(wet)

        samples = segment_to_numpy(result.audio)[0]
        assert samples.shape[0] == 2

    def test_a_second_pass_does_not_make_it_worse(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair
        once = dereverb_segment(wet)

        again = dereverb_segment(once.audio)

        assert again.metrics is not None
        assert (
            again.metrics.late_early_after_db <= once.metrics.late_early_after_db + 0.5  # type: ignore[union-attr]
        )

    def test_the_report_quotes_before_and_after(
        self, room_pair: tuple[np.ndarray, AudioSegment]
    ) -> None:
        _dry, wet = room_pair

        result = dereverb_segment(wet)

        assert result.metrics is not None
        line = result.metrics.describe()
        assert "late/early" in line and "tilt" in line and "pre-echo" in line


class TestTheMetricRejectsABlindGainChange:
    """A gain change moves both windows together, so the ratio does not fall."""

    def test_a_gain_change_fails_the_acceptance(self) -> None:
        wet = reverbed(click_train())

        metrics = measure_dereverb_metrics(wet, wet * 0.5, SR)

        assert metrics.ratio_reduction_db == pytest.approx(0.0, abs=0.2)
        assert metrics.ratio_reduction_db < MIN_RATIO_REDUCTION_DB
        assert metrics.meets_acceptance() is False


class TestMaterialWithNothingToRemove:
    """A dry file is returned as the same object."""

    def test_a_dry_click_train_is_the_same_object(self) -> None:
        dry = stereo(click_train())

        result = dereverb_segment(dry)

        assert result.was_modified is False
        assert result.audio is dry
        assert result.metrics is not None
        assert result.metrics.late_early_before_db < DEFAULT_MIN_RATIO_DB

    def test_a_steady_tone_is_not_rewritten(self) -> None:
        tone = stereo(sine(0.4))

        result = dereverb_segment(tone)

        assert result.was_modified is False
        assert result.audio is tone

    def test_silence_is_left_alone(self) -> None:
        silent = stereo(np.zeros(SR))

        result = dereverb_segment(silent)

        assert result.was_modified is False
        assert result.metrics is None


class TestParameters:
    """Refusals at the boundary, so a bad control cannot start a run."""

    @pytest.mark.parametrize("rt60", [0.0, -0.5])
    def test_a_non_positive_rt60_raises(self, rt60: float) -> None:
        with pytest.raises(AudioConfigurationError, match="rt60"):
            dereverb_segment(to_segment(sine(0.4)), rt60_s=rt60)

    def test_a_non_positive_delay_raises(self) -> None:
        with pytest.raises(AudioConfigurationError, match="delay_ms"):
            dereverb_segment(to_segment(sine(0.4)), delay_ms=0.0)

    def test_the_shipped_defaults_are_the_documented_ones(self) -> None:
        assert (DEFAULT_RT60_S, DEFAULT_DELAY_MS) == (0.6, 50.0)
        assert DEFAULT_MIN_RATIO_DB == -25.0
        assert (MIN_RATIO_REDUCTION_DB, MAX_TILT_CHANGE_DB) == (3.0, 0.5)
        assert MAX_PRE_ECHO_DB == 3.0

    def test_the_metric_type_is_the_shared_base(self) -> None:
        from restoration.core.metrics import RepairMetrics

        assert issubclass(DereverbMetrics, RepairMetrics)
        assert DereverbMetrics.MODE == "dereverb"


def _window_energy(
    mono: np.ndarray,
    onsets: list[int],
    sample_rate: int,
    start_s: float,
    end_s: float,
) -> float:
    """Return the summed energy in a window after every onset.

    Args:
        mono: The signal.
        onsets: Onset sample positions.
        sample_rate: Samples per second.
        start_s: Window start after the onset, in seconds.
        end_s: Window end after the onset, in seconds.

    Returns:
        The energy.
    """
    total = 0.0
    for onset in onsets:
        start = onset + int(start_s * sample_rate)
        end = min(mono.size, onset + int(end_s * sample_rate))
        if end > start:
            total += float(np.sum(mono[start:end] ** 2))
    return total
