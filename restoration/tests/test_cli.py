# Changed in 3.2.0: the recursive scan pair (REC-2).
"""Tests for the ``declip`` CLI command.

Exercised through Click's runner, so the option names, the exit contract and the
JSON payload are the ones a script sees.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.
Changed in 3.0.0: the ``--mode decrackle`` cases, measured on the file the run
wrote (F-M4 order #6).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from click.testing import CliRunner, Result
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import segment_to_numpy
from restoration.cli import declip
from restoration.core.decrackle import (
    DEFAULT_MAX_WIDTH_MS,
    DEFAULT_RATIO,
    find_impulses,
)
from restoration.core.dereverb import late_early_db, onset_samples

from .conftest import SR, channel, peak, sine, thd_db, to_segment
from .test_decrackle import clicks
from .test_dereverb import click_train, reverbed
from .test_wow_flutter import pitch_track, wowed

ORIGINAL_PEAK = 0.9886


def run(*args: str) -> Result:
    """Invoke the command with *args*.

    Args:
        *args: Command-line arguments.

    Returns:
        CliRunner's result.
    """
    return CliRunner().invoke(declip, list(args), catch_exceptions=False)


def sha256(path: Path) -> str:
    """Return the file's hex digest.

    Args:
        path: File to hash.

    Returns:
        The SHA-256 digest.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture()
def library(tmp_path: Path) -> Path:
    """Return a folder with one clipped file and one clean file.

    Args:
        tmp_path: The test's own directory.

    Returns:
        The folder.
    """
    folder = tmp_path / "music"
    folder.mkdir()
    clipped = np.clip(sine(ORIGINAL_PEAK), -0.8, 0.8)
    to_segment(clipped).export(str(folder / "clipped.flac"), format="flac")
    to_segment(sine(0.95)).export(str(folder / "clean.flac"), format="flac")
    return folder


class TestOptions:
    """Usage errors are Click's own, before any audio is touched."""

    def test_a_missing_directory_is_a_usage_error(self, tmp_path: Path) -> None:
        result = run(str(tmp_path / "nope"), "--dry")

        assert result.exit_code == 2

    @pytest.mark.parametrize("threshold", ["0", "1.5"])
    def test_a_threshold_outside_the_unit_range_is_a_usage_error(
        self, tmp_path: Path, threshold: str
    ) -> None:
        result = run(str(tmp_path), "--dry", "--threshold", threshold)

        assert result.exit_code == 2
        assert "threshold" in result.output

    def test_a_zero_width_limit_is_a_usage_error(self, tmp_path: Path) -> None:
        result = run(str(tmp_path), "--dry", "--max-run-ms", "0")

        assert result.exit_code == 2
        assert "max-run-ms" in result.output

    def test_the_help_names_the_shipped_defaults(self) -> None:
        result = run("--help")

        assert result.exit_code == 0
        assert "--threshold" in result.output
        assert "--max-run-ms" in result.output
        assert "0.98" in result.output
        assert "50" in result.output


@pytest.mark.integration
class TestDryRun:
    """A dry run reports what it would repair and writes nothing."""

    def test_the_file_is_left_alone(self, library: Path) -> None:
        target = library / "clipped.flac"
        before = sha256(target)

        result = run(str(library), "--dry")

        assert result.exit_code == 0, result.output
        assert "1 repaired" in result.output
        assert "1 clean" in result.output
        assert sha256(target) == before

    def test_json_reports_the_counts(self, library: Path) -> None:
        result = run(str(library), "--dry", "--json")

        payload = json.loads(result.stdout)

        assert payload["total"] == 2
        assert payload["succeeded"] == 1
        assert payload["skipped"] == 1
        assert payload["dry_run"] is True


