"""canvas.py — the per-channel waveform view, its selection and its zoom.

The canvas draws a decimated min/max envelope for each channel, never the
whole sample array, so a long file still redraws quickly when the view zooms.
One left-button drag selects a time range through the shared
:class:`~audio_suite_shared.trace_selection.TimeSelection`; one click places
the playhead; the scroll wheel zooms around the pointer.  The canvas owns no
editing logic: it reports the gesture to the window and draws what the window
hands back.

Changed in 3.6.0: new module — the Waveform Editor waveform canvas
(PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from audio_suite_shared import styles
from audio_suite_shared.trace_selection import SelectionError, TimeSelection
from audio_suite_shared.waveform_edits import FloatBuffer

#: A drag shorter than this many pixels is a click that places the playhead.
MIN_DRAG_PIXELS = 4

#: The closest a zoom can get to the audio, in seconds.
MIN_VIEW_SPAN_S = 0.01

#: Colour of the waveform trace and the selection band.
WAVE_COLOUR = "#38bdf8"
SELECTION_COLOUR = "#facc15"
PLAYHEAD_COLOUR = "#fb923c"
AXIS_BG = "#101018"

__all__ = [
    "MIN_DRAG_PIXELS",
    "MIN_VIEW_SPAN_S",
    "TimeViewport",
    "WaveformCanvas",
    "envelope",
    "selection_from_seconds",
]


@dataclass(frozen=True)
class TimeViewport:
    """The visible time window, in seconds.

    Attributes:
        start_s: Start of the visible window, included.
        end_s: End of the visible window, excluded.
    """

    start_s: float
    end_s: float

    def __post_init__(self) -> None:
        """Refuse a window that is empty, reversed or not finite."""
        if not (math.isfinite(self.start_s) and math.isfinite(self.end_s)):
            raise ValueError("The viewport bounds must be finite seconds.")
        if self.end_s <= self.start_s:
            raise ValueError("The viewport end must be later than its start.")

    @property
    def duration_s(self) -> float:
        """Return the width of the window in seconds."""
        return self.end_s - self.start_s

    @classmethod
    def full(cls, duration_s: float) -> TimeViewport:
        """Return the whole file as a viewport.

        Args:
            duration_s: Length of the audio in seconds.

        Returns:
            A window covering ``0`` to *duration_s*.

        Raises:
            ValueError: If *duration_s* is not positive and finite.
        """
        if not math.isfinite(duration_s) or duration_s <= 0.0:
            raise ValueError("The audio duration must be a positive number of seconds.")
        return cls(0.0, float(duration_s))

    def clamped(self, duration_s: float) -> TimeViewport:
        """Return this window moved inside ``0..duration_s`` without resizing.

        Args:
            duration_s: Length of the audio in seconds.

        Returns:
            A window of the same width (or the whole file when wider) inside
            the audio.

        Raises:
            ValueError: If *duration_s* is not positive and finite.
        """
        if not math.isfinite(duration_s) or duration_s <= 0.0:
            raise ValueError("The audio duration must be a positive number of seconds.")
        minimum = min(duration_s, MIN_VIEW_SPAN_S)
        span = max(minimum, min(self.duration_s, duration_s))
        start = max(0.0, min(self.start_s, duration_s - span))
        return TimeViewport(start, start + span)

    def zoomed(self, factor: float, centre_s: float, duration_s: float) -> TimeViewport:
        """Return a window scaled by *factor* around *centre_s*.

        Args:
            factor: ``< 1`` zooms in and ``> 1`` zooms out.
            centre_s: Time to keep in the middle of the new window.
            duration_s: Length of the audio in seconds.

        Returns:
            The zoomed and clamped window.

        Raises:
            ValueError: If *factor* or *centre_s* is not finite, *factor* is
                not positive, or *duration_s* is not positive and finite.
        """
        if not math.isfinite(factor) or factor <= 0.0:
            raise ValueError("The zoom factor must be a positive finite number.")
        if not math.isfinite(centre_s):
            raise ValueError("The zoom centre must be a finite number of seconds.")
        if not math.isfinite(duration_s) or duration_s <= 0.0:
            raise ValueError("The audio duration must be a positive number of seconds.")
        minimum = min(duration_s, MIN_VIEW_SPAN_S)
        span = max(minimum, min(self.duration_s * factor, duration_s))
        centre = max(0.0, min(centre_s, duration_s))
        start = max(0.0, min(centre - span / 2.0, duration_s - span))
        return TimeViewport(start, start + span)


def envelope(
    samples: npt.NDArray[np.float64],
    start_frame: int,
    end_frame: int,
    buckets: int,
    *,
    sample_rate: int = 1,
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Reduce one channel to a min/max envelope for drawing.

    Args:
        samples: A one-dimensional channel array.
        start_frame: First visible frame, included.
        end_frame: First frame after the view, excluded.
        buckets: Maximum number of envelope columns.
        sample_rate: Sample rate used to turn frame positions into seconds.

    Returns:
        ``(times_s, low, high)`` with one value per non-empty bucket.  The
        times are the bucket centres in seconds from the start of the file.

    Raises:
        ValueError: If the array is not one-dimensional, the view is empty
            or reversed, or *buckets* is not positive.
    """
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim != 1:
        raise ValueError("The envelope needs one channel at a time.")
    if buckets < 1:
        raise ValueError("The envelope needs at least one bucket.")
    if sample_rate <= 0:
        raise ValueError("The sample rate must be positive.")
    total = int(data.shape[0])
    start = max(0, min(int(start_frame), total))
    end = max(0, min(int(end_frame), total))
    if end <= start:
        raise ValueError("The envelope view covers no samples.")
    width = end - start
    count = min(int(buckets), width)
    edges = np.linspace(0, width, count + 1, dtype=int)
    low = np.empty(count, dtype=np.float64)
    high = np.empty(count, dtype=np.float64)
    for index in range(count):
        chunk = data[start + edges[index] : start + edges[index + 1]]
        low[index] = float(np.min(chunk))
        high[index] = float(np.max(chunk))
    centres = start + (edges[:-1] + edges[1:]) / 2.0
    return centres / float(sample_rate), low, high


