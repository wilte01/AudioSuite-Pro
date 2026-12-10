"""Wow/flutter: remove slow pitch drift by time-warping the audio.

Measurement
-----------
Wow and flutter are *pitch* modulation: the tape (or a warped disc, or a bad
speed crystal) runs slightly fast and slow, so a steady tone wanders around its
true pitch.  The metric is therefore a pitch track, not a level:

* each STFT frame's peak bin is refined with the log-magnitude parabola
  through its neighbours, which recovers the tone's frequency to a fraction of
  a bin (a 2048-point frame at 44.1 kHz has 21.5 Hz bins, and the fixture's
  1 kHz tone is read within a couple of cents);
* frames whose peak is more than 40 dB below the file's loudest frame are
  unvoiced and dropped, so silence contributes no pitch;
* the deviation of every voiced frame from the median pitch is taken in
  **cents** (``1200·log2(f / median)``), and the **standard deviation** of that
  deviation is the drift figure the plan's acceptance names.

This is the estimator ``librosa.piptrack`` uses - spectral peak plus parabolic
interpolation - implemented here so the metric runs without the analysis extra
and gives the same answer twice.  ``pitch_track`` is the only measurement the
mode trusts; the tests pin it against a static pitch and the synthetic wow.

Correction
----------
The repair reads the file through a time-varying speed curve rather than
filtering it, because pitch is what is wrong.  At each frame the ratio
``median / measured`` is the speed needed to bring that moment's pitch to the
file's centre pitch, smoothed over a few frames and bounded to ±10 % (about 165
cents) so a false reading cannot lurch.  The per-sample curve is normalised to a
mean of 1 before it is integrated, so the warp consumes exactly as much audio
as the file holds: the output has the **same sample count**, which is what keeps
the duration unchanged.  Every channel is read through the same curve, so a
stereo pair keeps its inter-channel timing.

A file whose drift is below ``drift_cents`` (3.0 by default) is left untouched -
there is nothing to correct, and resampling it would only cost quality.  A
render that does not reduce the measured drift is discarded and the input
returned unchanged, so the mode never writes audio it cannot show an improvement
in.

Changed in 3.0.0: new wow/flutter mode with rendered-audio pitch-drift metrics
(F-M4 order #7).

Changed in 3.3.1: the smoothed speed ratio states its dtype.
``np.convolve`` is annotated as returning ``dtype[floating[Any]]``, so the
strict check read the curve as an unbound floating type and refused the
assignment; the cast says the dtype the array already has, and nothing about
the check was relaxed.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import ClassVar, NamedTuple

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import (
    clip_to_range,
    log_clip_event,
    numpy_to_segment,
    segment_to_numpy,
)
from audio_suite_shared.exceptions import AudioConfigurationError

from .metrics import RepairMetrics

logger = logging.getLogger(__name__)

#: Smallest drift standard deviation, in cents, a file must show before it is
#: corrected.  A steady tone measures a fraction of a cent on this tracker.
DEFAULT_DRIFT_CENTS: float = 3.0

#: Analysis frame and hop, in samples (46.4 ms and 11.6 ms at 44.1 kHz).  The
#: frame holds ~46 cycles of a 1 kHz tone, which is what makes the peak reading
#: stable; the hop gives ~86 pitch readings per second, enough to follow 0.5 Hz.
FRAME_SIZE: int = 2048
HOP_LENGTH: int = 512

#: Pitch search band, in hertz.  Outside it the tracker reports nothing.
MIN_PITCH_HZ: float = 50.0
MAX_PITCH_HZ: float = 4000.0

#: A frame more than this far below the loudest frame is unvoiced.
VOICING_FLOOR_DB: float = -40.0

#: Half-width of the moving average over the speed curve, in frames.
SMOOTHING: int = 2

#: Largest speed correction applied, as a ratio: ±10 % is ±165 cents.
MAX_SPEED: float = 1.10

#: The plan's acceptance thresholds (``PLAN`` §4.2, Wow/flutter row).
MIN_DRIFT_REDUCTION_PCT: float = 50.0
MAX_MEAN_CHANGE_CENTS: float = 1.0
MAX_DURATION_CHANGE_MS: float = 1.0


@dataclass(frozen=True)
class WowFlutterMetrics(RepairMetrics):
    """Wow/flutter's before/after numbers, measured on the rendered audio.

    Attributes:
        mean_hz_before: Mean tracked pitch of the source, in hertz.
        mean_hz_after: Mean tracked pitch of the rendered audio.
        drift_cents_before: Standard deviation of the source's cents deviation.
        drift_cents_after: The same figure for the rendered audio.
        duration_ms_before: Source duration in milliseconds.
        duration_ms_after: Rendered duration in milliseconds.
    """

    MODE: ClassVar[str] = "wowflutter"

    mean_hz_before: float
    mean_hz_after: float
    drift_cents_before: float
    drift_cents_after: float
    duration_ms_before: float
    duration_ms_after: float

    @property
    def drift_reduction_pct(self) -> float:
        """Return the share of drift removed, in percent.

        Returns:
            ``100·(before − after) / before``, or 0 when there was no drift to
            reduce (a file below the correction threshold has nothing to prove).
        """
        if self.drift_cents_before <= 0.0:
            return 0.0
        removed = self.drift_cents_before - self.drift_cents_after
        return 100.0 * removed / self.drift_cents_before

    @property
    def mean_change_cents(self) -> float:
        """Return how far the mean pitch moved, in cents.

        Returns:
            ``1200·log2(mean_after / mean_before)``.
        """
        if self.mean_hz_before <= 0.0 or self.mean_hz_after <= 0.0:
            return 0.0
        return 1200.0 * float(np.log2(self.mean_hz_after / self.mean_hz_before))

    @property
    def duration_change_ms(self) -> float:
        """Return how far the duration moved, in milliseconds.

        Returns:
            ``after − before``.
        """
        return self.duration_ms_after - self.duration_ms_before

    def meets_acceptance(self) -> bool:
        """Return whether the plan's acceptance holds for these numbers.

        Returns:
            True when the drift fell by at least
            :data:`MIN_DRIFT_REDUCTION_PCT`, the mean moved by at most
            :data:`MAX_MEAN_CHANGE_CENTS` cents, and the duration by at most
            :data:`MAX_DURATION_CHANGE_MS` milliseconds.
        """
        return (
            self.drift_reduction_pct >= MIN_DRIFT_REDUCTION_PCT
            and abs(self.mean_change_cents) <= MAX_MEAN_CHANGE_CENTS
            and abs(self.duration_change_ms) <= MAX_DURATION_CHANGE_MS
        )

    def describe(self) -> str:
        """Return one line for the batch report.

        Returns:
            The drift before and after, the mean's movement and the duration.
        """
        return (
            f"drift {self.drift_cents_before:.1f} -> "
            f"{self.drift_cents_after:.1f} cents "
            f"({self.drift_reduction_pct:.0f}% down), "
            f"mean {self.mean_change_cents:+.2f} cents, "
            f"duration {self.duration_change_ms:+.2f} ms"
        )


class WowFlutterResult(NamedTuple):
    """Outcome of one wow/flutter pass.

    Attributes:
        audio: The corrected segment; the input object when nothing was written.
        metrics: What the returned audio measures, or None when there was no
            audio to measure (silence, or too few voiced frames).
        was_modified: Whether ``audio`` differs from the input.
    """

    audio: AudioSegment
    metrics: WowFlutterMetrics | None
    was_modified: bool


def pitch_track(
    mono: npt.NDArray[np.float64],
    sample_rate: int,
    *,
    frame_size: int = FRAME_SIZE,
    hop_length: int = HOP_LENGTH,
    min_hz: float = MIN_PITCH_HZ,
    max_hz: float = MAX_PITCH_HZ,
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Return the instantaneous pitch of a steady tone, frame by frame.

    Args:
        mono: One channel, normalised to ``[-1, 1]``.
        sample_rate: Samples per second.
        frame_size: STFT frame length in samples.
        hop_length: STFT hop in samples.
        min_hz: Lowest frequency the tracker reports.
        max_hz: Highest frequency the tracker reports.

    Returns:
        ``(times, frequencies)`` in seconds and hertz, voiced frames only.  An
        all-silent or all-unvoiced signal returns empty arrays.
    """
    samples = np.asarray(mono, dtype=np.float64)
    if samples.size < frame_size:
        return np.empty(0), np.empty(0)

    window = np.hanning(frame_size)
    starts = np.arange(0, samples.size - frame_size + 1, hop_length)
    if starts.size == 0:
        return np.empty(0), np.empty(0)

    frames = np.stack([samples[start : start + frame_size] for start in starts])
    spectrum = np.abs(np.fft.rfft(frames * window, axis=1))
    frequencies = np.fft.rfftfreq(frame_size, 1.0 / sample_rate)
    band = (frequencies >= min_hz) & (frequencies <= max_hz)
    if not np.any(band):
        return np.empty(0), np.empty(0)
    band_indices = np.flatnonzero(band)
    band_spectrum = spectrum[:, band_indices]

    peaks = np.argmax(band_spectrum, axis=1)
    peak_levels = band_spectrum[np.arange(starts.size), peaks]
    loudest = float(np.max(peak_levels))
    if loudest <= 0.0:
        return np.empty(0), np.empty(0)
    voiced = peak_levels >= loudest * 10.0 ** (VOICING_FLOOR_DB / 20.0)

    magnitudes = np.log(np.maximum(band_spectrum, np.finfo(float).tiny))
    refined = peaks.astype(np.float64)
    for row in np.flatnonzero(voiced):
        index = int(peaks[row])
        if 0 < index < band_spectrum.shape[1] - 1:
            left, centre, right = magnitudes[row, index - 1 : index + 2]
            denominator = left - 2.0 * centre + right
            if denominator != 0.0:
                offset = 0.5 * (left - right) / denominator
                if abs(offset) < 1.0:
                    refined[row] = index + offset

    hertz = band_indices[np.clip(refined.round().astype(int), 0, band_indices.size - 1)]
    hertz = frequencies[hertz] + (
        refined - np.clip(refined.round(), 0, band_indices.size - 1)
    ) * (frequencies[1] - frequencies[0])
    times = (starts + frame_size / 2.0) / sample_rate
    return times[voiced], hertz[voiced]


