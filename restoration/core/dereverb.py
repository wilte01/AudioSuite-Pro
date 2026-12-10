"""De-reverb: remove a room's tail while keeping the dry sound it covered.

Measurement
-----------
Reverberation is energy that keeps arriving *after* the sound that caused it, so
the plan's metric (``PLAN_2026-11-03_3.0.0`` §4.2) is a ratio of energies around
each onset.  ``onset_samples`` finds the attacks from the signal's own envelope -
a frame that jumps well above the preceding 40 ms is an attack, with a minimum
spacing so a ringing click is not counted twice - and then, after every onset:

* the **early** window, 0-80 ms, is the dry sound plus its first reflections;
* the **late** window, 150-400 ms, is the room's tail.

Their ratio in dB is ``10·log10(E_late / E_early)``; a room with more tail has a
higher (less negative) ratio.  The acceptance is that the ratio falls by at least
3 dB **and** the dry component keeps its shape: the **spectral tilt** is the least
-squares slope, in dB per octave, of five octave-band energies taken from the
early windows (a gain change cannot move it, a lost low end can), and it must
stay within 0.5 dB of the source's.  A third figure, the **pre-echo** change, is
the energy in the 50 ms before every onset compared with the source's: a repair
that smears sound backwards shows up there, and must stay within 3 dB.

Correction
----------
The repair is spectral subtraction of an *estimated tail*, in the STFT domain.
The room's energy decays exponentially, so the energy seen ``delay`` ago, decayed
by the estimated reverberation time (``alpha`` per hop), is what is still ringing
now::

    smooth[t] = alpha·smooth[t-1] + (1-alpha)·power[t]
    tail[t]   = alpha**delay_frames · smooth[t - delay_frames]
    gain[t,f] = sqrt(clip(1 - tail[t,f] / power[t,f], 0, 1)), floored

The delay is what protects the dry sound: during the first 50 ms after an attack
the estimate is still reading the silence before it, so the gain is 1.  Later the
estimate tracks the tail's own decay and subtracts almost all of it.  Every frame
is rebuilt with a weighted overlap-add (divided by the summed squared window), so
the sample count never changes.

A file whose late/early ratio is already below ``min_ratio_db`` (-25 dB) has no
room to remove - a dry click train measures below -60 dB - and is returned as the
same object.  A render that does not reduce the measured ratio is discarded too,
so the mode never writes audio it cannot show an improvement in.

Limitation, stated in the guide: this is a decay model.  A steady pad has no
attack to protect it and no tail to track, so the mode's stationary gain
(``1 - alpha**delay_frames``, about -4 dB at the defaults) is all it applies; the
metric, and the mode, are for material with attacks.

Changed in 3.0.0: new de-reverb mode with rendered-audio decay-ratio, tilt and
pre-echo metrics (F-M4 order #8).  The array annotations name their dtype and
the numpy calls that return Any are bound to typed locals, so the 3.11 leg's
numpy 1.26 stubs check the module as the development host's 2.x ones do.

Changed in 3.3.1: the analysis window states its dtype.  ``np.hanning`` is
annotated as returning ``dtype[floating[Any]]``, so the declared ``float64``
array was refused the value; the cast says the dtype the array already has,
and nothing about the check was relaxed.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, ClassVar, NamedTuple

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import (
    clip_to_range,
    numpy_to_segment,
    segment_to_numpy,
)
from audio_suite_shared.exceptions import AudioConfigurationError

from .metrics import RepairMetrics

logger = logging.getLogger(__name__)

#: The reverberation time the correction assumes, in seconds.  A room with a
#: longer tail is only partly removed; a shorter one is over-subtracted.
DEFAULT_RT60_S: float = 0.6

#: How long after an attack the dry sound is protected, in milliseconds.  The
#: tail estimate reads audio from before this delay, so the dry sound itself is
#: never in the estimate.
DEFAULT_DELAY_MS: float = 50.0

#: A file whose late/early ratio is already below this has no room to remove.
DEFAULT_MIN_RATIO_DB: float = -25.0

#: A "tail" whose second half is not this far below its first is not decaying -
#: it is sustained sound (a pad, a held note), and there is no room to remove.
DEFAULT_DECAY_DB: float = -3.0

#: Smallest late/early reduction the plan accepts, in dB.
MIN_RATIO_REDUCTION_DB: float = 3.0

#: Largest change in spectral tilt the plan accepts, in dB per octave.
MAX_TILT_CHANGE_DB: float = 0.5

#: Largest pre-onset energy increase the plan accepts, in dB.
MAX_PRE_ECHO_DB: float = 3.0

#: STFT frame and hop, in samples (23.2 ms and 5.8 ms at 44.1 kHz).
FRAME_SIZE: int = 1024
HOP_LENGTH: int = 256

#: The floors the metric uses, so a silent window does not divide by zero.
_EPSILON: float = 1e-12

#: Window boundaries in seconds, relative to an onset.
EARLY_START_S: float = 0.0
EARLY_END_S: float = 0.08
LATE_START_S: float = 0.15
LATE_END_S: float = 0.40

#: The pre-echo window, before an onset.
PRE_ECHO_START_S: float = -0.05
PRE_ECHO_END_S: float = -0.01

#: Octave band edges for the tilt, in hertz.
_TILT_BANDS: tuple[float, ...] = (250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)

#: Gain floor, as a linear factor (-20 dB): a bin is never removed entirely.
_GAIN_FLOOR: float = 0.1


@dataclass(frozen=True)
class DereverbMetrics(RepairMetrics):
    """What the de-reverb measured on the audio it actually wrote."""

    MODE: ClassVar[str] = "dereverb"

    #: Late/early ratio of the input, in dB.
    late_early_before_db: float

    #: Late/early ratio of the output, in dB.
    late_early_after_db: float

    #: Spectral tilt of the input's dry component, in dB per octave.
    tilt_before_db: float

    #: Spectral tilt of the output's dry component, in dB per octave.
    tilt_after_db: float

    #: Change in pre-onset energy (``after - before``), in dB.
    pre_echo_change_db: float

    @property
    def ratio_reduction_db(self) -> float:
        """Return how far the late/early ratio fell, in dB.

        Returns:
            ``before - after``; positive means the tail lost energy.
        """
        return self.late_early_before_db - self.late_early_after_db

    @property
    def tilt_change_db(self) -> float:
        """Return how far the dry component's tilt moved, in dB per octave.

        Returns:
            ``after - before``.
        """
        return self.tilt_after_db - self.tilt_before_db

    def meets_acceptance(self) -> bool:
        """Return whether the plan's three figures are all met.

        Returns:
            True when the ratio fell 3 dB, the tilt moved at most 0.5 dB per
            octave and no pre-echo above the source's floor was added.
        """
        return bool(
            self.ratio_reduction_db >= MIN_RATIO_REDUCTION_DB
            and abs(self.tilt_change_db) <= MAX_TILT_CHANGE_DB
            and self.pre_echo_change_db <= MAX_PRE_ECHO_DB
        )

    def describe(self) -> str:
        """Return one line for the batch report.

        Returns:
            The before/after ratios, the tilt change and the pre-echo change.
        """
        return (
            f"late/early {self.late_early_before_db:.1f} -> "
            f"{self.late_early_after_db:.1f} dB "
            f"({self.ratio_reduction_db:.1f} dB down), "
            f"tilt {self.tilt_change_db:+.2f} dB/oct, "
            f"pre-echo {self.pre_echo_change_db:+.1f} dB"
        )


class DereverbResult(NamedTuple):
    """The de-reverb's output, its measurements and whether anything changed."""

    audio: AudioSegment
    metrics: DereverbMetrics | None
    was_modified: bool