def selection_from_seconds(
    start_s: float,
    end_s: float | None,
    sample_rate: int,
    total_frames: int,
) -> TimeSelection:
    """Turn a typed time range into a clamped :class:`TimeSelection`.

    Args:
        start_s: Start time in seconds; must be finite and non-negative.
        end_s: End time in seconds, or ``None`` for the end of the audio.
        sample_rate: Sample rate in frames per second.
        total_frames: Number of frames in the audio.

    Returns:
        A valid selection inside the audio.

    Raises:
        SelectionError: If the times are not finite, reversed, or start at or
            past the end of the audio.
    """
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int):
        raise SelectionError("The sample rate must be a whole number.")
    if isinstance(total_frames, bool) or not isinstance(total_frames, int):
        raise SelectionError("The frame count must be a whole number.")
    if sample_rate <= 0 or total_frames <= 0:
        raise SelectionError("The audio must have a positive rate and frame count.")
    if not math.isfinite(start_s) or start_s < 0.0:
        raise SelectionError(
            f"The start must be a non-negative number of seconds, not {start_s!r}."
        )
    if end_s is not None:
        if not math.isfinite(end_s) or end_s < 0.0:
            raise SelectionError(
                f"The end must be a non-negative number of seconds, not {end_s!r}."
            )
        if end_s <= start_s:
            raise SelectionError(
                f"The end ({end_s:g}s) must be later than the start ({start_s:g}s)."
            )
    start_frame = max(0, min(total_frames, int(round(start_s * sample_rate))))
    if end_s is None:
        end_frame = total_frames
    else:
        end_frame = max(0, min(total_frames, int(round(end_s * sample_rate))))
    if start_frame >= total_frames:
        raise SelectionError(
            f"The selection starts at {start_s:g}s, at or past the end of the audio."
        )
    if end_frame <= start_frame:
        raise SelectionError("The selection covers no frames.")
    return TimeSelection(
        start_frame=start_frame,
        end_frame=end_frame,
        total_frames=total_frames,
    )


