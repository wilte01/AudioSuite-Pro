"""Tests for the waveform canvas, its viewport, envelope and gestures.

Changed in 3.6.0: new tests for the Waveform Editor waveform canvas (WP-1).
"""

from __future__ import annotations

import tkinter
from collections.abc import Generator
from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.colors import to_hex

from audio_suite_shared import styles
from audio_suite_shared.trace_selection import SelectionError, TimeSelection
from tests.tk_cleanup import destroy_tk_tree
from waveform_editor.ui.canvas import (
    MIN_DRAG_PIXELS,
    MIN_VIEW_SPAN_S,
    TimeViewport,
    WaveformCanvas,
    envelope,
    selection_from_seconds,
)


@pytest.fixture()
def canvas_parent(root: tkinter.Tk) -> Generator[tkinter.Frame, None, None]:
    top = tkinter.Toplevel(root)
    top.withdraw()
    frame = tkinter.Frame(top)
    frame.pack()
    try:
        yield frame
    finally:
        destroy_tk_tree(top)


class TestTimeViewport:
    def test_full_covers_the_file(self) -> None:
        viewport = TimeViewport.full(2.5)
        assert (viewport.start_s, viewport.end_s) == (0.0, 2.5)
        assert viewport.duration_s == 2.5

    def test_invalid_windows_are_refused(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            TimeViewport(float("nan"), 1.0)
        with pytest.raises(ValueError, match="finite"):
            TimeViewport(0.0, float("inf"))
        with pytest.raises(ValueError, match="later"):
            TimeViewport(1.0, 1.0)
        with pytest.raises(ValueError, match="later"):
            TimeViewport(2.0, 1.0)

    def test_full_refuses_bad_duration(self) -> None:
        for value in (0.0, -1.0, float("nan"), float("inf")):
            with pytest.raises(ValueError, match="positive"):
                TimeViewport.full(value)

    def test_clamped_keeps_width_inside_the_file(self) -> None:
        viewport = TimeViewport(0.8, 1.2)
        assert viewport.clamped(2.0) == TimeViewport(0.8, 1.2)
        clamped = viewport.clamped(1.0)
        assert (clamped.start_s, clamped.end_s) == pytest.approx((0.6, 1.0))
        wide = TimeViewport(0.0, 4.0)
        assert wide.clamped(2.0) == TimeViewport(0.0, 2.0)

    def test_clamped_refuses_bad_duration(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            TimeViewport(0.0, 1.0).clamped(0.0)

    def test_zoomed_keeps_the_centre(self) -> None:
        viewport = TimeViewport(0.0, 4.0)
        zoomed = viewport.zoomed(0.5, 2.0, 4.0)
        assert zoomed == TimeViewport(1.0, 3.0)
        out = zoomed.zoomed(2.0, 2.0, 4.0)
        assert out == TimeViewport(0.0, 4.0)

    def test_zoom_stops_at_the_minimum_span(self) -> None:
        viewport = TimeViewport(0.0, 4.0).zoomed(0.001, 2.0, 4.0)
        assert viewport.duration_s == pytest.approx(MIN_VIEW_SPAN_S)
        zero_duration = TimeViewport(0.0, 4.0).zoomed(0.5, 2.0, 0.001)
        assert zero_duration == TimeViewport(0.0, 0.001)

    def test_zoomed_clamps_near_the_edges(self) -> None:
        viewport = TimeViewport(0.0, 4.0)
        assert viewport.zoomed(0.5, 0.0, 4.0) == TimeViewport(0.0, 2.0)
        assert viewport.zoomed(0.5, 10.0, 4.0) == TimeViewport(2.0, 4.0)

    def test_zoomed_refuses_bad_inputs(self) -> None:
        viewport = TimeViewport(0.0, 4.0)
        with pytest.raises(ValueError, match="positive finite"):
            viewport.zoomed(0.0, 2.0, 4.0)
        with pytest.raises(ValueError, match="positive finite"):
            viewport.zoomed(float("nan"), 2.0, 4.0)
        with pytest.raises(ValueError, match="centre"):
            viewport.zoomed(0.5, float("inf"), 4.0)
        with pytest.raises(ValueError, match="positive"):
            viewport.zoomed(0.5, 2.0, -1.0)


class TestEnvelope:
    def test_reduces_each_bucket_to_min_and_max(self) -> None:
        samples = np.array([0.0, 1.0, -0.5, 0.25, 0.75, -1.0, 0.5, 0.5])
        times, low, high = envelope(samples, 0, 8, 4, sample_rate=4)
        assert times.tolist() == pytest.approx([0.25, 0.75, 1.25, 1.75])
        assert low.tolist() == pytest.approx([0.0, -0.5, -1.0, 0.5])
        assert high.tolist() == pytest.approx([1.0, 0.25, 0.75, 0.5])

    def test_caps_buckets_at_the_visible_sample_count(self) -> None:
        samples = np.arange(-4, 5, dtype=np.float64)
        times, _low, high = envelope(samples, 3, 7, 100, sample_rate=1)
        assert len(times) == 4
        assert high.tolist() == pytest.approx([-1.0, 0.0, 1.0, 2.0])
        assert times.tolist() == pytest.approx([3.5, 4.5, 5.5, 6.5])

    def test_rejects_bad_inputs(self) -> None:
        with pytest.raises(ValueError, match="one channel"):
            envelope(np.ones((2, 4)), 0, 4, 2)
        with pytest.raises(ValueError, match="at least one"):
            envelope(np.ones(4), 0, 4, 0)
        with pytest.raises(ValueError, match="sample rate"):
            envelope(np.ones(4), 0, 4, 2, sample_rate=0)
        with pytest.raises(ValueError, match="no samples"):
            envelope(np.ones(4), 2, 2, 2)
        with pytest.raises(ValueError, match="no samples"):
            envelope(np.ones(4), 99, 100, 2)


class TestSelectionFromSeconds:
    def test_rounds_seconds_to_frames(self) -> None:
        selection = selection_from_seconds(0.1, 0.2, 8000, 8000)
        assert (selection.start_frame, selection.end_frame) == (800, 1600)

    def test_blank_end_uses_the_audio_end(self) -> None:
        selection = selection_from_seconds(0.25, None, 8000, 8000)
        assert (selection.start_frame, selection.end_frame) == (2000, 8000)

    def test_end_clamps_to_the_audio_end(self) -> None:
        selection = selection_from_seconds(0.5, 9.0, 8000, 8000)
        assert selection.end_frame == 8000

    def test_reversed_or_negative_range_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="later"):
            selection_from_seconds(0.5, 0.2, 8000, 8000)
        with pytest.raises(SelectionError, match="later"):
            selection_from_seconds(0.5, 0.5, 8000, 8000)
        with pytest.raises(SelectionError, match="non-negative"):
            selection_from_seconds(-0.1, 0.2, 8000, 8000)
        with pytest.raises(SelectionError, match="non-negative"):
            selection_from_seconds(0.1, -0.2, 8000, 8000)

    def test_non_finite_range_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="non-negative"):
            selection_from_seconds(float("nan"), 0.2, 8000, 8000)
        with pytest.raises(SelectionError, match="non-negative"):
            selection_from_seconds(0.1, float("inf"), 8000, 8000)

    def test_start_at_or_past_end_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="at or past the end"):
            selection_from_seconds(1.0, None, 8000, 8000)
        with pytest.raises(SelectionError, match="at or past the end"):
            selection_from_seconds(2.0, 3.0, 8000, 8000)

    def test_bad_rate_or_frame_count_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="positive rate"):
            selection_from_seconds(0.1, 0.2, 0, 8000)
        with pytest.raises(SelectionError, match="sample rate"):
            selection_from_seconds(0.1, 0.2, True, 8000)  # type: ignore[arg-type]
        with pytest.raises(SelectionError, match="positive rate"):
            selection_from_seconds(0.1, 0.2, 8000, 0)
        with pytest.raises(SelectionError, match="frame count"):
            selection_from_seconds(0.1, 0.2, 8000, True)  # type: ignore[arg-type]


