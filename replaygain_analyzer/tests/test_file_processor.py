"""test_file_processor.py

Tests for replaygain_analyzer.core.file_processor's album-gain write phase.

Changed in 2.1.7 (backlog A1): album loudness is the integrated loudness of the
album's *combined signal*, measured in one FFmpeg pass, because the
duration-weighted formula is only an approximation of a gated measurement. The
benchmark below builds a two-track folder whose quiet track falls below the
combined signal's relative gate and pins the measured difference, so the
approximation cannot quietly come back as the primary route.

Changed in 3.2.0: ``TestScanScope`` pins the shared discovery's flat
default and the per-folder grouping a recursive run reports (REC-2).

Changed in 3.8.0: ``TestTagMode`` pins the tag mode reaching the writer, the
named R128 refusal for non-Opus files and tag errors in the run total (plan
WP-11).
"""

from __future__ import annotations

import math
import threading
from pathlib import Path
from queue import Queue
from unittest.mock import patch

import numpy as np
import pytest
from mutagen.flac import FLAC
from pydub import AudioSegment

from replaygain_analyzer.core.ffmpeg_metrics import (
    get_metrics,
    measure_album_loudness,
)
from replaygain_analyzer.core.file_processor import _write_worker, _WriteJob
from replaygain_analyzer.core.gain_calculator import calculate_album_gain

SAMPLE_RATE = 44100
TARGET_LUFS = -14.0

# Measured on the fixture below (20 s at -10 dBFS + 20 s at -35 dBFS): the
# weighted formula lands 3.00 dB below the combined signal's gated loudness,
# because the quiet track falls under the combined signal's relative gate and
# contributes nothing there while still dragging the mean-square average down.
# A mostly-silent-tail album measured 2.33 dB apart in the same session.
MEASURED_APPROXIMATION_ERROR_DB = 3.0


def _write_tone(path: Path, seconds: float, level_dbfs: float) -> str:
    """Write a mono 440 Hz tone at ``level_dbfs`` as a real FLAC file."""
    frames = int(SAMPLE_RATE * seconds)
    t = np.arange(frames) / SAMPLE_RATE
    amplitude = 10 ** (level_dbfs / 20.0)
    samples = np.sin(2 * np.pi * 440.0 * t) * amplitude
    pcm = (samples * 32767).astype(np.int16)
    AudioSegment(
        data=pcm.tobytes(),
        sample_width=2,
        frame_rate=SAMPLE_RATE,
        channels=1,
    ).export(str(path), format="flac")
    return str(path)


@pytest.fixture()
def album(tmp_path: Path) -> tuple[str, list[str]]:
    folder = tmp_path / "album"
    folder.mkdir()
    paths = [
        _write_tone(folder / "01 loud.flac", 20.0, -10.0),
        _write_tone(folder / "02 quiet.flac", 20.0, -35.0),
    ]
    return str(folder), paths


def _measure(paths: list[str]) -> list[dict[str, object]]:
    files_data: list[dict[str, object]] = []
    for path in paths:
        lufs, peak, duration_s = get_metrics(path)
        assert lufs is not None and duration_s is not None
        files_data.append(
            {
                "name": Path(path).name,
                "path": path,
                "lufs": lufs,
                "peak": peak,
                "duration_s": duration_s,
                "track_gain": TARGET_LUFS - lufs,
            }
        )
    return files_data


def _write(folder: str, files_data: list[dict[str, object]]) -> dict[str, object]:
    captured: dict[str, object] = {}

    def _capture(**kwargs: object) -> None:
        captured.update(kwargs)

    _write_worker(
        _WriteJob(
            folder_path=folder,
            files_data=files_data,
            target_lufs=TARGET_LUFS,
            is_dry_run=False,
            apply_lossless_gain=False,
            on_folder_complete=_capture,
            lock=None,  # type: ignore[arg-type]  # unused by the write phase
            undo_batch=None,
        )
    )
    return captured


