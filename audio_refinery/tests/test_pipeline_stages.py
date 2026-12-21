# Changed in 2.7.0: the EQ rack, flags and driver emission are locked (F-S1),
# and the Dry Run's Normalise preview is locked to measuring the processed
# audio, which is what the Audio Refinery guide's report excerpt relies on
# (D-24).
"""
tests/test_pipeline_stages.py
Changed in 3.1.0: TestChannelPreservationGuard locks the refusal a stage
that changes the channel count now gets (F-S6).

Unit tests for the pipeline entry-points:

  process_file        — full single-file pipeline (all stages mocked)
  _run_trim           — silence trim stage (silence_trimmer mocked)
  _run_enhance        — pedalboard DSP chain (pedalboard mocked)
  _run_normalise      — FFmpeg loudnorm stage (audio_normalizer mocked)

Plus doc locks for the module's stage-order contract (the documented
pipeline chain and the numbered step comments).

Changed in 2.3.1 (U-02): each stage helper returns whether it modified the
audio, a run that changed nothing is SKIPPED without writing, and the
normalise stage reports whether it applied.

Synthetic AudioSegments are built with NumPy so no real audio files or
external binaries are required.  All third-party tool imports that would
need a full suite installation are patched at the module boundary.

Changed in 1.1.0: added _run_enhance tests asserting the effect
fields flow from config.enhance_params into the enhancement params.

Changed in 2.8.0: the Noise Reduction stage's two broadband engines are locked -
the engine named in its message, a missing model, the batch refusing before any
file, a 24-bit refusal, a 16-bit source written at 16-bit on disk, and a written
file whose per-channel decodes prove the reduction happened.

Changed in 3.6.0: locks the explicit broadband engine picker and DPDFNet.
"""

from __future__ import annotations

import inspect
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from pydub import AudioSegment

from audio_refinery.core.integrity import IntegrityResult, IntegrityStatus
from audio_refinery.core.models import StageConfig

# ── Helpers ───────────────────────────────────────────────────────────────────

FS = 44100


@pytest.fixture(autouse=True)
def _valid_integrity():
    """Pipeline tests use placeholder bytes with pydub mocked at the module
    boundary, so the real integrity checker would reject them.  Patch the
    integrity pre-flight to a passing result for these synthetic inputs."""
    fake = IntegrityResult(path=Path("fake.flac"), status=IntegrityStatus.PASS)
    fake.file_size_bytes = 1024
    fake.duration_ms = 5000.0
    fake.sample_rate = 44100
    fake.channels = 2
    with patch(
        "audio_refinery.core.pipeline.validate_file",
        return_value=fake,
    ):
        yield


def _sine(
    freq: float = 440,
    duration_ms: int = 200,
    channels: int = 1,
    amplitude: float = 0.3,
) -> AudioSegment:
    """Return a synthetic sine-wave AudioSegment (no file I/O)."""
    n = int(FS * duration_ms / 1000)
    t = np.linspace(0, duration_ms / 1000, n, endpoint=False)
    wave = amplitude * np.sin(2 * np.pi * freq * t)
    pcm = (wave * 32767).astype(np.int16)
    if channels == 2:
        raw = np.column_stack([pcm, pcm]).tobytes()
    else:
        raw = pcm.tobytes()
    return AudioSegment(raw, frame_rate=FS, sample_width=2, channels=channels)


def _silence(duration_ms: int = 200, channels: int = 1) -> AudioSegment:
    return AudioSegment.silent(duration=duration_ms, frame_rate=FS)


def _noop_emit(stage: str, msg: str) -> None:
    """Silent progress callback for tests."""


# ── Minimal StageConfig factories ─────────────────────────────────────────────


def _config_all_off():
    from audio_refinery.core.models import StageConfig

    return StageConfig(declick=False, trim=False, enhance=False, normalise=False)


def _config_enhance_only():
    from audio_refinery.core.models import StageConfig

    return StageConfig(declick=False, trim=False, enhance=True, normalise=False)


def _config_trim_only():
    from audio_refinery.core.models import StageConfig

    return StageConfig(declick=False, trim=True, enhance=False, normalise=False)


def _config_normalise_only():
    from audio_refinery.core.models import StageConfig

    return StageConfig(declick=False, trim=False, enhance=False, normalise=True)


def _config_enhance_and_normalise():
    from audio_refinery.core.models import StageConfig

    return StageConfig(declick=False, trim=False, enhance=True, normalise=True)


# ═════════════════════════════════════════════════════════════════════════════
# process_file
# ═════════════════════════════════════════════════════════════════════════════


