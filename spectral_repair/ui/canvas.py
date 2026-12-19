"""canvas.py — the spectrogram view, its selection rectangle and its zoom.

The canvas draws a prepared :class:`~spectral_repair.core.render.RenderedView`
and nothing else: it never analyses, repairs or decimates.  That split is what
lets the expensive step (an analysis and its reduction) run once per view and
the mouse only move a patch, and it is why the canvas has no state of its own
beyond the rectangle the user is dragging.

Selection is one left-button drag.  The matplotlib navigation toolbar is not
used here on purpose: its pan mode would consume the same gesture the selection
needs, and a spectral editor without a working selection is a viewer.

Changed in 3.0.0: new module — the zoomable time/frequency canvas and its
rectangle selection (F-M2 order #5).

Changed in 3.6.0: adds ``draw_regions`` so every region the editor holds is
outlined, with the active region highlighted (WP-2).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from spectral_repair.core.render import MAX_LEVEL, RenderedView, Viewport
from spectral_repair.core.selection import SelectionError, TimeFreqSelection

#: A drag shorter than this many pixels is a click, not a selection.
MIN_DRAG_PIXELS = 4


class SpectrogramCanvas:
    """The embedded figure, its image and the drag that selects a region."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_selection: Callable[[TimeFreqSelection], None] | None = None,
        on_view_change: Callable[[Viewport], None] | None = None,
        width: float = 8.0,
        height: float = 4.0,
    ) -> None:
        """Build the canvas into *parent*.

        Args:
            parent: Frame the canvas is packed into.
            on_selection: Called with the region a completed drag describes.
            on_view_change: Called with the viewport a scroll asks for; the
                window re-renders, because the canvas never analyses anything.
            width: Figure width in inches.
            height: Figure height in inches.
        """
        self._on_selection = on_selection
        self._on_view_change = on_view_change
        self._view: RenderedView | None = None
        self._start: tuple[float, float, int, int] | None = None
        self._markers: list[Rectangle] = []

        self.figure = Figure(figsize=(width, height), dpi=100, layout="constrained")
        self.axes = self.figure.add_subplot(111)
        self.axes.set_facecolor("#101018")
        self.axes.tick_params(colors="#cccccc", labelsize=8)
        for spine in self.axes.spines.values():
            spine.set_color("#666666")
        self.axes.set_xlabel("Time (s)", color="#cccccc", fontsize=8)
        self.axes.set_ylabel("Frequency (Hz)", color="#cccccc", fontsize=8)
        self.image = self.axes.imshow(
            np.zeros((2, 2), dtype=np.uint8),
            origin="lower",
            aspect="auto",
            interpolation="nearest",
            cmap="magma",
            vmin=0,
            vmax=MAX_LEVEL,
        )

        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        self.widget: tk.Widget = self.canvas.get_tk_widget()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def show(self, view: RenderedView) -> None:
        """Draw *view* and clear any selection rectangle.

        Args:
            view: The prepared overview to display.
        """
        self._view = view
        window = view.viewport
        self.image.set_data(view.levels)
        self.image.set_extent(
            (window.start_s, window.end_s, window.low_hz, window.high_hz)
        )
        self.axes.set_xlim(window.start_s, window.end_s)
        self.axes.set_ylim(window.low_hz, window.high_hz)
        self._clear_markers()
        self.canvas.draw_idle()

    def _clear_markers(self) -> None:
        """Remove every region outline from the plot."""
        for marker in self._markers:
            marker.remove()
        self._markers.clear()

    def draw_selection(self, selection: TimeFreqSelection) -> None:
        """Outline *selection* without changing the image.

        Args:
            selection: The region to outline.
        """
        self.draw_regions((selection,), 0)

    def draw_regions(
        self,
        regions: Sequence[TimeFreqSelection],
        active_index: int | None = None,
    ) -> None:
        """Outline every region, highlighting the active one.

        Args:
            regions: The regions to outline, in order.
            active_index: The index drawn in the highlight colour, if any.
        """
        self._clear_markers()
        for index, region in enumerate(regions):
            marker = Rectangle(
                (region.start_s, region.low_hz),
                region.end_s - region.start_s,
                region.high_hz - region.low_hz,
                fill=False,
                edgecolor="#ffd166" if index == active_index else "#8ecae6",
                linewidth=1.2 if index == active_index else 0.8,
            )
            self.axes.add_patch(marker)
            self._markers.append(marker)
        self.canvas.draw_idle()

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_press(self, event: Any) -> None:
        """Remember where a drag started, when it started on the plot."""
        if event.xdata is None or event.ydata is None or self._view is None:
            self._start = None
            return
        self._start = (
            float(event.xdata),
            float(event.ydata),
            int(event.x),
            int(event.y),
        )

    def _on_release(self, event: Any) -> None:
        """Turn a completed drag into a selection and hand it to the callback."""
        start, self._start = self._start, None
        if start is None or event.xdata is None or event.ydata is None:
            return
        start_x, start_y, pixel_x, pixel_y = start
        # A click is not a selection: it is the gesture a user will also make
        # to place the pointer, and a one-pixel box would select one bin.
        span = float(np.hypot(event.x - pixel_x, event.y - pixel_y))
        if span < MIN_DRAG_PIXELS:
            return
        selection = selection_from_points(
            start_x, start_y, float(event.xdata), float(event.ydata)
        )
        self.draw_selection(selection)
        if self._on_selection is not None:
            self._on_selection(selection)

    def _on_scroll(self, event: Any) -> None:
        """Ask the window for the viewport a scroll wheel describes."""
        if (
            self._view is None
            or self._on_view_change is None
            or event.xdata is None
            or event.ydata is None
        ):
            return
        factor = 0.8 if event.button == "up" else 1.25
        window = self._view.viewport
        half_time = (window.end_s - window.start_s) * factor / 2.0
        half_freq = (window.high_hz - window.low_hz) * factor / 2.0
        centre_time = float(event.xdata)
        centre_freq = float(event.ydata)
        self._on_view_change(
            Viewport(
                start_s=centre_time - half_time,
                end_s=centre_time + half_time,
                low_hz=max(centre_freq - half_freq, 0.0),
                high_hz=centre_freq + half_freq,
            )
        )


def selection_from_points(
    start_s: float, low_hz: float, end_s: float, high_hz: float
) -> TimeFreqSelection:
    """Return the region two drag corners describe, in either direction.

    Args:
        start_s: One corner's time.
        low_hz: One corner's frequency.
        end_s: The opposite corner's time.
        high_hz: The opposite corner's frequency.

    Returns:
        A normalised :class:`TimeFreqSelection`.

    Raises:
        SelectionError: If the drag describes no area.
    """
    left, right = sorted((start_s, end_s))
    bottom, top = sorted((low_hz, high_hz))
    if right <= left or top <= bottom:
        raise SelectionError("A selection needs a width and a height.")
    return TimeFreqSelection(
        start_s=left, end_s=right, low_hz=max(bottom, 0.0), high_hz=top
    )


__all__ = [
    "MIN_DRAG_PIXELS",
    "SpectrogramCanvas",
    "selection_from_points",
]