def _envelope(
    mono: npt.NDArray[np.float64], sample_rate: int
) -> npt.NDArray[np.float64]:
    """Return a 2 ms RMS envelope of *mono*.

    Args:
        mono: The signal.
        sample_rate: Samples per second.

    Returns:
        One RMS value per 2 ms frame.
    """
    step = max(1, int(0.002 * sample_rate))
    usable = mono.size - mono.size % step
    if usable == 0:
        return np.zeros(1)
    frames = mono[:usable].reshape(-1, step)
    envelope: npt.NDArray[np.float64] = np.sqrt(np.mean(frames**2, axis=1))
    return envelope


def onset_samples(
    mono: npt.NDArray[np.floating[Any]],
    sample_rate: int,
    min_gap_s: float = 0.15,
) -> list[int]:
    """Return the sample positions of the signal's attacks.

    A frame is an attack when it carries at least a fifth of the signal's peak
    and rises more than fourfold over the loudest of the previous 40 ms.  The
    minimum gap keeps a ringing click from counting twice.

    Args:
        mono: The signal, one channel.
        sample_rate: Samples per second.
        min_gap_s: Shortest distance between two attacks.

    Returns:
        Onset positions in samples, in order.
    """
    signal = np.asarray(mono, dtype=np.float64).ravel()
    if signal.size == 0 or not np.any(signal):
        return []
    envelope = _envelope(signal, sample_rate)
    peak = float(np.max(envelope))
    if peak <= 0.0:
        return []
    lookback = max(1, int(0.040 / 0.002))
    frame = int(0.002 * sample_rate)
    onsets: list[int] = []
    last = -(10**9)
    for index in range(envelope.size):
        level = float(envelope[index])
        if level < 0.2 * peak:
            continue
        prior = (
            float(np.max(envelope[max(0, index - lookback) : index])) if index else 0.0
        )
        if level <= 4.0 * max(prior, _EPSILON) and index:
            continue
        position = index * frame
        if position - last < int(min_gap_s * sample_rate):
            continue
        onsets.append(position)
        last = position
    return onsets


