"""Locks for ``core/render.py``: a column per viewport bucket, no full-res draw.

The plan's acceptance rules for the overview are two claims about arithmetic and
one about time (F-M2 §3.2):

* the drawn peak envelope equals the decoded magnitudes' min/max per pixel
  bucket within one display level, so a narrow click that survives decimation is
  still visible;
* a ten-minute file's overview renders in a bounded time, which is only true if
  the renderer never asks for one pixel per frame.

The timing lock builds a spectrogram with a ten-minute grid rather than decoding
ten minutes of audio: the stage under test is the renderer, and an analysis of
that length would measure the STFT instead.

Changed in 3.0.0: new locks for the viewport renderer (F-M2 order #5).
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from spectral_repair.core.render import (
    DEFAULT_FLOOR_DB,
    MAX_LEVEL,
    RenderedView,
    Viewport,
    render_viewport,
)
from spectral_repair.core.stft import Spectrogram, analyse, magnitude

SAMPLE_RATE = 44_100
N_FFT = 2048
HOP = 512


def _tone(frequency: float, *, seconds: float = 1.0, amplitude: float = 0.5):
    """Return a windowed tone of *seconds* at 44.1 kHz."""
    t = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return amplitude * np.sin(2.0 * np.pi * frequency * t)


def _flat_spectrogram(frames: int) -> Spectrogram:
    """Return a ten-minute spectrogram on a small, self-consistent grid.

    The 128-sample window has 65 bins, so the array is a few megabytes instead
    of the gigabyte a 2048-sample window's 51,700 frames would need - and the
    grid properties still describe the array they were built with.
    """
    n_fft = 128
    hop = 64
    rng = np.random.default_rng(20261201)
    data = (
        rng.random((n_fft // 2 + 1, frames))
        * np.exp(1j * rng.random((n_fft // 2 + 1, frames)))
    ).astype(np.complex128)
    return Spectrogram(
        data=data,
        sample_rate=SAMPLE_RATE,
        n_fft=n_fft,
        hop_length=hop,
        window="hann",
        pad=n_fft // 2,
        length=int(SAMPLE_RATE * 600),
    )


def _level(db: np.ndarray, peak_db: float, range_db: float) -> np.ndarray:
    """Quantise dB to display levels the way the renderer documents.

    *range_db* is the colour range below the peak, so the bottom of the scale
    is ``peak_db - range_db``; a level's span is ``range_db`` itself.
    """
    bottom = peak_db - range_db
    scaled = (db - bottom) / max(range_db, 1e-9) * MAX_LEVEL
    return np.clip(np.round(scaled), 0, MAX_LEVEL).astype(np.uint8)


class TestViewport:
    def test_a_full_viewport_covers_the_whole_grid(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        full = Viewport.full(spec)

        assert full.start_s == pytest.approx(float(spec.times[0]))
        assert full.end_s == pytest.approx(float(spec.times[-1]))
        assert full.low_hz == 0.0
        assert full.high_hz == pytest.approx(float(spec.frequencies[-1]))

    def test_a_viewport_outside_the_grid_is_clamped_to_it(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        clamped = Viewport(-5.0, 99.0, -100.0, 1e9).clamped(spec)

        assert clamped.start_s >= float(spec.times[0])
        assert clamped.end_s <= float(spec.times[-1])
        assert clamped.low_hz >= 0.0
        assert clamped.high_hz <= float(spec.frequencies[-1])
        assert clamped.end_s > clamped.start_s


class TestRenderedView:
    def test_one_pixel_column_per_requested_column(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        view = render_viewport(spec, Viewport.full(spec), width=64, height=32)

        assert isinstance(view, RenderedView)
        assert view.levels.shape == (32, 64)
        assert view.levels.dtype == np.uint8
        assert view.column_high_levels.shape == (64,)
        assert view.frequencies.size == 32
        assert np.all(np.diff(view.frequencies) > 0.0)

    def test_one_column_per_frame_draws_the_decoded_envelope(self) -> None:
        signal = _tone(1000.0, amplitude=0.5) + _tone(3000.0, amplitude=0.2)
        spec = analyse(signal, SAMPLE_RATE)
        # One column per frame is the undiminished case: the envelope must be
        # the decoded signal's own per-frame maximum, within one display level.
        view = render_viewport(spec, Viewport.full(spec), width=spec.frames, height=24)

        # The expected envelope is built from the decoded signal's magnitudes,
        # not from the renderer's intermediate arrays.
        db = 20.0 * np.log10(np.maximum(magnitude(spec), 1e-12))
        peak_db = float(db.max())
        expected = _level(db.max(axis=0), peak_db, DEFAULT_FLOOR_DB)

        assert np.max(np.abs(view.column_high_levels.astype(int) - expected)) <= 1
        assert view.peak_db == pytest.approx(peak_db)

    def test_decimation_keeps_the_quietest_and_loudest_cells(self) -> None:
        signal = _tone(1000.0, amplitude=0.5)
        spec = analyse(signal, SAMPLE_RATE)
        view = render_viewport(spec, Viewport.full(spec), width=16, height=24)

        db = 20.0 * np.log10(np.maximum(magnitude(spec), 1e-12))
        peak_db = float(db.max())
        highest = int(_level(np.array([db.max()]), peak_db, DEFAULT_FLOOR_DB)[0])
        lowest = int(_level(np.array([db.min()]), peak_db, DEFAULT_FLOOR_DB)[0])

        assert int(view.column_high_levels.max()) == highest
        assert int(view.column_low_levels.min()) == lowest

    def test_a_narrow_click_survives_the_decimation(self) -> None:
        spec = analyse(_tone(1000.0, amplitude=0.1), SAMPLE_RATE)
        clicky = spec.data.copy()
        clicky[40:44, 12] = 50.0
        from dataclasses import replace

        view = render_viewport(
            replace(spec, data=clicky), Viewport.full(spec), width=16, height=32
        )

        assert int(view.column_high_levels.max()) == MAX_LEVEL

    def test_a_ten_minute_overview_renders_inside_its_budget(self) -> None:
        spec = _flat_spectrogram(frames=51_680)

        started = time.monotonic()
        view = render_viewport(spec, Viewport.full(spec), width=1200, height=400)
        elapsed = time.monotonic() - started

        # Rows never outnumber the bins in the window: a 128-sample analysis
        # has 65 of them, and inventing 400 would draw rows no cell occupies.
        assert view.levels.shape == (65, 1200)
        assert elapsed < 5.0, f"a ten-minute overview took {elapsed:.1f}s"

    def test_the_rows_span_the_requested_band(self) -> None:
        spec = analyse(_tone(1000.0), SAMPLE_RATE)
        viewport = Viewport(0.0, 1.0, 500.0, 4000.0)
        view = render_viewport(spec, viewport, width=20, height=10)

        assert view.frequencies[0] >= 500.0
        assert view.frequencies[-1] <= 4000.0