class TestWaveformCanvas:
    def test_show_draws_one_axes_per_channel(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        canvas = WaveformCanvas(canvas_parent)
        audio = np.zeros((2, 800), dtype=np.float64)
        audio[0, 100:200] = 0.5
        audio[1, 100:200] = -0.5
        viewport = TimeViewport.full(0.1)
        selection = TimeSelection.clamp(160, 480, 800)

        canvas.show(
            audio,
            8000,
            viewport,
            selection=selection,
            playhead_s=0.05,
        )

        assert len(canvas.axes) == 2
        assert canvas.viewport == viewport
        assert canvas.axes[0].get_xlim() == pytest.approx((0.0, 0.1))
        assert canvas.axes[0].get_ylabel() == "Ch 1"
        assert canvas.axes[1].get_ylabel() == "Ch 2"
        assert canvas.axes[1].get_xlabel() == "Time (s)"
        assert canvas.axes[0].lines, "the playhead line is missing"

    def test_surface_and_axis_text_follow_the_theme(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        previous_mode = styles.THEME_MODE
        previous_palette = styles.get_active_palette_name()
        try:
            styles.set_active_palette("Purple")
            styles.set_theme_mode("Dark")
            canvas = WaveformCanvas(canvas_parent)
            audio = np.zeros((1, 80), dtype=np.float64)
            canvas.show(audio, 800, TimeViewport.full(0.1))

            assert to_hex(canvas.figure.get_facecolor()) == styles.BG_WHITE
            assert str(canvas.widget.cget("bg")) == styles.BG_WHITE
            assert canvas.axes[0].yaxis.label.get_color() == styles.FG_MAIN
            assert canvas.axes[0].xaxis.label.get_color() == styles.FG_MAIN
            assert all(
                label.get_color() == styles.FG_MAIN
                for label in canvas.axes[0].get_xticklabels()
            )
        finally:
            styles.set_active_palette(previous_palette)
            styles.set_theme_mode(previous_mode)

    def test_show_clamps_the_viewport_and_zooms_to_the_slice(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        canvas = WaveformCanvas(canvas_parent)
        audio = np.sin(np.linspace(0.0, 8.0, 800)).reshape(1, 800) * 0.4

        canvas.show(audio, 8000, TimeViewport(0.05, 0.08))

        assert canvas.viewport == TimeViewport(0.05, 0.08)
        assert canvas.axes[0].get_xlim() == pytest.approx((0.05, 0.08))
        assert canvas.viewport is not None

    def test_show_without_selection_adds_no_shade(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        canvas = WaveformCanvas(canvas_parent)
        audio = np.zeros((1, 80), dtype=np.float64)
        window = TimeViewport.full(0.1)
        canvas.show(audio, 800, window)
        assert len(canvas.axes[0].collections) == 1
        assert not canvas.axes[0].patches

        canvas.show(
            audio,
            800,
            window,
            selection=TimeSelection.clamp(10, 40, 80),
        )
        assert len(canvas.axes[0].patches) == 1

    def test_drag_reports_a_selection(self, canvas_parent: tkinter.Frame) -> None:
        selected: list[TimeSelection] = []
        canvas = WaveformCanvas(canvas_parent, on_selection=selected.append)
        audio = np.zeros((1, 8000), dtype=np.float64)
        canvas.show(audio, 8000, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=1, xdata=0.1, ydata=0.0, x=100, y=50))
        canvas._on_release(
            SimpleNamespace(
                button=1,
                xdata=0.3,
                ydata=0.0,
                x=100 + MIN_DRAG_PIXELS + 10,
                y=50,
            )
        )
        assert len(selected) == 1
        assert (selected[0].start_frame, selected[0].end_frame) == (800, 2400)

    def test_drag_backwards_sorts_the_range(self, canvas_parent: tkinter.Frame) -> None:
        selected: list[TimeSelection] = []
        canvas = WaveformCanvas(canvas_parent, on_selection=selected.append)
        audio = np.zeros((1, 8000), dtype=np.float64)
        canvas.show(audio, 8000, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=1, xdata=0.5, ydata=0.0, x=200, y=50))
        canvas._on_release(
            SimpleNamespace(button=1, xdata=0.25, ydata=0.0, x=100, y=50)
        )
        assert len(selected) == 1
        assert (selected[0].start_frame, selected[0].end_frame) == (2000, 4000)

    def test_click_moves_the_playhead(self, canvas_parent: tkinter.Frame) -> None:
        seeked: list[float] = []
        canvas = WaveformCanvas(canvas_parent, on_seek=seeked.append)
        audio = np.zeros((1, 8000), dtype=np.float64)
        canvas.show(audio, 8000, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=1, xdata=0.42, ydata=0.0, x=100, y=50))
        canvas._on_release(
            SimpleNamespace(button=1, xdata=0.42, ydata=0.0, x=101, y=50)
        )
        assert seeked == pytest.approx([0.42])

    def test_click_clamps_past_the_audio_end(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        seeked: list[float] = []
        canvas = WaveformCanvas(canvas_parent, on_seek=seeked.append)
        audio = np.zeros((1, 800), dtype=np.float64)
        canvas.show(audio, 800, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=1, xdata=2.0, ydata=0.0, x=100, y=50))
        canvas._on_release(SimpleNamespace(button=1, xdata=2.0, ydata=0.0, x=100, y=50))
        assert seeked == [1.0]

    def test_other_mouse_buttons_are_ignored(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        selected: list[TimeSelection] = []
        seeked: list[float] = []
        canvas = WaveformCanvas(
            canvas_parent, on_selection=selected.append, on_seek=seeked.append
        )
        audio = np.zeros((1, 8000), dtype=np.float64)
        canvas.show(audio, 8000, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=3, xdata=0.2, ydata=0.0, x=100, y=50))
        canvas._on_release(SimpleNamespace(button=3, xdata=0.2, ydata=0.0, x=100, y=50))
        assert selected == []
        assert seeked == []

    def test_press_before_show_is_ignored(self, canvas_parent: tkinter.Frame) -> None:
        canvas = WaveformCanvas(canvas_parent)
        canvas._on_press(SimpleNamespace(button=1, xdata=0.2, ydata=0.0, x=1, y=1))
        canvas._on_release(SimpleNamespace(button=1, xdata=0.3, ydata=0.0, x=100, y=1))

    def test_zero_width_drag_is_ignored(self, canvas_parent: tkinter.Frame) -> None:
        selected: list[TimeSelection] = []
        canvas = WaveformCanvas(canvas_parent, on_selection=selected.append)
        audio = np.zeros((1, 800), dtype=np.float64)
        canvas.show(audio, 800, TimeViewport.full(1.0))
        canvas._on_press(SimpleNamespace(button=1, xdata=0.2, ydata=0.0, x=100, y=50))
        canvas._on_release(SimpleNamespace(button=1, xdata=0.2, ydata=0.0, x=110, y=50))
        assert selected == []

    def test_scroll_wheel_asks_for_a_zoom(self, canvas_parent: tkinter.Frame) -> None:
        views: list[TimeViewport] = []
        canvas = WaveformCanvas(canvas_parent, on_view_change=views.append)
        audio = np.zeros((1, 8000), dtype=np.float64)
        canvas.show(audio, 8000, TimeViewport.full(1.0))

        canvas._on_scroll(SimpleNamespace(button="up", xdata=0.25))
        canvas._on_scroll(SimpleNamespace(button="down", xdata=0.25))

        assert len(views) == 2
        assert views[0].duration_s == pytest.approx(0.8)
        assert views[1].duration_s == pytest.approx(1.0)

    def test_scroll_before_show_or_without_xdata_is_ignored(
        self, canvas_parent: tkinter.Frame
    ) -> None:
        views: list[TimeViewport] = []
        canvas = WaveformCanvas(canvas_parent, on_view_change=views.append)
        canvas._on_scroll(SimpleNamespace(button="up", xdata=0.25))
        audio = np.zeros((1, 800), dtype=np.float64)
        canvas.show(audio, 800, TimeViewport.full(1.0))
        canvas._on_scroll(SimpleNamespace(button="up", xdata=None))
        assert views == []
