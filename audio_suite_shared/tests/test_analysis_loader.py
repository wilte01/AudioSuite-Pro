"""
test_analysis_loader.py
Pytest suite for audio_suite_shared.analysis_loader.

Covers:
  - load_analysis_audio   (nominal decode, duration cap, stereo downmix, dtype,
                          real generated audio, failure paths)
  - check_min_duration    (the too-short and non-positive-sample-rate guards)
  - rms_energy_db         (digital silence, empty signal, measured level)
  - is_effectively_silent (threshold behaviour on real signals)

``load_analysis_audio`` is a shared seam: key detection, BPM, tempo and mood
analysis all decode through it, so an untested branch here is an untested
branch in four tools at once.  The failure cases therefore assert the
*specific* exception type each caller already catches, and the success cases
assert measured properties (sample count, sample rate, channel downmix, peak
amplitude) rather than merely that a call happened.

Decoder-dependent behaviour is pinned by feeding the loader the exact array the
real decoder was observed to return, rather than by hoping a particular audio
backend fails in a particular way on a particular host.

Changed in 2.5.0: the transcode tests drive the shared resolver
(``analysis_loader.find_ffmpeg``) instead of ``analysis_loader.shutil.which``,
which no longer exists in the module (plan D-38).

Changed in 2.7.0: `TestDecodeOffset` locks the `offset` argument that both
decode paths honour, so an analyser can measure a later window of a long file
instead of decoding everything before it (D144).

Changed in 2.7.0: `TestSecondWindow` owns the "where is the middle sample"
arithmetic now that both BPM Analyzer and Key Detector re-sample a refused
file through it (D144, D156), so the two tools cannot drift apart.

Changed in 1.1.0: added fallback/decode and ffmpeg-transcode tests for
librosa_load_with_fallback().
Changed in 1.4.0: the failed-transcode contract is now a plain-language
AudioCodecError (the decoder's own text is misleading), and the error path is
locked to one console line with its traceback only in the DEBUG log.

Changed in 1.4.1: ``TestWarmAnalysisStack`` pins the once-only, thread-safe
warm-up, that a failure is logged and not retried, and that the warm-up body
really calls the onset/beat/chroma helpers it claims to (backlog P6).

Changed in 2.6.0: the native-rate test became two: the default decode is the
shared ``ANALYSIS_SAMPLE_RATE`` grid (the one every analyser's threshold was
calibrated on), and a file's own rate is returned only when ``sr=None`` is
asked for explicitly (PLAN D138).

Changed in 3.2.0: the skippable-error lock now reads the surviving engine (REC-5).
"""

from __future__ import annotations

import logging
import shutil
import threading
import time
import wave
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from audio_suite_shared import analysis_loader
from audio_suite_shared.analysis_loader import (
    ANALYSIS_SAMPLE_RATE,
    MIN_ANALYSIS_SECONDS,
    SILENCE_RMS_THRESHOLD,
    check_analysable,
    check_min_duration,
    check_not_silent,
    file_duration_seconds,
    is_effectively_silent,
    librosa_load_with_fallback,
    load_analysis_audio,
    rms_energy_db,
    second_window_offset,
    warm_analysis_stack,
)
from audio_suite_shared.exceptions import AudioAnalysisError, AudioCodecError

_SR = 22050


def _tone(seconds: float = 1.0, sr: int = _SR, freq: float = 220.0) -> np.ndarray:
    """A unit-amplitude sine; callers scale it as needed."""
    t = np.arange(int(seconds * sr), dtype=np.float64) / sr
    return np.sin(2.0 * np.pi * freq * t)


