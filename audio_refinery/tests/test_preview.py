"""Tests for audio_refinery.core.preview (Best Audio's read-only preview).

The preview is the panel's report, not a run: it measures with the same
``decide`` the run calls, names the file and the time of the measurement, and
writes nothing.  A folder that cannot be read and a file that will not decode
are report lines, never exceptions.

Changed in 3.3.1: created with the shared preview both windows call.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydub import AudioSegment

from audio_refinery.core import preview
from audio_refinery.core.models import StageConfig


def _wav(path: Path, seconds: int = 1) -> Path:
    """Write a real silent WAV, so the decode path is exercised for real."""
    AudioSegment.silent(duration=seconds * 1000).export(str(path), format="wav")
    return path


def _auto_trim() -> StageConfig:
    """A config with one Auto stage ticked and its own switch on."""
    config = StageConfig()
    config.trim = True
    config.auto_stages = ("trim",)
    return config


def test_it_asks_for_an_auto_stage_first(tmp_path: Path) -> None:
    assert preview.best_audio_preview(str(tmp_path), StageConfig()) == (
        preview.NO_AUTO_STAGES
    )


def test_it_asks_for_a_source_folder_first() -> None:
    assert preview.best_audio_preview("", _auto_trim()) == preview.NO_SOURCE


def test_it_reports_the_file_and_the_measurement(tmp_path: Path) -> None:
    track = _wav(tmp_path / "01 - Track.wav")
    before = sorted(path.name for path in tmp_path.iterdir())

    report = preview.best_audio_preview(str(tmp_path), _auto_trim())

    assert report.startswith(f"{track.name} (measured ")
    assert "): " in report
    # Read-only: the folder holds exactly what it held before the preview.
    assert sorted(path.name for path in tmp_path.iterdir()) == before


def test_a_single_file_is_measured(tmp_path: Path) -> None:
    track = _wav(tmp_path / "one.wav")

    report = preview.best_audio_preview(str(track), _auto_trim())

    assert report.startswith("one.wav (measured ")


def test_the_scan_scope_reaches_the_preview(tmp_path: Path) -> None:
    album = tmp_path / "Album"
    album.mkdir()
    _wav(album / "a.wav")

    assert preview.best_audio_preview(str(tmp_path), _auto_trim()) == preview.NO_FILES
    deep = preview.best_audio_preview(str(tmp_path), _auto_trim(), recursive=True)
    assert deep.startswith("a.wav (measured ")


def test_the_file_cap_is_stated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(preview, "PREVIEW_FILE_CAP", 2)
    for name in ("a.wav", "b.wav", "c.wav"):
        _wav(tmp_path / name)

    report = preview.best_audio_preview(str(tmp_path), _auto_trim())

    assert report.endswith("Previewed the first 2 files; the run measures every file.")


def test_an_unreadable_folder_is_a_report_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _denied(*_args: Any, **_kwargs: Any) -> list[str]:
        raise PermissionError("denied")

    monkeypatch.setattr(preview, "find_audio_files", _denied)

    report = preview.best_audio_preview(str(tmp_path), _auto_trim())

    assert report.startswith("Could not read that folder: ")


def test_a_file_that_will_not_decode_is_a_report_line(tmp_path: Path) -> None:
    (tmp_path / "broken.wav").write_bytes(b"not audio at all")

    report = preview.best_audio_preview(str(tmp_path), _auto_trim())

    assert report.startswith("broken.wav: could not measure (")


class TestProgress:
    """A slow measurement says which file it is on, before it measures it."""

    def test_it_reports_each_file_before_measuring_it(self, tmp_path: Path) -> None:
        for name in ("a.wav", "b.wav"):
            _wav(tmp_path / name)
        seen: list[tuple[int, int, str]] = []

        preview.best_audio_preview(
            str(tmp_path), _auto_trim(), on_progress=lambda *item: seen.append(item)
        )

        assert seen == [(1, 2, "a.wav"), (2, 2, "b.wav")]

    def test_a_prompt_reports_no_progress(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[tuple[int, int, str]] = []
        monkeypatch.setattr(preview, "PREVIEW_FILE_CAP", 0)

        report = preview.best_audio_preview(
            str(tmp_path), _auto_trim(), on_progress=lambda *item: seen.append(item)
        )

        assert report == preview.NO_FILES
        assert seen == []


class TestNoiseReport:
    """Analyse noise is the same one-decode report in both windows."""

    def test_it_asks_for_a_source_folder_first(self) -> None:
        assert preview.noise_report("", StageConfig()) == preview.NO_SOURCE

    def test_an_empty_folder_says_so(self, tmp_path: Path) -> None:
        assert preview.noise_report(str(tmp_path), StageConfig()) == (
            "No supported audio files in that folder."
        )

    def test_it_measures_the_first_file_by_name(self, tmp_path: Path) -> None:
        _wav(tmp_path / "02 - Second.wav")
        _wav(tmp_path / "01 - First.wav")

        report = preview.noise_report(str(tmp_path), StageConfig())

        assert "01 - First.wav" in report
        assert "02 - Second.wav" not in report

    def test_a_file_that_will_not_decode_is_a_report_line(self, tmp_path: Path) -> None:
        (tmp_path / "broken.wav").write_bytes(b"not audio at all")

        report = preview.noise_report(str(tmp_path), StageConfig())

        assert report.startswith("Could not analyse broken.wav: ")
