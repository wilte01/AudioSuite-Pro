"""Tests for the wow/flutter correction, measured on the audio it writes.

The acceptance for F-M4 order #7 is the plan's (``PLAN`` §4.2):

* the pitch-drift standard deviation falls by **at least 50 %** on a fixture
  carrying synthetic 0.5 Hz wow;
* the mean pitch is unchanged **within 1 cent**;
* the duration is unchanged **within 1 ms**;
* a plain gain change on the same fixture **fails** the acceptance, because it
  moves no pitch at all — the guard against a metric that measures level.

Every figure is taken from the segment the repair returned, with the same
pitch tracker the repair itself used.

Changed in 3.0.0: new wow/flutter mode with pitch-drift metrics (F-M4 order
#7).
"""

from __future__ import annotations

import numpy as np
import pytest
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import segment_to_numpy
from audio_suite_shared.exceptions import AudioConfigurationError
from restoration.core.wow_flutter import (
    DEFAULT_DRIFT_CENTS,
    MAX_DURATION_CHANGE_MS,
    MAX_MEAN_CHANGE_CENTS,
    MIN_DRIFT_REDUCTION_PCT,
    WowFlutterMetrics,
    correct_wow,
    measure_wow_metrics,
    pitch_track,
    wow_flutter_segment,
)

from .conftest import SR, sine, to_segment

F0 = 1000.0
"""The fixture's nominal pitch, in hertz."""

WOW_DEPTH_CENTS = 30.0
"""Peak-to-mean frequency deviation of the synthetic wow."""

WOW_RATE_HZ = 0.5
"""The plan's wow rate."""


def wowed(
    depth_cents: float = WOW_DEPTH_CENTS,
    rate_hz: float = WOW_RATE_HZ,
    seconds: float = 2.0,
    amplitude: float = 0.5,
) -> np.ndarray:
    """Return a steady tone with sinusoidal frequency modulation.

    The phase is the integral of the instantaneous frequency, so the tone is
    genuinely pitch-modulated rather than amplitude-modulated.

    Args:
        depth_cents: Peak deviation from :data:`F0`, in cents.
        rate_hz: Modulation rate in hertz.
        seconds: Length in seconds.
        amplitude: Peak amplitude.

    Returns:
        The waveform, mono.
    """
    times = np.arange(int(SR * seconds)) / SR
    frequency = F0 * 2.0 ** (
        depth_cents * np.sin(2.0 * np.pi * rate_hz * times) / 1200.0
    )
    phase = 2.0 * np.pi * np.cumsum(frequency) / SR
    return amplitude * np.sin(phase)


@pytest.fixture()
def wowed_segment() -> AudioSegment:
    """Return the plan's fixture: 2 s of a 1 kHz tone with 0.5 Hz, 30-cent wow.

    Returns:
        The cracked take as a stereo segment.
    """
    return to_segment(wowed())


def track(segment: AudioSegment) -> np.ndarray:
    """Return the pitch track of one channel of *segment*.

    Args:
        segment: Any decoded audio.

    Returns:
        The tracked frequencies in hertz, voiced frames only.
    """
    samples, rate = segment_to_numpy(segment)
    _times, frequencies = pitch_track(samples[0].astype(np.float64), rate)
    return frequencies