class TestProcessFile:
    """
    All external I/O (tag read/write, pydub decode/export) is
    patched so tests run without real audio files or installed tools.
    """

    def _run(
        self,
        tmp_path: Path,
        config=None,
        audio: AudioSegment | None = None,
        *,
        source_name: str = "track.flac",
    ):
        from audio_refinery.core.pipeline import process_file

        if config is None:
            # A stage must be enabled for the run to have work: a no-op is
            # SKIPPED and writes nothing (U-02).
            config = _config_enhance_only()
        if audio is None:
            audio = _sine()

        src = tmp_path / source_name
        src.write_bytes(b"\x00" * 64)  # placeholder — pydub is mocked

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(audio, -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = audio
            audio.export = MagicMock()  # silence pydub export

            result = process_file(
                source_path=src,
                output_path=src,
                config=config,
                on_progress=_noop_emit,
            )
        return result

    # ── basic outcomes ────────────────────────────────────────────────────────

    def test_returns_file_result(self, tmp_path):
        from audio_refinery.core.models import FileResult

        result = self._run(tmp_path)
        assert isinstance(result, FileResult)

    def test_status_skipped_when_no_stages(self, tmp_path):
        from audio_refinery.core.models import FileStatus

        result = self._run(tmp_path, config=_config_all_off())
        assert result.status == FileStatus.SKIPPED
        assert result.was_modified is False

    def test_was_modified_true_on_success(self, tmp_path):
        result = self._run(tmp_path)
        assert result.was_modified is True

    def test_no_error_on_success(self, tmp_path):
        result = self._run(tmp_path)
        assert result.error is None

    def test_path_attribute_matches_source(self, tmp_path):
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)
        from audio_refinery.core.pipeline import process_file

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, _config_all_off(), on_progress=_noop_emit)
        assert result.path == src

    def test_temp_file_created_in_output_directory(self, tmp_path):
        """Regression: the work file must share a volume with output_path.

        os.replace() cannot move across drives (WinError 17), so a temp
        file in the system TEMP dir breaks every file whose destination
        sits on another drive.
        """
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        src_dir = tmp_path / "source"
        out_dir = tmp_path / "output"
        src_dir.mkdir()
        out_dir.mkdir()
        src = src_dir / "track.flac"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                side_effect=lambda seg, cfg, emit: (seg, -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            audio = _sine()
            audio.export = MagicMock()
            mock_seg_cls.from_file.return_value = audio

            result = process_file(
                source_path=src,
                output_path=out_dir / "track.flac",
                config=_config_enhance_only(),
                on_progress=_noop_emit,
            )

            exported_path = Path(audio.export.call_args[0][0])

        assert result.status == FileStatus.DONE
        assert exported_path.parent == out_dir
        assert (out_dir / "track.flac").exists()

    # ── failure handling ──────────────────────────────────────────────────────

    def test_status_error_when_tag_read_raises(self, tmp_path):
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        src = tmp_path / "bad.flac"
        src.write_bytes(b"\x00" * 64)

        with patch(
            "audio_refinery.core.pipeline.read_tags_raw",
            side_effect=OSError("tag read failed"),
        ):
            result = process_file(src, src, _config_all_off(), on_progress=_noop_emit)

        assert result.status == FileStatus.ERROR

    def test_error_message_populated_on_failure(self, tmp_path):
        from audio_refinery.core.pipeline import process_file

        src = tmp_path / "bad.flac"
        src.write_bytes(b"\x00" * 64)

        with patch(
            "audio_refinery.core.pipeline.read_tags_raw",
            side_effect=OSError("disk full"),
        ):
            result = process_file(src, src, _config_all_off(), on_progress=_noop_emit)

        assert result.error is not None
        assert len(result.error) > 0

    def test_original_file_not_overwritten_on_failure(self, tmp_path):
        """os.replace must NOT be called when the pipeline errors before the
        atomic-replace step."""
        from audio_refinery.core.pipeline import process_file

        src = tmp_path / "precious.flac"
        src.write_bytes(b"\xde\xad\xbe\xef")

        with (
            patch(
                "audio_refinery.core.pipeline.read_tags_raw",
                side_effect=RuntimeError("decode exploded"),
            ) as mock_read,
            patch("audio_refinery.core.pipeline.os.replace") as mock_replace,
        ):
            process_file(src, src, _config_all_off(), on_progress=_noop_emit)

        mock_read.assert_called_once()
        mock_replace.assert_not_called()
        assert src.read_bytes() == b"\xde\xad\xbe\xef"

    # ── progress callback ─────────────────────────────────────────────────────

    def test_on_progress_receives_done_stage(self, tmp_path):
        calls: list[tuple[str, str]] = []
        from audio_refinery.core.pipeline import process_file

        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(_sine(), -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            process_file(
                src,
                src,
                _config_enhance_only(),
                on_progress=lambda s, m: calls.append((s, m)),
            )

        stages_seen = {s for s, _ in calls}
        assert "Done" in stages_seen

    def test_undo_records_single_snapshot_against_real_output(self, tmp_path):
        """A live run records exactly one undo snapshot per file, pointed at
        the real output path — never the temp staging file."""
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file
        from audio_suite_shared.batch_undo import (
            BatchUndoLog,
            active_batch,
            list_recent_batches,
        )

        undo_db = tmp_path / "undo.db"
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        tagged_handler = MagicMock()
        tagged_handler.get_raw_tags.return_value = {"TPE1": "Artist"}
        shared_factory = MagicMock()
        shared_factory.get_handler.return_value = tagged_handler

        audio = _sine()
        audio.export = MagicMock()

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_suite_shared.tag_helper_base.TagHandlerFactory", shared_factory
            ),
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(audio, -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = audio
            with active_batch("audio_refinery", "tag_edit", db_path=undo_db):
                result = process_file(
                    source_path=src,
                    output_path=src,
                    config=_config_enhance_only(),
                    on_progress=_noop_emit,
                )

        assert result.status == FileStatus.DONE

        batches = list_recent_batches(limit=5, db_path=undo_db)
        assert len(batches) == 1
        assert batches[0].record_count == 1
        with BatchUndoLog(db_path=undo_db) as opened:
            records = opened.get_batch_records(batches[0].batch_id)
        assert len(records) == 1
        assert records[0].file_path == str(src)
        assert records[0].operation == "refinery_edit"

    # ── declick stage integration ─────────────────────────────────────────────

    def test_declick_stage_recorded_in_result(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=True, trim=False, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        dc_result = MagicMock()
        dc_result.audio = _sine()
        dc_result.was_modified = False
        dc_result.clicks_found = 0

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "pop_click_remover.core.declicker.declick_audio",
                return_value=dc_result,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            result = process_file(src, src, config, on_progress=_noop_emit)

        stage_names = [s.stage for s in result.stages]
        assert "Declick" in stage_names

    # ── stage failure paths ─────────────────────────────────────────────────

    def test_declick_failure_returns_error(self, tmp_path):
        from audio_refinery.core.models import FileStatus, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=True, trim=False, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "pop_click_remover.core.declicker.declick_audio",
                side_effect=RuntimeError("declick crashed"),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            result = process_file(src, src, config, on_progress=_noop_emit)

        assert result.status == FileStatus.ERROR
        assert result.error is not None

    def test_trim_failure_returns_error(self, tmp_path):
        from audio_refinery.core.models import FileStatus, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=True, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "silence_trimmer.core.trimmer.trim_and_fade",
                side_effect=RuntimeError("trim crashed"),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            result = process_file(src, src, config, on_progress=_noop_emit)

        assert result.status == FileStatus.ERROR
        assert result.error is not None

    def test_enhance_failure_returns_error(self, tmp_path):
        from audio_refinery.core.models import FileStatus, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=True, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                side_effect=RuntimeError("enhance crashed"),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            result = process_file(src, src, config, on_progress=_noop_emit)

        assert result.status == FileStatus.ERROR
        assert result.error is not None

    def test_normalise_failure_returns_error(self, tmp_path):
        from audio_refinery.core.models import FileStatus, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_normalise",
                side_effect=RuntimeError("normalise crashed"),
            ),
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -23.0},
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            result = process_file(src, src, config, on_progress=_noop_emit)

        assert result.status == FileStatus.ERROR
        assert result.error is not None

    # ── trim stage message branches ─────────────────────────────────────────

    def test_trim_message_trimmed_branch(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=True, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        tr_result = MagicMock()
        tr_result.trimmed = _sine()
        tr_result.action = "trimmed 2.1s of silence"

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "silence_trimmer.core.trimmer.trim_and_fade",
                return_value=tr_result,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        trim_msg = next(s.message for s in result.stages if s.stage == "Trim")
        assert "trimmed" in trim_msg.lower()

    def test_trim_message_fade_branch(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=True, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        tr_result = MagicMock()
        tr_result.trimmed = _sine()
        tr_result.action = "fade applied"

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "silence_trimmer.core.trimmer.trim_and_fade",
                return_value=tr_result,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        trim_msg = next(s.message for s in result.stages if s.stage == "Trim")
        assert "fade" in trim_msg.lower()

    def test_trim_message_other_action_branch(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=True, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        tr_result = MagicMock()
        tr_result.trimmed = _sine()
        tr_result.action = "optimized structure"

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "silence_trimmer.core.trimmer.trim_and_fade",
                return_value=tr_result,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        trim_msg = next(s.message for s in result.stages if s.stage == "Trim")
        assert trim_msg is not None

    def test_trim_no_silence_detected_branch(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=True, enhance=False, normalise=False)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        tr_result = MagicMock()
        tr_result.trimmed = None
        tr_result.action = ""

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "silence_trimmer.core.trimmer.trim_and_fade",
                return_value=tr_result,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        trim_msg = next(s.message for s in result.stages if s.stage == "Trim")
        assert "No silence" in trim_msg
        assert "original length" in trim_msg

    # ── enhance stage message branches ──────────────────────────────────────

    def test_enhance_message_mild_preset(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=True, normalise=False)
        config.enhance_params.preset = "Mild"
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(_sine(), -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        enhance_msg = next(s.message for s in result.stages if s.stage == "Enhance")
        assert "Mild" in enhance_msg

    def test_enhance_message_moderate_preset(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=True, normalise=False)
        config.enhance_params.preset = "Moderate"
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(_sine(), -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        enhance_msg = next(s.message for s in result.stages if s.stage == "Enhance")
        assert "Moderate" in enhance_msg

    def test_enhance_message_aggressive_preset(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=True, normalise=False)
        config.enhance_params.preset = "Aggressive"
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(_sine(), -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        enhance_msg = next(s.message for s in result.stages if s.stage == "Enhance")
        assert "Aggressive" in enhance_msg

    def test_enhance_message_custom_preset(self, tmp_path):
        from audio_refinery.core.models import StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=True, normalise=False)
        config.enhance_params.preset = "Custom"
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch(
                "audio_refinery.core.pipeline._run_enhance",
                return_value=(_sine(), -15.0, -13.0),
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        enhance_msg = next(s.message for s in result.stages if s.stage == "Enhance")
        assert "Custom" in enhance_msg

    # ── normalise stage message branches ────────────────────────────────────

    def test_normalise_already_within_tolerance_message(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch("audio_refinery.core.pipeline._run_normalise", return_value=False),
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -16.3},
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        norm_msg = next(s.message for s in result.stages if s.stage == "Normalise")
        assert "no adjustment needed" in norm_msg.lower()

    def test_normalise_applied_message(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch("audio_refinery.core.pipeline._run_normalise", return_value=True),
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -23.0},
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        norm_msg = next(s.message for s in result.stages if s.stage == "Normalise")
        assert "Adjusted" in norm_msg

    def test_normalise_measurement_failed_fallback_message(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import process_file

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        src = tmp_path / "song.mp3"
        src.write_bytes(b"\x00" * 64)

        with (
            patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
            patch("audio_refinery.core.pipeline.write_tags_raw"),
            patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
            patch("audio_refinery.core.pipeline._run_normalise", return_value=False),
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value=None,
            ),
        ):
            mock_seg_cls.from_file.return_value = _sine()
            _sine().export = MagicMock()
            result = process_file(src, src, config, on_progress=_noop_emit)

        norm_msg = next(s.message for s in result.stages if s.stage == "Normalise")
        assert "failed" in norm_msg.lower()


# ═════════════════════════════════════════════════════════════════════════════
# _run_trim
# ═════════════════════════════════════════════════════════════════════════════


class TestRunTrim:
    """The trim stage message must be derived from silence_trimmer's
    *structured* result, never by substring-matching its human ``action``
    text.

    ``action`` is display copy, not an interface: the real values are
    ``"No silence detected"``, ``"Would trim ..."`` and ``"-Xms / -Yms"``
    (optionally ``" + Fades"``).  The previous implementation looked for
    ``"trimmed"``/``"removed"`` in that string, neither of which ever
    occurs, so every non-fade trim silently degraded to the generic
    "audio structure optimized" wording.  These tests pin the structured
    contract so a wording change can never re-break the branch selection.
    """

    @staticmethod
    def _result(**overrides: object) -> MagicMock:
        """A TrimResult stand-in whose `action` deliberately contains none
        of the words the old code searched for ("trimmed", "removed",
        "fade"), so message selection can only come from the fields.
        """
        base: dict[str, object] = {
            "start_trim_ms": 120,
            "end_trim_ms": 340,
            "total_trim_ms": 460,
            "has_silence": True,
            "trimmed": AudioSegment(
                np.full(1000, 0.5, dtype=np.float32),
                frame_rate=44100,
                sample_width=2,
                channels=2,
            ),
            "status": "TRIMMED",
            # Opaque, wording-agnostic telemetry - no "trim"/"removed"/"fade".
            "action": "-120ms / -340ms (opaque-9f2c telemetry)",
            "apply_fade": False,
        }
        base.update(overrides)
        return MagicMock(**base)

    def test_plain_trim_message_comes_from_status_not_action_text(self) -> None:
        """A structured trim with no matching action substrings must still
        produce the trim-specific wording, not the generic fallback.
        """
        from audio_refinery.core.pipeline import _run_trim_stage

        with patch(
            "silence_trimmer.core.trimmer.trim_and_fade", return_value=self._result()
        ):
            _, msg, changed = _run_trim_stage(
                AudioSegment.silent(duration=2000), _config_trim_only(), MagicMock()
            )

        assert changed is True
        assert msg == (
            "-120ms / -340ms (opaque-9f2c telemetry), improved flow between sections"
        )

    def test_fade_message_reads_structured_field_not_action_text(self) -> None:
        """The fade wording is selected by the structured `apply_fade`
        field even when `action` never mentions fades.
        """
        from audio_refinery.core.pipeline import _run_trim_stage

        with patch(
            "silence_trimmer.core.trimmer.trim_and_fade",
            return_value=self._result(apply_fade=True),
        ):
            _, msg, _ = _run_trim_stage(
                AudioSegment.silent(duration=2000), _config_trim_only(), MagicMock()
            )

        assert msg.endswith(", smooth transitions applied")

    def test_trimmed_audio_replaces_the_input_segment(self) -> None:
        from audio_refinery.core.pipeline import _run_trim_stage

        result = self._result()
        with patch("silence_trimmer.core.trimmer.trim_and_fade", return_value=result):
            audio, _, changed = _run_trim_stage(
                AudioSegment.silent(duration=2000), _config_trim_only(), MagicMock()
            )

        assert audio is result.trimmed
        assert changed is True

    def test_no_silence_reports_original_length_maintained(self) -> None:
        """has_silence=False yields trimmed=None and the skip message."""
        from audio_refinery.core.pipeline import _run_trim_stage

        with patch(
            "silence_trimmer.core.trimmer.trim_and_fade",
            return_value=self._result(
                has_silence=False,
                trimmed=None,
                status="SKIP",
                action="No silence detected",
            ),
        ):
            audio, msg, changed = _run_trim_stage(
                AudioSegment.silent(duration=2000), _config_trim_only(), MagicMock()
            )

        assert msg == "No silence detected - original length maintained"
        assert len(audio) == 2000
        assert changed is False

    def test_trim_failure_is_wrapped_with_stage_context(self) -> None:
        from audio_refinery.core.pipeline import _run_trim_stage
        from audio_suite_shared.exceptions import AudioProcessingError

        with patch(
            "silence_trimmer.core.trimmer.trim_and_fade", side_effect=ValueError("boom")
        ):
            with pytest.raises(AudioProcessingError) as exc_info:
                _run_trim_stage(
                    AudioSegment.silent(duration=2000), _config_trim_only(), MagicMock()
                )

        assert exc_info.value.context["stage"] == "trim"


class TestPipelineChainDocs:
    """Locks the documented stage order against the executed order.

    The module docstring and the UI subtitle both omitted Noise Reduction
    while the pipeline really runs declick → trim → noise reduction →
    enhance, and two step comments were both numbered "5".  These tests
    pin the contract so the docs cannot drift again silently.
    """

    def test_docstring_chain_matches_executed_stage_order(self) -> None:
        from audio_refinery.core import pipeline

        doc = pipeline.__doc__ or ""
        # Collapse the wrapped continuation line into one chain string.
        chain = " ".join(
            line.strip()
            for line in doc.splitlines()
            if "\u2192" in line or "normalise (FFmpeg)" in line
        )
        positions = [
            chain.index(word)
            for word in (
                "Decode once",
                "declick",
                "trim",
                "noise reduction",
                "enhance",
                "encode once",
                "normalise",
            )
        ]
        assert positions == sorted(positions), (
            f"docstring chain is out of executed order: {chain!r}"
        )

    def test_numbered_step_comments_are_unique_and_increasing(self) -> None:
        import re

        from audio_refinery.core import pipeline

        source = inspect.getsource(pipeline)
        steps = [
            int(m)
            for m in re.findall(
                r"^\s*# \u2500\u2500 (\d+)\. ", source, flags=re.MULTILINE
            )
        ]
        assert steps == list(range(len(steps))), (
            f"step comments must be numbered 0..{len(steps) - 1} without "
            f"duplicates, got {steps}"
        )


# ═════════════════════════════════════════════════════════════════════════════
# _run_enhance
# ═════════════════════════════════════════════════════════════════════════════


class TestRunEnhance:
    """
    Pedalboard and audio_enhancer models are patched.  The focus is on the
    segment→numpy→segment round-trip and output gain suppression logic.
    """

    def _make_pedalboard_patch(self):
        """Return a context-manager stack that replaces pedalboard with
        an identity chain (passes audio through unchanged)."""

        # A chain callable that returns the input array unmodified
        def _identity_chain(audio_np, sample_rate):
            return audio_np.copy()

        mock_board = MagicMock()
        mock_board.return_value = MagicMock(side_effect=lambda a, sr: a.copy())

        mock_pb_module = MagicMock()
        mock_pb_module.Pedalboard.return_value = mock_board.return_value
        for cls_name in (
            "NoiseGate",
            "Compressor",
            "LowShelfFilter",
            "PeakFilter",
            "HighShelfFilter",
            "Gain",
            "Limiter",
        ):
            setattr(mock_pb_module, cls_name, MagicMock(return_value=MagicMock()))

        return mock_pb_module

    def _run(self, audio: AudioSegment, config=None) -> AudioSegment:
        from audio_refinery.core.pipeline import _run_enhance

        if config is None:
            config = _config_enhance_only()

        mock_ep = MagicMock()
        mock_ep.noise_gate_threshold_db = -65.0
        mock_ep.compressor_threshold_db = -22.0
        mock_ep.compressor_ratio = 3.5
        mock_ep.compressor_attack_ms = 8.0
        mock_ep.compressor_release_ms = 120.0
        mock_ep.low_shelf_gain_db = 2.5
        mock_ep.low_shelf_freq_hz = 100.0
        mock_ep.presence_gain_db = 2.5
        mock_ep.presence_freq_hz = 3500.0
        mock_ep.high_shelf_gain_db = 4.0
        mock_ep.high_shelf_freq_hz = 7000.0
        mock_ep.output_gain_db = 2.0
        mock_ep.limiter_threshold_db = -0.5

        mock_preset_enum = MagicMock()
        mock_preset_enum.CUSTOM = "Custom"

        # pedalboard chain simply passes audio_np through unmodified
        mock_chain = MagicMock()
        mock_chain.side_effect = lambda audio_np, sr: audio_np.copy()

        mock_pedalboard_cls = MagicMock(return_value=mock_chain)
        mock_enhancement_params_cls = MagicMock(return_value=mock_ep)

        with (
            patch.dict(
                "sys.modules",
                {
                    "pedalboard": MagicMock(
                        Pedalboard=mock_pedalboard_cls,
                        NoiseGate=MagicMock(return_value=MagicMock()),
                        Compressor=MagicMock(return_value=MagicMock()),
                        LowShelfFilter=MagicMock(return_value=MagicMock()),
                        PeakFilter=MagicMock(return_value=MagicMock()),
                        HighShelfFilter=MagicMock(return_value=MagicMock()),
                        Gain=MagicMock(return_value=MagicMock()),
                        Limiter=MagicMock(return_value=MagicMock()),
                    )
                },
            ),
            patch(
                "audio_enhancer.core.models.PRESETS",
                {mock_preset_enum: mock_ep},
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.PresetName",
                MagicMock(return_value=mock_preset_enum, CUSTOM="Custom"),
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.EnhancementParams",
                mock_enhancement_params_cls,
                create=True,
            ),
        ):
            audio_out, _rms_b, _rms_a = _run_enhance(audio, config, _noop_emit)
            return audio_out

    def test_returns_audio_segment(self):
        result = self._run(_sine())
        assert isinstance(result, AudioSegment)

    def test_output_sample_rate_preserved(self):
        audio = _sine()
        result = self._run(audio)
        assert result.frame_rate == audio.frame_rate

    def test_output_channel_count_preserved_mono(self):
        result = self._run(_sine(channels=1))
        assert result.channels == 1

    def test_output_channel_count_preserved_stereo(self):
        result = self._run(_sine(channels=2))
        assert result.channels == 2

    def test_output_sample_width_preserved(self):
        audio = _sine()
        result = self._run(audio)
        assert result.sample_width == audio.sample_width

    def test_silence_in_produces_silence_out(self):
        """An all-zeros input through an identity chain must remain silence."""
        silence = _silence()
        result = self._run(silence)
        raw = np.frombuffer(result.raw_data, dtype=np.int16)
        assert np.all(raw == 0)

    def test_non_custom_preset_loads_from_presets_dict(self):
        """When config.enhance_params.preset is not CUSTOM, _run_enhance
        should look up PRESETS[preset_enum] instead of using config values."""
        config = _config_enhance_only()
        config.enhance_params.preset = "Moderate"

        mock_presets = {
            "Moderate": MagicMock(
                noise_gate_threshold_db=-60.0,
                compressor_threshold_db=-20.0,
                compressor_ratio=4.0,
                compressor_attack_ms=10.0,
                compressor_release_ms=150.0,
                low_shelf_gain_db=3.0,
                low_shelf_freq_hz=120.0,
                presence_gain_db=3.0,
                presence_freq_hz=3000.0,
                high_shelf_gain_db=5.0,
                high_shelf_freq_hz=6000.0,
                output_gain_db=2.5,
                limiter_threshold_db=-1.0,
            ),
        }

        mock_preset_name_cls = MagicMock()
        mock_preset_name_cls.return_value = "Moderate"
        mock_preset_name_cls.CUSTOM = "Custom"
        mock_preset_name_cls.MODERATE = "Moderate"

        captured_kwargs = []

        def capture_ep(**kwargs):
            captured_kwargs.append(kwargs)
            ep = MagicMock()
            for k, v in kwargs.items():
                setattr(ep, k, v)
            return ep

        mock_chain = MagicMock()
        mock_chain.side_effect = lambda audio_np, sr: audio_np.copy()

        with (
            patch.dict(
                "sys.modules",
                {
                    "pedalboard": MagicMock(
                        Pedalboard=MagicMock(return_value=mock_chain),
                        NoiseGate=MagicMock(return_value=MagicMock()),
                        Compressor=MagicMock(return_value=MagicMock()),
                        LowShelfFilter=MagicMock(return_value=MagicMock()),
                        PeakFilter=MagicMock(return_value=MagicMock()),
                        HighShelfFilter=MagicMock(return_value=MagicMock()),
                        Gain=MagicMock(return_value=MagicMock()),
                        Limiter=MagicMock(return_value=MagicMock()),
                    )
                },
            ),
            patch(
                "audio_enhancer.core.models.PRESETS",
                mock_presets,
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.PresetName",
                mock_preset_name_cls,
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.EnhancementParams",
                side_effect=capture_ep,
                create=True,
            ),
        ):
            from audio_refinery.core.pipeline import _run_enhance

            result_audio, _rms_b, _rms_a = _run_enhance(_sine(), config, _noop_emit)

        assert len(captured_kwargs) == 1
        # noise_gate_threshold_db should come from presets
        # dict (-60.0), not config (-65.0)
        assert captured_kwargs[0]["noise_gate_threshold_db"] == -60.0
        # output_gain should come from presets (normalise is False)
        assert captured_kwargs[0]["output_gain_db"] == 2.5
        assert isinstance(result_audio, AudioSegment)

    def test_output_gain_suppressed_when_normalise_active(self):
        """When config.normalise=True, output_gain_db passed to EnhancementParams
        must be 0.0 regardless of the preset's own output_gain_db value.

        Strategy: force the CUSTOM preset path so _run_enhance uses
        config.enhance_params (p) directly as the source, bypassing the
        PRESETS dict lookup.  A non-zero output_gain_db is set on the source
        params; we assert the value reaching EnhancementParams is 0.0.
        """
        config = _config_enhance_and_normalise()

        # Give the enhance_params a non-zero output gain so we can confirm
        # the suppression overrides it.
        config.enhance_params.output_gain_db = 3.5

        captured_kwargs: list[dict] = []

        # EnhancementParams capture: records kwargs, returns a usable mock
        mock_built_ep = MagicMock()
        mock_built_ep.noise_gate_threshold_db = -65.0
        mock_built_ep.compressor_threshold_db = -22.0
        mock_built_ep.compressor_ratio = 3.5
        mock_built_ep.compressor_attack_ms = 8.0
        mock_built_ep.compressor_release_ms = 120.0
        mock_built_ep.low_shelf_gain_db = 2.5
        mock_built_ep.low_shelf_freq_hz = 100.0
        mock_built_ep.presence_gain_db = 2.5
        mock_built_ep.presence_freq_hz = 3500.0
        mock_built_ep.high_shelf_gain_db = 4.0
        mock_built_ep.high_shelf_freq_hz = 7000.0
        mock_built_ep.output_gain_db = 0.0
        mock_built_ep.limiter_threshold_db = -0.5

        def capture_ep(**kwargs):
            captured_kwargs.append(kwargs)
            return mock_built_ep

        mock_chain = MagicMock()
        mock_chain.side_effect = lambda audio_np, sr: audio_np.copy()

        # Use a real sentinel for CUSTOM so equality checks work reliably.
        CUSTOM_SENTINEL = "Custom"

        # PresetName(value) must return CUSTOM_SENTINEL so that
        # `preset_enum != PresetName.CUSTOM` is False → PRESETS dict is skipped.
        mock_preset_name_cls = MagicMock(
            return_value=CUSTOM_SENTINEL,  # PresetName(p.preset) → CUSTOM_SENTINEL
            CUSTOM=CUSTOM_SENTINEL,
            MODERATE=CUSTOM_SENTINEL,
        )

        with (
            patch.dict(
                "sys.modules",
                {
                    "pedalboard": MagicMock(
                        Pedalboard=MagicMock(return_value=mock_chain),
                        NoiseGate=MagicMock(return_value=MagicMock()),
                        Compressor=MagicMock(return_value=MagicMock()),
                        LowShelfFilter=MagicMock(return_value=MagicMock()),
                        PeakFilter=MagicMock(return_value=MagicMock()),
                        HighShelfFilter=MagicMock(return_value=MagicMock()),
                        Gain=MagicMock(return_value=MagicMock()),
                        Limiter=MagicMock(return_value=MagicMock()),
                    )
                },
            ),
            patch(
                "audio_enhancer.core.models.PRESETS",
                {},  # Empty — should never be accessed on CUSTOM path
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.PresetName",
                mock_preset_name_cls,
                create=True,
            ),
            patch(
                "audio_enhancer.core.models.EnhancementParams",
                side_effect=capture_ep,
                create=True,
            ),
        ):
            from audio_refinery.core.pipeline import _run_enhance

            _run_enhance(_sine(), config, _noop_emit)

        assert len(captured_kwargs) == 1, (
            "EnhancementParams should be called exactly once"
        )
        assert captured_kwargs[0]["output_gain_db"] == 0.0, (
            f"Expected output_gain_db=0.0 (suppressed),"
            f" got {captured_kwargs[0]['output_gain_db']}"
        )

    def _captured_ep(self, config):
        """Run _run_enhance with apply_enhancement_chain stubbed, returning
        the EnhancementParams it was handed."""
        with patch(
            "audio_refinery.core.pipeline.apply_enhancement_chain",
            side_effect=lambda audio_np, sr, ep, **kw: audio_np,
        ) as mock_apply:
            from audio_refinery.core.pipeline import _run_enhance

            _run_enhance(_sine(), config, _noop_emit)
        return mock_apply.call_args.args[2]

    def test_effects_carried_from_enhance_params(self):
        """D13: effects ride through from the refinery's EnhanceParams."""
        config = _config_enhance_only()
        config.enhance_params.reverse = True
        config.enhance_params.karaoke = True
        config.enhance_params.karaoke_strength = 0.25
        config.enhance_params.phaser = True
        config.enhance_params.flanger = True
        config.enhance_params.chorus = True

        ep = self._captured_ep(config)

        assert ep.reverse is True
        assert ep.karaoke is True
        assert ep.karaoke_strength == 0.25
        assert ep.phaser is True
        assert ep.flanger is True
        assert ep.chorus is True

    def test_effects_default_off(self):
        ep = self._captured_ep(_config_enhance_only())
        assert ep.reverse is False
        assert ep.karaoke is False
        assert ep.phaser is False
        assert ep.flanger is False
        assert ep.chorus is False


# ═════════════════════════════════════════════════════════════════════════════
# Normalise delivery set (U-04)
# ═════════════════════════════════════════════════════════════════════════════


def _normalise_config(
    *,
    target_lufs: float = -14.0,
    tolerance: float = 0.5,
    true_peak: float = -1.5,
    lra: float = 11.0,
    mode: str = "normalise",
) -> Any:
    """A normalise-only StageConfig with the given delivery settings."""
    from audio_refinery.core.models import NormaliseParams, StageConfig

    config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
    config.normalise_params = NormaliseParams(
        target_lufs=target_lufs,
        tolerance=tolerance,
        true_peak=true_peak,
        lra=lra,
        mode=mode,
    )
    return config


class TestNormaliseDelivery:
    """The true-peak ceiling and LRA reach loudnorm; lossless rewrites gain.

    The standalone Audio Normalizer was the only surface carrying these, so
    dropping its window without them would leave no way to honour a ceiling
    (U-04).
    """

    def test_measure_receives_the_ceiling_and_lra(self, tmp_path: Path) -> None:
        from audio_refinery.core.pipeline import _run_normalise

        config = _normalise_config(true_peak=-2.0, lra=7.0)
        source = tmp_path / "audio.flac"
        source.write_bytes(b"\x00" * 64)

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -20.0},
            ) as mock_measure,
            patch("audio_normalizer.core.normalizer.apply"),
        ):
            _run_normalise(source, config, _noop_emit)

        args = mock_measure.call_args.args
        assert args[1] == -14.0
        assert args[2] == -2.0
        assert args[3] == 7.0

    def test_apply_receives_the_ceiling_and_lra(self, tmp_path: Path) -> None:
        from audio_refinery.core.pipeline import _run_normalise

        config = _normalise_config(true_peak=-3.0, lra=5.0)
        source = tmp_path / "audio.flac"
        source.write_bytes(b"\x00" * 64)

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -30.0},
            ),
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            _run_normalise(source, config, _noop_emit)

        assert mock_apply.call_args.kwargs["true_peak"] == -3.0
        assert mock_apply.call_args.kwargs["lra"] == 5.0

    def test_lossless_mode_raises_an_mp3_level_and_skips_loudnorm(
        self, tmp_path: Path
    ) -> None:
        """Measure the decoded result, not the flag that asked for it."""
        from audio_refinery.core.pipeline import _run_normalise

        source = tmp_path / "quiet.mp3"
        _sine(duration_ms=600).apply_gain(-18).export(str(source), format="mp3")
        before = AudioSegment.from_file(str(source)).max_dBFS

        config = _normalise_config(target_lufs=-14.0, mode="lossless")
        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -30.0, "input_tp": -18.0},
            ),
            patch(
                "audio_normalizer.core.normalizer.apply",
                side_effect=AssertionError("loudnorm must not run for lossless MP3"),
            ),
        ):
            applied = _run_normalise(source, config, _noop_emit)

        assert applied is True
        after = AudioSegment.from_file(str(source)).max_dBFS
        # Measured -30 LUFS against a -14 target is +16 dB of gain; MP3 global
        # gain is quantised in 1.5 dB steps, so the decoded peak moves by close
        # to that rather than exactly it.
        assert 14.0 <= after - before <= 17.5

    def test_lossless_mode_falls_back_to_loudnorm_for_lossless_formats(
        self, tmp_path: Path
    ) -> None:
        from audio_refinery.core.pipeline import _run_normalise

        source = tmp_path / "audio.flac"
        source.write_bytes(b"\x00" * 64)
        config = _normalise_config(mode="lossless")

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -30.0},
            ),
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            applied = _run_normalise(source, config, _noop_emit)

        assert applied is True
        mock_apply.assert_called_once()

    def test_dry_run_preview_names_the_lossless_strategy(self, tmp_path: Path) -> None:
        from audio_refinery.core.pipeline import _preview_normalise

        source = tmp_path / "song.mp3"
        source.write_bytes(b"\x00" * 64)
        config = _normalise_config(mode="lossless")
        messages: list[tuple[str, str]] = []

        with patch(
            "audio_normalizer.core.loudness.measure",
            return_value={"input_i": -24.0},
        ):
            msg = _preview_normalise(
                _sine(), source, config, lambda s, m: messages.append((s, m))
            )

        assert "lossless MP3 gain" in msg
        assert "Would adjust loudness from -24.0 to -14.0" in msg

    def test_a_dry_run_preview_measures_the_processed_audio(
        self, tmp_path: Path
    ) -> None:
        """The preview measures what the stages produced, not the file on disk.

        A live run normalises the staged copy, so a preview that measured the
        source quotes a level the run never acts on - with a tone stage ahead of
        it, a level several dB away from the one the file ends up at (D-24).
        The measurement therefore gets a temporary WAV of the processed audio:
        one call, a path that is not the source, written before the call and
        gone when the dry run returns.  The guide's report excerpt relies on
        that, so this holds the measured path rather than the message alone.
        """
        from audio_refinery.core.models import FileResult
        from audio_refinery.core.pipeline import _run_dry_run
        from audio_suite_shared.dsp_eq import EqBand, EqSettings

        source = tmp_path / "track.flac"
        source.write_bytes(b"ORIGINAL-AUDIO-BYTES")
        config = _normalise_config()
        config.eq = True
        config.eq_params = EqSettings(
            bands=(EqBand(kind="highshelf", freq_hz=8000.0, gain_db=12.0, q=0.707),)
        )
        result = FileResult(path=source)
        measured: list[str] = []
        written: list[bool] = []

        def _measure(path: str, *_args: Any) -> dict[str, float]:
            measured.append(path)
            written.append(Path(path).is_file())
            return {"input_i": -21.5}

        with patch("audio_normalizer.core.loudness.measure", side_effect=_measure):
            _run_dry_run(_sine(1000), source, config, result, _noop_emit)

        messages = {stage.stage: stage.message for stage in result.stages}
        assert messages["EQ"] == "Applied 1 band(s): highshelf"
        assert messages["Normalise"] == (
            "Would adjust loudness from -21.5 to -14.0 LUFS"
        )
        assert len(measured) == 1
        assert Path(measured[0]) != source
        assert Path(measured[0]).suffix == ".wav"
        assert written == [True]
        assert not Path(measured[0]).exists()
        assert sorted(path.name for path in tmp_path.iterdir()) == [source.name]


