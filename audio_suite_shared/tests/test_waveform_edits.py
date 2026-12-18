"""Locks for ``audio_suite_shared/waveform_edits.py``.

Each edit is measured on synthetic audio, not by reading the report it
returned: crop, delete, copy and paste compare samples, fades check the exact
endpoints and the envelope midpoints, gain and peak normalise measure the
resulting RMS and peak, and every operation is checked to leave its input
untouched.  The history tests compare the raw bytes of every undo and redo
state and prove the fifty-step bound.

Changed in 3.6.0: new tests for the shared waveform edit engine (WP-1).
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from audio_suite_shared.trace_selection import TimeSelection
from audio_suite_shared.waveform_edits import (
    MAX_HISTORY,
    EditError,
    EditHistory,
    EditReport,
    copy_selection,
    crop,
    delete,
    fade_in,
    fade_out,
    gain,
    normalise,
    paste,
)

SAMPLE_RATE = 48_000


def _ramp(frames: int = 100, channels: int = 2) -> np.ndarray:
    """Return a ramp whose samples are distinct per channel and per frame."""
    base = np.arange(frames, dtype=np.float64) / frames
    rows = [base + 0.01 * channel for channel in range(channels)]
    return np.stack(rows, axis=0)


def _sine(
    frames: int = 4800,
    channels: int = 2,
    amplitude: float = 0.25,
    frequency: float = 100.0,
) -> np.ndarray:
    """Return a whole number of sine cycles (10 cycles at 48 kHz / 0.1 s)."""
    times = np.arange(frames, dtype=np.float64) / SAMPLE_RATE
    wave = amplitude * np.sin(2.0 * np.pi * frequency * times)
    signs = np.ones(channels, dtype=np.float64)
    signs[1::2] = -1.0
    return signs[:, np.newaxis] * wave[np.newaxis, :]


def _constant(frames: int, value: float = 0.8, channels: int = 1) -> np.ndarray:
    """Return a constant-level buffer."""
    return np.full((channels, frames), value, dtype=np.float64)


def _selection(start: int, end: int, total: int) -> TimeSelection:
    """Return a frame selection for a buffer of *total* frames."""
    return TimeSelection(start, end, total)


def _peak_db(audio: np.ndarray) -> float:
    """Measure a buffer's peak level independently of the engine."""
    peak = float(np.max(np.abs(audio)))
    return 20.0 * math.log10(peak) if peak > 0.0 else float("-inf")


def _rms_db(audio: np.ndarray) -> float:
    """Measure a buffer's RMS level independently of the engine."""
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    return 20.0 * math.log10(rms) if rms > 0.0 else float("-inf")


class TestCrop:
    """Crop keeps exactly the selected samples and measures the result."""

    def test_crop_keeps_exactly_the_selected_samples(self) -> None:
        audio = _ramp(100, 2)
        before = audio.copy()
        result = crop(audio, _selection(10, 30, 100), sample_rate=SAMPLE_RATE)

        assert result.audio.shape == (2, 20)
        assert np.array_equal(result.audio, audio[:, 10:30])
        assert np.array_equal(audio, before)
        assert result.audio is not audio
        report = result.report
        assert isinstance(report, EditReport)
        assert report.sample_count == 20
        assert report.channels == 2
        assert report.duration_s == pytest.approx(20 / SAMPLE_RATE)
        assert report.peak_dbfs == pytest.approx(_peak_db(result.audio))
        assert report.rms_dbfs == pytest.approx(_rms_db(result.audio))


