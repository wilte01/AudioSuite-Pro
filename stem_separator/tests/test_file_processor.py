"""Tests for ``stem_separator.core.file_processor``.

A stem separation is one of the suite's most expensive operations, so the
tests drive the real processor with the model seam patched and assert the files
that land on disk: how many, where, at what level, and that a dry run wrote
none of them.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 2.9.0: this file's first change in the window that opened at
c50e533; the per-file note lock names that window 2.9.0, and the 2.9.1
note below records what changed.

Changed in 2.9.1: the empty-directory case expects the reported abort
instead of a completion with zeroes.

Changed in 3.2.0: the scan scope is the caller's, the report states which
scope ran, and a two-level tree is covered.

Changed in 3.7.0: covers the six-stem model and its subsets, 24-bit FLAC and
WAV (and the mix) decoded through soundfile, source bit depth and source
sample rate, two-stem output with its reported gain (including a resampled
peak that overshoots and is scaled again), and a dry run with the source
options writing nothing (WP-6).
"""

from __future__ import annotations

import logging
from pathlib import Path
from queue import Queue
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
import soundfile as sf
from pydub import AudioSegment

from audio_suite_shared.exceptions import (
    AudioFormatError,
    AudioMissingDependencyError,
)
from stem_separator.core import demucs_engine, file_processor
from stem_separator.core.demucs_engine import build_two_stem, resample_audio
from stem_separator.core.models import (
    MIX_FILENAME,
    MODEL_SAMPLE_RATE,
    SIX_STEM_NAMES,
    STEM_NAMES,
    SeparatedTrack,
    StemSeparationParams,
)

SR = MODEL_SAMPLE_RATE
SAMPLES = SR // 4


def _source(path: Path, seconds: float = 0.25) -> Path:
    """Write a short stereo WAV the processor can discover."""
    path.parent.mkdir(parents=True, exist_ok=True)
    AudioSegment.silent(duration=int(seconds * 1000), frame_rate=SR).export(
        str(path), format="wav"
    )
    return path


def _track(
    *, amplitude: float = 0.1, names: tuple[str, ...] = STEM_NAMES
) -> SeparatedTrack:
    """Return one distinguishable stem per name."""
    return SeparatedTrack(
        sample_rate=SR,
        stems={
            name: np.full((2, SAMPLES), amplitude * (index + 1), dtype=np.float32)
            for index, name in enumerate(names)
        },
    )