class TestPitchTrack:
    """The measurement the acceptance rests on."""

    def test_a_steady_tone_reads_its_own_pitch(self) -> None:
        _times, frequencies = pitch_track(sine(0.5), SR)

        assert frequencies.size > 50
        # One cent is the accuracy the mean-pitch acceptance allows; the
        # parabolic peak refinement reads this tone 0.31 cents high (1000.18 Hz),
        # which is the tracker's own bias, not the tone's pitch.
        cents = 1200.0 * np.log2(float(np.median(frequencies)) / F0)
        assert abs(cents) <= 1.0

    def test_the_track_sees_the_synthetic_wow(self) -> None:
        # A sine with peak deviation 30 cents has an RMS deviation of
        # 30/sqrt(2) = 21.2 cents; allow the tracker's own noise around it.
        _times, frequencies = pitch_track(wowed(), SR)

        cents = 1200.0 * np.log2(frequencies / np.median(frequencies))
        assert 15.0 <= float(np.std(cents)) <= 30.0

    def test_silence_has_no_track(self) -> None:
        _times, frequencies = pitch_track(np.zeros(SR), SR)

        assert frequencies.size == 0

    def test_a_quiet_frame_is_not_treated_as_pitch(self) -> None:
        wave = sine(0.5)
        wave[: SR // 2] = 0.0

        _times, frequencies = pitch_track(wave, SR)

        # Half the file is silent, so at most the voiced half is reported.
        assert frequencies.size < wave.size / 512


class TestCorrection:
    """The plan's acceptance, measured on the audio that comes back."""

    def test_the_three_acceptance_figures_hold(
        self, wowed_segment: AudioSegment
    ) -> None:
        result = wow_flutter_segment(wowed_segment)

        assert result.was_modified is True
        metrics = result.metrics
        assert metrics is not None
        assert metrics.drift_cents_before > 15.0
        assert metrics.drift_reduction_pct >= MIN_DRIFT_REDUCTION_PCT
        assert abs(metrics.mean_change_cents) <= MAX_MEAN_CHANGE_CENTS
        assert abs(metrics.duration_change_ms) <= MAX_DURATION_CHANGE_MS
        assert metrics.meets_acceptance() is True

    def test_the_drift_is_mostly_gone(self, wowed_segment: AudioSegment) -> None:
        # 50 % is the plan's floor; a working correction leaves a few cents of
        # tracker noise, not fifteen.
        result = wow_flutter_segment(wowed_segment)

        after = track(result.audio)
        cents = 1200.0 * np.log2(after / np.median(after))
        assert float(np.std(cents)) < 8.0

    def test_the_metrics_are_measured_on_the_returned_audio(
        self, wowed_segment: AudioSegment
    ) -> None:
        before = wowed_segment
        source = segment_to_numpy(before)[0]

        result = wow_flutter_segment(before)
        direct = measure_wow_metrics(source, segment_to_numpy(result.audio)[0], SR)

        assert result.metrics is not None
        assert result.metrics.drift_cents_after == pytest.approx(
            direct.drift_cents_after, abs=0.5
        )
        assert result.metrics.mean_hz_after == pytest.approx(
            direct.mean_hz_after, abs=1.0
        )

    def test_the_duration_and_the_level_are_kept(
        self, wowed_segment: AudioSegment
    ) -> None:
        before = segment_to_numpy(wowed_segment)[0]

        result = wow_flutter_segment(wowed_segment)
        after = segment_to_numpy(result.audio)[0]

        assert after.shape == before.shape
        assert abs(np.max(np.abs(after)) - np.max(np.abs(before))) < 0.05

    def test_both_channels_receive_the_same_warp(
        self, wowed_segment: AudioSegment
    ) -> None:
        result = wow_flutter_segment(wowed_segment)

        samples, _rate = segment_to_numpy(result.audio)
        assert samples.shape[0] == 2
        assert samples[0] == pytest.approx(samples[1], abs=1e-4)

    def test_a_second_pass_finds_nothing_to_do(
        self, wowed_segment: AudioSegment
    ) -> None:
        once = wow_flutter_segment(wowed_segment)

        again = wow_flutter_segment(once.audio)

        assert again.was_modified is False
        assert again.metrics is not None
        assert again.metrics.drift_cents_before < DEFAULT_DRIFT_CENTS

    def test_the_report_quotes_before_and_after(
        self, wowed_segment: AudioSegment
    ) -> None:
        result = wow_flutter_segment(wowed_segment)

        assert result.metrics is not None
        line = result.metrics.describe()
        assert "cents" in line
        assert "->" in line
        assert "mean" in line


class TestTheMetricRejectsABlindGainChange:
    """A gain change changes no pitch, so it cannot pass a pitch metric."""

    def test_a_gain_change_fails_the_acceptance(self) -> None:
        before = wowed()
        after = before * 0.5

        metrics = measure_wow_metrics(
            np.vstack([before, before]), np.vstack([after, after]), SR
        )

        assert metrics.drift_cents_before > 15.0
        assert metrics.drift_reduction_pct < MIN_DRIFT_REDUCTION_PCT
        assert metrics.meets_acceptance() is False


class TestSteadyAudioIsReturnedUnmodified:
    """A file with no wow is not resampled for the sake of it."""

    def test_a_clean_tone_is_the_same_object(self) -> None:
        clean = to_segment(sine(0.5))

        result = wow_flutter_segment(clean)

        assert result.was_modified is False
        assert result.audio is clean
        assert result.metrics is not None
        assert result.metrics.drift_cents_before < DEFAULT_DRIFT_CENTS

    def test_silence_is_left_alone(self) -> None:
        silent = to_segment(np.zeros(SR))

        result = wow_flutter_segment(silent)

        assert result.was_modified is False
        assert result.metrics is None


class TestParameters:
    """Refusals at the boundary, so a bad control cannot start a run."""

    def test_a_zero_threshold_raises(self) -> None:
        with pytest.raises(AudioConfigurationError, match="drift_cents"):
            wow_flutter_segment(to_segment(sine(0.5)), drift_cents=0.0)

    def test_a_negative_threshold_raises(self) -> None:
        with pytest.raises(AudioConfigurationError, match="drift_cents"):
            wow_flutter_segment(to_segment(sine(0.5)), drift_cents=-2.0)

    def test_the_shipped_defaults_are_the_documented_ones(self) -> None:
        assert DEFAULT_DRIFT_CENTS == 3.0
        assert (MIN_DRIFT_REDUCTION_PCT, MAX_MEAN_CHANGE_CENTS) == (50.0, 1.0)
        assert MAX_DURATION_CHANGE_MS == 1.0

    def test_the_metric_type_is_the_shared_base(self) -> None:
        from restoration.core.metrics import RepairMetrics

        assert issubclass(WowFlutterMetrics, RepairMetrics)
        assert WowFlutterMetrics.MODE == "wowflutter"


class TestCorrectWow:
    """The warp itself, on arrays, with its measured result."""

    def test_a_static_pitch_is_not_warped(self) -> None:
        mono = np.vstack([sine(0.5), sine(0.5)])

        corrected, metrics, modified = correct_wow(mono, SR)

        assert modified is False
        assert corrected is mono
        assert metrics is not None
        assert metrics.drift_cents_before < DEFAULT_DRIFT_CENTS

    def test_the_warp_returns_the_input_length(self) -> None:
        mono = np.vstack([wowed(), wowed()])

        corrected, _metrics, modified = correct_wow(mono, SR)

        assert modified is True
        assert corrected.shape == mono.shape