def _drift_cents(frequencies: npt.NDArray[np.float64]) -> float:
    """Return the standard deviation of *frequencies* around their median.

    Args:
        frequencies: The tracked pitches, in hertz.

    Returns:
        The deviation's standard deviation in cents, or 0 when there are fewer
        than two readings.
    """
    if frequencies.size < 2:
        return 0.0
    cents = 1200.0 * np.log2(frequencies / float(np.median(frequencies)))
    return float(np.std(cents))


def _mean_hz(frequencies: npt.NDArray[np.float64]) -> float:
    """Return the mean of *frequencies*, or 0 when it is empty.

    Args:
        frequencies: The tracked pitches, in hertz.

    Returns:
        The arithmetic mean.
    """
    return float(np.mean(frequencies)) if frequencies.size else 0.0


def measure_wow_metrics(
    before: npt.NDArray[np.float64],
    after: npt.NDArray[np.float64],
    sample_rate: int,
) -> WowFlutterMetrics:
    """Measure a wow/flutter result on the audio it produced.

    Args:
        before: The source audio, 1-D or ``(channels, length)``.
        after: The rendered audio, same shape as *before*.
        sample_rate: Samples per second.

    Returns:
        The measured before/after figures.  The pitch track is taken from the
        first channel (the warp is common to every channel) and the duration
        from the sample count.
    """
    source = np.asarray(before, dtype=np.float64)
    rendered = np.asarray(after, dtype=np.float64)
    if source.ndim > 1:
        source = source[0]
    if rendered.ndim > 1:
        rendered = rendered[0]

    _times_before, track_before = pitch_track(source, sample_rate)
    _times_after, track_after = pitch_track(rendered, sample_rate)
    return WowFlutterMetrics(
        mean_hz_before=_mean_hz(track_before),
        mean_hz_after=_mean_hz(track_after),
        drift_cents_before=_drift_cents(track_before),
        drift_cents_after=_drift_cents(track_after),
        duration_ms_before=1000.0 * source.size / sample_rate,
        duration_ms_after=1000.0 * rendered.size / sample_rate,
    )


