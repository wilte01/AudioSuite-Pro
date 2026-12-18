"""Tests for the Waveform Editor's batch file processing.

Changed in 3.6.0: new tests for Waveform Editor batch processing (WP-1).
"""

from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
import soundfile as sf

from audio_suite_shared.waveform_edits import EditError
from waveform_editor.core import file_processor
from waveform_editor.core.audio_io import LoadedAudio
from waveform_editor.core.file_processor import (
    BatchOptions,
    iter_audio_files,
    output_format_for,
    output_path_for,
    process_files,
    restore_in_place,
    run_batch,
    save_copy,
    save_in_place,
)


def _write_tone(
    path: Path,
    *,
    frames: int = 800,
    sample_rate: int = 8000,
    channels: int = 1,
    subtype: str = "PCM_16",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(frames, dtype=np.float64) / sample_rate
    mono = 0.4 * np.sin(2.0 * math.pi * 220.0 * t)
    data = np.tile(mono, (channels, 1))
    fmt = "WAV" if path.suffix.lower() == ".wav" else "FLAC"
    sf.write(str(path), data.T, sample_rate, format=fmt, subtype=subtype)
    return path


def _frames(path: Path) -> int:
    return int(sf.info(str(path)).frames)


class TestDiscoveryAndNaming:
    def test_iter_audio_files_walks_recursively_sorted(self, tmp_path: Path) -> None:
        first = _write_tone(tmp_path / "a" / "one.wav")
        second = _write_tone(tmp_path / "b" / "two.wav")
        (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
        assert iter_audio_files(tmp_path) == sorted([str(first), str(second)])
        assert iter_audio_files(first) == [str(first)]
        assert iter_audio_files(tmp_path / "notes.txt") == []

    def test_missing_path_raises(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            iter_audio_files(tmp_path / "missing")

    @pytest.mark.parametrize(
        ("name", "requested", "expected"),
        [
            ("song.wav", "auto", "wav"),
            ("song.flac", "auto", "flac"),
            ("song.wav", "flac", "flac"),
            ("song.flac", "wav", "wav"),
            ("song.mp3", "auto", "flac"),
            ("song.mp3", "wav", "wav"),
        ],
    )
    def test_output_format_for(self, name: str, requested: str, expected: str) -> None:
        assert output_format_for(Path(name), requested) == expected

    def test_output_format_for_refuses_unknown_choice(self) -> None:
        with pytest.raises(EditError, match="Format must be one of"):
            output_format_for(Path("song.wav"), "mp3")

    def test_output_path_for_beside_source_and_in_folder(self, tmp_path: Path) -> None:
        source = tmp_path / "album" / "song.flac"
        assert output_path_for(source, "", "wav") == (
            tmp_path / "album" / "song_edited.wav"
        )
        out = tmp_path / "out"
        assert output_path_for(source, str(out), "flac") == (out / "song_edited.flac")


class TestBatchDryRun:
    def test_dry_run_plans_without_writing_or_creating(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "library" / "track.wav")
        out = tmp_path / "out"
        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        options = BatchOptions(edits="delete:0.01-0.02", output_dir=str(out))
        result = run_batch(source, options, dry_run=True)
        assert result.total == 1
        assert result.errors == 0
        assert result.planned == 1
        assert result.written == 0
        outcome = result.files[0]
        assert outcome.status == "planned"
        assert outcome.output == str(out / "track_edited.wav")
        assert outcome.report is not None
        assert outcome.report.sample_count == 720
        assert not out.exists()
        assert list((tmp_path / "library").iterdir()) == [source]
        snapshot.assert_not_called()

    def test_dry_run_in_place_snapshots_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        before = source.read_bytes()
        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        options = BatchOptions(edits="gain:-3", in_place=True)
        result = run_batch(source, options, dry_run=True)
        assert result.files[0].status == "planned"
        assert result.files[0].output == str(source)
        assert source.read_bytes() == before
        snapshot.assert_not_called()


class TestBatchLive:
    def test_copy_beside_source_leaves_original_alone(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav", frames=800)
        before = source.read_bytes()
        result = run_batch(source, BatchOptions(edits="crop:0.02-0.05"), dry_run=False)
        assert result.written == 1
        assert result.errors == 0
        outcome = result.files[0]
        assert outcome.status == "written"
        destination = Path(outcome.output)
        assert destination == tmp_path / "track_edited.wav"
        assert _frames(destination) == 240
        assert source.read_bytes() == before
        assert outcome.report is not None
        assert outcome.report.sample_count == 240

    def test_copy_into_output_folder_and_forced_format(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        out = tmp_path / "nested" / "out"
        options = BatchOptions(edits="gain:-3", output_dir=str(out), format="flac")
        result = run_batch(source, options, dry_run=False)
        assert result.written == 1
        destination = out / "track_edited.flac"
        assert Path(result.files[0].output) == destination
        assert destination.is_file()
        assert sf.info(str(destination)).format == "FLAC"

    def test_copy_preserves_wav_subtype(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav", subtype="PCM_24")
        result = run_batch(source, BatchOptions(edits="gain:-1"), dry_run=False)
        destination = Path(result.files[0].output)
        assert sf.info(str(destination)).subtype == "PCM_24"

    def test_in_place_rewrites_source_and_snapshots(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav", frames=800)
        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        options = BatchOptions(edits="delete:0.01-0.02", in_place=True)
        result = run_batch(source, options, dry_run=False)
        assert result.written == 1
        assert result.files[0].output == str(source)
        assert _frames(source) == 720
        snapshot.assert_called_once_with(str(source), "waveform_edit")
        leftovers = list(tmp_path.glob("*.waveform_tmp*")) + list(
            tmp_path.glob(".*waveform_tmp*")
        )
        assert leftovers == []

    def test_in_place_flac_rewrites_source(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.flac", subtype="PCM_24")
        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        result = run_batch(
            source, BatchOptions(edits="gain:-3", in_place=True), dry_run=False
        )
        assert result.written == 1
        assert sf.info(str(source)).format == "FLAC"
        assert sf.info(str(source)).subtype == "PCM_24"
        snapshot.assert_called_once()

    def test_in_place_refuses_non_wav_flac_per_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "song.mp3"
        source.write_bytes(b"fake")
        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        result = run_batch(
            source, BatchOptions(edits="gain:-1", in_place=True), dry_run=False
        )
        assert result.errors == 1
        assert result.files[0].status == "failed"
        assert "only WAV and FLAC" in result.files[0].error
        assert source.read_bytes() == b"fake"
        snapshot.assert_not_called()

    def test_other_container_is_written_as_flac(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "song.mp3"
        source.write_bytes(b"fake")
        audio = np.full((1, 100), 0.2, dtype=np.float64)

        def _fake_load(path: str) -> LoadedAudio:
            del path
            return LoadedAudio(audio=audio, sample_rate=8000)

        monkeypatch.setattr(file_processor, "load_audio", _fake_load)
        result = run_batch(source, BatchOptions(edits="crop:0-0.01"), dry_run=False)
        assert result.written == 1
        destination = tmp_path / "song_edited.flac"
        assert Path(result.files[0].output) == destination
        assert destination.is_file()
        assert sf.info(str(destination)).format == "FLAC"
        assert sf.info(str(destination)).subtype == "PCM_16"

    def test_one_bad_file_does_not_stop_the_batch(self, tmp_path: Path) -> None:
        _write_tone(tmp_path / "good.wav")
        bad = tmp_path / "bad.wav"
        bad.write_bytes(b"not audio")
        result = run_batch(tmp_path, BatchOptions(edits="gain:-3"), dry_run=False)
        statuses = {Path(f.source).name: f.status for f in result.files}
        assert statuses == {"good.wav": "written", "bad.wav": "failed"}
        assert result.errors == 1
        assert result.written == 1
        assert result.processed == 2
        assert result.total == 2
        assert result.planned == 0
        good_outcome = next(f for f in result.files if f.status == "written")
        assert good_outcome.to_json()["status"] == "written"
        failed = next(f for f in result.files if f.status == "failed")
        assert failed.output == ""
        assert failed.error
        assert failed.report is None

    def test_paste_without_copy_is_a_per_file_failure(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        result = run_batch(source, BatchOptions(edits="paste:end"), dry_run=False)
        assert result.errors == 1
        assert "earlier copy" in result.files[0].error
        assert not (tmp_path / "track_edited.wav").exists()

    def test_invalid_script_fails_before_reading_files(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        with pytest.raises(EditError, match="Unknown edit operation"):
            process_files([source], BatchOptions(edits="nope:0-1"), dry_run=True)

    def test_invalid_format_fails_before_reading_files(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        with pytest.raises(EditError, match="Format must be one of"):
            process_files(
                [source], BatchOptions(edits="gain:-1", format="mp3"), dry_run=True
            )

    def test_output_folder_error_is_per_file(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        not_a_folder = tmp_path / "blocked"
        not_a_folder.write_text("x", encoding="utf-8")
        result = run_batch(
            source,
            BatchOptions(edits="gain:-1", output_dir=str(not_a_folder)),
            dry_run=False,
        )
        assert result.errors == 1
        assert result.files[0].status == "failed"

    def test_in_place_refuses_output_folder_before_reading(
        self, tmp_path: Path
    ) -> None:
        """Changed in 3.6.0: the core rejects the conflict, not just the card."""
        source = _write_tone(tmp_path / "track.wav")
        out = tmp_path / "out"
        with pytest.raises(EditError, match="output folder"):
            run_batch(
                source,
                BatchOptions(edits="gain:-1", output_dir=str(out), in_place=True),
                dry_run=False,
            )
        assert not out.exists()

    def test_in_place_refuses_explicit_format_before_reading(
        self, tmp_path: Path
    ) -> None:
        """Changed in 3.6.0: an explicit format cannot reach in-place writes."""
        source = _write_tone(tmp_path / "track.wav")
        with pytest.raises(EditError, match="source format"):
            run_batch(
                source,
                BatchOptions(edits="gain:-1", format="flac", in_place=True),
                dry_run=False,
            )


class TestSaveHelpers:
    """Changed in 3.6.0: Save As and Save over original helpers (WP-1)."""

    def test_save_copy_creates_the_folder_and_keeps_the_subtype(
        self, tmp_path: Path
    ) -> None:
        audio = np.array([[0.25, -0.25, 0.5, -0.5]], dtype=np.float64)
        destination = tmp_path / "out" / "copy.wav"

        written = save_copy(destination, audio, 8000, fmt="wav", subtype="PCM_24")

        assert written == destination
        assert destination.is_file()
        info = sf.info(str(destination))
        assert info.format == "WAV"
        assert info.subtype == "PCM_24"
        assert info.frames == 4
        assert info.samplerate == 8000

    def test_save_copy_flac_falls_back_from_a_float_subtype(
        self, tmp_path: Path
    ) -> None:
        audio = np.array([[0.25, -0.25, 0.5, -0.5]], dtype=np.float64)
        destination = save_copy(
            tmp_path / "copy.flac", audio, 8000, fmt="FLAC", subtype="FLOAT"
        )
        info = sf.info(str(destination))
        assert info.format == "FLAC"
        assert info.subtype == "PCM_16"

    def test_save_copy_refuses_an_unknown_format(self, tmp_path: Path) -> None:
        destination = tmp_path / "copy.ogg"
        with pytest.raises(EditError, match="Unsupported output format"):
            save_copy(
                destination,
                np.ones((1, 4), dtype=np.float64),
                8000,
                fmt="OGG",
            )
        assert not destination.exists()

    def test_save_in_place_refuses_other_containers(self, tmp_path: Path) -> None:
        source = tmp_path / "song.mp3"
        source.write_bytes(b"fake")
        with pytest.raises(EditError, match="WAV and FLAC"):
            save_in_place(source, np.ones((1, 4), dtype=np.float64), 8000)
        assert source.read_bytes() == b"fake"

    def test_save_in_place_records_a_batch_that_restores_the_source(
        self, tmp_path: Path
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        before = source.read_bytes()
        audio = np.array([[0.1, -0.1, 0.1, -0.1]], dtype=np.float64)

        batch_id = save_in_place(source, audio, 8000, subtype="PCM_16")

        assert batch_id
        assert source.read_bytes() != before
        assert _frames(source) == 4
        result = restore_in_place(batch_id)
        assert result.reverted == 1
        assert result.failed == 0
        assert source.read_bytes() == before