# ═════════════════════════════════════════════════════════════════════════════
# _run_normalise
# ═════════════════════════════════════════════════════════════════════════════


class TestRunNormalise:
    """
    audio_normalizer.core.loudness.measure and .normalizer.apply are patched
    so no real FFmpeg binary is required.
    """

    def _run(
        self,
        tmp_path: Path,
        *,
        loudness_data: dict | None,
        current_lufs: float = -20.0,
        target_lufs: float = -16.0,
        tolerance: float = 0.5,
    ) -> bool:
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import _run_normalise

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(
            target_lufs=target_lufs, tolerance=tolerance
        )

        fake_file = tmp_path / "audio.flac"
        fake_file.write_bytes(b"\x00" * 64)

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value=loudness_data,
            ),
            patch("audio_normalizer.core.normalizer.apply"),
        ):
            result = _run_normalise(fake_file, config, _noop_emit)

        return result

    # ── measure() returns None ────────────────────────────────────────────────

    def test_returns_false_when_measure_returns_none(self, tmp_path):
        result = self._run(tmp_path, loudness_data=None)
        assert result is False

    # ── already within tolerance ──────────────────────────────────────────────

    def test_returns_false_when_already_within_tolerance(self, tmp_path):
        # current = -16.3 LUFS, target = -16.0, tolerance = 0.5 → |delta| = 0.3 ≤ 0.5
        result = self._run(
            tmp_path,
            loudness_data={"input_i": -16.3},
            target_lufs=-16.0,
            tolerance=0.5,
        )
        assert result is False

    def test_apply_not_called_when_within_tolerance(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import _run_normalise

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        fake_file = tmp_path / "audio.flac"
        fake_file.write_bytes(b"\x00" * 64)

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value={"input_i": -16.2},
            ) as mock_measure,
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            _run_normalise(fake_file, config, _noop_emit)

        mock_measure.assert_called_once()
        mock_apply.assert_not_called()

    # ── normalisation applied ─────────────────────────────────────────────────

    def test_returns_true_when_normalisation_applied(self, tmp_path):
        # current = -23.0 LUFS, target = -16.0 → |delta| = 7.0 > 0.5
        result = self._run(
            tmp_path,
            loudness_data={"input_i": -23.0},
            target_lufs=-16.0,
            tolerance=0.5,
        )
        assert result is True

    def test_apply_called_when_normalisation_needed(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import _run_normalise

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        fake_file = tmp_path / "audio.flac"
        fake_file.write_bytes(b"\x00" * 64)
        loudness = {"input_i": -23.0}

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value=loudness,
            ),
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            _run_normalise(fake_file, config, _noop_emit)

        mock_apply.assert_called_once()

    def test_apply_receives_correct_target(self, tmp_path):
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import _run_normalise

        target = -14.0
        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=target, tolerance=0.5)
        fake_file = tmp_path / "audio.flac"
        fake_file.write_bytes(b"\x00" * 64)
        loudness = {"input_i": -23.0}

        with (
            patch(
                "audio_normalizer.core.loudness.measure",
                return_value=loudness,
            ),
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            _run_normalise(fake_file, config, _noop_emit)

        call_args = mock_apply.call_args
        # apply(str(tmp_path), target, loudness_data) — target is second positional arg
        assert call_args[0][1] == target

    def test_apply_receives_record_snapshot_false(self, tmp_path):
        """The pipeline owns the undo snapshot, so apply() must not record
        one against the temp staging path."""
        from audio_refinery.core.models import NormaliseParams, StageConfig
        from audio_refinery.core.pipeline import _run_normalise

        config = StageConfig(declick=False, trim=False, enhance=False, normalise=True)
        config.normalise_params = NormaliseParams(target_lufs=-16.0, tolerance=0.5)
        fake_file = tmp_path / "audio.flac"
        fake_file.write_bytes(b"\x00" * 64)
        loudness = {"input_i": -23.0}

        with (
            patch("audio_normalizer.core.loudness.measure", return_value=loudness),
            patch("audio_normalizer.core.normalizer.apply") as mock_apply,
        ):
            _run_normalise(fake_file, config, _noop_emit)

        mock_apply.assert_called_once()
        assert mock_apply.call_args.kwargs["record_snapshot"] is False

    # ── boundary: exactly at tolerance edge ──────────────────────────────────

    def test_exactly_at_tolerance_boundary_is_skipped(self, tmp_path):
        # |(-16.5) - (-16.0)| == 0.5 == tolerance → should skip
        result = self._run(
            tmp_path,
            loudness_data={"input_i": -16.5},
            target_lufs=-16.0,
            tolerance=0.5,
        )
        assert result is False

    def test_just_outside_tolerance_is_applied(self, tmp_path):
        # |(-16.51) - (-16.0)| = 0.51 > 0.5 → should apply
        result = self._run(
            tmp_path,
            loudness_data={"input_i": -16.51},
            target_lufs=-16.0,
            tolerance=0.5,
        )
        assert result is True


# ── Parametric EQ stage (F-S1) ────────────────────────────────────────────────


def _rms_dbfs(segment: AudioSegment) -> float:
    """Return *segment*'s RMS level in dBFS, measured from its samples."""
    samples = np.asarray(segment.get_array_of_samples(), dtype=np.float64)
    rms = float(np.sqrt(np.mean(samples**2))) / 32768.0
    return 20.0 * float(np.log10(max(rms, 1e-12)))


class TestTheEqStageRendersTheRack:
    """The EQ stage is measured on the audio it returns, never read back."""

    @staticmethod
    def _config(bands, *, bypass: bool = False):
        from audio_refinery.core.models import StageConfig
        from audio_suite_shared.dsp_eq import EqSettings

        return StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            eq=True,
            eq_params=EqSettings(bands=tuple(bands), bypass=bypass),
        )

    def test_a_boost_band_lifts_its_frequency_by_the_gain_it_names(self) -> None:
        """A +6 dB peak at 1 kHz measures +6 dB at 1 kHz on the staged audio."""
        from audio_refinery.core.pipeline import _run_eq_stage
        from audio_suite_shared.dsp_eq import EqBand

        audio = _sine(freq=1000, duration_ms=500, amplitude=0.2)
        config = self._config([EqBand("peaking", 1000.0, 6.0, 1.0)])

        processed, message, modified = _run_eq_stage(audio, config, _noop_emit)

        assert modified is True
        assert "1 band(s)" in message
        # The stage must not resample, remix or shorten the audio it returns.
        assert len(processed) == len(audio)
        assert processed.channels == audio.channels
        assert processed.sample_width == audio.sample_width
        assert _rms_dbfs(processed) - _rms_dbfs(audio) == pytest.approx(6.0, abs=0.3)

    def test_a_cut_band_lowers_its_frequency_by_the_gain_it_names(self) -> None:
        """A -9 dB peak at 1 kHz measures -9 dB at 1 kHz on the staged audio."""
        from audio_refinery.core.pipeline import _run_eq_stage
        from audio_suite_shared.dsp_eq import EqBand

        audio = _sine(freq=1000, duration_ms=500, amplitude=0.2)
        config = self._config([EqBand("peaking", 1000.0, -9.0, 1.0)])

        processed, _message, modified = _run_eq_stage(audio, config, _noop_emit)

        assert modified is True
        assert _rms_dbfs(processed) - _rms_dbfs(audio) == pytest.approx(-9.0, abs=0.3)

    def test_a_bypassed_rack_returns_the_same_signal(self) -> None:
        """Bypass is bit-transparent and reports no modification."""
        from audio_refinery.core.pipeline import _run_eq_stage
        from audio_suite_shared.dsp_eq import EqBand

        audio = _sine(freq=1000, duration_ms=200)
        config = self._config([EqBand("peaking", 1000.0, 6.0, 1.0)], bypass=True)

        processed, message, modified = _run_eq_stage(audio, config, _noop_emit)

        assert processed is audio
        assert modified is False
        assert "bypassed" in message