def _window_energy(
    mono: npt.NDArray[np.floating[Any]],
    onsets: list[int],
    sample_rate: int,
    start_s: float,
    end_s: float,
) -> float:
    """Return the summed energy of one window after every onset.

    Args:
        mono: The signal.
        onsets: Onset positions in samples.
        sample_rate: Samples per second.
        start_s: Window start relative to the onset, in seconds.
        end_s: Window end relative to the onset, in seconds.

    Returns:
        The total energy across all onsets.
    """
    total = 0.0
    for onset in onsets:
        start = max(0, onset + int(start_s * sample_rate))
        end = min(mono.size, onset + int(end_s * sample_rate))
        if end > start:
            total += float(np.sum(np.asarray(mono[start:end], dtype=np.float64) ** 2))
    return total


def late_early_db(
    mono: npt.NDArray[np.floating[Any]],
    onsets: list[int],
    sample_rate: int,
) -> float:
    """Return the late/early energy ratio around the onsets, in dB.

    Args:
        mono: The signal, one channel.
        onsets: Onset positions in samples.
        sample_rate: Samples per second.

    Returns:
        ``10·log10(E_late / E_early)``; -120 dB when the windows are empty.
    """
    early = _window_energy(mono, onsets, sample_rate, EARLY_START_S, EARLY_END_S)
    late = _window_energy(mono, onsets, sample_rate, LATE_START_S, LATE_END_S)
    return float(10.0 * np.log10((late + _EPSILON) / (early + _EPSILON)))


def _late_decay_db(
    mono: npt.NDArray[np.floating[Any]],
    onsets: list[int],
    sample_rate: int,
) -> float:
    """Return how far the late window's second half fell below its first.

    Args:
        mono: The signal, one channel.
        onsets: Onset positions in samples.
        sample_rate: Samples per second.

    Returns:
        The change in dB across the late window; a decaying room is negative,
        a sustained sound is near 0.
    """
    midpoint_s = (LATE_START_S + LATE_END_S) / 2.0
    first = _window_energy(mono, onsets, sample_rate, LATE_START_S, midpoint_s)
    second = _window_energy(mono, onsets, sample_rate, midpoint_s, LATE_END_S)
    return float(10.0 * np.log10((second + _EPSILON) / (first + _EPSILON)))


def _band_energies(
    mono: npt.NDArray[np.floating[Any]], onsets: list[int], sample_rate: int
) -> npt.NDArray[np.float64]:
    """Return the octave-band energies of the early windows.

    Args:
        mono: The signal, one channel.
        onsets: Onset positions in samples.
        sample_rate: Samples per second.

    Returns:
        One energy per band in ``_TILT_BANDS``.
    """
    band_energy: npt.NDArray[np.float64] = np.zeros(
        len(_TILT_BANDS) - 1, dtype=np.float64
    )
    for onset in onsets:
        start = max(0, onset + int(EARLY_START_S * sample_rate))
        end = min(mono.size, onset + int(EARLY_END_S * sample_rate))
        chunk = np.asarray(mono[start:end], dtype=np.float64)
        if chunk.size < 16:
            continue
        spectrum = np.abs(np.fft.rfft(chunk * np.hanning(chunk.size))) ** 2
        frequencies = np.fft.rfftfreq(chunk.size, 1.0 / sample_rate)
        for index in range(len(_TILT_BANDS) - 1):
            low = _TILT_BANDS[index]
            high = min(_TILT_BANDS[index + 1], sample_rate / 2.0)
            if high <= low:
                continue
            band = (frequencies >= low) & (frequencies < high)
            band_energy[index] += float(np.sum(spectrum[band]))
    return band_energy


