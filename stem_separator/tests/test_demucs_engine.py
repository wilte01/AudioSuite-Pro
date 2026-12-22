"""Tests for ``stem_separator.core.demucs_engine``.

Demucs and torch are not installed in the suite's environment (the ``ml``
extra is opt-in), so every test here supplies the modules the adapter imports
and asserts what the adapter does with them.  The audio assertions decode the
files the writer produced: a stem file check that read back the array the code
just wrote would not notice a wrong sample width, channel count or scale.

The one exception is :class:`TestRealModel`, which is marked ``real_ml`` and so
deselected from the default run (PLAN D115).  It is the only test that proves
the adapter's call into the real API is shaped the way the installed Demucs
expects; run it with ``pytest -m real_ml`` on a machine with the extra.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.7.0: covers the six-stem model, two-stem summation with the
measure peak-scaling gain, the soundfile writer for 24-bit WAV and FLAC
(decoded to check depth, length and level), source depth and rate resolution
and resampling (WP-6).
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf
from pydub import AudioSegment
from pydub.generators import Sine

from audio_suite_shared.audio_probe import StreamInfo
from audio_suite_shared.exceptions import AudioMissingDependencyError
from stem_separator.core import demucs_engine
from stem_separator.core.demucs_engine import (
    build_two_stem,
    clear_separator_cache,
    missing_dependency_reason,
    mix_stems,
    output_subtype,
    require_demucs,
    resample_audio,
    separate,
    source_bit_depth,
    write_stem,
)
from stem_separator.core.models import MODEL_SAMPLE_RATE, SIX_STEM_NAMES, STEM_NAMES

SR = 44100


@pytest.fixture(autouse=True)
def _clean_cache() -> Any:
    """Each test starts with no loaded model."""
    clear_separator_cache()
    yield
    clear_separator_cache()


def _wav(path: Path, *, seconds: float = 0.25, channels: int = 2) -> Path:
    """Write a short stereo tone the adapter can decode."""
    tone = Sine(440).to_audio_segment(duration=int(seconds * 1000))
    if channels == 2:
        tone = AudioSegment.from_mono_audiosegments(tone, tone)
    tone.export(str(path), format="wav")
    return path


def _install_fake_torch(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Register a fake torch and return the list of tensors it was handed."""
    seen: list[Any] = []
    module = types.ModuleType("torch")

    def _from_numpy(array: Any) -> Any:
        seen.append(array)
        return array

    module.from_numpy = _from_numpy  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "torch", module)
    return seen