@pytest.mark.integration
class TestLiveRun:
    """A live run repairs the file it reported."""

    def test_the_repair_is_measurable_on_disk(self, library: Path) -> None:
        before = channel(AudioSegment.from_file(str(library / "clipped.flac")))

        result = run(str(library), "--live")

        assert result.exit_code == 0, result.output
        after = channel(AudioSegment.from_file(str(library / "clipped.flac")))
        assert thd_db(before) - thd_db(after) >= 15.0
        assert peak(after) > peak(before)
        assert abs(peak(after) - ORIGINAL_PEAK) < 0.05

    def test_a_second_run_finds_nothing_to_repair(self, library: Path) -> None:
        run(str(library), "--live")

        again = run(str(library), "--live")

        assert again.exit_code == 0, again.output
        assert "0 repaired" in again.output
        assert "2 clean" in again.output

    def test_an_empty_directory_reports_why(self, tmp_path: Path) -> None:
        result = run(str(tmp_path), "--dry")

        assert "No supported audio files" in result.output
        assert "ERROR:" in result.output


@pytest.fixture()
def cracked_library(tmp_path: Path) -> Path:
    """Return a folder with one cracked file and one clean file.

    Args:
        tmp_path: The test's own directory.

    Returns:
        The folder.
    """
    folder = tmp_path / "cracked"
    folder.mkdir()
    to_segment(clicks(sine(0.05))).export(str(folder / "cracked.flac"), format="flac")
    to_segment(sine(0.95)).export(str(folder / "clean.flac"), format="flac")
    return folder


class TestDecrackleMode:
    """``--mode decrackle`` through the command a script calls."""

    def test_the_help_names_the_mode_and_its_settings(self) -> None:
        result = run("--help")

        assert "--mode" in result.output
        assert "decrackle" in result.output
        assert "--crackle-ratio" in result.output
        assert "--crackle-max-ms" in result.output
        assert "4.0" in result.output
        assert "2.0" in result.output

    @pytest.mark.parametrize(
        "args",
        [
            # Every documented mode ships as of order #8; a misspelling is
            # what the mode check refuses.
            ("--mode", "dereverbing"),
            ("--crackle-ratio", "1.0"),
            ("--crackle-max-ms", "0"),
        ],
    )
    def test_a_setting_the_mode_cannot_honour_is_a_usage_error(
        self, tmp_path: Path, args: tuple[str, str]
    ) -> None:
        result = run(str(tmp_path), "--dry", *args)

        assert result.exit_code == 2

    @pytest.mark.integration
    def test_a_dry_run_reports_the_repair_and_writes_nothing(
        self, cracked_library: Path
    ) -> None:
        target = cracked_library / "cracked.flac"
        before = sha256(target)

        result = run(str(cracked_library), "--dry", "--mode", "decrackle")

        assert result.exit_code == 0, result.output
        assert "1 repaired" in result.output
        assert "1 clean" in result.output
        assert sha256(target) == before

    @pytest.mark.integration
    def test_a_live_run_removes_the_clicks_from_disk(
        self, cracked_library: Path
    ) -> None:
        result = run(str(cracked_library), "--live", "--mode", "decrackle")

        assert result.exit_code == 0, result.output
        decoded, _rate = segment_to_numpy(
            AudioSegment.from_file(str(cracked_library / "cracked.flac"))
        )
        assert find_impulses(decoded.astype(float), SR) == []

    @pytest.mark.integration
    def test_the_defaults_are_the_dsp_s(self) -> None:
        # A user who reads the help sees the numbers the run uses.
        assert (DEFAULT_RATIO, DEFAULT_MAX_WIDTH_MS) == (4.0, 2.0)
        assert run("--help").exit_code == 0


@pytest.fixture()
def wowed_library(tmp_path: Path) -> Path:
    """Return a folder with one wowed file and one steady file.

    Args:
        tmp_path: The test's own directory.

    Returns:
        The folder.
    """
    folder = tmp_path / "wow"
    folder.mkdir()
    to_segment(wowed()).export(str(folder / "wowed.flac"), format="flac")
    to_segment(sine(0.5)).export(str(folder / "steady.flac"), format="flac")
    return folder


class TestWowFlutterMode:
    """``--mode wowflutter`` through the command a script calls."""

    def test_the_help_names_the_mode_and_its_setting(self) -> None:
        result = run("--help")

        assert "wowflutter" in result.output
        assert "--wow-drift-cents" in result.output
        assert "3.0" in result.output

    def test_a_zero_threshold_is_a_usage_error(self, tmp_path: Path) -> None:
        result = run(str(tmp_path), "--dry", "--wow-drift-cents", "0")

        assert result.exit_code == 2
        assert "wow-drift-cents" in result.output

    @pytest.mark.integration
    def test_a_dry_run_reports_the_correction_and_writes_nothing(
        self, wowed_library: Path
    ) -> None:
        target = wowed_library / "wowed.flac"
        before = sha256(target)

        result = run(str(wowed_library), "--dry", "--mode", "wowflutter")

        assert result.exit_code == 0, result.output
        assert "1 repaired" in result.output
        assert "1 clean" in result.output
        assert sha256(target) == before