class TestAlbumGainBenchmark:
    """A1: the weighted formula is a fallback, never the primary album measure."""

    def test_approximation_is_measurably_wrong_on_an_uneven_album(self, album):
        folder, paths = album
        files_data = _measure(paths)

        combined = measure_album_loudness(paths)
        assert combined is not None, "FFmpeg could not measure the combined album"

        weighted_gain, _, weighted_str, _ = calculate_album_gain(
            TARGET_LUFS,
            [float(f["lufs"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["peak"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["duration_s"]) for f in files_data],  # type: ignore[arg-type]
        )
        combined_gain, _, combined_str, _ = calculate_album_gain(
            TARGET_LUFS,
            [float(f["lufs"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["peak"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["duration_s"]) for f in files_data],  # type: ignore[arg-type]
            album_lufs=combined,
        )

        error = abs(weighted_gain - combined_gain)
        print(
            f"\n[A1] weighted {weighted_str} ({weighted_gain:+.2f} dB) vs "
            f"combined {combined_str} ({combined_gain:+.2f} dB) "
            f"-> {error:.2f} dB apart"
        )
        assert error == pytest.approx(MEASURED_APPROXIMATION_ERROR_DB, abs=0.3), (
            "the fixture must keep exercising the gating difference: "
            f"weighted {weighted_str} vs combined {combined_str}"
        )

        captured = _write(folder, files_data)
        assert captured["album_gain_str"] == combined_str
        assert captured["album_gain_str"] != weighted_str
        assert "measured from: combined signal" in str(captured["log_header"])

        # The tag on disk carries the combined measurement, not the approximation.
        audio = FLAC(paths[0])
        assert audio.tags is not None
        assert audio.tags["REPLAYGAIN_ALBUM_GAIN"] == [combined_str]

    def test_unreadable_combined_signal_falls_back_to_weighted_formula(self, album):
        folder, paths = album
        files_data = _measure(paths)

        weighted_gain, _, weighted_str, _ = calculate_album_gain(
            TARGET_LUFS,
            [float(f["lufs"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["peak"]) for f in files_data],  # type: ignore[arg-type]
            [float(f["duration_s"]) for f in files_data],  # type: ignore[arg-type]
        )
        assert math.isfinite(weighted_gain)

        with patch(
            "replaygain_analyzer.core.file_processor.measure_album_loudness",
            return_value=None,
        ):
            captured = _write(folder, files_data)

        assert captured["album_gain_str"] == weighted_str
        assert "measured from: duration-weighted fallback" in str(
            captured["log_header"]
        )
        audio = FLAC(paths[0])
        assert audio.tags is not None
        assert audio.tags["REPLAYGAIN_ALBUM_GAIN"] == [weighted_str]


class TestScanScope:
    """The run's scan scope reaches discovery; off is the default (REC-2)."""

    @staticmethod
    def _run(tmp_path, monkeypatch, **kwargs):
        from queue import Queue

        from replaygain_analyzer.core import file_processor as fp

        seen: dict[str, object] = {}

        def _discover(dir_path, extensions=None, *, recursive=None):
            seen["recursive"] = recursive
            return []

        monkeypatch.setattr(fp, "discover_by_folder", _discover)
        errors: list[str] = []
        fp.run_analysis(
            dir_path=str(tmp_path),
            target_lufs=-16.0,
            is_dry_run=True,
            slot_vars=[],
            slot_queue=Queue(),
            on_progress=lambda **payload: None,
            on_folder_complete=lambda **payload: None,
            on_complete=lambda **payload: None,
            on_error=errors.append,
            **kwargs,
        )
        return seen, errors

    def test_off_scans_the_selected_folder_only(self, tmp_path, monkeypatch):
        seen, errors = self._run(tmp_path, monkeypatch)

        assert seen["recursive"] is False
        assert errors, "an empty scan must fail loudly, not pass silently"

    def test_on_scans_the_tree(self, tmp_path, monkeypatch):
        seen, _errors = self._run(tmp_path, monkeypatch, recursive=True)

        assert seen["recursive"] is True


class TestTagMode:
    """The tag mode reaches Phase 2 and R128 refuses non-Opus files."""

    @staticmethod
    def _files(tmp_path: Path, name: str = "t.flac") -> list[dict[str, object]]:
        path = _write_tone(tmp_path / name, 0.5, -10.0)
        return [
            {
                "name": name,
                "path": path,
                "lufs": -18.0,
                "peak": -0.5,
                "duration_s": 0.5,
                "track_gain": 2.0,
            }
        ]

    @staticmethod
    def _write(tmp_path: Path, files_data, **kwargs) -> dict[str, object]:
        captured: dict[str, object] = {}

        def _capture(**payload: object) -> None:
            captured.update(payload)

        job_kwargs = {
            "folder_path": str(tmp_path),
            "files_data": files_data,
            "target_lufs": TARGET_LUFS,
            "is_dry_run": False,
            "apply_lossless_gain": False,
            "on_folder_complete": _capture,
            "lock": threading.Lock(),
            "undo_batch": None,
        }
        job_kwargs.update(kwargs)
        with patch(
            "replaygain_analyzer.core.file_processor.measure_album_loudness",
            return_value=-18.0,
        ):
            _write_worker(_WriteJob(**job_kwargs))
        return captured

    def test_tag_mode_reaches_the_writer(self, tmp_path):
        files_data = self._files(tmp_path)
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            return_value=(True, "TAGGED"),
        ) as write:
            captured = self._write(tmp_path, files_data, tag_mode="replaygain")

        assert write.call_args.kwargs["tag_mode"] == "replaygain"
        assert captured["tag_results"][0][1] == "TAGGED"

    def test_r128_refuses_non_opus_with_a_named_message(self, tmp_path):
        files_data = self._files(tmp_path)
        with patch(
            "replaygain_analyzer.core.file_processor.measure_album_loudness",
            return_value=-18.0,
        ):
            captured = self._write(tmp_path, files_data, tag_mode="r128")

        _file_data, status, message, peak = captured["tag_results"][0]
        assert status == "ERROR"
        assert message == "R128 tag mode applies to Opus files only: t.flac"
        assert peak == ""

    def test_run_analysis_refuses_unknown_tag_mode(self, tmp_path):
        from replaygain_analyzer.core.file_processor import run_analysis

        errors: list[str] = []
        run_analysis(
            dir_path=str(tmp_path),
            target_lufs=-16.0,
            is_dry_run=False,
            slot_vars=[],
            slot_queue=Queue(),
            on_progress=lambda **payload: None,
            on_folder_complete=lambda **payload: None,
            on_complete=lambda **payload: None,
            on_error=errors.append,
            tag_mode="bogus",
        )
        assert errors
        assert "Unknown tag mode" in errors[0]

    def test_run_analysis_counts_a_refused_tag_write_as_an_error(self, tmp_path):
        from replaygain_analyzer.core.file_processor import run_analysis

        self._files(tmp_path)
        slot_queue: Queue[int] = Queue()
        slot_queue.put(0)
        completions: list[dict[str, object]] = []
        folders: list[dict[str, object]] = []
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 0.5),
            ),
            patch(
                "replaygain_analyzer.core.file_processor.measure_album_loudness",
                return_value=-18.0,
            ),
        ):
            run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=False,
                slot_vars=[],
                slot_queue=slot_queue,
                on_progress=lambda **payload: None,
                on_folder_complete=lambda **payload: folders.append(payload),
                on_complete=lambda **payload: completions.append(payload),
                on_error=lambda message: None,
                tag_mode="r128",
            )
        assert folders[0]["tag_results"][0][1] == "ERROR"
        assert "Opus files only" in folders[0]["tag_results"][0][2]
        assert completions[0]["errors"] == 1
