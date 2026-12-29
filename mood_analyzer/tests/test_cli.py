"""Tests for mood_analyzer CLI command.

Changed in 2.9.0: this file's first change in the window that opened at
c50e533; the per-file note lock names that window 2.9.0, and the 2.9.1 note
below records what changed.
Changed in 2.9.1: an empty folder is the reported abort, so the run cases
assert status 1 and the reason in the JSON document.
Changed in 3.2.0: the command's sub-folder pair is asserted to reach
``run_analysis``, and off is the default (REC-2).
Changed in 4.1.0: the command refuses an off-step or out-of-range duration or
worker count with the shared slider message and never clamps it (W3-7).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

# Import the CLI module so @cli.command() decorators register on the group.
import mood_analyzer.cli  # noqa: F401
from audio_suite_shared.cli_base import cli
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def audio_dir(tmp_path: Path) -> Path:
    d = tmp_path / "music"
    d.mkdir()
    return d


class TestMoodAnalyzerHelp:
    def test_help_output_includes_all_options(self, runner: CliRunner):
        result = runner.invoke(cli, ["mood-analyzer", "--help"])
        assert result.exit_code == 0
        assert "DIRECTORY" in result.output
        assert "--dry" in result.output
        assert "--json" in result.output
        assert "--duration" in result.output
        assert "--parallel" in result.output
        assert "--workers" in result.output
        assert "--recursive" in result.output
        assert "--no-recursive" in result.output


class TestMoodAnalyzerValidation:
    def test_nonexistent_directory_returns_error(
        self, runner: CliRunner, tmp_path: Path
    ):
        result = runner.invoke(cli, ["mood-analyzer", str(tmp_path / "missing")])
        assert result.exit_code != 0

    def test_file_path_not_directory_returns_error(
        self, runner: CliRunner, tmp_path: Path
    ):
        f = tmp_path / "file.txt"
        f.write_text("x")
        result = runner.invoke(cli, ["mood-analyzer", str(f)])
        assert result.exit_code != 0


class TestMoodAnalyzerRun:
    def test_dry_run_on_empty_dir(self, runner: CliRunner, audio_dir: Path):
        result = runner.invoke(cli, ["mood-analyzer", str(audio_dir), "--dry"])
        # No files → the on_error path reports one failed item.
        assert result.exit_code == 1
        assert "Summary" in result.output

    def test_json_flag_produces_valid_json(self, runner: CliRunner, audio_dir: Path):
        import json as _json

        result = runner.invoke(
            cli, ["mood-analyzer", str(audio_dir), "--dry", "--json"]
        )
        assert result.exit_code == 1
        payload = _json.loads(result.stdout)
        assert payload["errors"] == 1
        assert payload["error"]

    def test_json_success_carries_model_confidence_and_records(
        self, runner: CliRunner, tmp_path: Path
    ):
        """Changed in 3.8.0: model, confidence and per-file results in JSON."""
        import json as _json
        import wave

        import numpy as np

        library = tmp_path / "music"
        library.mkdir()
        sr = 22050
        times = np.arange(sr * 3) / sr
        pcm = (0.4 * np.sin(2 * np.pi * 440.0 * times) * 32767).astype("<i2")
        with wave.open(str(library / "tone.wav"), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(sr)
            handle.writeframes(pcm.tobytes())

        result = runner.invoke(
            cli,
            ["mood-analyzer", str(library), "--dry", "--json", "--duration", "10"],
        )

        assert result.exit_code == 0, result.output
        payload = _json.loads(result.stdout)
        assert payload["model"] == "russell-circumplex-heuristic-v1"
        assert payload["succeeded"] == 1
        records = payload["results"]
        assert len(records) == 1
        record = records[0]
        assert record["filename"] == "tone.wav"
        assert isinstance(record["confidence"], float)
        assert record["model"] == "russell-circumplex-heuristic-v1"
        assert isinstance(record["energy"], int)

    def test_duration_option_accepted(self, runner: CliRunner, audio_dir: Path):
        result = runner.invoke(
            cli, ["mood-analyzer", str(audio_dir), "--dry", "--duration", "60"]
        )
        # The option is accepted; the empty folder is the reported abort.
        assert result.exit_code == 1
        assert "Invalid value" not in result.output


class TestRecursiveScanOption:
    """--recursive is this tool's own: off by default, and it reaches discovery."""

    @staticmethod
    def _delivered(audio_dir: Path, *extra: str) -> dict:
        from mood_analyzer.core import file_processor

        with patch.object(file_processor, "run_analysis") as fake_run:
            result = CliRunner().invoke(
                cli, ["mood-analyzer", str(audio_dir), "--dry", *extra]
            )
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs

    def test_the_default_run_is_flat(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir)["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_is_forwarded(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir, "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, audio_dir: Path) -> None:
        assert self._delivered(audio_dir, "--no-recursive")["recursive"] is False


class TestSliderBoundsOnTheCommand:
    """W3-7: the command refuses bad duration and worker values, no clamping."""

    def test_off_step_duration_is_refused(self, audio_dir) -> None:
        from mood_analyzer.core import file_processor

        with patch.object(file_processor, "run_analysis") as fake_run:
            result = CliRunner().invoke(
                cli, ["mood-analyzer", str(audio_dir), "--dry", "--duration", "45"]
            )
        assert result.exit_code != 0
        assert "steps of 10" in result.output
        fake_run.assert_not_called()

    def test_out_of_range_duration_is_refused(self, audio_dir) -> None:
        from mood_analyzer.core import file_processor

        with patch.object(file_processor, "run_analysis") as fake_run:
            result = CliRunner().invoke(
                cli, ["mood-analyzer", str(audio_dir), "--dry", "--duration", "610"]
            )
        assert result.exit_code != 0
        assert "between 10 and 600" in result.output
        fake_run.assert_not_called()

    def test_workers_above_the_ceiling_is_refused(self, audio_dir) -> None:
        from mood_analyzer.core import file_processor

        with patch.object(file_processor, "run_analysis") as fake_run:
            result = CliRunner().invoke(
                cli, ["mood-analyzer", str(audio_dir), "--dry", "--workers", "9"]
            )
        assert result.exit_code != 0
        assert "between 1 and 8" in result.output
        fake_run.assert_not_called()

    def test_workers_below_one_is_refused(self, audio_dir) -> None:
        from mood_analyzer.core import file_processor

        with patch.object(file_processor, "run_analysis") as fake_run:
            result = CliRunner().invoke(
                cli, ["mood-analyzer", str(audio_dir), "--dry", "--workers", "0"]
            )
        assert result.exit_code != 0
        assert "between 1 and 8" in result.output
        fake_run.assert_not_called()