def spectral_tilt_db_per_octave(
    mono: npt.NDArray[np.floating[Any]],
    onsets: list[int],
    sample_rate: int,
) -> float:
    """Return the dry component's spectral tilt, in dB per octave.

    Args:
        mono: The signal, one channel.
        onsets: Onset positions in samples.
        sample_rate: Samples per second.

    Returns:
        The least-squares slope of the octave-band energies in dB against
        ``log2`` of the band centre; 0.0 when no band has energy.
    """
    energies = _band_energies(mono, onsets, sample_rate)
    centres = np.array(
        [
            np.sqrt(_TILT_BANDS[index] * _TILT_BANDS[index + 1])
            for index in range(len(_TILT_BANDS) - 1)
        ]
    )
    usable = energies > _EPSILON
    if np.count_nonzero(usable) < 2:
        return 0.0
    return float(
        np.polyfit(np.log2(centres[usable]), 10.0 * np.log10(energies[usable]), 1)[0]
    )


def measure_dereverb_metrics(
    before: npt.NDArray[np.floating[Any]],
    after: npt.NDArray[np.floating[Any]],
    sample_rate: int,
) -> DereverbMetrics:
    """Measure the ratios, tilt and pre-echo of a repair on its own output.

    The onsets come from the input, so the same moments are compared in both
    signals.

    Args:
        before: The input signal, one channel.
        after: The output signal, one channel.
        sample_rate: Samples per second.

    Returns:
        The metrics; a signal with no attacks reports -120 dB ratios.
    """
    source = np.asarray(before, dtype=np.float64).ravel()
    rendered = np.asarray(after, dtype=np.float64).ravel()
    onsets = onset_samples(source, sample_rate)
    if not onsets:
        return DereverbMetrics(-120.0, -120.0, 0.0, 0.0, 0.0)

    pre_before = _window_energy(
        source, onsets, sample_rate, PRE_ECHO_START_S, PRE_ECHO_END_S
    )
    pre_after = _window_energy(
        rendered, onsets, sample_rate, PRE_ECHO_START_S, PRE_ECHO_END_S
    )
    pre_echo = 10.0 * np.log10((pre_after + _EPSILON) / (pre_before + _EPSILON))
    return DereverbMetrics(
        late_early_before_db=late_early_db(source, onsets, sample_rate),
        late_early_after_db=late_early_db(rendered, onsets, sample_rate),
        tilt_before_db=spectral_tilt_db_per_octave(source, onsets, sample_rate),
        tilt_after_db=spectral_tilt_db_per_octave(rendered, onsets, sample_rate),
        pre_echo_change_db=float(pre_echo),
    )


def _stft(
    mono: npt.NDArray[np.float64],
) -> tuple[npt.NDArray[np.complex128], npt.NDArray[np.float64], int]:
    """Return the Hann-windowed STFT of *mono*.

    Args:
        mono: The signal, one channel.

    Returns:
        ``(spectrum, window, length)``: one row per frame, the analysis
        window, and the padded length the inverse needs.
    """
    window: npt.NDArray[np.float64] = np.hanning(FRAME_SIZE).astype(
        np.float64, copy=False
    )
    if mono.size < FRAME_SIZE:
        padded: npt.NDArray[np.float64] = np.zeros(FRAME_SIZE)
        padded[: mono.size] = mono
        mono = padded
    remainder = (mono.size - FRAME_SIZE) % HOP_LENGTH
    pad = 0 if remainder == 0 else HOP_LENGTH - remainder
    padded = np.concatenate([mono, np.zeros(pad)])
    frames = 1 + (padded.size - FRAME_SIZE) // HOP_LENGTH
    indices = np.arange(FRAME_SIZE)[None, :] + HOP_LENGTH * np.arange(frames)[:, None]
    return np.fft.rfft(padded[indices] * window, axis=1), window, padded.size


def _istft(
    spectrum: npt.NDArray[np.complex128],
    window: npt.NDArray[np.float64],
    length: int,
) -> npt.NDArray[np.float64]:
    """Rebuild the signal with a weighted overlap-add.

    Args:
        spectrum: The frames to rebuild.
        window: The analysis window used to make them.
        length: The length to return.

    Returns:
        The rebuilt signal, ``length`` samples long.
    """
    frames = np.fft.irfft(spectrum, n=FRAME_SIZE, axis=1) * window
    total = HOP_LENGTH * (frames.shape[0] - 1) + FRAME_SIZE
    output = np.zeros(total)
    weight = np.zeros(total)
    for index in range(frames.shape[0]):
        start = index * HOP_LENGTH
        output[start : start + FRAME_SIZE] += frames[index]
        weight[start : start + FRAME_SIZE] += window**2
    output /= np.maximum(weight, 1e-9)
    return output[:length]