class TestDelete:
    """Delete removes the selection and closes the gap without a copy gap."""

    def test_delete_removes_the_selection_and_closes_the_gap(self) -> None:
        audio = _ramp(100, 2)
        before = audio.copy()
        result = delete(audio, _selection(20, 40, 100), sample_rate=SAMPLE_RATE)

        assert result.audio.shape == (2, 80)
        assert np.array_equal(result.audio[:, :20], audio[:, :20])
        assert np.array_equal(result.audio[:, 20:], audio[:, 40:])
        assert np.array_equal(audio, before)
        assert result.report.sample_count == 80

    def test_deleting_all_the_audio_is_refused(self) -> None:
        audio = _ramp(100, 2)
        before = audio.copy()
        with pytest.raises(EditError, match="remove all the audio"):
            delete(audio, _selection(0, 100, 100), sample_rate=SAMPLE_RATE)
        assert np.array_equal(audio, before)

    def test_a_selection_from_another_buffer_length_is_refused(self) -> None:
        with pytest.raises(EditError, match="made for 200 frames.*audio has 100"):
            delete(_ramp(100, 1), _selection(0, 100, 200), sample_rate=SAMPLE_RATE)


class TestCopyAndPaste:
    """Copy takes an independent clipboard; paste inserts it at a frame."""

    def test_copy_returns_an_independent_copy_of_the_selection(self) -> None:
        audio = _ramp(100, 2)
        result = copy_selection(audio, _selection(10, 20, 100), sample_rate=SAMPLE_RATE)
        clip = result.audio

        assert np.array_equal(clip, audio[:, 10:20])
        assert result.report.sample_count == 10
        assert result.report.duration_s == pytest.approx(10 / SAMPLE_RATE)
        assert result.report.peak_dbfs == pytest.approx(_peak_db(clip))
        assert result.report.rms_dbfs == pytest.approx(_rms_db(clip))
        clip[0, 0] = 99.0
        assert audio[0, 10] != 99.0
        with pytest.raises(EditError, match="sample rate"):
            copy_selection(audio, _selection(10, 20, 100), sample_rate=0)

    def test_paste_inserts_the_clipboard_at_the_given_frame(self) -> None:
        audio = _ramp(100, 2)
        before = audio.copy()
        clip = audio[:, 10:20].copy()
        result = paste(audio, clip, 40, sample_rate=SAMPLE_RATE)

        expected = np.concatenate((audio[:, :40], clip, audio[:, 40:]), axis=1)
        assert np.array_equal(result.audio, expected)
        assert result.audio.shape == (2, 110)
        assert result.report.sample_count == 110
        assert np.array_equal(audio, before)

    def test_paste_at_the_start_and_at_the_end(self) -> None:
        audio = _ramp(20, 1)
        clip = audio[:, 5:8].copy()
        at_start = paste(audio, clip, 0, sample_rate=SAMPLE_RATE)
        at_end = paste(audio, clip, 20, sample_rate=SAMPLE_RATE)
        assert np.array_equal(at_start.audio, np.concatenate((clip, audio), axis=1))
        assert np.array_equal(at_end.audio, np.concatenate((audio, clip), axis=1))

    def test_delete_then_paste_restores_the_original_samples(self) -> None:
        audio = _ramp(100, 2)
        selection = _selection(20, 55, 100)
        clip = copy_selection(audio, selection, sample_rate=SAMPLE_RATE).audio
        deleted = delete(audio, selection, sample_rate=SAMPLE_RATE)
        restored = paste(
            deleted.audio, clip, selection.start_frame, sample_rate=SAMPLE_RATE
        )
        assert np.array_equal(restored.audio, audio)

    def test_paste_refuses_a_channel_mismatch_or_bad_position(self) -> None:
        audio = _ramp(100, 2)
        mono_clip = _ramp(10, 1)
        with pytest.raises(EditError, match="clipboard has 1 channel.*audio has 2"):
            paste(audio, mono_clip, 10, sample_rate=SAMPLE_RATE)
        stereo_clip = _ramp(10, 2)
        with pytest.raises(EditError, match="between frame 0 and frame 100"):
            paste(audio, stereo_clip, -1, sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="between frame 0 and frame 100"):
            paste(audio, stereo_clip, 101, sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="whole number of frames"):
            paste(
                audio,
                stereo_clip,
                1.5,  # type: ignore[arg-type]
                sample_rate=SAMPLE_RATE,
            )


