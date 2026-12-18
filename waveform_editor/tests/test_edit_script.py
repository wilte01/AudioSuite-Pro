"""Tests for the Waveform Editor's edit-script grammar and chain runner.

Changed in 3.6.0: new tests for the Waveform Editor edit script (WP-1).
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from audio_suite_shared.waveform_edits import EditError
from waveform_editor.core.edit_script import (
    apply_edit_script,
    measure_buffer,
    parse_edit_spec,
    parse_edit_text,
)

SR = 1000


def _tone(frames: int = 1000, channels: int = 1) -> np.ndarray:
    t = np.arange(frames, dtype=np.float64) / SR
    mono = 0.5 * np.sin(2.0 * math.pi * 10.0 * t)
    return np.tile(mono, (channels, 1))


class TestParseEditSpec:
    @pytest.mark.parametrize(
        ("text", "operation", "start", "end"),
        [
            ("crop:0.1-0.4", "crop", 0.1, 0.4),
            ("delete:0-0.25", "delete", 0.0, 0.25),
            ("copy:0.2-0.6", "copy", 0.2, 0.6),
            ("crop:0-end", "crop", 0.0, None),
            ("delete:0.25-end", "delete", 0.25, None),
            ("fade-in:0-0.5", "fade-in", 0.0, 0.5),
            ("fade-out:0.5-1:equal_power", "fade-out", 0.5, 1.0),
            ("gain:-3:0-0.5", "gain", 0.0, 0.5),
            ("normalise:-1:0.1-end", "normalise", 0.1, None),
        ],
    )
    def test_range_edits_parse(
        self, text: str, operation: str, start: float, end: float | None
    ) -> None:
        spec = parse_edit_spec(text)
        assert spec.operation == operation
        assert spec.start_s == start
        assert spec.end_s == end
        assert spec.has_selection is True
        assert spec.text == text

    def test_fade_curves_default_and_explicit(self) -> None:
        assert parse_edit_spec("fade-in:0-0.5").curve == "linear"
        assert parse_edit_spec("fade-out:0-0.5").curve == "linear"
        assert parse_edit_spec("fade-in:0-0.5:EQUAL_POWER").curve == "equal_power"

    def test_paste_positions(self) -> None:
        assert parse_edit_spec("paste:0.25").at_s == 0.25
        assert parse_edit_spec("paste:end").at_s is None

    def test_gain_and_normalise_without_selection(self) -> None:
        gain_spec = parse_edit_spec("GAIN:-2.5")
        assert gain_spec.operation == "gain"
        assert gain_spec.db == -2.5
        assert gain_spec.has_selection is False
        norm_spec = parse_edit_spec("normalise:-0.5")
        assert norm_spec.operation == "normalise"
        assert norm_spec.db == -0.5
        assert norm_spec.has_selection is False

    @pytest.mark.parametrize(
        ("text", "fragment"),
        [
            ("", "cannot be empty"),
            ("crop", "Unknown edit"),
            ("bogus:0-1", "Unknown edit operation"),
            ("crop:0-1-2", "START-END"),
            ("crop:end-1", "must be a time"),
            ("crop:0.5-0.5", "later than the start"),
            ("crop:1-0.5", "later than the start"),
            ("crop:-1-0.5", "START-END"),
            ("crop:nan-0.5", "non-negative"),
            ("fade-in:0-0.5:cosine", "fade curve"),
            ("fade-in:0-0.5:linear:extra", "optional curve"),
            ("gain:fast", "number in dB"),
            ("gain:inf", "finite"),
            ("gain:1001", "too large"),
            ("normalise:1.0", "0 dBFS or lower"),
            ("normalise:-1:0-", "START-END"),
            ("normalise:-1:0-1:2", "optional START-END"),
            ("paste:0-1", "paste position"),
            ("paste:now", "number of seconds"),
            ("copy:", "needs an argument"),
        ],
    )
    def test_invalid_specs_are_refused(self, text: str, fragment: str) -> None:
        with pytest.raises(EditError, match=fragment):
            parse_edit_spec(text)


class TestParseEditText:
    def test_comma_separated_script(self) -> None:
        specs = parse_edit_text("crop:0-0.5, gain:-3 , paste:0.1")
        assert [spec.operation for spec in specs] == ["crop", "gain", "paste"]

    @pytest.mark.parametrize("text", ["", "   ", "crop:0-1,,gain:-1", ",gain:-1"])
    def test_blank_or_empty_entries_fail(self, text: str) -> None:
        with pytest.raises(EditError):
            parse_edit_text(text)


class TestApplyEditScript:
    def test_crop_keeps_selected_frames(self) -> None:
        audio = _tone(1000)
        result = apply_edit_script(audio, SR, parse_edit_text("crop:0.2-0.6"))
        assert result.audio.shape == (1, 400)
        assert result.report.sample_count == 400
        assert result.report.duration_s == pytest.approx(0.4)
        assert result.labels == ("crop:0.2-0.6",)
        assert np.array_equal(result.audio, audio[:, 200:600])

    def test_delete_removes_range_and_end_token(self) -> None:
        audio = _tone(1000)
        cropped = apply_edit_script(audio, SR, parse_edit_text("delete:0.2-0.4"))
        assert cropped.audio.shape == (1, 800)
        tail = apply_edit_script(audio, SR, parse_edit_text("delete:0.7-end"))
        assert tail.audio.shape == (1, 700)
        assert np.array_equal(tail.audio, audio[:, :700])

    def test_copy_then_paste_appends_and_inserts(self) -> None:
        audio = _tone(1000, channels=2)
        result = apply_edit_script(
            audio,
            SR,
            parse_edit_text("copy:0.1-0.2,paste:0.3,paste:end"),
        )
        assert result.audio.shape == (2, 1200)
        assert np.array_equal(result.audio[:, 300:400], audio[:, 100:200])
        assert np.array_equal(result.audio[:, 1100:1200], audio[:, 100:200])
        assert result.labels == ("copy:0.1-0.2", "paste:0.3", "paste:end")

    def test_paste_without_copy_fails(self) -> None:
        with pytest.raises(EditError, match="earlier copy"):
            apply_edit_script(_tone(), SR, parse_edit_text("paste:0.2"))

    def test_copy_leaves_audio_unchanged(self) -> None:
        audio = _tone(500)
        result = apply_edit_script(audio, SR, parse_edit_text("copy:0-0.5"))
        assert np.array_equal(result.audio, audio)
        assert result.report.sample_count == 500

    def test_fades_use_requested_curve(self) -> None:
        audio = np.ones((1, 1000), dtype=np.float64)
        linear = apply_edit_script(audio, SR, parse_edit_text("fade-in:0-1:linear"))
        assert linear.audio[0, 0] == pytest.approx(0.0)
        assert linear.audio[0, -1] == pytest.approx(1.0)
        assert linear.audio[0, 500] == pytest.approx(0.5, abs=0.01)
        power_in = apply_edit_script(
            audio, SR, parse_edit_text("fade-in:0-1:equal_power")
        )
        assert power_in.audio[0, 500] == pytest.approx(math.sqrt(0.5), abs=0.01)
        power_out = apply_edit_script(
            audio, SR, parse_edit_text("fade-out:0-1:equal_power")
        )
        assert power_out.audio[0, 0] == pytest.approx(1.0)
        assert power_out.audio[0, -1] == pytest.approx(0.0)
        assert power_out.audio[0, 500] == pytest.approx(math.sqrt(0.5), abs=0.01)

    def test_gain_whole_and_selection(self) -> None:
        audio = np.full((1, 1000), 0.1, dtype=np.float64)
        factor = 10.0 ** (6.0 / 20.0)
        whole = apply_edit_script(audio, SR, parse_edit_text("gain:6"))
        assert whole.audio[0, 0] == pytest.approx(0.1 * factor)
        partial = apply_edit_script(audio, SR, parse_edit_text("gain:6:0.2-0.4"))
        assert partial.audio[0, 0] == pytest.approx(0.1)
        assert partial.audio[0, 300] == pytest.approx(0.1 * factor)
        assert partial.audio[0, 500] == pytest.approx(0.1)

    def test_normalise_whole_and_selection(self) -> None:
        audio = np.full((2, 1000), 0.25, dtype=np.float64)
        whole = apply_edit_script(audio, SR, parse_edit_text("normalise:-6"))
        expected = 10.0 ** (-6.0 / 20.0)
        assert whole.report.peak_dbfs == pytest.approx(-6.0)
        assert whole.audio[0, 0] == pytest.approx(expected)
        partial = apply_edit_script(audio, SR, parse_edit_text("normalise:-6:0.2-end"))
        assert partial.audio[0, 0] == pytest.approx(0.25)
        assert partial.audio[0, 500] == pytest.approx(expected)

    def test_chain_measures_each_edit_on_the_new_buffer(self) -> None:
        audio = _tone(1000)
        result = apply_edit_script(
            audio,
            SR,
            parse_edit_text("crop:0-0.5,gain:-6:0-end"),
        )
        assert result.audio.shape == (1, 500)
        assert result.report.peak_dbfs <= -6.0 - 1e-6

    def test_silence_reports_negative_infinity(self) -> None:
        result = apply_edit_script(
            np.zeros((1, 100), dtype=np.float64), SR, parse_edit_text("gain:-3")
        )
        assert result.report.peak_dbfs == float("-inf")
        assert result.report.rms_dbfs == float("-inf")

    def test_selection_past_end_fails(self) -> None:
        with pytest.raises(EditError, match="at or past the end"):
            apply_edit_script(_tone(500), SR, parse_edit_text("crop:0.6-end"))

    def test_selection_collapsing_no_frames_fails(self) -> None:
        with pytest.raises(EditError, match="covers no frames"):
            apply_edit_script(_tone(500), SR, parse_edit_text("crop:0.1-0.1001"))

    def test_empty_script_fails(self) -> None:
        with pytest.raises(EditError, match="at least one edit"):
            apply_edit_script(_tone(), SR, [])

    def test_invalid_audio_buffer_fails(self) -> None:
        spec = parse_edit_text("gain:-1")
        with pytest.raises(EditError, match="channels, samples"):
            apply_edit_script(np.zeros(10), SR, spec)
        with pytest.raises(EditError, match="finite"):
            apply_edit_script(np.array([[np.nan]]), SR, spec)


class TestMeasureBuffer:
    def test_measure_buffer_rejects_bad_shape(self) -> None:
        with pytest.raises(EditError, match="channels, samples"):
            measure_buffer(np.zeros((0, 10)), SR)
        with pytest.raises(EditError, match="finite"):
            measure_buffer(np.array([[np.inf]]), SR)

    def test_measure_buffer_reports_levels(self) -> None:
        report = measure_buffer(np.full((2, 10), 0.5), 10)
        assert report.duration_s == pytest.approx(1.0)
        assert report.channels == 2
        assert report.peak_dbfs == pytest.approx(20.0 * math.log10(0.5))
        assert report.rms_dbfs == pytest.approx(20.0 * math.log10(0.5))