def _speed_curve(
    times: npt.NDArray[np.float64],
    frequencies: npt.NDArray[np.float64],
    length: int,
    sample_rate: int,
) -> npt.NDArray[np.float64]:
    """Return the per-sample read speed that removes the modulation.

    Args:
        times: Frame centres, in seconds.
        frequencies: The pitch measured at each centre, in hertz.
        length: Samples in the signal.
        sample_rate: Samples per second.

    Returns:
        A speed curve of *length* samples, normalised to a mean of 1 and
        bounded to ``[1/MAX_SPEED, MAX_SPEED]``, so the warp is duration-neutral.
    """
    centre = float(np.median(frequencies))
    ratio = centre / frequencies
    if SMOOTHING > 0 and ratio.size > 2 * SMOOTHING + 1:
        kernel = np.ones(2 * SMOOTHING + 1) / (2 * SMOOTHING + 1)
        padded = np.pad(ratio, SMOOTHING, mode="edge")
        ratio = np.convolve(padded, kernel, mode="valid").astype(np.float64, copy=False)
    ratio = np.clip(ratio, 1.0 / MAX_SPEED, MAX_SPEED)

    positions = np.clip(np.round(times * sample_rate).astype(int), 0, length - 1)
    speed = np.interp(np.arange(length, dtype=np.float64), positions, ratio)
    mean = float(np.mean(speed))
    if mean <= 0.0:
        return np.ones(length)
    speed = speed / mean
    return np.clip(speed, 1.0 / MAX_SPEED, MAX_SPEED)