class TestFades:
    """Fades hit exact endpoints and leave everything outside untouched."""

    def test_linear_fade_in_starts_at_zero_and_keeps_the_end(self) -> None:
        audio = _constant(100, 0.8, channels=2)
        before = audio.copy()
        result = fade_in(
            audio, _selection(20, 60, 100), "linear", sample_rate=SAMPLE_RATE
        )

        assert result.audio[0, 20] == 0.0
        assert result.audio[1, 20] == 0.0
        assert result.audio[0, 59] == 0.8
        assert np.array_equal(result.audio[:, :20], audio[:, :20])
        assert np.array_equal(result.audio[:, 60:], audio[:, 60:])
        assert np.all(np.diff(result.audio[0, 20:60]) >= 0.0)
        assert np.array_equal(audio, before)

    def test_equal_power_endpoints_are_exact_factors_zero_and_one(self) -> None:
        audio = _constant(10, 0.8)
        start, end = 2, 8
        selection = _selection(start, end, 10)
        rising = fade_in(audio, selection, "equal_power", sample_rate=SAMPLE_RATE)
        falling = fade_out(audio, selection, "equal_power", sample_rate=SAMPLE_RATE)

        assert rising.audio[0, start] == 0.0
        assert rising.audio[0, end - 1] == 0.8
        assert falling.audio[0, start] == 0.8
        assert falling.audio[0, end - 1] == 0.0

    def test_linear_fade_out_starts_at_full_level_and_ends_at_zero(self) -> None:
        audio = _constant(100, 0.5, channels=2)
        result = fade_out(audio, _selection(10, 50, 100), sample_rate=SAMPLE_RATE)

        assert result.audio[0, 10] == 0.5
        assert result.audio[1, 10] == 0.5
        assert result.audio[0, 49] == 0.0
        assert result.audio[1, 49] == 0.0
        assert np.all(np.diff(result.audio[0, 10:50]) <= 0.0)
        assert np.array_equal(result.audio[:, :10], audio[:, :10])
        assert np.array_equal(result.audio[:, 50:], audio[:, 50:])

    def test_linear_midpoint_is_half_and_equal_power_is_minus_three_db(self) -> None:
        audio = _constant(41, 1.0)
        selection = _selection(0, 41, 41)
        linear = fade_in(audio, selection, "linear", sample_rate=SAMPLE_RATE)
        equal_power = fade_in(audio, selection, "equal_power", sample_rate=SAMPLE_RATE)

        assert linear.audio[0, 20] == pytest.approx(0.5, abs=1e-12)
        assert equal_power.audio[0, 20] == pytest.approx(math.sqrt(0.5), rel=1e-12)
        assert _peak_db(equal_power.audio[0, 20:21]) == pytest.approx(
            -3.0103, abs=0.001
        )

    def test_equal_power_fade_out_mirrors_fade_in(self) -> None:
        audio = _constant(40, 1.0)
        selection = _selection(0, 40, 40)
        rising = fade_in(audio, selection, "equal_power", sample_rate=SAMPLE_RATE)
        falling = fade_out(audio, selection, "equal_power", sample_rate=SAMPLE_RATE)
        assert np.allclose(falling.audio, rising.audio[:, ::-1], rtol=0.0, atol=1e-15)

    def test_a_fade_needs_two_frames_and_a_known_curve(self) -> None:
        audio = _constant(100, 0.5)
        with pytest.raises(EditError, match="at least 2 frames"):
            fade_in(audio, _selection(10, 11, 100), sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="curve must be"):
            fade_out(
                audio,
                _selection(10, 20, 100),
                "cosine",  # type: ignore[arg-type]
                sample_rate=SAMPLE_RATE,
            )