# Changed in 2.7.0: the dynamics stage renders and reports (F-S2).
class TestDynamicsStage:
    """The stage renders through the engine and reports what it measured."""

    @staticmethod
    def _config(**kwargs: object) -> StageConfig:
        return StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            dynamics=True,
            **kwargs,
        )

    def test_a_loud_tone_is_reduced_and_reported(self) -> None:
        from audio_refinery.core.pipeline import _run_dynamics_stage
        from audio_suite_shared.dsp_dynamics import CompressorSettings

        audio = _sine(freq=1000, duration_ms=500, amplitude=0.5)
        config = self._config(
            compressor_params=CompressorSettings(threshold_db=-20.0, ratio=4.0)
        )

        processed, message, modified = _run_dynamics_stage(audio, config, _noop_emit)

        assert modified is True
        assert "dB reduction" in message
        assert _rms_dbfs(processed) < _rms_dbfs(audio) - 1.0
        assert len(processed) == len(audio)
        assert processed.channels == audio.channels

    def test_a_bypassed_pair_returns_the_same_signal(self) -> None:
        from audio_refinery.core.pipeline import _run_dynamics_stage
        from audio_suite_shared.dsp_dynamics import (
            CompressorSettings,
            LimiterSettings,
        )

        audio = _sine(freq=1000, duration_ms=200, amplitude=0.5)
        config = self._config(
            compressor_params=CompressorSettings(bypass=True),
            limiter_params=LimiterSettings(bypass=True),
        )

        processed, message, modified = _run_dynamics_stage(audio, config, _noop_emit)

        assert processed is audio
        assert modified is False
        assert "bypassed" in message

    def test_the_limiter_ceiling_holds_on_the_staged_audio(self) -> None:
        from audio_refinery.core.pipeline import _run_dynamics_stage
        from audio_suite_shared.dsp_dynamics import (
            CompressorSettings,
            LimiterSettings,
        )

        audio = _sine(freq=1000, duration_ms=500, amplitude=0.9)
        config = self._config(
            compressor_params=CompressorSettings(bypass=True),
            limiter_params=LimiterSettings(ceiling_dbtp=-6.0),
        )

        processed, _message, modified = _run_dynamics_stage(audio, config, _noop_emit)

        assert modified is True
        assert processed.max_dBFS <= -6.0 + 0.2