def _install_fake_demucs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make ``import demucs.api`` succeed without the real package."""
    package = types.ModuleType("demucs")
    api = types.ModuleType("demucs.api")
    package.api = api  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "demucs", package)
    monkeypatch.setitem(sys.modules, "demucs.api", api)


class _FakeSeparator:
    """Returns one constant array per stem, at the length it was given."""

    def __init__(
        self,
        *,
        missing: str | None = None,
        names: tuple[str, ...] = STEM_NAMES,
        levels: dict[str, float] | None = None,
    ) -> None:
        self.missing = missing
        self.names = names
        self.levels = levels
        self.calls: list[tuple[int, int]] = []

    def separate_tensor(
        self, tensor: Any, sample_rate: int
    ) -> tuple[Any, dict[str, Any]]:
        samples = int(np.asarray(tensor).shape[-1])
        self.calls.append((sample_rate, samples))
        stems: dict[str, Any] = {}
        for index, name in enumerate(self.names):
            if name == self.missing:
                continue
            if self.levels is not None:
                level = self.levels[name]
            else:
                level = 0.1 * (index + 1)
            stems[name] = np.full((2, samples), level, dtype=np.float32)
        return np.zeros((2, samples), dtype=np.float32), stems


class TestAvailability:
    """A missing extra is a named dependency error, not an ImportError."""

    def test_missing_demucs_reason_names_the_extra(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "demucs", None)

        reason = missing_dependency_reason()

        assert reason is not None
        assert "Demucs is not installed" in reason
        assert "ml" in reason

    def test_require_demucs_raises_the_dependency_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "demucs", None)

        with pytest.raises(AudioMissingDependencyError) as caught:
            require_demucs()
        assert "demucs" in str(caught.value).lower() or "Demucs" in str(caught.value)

    def test_installed_demucs_reports_no_reason(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)

        assert missing_dependency_reason() is None
        require_demucs()


class TestSeparate:
    """The adapter decodes once, separates at the model's rate and keeps floats."""

    def test_stems_come_back_at_the_model_rate(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        tensors = _install_fake_torch(monkeypatch)
        separator = _FakeSeparator()
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)
        source = _wav(tmp_path / "song.wav")

        track = separate(str(source), device="cpu")

        expected_samples = int(0.25 * MODEL_SAMPLE_RATE)
        assert separator.calls == [(MODEL_SAMPLE_RATE, expected_samples)]
        assert set(track.stems) == set(STEM_NAMES)
        for array in track.stems.values():
            assert array.dtype == np.float32
            assert array.shape == (2, expected_samples)
        # One decode, handed to the model — not decoded again inside it.
        assert len(tensors) == 1
        assert tensors[0].shape == (2, expected_samples)

    def test_only_the_requested_stems_are_kept(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: _FakeSeparator())

        track = separate(
            str(_wav(tmp_path / "song.wav")), device="cpu", stems=["bass", "vocals"]
        )

        assert list(track.stems) == ["vocals", "bass"]

    def test_a_stem_the_model_omitted_is_an_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        monkeypatch.setattr(
            demucs_engine, "_separator", lambda *_a: _FakeSeparator(missing="drums")
        )

        with pytest.raises(ValueError) as caught:
            separate(str(_wav(tmp_path / "song.wav")), device="cpu")
        assert "drums" in str(caught.value)

    def test_unknown_model_is_refused_before_loading(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)

        with pytest.raises(ValueError) as caught:
            separate(str(_wav(tmp_path / "song.wav")), model="nope")
        assert "nope" in str(caught.value)

    def test_six_stem_model_returns_all_six_stems(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        separator = _FakeSeparator(names=SIX_STEM_NAMES)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        track = separate(
            str(_wav(tmp_path / "song.wav")), model="htdemucs_6s", device="cpu"
        )

        assert list(track.stems) == list(SIX_STEM_NAMES)
        assert "guitar" in track.stems
        assert "piano" in track.stems

    def test_six_stem_model_keeps_only_the_selected_subset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        separator = _FakeSeparator(names=SIX_STEM_NAMES)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        track = separate(
            str(_wav(tmp_path / "song.wav")),
            model="htdemucs_6s",
            device="cpu",
            stems=("piano", "guitar"),
        )

        assert list(track.stems) == ["guitar", "piano"]

    @pytest.mark.parametrize("name", ["piano", "guitar"])
    def test_four_stem_model_refuses_the_extra_stems(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: _FakeSeparator())

        with pytest.raises(ValueError) as caught:
            separate(
                str(_wav(tmp_path / "song.wav")),
                model="htdemucs_ft",
                device="cpu",
                stems=(name,),
            )
        assert name in str(caught.value)

    def test_two_stem_sums_the_non_vocal_stems(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        separator = _FakeSeparator(
            levels={"vocals": 0.2, "drums": 0.2, "bass": 0.2, "other": 0.2}
        )
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        track = separate(str(_wav(tmp_path / "song.wav")), device="cpu", two_stem=True)

        assert list(track.stems) == ["vocals", "instrumental"]
        assert np.allclose(track.stems["vocals"], 0.2)
        assert np.allclose(track.stems["instrumental"], 0.6, atol=1e-6)
        assert track.instrumental_gain_db == 0.0

    def test_two_stem_scales_a_clipping_instrumental_and_reports_gain(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        separator = _FakeSeparator(
            levels={"vocals": 0.2, "drums": 0.5, "bass": 0.4, "other": 0.3}
        )
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        track = separate(str(_wav(tmp_path / "song.wav")), device="cpu", two_stem=True)

        assert np.allclose(track.stems["instrumental"], 1.0, atol=1e-6)
        assert track.instrumental_gain_db == pytest.approx(
            20.0 * np.log10(1.0 / 1.2), abs=0.001
        )
        assert track.instrumental_gain_db < 0.0
        target = tmp_path / "instrumental.wav"
        write_stem(track.stems["instrumental"], track.sample_rate, target)
        decoded, rate = sf.read(str(target), dtype="float64")
        assert rate == MODEL_SAMPLE_RATE
        assert float(np.max(np.abs(decoded))) <= 1.0

    def test_two_stem_with_six_stems_includes_guitar_and_piano(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        levels = {name: 0.1 for name in SIX_STEM_NAMES}
        separator = _FakeSeparator(names=SIX_STEM_NAMES, levels=levels)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        track = separate(
            str(_wav(tmp_path / "song.wav")),
            model="htdemucs_6s",
            device="cpu",
            two_stem=True,
        )

        assert list(track.stems) == ["vocals", "instrumental"]
        assert np.allclose(track.stems["instrumental"], 0.5, atol=1e-5)
        assert track.instrumental_gain_db == 0.0

    def test_two_stem_can_keep_only_the_instrumental(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: _FakeSeparator())

        track = separate(
            str(_wav(tmp_path / "song.wav")),
            device="cpu",
            two_stem=True,
            stems=("instrumental",),
        )

        assert list(track.stems) == ["instrumental"]

    def test_two_stem_names_a_missing_non_vocal_stem(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_fake_demucs(monkeypatch)
        _install_fake_torch(monkeypatch)
        separator = _FakeSeparator(missing="drums")
        monkeypatch.setattr(demucs_engine, "_separator", lambda *_a: separator)

        with pytest.raises(ValueError) as caught:
            separate(str(_wav(tmp_path / "song.wav")), device="cpu", two_stem=True)
        assert "drums" in str(caught.value)


class TestBuildTwoStem:
    """The instrumental is the unclipped float sum, peak-scaled when hot."""

    def test_a_sum_within_full_scale_is_unscaled(self) -> None:
        arrays = {
            "vocals": np.full((2, 8), 0.25, dtype=np.float32),
            "drums": np.full((2, 8), 0.3, dtype=np.float32),
            "other": np.full((2, 8), 0.2, dtype=np.float32),
        }

        instrumental, gain = build_two_stem(arrays, ("vocals", "drums", "other"))

        assert np.allclose(instrumental, 0.5, atol=1e-6)
        assert gain == 0.0

    def test_a_hot_sum_is_scaled_by_its_peak(self) -> None:
        arrays = {
            "vocals": np.full((2, 8), 0.25, dtype=np.float32),
            "drums": np.full((2, 8), 0.75, dtype=np.float32),
            "other": np.full((2, 8), 0.75, dtype=np.float32),
        }

        instrumental, gain = build_two_stem(arrays, ("vocals", "drums", "other"))

        assert np.allclose(instrumental, 1.0, atol=1e-6)
        assert gain == pytest.approx(20.0 * np.log10(1.0 / 1.5), abs=0.001)

    def test_shape_mismatch_is_refused(self) -> None:
        arrays = {
            "vocals": np.zeros((2, 8), dtype=np.float32),
            "drums": np.zeros((2, 7), dtype=np.float32),
        }

        with pytest.raises(ValueError):
            build_two_stem(arrays, ("vocals", "drums"))

    def test_no_non_vocal_stem_is_refused(self) -> None:
        with pytest.raises(ValueError):
            build_two_stem({"vocals": np.zeros((2, 8))}, ("vocals",))


class TestMixStems:
    """The mix is a sum, clipped; it never wraps around."""

    def test_mix_sums_named_stems(self) -> None:
        stems = {
            "vocals": np.full((2, 10), 0.25, dtype=np.float32),
            "drums": np.full((2, 10), 0.5, dtype=np.float32),
        }

        mixed = mix_stems(stems)

        assert np.allclose(mixed, 0.75)

    def test_mix_clips_instead_of_wrapping(self) -> None:
        stems = {
            "vocals": np.full((2, 10), 0.8, dtype=np.float32),
            "drums": np.full((2, 10), 0.8, dtype=np.float32),
        }

        mixed = mix_stems(stems)

        assert float(mixed.max()) == 1.0

    def test_mix_can_choose_a_subset(self) -> None:
        stems = {
            "vocals": np.full((2, 4), 0.1, dtype=np.float32),
            "bass": np.full((2, 4), 0.2, dtype=np.float32),
        }

        mixed = mix_stems(stems, ["bass"])

        assert np.allclose(mixed, 0.2)

    def test_shape_mismatch_is_refused(self) -> None:
        stems = {
            "vocals": np.zeros((2, 10), dtype=np.float32),
            "bass": np.zeros((2, 9), dtype=np.float32),
        }

        with pytest.raises(ValueError):
            mix_stems(stems)

    def test_empty_selection_is_refused(self) -> None:
        with pytest.raises(ValueError):
            mix_stems({})


class TestSourceOptions:
    """Source depth/rate resolve from the probe; stems resample by ratio."""

    @staticmethod
    def _stream(codec: str, bit_depth: int | None, rate: int = 48000) -> StreamInfo:
        return StreamInfo(
            container="wav",
            codec=codec,
            sample_rate=rate,
            channels=2,
            bit_depth=bit_depth,
            duration_sec=1.0,
            bitrate_kbps=1411,
        )

    def test_a_24_bit_source_stays_24_bit(self) -> None:
        assert source_bit_depth(self._stream("pcm_s24le", 24)) == "24"

    def test_a_32_bit_integer_source_writes_24_bit(self) -> None:
        assert source_bit_depth(self._stream("pcm_s32le", 32)) == "24"

    def test_a_float_source_writes_float_wav_and_24_bit_flac(self) -> None:
        stream = self._stream("pcm_f32le", 32)

        assert source_bit_depth(stream, "wav") == "float"
        assert source_bit_depth(stream, "flac") == "24"

    def test_a_16_bit_source_stays_16_bit(self) -> None:
        assert source_bit_depth(self._stream("pcm_s16le", 16)) == "16"

    def test_a_lossy_source_writes_16_bit(self) -> None:
        assert source_bit_depth(self._stream("mp3float", None)) == "16"

    def test_output_subtype_maps_each_depth(self) -> None:
        assert output_subtype("16") == "PCM_16"
        assert output_subtype("24") == "PCM_24"
        assert output_subtype("float") == "FLOAT"
        assert output_subtype("float", "flac") == "PCM_24"
        assert output_subtype("24", "flac") == "PCM_24"

    @pytest.mark.parametrize(("depth", "output_format"), [("32", "wav"), ("16", "ogg")])
    def test_unknown_depth_or_format_is_refused(
        self, depth: str, output_format: str
    ) -> None:
        with pytest.raises(ValueError):
            output_subtype(depth, output_format)

    def test_resampling_keeps_the_duration_at_the_source_rate(self) -> None:
        audio = np.full((2, 11025), 0.5, dtype=np.float32)

        resampled = resample_audio(audio, source_rate=44100, target_rate=48000)

        assert resampled.shape == (2, 12000)
        assert resampled.dtype == np.float32
        assert float(np.sqrt(np.mean(np.square(resampled, dtype=np.float64)))) == (
            pytest.approx(0.5, rel=0.02)
        )

    def test_matching_rates_return_the_samples_unchanged(self) -> None:
        audio = np.full((2, 16), 0.25, dtype=np.float32)

        resampled = resample_audio(audio, source_rate=44100, target_rate=44100)

        assert np.array_equal(resampled, audio)

    def test_a_non_positive_rate_is_refused(self) -> None:
        with pytest.raises(ValueError):
            resample_audio(
                np.zeros((2, 8), dtype=np.float32), source_rate=0, target_rate=44100
            )


class TestWriteStem:
    """The written file decodes at the declared depth, length, rate and level."""

    def test_a_constant_half_scale_stem_round_trips(self, tmp_path: Path) -> None:
        audio = np.full((2, SR // 2), 0.5, dtype=np.float32)
        target = tmp_path / "out" / "vocals.wav"

        write_stem(audio, SR, target)

        decoded = AudioSegment.from_wav(str(target))
        assert decoded.frame_rate == SR
        assert decoded.channels == 2
        assert decoded.sample_width == 2
        assert len(decoded) == pytest.approx(500, abs=2)
        assert decoded.rms == pytest.approx(0.5 * 32767, rel=0.001)

    def test_hot_samples_are_clipped_not_wrapped(self, tmp_path: Path) -> None:
        audio = np.full((2, 100), 1.5, dtype=np.float32)
        target = tmp_path / "loud.wav"

        write_stem(audio, SR, target)

        decoded = AudioSegment.from_wav(str(target))
        assert max(decoded.get_array_of_samples()) == 32767
        assert min(decoded.get_array_of_samples()) == 32767

    def test_a_mono_array_is_written_as_stereo(self, tmp_path: Path) -> None:
        audio = np.full((SR // 4,), 0.25, dtype=np.float32)
        target = tmp_path / "mono.wav"

        write_stem(audio, SR, target)

        decoded = AudioSegment.from_wav(str(target))
        assert decoded.channels == 2
        assert len(decoded) == pytest.approx(250, abs=2)

    def test_24_bit_wav_decodes_at_the_declared_depth(self, tmp_path: Path) -> None:
        audio = np.full((2, SR // 2), 0.5, dtype=np.float32)
        target = tmp_path / "vocals24.wav"

        write_stem(audio, SR, target, output_format="wav", bit_depth="24")

        info = sf.info(str(target))
        assert info.format == "WAV"
        assert info.subtype == "PCM_24"
        assert info.samplerate == SR
        assert info.channels == 2
        assert info.frames == SR // 2
        decoded, rate = sf.read(str(target), dtype="float64")
        assert rate == SR
        assert decoded.shape == (SR // 2, 2)
        assert float(np.sqrt(np.mean(np.square(decoded)))) == pytest.approx(
            0.5, rel=0.001
        )

    def test_24_bit_flac_decodes_at_the_declared_depth(self, tmp_path: Path) -> None:
        audio = np.full((2, SR // 2), 0.5, dtype=np.float32)
        target = tmp_path / "vocals24.flac"

        write_stem(audio, SR, target, output_format="flac", bit_depth="24")

        info = sf.info(str(target))
        assert info.format == "FLAC"
        assert info.subtype == "PCM_24"
        assert info.samplerate == SR
        assert info.channels == 2
        assert info.frames == SR // 2
        decoded, rate = sf.read(str(target), dtype="float64")
        assert rate == SR
        assert decoded.shape == (SR // 2, 2)
        assert float(np.sqrt(np.mean(np.square(decoded)))) == pytest.approx(
            0.5, rel=0.001
        )

    def test_16_bit_flac_is_written(self, tmp_path: Path) -> None:
        audio = np.full((2, 400), 0.25, dtype=np.float32)
        target = tmp_path / "vocals.flac"

        write_stem(audio, SR, target, output_format="flac")

        info = sf.info(str(target))
        assert info.format == "FLAC"
        assert info.subtype == "PCM_16"
        assert info.frames == 400

    def test_a_float_depth_writes_float_wav_and_24_bit_flac(
        self, tmp_path: Path
    ) -> None:
        audio = np.full((2, 100), 0.5, dtype=np.float32)
        wav = tmp_path / "float.wav"
        flac = tmp_path / "float.flac"

        write_stem(audio, SR, wav, output_format="wav", bit_depth="float")
        write_stem(audio, SR, flac, output_format="flac", bit_depth="float")

        assert sf.info(str(wav)).subtype == "FLOAT"
        assert sf.info(str(flac)).subtype == "PCM_24"

    def test_hot_samples_stay_clipped_at_24_bit(self, tmp_path: Path) -> None:
        audio = np.full((2, 100), 1.5, dtype=np.float32)
        target = tmp_path / "loud24.wav"

        write_stem(audio, SR, target, bit_depth="24")

        decoded, _rate = sf.read(str(target), dtype="float64")
        assert float(np.max(decoded)) == pytest.approx(1.0, abs=1e-6)
        assert float(np.min(decoded)) == pytest.approx(1.0, abs=1e-6)


@pytest.mark.real_ml
class TestRealModel:
    """The real Demucs path: ``pytest -m real_ml`` with the ``ml`` extra.

    Deselected from the default run because it needs the extra and downloads
    ~80 MB of weights on first use.  The assertions are audio outcomes, not
    the adapter's own state: the stems are the model's, at the model's rate,
    and the file written from one decodes to that level.
    """

    def test_a_real_separation_writes_the_models_own_stem(self, tmp_path: Path) -> None:
        pytest.importorskip(
            "demucs", reason="the 'ml' extra is not installed (uv sync --extra ml)"
        )
        source = _wav(tmp_path / "song.wav", seconds=2.0)

        track = separate(str(source), device="cpu", stems=("vocals",))

        stem = track.stems["vocals"]
        assert track.sample_rate == MODEL_SAMPLE_RATE
        assert stem.shape == (2, 2 * MODEL_SAMPLE_RATE)
        assert stem.dtype == np.float32
        assert np.isfinite(stem).all()

        target = tmp_path / "vocals.wav"
        write_stem(stem, track.sample_rate, target)

        decoded = AudioSegment.from_wav(str(target))
        assert decoded.frame_rate == MODEL_SAMPLE_RATE
        assert decoded.channels == 2
        assert len(decoded) == pytest.approx(2000, abs=5)
        # A 440 Hz tone is not a vocal, so the model silences most of it.  The
        # assertion is that the written PCM carries the model's level, in both
        # directions: a lost stem would read as silence, and the source's own
        # level would mean the model never ran.
        expected_rms = float(np.sqrt(np.mean(np.square(stem, dtype=np.float64))))
        assert decoded.rms == pytest.approx(expected_rms * 32767, rel=0.02)
        source_rms = float(
            np.sqrt(
                np.mean(
                    np.square(
                        np.asarray(
                            AudioSegment.from_wav(str(source)).get_array_of_samples(),
                            dtype=np.float64,
                        )
                        / 32768.0
                    )
                )
            )
        )
        assert expected_rms < source_rms

    def test_a_real_six_stem_separation_writes_24_bit_flac(
        self, tmp_path: Path
    ) -> None:
        pytest.importorskip(
            "demucs", reason="the 'ml' extra is not installed (uv sync --extra ml)"
        )
        source = _wav(tmp_path / "song.wav", seconds=2.0)

        track = separate(
            str(source),
            model="htdemucs_6s",
            device="cpu",
            stems=("piano", "guitar"),
        )

        assert set(track.stems) == {"guitar", "piano"}
        assert track.sample_rate == MODEL_SAMPLE_RATE
        target = tmp_path / "piano.flac"
        write_stem(
            track.stems["piano"],
            track.sample_rate,
            target,
            output_format="flac",
            bit_depth="24",
        )
        info = sf.info(str(target))
        assert info.format == "FLAC"
        assert info.subtype == "PCM_24"
        assert info.samplerate == MODEL_SAMPLE_RATE
        assert info.frames == 2 * MODEL_SAMPLE_RATE
        decoded, _rate = sf.read(str(target), dtype="float64")
        assert np.isfinite(decoded).all()
        assert float(np.max(np.abs(decoded))) <= 1.0