class TestGainAndNormalise:
    """Gain and normalise are checked by measuring the result, not the report."""

    def test_gain_changes_measured_rms_and_peak_by_the_decibels(self) -> None:
        audio = _sine()
        before_rms = _rms_db(audio)
        before_peak = _peak_db(audio)
        result = gain(audio, 6.0, sample_rate=SAMPLE_RATE)

        assert result.audio.shape == audio.shape
        assert _rms_db(result.audio) - before_rms == pytest.approx(6.0, abs=1e-9)
        assert _peak_db(result.audio) - before_peak == pytest.approx(6.0, abs=1e-9)
        assert result.report.peak_dbfs == pytest.approx(_peak_db(result.audio))
        assert result.report.rms_dbfs == pytest.approx(_rms_db(result.audio))

    def test_gain_applies_only_inside_the_selection(self) -> None:
        audio = _ramp(100, 2)
        selection = _selection(10, 20, 100)
        result = gain(audio, 3.0, selection, sample_rate=SAMPLE_RATE)

        assert np.array_equal(result.audio[:, :10], audio[:, :10])
        assert np.array_equal(result.audio[:, 20:], audio[:, 20:])
        expected = audio[:, 10:20] * (10.0 ** (3.0 / 20.0))
        assert np.allclose(result.audio[:, 10:20], expected, rtol=0.0, atol=1e-15)
        assert result.report.sample_count == 100

    def test_zero_gain_returns_a_copy_and_negative_gain_attenuates(self) -> None:
        audio = _sine()
        unchanged = gain(audio, 0.0, sample_rate=SAMPLE_RATE)
        assert unchanged.audio is not audio
        assert np.array_equal(unchanged.audio, audio)
        quieter = gain(audio, -6.0, sample_rate=SAMPLE_RATE)
        assert _peak_db(quieter.audio) == pytest.approx(_peak_db(audio) - 6.0, abs=1e-9)

    def test_gain_refuses_non_finite_or_overflowing_values(self) -> None:
        audio = _sine()
        with pytest.raises(EditError, match="finite"):
            gain(audio, float("nan"), sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="finite"):
            gain(audio, float("inf"), sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="too large"):
            gain(audio, 10_000.0, sample_rate=SAMPLE_RATE)

    def test_gain_refuses_to_overflow_a_sample(self) -> None:
        audio = np.full((1, 10), 1e308, dtype=np.float64)
        before = audio.copy()
        with pytest.raises(EditError, match="overflow"):
            gain(audio, 20.0, sample_rate=SAMPLE_RATE)
        assert np.array_equal(audio, before)

    def test_normalise_reaches_the_target_peak_within_a_hundredth_of_a_db(self) -> None:
        audio = _ramp(100, 2) * 0.2
        result = normalise(audio, -1.0, sample_rate=SAMPLE_RATE)

        measured_peak = _peak_db(result.audio)
        assert abs(measured_peak - (-1.0)) < 0.01
        assert result.report.peak_dbfs == pytest.approx(measured_peak)
        assert result.audio.shape == audio.shape
        factor = 10.0 ** (-1.0 / 20.0) / float(np.max(np.abs(audio)))
        assert np.allclose(result.audio, audio * factor, rtol=0.0, atol=1e-15)

    def test_normalise_only_touches_the_selection(self) -> None:
        audio = _constant(100, 0.8)
        audio[:, 20:60] = 0.2
        result = normalise(
            audio, -6.0, _selection(20, 60, 100), sample_rate=SAMPLE_RATE
        )

        assert np.array_equal(result.audio[:, :20], audio[:, :20])
        assert np.array_equal(result.audio[:, 60:], audio[:, 60:])
        selected_peak = _peak_db(result.audio[:, 20:60])
        assert abs(selected_peak - (-6.0)) < 0.01
        assert result.report.peak_dbfs == pytest.approx(_peak_db(result.audio))

    def test_normalise_target_zero_is_allowed_and_positive_target_is_refused(
        self,
    ) -> None:
        audio = _constant(10, 0.25)
        at_zero = normalise(audio, 0.0, sample_rate=SAMPLE_RATE)
        assert _peak_db(at_zero.audio) == pytest.approx(0.0, abs=1e-9)
        with pytest.raises(EditError, match="0 dBFS or lower"):
            normalise(audio, 0.5, sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="finite"):
            normalise(audio, float("nan"), sample_rate=SAMPLE_RATE)

    def test_normalise_refuses_a_subnormal_peak_and_too_low_a_target(self) -> None:
        tiny = np.full((1, 10), 5e-324, dtype=np.float64)
        with pytest.raises(EditError, match="too small to normalise"):
            normalise(tiny, -1.0, sample_rate=SAMPLE_RATE)
        audio = _constant(10, 0.25)
        with pytest.raises(EditError, match="too low to apply"):
            normalise(audio, -1e308, sample_rate=SAMPLE_RATE)
        with pytest.raises(EditError, match="finite"):
            normalise(audio, float("-inf"), sample_rate=SAMPLE_RATE)

    def test_normalising_silence_is_refused(self) -> None:
        with pytest.raises(EditError, match="audio is silent"):
            normalise(_constant(10, 0.0), sample_rate=SAMPLE_RATE)
        audio = _constant(20, 0.5)
        audio[:, 5:10] = 0.0
        with pytest.raises(EditError, match="selection is silent"):
            normalise(audio, -1.0, _selection(5, 10, 20), sample_rate=SAMPLE_RATE)