# ── Neural broadband engine (2.8.0) ──────────────────────────────────────────


def _install_fake_rnnoise(
    monkeypatch: pytest.MonkeyPatch, *, gain: float = 0.5
) -> None:
    """Register a fake ``pyrnnoise`` that scales each frame by *gain*."""
    module = types.ModuleType("pyrnnoise")

    class _FakeRNNoise:
        def __init__(self, sample_rate: int) -> None:
            self.sample_rate = sample_rate

        def denoise_chunk(self, chunk: Any, partial: bool = False) -> Any:
            array = np.atleast_2d(np.asarray(chunk, dtype=np.int16))
            processed = np.rint(array.astype(np.float64) * gain).astype(np.int16)
            for start in range(0, processed.shape[1], 480):
                frame = processed[:, start : start + 480]
                yield np.zeros((array.shape[0], 1), dtype=np.float32), frame

    module.RNNoise = _FakeRNNoise  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyrnnoise", module)


def _neural_stage_config() -> StageConfig:
    """A run whose only stage is the RNNoise broadband engine."""
    from noise_reduction.core.models import RNNOISE_ENGINE, NoiseReductionParams

    return StageConfig(
        declick=False,
        trim=False,
        enhance=False,
        normalise=False,
        reduce_noise=True,
        noise_reduction_params=NoiseReductionParams(
            reduce_broadband=True,
            broadband_engine=RNNOISE_ENGINE,
        ),
    )