def _run(
    directory: Path,
    params: StemSeparationParams,
    *,
    patch_model: bool = True,
    patch_require: bool = True,
    recursive: bool | None = None,
    track: SeparatedTrack | None = None,
    separate_impl: Any = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """Drive the real processor and return completion, progress and errors.

    ``patch_require=False`` leaves ``require_demucs`` alone so a test can prove
    the dry-run path never needs it, or supply its own failing stand-in.
    """
    completions: list[dict[str, Any]] = []
    progress: list[dict[str, Any]] = []
    errors: list[str] = []

    slots = [MagicMock() for _ in range(file_processor.MAX_WORKERS)]
    queue: Queue[int] = Queue()
    for index in range(file_processor.MAX_WORKERS):
        queue.put(index)

    def _on_complete(**kwargs: Any) -> None:
        completions.append(kwargs)

    def _on_progress(**kwargs: Any) -> None:
        progress.append(kwargs)

    with pytest.MonkeyPatch.context() as patch:
        if patch_require:
            patch.setattr(demucs_engine, "require_demucs", lambda: None)
        if patch_model:
            if separate_impl is not None:
                patch.setattr(file_processor, "separate", separate_impl)
            else:
                result = track if track is not None else _track()
                patch.setattr(file_processor, "separate", lambda *_a, **_k: result)
        file_processor.run_stem_separation(
            str(directory),
            params,
            slots,
            queue,
            _on_progress,
            _on_complete,
            errors.append,
            recursive=recursive,
        )

    return completions[0], progress, errors


class TestDryRun:
    """A dry run reports the plan and writes nothing."""

    def test_no_stem_folder_is_created(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, progress, _errors = _run(
            tmp_path,
            StemSeparationParams(output_dir=str(out), dry_run=True),
            patch_model=False,
            patch_require=False,
        )

        assert completion["total"] == 1
        assert completion["separated"] == 1
        assert completion["files_written"] == 0
        assert out.is_dir(), "the output root is created so the run can check it"
        assert not (out / "song").exists(), "a dry run created a stem folder"
        assert progress and "would write 4 stems" in progress[0]["display_text"]

    def test_dry_run_does_not_need_demucs(self, tmp_path: Path) -> None:
        """The report must work on a machine without the ML extra."""
        _source(tmp_path / "song.wav")

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                demucs_engine,
                "require_demucs",
                lambda: pytest.fail("a dry run required the model"),
            )
            completion, _progress, _errors = _run(
                tmp_path,
                StemSeparationParams(output_dir=str(tmp_path / "out"), dry_run=True),
                patch_model=False,
                patch_require=False,
            )

        assert completion["separated"] == 1


class TestLiveRun:
    """The written stems are the model's output, at the declared level."""

    def test_every_selected_stem_and_the_mix_are_written(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, progress, errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                write_mix=True,
            ),
        )

        folder = out / "song"
        for stem in STEM_NAMES:
            assert (folder / f"{stem}.wav").is_file(), stem
        assert (folder / MIX_FILENAME).is_file()
        assert completion["separated"] == 1
        assert completion["files_written"] == 5
        assert completion["device"] == "CPU"
        assert progress[0]["display_text"].startswith("[SEPARATED]")
        assert not errors

        vocals = AudioSegment.from_wav(str(folder / "vocals.wav"))
        assert vocals.frame_rate == SR
        assert len(vocals) == pytest.approx(SAMPLES / SR * 1000, abs=2)
        # 0.1 amplitude at 16-bit, decoded back: the level is the model's.
        assert vocals.rms == pytest.approx(0.1 * 32767, rel=0.01)

        mixed = AudioSegment.from_wav(str(folder / MIX_FILENAME))
        # 0.1 + 0.2 + 0.3 + 0.4 = 1.0, clipped at full scale.
        assert mixed.rms == pytest.approx(32767, rel=0.001)

    def test_a_subset_is_written_without_a_mix(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                stems=("vocals", "bass"),
            ),
        )

        assert sorted(p.name for p in (out / "song").iterdir()) == [
            "bass.wav",
            "vocals.wav",
        ]
        assert completion["files_written"] == 2

    def test_two_sources_with_one_stem_name_do_not_overwrite(
        self, tmp_path: Path
    ) -> None:
        """song.wav and song.mp3 both target out/song; the second is skipped."""
        _source(tmp_path / "song.wav")
        (tmp_path / "song.mp3").write_bytes(b"")
        out = tmp_path / "out"

        completion, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(output_dir=str(out), device="cpu"),
        )

        assert completion["separated"] == 1
        assert completion["skipped"] == 1
        assert completion["processed"] == 2
        assert sorted(p.name for p in (out / "song").iterdir()) == [
            "bass.wav",
            "drums.wav",
            "other.wav",
            "vocals.wav",
        ]

    def test_a_failing_file_is_an_error_and_writes_nothing(
        self, tmp_path: Path
    ) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(demucs_engine, "require_demucs", lambda: None)
            patch.setattr(
                file_processor,
                "separate",
                MagicMock(side_effect=RuntimeError("model exploded")),
            )
            completion, progress, _errors = _run(
                tmp_path,
                StemSeparationParams(output_dir=str(out), device="cpu"),
                patch_model=False,
            )

        assert completion["errors"] == 1
        assert completion["separated"] == 0
        assert not (out / "song").exists()
        assert progress[0]["display_text"].startswith("[ERROR]")


class TestSixStemMode:
    """htdemucs_6s writes all six stems or only the subset selected."""

    def test_a_six_stem_model_writes_six_stems(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"
        track = _track(names=SIX_STEM_NAMES)

        completion, _progress, errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out), device="cpu", model="htdemucs_6s"
            ),
            track=track,
        )

        folder = out / "song"
        assert sorted(p.name for p in folder.iterdir()) == [
            f"{stem}.wav" for stem in sorted(SIX_STEM_NAMES)
        ]
        assert completion["files_written"] == 6
        assert not errors
        for name in ("guitar", "piano"):
            decoded, rate = sf.read(str(folder / f"{name}.wav"), dtype="float64")
            assert rate == SR
            assert decoded.shape == (SAMPLES, 2)
            assert float(np.sqrt(np.mean(np.square(decoded)))) == pytest.approx(
                track.stems[name][0, 0], rel=0.01
            )

    def test_a_six_stem_subset_writes_only_those_stems(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                model="htdemucs_6s",
                stems=("piano", "guitar"),
            ),
            track=_track(names=SIX_STEM_NAMES),
        )

        assert sorted(p.name for p in (out / "song").iterdir()) == [
            "guitar.wav",
            "piano.wav",
        ]
        assert completion["files_written"] == 2

    def test_the_dry_run_plan_lists_all_six_stems(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, progress, _errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out), model="htdemucs_6s", dry_run=True
            ),
            patch_model=False,
            patch_require=False,
        )

        assert completion["files_written"] == 0
        assert "would write 6 stems" in progress[0]["display_text"]
        assert not (out / "song").exists()