def correct_wow(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    drift_cents: float = DEFAULT_DRIFT_CENTS,
) -> tuple[npt.NDArray[np.float64], WowFlutterMetrics | None, bool]:
    """Time-warp *samples* to remove their pitch drift.

    Args:
        samples: ``(channels, length)`` or 1-D audio, normalised to ``[-1, 1]``.
        sample_rate: Samples per second.
        drift_cents: Drift below which the audio is left untouched.

    Returns:
        ``(corrected, metrics, was_modified)``.  ``corrected`` is the input
        array itself when nothing was corrected; ``metrics`` is None when the
        audio carries no measurable pitch.
    """
    audio = np.asarray(samples, dtype=np.float64)
    channels_first = audio.ndim == 2
    mono = audio[0] if channels_first else audio
    times, frequencies = pitch_track(mono, sample_rate)
    if frequencies.size < 2:
        return audio, None, False

    source = (
        audio.reshape(-1, audio.shape[-1]) if channels_first else audio.reshape(1, -1)
    )
    duration_ms = 1000.0 * source.shape[1] / sample_rate
    metrics = WowFlutterMetrics(
        mean_hz_before=_mean_hz(frequencies),
        mean_hz_after=_mean_hz(frequencies),
        drift_cents_before=_drift_cents(frequencies),
        drift_cents_after=_drift_cents(frequencies),
        duration_ms_before=duration_ms,
        duration_ms_after=duration_ms,
    )
    if metrics.drift_cents_before < drift_cents:
        return audio, metrics, False

    speed = _speed_curve(times, frequencies, source.shape[1], sample_rate)
    positions = np.clip(np.cumsum(speed) - speed, 0.0, source.shape[1] - 1)
    grid = np.arange(source.shape[1], dtype=np.float64)
    warped = np.stack([np.interp(positions, grid, column) for column in source])
    _times_after, track_after = pitch_track(warped[0], sample_rate)
    metrics = WowFlutterMetrics(
        mean_hz_before=metrics.mean_hz_before,
        mean_hz_after=_mean_hz(track_after),
        drift_cents_before=metrics.drift_cents_before,
        drift_cents_after=_drift_cents(track_after),
        duration_ms_before=duration_ms,
        duration_ms_after=1000.0 * warped.shape[1] / sample_rate,
    )
    if metrics.drift_cents_after >= metrics.drift_cents_before:
        return audio, metrics, False
    output = warped.reshape(audio.shape) if channels_first else warped[0]
    return output, metrics, True


def wow_flutter_segment(
    audio: AudioSegment,
    drift_cents: float = DEFAULT_DRIFT_CENTS,
) -> WowFlutterResult:
    """Correct wow and flutter in *audio* and measure what was corrected.

    Args:
        audio: Input audio, mono or multichannel, 16/24/32-bit PCM.
        drift_cents: Drift below which the file is left untouched, in cents.

    Returns:
        The outcome.  A steady file comes back as the same object with
        ``was_modified=False``; so does a file whose correction did not reduce
        its measured drift.  Silence returns no metrics: there is no pitch to
        measure, and the mode does not claim a repair it cannot show.

    Raises:
        AudioConfigurationError: If *drift_cents* is not positive.
    """
    if drift_cents <= 0.0:
        raise AudioConfigurationError(f"drift_cents must be > 0, got {drift_cents}")

    sample_rate = audio.frame_rate
    channels = audio.channels
    sample_width = audio.sample_width

    decoded, _rate = segment_to_numpy(audio)
    samples = decoded.astype(np.float64)
    corrected, metrics, was_modified = correct_wow(samples, sample_rate, drift_cents)
    if not was_modified:
        return WowFlutterResult(audio=audio, metrics=metrics, was_modified=False)

    clipped = clip_to_range(corrected.astype(np.float32))
    log_clip_event(clipped, "wowflutter", logger)
    repaired = numpy_to_segment(
        clipped,
        sample_rate,
        sample_width=sample_width,
        num_channels=channels,
    )
    return WowFlutterResult(audio=repaired, metrics=metrics, was_modified=True)