class WaveformCanvas:
    """The embedded waveform figure, its drag selection and its playhead."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_selection: Callable[[TimeSelection], None] | None = None,
        on_seek: Callable[[float], None] | None = None,
        on_view_change: Callable[[TimeViewport], None] | None = None,
        width: float = 8.5,
        height: float = 5.2,
    ) -> None:
        """Build the canvas into *parent*.

        Args:
            parent: Frame the canvas is packed into.
            on_selection: Called with the range a completed drag describes.
            on_seek: Called with the time of a click that places the playhead.
            on_view_change: Called with the window a scroll wheel asks for.
            width: Figure width in inches.
            height: Figure height in inches.
        """
        self._on_selection = on_selection
        self._on_seek = on_seek
        self._on_view_change = on_view_change
        self._audio: FloatBuffer | None = None
        self._sample_rate = 1
        self._viewport: TimeViewport | None = None
        self._start: tuple[float, float, int, int] | None = None
        self.axes: list[Any] = []

        self.figure = Figure(
            figsize=(width, height),
            dpi=100,
            layout="constrained",
            facecolor=styles.BG_WHITE,
        )
        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        self.widget: tk.Canvas = self.canvas.get_tk_widget()
        self.widget.configure(bg=styles.BG_WHITE)

    @property
    def viewport(self) -> TimeViewport | None:
        """Return the window the canvas last showed."""
        return self._viewport

    def show(
        self,
        audio: FloatBuffer,
        sample_rate: int,
        viewport: TimeViewport,
        *,
        selection: TimeSelection | None = None,
        playhead_s: float = 0.0,
    ) -> None:
        """Draw *audio* in *viewport* with its selection and playhead.

        Args:
            audio: The ``(channels, samples)`` buffer to draw.
            sample_rate: Sample rate in frames per second.
            viewport: Visible time window in seconds.
            selection: Range to shade, or ``None`` for no selection.
            playhead_s: Playhead position in seconds.
        """
        buffer = np.asarray(audio, dtype=np.float64)
        total_frames = int(buffer.shape[1])
        duration_s = total_frames / float(sample_rate)
        window = viewport.clamped(duration_s)
        self._audio = buffer
        self._sample_rate = int(sample_rate)
        self._viewport = window
        self.figure.clear()
        self.axes = []
        channels = int(buffer.shape[0])
        start_frame = int(round(window.start_s * sample_rate))
        end_frame = max(start_frame + 1, int(round(window.end_s * sample_rate)))
        end_frame = min(end_frame, total_frames)
        for index in range(channels):
            shared = self.axes[0] if self.axes else None
            axes = self.figure.add_subplot(channels, 1, index + 1, sharex=shared)
            self.axes.append(axes)
            self._draw_channel(
                axes,
                buffer[index],
                index,
                sample_rate,
                start_frame,
                end_frame,
                window,
                selection,
                playhead_s,
                is_last=index == channels - 1,
            )
        self.canvas.draw_idle()

    def _draw_channel(
        self,
        axes: Any,
        samples: npt.NDArray[np.float64],
        index: int,
        sample_rate: int,
        start_frame: int,
        end_frame: int,
        window: TimeViewport,
        selection: TimeSelection | None,
        playhead_s: float,
        *,
        is_last: bool,
    ) -> None:
        """Draw one channel's envelope and the shared markers."""
        axes.set_facecolor(AXIS_BG)
        axes.tick_params(
            colors=styles.FG_SUB,
            labelcolor=styles.FG_MAIN,
            labelsize=8,
        )
        for spine in axes.spines.values():
            spine.set_color("#666666")
        times, low, high = envelope(
            samples,
            start_frame,
            end_frame,
            buckets=900,
            sample_rate=sample_rate,
        )
        axes.fill_between(times, low, high, color=WAVE_COLOUR, linewidth=0.0)
        axes.axhline(0.0, color="#475569", linewidth=0.6)
        if selection is not None:
            axes.axvspan(
                selection.start_frame / sample_rate,
                selection.end_frame / sample_rate,
                color=SELECTION_COLOUR,
                alpha=0.22,
                linewidth=0.0,
            )
        axes.axvline(playhead_s, color=PLAYHEAD_COLOUR, linewidth=1.0)
        axes.set_xlim(window.start_s, window.end_s)
        peak = max(1.0, float(np.max(np.abs(samples))))
        axes.set_ylim(-peak * 1.05, peak * 1.05)
        axes.set_ylabel(f"Ch {index + 1}", color=styles.FG_MAIN, fontsize=8)
        if is_last:
            axes.set_xlabel("Time (s)", color=styles.FG_MAIN, fontsize=8)
            axes.tick_params(labelbottom=True)

    # ── Mouse gestures ────────────────────────────────────────────────────────

    def _on_press(self, event: Any) -> None:
        """Remember where a drag or click started on the plot."""
        if getattr(event, "button", 1) != 1:
            self._start = None
            return
        if event.xdata is None or self._audio is None:
            self._start = None
            return
        self._start = (
            float(event.xdata),
            float(event.ydata) if event.ydata is not None else 0.0,
            int(event.x),
            int(event.y),
        )

    def _on_release(self, event: Any) -> None:
        """Turn a drag into a selection and a click into a playhead move."""
        start, self._start = self._start, None
        if start is None or event.xdata is None or self._audio is None:
            return
        start_x, start_y, pixel_x, pixel_y = start
        span = math.hypot(float(event.x) - pixel_x, float(event.y) - pixel_y)
        if span < MIN_DRAG_PIXELS:
            duration_s = self._audio.shape[1] / float(self._sample_rate)
            time_s = max(0.0, min(float(event.xdata), duration_s))
            if self._on_seek is not None:
                self._on_seek(time_s)
            return
        left, right = sorted((start_x, float(event.xdata)))
        total = int(self._audio.shape[1])
        start_frame = max(0, min(total, int(round(left * self._sample_rate))))
        end_frame = max(0, min(total, int(round(right * self._sample_rate))))
        if end_frame <= start_frame:
            return
        try:
            selection = TimeSelection.clamp(start_frame, end_frame, total)
        except SelectionError:
            return
        if self._on_selection is not None:
            self._on_selection(selection)

    def _on_scroll(self, event: Any) -> None:
        """Ask the window for the window a scroll wheel describes."""
        if (
            self._audio is None
            or self._on_view_change is None
            or event.xdata is None
            or self._viewport is None
        ):
            return
        factor = 0.8 if getattr(event, "button", None) == "up" else 1.25
        duration_s = self._audio.shape[1] / float(self._sample_rate)
        try:
            zoomed = self._viewport.zoomed(factor, float(event.xdata), duration_s)
        except ValueError:
            return
        self._on_view_change(zoomed)