class TestOutputFormats:
    """24-bit FLAC/WAV decode at the declared depth; source options follow input."""

    def test_24_bit_flac_and_mix_decode_at_the_declared_depth(
        self, tmp_path: Path
    ) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        completion, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                write_mix=True,
                output_format="flac",
                bit_depth="24",
            ),
            track=_track(amplitude=0.05),
        )

        folder = out / "song"
        assert sorted(p.name for p in folder.iterdir()) == sorted(
            [f"{stem}.flac" for stem in STEM_NAMES] + ["mix.flac"]
        )
        assert completion["files_written"] == 5
        for name, amplitude in (("vocals", 0.05), ("other", 0.2), ("mix", 0.5)):
            info = sf.info(str(folder / f"{name}.flac"))
            assert info.format == "FLAC"
            assert info.subtype == "PCM_24"
            assert info.samplerate == SR
            assert info.channels == 2
            assert info.frames == SAMPLES
            decoded, rate = sf.read(str(folder / f"{name}.flac"), dtype="float64")
            assert rate == SR
            assert float(np.sqrt(np.mean(np.square(decoded)))) == pytest.approx(
                amplitude, rel=0.002
            )

    def test_24_bit_wav_decodes_at_the_declared_depth(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out), device="cpu", bit_depth="24", stems=("vocals",)
            ),
        )

        folder = out / "song"
        assert sorted(p.name for p in folder.iterdir()) == ["vocals.wav"]
        info = sf.info(str(folder / "vocals.wav"))
        assert info.format == "WAV"
        assert info.subtype == "PCM_24"
        assert info.samplerate == SR
        assert info.frames == SAMPLES
        decoded, _rate = sf.read(str(folder / "vocals.wav"), dtype="float64")
        assert float(np.sqrt(np.mean(np.square(decoded)))) == pytest.approx(
            0.1, rel=0.002
        )

    def test_source_bit_depth_copies_a_24_bit_input(self, tmp_path: Path) -> None:
        source = tmp_path / "song.wav"
        sf.write(
            str(source),
            np.full((12000, 2), 0.25, dtype=np.float32),
            48000,
            format="WAV",
            subtype="PCM_24",
        )
        out = tmp_path / "out"

        _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out), device="cpu", bit_depth="source", stems=("vocals",)
            ),
        )

        info = sf.info(str(out / "song" / "vocals.wav"))
        assert info.subtype == "PCM_24"
        assert info.samplerate == SR

    def test_source_sample_rate_matches_the_input_rate(self, tmp_path: Path) -> None:
        source = tmp_path / "song.wav"
        sf.write(
            str(source),
            np.zeros((12000, 2), dtype=np.float32),
            48000,
            format="WAV",
            subtype="PCM_16",
        )
        out = tmp_path / "out"

        _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                sample_rate="source",
                write_mix=True,
            ),
        )

        folder = out / "song"
        for name in (*STEM_NAMES, "mix"):
            info = sf.info(str(folder / f"{name}.wav"))
            assert info.samplerate == 48000
            assert info.frames == pytest.approx(12000, abs=2)
        assert sf.info(str(folder / "vocals.wav")).subtype == "PCM_16"

    def test_dry_run_with_source_options_writes_nothing(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                file_processor,
                "probe_stream",
                lambda *_a, **_k: pytest.fail("a dry run probed the source"),
            )
            completion, progress, _errors = _run(
                tmp_path,
                StemSeparationParams(
                    output_dir=str(out),
                    dry_run=True,
                    bit_depth="source",
                    sample_rate="source",
                    output_format="flac",
                ),
                patch_model=False,
                patch_require=False,
            )

        assert completion["files_written"] == 0
        assert "would write 4 stems" in progress[0]["display_text"]
        assert not (out / "song").exists()