def _dpdfnet_stage_config() -> StageConfig:
    """A run whose only stage is the DPDFNet broadband engine."""
    from noise_reduction.core.models import DPDFNET_ENGINE, NoiseReductionParams

    return StageConfig(
        declick=False,
        trim=False,
        enhance=False,
        normalise=False,
        reduce_noise=True,
        noise_reduction_params=NoiseReductionParams(
            reduce_broadband=True,
            broadband_engine=DPDFNET_ENGINE,
        ),
    )


def _install_fake_dpdfnet(
    monkeypatch: pytest.MonkeyPatch, *, gain: float = 0.5
) -> None:
    """Register a fake ``dpdfnet`` whose ``enhance`` scales each channel."""
    module = types.ModuleType("dpdfnet")

    def _enhance(
        audio: Any, sample_rate: int, *, model: str, attn_limit_db: float | None = None
    ) -> Any:
        array = np.asarray(audio, dtype=np.float32).reshape(-1)
        assert model == "dpdfnet2_48khz_hr"
        return (array * gain).astype(np.float32)

    module.enhance = _enhance  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dpdfnet", module)


class TestNoiseReductionEngine:
    """The stage names the engine it ran and states the neural output's depth."""

    def test_the_neural_stage_names_the_engine_and_its_depth(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage

        _install_fake_rnnoise(monkeypatch)
        audio = _sine(duration_ms=300)

        out, msg, modified = _run_noise_reduction_stage(
            audio, _neural_stage_config(), _noop_emit, Path("song.wav")
        )

        assert modified is True
        assert out is not audio
        assert "broadband=rnnoise" in msg
        assert "16-bit output" in msg
        assert "Attenuated" in msg

    def test_a_legacy_stored_engine_reports_rnnoise(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage

        _install_fake_rnnoise(monkeypatch)
        config = _neural_stage_config()
        config.noise_reduction_params.broadband_engine = "neural"

        _out, msg, modified = _run_noise_reduction_stage(
            _sine(duration_ms=300), config, _noop_emit, Path("song.wav")
        )

        assert modified is True
        assert "broadband=rnnoise" in msg

    def test_the_spectral_stage_reports_the_profile_engine(self) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_hum=True,
                hum_frequency=60,
                hum_harmonics=3,
            ),
        )

        _out, msg, modified = _run_noise_reduction_stage(
            _sine(freq=60, duration_ms=400, amplitude=0.4),
            config,
            _noop_emit,
            Path("hum.wav"),
        )

        assert modified is True
        assert "hum=on" in msg
        assert "broadband=off" in msg
        assert "16-bit output" not in msg

    def test_a_missing_model_fails_the_stage_by_name(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from audio_suite_shared.exceptions import AudioProcessingError

        monkeypatch.setitem(sys.modules, "pyrnnoise", None)

        with pytest.raises(AudioProcessingError) as excinfo:
            _run_noise_reduction_stage(
                _sine(duration_ms=100), _neural_stage_config(), _noop_emit
            )
        assert "pyrnnoise" in str(excinfo.value)

    def test_a_24_bit_source_is_refused_with_both_depths(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A 24-bit source is refused by name, naming both depths.

        The fake model is installed so the depth check is what refuses the
        file: without it the stage reports the missing dependency first, which
        a host with the ``ml`` extra never showed and CI, which has none, did.
        """
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from audio_suite_shared.exceptions import AudioProcessingError

        _install_fake_rnnoise(monkeypatch)
        source = tmp_path / "wide.wav"
        _sine(duration_ms=200).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s24le"]
        )

        with pytest.raises(AudioProcessingError) as excinfo:
            _run_noise_reduction_stage(
                AudioSegment.from_file(str(source)),
                _neural_stage_config(),
                _noop_emit,
                source,
            )
        message = str(excinfo.value)

        assert "wide.wav" in message
        assert "24-bit" in message
        assert "16-bit" in message

    def test_the_batch_refuses_a_missing_model_before_any_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from queue import Queue

        from audio_refinery.core.file_processor import run_pipeline
        from audio_refinery.core.registry import CompletionRegistry

        monkeypatch.setitem(sys.modules, "pyrnnoise", None)
        source = tmp_path / "one.wav"
        _sine(duration_ms=200).export(str(source), format="wav")
        before = source.read_bytes()
        on_error = MagicMock()
        on_progress = MagicMock()
        on_complete = MagicMock()

        run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path,
            config=_neural_stage_config(),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=Queue(),
            on_progress=on_progress,
            on_complete=on_complete,
            on_error=on_error,
        )

        on_error.assert_called_once()
        assert "pyrnnoise" in on_error.call_args[0][0]
        on_progress.assert_not_called()
        on_complete.assert_not_called()
        # "Before any file" means the source is untouched, not merely unreported.
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["one.wav"]

    def test_a_16_bit_source_is_written_at_16_bit_resolution(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A wider source is refused earlier, so the written file is decoded here.

        The model works in 16-bit and REFINE's export preserves the source's
        depth, so the only run that can reach the write is a 16-bit one.  Read
        the depth back off the file rather than trusting the config that fed it.
        """
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        _install_fake_rnnoise(monkeypatch)
        source = tmp_path / "song.wav"
        _sine(duration_ms=300).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s16le"]
        )

        result = process_file(source, source, _neural_stage_config())

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is True
        assert AudioSegment.from_file(str(source)).sample_width == 2

    def test_a_neural_dry_run_measures_and_writes_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A dry run runs the stage for its numbers, then leaves the file alone.

        Everything the live path checks has passed here - the model is
        installed and the source is 16-bit - so ``dry_run`` is the only
        difference.  The source's bytes prove nothing was written, and the
        stage line proves the neural engine really ran for its measurement
        rather than being skipped and reported as an empty success.
        """
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        _install_fake_rnnoise(monkeypatch)
        source = tmp_path / "song.wav"
        _sine(duration_ms=300).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s16le"]
        )
        before = source.read_bytes()
        config = _neural_stage_config()
        config.dry_run = True

        result = process_file(source, source, config)

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is False
        message = next(s.message for s in result.stages if s.stage == "Noise Reduction")
        assert "broadband=rnnoise" in message
        assert "16-bit output" in message
        assert "dB" in message
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["song.wav"]

    def test_the_written_file_measures_the_reduction_on_each_channel(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Decode the file the run wrote and measure every channel's own RMS.

        The result object is the code's own claim; the file on disk is the
        outcome.  The source's two channels carry different levels, so a stage
        that processed one channel, downmixed them or reported a figure it never
        wrote changes the pair of measurements, not just the total: the fake
        model halves every frame, and each channel's decoded RMS must show that
        halving.
        """
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file
        from audio_suite_shared import audio_probe

        _install_fake_rnnoise(monkeypatch, gain=0.5)
        source = tmp_path / "song.wav"
        written = tmp_path / "song - denoised.wav"
        left = _sine(freq=440, duration_ms=400, amplitude=0.5)
        right = _sine(freq=880, duration_ms=400, amplitude=0.25)
        AudioSegment.from_mono_audiosegments(left, right).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s16le"]
        )

        before, rate = audio_probe.decode_samples(str(source))
        result = process_file(source, written, _neural_stage_config())
        after, written_rate = audio_probe.decode_samples(str(written))

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is True
        assert written_rate == rate
        assert before.shape == after.shape
        assert before.shape[1] == 2

        def _rms_channel(frames: Any, channel: int) -> float:
            samples = np.asarray(frames[:, channel], dtype=np.float64)
            return float(np.sqrt(np.mean(np.square(samples))))

        rms_before = [_rms_channel(before, channel) for channel in range(2)]
        rms_after = [_rms_channel(after, channel) for channel in range(2)]

        # The fixture's channels differ by 6 dB, so a per-channel measurement is
        # the only reading that can be right.
        assert rms_before[0] > rms_before[1] * 1.8
        for channel in range(2):
            assert rms_after[channel] == pytest.approx(
                rms_before[channel] * 0.5, rel=0.02
            )
            drop_db = 20.0 * np.log10(rms_after[channel] / rms_before[channel])
            assert drop_db == pytest.approx(-6.02, abs=0.5)

    def test_the_opt_in_narrows_a_wider_source_and_the_file_proves_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The opt-in is the only way a 24-bit source reaches the writer.

        The report must not be the evidence: decode the file the run wrote and
        read its own sample width, then check the stage line states the change.
        """
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        _install_fake_rnnoise(monkeypatch)
        source = tmp_path / "wide.wav"
        written = tmp_path / "wide - denoised.wav"
        _sine(duration_ms=300).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s24le"]
        )
        config = _neural_stage_config()
        config.noise_reduction_params.allow_16bit_output = True

        result = process_file(source, written, config)

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is True
        assert AudioSegment.from_file(str(written)).sample_width == 2
        message = next(s.message for s in result.stages if s.stage == "Noise Reduction")
        assert "16-bit output" in message
        assert "narrowed from a 24-bit source" in message

    def test_the_dpdfnet_stage_names_its_engine_and_no_16_bit_suffix(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage

        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        audio = _sine(duration_ms=300)

        out, msg, modified = _run_noise_reduction_stage(
            audio, _dpdfnet_stage_config(), _noop_emit, Path("song.wav")
        )

        assert modified is True
        assert out is not audio
        assert "broadband=dpdfnet" in msg
        assert "16-bit output" not in msg
        assert "Attenuated" in msg
        assert "dB" in msg

    def test_dpdfnet_accepts_a_24_bit_source_without_the_opt_in(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """DPDFNet returns float, so a wide source is not refused or narrowed."""
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        source = tmp_path / "wide.wav"
        written = tmp_path / "wide - denoised.wav"
        _sine(duration_ms=300).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s24le"]
        )

        result = process_file(source, written, _dpdfnet_stage_config())

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is True
        message = next(s.message for s in result.stages if s.stage == "Noise Reduction")
        assert "broadband=dpdfnet" in message
        assert "16-bit output" not in message
        assert "narrowed from" not in message
        from audio_suite_shared.audio_formats import source_bit_depth

        assert source_bit_depth(str(written)) == 24

    def test_the_dpdfnet_written_file_measures_each_channel(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The written stereo file keeps rate, length and both channel levels."""
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file
        from audio_suite_shared import audio_probe

        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        source = tmp_path / "song.wav"
        written = tmp_path / "song - denoised.wav"
        left = _sine(freq=440, duration_ms=400, amplitude=0.5)
        right = _sine(freq=880, duration_ms=400, amplitude=0.25)
        AudioSegment.from_mono_audiosegments(left, right).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s16le"]
        )

        before, rate = audio_probe.decode_samples(str(source))
        result = process_file(source, written, _dpdfnet_stage_config())
        after, written_rate = audio_probe.decode_samples(str(written))

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is True
        assert written_rate == rate
        assert before.shape == after.shape
        assert before.shape[1] == 2

        def _rms_channel(frames: Any, channel: int) -> float:
            samples = np.asarray(frames[:, channel], dtype=np.float64)
            return float(np.sqrt(np.mean(np.square(samples))))

        rms_before = [_rms_channel(before, channel) for channel in range(2)]
        rms_after = [_rms_channel(after, channel) for channel in range(2)]
        assert rms_before[0] > rms_before[1] * 1.8
        for channel in range(2):
            assert rms_after[channel] == pytest.approx(
                rms_before[channel] * 0.5, rel=0.02
            )

    def test_a_missing_dpdfnet_fails_the_batch_before_any_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from queue import Queue

        from audio_refinery.core.file_processor import run_pipeline
        from audio_refinery.core.registry import CompletionRegistry

        monkeypatch.setitem(sys.modules, "dpdfnet", None)
        source = tmp_path / "one.wav"
        _sine(duration_ms=200).export(str(source), format="wav")
        before = source.read_bytes()
        on_error = MagicMock()
        on_progress = MagicMock()
        on_complete = MagicMock()

        run_pipeline(
            source_dir=tmp_path,
            output_dir=tmp_path,
            config=_dpdfnet_stage_config(),
            registry=CompletionRegistry(tmp_path),
            slot_vars=[MagicMock()],
            slot_queue=Queue(),
            on_progress=on_progress,
            on_complete=on_complete,
            on_error=on_error,
        )

        on_error.assert_called_once()
        assert "dpdfnet" in on_error.call_args[0][0].lower()
        on_progress.assert_not_called()
        on_complete.assert_not_called()
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["one.wav"]

    def test_a_dpdfnet_dry_run_measures_and_writes_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import FileStatus
        from audio_refinery.core.pipeline import process_file

        _install_fake_dpdfnet(monkeypatch, gain=0.5)
        source = tmp_path / "song.wav"
        _sine(duration_ms=300).export(
            str(source), format="wav", parameters=["-c:a", "pcm_s16le"]
        )
        before = source.read_bytes()
        config = _dpdfnet_stage_config()
        config.dry_run = True

        result = process_file(source, source, config)

        assert result.status is FileStatus.DONE, result.error
        assert result.was_modified is False
        message = next(s.message for s in result.stages if s.stage == "Noise Reduction")
        assert "broadband=dpdfnet" in message
        assert "16-bit output" not in message
        assert "dB" in message
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["song.wav"]