class TestReports:
    """The report measures the whole output buffer and names silence honestly."""

    def test_a_silent_buffer_reports_minus_infinity(self) -> None:
        result = gain(_constant(100, 0.0), 0.0, sample_rate=SAMPLE_RATE)
        assert result.report.peak_dbfs == float("-inf")
        assert result.report.rms_dbfs == float("-inf")
        assert result.report.duration_s == pytest.approx(100 / SAMPLE_RATE)

    def test_the_report_measures_the_whole_output_buffer(self) -> None:
        audio = _sine()
        result = gain(audio, -2.0, sample_rate=SAMPLE_RATE)
        report = result.report
        assert report.duration_s == pytest.approx(audio.shape[1] / SAMPLE_RATE)
        assert report.sample_count == audio.shape[1]
        assert report.channels == audio.shape[0]
        assert report.peak_dbfs == pytest.approx(_peak_db(result.audio))
        assert report.rms_dbfs == pytest.approx(_rms_db(result.audio))


class TestValidation:
    """Bad buffers, rates, selections and positions are refused up front."""

    @pytest.mark.parametrize(
        ("audio", "message"),
        [
            (np.zeros(10), r"\(channels, samples\)"),
            (np.zeros((2, 2, 2)), r"\(channels, samples\)"),
            (np.zeros((2, 0)), "at least one channel and one sample"),
            (np.zeros((0, 10)), "at least one channel and one sample"),
            (np.zeros((2, 10), dtype=np.int16), "floating point"),
            (np.array([[0.0, float("nan")]]), "finite"),
            (np.array([[0.0, float("inf")]]), "finite"),
        ],
    )
    def test_an_unusable_buffer_is_refused(
        self, audio: np.ndarray, message: str
    ) -> None:
        with pytest.raises(EditError, match=message):
            gain(audio, 1.0, sample_rate=SAMPLE_RATE)

    def test_a_bad_sample_rate_is_refused(self) -> None:
        audio = _constant(10, 0.5)
        for sample_rate in (0, -48_000, 48_000.0, True):
            with pytest.raises(EditError, match="sample rate"):
                gain(
                    audio,
                    1.0,
                    sample_rate=sample_rate,  # type: ignore[arg-type]
                )

    def test_a_non_numeric_gain_or_foreign_selection_is_refused(self) -> None:
        audio = _constant(10, 0.5)
        with pytest.raises(EditError, match="must be a number"):
            gain(audio, "loud", sample_rate=SAMPLE_RATE)  # type: ignore[arg-type]
        with pytest.raises(EditError, match="must be a TimeSelection"):
            crop(audio, (0, 5), sample_rate=SAMPLE_RATE)  # type: ignore[arg-type]

    def test_every_edit_leaves_its_input_untouched(self) -> None:
        audio = _sine()
        before = audio.copy()
        selection = _selection(100, 500, audio.shape[1])
        copied = copy_selection(audio, selection, sample_rate=SAMPLE_RATE)
        clip = copied.audio
        results = [
            copied,
            crop(audio, selection, sample_rate=SAMPLE_RATE),
            delete(audio, selection, sample_rate=SAMPLE_RATE),
            fade_in(audio, selection, sample_rate=SAMPLE_RATE),
            fade_out(audio, selection, "equal_power", sample_rate=SAMPLE_RATE),
            gain(audio, -3.0, selection, sample_rate=SAMPLE_RATE),
            normalise(audio, -1.0, selection, sample_rate=SAMPLE_RATE),
            paste(audio, clip, 200, sample_rate=SAMPLE_RATE),
        ]
        for result in results:
            result.audio[0, 0] = 123.0
        assert np.array_equal(audio, before)


