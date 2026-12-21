"""Tests for ``noise_reduction.core.dpdfnet_engine``.

``dpdfnet`` is part of the optional ``ml`` extra, so the default suite installs
a fake model in ``sys.modules`` and asserts what the adapter does with it.  The
fake reproduces the two measured quirks the adapter exists for: the package's
``enhance`` takes and returns a mono 1-D float array (stereo is downmixed), and
its resampler may return one sample more or fewer than it was given.

:class:`TestRealModel` is marked ``real_ml`` and deselected from the default run.
It is the only place the real library is called, and it asserts the file's audio
outcome - the length, the rate, the channel count and the measured attenuation -
not the adapter's own bookkeeping.

Changed in 3.6.0: initial version (WP-5).
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydub import AudioSegment
from pydub.generators import Sine

from audio_suite_shared.audio_conversion import numpy_to_segment
from audio_suite_shared.exceptions import AudioMissingDependencyError
from noise_reduction.core.dpdfnet_engine import (
    DPDFNET_ATTN_LIMIT_DB,
    DPDFNET_MODEL,
    denoise_samples,
    denoise_segment,
    missing_dependency_reason,
    require_dpdfnet,
)
from noise_reduction.core.models import MIN_CHANGE_DB

SR = 44100


def _tone(path: Path, *, seconds: float = 0.5, rate: int = SR) -> Path:
    """Write a mono 440 Hz tone at -6 dBFS and return its path."""
    tone = Sine(440, sample_rate=rate).to_audio_segment(
        duration=int(seconds * 1000), volume=-6
    )
    tone.set_channels(1).export(str(path), format="wav")
    return path


def _install_fake_dpdfnet(
    monkeypatch: pytest.MonkeyPatch,
    *,
    gain: float = 0.5,
    extra_samples: int = 0,
    seen: list[tuple[int, int, int, str]] | None = None,
    seen_limits: list[float | None] | None = None,
) -> None:
    """Register a fake ``dpdfnet`` whose ``enhance`` scales a mono channel.

    Args:
        monkeypatch: The active monkeypatch fixture.
        gain: Per-sample multiplier the fake model applies.
        extra_samples: Samples appended to (or trimmed from, when negative) the
            model's answer, reproducing a resampler's off-by-a-sample length.
        seen: When given, records ``(sample_rate, ndim, samples, model)`` per
            call.
        seen_limits: When given, records the ``attn_limit_db`` each call passed.
    """
    module = types.ModuleType("dpdfnet")

    def enhance(
        audio: Any,
        sample_rate: int,
        *,
        model: str,
        attn_limit_db: float | None = None,
    ) -> Any:
        array = np.asarray(audio, dtype=np.float32)
        if seen is not None:
            seen.append((sample_rate, array.ndim, array.shape[0], model))
        if seen_limits is not None:
            seen_limits.append(attn_limit_db)
        processed = array.reshape(-1) * gain
        if extra_samples > 0:
            processed = np.concatenate(
                [processed, np.zeros(extra_samples, dtype=np.float32)]
            )
        elif extra_samples < 0:
            processed = processed[:extra_samples]
        return processed.astype(np.float32)

    module.enhance = enhance  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dpdfnet", module)


class TestAvailability:
    """A missing extra is a named dependency error, not an ImportError."""

    def test_missing_dpdfnet_reason_names_the_extra(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "dpdfnet", None)

        reason = missing_dependency_reason()

        assert reason is not None
        assert "DPDFNet is not installed" in reason
        assert "ml" in reason

    def test_require_dpdfnet_raises_the_dependency_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "dpdfnet", None)

        with pytest.raises(AudioMissingDependencyError) as caught:
            require_dpdfnet()
        assert "dpdfnet" in str(caught.value).lower() or "DPDFNet" in str(caught.value)

    def test_installed_dpdfnet_reports_no_reason(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch)

        assert missing_dependency_reason() is None
        require_dpdfnet()


class TestDenoiseSamples:
    """Shape, channels, length and blend are what the written file depends on."""

    def test_the_model_is_called_per_channel_at_the_source_rate(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[tuple[int, int, int, str]] = []
        limits: list[float | None] = []
        _install_fake_dpdfnet(monkeypatch, seen=seen, seen_limits=limits)
        chunk = np.full((2, 1000), 0.25, dtype=np.float32)

        denoise_samples(chunk, SR)

        assert seen == [
            (SR, 1, 1000, DPDFNET_MODEL),
            (SR, 1, 1000, DPDFNET_MODEL),
        ]
        assert limits == [DPDFNET_ATTN_LIMIT_DB, DPDFNET_ATTN_LIMIT_DB]

    def test_an_overshooting_model_is_trimmed_to_the_input_length(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, extra_samples=37)
        chunk = np.full((1, 1000), 0.25, dtype=np.float32)

        out = denoise_samples(chunk, SR)

        assert out.shape == chunk.shape
        assert out.dtype == np.float32

    def test_a_short_model_answer_is_padded_from_the_source_tail(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A dropped sample must not shorten or silence the end of the file."""
        _install_fake_dpdfnet(monkeypatch, extra_samples=-300)
        chunk = np.full((1, 2000), 0.25, dtype=np.float32)

        out = denoise_samples(chunk, SR)

        assert out.shape == chunk.shape
        assert out[0, 0] == pytest.approx(0.125)
        assert out[0, -1] == pytest.approx(0.25)

    def test_a_blend_keeps_part_of_the_source(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.0)
        chunk = np.full((1, 960), 0.5, dtype=np.float32)

        half = denoise_samples(chunk, SR, amount=0.5)

        assert np.allclose(half, 0.25)
        assert np.allclose(denoise_samples(chunk, SR, amount=1.0), 0.0)

    def test_a_zero_amount_is_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _install_fake_dpdfnet(monkeypatch)

        with pytest.raises(ValueError):
            denoise_samples(np.zeros((1, 10), dtype=np.float32), SR, amount=0.0)

    def test_a_one_dimensional_chunk_is_refused(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch)

        with pytest.raises(ValueError):
            denoise_samples(np.zeros(10, dtype=np.float32), SR)

    def test_an_empty_chunk_round_trips_unchanged(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch)
        chunk = np.zeros((2, 0), dtype=np.float32)

        assert denoise_samples(chunk, SR).shape == (2, 0)