class TestHumMeasurementReport:
    """The stage reports the measurement, not just that hum removal was on.

    The run report is built from these stage lines, so a line that names the
    mains frequency, the partial count and the strength is how the finding
    reaches the file the Results tab opens.
    """

    def test_the_stage_line_states_the_measured_hum(self) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(reduce_hum=True),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            _sine(freq=60, duration_ms=2000, amplitude=0.4), config, _noop_emit
        )

        assert modified is True
        assert "hum=on 60 Hz auto" in message
        assert "1 harmonic" in message
        assert "dB" in message

    def test_the_manual_override_reports_no_measurement(self) -> None:
        """A fixed cascade measured nothing, so it claims nothing."""
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_hum=True, hum_auto=False, hum_frequency=60
            ),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            _sine(freq=60, duration_ms=2000, amplitude=0.4), config, _noop_emit
        )

        assert modified is True
        assert "hum=on" in message
        assert "Hz auto" not in message
        assert "60 Hz manual" in message


class TestProfileWindowReport:
    """The gate says which stretch it measured, so a verdict is inspectable.

    The default window used to be the file's first 500 ms - an intro more often
    than a floor - so the line has to name the window that was actually used.
    """

    @staticmethod
    def _tone_then_hiss() -> AudioSegment:
        """A loud tone, then a faint floor: the gate touches 91 % of bins and
        removes 0.0 dB, which is a no-op wearing a result's clothes."""
        noise_fn = np.random.default_rng(5)
        time_axis = np.linspace(0.0, 2.0, FS * 2, endpoint=False)
        samples = np.zeros(FS * 2)
        samples[:FS] = 0.9 * np.sin(2 * np.pi * 1000 * time_axis[:FS])
        samples[FS:] = 0.0005 * noise_fn.standard_normal(FS)
        return AudioSegment(
            data=(samples * 32767).astype(np.int16).tobytes(),
            sample_width=2,
            frame_rate=FS,
            channels=1,
        )

    @staticmethod
    def _hiss(duration_ms: int = 2000) -> AudioSegment:
        rng = np.random.default_rng(3)
        pcm = (rng.standard_normal(int(FS * duration_ms / 1000)) * 0.2 * 32767).astype(
            np.int16
        )
        return AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=FS, channels=1
        )

    def test_the_stage_line_names_the_measured_window(self) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._hiss(), config, _noop_emit
        )

        assert modified is True
        assert "broadband=spectral" in message
        assert "profile=auto" in message
        assert " dBFS" in message

    def test_an_auto_run_that_measured_nothing_names_the_fallback(self) -> None:
        """A file below the analysis floor keeps the configured region.

        The line must say that, not report a manual region: the user left Auto
        on, and "profile=manual" would credit a choice nobody made.
        """
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._hiss(200), config, _noop_emit
        )

        assert modified is True
        assert "profile=auto none measured, used 0-500 ms" in message

    def test_the_manual_region_is_named_as_the_override(self) -> None:
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_broadband=True,
                profile_auto=False,
                noise_start_ms=100,
                noise_end_ms=900,
            ),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._hiss(), config, _noop_emit
        )

        assert modified is True
        assert "profile=manual 100-900 ms" in message
        assert "profile=auto" not in message

    def test_the_line_states_the_gate_measurement(self) -> None:
        """The gate's own attenuation and the share of bins it suppressed."""
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._hiss(), config, _noop_emit
        )

        assert modified is True
        assert "gate=" in message
        assert "bins=" in message
        assert "%" in message

    def test_a_run_that_found_no_hum_says_so(self) -> None:
        """\"hum=on\" alone would hide that the detector measured nothing."""
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(
                reduce_hum=True, reduce_broadband=True
            ),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._hiss(), config, _noop_emit
        )

        assert modified is True
        assert "hum=on none detected" in message

    def test_a_stage_that_removed_nothing_audible_warns(self) -> None:
        """A written-but-unchanged file must not read as a clean one."""
        from audio_refinery.core.pipeline import _run_noise_reduction_stage
        from noise_reduction.core.models import NoiseReductionParams

        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=True,
            noise_reduction_params=NoiseReductionParams(reduce_broadband=True),
        )

        _audio, message, modified = _run_noise_reduction_stage(
            self._tone_then_hiss(), config, _noop_emit
        )

        assert modified is True
        assert "WARNING: removed under 0.5 dB" in message
        assert "bins=91%" in message