class TestTwoStemMode:
    """--two-stem writes vocals and a non-clipping instrumental, with gain."""

    def test_a_clipping_instrumental_is_scaled_and_reported(
        self, tmp_path: Path
    ) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"
        seen: dict[str, Any] = {}
        levels = {"vocals": 0.2, "drums": 0.5, "bass": 0.4, "other": 0.3}

        def fake_separate(
            _path: str,
            *,
            model: str,
            device: str,
            stems: Any,
            two_stem: bool = False,
        ) -> SeparatedTrack:
            seen.update(model=model, stems=tuple(stems), two_stem=two_stem)
            arrays = {
                name: np.full((2, SAMPLES), level, dtype=np.float32)
                for name, level in levels.items()
            }
            instrumental, gain = build_two_stem(arrays, STEM_NAMES)
            return SeparatedTrack(
                sample_rate=SR,
                stems={
                    "vocals": arrays["vocals"],
                    "instrumental": instrumental,
                },
                instrumental_gain_db=gain,
            )

        completion, progress, errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out), device="cpu", two_stem=True, write_mix=False
            ),
            separate_impl=fake_separate,
        )

        assert seen == {
            "model": "htdemucs",
            "stems": ("vocals", "instrumental"),
            "two_stem": True,
        }
        folder = out / "song"
        assert sorted(p.name for p in folder.iterdir()) == [
            "instrumental.wav",
            "vocals.wav",
        ]
        assert completion["files_written"] == 2
        assert not errors
        expected_gain = float(20.0 * np.log10(1.0 / 1.2))
        assert (
            f"instrumental scaled by {expected_gain:.2f} dB to avoid clipping"
            in progress[0]["display_text"]
        )
        assert f"{expected_gain:.2f} dB" in completion["log_entries"][-1]
        assert "two-stem" in completion["log_entries"][0]

        instrumental, rate = sf.read(str(folder / "instrumental.wav"), dtype="float64")
        vocals, _vocals_rate = sf.read(str(folder / "vocals.wav"), dtype="float64")
        assert rate == SR
        assert instrumental.shape == (SAMPLES, 2)
        # Never clips: the 1.2 float sum is scaled by its measured peak to 1.0,
        # and the decoded file is that scaled sum within 16-bit tolerance.
        assert float(np.max(np.abs(instrumental))) <= 1.0
        assert float(np.max(np.abs(instrumental))) == pytest.approx(1.0, abs=1e-4)
        assert np.mean(instrumental) == pytest.approx(1.0 / 1.2 * 1.2, abs=1e-4)
        assert float(np.max(np.abs(vocals))) == pytest.approx(0.2, abs=1e-4)

    def test_an_in_scale_instrumental_is_not_scaled_or_reported(
        self, tmp_path: Path
    ) -> None:
        _source(tmp_path / "song.wav")
        out = tmp_path / "out"
        levels = {"vocals": 0.2, "drums": 0.2, "bass": 0.2, "other": 0.2}

        def fake_separate(
            _path: str,
            *,
            model: str,
            device: str,
            stems: Any,
            two_stem: bool = False,
        ) -> SeparatedTrack:
            arrays = {
                name: np.full((2, SAMPLES), level, dtype=np.float32)
                for name, level in levels.items()
            }
            instrumental, gain = build_two_stem(arrays, STEM_NAMES)
            return SeparatedTrack(
                sample_rate=SR,
                stems={
                    "vocals": arrays["vocals"],
                    "instrumental": instrumental,
                },
                instrumental_gain_db=gain,
            )

        _completion, progress, _errors = _run(
            tmp_path,
            StemSeparationParams(output_dir=str(out), device="cpu", two_stem=True),
            separate_impl=fake_separate,
        )

        assert "instrumental scaled" not in progress[0]["display_text"]
        instrumental, _rate = sf.read(
            str(out / "song" / "instrumental.wav"), dtype="float64"
        )
        assert np.allclose(instrumental, 0.6, atol=2e-4)

    def test_a_resampled_instrumental_is_scaled_again_if_the_peak_overshoots(
        self, tmp_path: Path
    ) -> None:
        """A 44.1 kHz sum that fits can overshoot after resampling; it must
        still be scaled so the written PCM never clips, and the reported gain
        must cover both reductions."""
        source = tmp_path / "song.wav"
        sf.write(
            str(source),
            np.zeros((48000, 2), dtype=np.float32),
            48000,
            format="WAV",
            subtype="PCM_16",
        )
        out = tmp_path / "out"
        t = np.arange(SAMPLES, dtype=np.float32) / SR
        wave = np.sign(np.sin(2.0 * np.pi * 1000.0 * t)).astype(np.float32)
        instrumental = np.stack([wave, wave])
        resampled = resample_audio(instrumental, source_rate=SR, target_rate=48000)
        overshoot = float(np.max(np.abs(resampled)))
        assert overshoot > 1.0

        def fake_separate(
            _path: str,
            *,
            model: str,
            device: str,
            stems: Any,
            two_stem: bool = False,
        ) -> SeparatedTrack:
            return SeparatedTrack(
                sample_rate=SR,
                stems={
                    "vocals": np.zeros((2, SAMPLES), dtype=np.float32),
                    "instrumental": instrumental,
                },
                instrumental_gain_db=0.0,
            )

        completion, progress, errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(out),
                device="cpu",
                two_stem=True,
                sample_rate="source",
                bit_depth="16",
            ),
            separate_impl=fake_separate,
        )

        assert not errors
        assert completion["files_written"] == 2
        expected_gain = float(20.0 * np.log10(1.0 / overshoot))
        assert (
            f"instrumental scaled by {expected_gain:.2f} dB to avoid clipping"
            in progress[0]["display_text"]
        )
        decoded, rate = sf.read(str(out / "song" / "instrumental.wav"), dtype="float64")
        assert rate == 48000
        assert float(np.max(np.abs(decoded))) <= 1.0
        # Every sample matches the scaled float sum, so no sample was hard
        # clipped by the PCM writer.
        expected = (resampled / overshoot).T
        assert np.allclose(decoded, expected, atol=2e-4)


