"""Tests for the ``audiosuite waveform`` command and the headless entry point.

Changed in 3.6.0: new tests for the Waveform Editor CLI and app entry (WP-1).
Changed in 4.1.0: locks omitted flags reading saved preferences and explicit
flags staying run-only, and checks the parsed launcher args (W4-6).
"""

from __future__ import annotations

import contextlib
import json
import math
import sys
from collections.abc import Generator, Iterator
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
import soundfile as sf
from click.testing import CliRunner

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.batch_undo import list_recent_batches, revert_batch_by_id
from audio_suite_shared.cli_app import cli
from waveform_editor import app
from waveform_editor.core import file_processor
from waveform_editor.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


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


class TestWaveformCommand:
    def test_dry_run_json_reports_plan_without_writing(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "library" / "track.wav")
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "delete:0.01-0.02",
                "--output-dir",
                str(tmp_path / "out"),
                "--dry",
                "--json",
            ],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["tool"] == "waveform_editor"
        assert payload["command"] == "waveform"
        assert payload["dry_run"] is True
        assert payload["total"] == 1
        assert payload["processed"] == 1
        assert payload["succeeded"] == 1
        assert payload["errors"] == 0
        assert payload["written"] == 0
        assert payload["path"] == str(source)
        assert payload["edits"] == ["delete:0.01-0.02"]
        assert payload["output_dir"] == str(tmp_path / "out")
        assert payload["format"] == "auto"
        assert payload["in_place"] is False
        assert payload["files"] == [
            {
                "source": str(source),
                "output": str(tmp_path / "out" / "track_edited.wav"),
                "status": "planned",
                "error": "",
            }
        ]
        assert "[DRY]" in result.stderr
        assert not (tmp_path / "out").exists()

    def test_live_copy_writes_output_and_text_summary(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav", frames=800)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "crop:0.02-0.05",
                "--edit",
                "gain:-3",
            ],
        )
        assert result.exit_code == 0, result.output
        destination = tmp_path / "track_edited.wav"
        assert destination.is_file()
        assert _frames(destination) == 240
        assert _frames(source) == 800
        assert "[OK]" in result.output
        assert "Summary: 1 file(s), 1 written, 0 error(s)" in result.output

    def test_live_json_format_flac_and_comma_edits(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        out = tmp_path / "out"
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "gain:-3,delete:0.01-0.02",
                "--output-dir",
                str(out),
                "--format",
                "flac",
                "--json",
            ],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["written"] == 1
        assert payload["format"] == "flac"
        assert payload["edits"] == ["gain:-3", "delete:0.01-0.02"]
        destination = out / "track_edited.flac"
        assert destination.is_file()
        assert sf.info(str(destination)).format == "FLAC"
        assert payload["files"][0]["status"] == "written"

    def test_in_place_uses_one_undo_batch(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        calls: list[tuple[str, str]] = []

        @contextlib.contextmanager
        def _fake_batch(tool_name: str, operation_type: str) -> Iterator[str]:
            calls.append((tool_name, operation_type))
            yield "batch"

        snapshot = MagicMock()
        monkeypatch.setattr(file_processor, "active_batch", _fake_batch)
        monkeypatch.setattr(file_processor, "record_audio_overwrite_snapshot", snapshot)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "delete:0.01-0.02",
                "--in-place",
                "--json",
            ],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["in_place"] is True
        assert payload["written"] == 1
        assert _frames(source) == 720
        assert calls == [("waveform_editor", "waveform_edit")]
        snapshot.assert_called_once_with(str(source), "waveform_edit")

    def test_in_place_real_undo_batch_restores_original_bytes(
        self, tmp_path: Path
    ) -> None:
        """Changed in 3.6.0: the live in-place path records a restorable batch."""
        source = _write_tone(tmp_path / "track.wav", frames=800)
        original = source.read_bytes()
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "delete:0.01-0.02",
                "--in-place",
                "--json",
            ],
        )
        assert result.exit_code == 0, result.output
        assert source.read_bytes() != original
        batches = [
            batch
            for batch in list_recent_batches()
            if batch.tool_name == "waveform_editor"
        ]
        assert batches, "the in-place run recorded no undo batch"
        batch = batches[0]
        assert batch.operation_type == "waveform_edit"
        assert batch.record_count == 1
        reverted = revert_batch_by_id(batch.batch_id)
        assert reverted.reverted == 1
        assert reverted.failed == 0
        assert source.read_bytes() == original

    def test_dry_run_in_place_opens_no_undo_batch(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        before = source.read_bytes()
        batch = MagicMock()
        monkeypatch.setattr(file_processor, "active_batch", batch)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "delete:0.01-0.02",
                "--in-place",
                "--dry",
            ],
        )
        assert result.exit_code == 0, result.output
        batch.assert_not_called()
        assert source.read_bytes() == before

    def test_per_file_error_exits_one_and_publishes_json(self, tmp_path: Path) -> None:
        source = tmp_path / "song.mp3"
        source.write_bytes(b"fake")
        good = _write_tone(tmp_path / "good.wav")
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(tmp_path),
                "--edit",
                "gain:-1",
                "--in-place",
                "--json",
            ],
        )
        assert result.exit_code == 1, result.output
        payload = json.loads(result.stdout)
        assert payload["total"] == 2
        assert payload["errors"] == 1
        assert payload["written"] == 1
        statuses = {
            Path(item["source"]).name: item["status"] for item in payload["files"]
        }
        assert statuses == {"good.wav": "written", "song.mp3": "failed"}
        assert good.is_file()
        assert "[ERROR]" in result.stderr

    def test_no_audio_files_is_a_run_failure(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["waveform", str(empty), "--edit", "gain:-1", "--dry", "--json"],
        )
        assert result.exit_code == 1, result.output
        payload = json.loads(result.stdout)
        assert payload["errors"] == 1
        assert "No supported audio files found" in payload["error"]

    @pytest.mark.parametrize(
        "extra",
        [
            [],
            ["--edit", "bogus:0-1"],
            ["--edit", ""],
            ["--edit", "gain:-1", "--format", "wav", "--in-place"],
            ["--edit", "gain:-1", "--output-dir", "out", "--in-place"],
        ],
    )
    def test_bad_options_are_usage_errors(
        self, tmp_path: Path, extra: list[str]
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        runner = CliRunner()
        result = runner.invoke(cli, ["waveform", str(source), *extra])
        assert result.exit_code == 2, result.output

    def test_missing_path_publishes_json_error_and_exits_two(
        self, tmp_path: Path
    ) -> None:
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "waveform",
                str(tmp_path / "missing.wav"),
                "--edit",
                "gain:-1",
                "--json",
            ],
        )
        assert result.exit_code == 2, result.output
        payload = json.loads(result.stdout)
        assert payload["command"] == "waveform"
        assert payload["errors"] == 1
        assert payload["error"]


