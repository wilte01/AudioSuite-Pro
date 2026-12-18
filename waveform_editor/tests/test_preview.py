"""Tests for temporary preview files and A/B level matching.

Changed in 3.6.0: new tests for the Waveform Editor preview helpers (WP-1).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from audio_suite_shared.waveform_edits import EditError, EditReport
from waveform_editor.core import preview


def _report(*, rms_dbfs: float, peak_dbfs: float = -3.0) -> EditReport:
    return EditReport(
        duration_s=1.0,
        sample_count=8000,
        channels=1,
        peak_dbfs=peak_dbfs,
        rms_dbfs=rms_dbfs,
    )


class TestMatchGains:
    def test_louder_signal_is_attenuated_to_the_quieter_rms(self) -> None:
        assert preview.match_gains(
            _report(rms_dbfs=-10.0), _report(rms_dbfs=-16.0)
        ) == pytest.approx((-6.0, 0.0))

    def test_louder_edited_signal_is_attenuated(self) -> None:
        assert preview.match_gains(
            _report(rms_dbfs=-20.0), _report(rms_dbfs=-14.0)
        ) == pytest.approx((0.0, -6.0))

    def test_equal_levels_need_no_gain(self) -> None:
        assert preview.match_gains(
            _report(rms_dbfs=-12.0), _report(rms_dbfs=-12.0)
        ) == (0.0, 0.0)

    def test_silent_side_skips_matching(self) -> None:
        silence = _report(rms_dbfs=float("-inf"), peak_dbfs=float("-inf"))
        assert preview.match_gains(silence, _report(rms_dbfs=-12.0)) == (0.0, 0.0)
        assert preview.match_gains(_report(rms_dbfs=-12.0), silence) == (0.0, 0.0)
        assert preview.match_gains(silence, silence) == (0.0, 0.0)

    def test_gains_never_boost(self) -> None:
        for original, edited in (
            (-10.0, -16.0),
            (-20.0, -14.0),
            (-5.0, -30.0),
            (-30.0, -5.0),
            (-8.0, -8.0),
        ):
            first, second = preview.match_gains(
                _report(rms_dbfs=original), _report(rms_dbfs=edited)
            )
            assert first <= 0.0
            assert second <= 0.0


class TestPreviewSamples:
    def test_slices_from_start_frame_and_attenuates(self) -> None:
        audio = np.array([[1.0, 2.0, 3.0, 4.0]], dtype=np.float64)
        result = preview.preview_samples(audio, start_frame=2, gain_db=-6.0)
        assert result.shape == (1, 2)
        assert result[0] == pytest.approx(np.array([3.0, 4.0]) * 10.0 ** (-6.0 / 20.0))
        assert result is not audio

    def test_zero_gain_keeps_samples(self) -> None:
        audio = np.array([[0.25, -0.5]], dtype=np.float64)
        result = preview.preview_samples(audio)
        assert result[0] == pytest.approx(np.array([0.25, -0.5]))

    def test_start_frame_is_clamped(self) -> None:
        audio = np.array([[1.0, 2.0, 3.0]], dtype=np.float64)
        assert preview.preview_samples(audio, start_frame=99)[0] == pytest.approx(
            np.array([3.0])
        )
        assert preview.preview_samples(audio, start_frame=-5)[0] == pytest.approx(
            np.array([1.0, 2.0, 3.0])
        )

    def test_rejects_positive_gain(self) -> None:
        audio = np.ones((1, 4), dtype=np.float64)
        with pytest.raises(EditError, match="no higher than 0 dB"):
            preview.preview_samples(audio, gain_db=1.0)

    def test_rejects_non_finite_gain(self) -> None:
        audio = np.ones((1, 4), dtype=np.float64)
        with pytest.raises(EditError, match="no higher than 0 dB"):
            preview.preview_samples(audio, gain_db=float("nan"))

    def test_rejects_bad_shape(self) -> None:
        with pytest.raises(EditError, match=r"\(channels, samples\)"):
            preview.preview_samples(np.ones(4, dtype=np.float64))
        with pytest.raises(EditError, match=r"\(channels, samples\)"):
            preview.preview_samples(np.zeros((1, 0), dtype=np.float64))

    def test_rejects_non_integer_start(self) -> None:
        audio = np.ones((1, 4), dtype=np.float64)
        with pytest.raises(EditError, match="whole frame count"):
            preview.preview_samples(audio, start_frame=True)  # type: ignore[arg-type]


class TestPreviewFiles:
    def test_write_preview_makes_a_pcm16_wav(self, tmp_path: Path) -> None:
        audio = np.array([[0.5, -0.5, 0.25, -0.25]], dtype=np.float64)
        path = preview.write_preview(
            tmp_path / "previews",
            "preview_0001.wav",
            audio,
            8000,
            start_frame=1,
            gain_db=-6.0,
        )
        assert path.is_file()
        info = sf.info(str(path))
        assert info.format == "WAV"
        assert info.subtype == "PCM_16"
        assert info.samplerate == 8000
        assert info.frames == 3
        data, rate = sf.read(str(path), dtype="float64")
        assert rate == 8000
        assert data == pytest.approx(
            np.array([-0.5, 0.25, -0.25]) * 10.0 ** (-6.0 / 20.0), abs=1e-4
        )

    def test_preview_folder_is_fresh_and_removed(self, tmp_path: Path) -> None:
        folder = preview.make_preview_folder()
        try:
            assert folder.is_dir()
            inside = preview.write_preview(
                folder,
                "preview_0001.wav",
                np.ones((1, 8), dtype=np.float64) * 0.1,
                8000,
            )
            assert inside.is_file()
        finally:
            preview.cleanup_previews(folder)
        assert not folder.exists()
        preview.cleanup_previews(folder)
        preview.cleanup_previews("")
        preview.cleanup_previews(None)

    def test_cleanup_ignores_missing_folder(self, tmp_path: Path) -> None:
        preview.cleanup_previews(tmp_path / "missing")

    def test_write_preview_keeps_gain_finite(self, tmp_path: Path) -> None:
        with pytest.raises(EditError):
            preview.write_preview(
                tmp_path,
                "bad.wav",
                np.ones((1, 4), dtype=np.float64),
                8000,
                gain_db=2.0,
            )
        assert not (tmp_path / "bad.wav").exists()

    def test_report_with_finite_values_has_no_nan_gains(self) -> None:
        first, second = preview.match_gains(
            _report(rms_dbfs=-3.0), _report(rms_dbfs=-3.0)
        )
        assert math.isfinite(first)
        assert math.isfinite(second)
