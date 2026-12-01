"""Locks for ``ui/canvas.py``: a drag selects, a click does not, a scroll zooms.

The canvas is the part of the editor a user drives with the mouse, and its three
gestures are the three rules the plan asks for: zoom/pan, a rectangular
selection, and a redraw that costs no analysis (F-M2 §3.1).  Each lock drives the
matplotlib event handlers directly, so the gesture is the one a mouse produces
without a robot clicking the screen.

Changed in 3.0.0: new locks for the canvas selection and zoom (F-M2 order #5).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from spectral_repair.core.render import Viewport, render_viewport
from spectral_repair.core.selection import TimeFreqSelection
from spectral_repair.core.stft import analyse
from spectral_repair.ui.canvas import SpectrogramCanvas, selection_from_points

SAMPLE_RATE = 44_100


def _view():
    """Return an overview of a short tone."""
    t = np.arange(SAMPLE_RATE // 2) / SAMPLE_RATE
    spec = analyse(0.4 * np.sin(2.0 * np.pi * 1000.0 * t), SAMPLE_RATE)
    return render_viewport(spec, Viewport.full(spec), width=64, height=32)


class TestDrag:
    def test_a_drag_selects_the_region_it_encloses(self, parent) -> None:
        seen: list[TimeFreqSelection] = []
        canvas = SpectrogramCanvas(parent, on_selection=seen.append)
        canvas.show(_view())

        canvas._on_press(SimpleNamespace(xdata=0.10, ydata=500.0, x=10, y=10))
        canvas._on_release(SimpleNamespace(xdata=0.30, ydata=900.0, x=90, y=60))

        assert len(seen) == 1
        assert seen[0].start_s == pytest.approx(0.10)
        assert seen[0].end_s == pytest.approx(0.30)
        assert (seen[0].low_hz, seen[0].high_hz) == pytest.approx((500.0, 900.0))

    def test_a_click_is_not_a_selection(self, parent) -> None:
        seen: list[TimeFreqSelection] = []
        canvas = SpectrogramCanvas(parent, on_selection=seen.append)
        canvas.show(_view())

        canvas._on_press(SimpleNamespace(xdata=0.10, ydata=500.0, x=10, y=10))
        canvas._on_release(SimpleNamespace(xdata=0.10, ydata=500.0, x=11, y=11))

        assert seen == []

    def test_a_drag_outside_the_plot_selects_nothing(self, parent) -> None:
        seen: list[TimeFreqSelection] = []
        canvas = SpectrogramCanvas(parent, on_selection=seen.append)
        canvas.show(_view())

        canvas._on_press(SimpleNamespace(xdata=None, ydata=None, x=0, y=0))
        canvas._on_release(SimpleNamespace(xdata=0.2, ydata=500.0, x=40, y=40))

        assert seen == []

    def test_a_backwards_drag_is_normalised(self) -> None:
        selection = selection_from_points(0.4, 900.0, 0.2, 500.0)

        assert selection.start_s == pytest.approx(0.2)
        assert selection.end_s == pytest.approx(0.4)
        assert (selection.low_hz, selection.high_hz) == pytest.approx((500.0, 900.0))


class TestZoom:
    def test_a_scroll_asks_for_a_smaller_viewport(self, parent) -> None:
        asked: list[Viewport] = []
        canvas = SpectrogramCanvas(parent, on_view_change=asked.append)
        canvas.show(_view())
        current = _view().viewport

        canvas._on_scroll(SimpleNamespace(button="up", xdata=0.2, ydata=1000.0))

        assert asked
        assert asked[0].end_s - asked[0].start_s < current.end_s - current.start_s
        assert asked[0].start_s < 0.2 < asked[0].end_s

    def test_a_scroll_out_widens_the_viewport(self, parent) -> None:
        asked: list[Viewport] = []
        canvas = SpectrogramCanvas(parent, on_view_change=asked.append)
        canvas.show(_view())
        current = _view().viewport

        canvas._on_scroll(SimpleNamespace(button="down", xdata=0.2, ydata=1000.0))

        assert asked
        assert asked[0].end_s - asked[0].start_s > current.end_s - current.start_s
        assert asked[0].low_hz >= 0.0