def _de_reverb_channel(
    mono: npt.NDArray[np.floating[Any]],
    sample_rate: int,
    rt60_s: float,
    delay_ms: float,
) -> npt.NDArray[np.float64]:
    """Suppress the modelled tail of one channel.

    Args:
        mono: The channel, one dimension.
        sample_rate: Samples per second.
        rt60_s: The assumed reverberation time.
        delay_ms: How long the dry sound is protected.

    Returns:
        The processed channel, the same length.
    """
    signal = np.asarray(mono, dtype=np.float64).ravel()
    spectrum, window, padded_length = _stft(signal)
    power = np.abs(spectrum) ** 2

    # Energy decays 60 dB over ``rt60_s``: this is the factor per hop.
    alpha = float(np.exp(-6.9078 * HOP_LENGTH / sample_rate / rt60_s))
    smoothed = np.zeros_like(power)
    running = np.zeros(power.shape[1])
    for index in range(power.shape[0]):
        running = alpha * running + (1.0 - alpha) * power[index]
        smoothed[index] = running

    delay_frames = max(1, int(round(delay_ms / 1000.0 * sample_rate / HOP_LENGTH)))
    tail = np.zeros_like(power)
    if delay_frames < power.shape[0]:
        tail[delay_frames:] = alpha**delay_frames * smoothed[:-delay_frames]

    ratio = np.clip(1.0 - tail / np.maximum(power, _EPSILON), 0.0, 1.0)
    gain = np.maximum(np.sqrt(ratio), _GAIN_FLOOR)
    return _istft(spectrum * gain, window, padded_length)[: signal.size]


def dereverb_segment(
    audio: AudioSegment,
    rt60_s: float = DEFAULT_RT60_S,
    delay_ms: float = DEFAULT_DELAY_MS,
    min_ratio_db: float = DEFAULT_MIN_RATIO_DB,
) -> DereverbResult:
    """Remove reverberation from *audio*, reporting what changed.

    Args:
        audio: The segment to repair.
        rt60_s: The assumed reverberation time, in seconds.
        delay_ms: How long the dry sound is protected, in milliseconds.
        min_ratio_db: A file already below this late/early ratio is returned
            unchanged.

    Returns:
        The repaired segment, its metrics (``None`` for silence) and whether it
        was modified.

    Raises:
        AudioConfigurationError: If ``rt60_s`` or ``delay_ms`` is not positive,
            or ``min_ratio_db`` is not below the acceptance's own floor.
    """
    if rt60_s <= 0.0:
        raise AudioConfigurationError(f"rt60_s must be > 0, got {rt60_s}")
    if delay_ms <= 0.0:
        raise AudioConfigurationError(f"delay_ms must be > 0, got {delay_ms}")
    if min_ratio_db >= -MIN_RATIO_REDUCTION_DB:
        raise AudioConfigurationError(
            f"min_ratio_db must be below {-MIN_RATIO_REDUCTION_DB}, got {min_ratio_db}"
        )

    samples, sample_rate = segment_to_numpy(audio)
    before = np.asarray(samples, dtype=np.float64)
    if before.size == 0 or not np.any(before):
        logger.debug("de-reverb: silence, nothing to measure")
        return DereverbResult(audio, None, False)
    mono_before = before.mean(axis=0)
    unchanged = measure_dereverb_metrics(mono_before, mono_before, sample_rate)
    if unchanged.late_early_before_db < min_ratio_db:
        logger.debug(
            "de-reverb: late/early %.1f dB is below %.1f, left alone",
            unchanged.late_early_before_db,
            min_ratio_db,
        )
        return DereverbResult(audio, unchanged, False)

    onsets = onset_samples(mono_before, sample_rate)
    decay = _late_decay_db(mono_before, onsets, sample_rate)
    if decay > DEFAULT_DECAY_DB:
        logger.debug(
            "de-reverb: the late window decays only %.1f dB, so it is sustained "
            "sound rather than a tail; left alone",
            decay,
        )
        return DereverbResult(audio, unchanged, False)

    channels = before.shape[0]
    processed = np.stack(
        [
            _de_reverb_channel(before[channel], sample_rate, rt60_s, delay_ms)
            for channel in range(channels)
        ]
    )
    cleaned = clip_to_range(processed.astype(np.float32))
    metrics = measure_dereverb_metrics(mono_before, cleaned.mean(axis=0), sample_rate)
    if metrics.ratio_reduction_db <= 0.0:
        logger.info(
            "de-reverb: no ratio improvement (%.1f dB), keeping the input",
            metrics.ratio_reduction_db,
        )
        return DereverbResult(audio, metrics, False)

    repaired = numpy_to_segment(
        cleaned,
        sample_rate,
        sample_width=audio.sample_width,
        num_channels=channels,
    )
    return DereverbResult(repaired, metrics, True)