class TestSavedPreferences:
    """W4-6: omitted flags read the shared store; explicit flags do not save."""

    def test_omitted_flags_read_the_saved_preferences(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        saved_out = tmp_path / "saved_out"
        prefs.save_output_dir(str(saved_out))
        prefs.save_format("flac")
        prefs.save_in_place(False)
        runner = CliRunner()

        result = runner.invoke(
            cli,
            ["waveform", str(source), "--edit", "gain:-1", "--dry", "--json"],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["format"] == "flac"
        assert payload["output_dir"] == str(saved_out)
        assert payload["in_place"] is False
        assert payload["files"][0]["output"] == str(saved_out / "track_edited.flac")
        assert not saved_out.exists()

    def test_omitted_in_place_reads_the_saved_switch(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        prefs.save_in_place(True)
        runner = CliRunner()

        result = runner.invoke(
            cli,
            ["waveform", str(source), "--edit", "gain:-1", "--dry", "--json"],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["in_place"] is True
        assert payload["written"] == 0

    def test_explicit_flags_override_without_saving(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        prefs.save_output_dir("D:/old")
        prefs.save_format("flac")
        prefs.save_in_place(True)
        run_out = tmp_path / "run_out"
        runner = CliRunner()

        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "gain:-1",
                "--output-dir",
                str(run_out),
                "--format",
                "wav",
                "--no-in-place",
                "--dry",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["format"] == "wav"
        assert payload["output_dir"] == str(run_out)
        assert payload["in_place"] is False
        assert prefs.load_output_dir() == "D:/old"
        assert prefs.load_format() == "flac"
        assert prefs.load_in_place() is True

    def test_explicit_in_place_does_not_save(self, tmp_path: Path) -> None:
        source = _write_tone(tmp_path / "track.wav")
        prefs.save_in_place(False)
        runner = CliRunner()

        result = runner.invoke(
            cli,
            [
                "waveform",
                str(source),
                "--edit",
                "gain:-1",
                "--in-place",
                "--dry",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout)["in_place"] is True
        assert prefs.load_in_place() is False


class TestAppEntry:
    """Changed in 3.6.0: the launcher opens the editing window (WP-1)."""

    @staticmethod
    def _capture_window(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
        from audio_suite_shared import styles

        opened: list[dict[str, object]] = []

        class _FakeRoot:
            def mainloop(self) -> None:
                opened.append({"mainloop": True})

        monkeypatch.setattr(app.tk, "Tk", lambda: _FakeRoot())
        monkeypatch.setattr(styles, "bootstrap_theme", lambda: None)
        monkeypatch.setattr(
            app,
            "WaveformEditorApp",
            lambda root, **kwargs: opened.append(kwargs),
        )
        return opened

    def test_no_arguments_opens_an_empty_window(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])

        app.main()

        assert opened[0]["path"] == ""
        parsed = opened[0]["parsed"]
        assert parsed.edits == ""
        assert parsed.dry_run is False
        assert any(item.get("mainloop") is True for item in opened)

    def test_path_without_edits_opens_the_window_without_dry_run_hint(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(source)])

        app.main()

        assert opened[0]["path"] == str(source)
        parsed = opened[0]["parsed"]
        assert parsed.edits == ""
        assert parsed.dry_run is False

    def test_path_with_dry_flag_opens_with_the_dry_run_hint(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw", str(source), "--dry"])

        app.main()

        assert opened[0]["path"] == str(source)
        assert opened[0]["parsed"].dry_run is True

    def test_invalid_arguments_exit_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(app.tk, "Tk", lambda: pytest.fail("no window"))
        monkeypatch.setattr(
            sys, "argv", ["Waveform_Editor.pyw", str(tmp_path), "--edit", "bad"]
        )
        with pytest.raises(SystemExit) as excinfo:
            app.main()
        assert excinfo.value.code == 1

    def test_driver_dry_run_prefills_the_window_and_writes_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Waveform_Editor.pyw",
                str(source),
                "--edit",
                "gain:-3",
                "--dry",
                "--start",
                "--end",
            ],
        )
        app.main()
        assert opened[0]["path"] == str(source)
        assert opened[0]["parsed"].edits == "gain:-3"
        assert opened[0]["parsed"].dry_run is True
        assert not (tmp_path / "track_edited.wav").exists()

    def test_driver_live_run_prefills_the_window_and_writes_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = _write_tone(tmp_path / "track.wav")
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Waveform_Editor.pyw",
                str(source),
                "--edit",
                "crop:0.02-0.05",
                "--live",
            ],
        )
        app.main()
        assert opened[0]["path"] == str(source)
        assert opened[0]["parsed"].edits == "crop:0.02-0.05"
        assert opened[0]["parsed"].dry_run is False
        assert not (tmp_path / "track_edited.wav").exists()
        assert _frames(source) == 800

    def test_directory_path_is_passed_to_the_window(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        folder = tmp_path / "library"
        folder.mkdir()
        opened = self._capture_window(monkeypatch)
        monkeypatch.setattr(
            sys,
            "argv",
            ["Waveform_Editor.pyw", str(folder), "--edit", "gain:-1", "--live"],
        )
        app.main()
        assert opened[0]["path"] == str(folder)
        assert opened[0]["parsed"].edits == "gain:-1"
        assert opened[0]["parsed"].dry_run is False

    def test_missing_path_exits_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(app.tk, "Tk", lambda: pytest.fail("no window"))
        monkeypatch.setattr(
            sys,
            "argv",
            ["Waveform_Editor.pyw", str(tmp_path / "missing"), "--edit", "gain:-1"],
        )
        with pytest.raises(SystemExit) as excinfo:
            app.main()
        assert excinfo.value.code == 1
