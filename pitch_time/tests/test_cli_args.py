"""Tests for the launcher's argument parser.

Changed in 2.7.0: new module (PLAN_2026-11-03_2.7.0_feature_wave_3.md F-S4).
Changed in 4.1.0: W4-12 derives the defaults and flags from the shared
parameter definition, records which option the launcher gave, and validates
through the shared slider checks.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitch_time.core import parameters
from pitch_time.utils.cli_args import parse


class TestParse:
    def test_the_folder_and_rate_are_read(self, tmp_path: Path) -> None:
        args = parse(["Pitch_Time.pyw", str(tmp_path), "--rate", "1.25"])

        assert args.folder_path == str(tmp_path)
        assert args.rate == "1.25"
        assert args.rate_given is True
        assert args.semitones == parameters.DEFAULT_SEMITONES_TEXT
        assert args.semitones_given is False
        assert args.run_mode_given is False

    def test_the_driver_flags_reach_the_dataclass(self, tmp_path: Path) -> None:
        args = parse(
            [
                "Pitch_Time.pyw",
                str(tmp_path),
                "--semitones",
                "-2",
                "--dry",
                "--parallel-run",
            ]
        )

        assert args.semitones == "-2"
        assert args.semitones_given is True
        assert args.rate_given is False
        assert args.live_mode is False
        assert args.run_mode_given is True
        assert args.parallel_run is True

    def test_no_arguments_is_a_blank_window(self) -> None:
        args = parse(["Pitch_Time.pyw"])

        assert args.folder_path == ""
        assert args.rate == parameters.DEFAULT_RATE_TEXT
        assert args.semitones == parameters.DEFAULT_SEMITONES_TEXT
        assert args.rate_given is False
        assert args.semitones_given is False
        assert args.run_mode_given is False

    def test_a_missing_folder_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            parse(["Pitch_Time.pyw", str(tmp_path / "absent")])

        assert exit_info.value.code == 1

    def test_a_non_numeric_rate_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            parse(["Pitch_Time.pyw", str(tmp_path), "--rate", "soon"])

        assert exit_info.value.code == 1

    def test_an_out_of_range_rate_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            parse(["Pitch_Time.pyw", str(tmp_path), "--rate", "9"])

        assert exit_info.value.code == 1

    def test_an_off_step_rate_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            parse(["Pitch_Time.pyw", str(tmp_path), "--rate", "1.23"])

        assert exit_info.value.code == 1

    def test_an_out_of_range_semitone_value_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            parse(["Pitch_Time.pyw", str(tmp_path), "--semitones", "30"])

        assert exit_info.value.code == 1

    def test_valid_values_are_normalized_to_canonical_text(
        self, tmp_path: Path
    ) -> None:
        args = parse(
            [
                "Pitch_Time.pyw",
                str(tmp_path),
                "--rate",
                "1.250",
                "--semitones",
                "-2.0",
            ]
        )

        assert args.rate == "1.25"
        assert args.semitones == "-2"
        assert args.rate_given is True
        assert args.semitones_given is True