def _write_mono_wav(path: str, y: np.ndarray, sr: int = _SR) -> str:
    """Write a real 16-bit mono WAV and return its path."""
    pcm = (np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(pcm)
    return path


def _write_stereo_wav(
    path: str, left: np.ndarray, right: np.ndarray, sr: int = _SR
) -> str:
    """Write a real 16-bit stereo WAV by interleaving *left* and *right*."""
    interleaved = np.empty(2 * len(left), dtype=np.float64)
    interleaved[0::2] = left
    interleaved[1::2] = right
    pcm = (np.clip(interleaved, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    with wave.open(path, "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(pcm)
    return path


def _fake_librosa_load(monkeypatch: pytest.MonkeyPatch, y: np.ndarray, sr: int) -> None:
    """Pin ``librosa.load`` to the exact array/sample-rate pair under test.

    The degenerate decode branch is backend-dependent, not hypothetical:
    librosa ≤ 0.11's audioread fallback returns an empty signal with
    ``sr == 0`` on a corrupt container, while librosa ≥ 1.0 removed the
    fallback and raises soundfile's format error instead — the uv.lock pins
    both versions by Python version (0.11.0 on py<3.12, 1.0.0 on py≥3.12).
    Substituting the loader here (and pinning the raise branch via
    ``librosa.load`` itself elsewhere in this file) lets both branches be
    asserted identically everywhere instead of depending on the host's audio
    backend; batch-level callers assert only the reported-error outcome.
    """
    import librosa

    def _load(*args: object, **kwargs: object):
        return y.astype(np.float32), sr

    monkeypatch.setattr(librosa, "load", _load)


# ═════════════════════════════════════════════════════════════════════════════
# load_analysis_audio — nominal decode
# ═════════════════════════════════════════════════════════════════════════════


class TestLoadAnalysisAudioNominal:
    def test_decodes_a_real_file_and_reports_measured_properties(
        self, tmp_path
    ) -> None:
        path = _write_mono_wav(str(tmp_path / "tone.wav"), 0.5 * _tone(1.0))
        y, sr = load_analysis_audio(path)
        assert sr == _SR
        assert y.dtype == np.float64
        assert y.ndim == 1
        # Exact count, not "about" — a truncated window is the failure this
        # shared seam exists to prevent.
        assert len(y) == _SR
        assert np.max(np.abs(y)) == pytest.approx(0.5, abs=1.0e-4)
        assert not is_effectively_silent(y)

    def test_duration_cap_truncates_the_decoded_window(self, tmp_path) -> None:
        path = _write_mono_wav(str(tmp_path / "long.wav"), 0.5 * _tone(4.0))
        capped, _ = load_analysis_audio(path, max_duration=1)
        assert len(capped) == _SR
        full, _ = load_analysis_audio(path, max_duration=0)
        assert len(full) == 4 * _SR

    def test_stereo_input_is_downmixed_to_mono(self, tmp_path) -> None:
        """Two channels in, one channel out, at mono length.

        The two channels carry different frequencies, so an accidental
        "concatenate instead of downmix" would double the sample count; an
        accidental "pass channel 1 through" would show up in the spectrum.
        """
        path = _write_stereo_wav(
            str(tmp_path / "stereo.wav"),
            0.4 * _tone(1.0, freq=220.0),
            0.4 * _tone(1.0, freq=880.0),
        )
        y, sr = load_analysis_audio(path)
        assert sr == _SR
        assert y.ndim == 1
        assert len(y) == _SR
        assert np.max(np.abs(y)) > 0.25

    def test_default_rate_is_the_calibrated_analysis_rate(self, tmp_path) -> None:
        """A 44.1 kHz file is decoded on the calibrated grid, not its own rate.

        Every analyser's threshold was calibrated at ``ANALYSIS_SAMPLE_RATE``,
        so the default here must not follow the file (PLAN D138).
        """
        path = _write_mono_wav(
            str(tmp_path / "rate.wav"), 0.5 * _tone(1.0, sr=44100), sr=44100
        )
        y, sr = load_analysis_audio(path)
        assert sr == ANALYSIS_SAMPLE_RATE
        assert len(y) == ANALYSIS_SAMPLE_RATE

    def test_native_sample_rate_is_opt_in(self, tmp_path) -> None:
        """``sr=None`` still returns the file's own rate, but by request only."""
        path = _write_mono_wav(
            str(tmp_path / "rate.wav"), 0.5 * _tone(1.0, sr=16000), sr=16000
        )
        y, sr = load_analysis_audio(path, sr=None)
        assert sr == 16000
        assert len(y) == 16000

    def test_dsp_ready_dtype_is_float64(self, tmp_path) -> None:
        """Feature extraction accumulates in float64; a float32 return would
        reintroduce quantisation noise the loader exists to remove."""
        path = _write_mono_wav(str(tmp_path / "tone.wav"), 0.5 * _tone(1.0))
        y, _ = load_analysis_audio(path)
        assert y.dtype == np.dtype(np.float64)

    def test_min_seconds_override_accepts_a_shorter_signal(self, tmp_path) -> None:
        path = _write_mono_wav(str(tmp_path / "short.wav"), 0.5 * _tone(0.25))
        with pytest.raises(AudioAnalysisError):
            load_analysis_audio(path)
        y, sr = load_analysis_audio(path, min_seconds=0.2)
        assert len(y) == int(0.25 * _SR)
        assert sr == _SR

    def test_min_seconds_override_rejects_a_longer_signal(self, tmp_path) -> None:
        path = _write_mono_wav(str(tmp_path / "long.wav"), 0.5 * _tone(1.0))
        with pytest.raises(AudioAnalysisError):
            load_analysis_audio(path, min_seconds=5.0)


# ═════════════════════════════════════════════════════════════════════════════
# load_analysis_audio — failure paths (the types callers already catch)
# ═════════════════════════════════════════════════════════════════════════════


class TestLoadAnalysisAudioFailures:
    def test_missing_file_raises_audio_codec_error(self, tmp_path) -> None:
        with pytest.raises(AudioCodecError):
            load_analysis_audio(str(tmp_path / "does_not_exist.wav"))

    def test_empty_file_raises_audio_codec_error(self, tmp_path, monkeypatch) -> None:
        path = str(tmp_path / "empty.wav")
        open(path, "wb").close()
        # The empty file exists, so the FFmpeg fallback would otherwise run a
        # real transcode (host-dependent, slow). Stub it away to keep this a
        # pure unit test; the outcome (AudioCodecError) is unchanged because a
        # failed/absent transcode reports the shared decode error.
        monkeypatch.setattr(
            analysis_loader, "_transcode_via_ffmpeg", lambda *a, **k: None
        )
        with pytest.raises(AudioCodecError):
            load_analysis_audio(path)

    def test_decoder_exception_raises_audio_codec_error(
        self, tmp_path, monkeypatch
    ) -> None:
        """Whatever the backend raises, callers see the one declared type."""
        import librosa

        def _boom(*args: object, **kwargs: object):
            raise RuntimeError("backend exploded")

        monkeypatch.setattr(librosa, "load", _boom)
        with pytest.raises(AudioCodecError):
            load_analysis_audio(str(tmp_path / "any.flac"))

    def test_zero_rate_decode_raises_audio_analysis_error(
        self, tmp_path, monkeypatch
    ) -> None:
        """Regression: a corrupt container decodes to an empty signal at
        ``sr == 0``.  The too-short guard detected that correctly, then divided
        by zero formatting its own message, so every analysis tool received a
        ``ZeroDivisionError`` instead of the documented ``AudioAnalysisError``.
        """
        _fake_librosa_load(monkeypatch, np.zeros(0, dtype=np.float32), 0)
        with pytest.raises(AudioAnalysisError):
            load_analysis_audio(str(tmp_path / "broken.flac"))

    def test_negative_rate_decode_raises_audio_analysis_error(
        self, tmp_path, monkeypatch
    ) -> None:
        _fake_librosa_load(monkeypatch, np.zeros(0, dtype=np.float32), -1)
        with pytest.raises(AudioAnalysisError):
            load_analysis_audio(str(tmp_path / "broken.flac"))

    def test_short_decode_raises_audio_analysis_error(
        self, tmp_path, monkeypatch
    ) -> None:
        _fake_librosa_load(
            monkeypatch, np.zeros(int(MIN_ANALYSIS_SECONDS * _SR / 2), np.float32), _SR
        )
        with pytest.raises(AudioAnalysisError):
            load_analysis_audio(str(tmp_path / "stub.flac"))

    def test_silent_file_raises_audio_analysis_error(self, tmp_path) -> None:
        """A real, decodable, one-second silent file is refused.

        The decode is genuine (no mocking): silence satisfies the duration
        guard, so only the silence guard can stop it reaching an analysis
        engine — and a mode-aware engine would still return a confident mood.
        """
        path = _write_mono_wav(str(tmp_path / "silent.wav"), np.zeros(_SR))
        with pytest.raises(AudioAnalysisError) as excinfo:
            load_analysis_audio(path)
        assert "silent" in str(excinfo.value).lower()
        assert excinfo.value.context["rms_dbfs"] == -240.0

    def test_codec_error_chains_the_original_exception(self, tmp_path) -> None:
        """Callers log the causal chain, so ``__cause__`` must be preserved."""
        with pytest.raises(AudioCodecError) as excinfo:
            load_analysis_audio(str(tmp_path / "nope.wav"))
        assert excinfo.value.__cause__ is not None
        assert excinfo.value.context["file"] == str(tmp_path / "nope.wav")

    def test_decoder_failure_is_logged(self, tmp_path, caplog) -> None:
        with caplog.at_level("ERROR", logger=analysis_loader.logger.name):
            with pytest.raises(AudioCodecError):
                load_analysis_audio(str(tmp_path / "nope.wav"))
        assert any(
            "failed to decode" in record.message
            for record in caplog.records
            if record.name == analysis_loader.logger.name
        )

    def test_decode_failure_does_not_print_a_traceback(
        self, tmp_path, caplog, monkeypatch
    ) -> None:
        """A bad file is a per-file outcome, not a crash.

        The ERROR record must stand alone; the stack trace belongs in the
        DEBUG log, or every corrupt file floods the console with
        ``Traceback (most recent call last)`` lines the user cannot act on.
        """
        path = str(tmp_path / "empty.wav")
        open(path, "wb").close()
        monkeypatch.setattr(
            analysis_loader, "_transcode_via_ffmpeg", lambda *a, **k: None
        )
        caplog.set_level(logging.DEBUG, logger=analysis_loader.logger.name)
        with pytest.raises(AudioCodecError):
            load_analysis_audio(path)

        records = [r for r in caplog.records if r.name == analysis_loader.logger.name]
        errors = [r for r in records if r.levelno >= logging.ERROR]
        assert errors, "the failure must still be logged"
        assert all(r.exc_info is None for r in errors), (
            "an ERROR record carried a traceback; it belongs in the DEBUG log"
        )
        assert any(r.levelno == logging.DEBUG and r.exc_info for r in records), (
            "the causal chain must still reach the debug log"
        )

    def test_both_declared_failure_types_are_skippable_by_the_batch_tools(
        self,
    ) -> None:
        """The two types the loader raises are the two the batch engines treat
        as a skip rather than an error, so a bad file never aborts a run."""
        from mood_analyzer.core.file_processor import _SKIPPABLE_ANALYSIS_ERRORS

        assert AudioCodecError in _SKIPPABLE_ANALYSIS_ERRORS
        assert AudioAnalysisError in _SKIPPABLE_ANALYSIS_ERRORS


# ═════════════════════════════════════════════════════════════════════════════
# librosa_load_with_fallback — FFmpeg decode fallback (Sprint 1 / D11)
# ═════════════════════════════════════════════════════════════════════════════


class TestLibrosaLoadWithFallback:
    """The fallback must fire *only* when the direct decode raises.

    librosa (libsndfile) cannot read the Sprint-1 formats (WavPack, Monkey's
    Audio, Musepack, Speex, DSF), so those tools decode through a temporary
    FFmpeg-transcoded WAV instead of failing per file. The tricky contracts
    are the *negative* ones — never transcode a path that does not exist, and
    never let a failed/absent transcode mask the original decode error.
    """

    def test_direct_decode_is_used_when_librosa_succeeds(self, monkeypatch) -> None:
        import librosa

        expected = np.ones(1000, dtype=np.float32)
        monkeypatch.setattr(librosa, "load", lambda *a, **k: (expected, 22050))

        def _fail_fallback(*a: object, **k: object):
            raise AssertionError("fallback ran despite a successful direct decode")

        monkeypatch.setattr(analysis_loader, "_transcode_via_ffmpeg", _fail_fallback)

        y, sr = librosa_load_with_fallback("any.mp3", duration=5, mono=True)
        assert sr == 22050
        assert np.array_equal(y, expected)

    def test_falls_back_to_transcode_when_direct_decode_raises(
        self, monkeypatch, tmp_path
    ) -> None:
        import librosa

        path = str(tmp_path / "song.wv")
        Path(path).write_bytes(b"not really wavpack")

        def _boom(*a: object, **k: object):
            raise RuntimeError("nope")

        monkeypatch.setattr(librosa, "load", _boom)
        transcoded = (np.ones(2000, dtype=np.float32), 48000)
        monkeypatch.setattr(
            analysis_loader, "_transcode_via_ffmpeg", lambda *a, **k: transcoded
        )

        y, sr = librosa_load_with_fallback(path)
        assert sr == 48000
        assert np.array_equal(y, transcoded[0])

    def test_missing_file_reraises_without_transcoding(
        self, monkeypatch, tmp_path
    ) -> None:
        import librosa

        def _boom(*a: object, **k: object):
            raise FileNotFoundError("gone")

        monkeypatch.setattr(librosa, "load", _boom)

        def _fail_fallback(*a: object, **k: object):
            raise AssertionError("fallback ran for a non-existent path")

        monkeypatch.setattr(analysis_loader, "_transcode_via_ffmpeg", _fail_fallback)

        with pytest.raises(FileNotFoundError):
            librosa_load_with_fallback(str(tmp_path / "missing.wv"))

    def test_reports_the_shared_decode_error_when_transcode_unavailable(
        self, monkeypatch, tmp_path
    ) -> None:
        """A user sees a reason, not the decoder's own misleading text.

        libsndfile reports an unreadable container as "File does not exist or
        is not a regular file (possibly a pipe?)" even though the file is
        right there, so the loader substitutes its own sentence and keeps the
        decoder exception on ``__cause__`` for the log.
        """
        import librosa

        path = str(tmp_path / "song.wv")
        Path(path).write_bytes(b"not really wavpack")

        def _boom(*a: object, **k: object):
            raise RuntimeError("codec")

        monkeypatch.setattr(librosa, "load", _boom)
        monkeypatch.setattr(
            analysis_loader, "_transcode_via_ffmpeg", lambda *a, **k: None
        )

        with pytest.raises(AudioCodecError) as excinfo:
            librosa_load_with_fallback(path)
        message = str(excinfo.value)
        assert "song.wv" in message
        assert "corrupt" in message
        assert "File does not exist" not in message
        assert "codec" not in message  # the decoder's text stays in __cause__
        assert isinstance(excinfo.value.__cause__, RuntimeError)


class TestDecodeOffset:
    """A later window decodes without decoding the audio before it (D144).

    The BPM Analyzer's window length is a calibrated constant, so sampling the
    middle of a long track needs an offset rather than a longer decode.  The
    offset has to reach both decode paths, or a format that falls back to the
    FFmpeg transcode would silently be analysed from the start of the file.
    """

    def test_offset_reaches_the_decoder(self, monkeypatch) -> None:
        import librosa

        seen: dict[str, object] = {}

        def _load(path: str, **kwargs: object):
            seen.update(kwargs)
            return np.ones(1000, dtype=np.float32), 22050

        monkeypatch.setattr(librosa, "load", _load)

        librosa_load_with_fallback("any.mp3", duration=30, offset=12.5, mono=True)
        assert seen["offset"] == 12.5
        assert seen["duration"] == 30
        assert seen["mono"] is True

    def test_an_ordinary_decode_passes_no_offset(self, monkeypatch) -> None:
        """A zero offset stays out of the call, so existing decodes are unchanged."""
        import librosa

        seen: dict[str, object] = {}

        def _load(path: str, **kwargs: object):
            seen.update(kwargs)
            return np.ones(1000, dtype=np.float32), 22050

        monkeypatch.setattr(librosa, "load", _load)

        librosa_load_with_fallback("any.mp3", duration=30)
        assert "offset" not in seen

    def test_the_fallback_transcode_is_given_the_offset(
        self, monkeypatch, tmp_path
    ) -> None:
        import librosa

        path = str(tmp_path / "song.wv")
        Path(path).write_bytes(b"not really wavpack")

        def _boom(*a: object, **k: object):
            raise RuntimeError("nope")

        monkeypatch.setattr(librosa, "load", _boom)

        seen: dict[str, object] = {}

        def _fake_transcode(file_path: str, **kwargs: object):
            seen.update(kwargs)
            return np.ones(2000, dtype=np.float32), 48000

        monkeypatch.setattr(analysis_loader, "_transcode_via_ffmpeg", _fake_transcode)

        librosa_load_with_fallback(path, duration=30, offset=15.0)
        assert seen["offset"] == 15.0
        assert seen["duration"] == 30


class TestTranscodeViaFFmpeg:
    def test_returns_none_when_ffmpeg_is_absent(self, monkeypatch) -> None:
        monkeypatch.setattr(analysis_loader, "find_ffmpeg", lambda: None)
        assert analysis_loader._transcode_via_ffmpeg("song.wv") is None

    def test_builds_the_expected_ffmpeg_command_and_decodes(self, monkeypatch) -> None:
        import librosa

        monkeypatch.setattr(analysis_loader, "find_ffmpeg", lambda: "ffmpeg")
        recorded: dict[str, object] = {}

        def _fake_run(executable: str, args: list[str], **kwargs: object):
            recorded["exe"] = executable
            recorded["args"] = args
            return MagicMock()

        monkeypatch.setattr(analysis_loader, "run_secure_subprocess", _fake_run)
        expected = np.ones(500, dtype=np.float32)
        monkeypatch.setattr(librosa, "load", lambda *a, **k: (expected, 22050))

        result = analysis_loader._transcode_via_ffmpeg("in.wv", duration=3, mono=True)

        assert recorded["exe"] == "ffmpeg"
        args = recorded["args"]
        assert isinstance(args, list)
        assert args[:2] == ["-v", "error"]
        assert "-i" in args and "in.wv" in args
        # duration cap present only when positive
        assert args[args.index("-t") + 1] == "3"
        assert args[args.index("-ac") + 1] == "1"
        assert args[args.index("-f") + 1] == "wav"
        assert result is not None
        assert result[1] == 22050
        assert np.array_equal(result[0], expected)

    @pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")
    def test_real_decode_of_a_format_librosa_cannot_read(self) -> None:
        """End-to-end: a WavPack file that libsndfile rejects is still decoded."""
        fixture = (
            Path(__file__).resolve().parents[2] / "tests" / "data" / "silence-44-s.wv"
        )
        if not fixture.is_file():
            pytest.skip("WavPack fixture not present")
        # libsndfile cannot read WavPack, so this can only succeed via FFmpeg.
        y, sr = librosa_load_with_fallback(str(fixture))
        assert len(y) > 0
        assert sr > 0
        # The fixture is 3.7 s of (near) silence, so the shared loader's
        # silence guard refuses it.  Pinning that here keeps the fixture's two
        # properties -- runs through the FFmpeg fallback, is not analysable --
        # in one place instead of assuming load_analysis_audio accepts any
        # successfully decoded file.
        with pytest.raises(AudioAnalysisError) as excinfo:
            load_analysis_audio(str(fixture))
        assert "silent" in str(excinfo.value).lower()


# ═════════════════════════════════════════════════════════════════════════════
# check_min_duration
# ═════════════════════════════════════════════════════════════════════════════


class TestCheckMinDuration:
    def test_accepts_a_signal_at_exactly_the_minimum(self) -> None:
        sr = 100
        y = np.ones(int(MIN_ANALYSIS_SECONDS * sr), dtype=np.float64)
        check_min_duration(y, sr)

    def test_rejects_a_signal_one_sample_below_the_minimum(self) -> None:
        sr = 100
        y = np.ones(int(MIN_ANALYSIS_SECONDS * sr) - 1, dtype=np.float64)
        with pytest.raises(AudioAnalysisError):
            check_min_duration(y, sr)

    def test_zero_sample_rate_raises_audio_analysis_error_not_a_crash(self) -> None:
        """The regression itself, isolated from the decoder."""
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_min_duration(np.zeros(0, dtype=np.float64), 0)
        assert "too short" in str(excinfo.value)
        assert "0.00s" in str(excinfo.value)

    def test_negative_sample_rate_raises_audio_analysis_error(self) -> None:
        with pytest.raises(AudioAnalysisError):
            check_min_duration(np.zeros(10, dtype=np.float64), -1)

    def test_message_reports_the_measured_duration(self) -> None:
        sr = 100
        y = np.ones(10, dtype=np.float64)
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_min_duration(y, sr)
        assert "0.10s" in str(excinfo.value)
        assert excinfo.value.context["min_seconds"] == MIN_ANALYSIS_SECONDS

    def test_custom_min_seconds_is_carried_in_the_context(self) -> None:
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_min_duration(np.ones(10, dtype=np.float64), 100, min_seconds=3.5)
        assert excinfo.value.context["min_seconds"] == 3.5

    def test_returns_none_for_an_acceptable_signal(self) -> None:
        y = np.ones(int(MIN_ANALYSIS_SECONDS * _SR), dtype=np.float64)
        assert check_min_duration(y, _SR) is None


class TestCheckAnalysable:
    """The one guard every analysis decode path must call.

    It composes the duration and silence checks, so a tool that adopts it
    cannot end up with half the contract (the defect that let a silent file be
    tagged with a clamp-floor BPM).
    """

    def test_a_usable_tone_passes(self) -> None:
        assert check_analysable(0.5 * _tone(1.0), _SR) is None

    def test_duration_failure_still_reports_duration(self) -> None:
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_analysable(0.5 * _tone(0.2), _SR)
        assert "too short" in str(excinfo.value).lower()

    def test_a_right_length_silent_signal_is_rejected(self) -> None:
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_analysable(np.zeros(_SR, dtype=np.float64), _SR)
        assert "silent" in str(excinfo.value).lower()
        assert "nothing to analyse" in str(excinfo.value).lower()
        assert excinfo.value.context["rms_dbfs"] == -240.0

    def test_message_reports_the_measured_level(self) -> None:
        # A sine of amplitude 1e-4*sqrt(2) has RMS 1e-4 -> -80 dBFS.
        with pytest.raises(AudioAnalysisError) as excinfo:
            check_analysable((1.0e-4 * np.sqrt(2.0)) * _tone(1.0), _SR)
        assert "-80" in str(excinfo.value)
        assert excinfo.value.context["rms_dbfs"] == pytest.approx(-80.0, abs=0.1)

    def test_signal_just_over_the_threshold_passes(self) -> None:
        over = (SILENCE_RMS_THRESHOLD * 1.1 * np.sqrt(2.0)) * _tone(1.0)
        assert check_analysable(over, _SR) is None

    def test_check_not_silent_is_the_silence_half_only(self) -> None:
        """Short but audible audio passes ``check_not_silent``: duration is
        ``check_min_duration``'s job, so the two halves stay separable."""
        assert check_not_silent(0.5 * _tone(0.05)) is None
        with pytest.raises(AudioAnalysisError):
            check_not_silent(np.zeros(100, dtype=np.float64))


# ═════════════════════════════════════════════════════════════════════════════
# rms_energy_db / is_effectively_silent
# ═════════════════════════════════════════════════════════════════════════════


class TestRmsEnergyDb:
    def test_half_amplitude_sine_measures_the_analytic_level(self) -> None:
        # RMS of a 0.5-amplitude sine is 0.5/sqrt(2) -> -9.03 dBFS.
        y = 0.5 * _tone(1.0)
        assert rms_energy_db(y) == pytest.approx(-9.03, abs=0.01)

    def test_measured_rms_matches_the_definition(self) -> None:
        y = np.full(1000, 0.25, dtype=np.float64)
        assert rms_energy_db(y) == pytest.approx(20.0 * np.log10(0.25))

    def test_empty_signal_returns_the_epsilon_floor(self) -> None:
        assert rms_energy_db(np.zeros(0, dtype=np.float64)) == -240.0

    def test_digital_silence_returns_the_epsilon_floor(self) -> None:
        assert rms_energy_db(np.zeros(1000, dtype=np.float64)) == -240.0

    def test_halving_the_amplitude_costs_six_db(self) -> None:
        loud = _tone(1.0)
        quiet = loud * 0.5
        assert rms_energy_db(loud) - rms_energy_db(quiet) == pytest.approx(
            6.02, abs=0.01
        )


class TestIsEffectivelySilent:
    def test_threshold_constant_is_the_documented_minus_sixty_dbfs(self) -> None:
        assert 20.0 * np.log10(SILENCE_RMS_THRESHOLD) == pytest.approx(-60.0)

    def test_digital_silence_is_silent(self) -> None:
        assert is_effectively_silent(np.zeros(1000, dtype=np.float64)) is True

    def test_a_usable_tone_is_not_silent(self) -> None:
        assert is_effectively_silent(0.5 * _tone(1.0)) is False

    def test_a_quiet_but_audible_signal_is_not_silent(self) -> None:
        """The check is global RMS, not per-window, so sparse loud material
        survives — far below typical music, but above the threshold."""
        assert is_effectively_silent(0.05 * _tone(1.0)) is False

    def test_a_signal_just_under_the_threshold_is_silent(self) -> None:
        # A sine of amplitude A has RMS A/sqrt(2), so scale by sqrt(2) to land
        # at a chosen RMS rather than assuming amplitude == RMS.
        under = (SILENCE_RMS_THRESHOLD * 0.9 * np.sqrt(2.0)) * _tone(1.0)
        assert rms_energy_db(under) < 20.0 * np.log10(SILENCE_RMS_THRESHOLD)
        assert is_effectively_silent(under) is True

    def test_a_signal_just_over_the_threshold_is_not_silent(self) -> None:
        over = (SILENCE_RMS_THRESHOLD * 1.1 * np.sqrt(2.0)) * _tone(1.0)
        assert rms_energy_db(over) > 20.0 * np.log10(SILENCE_RMS_THRESHOLD)
        assert is_effectively_silent(over) is False

    def test_a_real_loaded_file_is_not_silent(self, tmp_path) -> None:
        y, _ = load_analysis_audio(
            _write_mono_wav(str(tmp_path / "t.wav"), 0.5 * _tone(1.0))
        )
        assert is_effectively_silent(y) is False


# ═════════════════════════════════════════════════════════════════════════════
# Golden-vector measurement (plan iteration 5, item F1 / audit #19)
# ═════════════════════════════════════════════════════════════════════════════
# The pre-existing classes above already assert measured properties on real
# files, so the loader's nominal/failure/threshold contract needs no
# duplication.  The one vector item F1 names explicitly -- "white noise with a
# known RMS feeding the energy features" -- was missing: every existing RMS
# test works on an in-memory sine or a tone file, so nothing pinned that a
# *known-level broadband* signal keeps its level through the real
# encode/decode round trip, which is the seam that would silently rescale or
# clip every downstream analysis.
#
# Tolerance provenance (recorded in the Completion Log): the band is derived
# from the 16-bit grid, not fitted to output.  Writing with `.astype("<i2")`
# truncates toward zero rather than rounding, so every generated file carries
# a systematic half-LSB magnitude shrink of `step / 2` on top of the ordinary
# `step / sqrt(12)` quantisation noise; the decoder then rescales by
# 32767/32768.  The bound below is the sum of those terms, rounded up, and it
# is ~0.65 LSB -- tight enough that any real rescale (2% is 0.17 dB, three
# orders of magnitude above the band) cannot hide inside it.
_NOISE_RMS_VECTORS: tuple[float, ...] = (0.2, 0.05, 0.01)
_QUANT_STEP = 1.0 / 32767.0
_LEVEL_ABS_TOLERANCE = 0.5 * _QUANT_STEP + _QUANT_STEP / np.sqrt(12.0) + _QUANT_STEP


def _db_tolerance(constructed_rms: float) -> float:
    """The level band above, expressed in dB for a given signal level."""
    return 20.0 * np.log10(1.0 + _LEVEL_ABS_TOLERANCE / constructed_rms)


def _seeded_noise_at_rms(rms: float, seed: int = 12345) -> np.ndarray:
    """Seeded white noise rescaled to an exact RMS, well below full scale.

    The scale matters: a Gaussian's peaks exceed its RMS by several sigma, so
    a noise fixture built near RMS 0.5 would clip on encode and the measured
    level would no longer be the constructed one.
    """
    generator = np.random.default_rng(seed)
    noise = generator.standard_normal(int(_SR * 2.0))
    noise = noise / np.sqrt(np.mean(np.square(noise)))
    return (noise * rms).astype(np.float64)


class TestGoldenVectorMeasuredLevelFidelity:
    """A known-RMS broadband signal keeps its level through a real file."""

    @pytest.mark.parametrize("constructed_rms", _NOISE_RMS_VECTORS)
    def test_noise_rms_survives_the_encode_decode_round_trip(
        self, tmp_path, constructed_rms: float
    ) -> None:
        source = _seeded_noise_at_rms(constructed_rms)
        path = _write_mono_wav(str(tmp_path / "noise.wav"), source)
        decoded, _ = load_analysis_audio(path)
        measured_rms = float(np.sqrt(np.mean(np.square(decoded))))
        assert measured_rms == pytest.approx(
            constructed_rms, abs=_LEVEL_ABS_TOLERANCE
        ), (
            f"level shifted by {measured_rms - constructed_rms:+.2e} across a "
            f"16-bit round trip (band {_LEVEL_ABS_TOLERANCE:.2e})"
        )

    @pytest.mark.parametrize("constructed_rms", _NOISE_RMS_VECTORS)
    def test_energy_db_matches_the_analytic_value(
        self, tmp_path, constructed_rms: float
    ) -> None:
        """A level that survives intact must also report the documented dB,
        against 20*log10(RMS) widened by the derived level band."""
        path = _write_mono_wav(
            str(tmp_path / "noise.wav"), _seeded_noise_at_rms(constructed_rms)
        )
        decoded, _ = load_analysis_audio(path)
        measured_db = rms_energy_db(decoded)
        analytic_db = 20.0 * np.log10(constructed_rms)
        assert measured_db == pytest.approx(
            analytic_db, abs=_db_tolerance(constructed_rms)
        ), (
            f"RMS {constructed_rms}: reported {measured_db:.5f} dB vs analytic "
            f"{analytic_db:.5f} dB (band {_db_tolerance(constructed_rms):.5f} dB)"
        )

    def test_relative_level_survives_to_within_two_thousandths(self, tmp_path) -> None:
        """A scale-invariant statement of the same property: halving the
        constructed RMS must halve the measured RMS."""
        ratios = []
        for constructed_rms in (0.2, 0.1):
            path = _write_mono_wav(
                str(tmp_path / f"r{constructed_rms}.wav"),
                _seeded_noise_at_rms(constructed_rms),
            )
            decoded, _ = load_analysis_audio(path)
            ratios.append(float(np.sqrt(np.mean(np.square(decoded)))) / constructed_rms)
        assert ratios[0] == pytest.approx(ratios[1], rel=2.0e-3)

    def test_silence_classification_agrees_across_the_vector_ladder(
        self, tmp_path
    ) -> None:
        """Every level in the ladder is above the -60 dBFS guard, so the
        loader must not classify any of them as silent -- the guard is
        about unusable audio, not quiet audio."""
        for constructed_rms in _NOISE_RMS_VECTORS:
            path = _write_mono_wav(
                str(tmp_path / f"n{constructed_rms}.wav"),
                _seeded_noise_at_rms(constructed_rms),
            )
            decoded, _ = load_analysis_audio(path)
            assert is_effectively_silent(decoded) is False, (
                f"RMS {constructed_rms} ({rms_energy_db(decoded):.1f} dB) was "
                f"misclassified as silent"
            )

    def test_the_round_trip_is_bit_reproducible(self, tmp_path) -> None:
        """Same seed, same file bytes: the decoded array must be identical,
        which is what makes every downstream vector reproducible."""
        first = _write_mono_wav(str(tmp_path / "a.wav"), _seeded_noise_at_rms(0.05))
        second = _write_mono_wav(str(tmp_path / "b.wav"), _seeded_noise_at_rms(0.05))
        decoded_a, sr_a = load_analysis_audio(first)
        decoded_b, sr_b = load_analysis_audio(second)
        assert sr_a == sr_b
        assert np.array_equal(decoded_a, decoded_b)


class TestWarmAnalysisStack:
    """librosa's lazy numba kernels must compile once, not once per worker.

    P6: a cold 8-thread batch spent 11.3 s in the *first* call of every worker
    because numba compiles a signature per thread and the threads contend for
    the compile lock.  The pool got slower going from 4 to 8 workers.
    """

    @pytest.fixture(autouse=True)
    def _reset_warm_state(self) -> None:
        """Start each test from "not warmed", and leave the suite warmed."""
        analysis_loader._warm_up_done = False
        yield
        analysis_loader._warm_up_done = False

    def test_concurrent_callers_run_the_warm_up_once(self, monkeypatch) -> None:
        calls: list[int] = []
        lock = threading.Lock()

        def counting_warm_up() -> None:
            # Sleep so the threads really overlap: without the lock's second
            # check they would each enter the body (the defect being locked out).
            time.sleep(0.05)
            with lock:
                calls.append(1)

        monkeypatch.setattr(analysis_loader, "_run_warm_up", counting_warm_up)
        threads = [threading.Thread(target=warm_analysis_stack) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert len(calls) == 1

    def test_a_second_call_does_not_warm_again(self, monkeypatch) -> None:
        calls: list[int] = []
        monkeypatch.setattr(analysis_loader, "_run_warm_up", lambda: calls.append(1))

        warm_analysis_stack()
        warm_analysis_stack()
        warm_analysis_stack()

        assert calls == [1]

    def test_a_failed_warm_up_is_not_raised_and_is_not_retried(
        self, monkeypatch, caplog
    ) -> None:
        """An optimisation must never fail a batch — but it must not re-pay either."""
        calls: list[int] = []

        def exploding_warm_up() -> None:
            calls.append(1)
            raise RuntimeError("numba unavailable")

        monkeypatch.setattr(analysis_loader, "_run_warm_up", exploding_warm_up)

        with caplog.at_level(logging.DEBUG, logger=analysis_loader.logger.name):
            warm_analysis_stack()
            warm_analysis_stack()

        assert calls == [1]
        assert "warm-up failed" in caplog.text

    def test_the_real_warm_up_exercises_the_analysis_calls(self, monkeypatch) -> None:
        """The body must run librosa's chain, not just set the flag.

        The P6 defect only went away once the warm-up covered onset *and* beat
        tracking on a music-like signal; a warm-up that skipped the beat tracker
        still left the compile to the first worker.
        """
        seen: list[str] = []

        import librosa

        def record(owner: object, name: str, label: str) -> None:
            original = getattr(owner, name)

            def wrapper(*args, **kwargs):
                seen.append(label)
                return original(*args, **kwargs)

            monkeypatch.setattr(owner, name, wrapper)

        record(librosa.onset, "onset_strength", "onset_strength")
        record(librosa.beat, "beat_track", "beat_track")
        record(librosa.feature, "chroma_cqt", "chroma_cqt")

        warm_analysis_stack()

        assert {"onset_strength", "beat_track", "chroma_cqt"} <= set(seen)
        assert analysis_loader._warm_up_done is True


class TestSecondWindow:
    """Where a refused file's second sample is taken from (D144, D156).

    BPM Analyzer and Key Detector both re-sample a file their first window
    refused, through these two helpers, so the arithmetic and the two-window
    minimum are pinned once rather than per tool.  The rule is the same for
    both: the sample moves to the middle of the track, never to a shorter
    window, because each tool's floor was measured at its full length.
    """

    @pytest.mark.parametrize(
        ("total", "window", "expected"),
        [
            (45.0, 30, None),
            (59.9, 30, None),
            (90.0, 30, 30.0),
            (312.9, 30, pytest.approx(141.45)),
            (300.0, 0, None),
            (180.0, 90, 45.0),
            (90.0, 90, None),
        ],
    )
    def test_the_second_window_is_centred_and_needs_two_windows(
        self, total: float, window: int, expected: float | None
    ) -> None:
        assert second_window_offset(total, window) == expected

    def test_an_unknown_duration_offers_no_second_window(self) -> None:
        """A header the parser cannot read falls back to the single window."""
        assert second_window_offset(None, 30) is None

    def test_a_real_file_reports_its_header_duration(self, tmp_path: Path) -> None:
        """The duration comes from the header, not from the capped decode."""
        path = tmp_path / "one_second.wav"
        samples = (_tone(seconds=1.0) * 32767.0).astype(np.int16)
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(_SR)
            handle.writeframes(samples.tobytes())

        assert file_duration_seconds(str(path)) == pytest.approx(1.0, abs=0.02)

    def test_an_unreadable_file_reports_no_duration(self, tmp_path: Path) -> None:
        """Best-effort: a file the parser cannot read simply gets no retry."""
        assert file_duration_seconds(str(tmp_path / "missing.wav")) is None
