"""render.py — one overview image per viewport, never one pixel per frame.

A ten-minute file is ~51,700 frames wide and 1,025 bins tall; a canvas is about
1,200 pixels wide, so drawing every frame is both slower and less truthful than
decimating.  Each output column therefore aggregates the frames that fall in it:
its **peak** is the loudest cell in the bucket and its **trough** the quietest,
which is what keeps a click a few frames wide visible after the reduction.  The
plan's acceptance rule is stated in those terms (F-M2 §3.2), and
``test_render.py`` compares the drawn envelope with the decoded magnitudes'
own bucket maxima rather than with this module's intermediate arrays.

The frequency axis is bucketed the same way: a row is a band of bins, and it
shows the loudest cell in that band, so a narrow tone is not averaged away by
the bins around it.

Changed in 3.0.0: new module — viewport decimation and its coloured overview
(F-M2 order #5).  The levels array is bound to a typed local rather than
returned from a numpy call the 3.11 leg's numpy 1.26 stubs type as Any.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from spectral_repair.core.stft import FloatArray, Spectrogram


class RenderError(ValueError):
    """A viewport or canvas size that cannot describe an image."""


#: Display levels the overview is quantised to (8-bit, as a PNG image is).
MAX_LEVEL = 255

#: How far below the loudest cell the colour scale starts, in dB.  Ninety dB
#: shows a click on a quiet passage without turning the noise floor white.
DEFAULT_FLOOR_DB = 90.0


@dataclass(frozen=True)
class Viewport:
    """The time/frequency window a canvas is showing.

    Attributes:
        start_s: Left edge in seconds.
        end_s: Right edge in seconds.
        low_hz: Bottom edge in hertz.
        high_hz: Top edge in hertz.
    """

    start_s: float
    end_s: float
    low_hz: float
    high_hz: float

    @classmethod
    def full(cls, spectrogram: Spectrogram) -> Viewport:
        """Return the viewport covering the whole analysis.

        Args:
            spectrogram: The analysis to describe.

        Returns:
            A :class:`Viewport` from the first frame to the last, 0 Hz to
            Nyquist.
        """
        return cls(
            start_s=float(spectrogram.times[0]),
            end_s=float(spectrogram.times[-1]),
            low_hz=0.0,
            high_hz=float(spectrogram.frequencies[-1]),
        )

    def clamped(self, spectrogram: Spectrogram) -> Viewport:
        """Return this viewport limited to *spectrogram*'s grid.

        A zoom that has reached the edge of the analysis keeps a non-empty
        window: a canvas asked for an empty region draws nothing at all, which
        looks like a failed render rather than the edge of the file.

        Args:
            spectrogram: The analysis the viewport is resolved against.

        Returns:
            The viewport, inside the analysed times and frequencies.
        """
        first_time = float(spectrogram.times[0])
        last_time = float(spectrogram.times[-1])
        step_s = spectrogram.hop_length / float(spectrogram.sample_rate)
        start = max(self.start_s, first_time)
        end = min(self.end_s, last_time)
        if end <= start:
            end = min(start + step_s, last_time)
            start = max(end - step_s, first_time)

        nyquist = float(spectrogram.frequencies[-1])
        low = min(max(self.low_hz, 0.0), nyquist)
        high = min(max(self.high_hz, low), nyquist)
        if high <= low:
            high = min(low + nyquist / 8.0, nyquist)
        return Viewport(start, end, low, high)


@dataclass(frozen=True)
class RenderedView:
    """One prepared overview, ready to hand to a canvas.

    Attributes:
        levels: Display levels, shaped ``(height, width)``, ``0`` at the colour
            floor and :data:`MAX_LEVEL` at the loudest cell.
        column_low_levels: Each column's quietest cell in the view.
        column_high_levels: Each column's loudest cell in the view.
        frequencies: Each drawn row's centre frequency in Hz, ascending.
        times: Each drawn column's centre time in seconds.
        viewport: The window the image describes, already clamped.
        peak_db: The loudest cell's level, which the colour scale is relative
            to.
        floor_db: The colour floor in dB below ``peak_db``.
    """

    levels: npt.NDArray[np.uint8]
    column_low_levels: npt.NDArray[np.uint8]
    column_high_levels: npt.NDArray[np.uint8]
    frequencies: FloatArray
    times: FloatArray
    viewport: Viewport
    peak_db: float
    floor_db: float

    @property
    def width(self) -> int:
        """Return the number of pixel columns."""
        return int(self.levels.shape[1])

    @property
    def height(self) -> int:
        """Return the number of pixel rows."""
        return int(self.levels.shape[0])


def _bucket_bounds(count: int, buckets: int) -> list[tuple[int, int]]:
    """Split ``range(count)`` into *buckets* contiguous, non-empty slices.

    Args:
        count: Number of items to split.
        buckets: Number of slices wanted.

    Returns:
        ``(start, stop)`` pairs covering every index exactly once.  When
        *buckets* exceeds *count* the remaining slices repeat the last item,
        because a canvas cannot have fewer columns than it was asked for.
    """
    if count < 1:
        raise RenderError("A view needs at least one cell to draw.")
    if buckets < 1:
        raise RenderError(f"A view needs at least one column, not {buckets}.")
    edges = np.linspace(0, count, buckets + 1).astype(np.int64)
    bounds: list[tuple[int, int]] = []
    for start, stop in zip(edges[:-1], edges[1:], strict=True):
        if stop <= start:
            stop = min(start + 1, count)
            start = max(stop - 1, 0)
        bounds.append((int(start), int(stop)))
    return bounds


def _levels(db: FloatArray, peak_db: float, floor_db: float) -> npt.NDArray[np.uint8]:
    """Quantise *db* to display levels relative to *peak_db*."""
    span = max(peak_db - (peak_db - floor_db), 1e-9)
    scaled = (db - (peak_db - floor_db)) / span * MAX_LEVEL
    levels: npt.NDArray[np.uint8] = np.clip(np.round(scaled), 0, MAX_LEVEL).astype(
        np.uint8
    )
    return levels


def render_viewport(
    spectrogram: Spectrogram,
    viewport: Viewport,
    *,
    width: int = 1000,
    height: int = 400,
    floor_db: float = DEFAULT_FLOOR_DB,
) -> RenderedView:
    """Reduce one viewport to a *height* x *width* overview.

    Args:
        spectrogram: The analysis to draw.
        viewport: The time/frequency window wanted; clamped to the grid.
        width: Pixel columns to produce.
        height: Pixel rows to produce.
        floor_db: Colour range in dB below the loudest cell.

    Returns:
        A :class:`RenderedView`.  Its peak and trough arrays describe the same
        buckets as its image, so a caller can test the reduction directly.

    Raises:
        RenderError: If the canvas size or the colour range is not usable.
    """
    if width < 1 or height < 1:
        raise RenderError(f"A view must be at least 1x1 pixels, not {width}x{height}.")
    if not floor_db > 0.0:
        raise RenderError(f"The colour range must be positive, not {floor_db}.")

    window = viewport.clamped(spectrogram)
    times = spectrogram.times
    frequencies = spectrogram.frequencies
    time_index = np.flatnonzero((times >= window.start_s) & (times <= window.end_s))
    freq_index = np.flatnonzero(
        (frequencies >= window.low_hz) & (frequencies <= window.high_hz)
    )
    # A grid property is derived from the analysis parameters, so a
    # hand-built spectrogram can describe more bins than it holds.  Indexing is
    # clipped to the data rather than trusted, because an IndexError here would
    # lose the whole view instead of the rows that exist.
    freq_index = freq_index[freq_index < spectrogram.data.shape[0]]
    time_index = time_index[time_index < spectrogram.data.shape[1]]
    if time_index.size == 0:
        time_index = np.array(
            [int(np.argmin(np.abs(times - window.start_s))) % spectrogram.data.shape[1]]
        )
    if freq_index.size == 0:
        freq_index = np.array(
            [
                int(np.argmin(np.abs(frequencies - window.low_hz)))
                % spectrogram.data.shape[0]
            ]
        )

    cells = spectrogram.data[np.ix_(freq_index, time_index)]
    with np.errstate(divide="ignore"):
        db = 20.0 * np.log10(np.maximum(np.abs(cells), 1e-12))
    peak_db = float(np.max(db))

    row_bounds = _bucket_bounds(freq_index.size, min(height, freq_index.size))
    frequency_rows = np.array(
        [float(np.mean(frequencies[freq_index[a:b]])) for a, b in row_bounds],
        dtype=np.float64,
    )
    row_peak = np.vstack([np.max(db[a:b], axis=0) for a, b in row_bounds])

    column_bounds = _bucket_bounds(time_index.size, min(width, time_index.size))
    column_times = np.array(
        [float(np.mean(times[time_index[a:b]])) for a, b in column_bounds],
        dtype=np.float64,
    )
    image = np.vstack(
        [
            np.array([np.max(row_peak[row, a:b]) for a, b in column_bounds])
            for row in range(row_peak.shape[0])
        ]
    )
    column_high = np.array([np.max(db[:, a:b]) for a, b in column_bounds])
    column_low = np.array([np.min(db[:, a:b]) for a, b in column_bounds])

    return RenderedView(
        levels=_levels(image, peak_db, floor_db),
        column_low_levels=_levels(column_low, peak_db, floor_db),
        column_high_levels=_levels(column_high, peak_db, floor_db),
        frequencies=frequency_rows,
        times=column_times,
        viewport=window,
        peak_db=peak_db,
        floor_db=floor_db,
    )


__all__ = [
    "DEFAULT_FLOOR_DB",
    "MAX_LEVEL",
    "RenderedView",
    "RenderError",
    "Viewport",
    "render_viewport",
]
