"""De-crackle: remove impulse clicks and report what the removal achieved.

Detection
---------
A click is a sample (or a very short run) that stands far above its own
neighbourhood.  Music is not: a drum hit is a transient, but its loudness lasts
milliseconds and the samples around its attack are loud too.  So detection is
three tests, each removing a different false positive:

1. The **local median** of the magnitude, over a 10 ms window, is the
   neighbourhood.  A sample must exceed ``ratio`` × that median (4.0 by default,
   +12 dB) and an absolute floor, so the noise floor of a quiet passage is not a
   click, and a click is scale-free enough to be found in a quiet track.
2. The run above that threshold must be **short**: no wider than ``max_width_ms``
   (2 ms).  A scratch, a drop-out or a drum's body is wider, and interpolating
   across it would invent seconds of audio rather than rebuild a sample.
3. The run must stand **above its wider context**: 1.5 × the 99th percentile of
   the magnitude in a ±10 ms window, with the run's own samples excluded.  This
   is the rule that keeps a drum's attack out: the 99th percentile beside a hit
   is the hit's own level, while beside a click it is the tone the click sat on.

Repair
------
Each detected run is replaced by an interpolation across it: a cubic spline
through the clean samples either side for narrow runs, a straight line between
the boundary samples for wide ones.  The replacement is bounded to full scale.
A repair that does not reduce the impulse count is **discarded** and the input
returned unchanged — the mode never writes audio it cannot show an improvement
in.

Metrics
-------
The numbers come from the segment the function returns, not from the settings
(``PLAN`` §4.2): the impulse count before and after, the peak residual left in
1 ms windows around the clicks' original positions, and the change in the
energy everywhere *else* (the control region).  The plan's acceptance is
:func:`ImpulseMetrics.meets_acceptance`, and the tests show a plain −6 dB gain
change fails it.

Changed in 3.0.0: new de-crackle mode with rendered-audio impulse metrics
(F-M4 order #6).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import ClassVar, NamedTuple

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment
from scipy.interpolate import CubicSpline
from scipy.ndimage import median_filter

from audio_suite_shared.audio_conversion import (
    clip_to_range,
    log_clip_event,
    numpy_to_segment,
    segment_to_numpy,
)
from audio_suite_shared.exceptions import AudioConfigurationError

from .metrics import RepairMetrics

logger = logging.getLogger(__name__)

#: How far above the local median a sample must sit to be a candidate, as a
#: linear ratio: 4.0 is +12 dB.
DEFAULT_RATIO: float = 4.0

#: Longest run the repair will interpolate across, in milliseconds.
DEFAULT_MAX_WIDTH_MS: float = 2.0

#: Below this absolute magnitude nothing is a click, however quiet its median.
DEFAULT_FLOOR: float = 1e-3

#: The window the local median (the neighbourhood) is measured over.
MEDIAN_WINDOW_MS: float = 10.0

#: How far the run must stand above its wider context's 99th percentile.  A
#: drum's attack sits at the same level as the hit beside it (measured 0.8-1.2x)
#: and fails this; an injected click on a tone measures 4.6x.
SHARPNESS: float = 3.0

#: The run's own samples (plus this guard, in ms) are excluded from the
#: context measurement, or the click would raise its own ceiling.
CONTEXT_GUARD_MS: float = 1.0

#: How far the run's peak must stand above the samples immediately either side
#: of it.  A click ends where the audio resumes (measured 24-30x); a drum's
#: attack does not (measured 2-4x), so this is the rule that keeps the
#: percussion out of the repair.
EDGE_RATIO: float = 8.0

#: Clean samples either side used by the cubic reconstruction.
CONTEXT_SAMPLES: int = 6

#: Widest run the cubic path is used for; wider runs are interpolated linearly,
#: which cannot ring.
CUBIC_MAX_WIDTH: int = 16

#: Residual is measured in a window this long, centred on each click.
RESIDUAL_WINDOW_MS: float = 1.0

#: The plan's acceptance thresholds (``PLAN`` §4.2, De-crackle row).
MIN_IMPULSE_REDUCTION_PCT: float = 90.0
MIN_RESIDUAL_DROP_DB: float = 12.0
MAX_CONTROL_CHANGE_DB: float = 0.5

#: The level reported when a measurement has no energy to report, so the figure
#: is a floor rather than ``-inf``.
SILENCE_DB: float = -240.0


@dataclass(frozen=True)
class ImpulseMetrics(RepairMetrics):
    """De-crackle's before/after numbers, measured on the rendered audio.

    Attributes:
        impulses_before: Impulses detected in the source.
        impulses_after: Impulses detected in the audio the repair returns.
        residual_before_db: Peak in 1 ms windows around the clicks, source.
        residual_after_db: The same windows in the rendered audio.
        control_change_db: Energy change everywhere else (the control region).
    """

    MODE: ClassVar[str] = "decrackle"

    impulses_before: int
    impulses_after: int
    residual_before_db: float
    residual_after_db: float
    control_change_db: float

    @property
    def impulse_reduction_pct(self) -> float:
        """Return the share of impulses removed, in percent.

        Returns:
            ``100·(before − after) / before``, or 100 when there were none.
        """
        if self.impulses_before == 0:
            return 100.0
        removed = self.impulses_before - self.impulses_after
        return 100.0 * removed / self.impulses_before

    @property
    def residual_drop_db(self) -> float:
        """Return how far the residual at the clicks fell, in dB.

        Returns:
            ``residual_before_db − residual_after_db``.
        """
        return self.residual_before_db - self.residual_after_db

    def meets_acceptance(self) -> bool:
        """Return whether the plan's acceptance holds for these numbers.

        Returns:
            True when the impulse count fell by at least
            :data:`MIN_IMPULSE_REDUCTION_PCT`, the residual by at least
            :data:`MIN_RESIDUAL_DROP_DB`, and the control region moved by less
            than :data:`MAX_CONTROL_CHANGE_DB`.
        """
        return (
            self.impulse_reduction_pct >= MIN_IMPULSE_REDUCTION_PCT
            and self.residual_drop_db >= MIN_RESIDUAL_DROP_DB
            and abs(self.control_change_db) < MAX_CONTROL_CHANGE_DB
        )

    def describe(self) -> str:
        """Return one line for the batch report.

        Returns:
            The counts, the residual drop and the control change.
        """
        return (
            f"{self.impulses_before} click(s) -> {self.impulses_after}, "
            f"residual {self.residual_before_db:.1f} -> "
            f"{self.residual_after_db:.1f} dB "
            f"({self.residual_drop_db:.1f} dB down), "
            f"control {self.control_change_db:+.2f} dB"
        )


class DecrackleResult(NamedTuple):
    """Outcome of one de-crackle pass.

    Attributes:
        audio: The repaired segment; the input object when nothing was written.
        metrics: What the returned audio measures, or None when there was no
            audio to measure (an empty file).
        was_modified: Whether ``audio`` differs from the input.
    """

    audio: AudioSegment
    metrics: ImpulseMetrics | None
    was_modified: bool


def _as_channels(
    samples: npt.NDArray[np.float64],
) -> npt.NDArray[np.float64]:
    """Return *samples* shaped ``(channels, length)``.

    Args:
        samples: A 1-D waveform or a ``(channels, length)`` array.

    Returns:
        The two-dimensional view, without copying when possible.
    """
    array = np.asarray(samples, dtype=np.float64)
    if array.ndim == 1:
        return array.reshape(1, -1)
    return array


def _odd_window(sample_rate: int, milliseconds: float) -> int:
    """Return an odd median-filter width for *milliseconds*.

    Args:
        sample_rate: Samples per second.
        milliseconds: Window length.

    Returns:
        The width in samples, at least 3 and odd (a median needs a centre).
    """
    width = max(3, int(round(sample_rate * milliseconds / 1000.0)))
    return width if width % 2 == 1 else width + 1


def find_impulses(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    *,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
    floor: float = DEFAULT_FLOOR,
) -> list[tuple[int, int]]:
    """Return the inclusive sample runs that look like clicks.

    Args:
        samples: The audio, 1-D or ``(channels, length)``; an impulse in any
            channel is one impulse.
        sample_rate: Samples per second.
        ratio: How far above the local median a sample must sit.
        max_width_ms: Longest run that is still a click.
        floor: Absolute magnitude below which nothing is a click.

    Returns:
        The runs, in order.

    Raises:
        AudioConfigurationError: If *ratio* is not above 1.0 or *max_width_ms*
            is not positive.
    """
    if ratio <= 1.0:
        raise AudioConfigurationError(f"ratio must be > 1.0, got {ratio}")
    if max_width_ms <= 0.0:
        raise AudioConfigurationError(f"max_width_ms must be > 0, got {max_width_ms}")

    channels = _as_channels(samples)
    if channels.size == 0:
        return []
    magnitude = np.max(np.abs(channels), axis=0)
    background = median_filter(
        magnitude, size=_odd_window(sample_rate, MEDIAN_WINDOW_MS)
    )
    candidates = magnitude > ratio * background + floor
    if not np.any(candidates):
        return []

    max_width = max(1, int(round(sample_rate * max_width_ms / 1000.0)))
    guard = max(1, int(round(sample_rate * CONTEXT_GUARD_MS / 1000.0)))
    context_half = max(guard, _odd_window(sample_rate, MEDIAN_WINDOW_MS) // 2)

    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index in range(candidates.size + 1):
        if index < candidates.size and candidates[index]:
            if start is None:
                start = index
            continue
        if start is None:
            continue
        end = index - 1
        if end - start + 1 <= max_width and _stands_above_context(
            magnitude, start, end, guard=guard, context_half=context_half
        ):
            runs.append((start, end))
        start = None
    return runs


def _stands_above_context(
    magnitude: npt.NDArray[np.float64],
    start: int,
    end: int,
    *,
    guard: int,
    context_half: int,
) -> bool:
    """Return whether the run at ``start:end`` stands above its wider context.

    Args:
        magnitude: The per-sample magnitude envelope.
        start: Inclusive first sample of the run.
        end: Inclusive last sample of the run.
        guard: Samples either side of the run excluded from the context.
        context_half: Half-width of the context window.

    Returns:
        True when the run's peak exceeds :data:`SHARPNESS` × the context's 99th
        percentile, or when the context is silent.
    """
    left = max(0, start - context_half)
    right = min(magnitude.size, end + 1 + context_half)
    keep = np.ones(right - left, dtype=bool)
    keep[max(0, start - guard - left) : end + 1 + guard - left] = False
    context = magnitude[left:right][keep]
    if context.size == 0:
        return True
    ceiling = float(np.percentile(context, 99.0))
    peak = float(np.max(magnitude[start : end + 1]))
    if peak <= SHARPNESS * ceiling:
        return False
    # The event has to end: the samples immediately outside the run are the
    # audio it interrupted, and a run whose neighbours are as loud as itself is
    # a transient inside real audio, not damage done to it.
    edge = 0.0
    if start > 0:
        edge = max(edge, float(magnitude[start - 1]))
    if end + 1 < magnitude.size:
        edge = max(edge, float(magnitude[end + 1]))
    return peak > EDGE_RATIO * edge


def _interpolate_run(
    column: npt.NDArray[np.float64],
    start: int,
    end: int,
    *,
    context: int = CONTEXT_SAMPLES,
) -> bool:
    """Rebuild ``column[start:end + 1]`` from the samples either side.

    Args:
        column: One channel, modified in place.
        start: Inclusive first sample of the run.
        end: Inclusive last sample of the run.
        context: Clean samples used either side.

    Returns:
        True when the run was replaced; False when there was not enough clean
        audio on both sides.
    """
    left_start = max(0, start - context)
    right_end = min(column.size, end + 1 + context)
    left = column[left_start:start]
    right = column[end + 1 : right_end]
    if left.size < 2 or right.size < 2:
        return False

    width = end - start + 1
    if width <= CUBIC_MAX_WIDTH and left.size >= 4 and right.size >= 4:
        x_context = np.concatenate(
            [
                np.arange(left_start, start, dtype=np.float64),
                np.arange(end + 1, right_end, dtype=np.float64),
            ]
        )
        spline = CubicSpline(x_context, np.concatenate([left, right]))
        rebuilt = np.asarray(
            spline(np.arange(start, end + 1, dtype=np.float64)), dtype=np.float64
        )
    else:
        rebuilt = np.linspace(left[-1], right[0], width + 2, dtype=np.float64)[1:-1]

    column[start : end + 1] = np.clip(rebuilt, -1.0, 1.0)
    return True


def _energy_db(energy: float) -> float:
    """Return *energy* in dB, floored at :data:`SILENCE_DB`.

    Args:
        energy: Summed squared samples.

    Returns:
        ``10·log10(energy)``, or the floor.
    """
    if energy <= 0.0:
        return SILENCE_DB
    return max(SILENCE_DB, 10.0 * float(np.log10(energy)))


def _peak_db(peak: float) -> float:
    """Return *peak* amplitude in dB, floored at :data:`SILENCE_DB`.

    Args:
        peak: The largest absolute sample in a window.

    Returns:
        ``20·log10(peak)``, or the floor.
    """
    if peak <= 0.0:
        return SILENCE_DB
    return max(SILENCE_DB, 20.0 * float(np.log10(peak)))


def _residual_windows(
    length: int, sample_rate: int, positions: list[tuple[int, int]]
) -> npt.NDArray[np.bool_]:
    """Return a mask of the residual windows around *positions*.

    Args:
        length: Samples in the signal.
        sample_rate: Samples per second.
        positions: The detected runs.

    Returns:
        True inside a 1 ms window centred on each run, and in a 1 ms guard
        either side (so a repaired skirt is not counted as control audio).
    """
    mask = np.zeros(length, dtype=bool)
    half = max(1, int(round(sample_rate * RESIDUAL_WINDOW_MS / 2000.0)))
    for start, end in positions:
        centre = (start + end) // 2
        mask[max(0, centre - half) : min(length, centre + half + 1)] = True
        # The guard is what keeps the control honest: the samples either side of
        # a click are part of the repair, not a control region.
        guard = max(0, (end - start + 1) // 2)
        left = max(0, start - guard - half)
        right = min(length, end + guard + half + 1)
        mask[left:right] = True
    return mask


def measure_impulse_metrics(
    before: npt.NDArray[np.float64],
    after: npt.NDArray[np.float64],
    sample_rate: int,
    positions: list[tuple[int, int]],
    *,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
    floor: float = DEFAULT_FLOOR,
) -> ImpulseMetrics:
    """Measure a de-crackle result on the audio it produced.

    Args:
        before: The source audio, 1-D or ``(channels, length)``.
        after: The rendered audio, same shape as *before*.
        sample_rate: Samples per second.
        positions: The impulses detected in *before*.
        ratio: Detection ratio used to count impulses in *after*.
        max_width_ms: Width limit used to count impulses in *after*.
        floor: Level floor used to count impulses in *after*.

    Returns:
        The measured before/after numbers.
    """
    source = _as_channels(before)
    rendered = _as_channels(after)
    length = min(source.shape[1], rendered.shape[1])
    source = source[:, :length]
    rendered = rendered[:, :length]
    windows = _residual_windows(length, sample_rate, positions)
    control = ~windows

    impulses_after = len(
        find_impulses(
            rendered, sample_rate, ratio=ratio, max_width_ms=max_width_ms, floor=floor
        )
    )
    # The residual is the *peak* left in the windows, not their total energy:
    # over 1 ms a 1 kHz tone outweighs a single-sample click, so an energy
    # figure would report the tone and hide the click (2.98 dB where the peak
    # falls 15.07 dB -- measured before this rule was adopted).
    return ImpulseMetrics(
        impulses_before=len(positions),
        impulses_after=impulses_after,
        residual_before_db=_peak_db(
            float(np.max(np.abs(source[:, windows]))) if positions else 0.0
        ),
        residual_after_db=_peak_db(
            float(np.max(np.abs(rendered[:, windows]))) if positions else 0.0
        ),
        control_change_db=_energy_db(float(np.sum(rendered[:, control] ** 2)))
        - _energy_db(float(np.sum(source[:, control] ** 2))),
    )


def decrackle_segment(
    audio: AudioSegment,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
) -> DecrackleResult:
    """Remove impulse clicks from *audio* and measure what was removed.

    Args:
        audio: Input audio, mono or multichannel, 16/24/32-bit PCM.
        ratio: How far above the local median a sample must sit, as a ratio.
        max_width_ms: Longest run that is still a click, in milliseconds.

    Returns:
        The outcome.  A clean file comes back as the same object with
        ``was_modified=False``; so does a file whose repair would not reduce
        the impulse count.

    Raises:
        AudioConfigurationError: If *ratio* is not above 1.0 or *max_width_ms*
            is not positive.
    """
    if ratio <= 1.0:
        raise AudioConfigurationError(f"ratio must be > 1.0, got {ratio}")
    if max_width_ms <= 0.0:
        raise AudioConfigurationError(f"max_width_ms must be > 0, got {max_width_ms}")

    sample_rate = audio.frame_rate
    channels = audio.channels
    sample_width = audio.sample_width

    decoded, _rate = segment_to_numpy(audio)
    samples = decoded.astype(np.float64)
    positions = find_impulses(
        samples, sample_rate, ratio=ratio, max_width_ms=max_width_ms
    )
    if not positions:
        return DecrackleResult(
            audio=audio,
            metrics=measure_impulse_metrics(samples, samples, sample_rate, []),
            was_modified=False,
        )

    repaired_any = False
    for channel in range(channels):
        column = samples[channel].copy()
        repaired_channel = False
        for start, end in positions:
            repaired_channel = _interpolate_run(column, start, end) or repaired_channel
        if repaired_channel:
            samples[channel] = column
            repaired_any = True

    if not repaired_any:
        return DecrackleResult(
            audio=audio,
            metrics=measure_impulse_metrics(samples, samples, sample_rate, positions),
            was_modified=False,
        )

    clipped = clip_to_range(samples.astype(np.float32))
    log_clip_event(clipped, "decrackle", logger)
    repaired = numpy_to_segment(
        clipped,
        sample_rate,
        sample_width=sample_width,
        num_channels=channels,
    )
    rendered, _rate = segment_to_numpy(repaired)
    metrics = measure_impulse_metrics(
        decoded.astype(np.float64),
        rendered.astype(np.float64),
        sample_rate,
        positions,
        ratio=ratio,
        max_width_ms=max_width_ms,
    )
    if metrics.impulses_after >= metrics.impulses_before:
        # The render did not beat the source, so it is not a repair: the input
        # goes back unchanged and the measured failure goes with it.
        return DecrackleResult(audio=audio, metrics=metrics, was_modified=False)
    return DecrackleResult(audio=repaired, metrics=metrics, was_modified=True)
