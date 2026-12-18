"""Tests for the Waveform Editor's WAV/FLAC and shared-loader audio I/O.

Changed in 3.6.0: new tests for the Waveform Editor audio I/O (WP-1).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from audio_suite_shared.exceptions import AudioCodecError
from audio_suite_shared.waveform_edits import EditError
from waveform_editor.core.audio_io import (
    load_audio,
    resolve_subtype,
    write_audio,
)


def _tone(frames: int = 800, channels: int = 1) -> np.ndarray:
    t = np.arange(frames, dtype=np.float64) / 8000.0
    mono = 0.4 * np.sin(2.0 * np.pi * 440.0 * t)
    return np.tile(mono, (channels, 1))


class TestResolveSubtype:
    @pytest.mark.parametrize(
        ("fmt", "source", "expected"),
        [
            ("WAV", "PCM_24", "PCM_24"),
            ("WAV", "FLOAT", "FLOAT"),
            ("WAV", "PCM_S8", "PCM_16"),
            ("WAV", None, "PCM_16"),
            ("FLAC", "PCM_24", "PCM_24"),
            ("FLAC", "PCM_16", "PCM_16"),
            ("FLAC", "FLOAT", "PCM_16"),
            ("flac", "PCM_24", "PCM_24"),
        ],
    )
    def test_preserves_supported_subtypes(
        self, fmt: str, source: str | None, expected: str
    ) -> None:
        assert resolve_subtype(fmt, source) == expected

    def test_unknown_format_fails(self) -> None:
        with pytest.raises(EditError, match="Unsupported output format"):
            resolve_subtype("mp3", None)


class TestLoadAndWrite:
    def test_wav_round_trip_keeps_rate_depth_and_channels(self, tmp_path: Path) -> None:
        source = tmp_path / "tone.wav"
        tone = _tone(800, channels=2)
        sf.write(str(source), tone.T, 8000, format="WAV", subtype="PCM_24")
        loaded = load_audio(source)
        assert loaded.sample_rate == 8000
        assert loaded.subtype == "PCM_24"
        assert loaded.container == "WAV"
        assert loaded.audio.shape == (2, 800)
        assert np.allclose(loaded.audio, tone, atol=1e-4)

        destination = tmp_path / "copy.wav"
        write_audio(
            destination,
            loaded.audio,
            8000,
            fmt="wav",
            subtype=loaded.subtype,
        )
        info = sf.info(str(destination))
        assert info.subtype == "PCM_24"
        assert info.samplerate == 8000
        assert info.channels == 2

    def test_flac_round_trip_keeps_24_bit_depth(self, tmp_path: Path) -> None:
        source = tmp_path / "tone.flac"
        tone = _tone(800)
        sf.write(str(source), tone.T, 8000, format="FLAC", subtype="PCM_24")
        loaded = load_audio(source)
        assert loaded.container == "FLAC"
        assert loaded.subtype == "PCM_24"
        destination = tmp_path / "copy.flac"
        write_audio(destination, loaded.audio, 8000, fmt="flac", subtype="PCM_24")
        assert sf.info(str(destination)).subtype == "PCM_24"

    def test_write_clips_pcm_to_full_scale(self, tmp_path: Path) -> None:
        destination = tmp_path / "hot.wav"
        hot = np.array([[0.0, 2.0, -2.0]], dtype=np.float64)
        write_audio(destination, hot, 8000, fmt="WAV", subtype="PCM_16")
        data, _rate = sf.read(str(destination), dtype="float64")
        assert np.max(np.abs(data)) <= 1.0
        assert data[1] == pytest.approx(1.0, abs=1e-4)
        assert data[2] == pytest.approx(-1.0, abs=1e-4)

    def test_write_float_wav_keeps_peak_above_full_scale(self, tmp_path: Path) -> None:
        destination = tmp_path / "float.wav"
        hot = np.array([[0.0, 1.5]], dtype=np.float64)
        write_audio(destination, hot, 8000, fmt="WAV", subtype="FLOAT")
        assert sf.info(str(destination)).subtype == "FLOAT"
        data, _rate = sf.read(str(destination), dtype="float64")
        assert data[1] == pytest.approx(1.5, abs=1e-4)

    def test_write_rejects_bad_buffer_and_format(self, tmp_path: Path) -> None:
        with pytest.raises(EditError, match="channels, samples"):
            write_audio(tmp_path / "x.wav", np.zeros(3), 8000, fmt="WAV")
        with pytest.raises(EditError, match="finite"):
            write_audio(
                tmp_path / "x.wav",
                np.array([[np.nan]]),
                8000,
                fmt="WAV",
            )
        with pytest.raises(EditError, match="Unsupported output format"):
            write_audio(tmp_path / "x.mp3", np.zeros((1, 4)), 8000, fmt="MP3")

    def test_missing_file_raises_oserror(self, tmp_path: Path) -> None:
        with pytest.raises(OSError, match="does not exist"):
            load_audio(tmp_path / "missing.wav")

    def test_corrupt_file_raises_edit_error(self, tmp_path: Path) -> None:
        bad = tmp_path / "broken.wav"
        bad.write_bytes(b"not an audio file")
        with pytest.raises(EditError):
            load_audio(bad)

    def test_other_container_uses_shared_loader(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "track.mp3"
        source.write_bytes(b"not really an mp3")
        called: dict[str, object] = {}

        def _fake_loader(
            file_path: str,
            *,
            duration: int = 0,
            mono: bool = True,
            sr: int | None = None,
            offset: float = 0.0,
        ) -> tuple[np.ndarray, int]:
            called["path"] = file_path
            called["mono"] = mono
            called["sr"] = sr
            return np.array([0.1, 0.2, 0.3], dtype=np.float32), 44100

        monkeypatch.setattr(
            "waveform_editor.core.audio_io.librosa_load_with_fallback",
            _fake_loader,
        )
        loaded = load_audio(source)
        assert called == {"path": str(source), "mono": False, "sr": None}
        assert loaded.sample_rate == 44100
        assert loaded.audio.shape == (1, 3)
        assert loaded.subtype is None
        assert loaded.container == ""

    def test_other_container_stereo_shape(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "track.ogg"
        source.write_bytes(b"fake")

        def _fake_loader(
            file_path: str,
            *,
            duration: int = 0,
            mono: bool = True,
            sr: int | None = None,
            offset: float = 0.0,
        ) -> tuple[np.ndarray, int]:
            del file_path, duration, mono, sr, offset
            return np.zeros((2, 5), dtype=np.float32), 48000

        monkeypatch.setattr(
            "waveform_editor.core.audio_io.librosa_load_with_fallback",
            _fake_loader,
        )
        loaded = load_audio(source)
        assert loaded.audio.shape == (2, 5)
        assert loaded.sample_rate == 48000

    def test_shared_loader_failure_is_wrapped(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "track.ogg"
        source.write_bytes(b"fake")

        def _fail(*_args: object, **_kwargs: object) -> tuple[np.ndarray, int]:
            raise AudioCodecError("Could not decode 'track.ogg'.")

        monkeypatch.setattr(
            "waveform_editor.core.audio_io.librosa_load_with_fallback", _fail
        )
        with pytest.raises(EditError, match="Could not decode"):
            load_audio(source)

    def test_shared_loader_empty_signal_is_wrapped(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "track.ogg"
        source.write_bytes(b"fake")

        def _empty(*_args: object, **_kwargs: object) -> tuple[np.ndarray, int]:
            return np.zeros((0,), dtype=np.float32), 44100

        monkeypatch.setattr(
            "waveform_editor.core.audio_io.librosa_load_with_fallback", _empty
        )
        with pytest.raises(EditError, match="contains no audio frames"):
            load_audio(source)

    def test_empty_wav_is_refused(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "empty.wav"
        sf.write(str(source), np.zeros((0, 1)), 8000, format="WAV")

        def _empty(*_args: object, **_kwargs: object) -> tuple[np.ndarray, int]:
            return np.zeros((0,), dtype=np.float32), 44100

        monkeypatch.setattr(
            "waveform_editor.core.audio_io.librosa_load_with_fallback", _empty
        )
        with pytest.raises(EditError):
            load_audio(source)