class TestDenoiseSegment:
    """The decoded segment keeps its rate, channels, length and depth."""

    def test_the_written_segment_decodes_to_the_attenuated_level(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        source = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav")))

        result = denoise_segment(source, 1.0)

        target = tmp_path / "out.wav"
        result.audio.export(str(target), format="wav")
        decoded = AudioSegment.from_wav(str(target))

        assert decoded.frame_rate == source.frame_rate
        assert decoded.channels == source.channels
        assert len(decoded) == len(source)
        assert result.was_modified is True
        assert decoded.rms == pytest.approx(source.rms / 2, rel=0.02)
        assert result.attenuation_db() == pytest.approx(6.02, abs=0.1)

    def test_a_stereo_source_stays_stereo(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        mono = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav")))
        stereo = AudioSegment.from_mono_audiosegments(mono, mono)

        result = denoise_segment(stereo, 1.0)

        assert result.audio.channels == 2
        assert len(result.audio) == len(stereo)

    def test_a_48_khz_source_keeps_its_rate(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        source = AudioSegment.from_wav(
            str(_tone(tmp_path / "tone.wav", seconds=0.3, rate=48000))
        )

        result = denoise_segment(source, 1.0)

        assert result.audio.frame_rate == 48000
        assert len(result.audio) == len(source)

    def test_a_wide_source_keeps_its_bit_depth(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        samples = np.full((1, 4000), 0.25, dtype=np.float32)
        wide = numpy_to_segment(samples, SR, sample_width=4, num_channels=1)

        result = denoise_segment(wide, 1.0)

        assert result.audio.sample_width == 4
        assert result.was_modified is True

    def test_a_silent_file_is_not_modified(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        silence = AudioSegment.silent(duration=300, frame_rate=SR).set_channels(1)

        result = denoise_segment(silence, 1.0)

        assert result.was_modified is False
        assert result.rms_before_db == result.rms_after_db == -120.0

    def test_an_unchanged_level_is_below_the_change_threshold(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=1.0)
        source = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav")))

        result = denoise_segment(source, 1.0)

        assert result.attenuation_db() < MIN_CHANGE_DB
        assert result.was_modified is False

    def test_a_level_increase_is_not_treated_as_attenuation(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_dpdfnet(monkeypatch, gain=1.2)
        source = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav")))

        result = denoise_segment(source, 1.0)

        assert result.rms_after_db > result.rms_before_db
        assert result.was_modified is False
        assert result.attenuation_db() == 0.0

    def test_a_missing_dependency_is_named_before_decoding(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "dpdfnet", None)
        source = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav")))

        with pytest.raises(AudioMissingDependencyError):
            denoise_segment(source)

    def test_a_zero_amount_is_refused(self) -> None:
        source = AudioSegment.silent(duration=100, frame_rate=SR)

        with pytest.raises(ValueError):
            denoise_segment(source, 0.0)


@pytest.mark.real_ml
class TestRealModel:
    """The real DPDFNet path: ``pytest -m real_ml`` with the ``ml`` extra.

    Deselected from the default run because it needs the extra and the model
    download on first use.  The assertions are audio outcomes: the length, rate,
    channel count and the attenuation the real model applies to a tone.
    """

    def test_a_real_denoise_keeps_rate_channels_length_and_lowers_the_level(
        self, tmp_path: Path
    ) -> None:
        pytest.importorskip(
            "dpdfnet", reason="the 'ml' extra is not installed (uv sync --extra ml)"
        )
        mono = AudioSegment.from_wav(str(_tone(tmp_path / "tone.wav", seconds=1.0)))
        source = AudioSegment.from_mono_audiosegments(mono, mono)

        result = denoise_segment(source, 1.0)

        assert len(result.audio) == len(source)
        assert result.audio.frame_rate == source.frame_rate
        assert result.audio.channels == 2
        assert result.was_modified is True
        assert result.attenuation_db() > 6.0
        # The 12 dB attenuation limit keeps a speech-trained model from
        # deleting non-speech content; without it this tone fell about 90 dB.
        assert result.attenuation_db() < DPDFNET_ATTN_LIMIT_DB + 4.0

        target = tmp_path / "denoised.wav"
        result.audio.export(str(target), format="wav")
        decoded = AudioSegment.from_wav(str(target))
        assert len(decoded) == len(source)
        assert decoded.channels == 2
        assert decoded.rms < source.rms / 2
        assert decoded.rms > source.rms / 8

    def test_real_music_keeps_its_shape_and_stays_audible(self) -> None:
        """A real music file must not be silenced at Neural Amount 100%.

        Measured before the attenuation limit: 89.8 dB off a 20 s CC0 music
        excerpt (RMS -15.1 to -105 dB).  The bounded model keeps the same
        format and leaves the music about 12 dB quieter, not gone.
        """
        pytest.importorskip(
            "dpdfnet", reason="the 'ml' extra is not installed (uv sync --extra ml)"
        )
        music = (
            Path(__file__).resolve().parents[2]
            / "tests"
            / "data"
            / "bpm_corpus"
            / "blues_shuffle_152.ogg"
        )
        source = AudioSegment.from_file(str(music))

        result = denoise_segment(source, 1.0)

        assert result.audio.frame_rate == source.frame_rate
        assert result.audio.channels == source.channels
        assert len(result.audio) == len(source)
        assert result.attenuation_db() <= DPDFNET_ATTN_LIMIT_DB + 1.0
        assert result.audio.rms > source.rms / 5