class TestEditHistory:
    """Undo and redo walk exact buffers, drop the redo trail and stay bounded."""

    def test_undo_and_redo_return_bit_identical_buffers(self) -> None:
        original = _sine()
        original_bytes = original.tobytes()
        history = EditHistory(original)
        assert history.current.label == "original"
        assert not history.can_undo
        assert not history.can_redo
        assert not history.is_modified

        selection = _selection(100, 1000, original.shape[1])
        cropped = crop(original, selection, sample_rate=SAMPLE_RATE)
        history.push(cropped.audio, "crop", cropped.report)
        gained = gain(cropped.audio, -3.0, sample_rate=SAMPLE_RATE)
        gained_bytes = gained.audio.tobytes()
        history.push(gained.audio, "gain", gained.report)

        assert history.labels == ["crop", "gain"]
        assert history.is_modified
        assert history.current.label == "gain"
        assert history.current.report == gained.report
        assert history.current.audio.tobytes() == gained_bytes

        assert history.undo() is True
        assert history.current.label == "crop"
        assert history.current.audio.tobytes() == cropped.audio.tobytes()
        assert history.undo() is True
        assert history.current.label == "original"
        assert history.current.audio.tobytes() == original_bytes
        assert history.can_undo is False
        assert history.undo() is False
        assert not history.is_modified

        assert history.redo() is True
        assert history.current.audio.tobytes() == cropped.audio.tobytes()
        assert history.redo() is True
        assert history.current.audio.tobytes() == gained_bytes
        assert history.can_redo is False
        assert history.redo() is False
        assert history.original.label == "original"

    def test_a_new_edit_after_undo_drops_the_redo_trail(self) -> None:
        history = EditHistory(_ramp(50, 1))
        first = gain(history.current.audio, 1.0, sample_rate=SAMPLE_RATE)
        second = gain(first.audio, 1.0, sample_rate=SAMPLE_RATE)
        history.push(first.audio, "first", first.report)
        history.push(second.audio, "second", second.report)
        history.undo()
        third = gain(history.current.audio, -2.0, sample_rate=SAMPLE_RATE)

        history.push(third.audio, "third", third.report)

        assert history.labels == ["first", "third"]
        assert history.current.label == "third"
        assert history.can_redo is False
        assert history.redo() is False

    def test_the_history_keeps_at_most_fifty_edits(self) -> None:
        history = EditHistory(_ramp(20, 1))
        for index in range(55):
            history.push(np.full((1, 20), index / 100.0), f"edit {index}")

        assert MAX_HISTORY == 50
        assert len(history.labels) == MAX_HISTORY
        assert history.labels[0] == "edit 5"
        assert history.labels[-1] == "edit 54"
        undone = 0
        while history.undo():
            undone += 1
        assert undone == MAX_HISTORY
        assert history.current.label == "edit 4"
        assert history.original.label == "edit 4"
        assert history.is_modified is True
        assert history.labels == []

    def test_history_accepts_only_valid_buffers_labels_and_channels(self) -> None:
        history = EditHistory(_ramp(20, 1))
        with pytest.raises(EditError, match="label"):
            history.push(_ramp(20, 1), "   ")
        with pytest.raises(EditError, match="channel count"):
            history.push(_ramp(20, 2), "stereo")
        with pytest.raises(EditError, match=r"\(channels, samples\)"):
            history.push(np.zeros(20), "bad shape")
        with pytest.raises(EditError, match=r"\(channels, samples\)"):
            EditHistory(np.zeros(20))