class TestChannelPreservationGuard:
    """F-S6: a stage that downmixes must refuse, not write a narrower file."""

    def test_a_downmixed_result_is_refused_before_the_write(self) -> None:
        from audio_refinery.core.pipeline import _ensure_channel_count
        from audio_suite_shared.audio_conversion import numpy_to_segment
        from audio_suite_shared.exceptions import AudioConfigurationError

        downmixed = numpy_to_segment(np.zeros((2, 100)), FS, num_channels=2)
        with pytest.raises(AudioConfigurationError) as refusal:
            _ensure_channel_count(downmixed, 6, Path("album") / "track.wav")
        assert "6" in str(refusal.value)
        assert "2" in str(refusal.value)

    def test_a_preserved_layout_passes(self) -> None:
        from audio_refinery.core.pipeline import _ensure_channel_count
        from audio_suite_shared.audio_conversion import numpy_to_segment

        preserved = numpy_to_segment(np.zeros((6, 100)), FS, num_channels=6)
        _ensure_channel_count(preserved, 6, Path("album") / "track.wav")


# Changed in 3.4.0: in-place undo restores the rewritten audio, not only tags.
def test_in_place_undo_restores_the_original_audio_and_tags(tmp_path):
    from audio_refinery.core.models import FileStatus
    from audio_refinery.core.pipeline import process_file
    from audio_suite_shared.batch_undo import BatchUndoLog, active_batch

    undo_db = tmp_path / "undo.db"
    src = tmp_path / "song.mp3"
    original = b"ORIGINAL-AUDIO-AND-TAGS"
    src.write_bytes(original)
    audio = _sine()
    audio.export = MagicMock()

    def _write_output(_audio, path, *_args, **_kwargs):
        Path(path).write_bytes(b"REWRITTEN-AUDIO")

    with (
        patch("audio_refinery.core.pipeline.read_tags_raw", return_value={}),
        patch("audio_refinery.core.pipeline.write_tags_raw"),
        patch("audio_refinery.core.pipeline.AudioSegment") as mock_seg_cls,
        patch("audio_refinery.core.pipeline._write_output", side_effect=_write_output),
        patch(
            "audio_refinery.core.pipeline._run_enhance",
            return_value=(audio, -15.0, -13.0),
        ),
    ):
        mock_seg_cls.from_file.return_value = audio
        with active_batch("audio_refinery", "tag_edit", db_path=undo_db):
            result = process_file(
                source_path=src,
                output_path=src,
                config=_config_enhance_only(),
                on_progress=_noop_emit,
            )

    assert result.status == FileStatus.DONE
    assert src.read_bytes() == b"REWRITTEN-AUDIO"
    with BatchUndoLog(db_path=undo_db) as log:
        batches = log.list_batches(limit=5)
        assert len(batches) == 1
        records = log.get_batch_records(batches[0].batch_id)
        assert records[0].file_action == "overwrite"
        reverted = log.revert_batch(batches[0].batch_id)
    assert reverted.reverted == 1
    assert src.read_bytes() == original