@pytest.fixture()
def room_library(tmp_path: Path) -> Path:
    """Return a folder with one reverberated file and one dry file.

    Args:
        tmp_path: The test's own directory.

    Returns:
        The folder.
    """
    folder = tmp_path / "room"
    folder.mkdir()
    to_segment(reverbed(click_train())).export(
        str(folder / "roomy.flac"), format="flac"
    )
    to_segment(click_train()).export(str(folder / "dry.flac"), format="flac")
    return folder


def _late_ratio(path: Path) -> float:
    """Return a file's late/early ratio, in dB.

    Args:
        path: The audio file.

    Returns:
        The ratio.
    """
    decoded, rate = segment_to_numpy(AudioSegment.from_file(str(path)))
    mono = decoded[0].astype(float)
    return late_early_db(mono, onset_samples(mono, rate), rate)


class TestDereverbMode:
    """``--mode dereverb`` through the command a script calls."""

    def test_the_help_names_the_mode_and_its_setting(self) -> None:
        result = run("--help")

        assert "dereverb" in result.output
        assert "--dereverb-rt60" in result.output
        assert "0.6" in result.output

    def test_a_zero_reverb_time_is_a_usage_error(self, tmp_path: Path) -> None:
        result = run(str(tmp_path), "--dry", "--dereverb-rt60", "0")

        assert result.exit_code == 2
        assert "dereverb-rt60" in result.output

    @pytest.mark.integration
    def test_a_dry_run_reports_the_correction_and_writes_nothing(
        self, room_library: Path
    ) -> None:
        target = room_library / "roomy.flac"
        before = sha256(target)

        result = run(str(room_library), "--dry", "--mode", "dereverb")

        assert result.exit_code == 0, result.output
        assert "1 repaired" in result.output
        assert "1 clean" in result.output
        assert sha256(target) == before

    @pytest.mark.integration
    def test_a_live_run_reduces_the_tail_on_disk(self, room_library: Path) -> None:
        target = room_library / "roomy.flac"
        before = _late_ratio(target)

        result = run(str(room_library), "--live", "--mode", "dereverb")

        assert result.exit_code == 0, result.output
        assert before - _late_ratio(target) >= 3.0

    @pytest.mark.integration
    def test_a_live_run_settles_the_pitch_on_disk(self, wowed_library: Path) -> None:
        result = run(str(wowed_library), "--live", "--mode", "wowflutter")

        assert result.exit_code == 0, result.output
        decoded, rate = segment_to_numpy(
            AudioSegment.from_file(str(wowed_library / "wowed.flac"))
        )
        _times, frequencies = pitch_track(decoded[0].astype(float), rate)
        cents = 1200.0 * np.log2(frequencies / np.median(frequencies))
        assert float(np.std(cents)) < 5.0


class TestRecursiveScanOption:
    """``--recursive`` is this tool's own, and it reaches the run (REC-2)."""

    @staticmethod
    def _delivered(audio_dir: Path, *extra: str) -> dict[str, Any]:
        from unittest.mock import patch

        from click.testing import CliRunner

        from restoration import cli as cli_module

        with patch.object(cli_module, "_run_restoration") as fake_run:
            result = CliRunner().invoke(
                cli_module.cli, ["declip", str(audio_dir), "--dry", *extra]
            )
        assert result.exit_code == 0, result.output
        assert fake_run.call_count == 1
        return fake_run.call_args.kwargs

    def test_the_default_is_the_shared_constant(self, tmp_path: Path) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert self._delivered(tmp_path)["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_reaches_the_run(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path, "--recursive")["recursive"] is True

    def test_the_negative_flag_reaches_the_run(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path, "--no-recursive")["recursive"] is False