class TestFatalCases:
    """Configuration and dependency failures stop the run before any file."""

    def test_missing_output_directory_is_refused(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")

        # The @handle_audio_errors decorator maps the ValueError to the suite's
        # format error, which is the type a caller (and the CLI) sees.
        with pytest.raises(AudioFormatError) as caught:
            _run(
                tmp_path,
                StemSeparationParams(output_dir="", dry_run=True),
                patch_model=False,
            )

        assert "output directory" in str(caught.value).lower()

    def test_missing_demucs_stops_a_live_run(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                demucs_engine,
                "require_demucs",
                MagicMock(side_effect=AudioMissingDependencyError("no demucs")),
            )
            with pytest.raises(AudioMissingDependencyError):
                _run(
                    tmp_path,
                    StemSeparationParams(
                        output_dir=str(tmp_path / "out"), device="cpu"
                    ),
                    patch_model=False,
                    patch_require=False,
                )

    def test_the_log_starts_with_the_run_line(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")

        completion, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(
                output_dir=str(tmp_path / "out"), device="cpu", dry_run=True
            ),
            patch_model=False,
        )

        first = completion["log_entries"][0]
        assert "Dry Run" in first
        assert "CPU" in first

    def test_the_run_logs_the_device_and_its_reason(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Item 6.3 asks the device status to be *logged*, and the reason is
        the half that makes a CPU fallback diagnosable.  ``device="cpu"`` keeps
        the assertion independent of whether torch is installed on the host."""
        _source(tmp_path / "song.wav")

        with caplog.at_level(logging.INFO, logger=file_processor.__name__):
            _run(
                tmp_path,
                StemSeparationParams(
                    output_dir=str(tmp_path / "out"), device="cpu", dry_run=True
                ),
                patch_model=False,
            )

        messages = [record.getMessage() for record in caplog.records]
        line = next(m for m in messages if "Stem separation device" in m)
        assert "CPU" in line
        assert "turned off" in line

    def test_an_empty_directory_reports_why(self, tmp_path: Path) -> None:
        completions: list[dict[str, Any]] = []
        errors: list[str] = []
        slots = [MagicMock() for _ in range(file_processor.MAX_WORKERS)]
        slots_queue: Queue[int] = Queue()
        for index in range(file_processor.MAX_WORKERS):
            slots_queue.put(index)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(demucs_engine, "require_demucs", lambda: None)
            file_processor.run_stem_separation(
                str(tmp_path),
                StemSeparationParams(
                    output_dir=str(tmp_path / "out"), device="cpu", dry_run=True
                ),
                slots,
                slots_queue,
                lambda **_kwargs: None,
                completions.append,
                errors.append,
            )

        # No completion: the empty folder is one reported failure, not a
        # zero-file run the caller reads as clean.
        assert not completions
        assert errors == ["No supported audio files found in the selected directory."]


class TestRecursiveScan:
    """The scan scope is the run's, and the report states it."""

    def test_a_tree_is_scanned_only_when_asked(self, tmp_path: Path) -> None:
        _source(tmp_path / "song.wav")
        _source(tmp_path / "album" / "deep.wav")
        out = tmp_path / "out"

        top, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(output_dir=str(out), dry_run=True),
            patch_model=False,
            patch_require=False,
        )
        whole, _progress, _errors = _run(
            tmp_path,
            StemSeparationParams(output_dir=str(out), dry_run=True),
            patch_model=False,
            patch_require=False,
            recursive=True,
        )

        assert top["total"] == 1, "a flat scan reached into a sub-folder"
        assert whole["total"] == 2
        assert "Sub-folders: no" in top["log_entries"][1]
        assert "Sub-folders: yes" in whole["log_entries"][1]
