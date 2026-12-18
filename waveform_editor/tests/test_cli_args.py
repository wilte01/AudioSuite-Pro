"""Tests for the Waveform Editor launcher argument grammar and validation.

Changed in 3.6.0: new tests for Waveform Editor launcher arguments (WP-1).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from audio_suite_shared.cli_dataclasses import CLIValidationError
from waveform_editor.utils.cli_args import (
    WaveformEditorArgs,
    edit_error,
    options_error,
    parse,
    validate_args,
    was_launched_from_driver,
)


class TestOptionsError:
    def test_blank_edits_are_refused(self) -> None:
        assert "at least one edit" in edit_error("")
        assert "at least one edit" in options_error("")

    def test_valid_edit_has_no_error(self) -> None:
        assert edit_error("crop:0-1,gain:-3") == ""
        assert options_error("gain:-3") == ""

    def test_format_must_be_known(self) -> None:
        assert "Format must be one of" in options_error("gain:-3", fmt="mp3")

    def test_in_place_conflicts(self) -> None:
        assert "output folder" in options_error("gain:-3", "D:/out", "auto", True)
        assert "source format" in options_error("gain:-3", "", "wav", True)
        assert options_error("gain:-3", "", "auto", True) == ""
        assert options_error("gain:-3", "", "flac", False) == ""


class TestValidateArgs:
    def test_defaults_with_an_edit_are_valid(self) -> None:
        args = WaveformEditorArgs(edits="gain:-1")
        assert validate_args(args) == []
        assert validate_args(WaveformEditorArgs()) == [
            "Give at least one edit, for example crop:0-10."
        ]

    def test_window_launch_allows_a_blank_edit_script(self) -> None:
        assert validate_args(WaveformEditorArgs(), require_edits=False) == []
        assert options_error("", require_edits=False) == ""
        assert "Unknown edit" in options_error("bad", require_edits=False)

    def test_missing_path_and_bad_options_are_reported(self, tmp_path: Path) -> None:
        args = WaveformEditorArgs(
            folder_path=str(tmp_path / "missing"),
            edits="bad",
            in_place=True,
            output_dir="out",
        )
        errors = validate_args(args)
        assert any("Path does not exist" in error for error in errors)
        assert any("Unknown edit" in error for error in errors)


class TestParse:
    def test_no_arguments_returns_defaults(self) -> None:
        args = parse(["prog"])
        assert isinstance(args, WaveformEditorArgs)
        assert args.folder_path == ""
        assert args.edits == ""
        assert args.format == "auto"
        assert args.in_place is False
        assert args.dry_run is False
        assert was_launched_from_driver(["prog"]) is False
        assert was_launched_from_driver(["prog", "x"]) is True

    def test_window_launch_accepts_a_path_without_edits(self, tmp_path: Path) -> None:
        with pytest.raises(CLIValidationError, match="at least one edit"):
            parse(["Waveform_Editor.pyw", str(tmp_path)])
        args = parse(["Waveform_Editor.pyw", str(tmp_path)], require_edits=False)
        assert args.folder_path == str(tmp_path)
        assert args.edits == ""

    def test_driver_argv_round_trip(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])
        args = parse(
            [
                "Waveform_Editor.pyw",
                "--edit",
                "crop:0-0.5",
                str(tmp_path),
                "--live",
                "--start",
                "--end",
                "--clear-logs",
                "--edit",
                "gain:-3",
                "--output-dir",
                str(tmp_path),
                "--format",
                "flac",
            ]
        )
        assert args.folder_path == str(tmp_path)
        assert args.edits == "crop:0-0.5,gain:-3"
        assert args.output_dir == str(tmp_path)
        assert args.format == "flac"
        assert args.live_mode is True
        assert args.auto_start is True
        assert args.auto_end is True
        assert args.clear_logs is True
        assert args.in_place is False

    def test_in_place_is_read_as_a_flag(self, tmp_path: Path) -> None:
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--dry",
                "--edit",
                "gain:-3",
                "--in-place",
            ]
        )
        assert args.in_place is True
        assert args.live_mode is False
        assert args.dry_run is True
        assert args.format == "auto"

    def test_missing_values_are_refused(self, tmp_path: Path) -> None:
        base = ["prog", str(tmp_path)]
        with pytest.raises(CLIValidationError, match="--edit requires a value"):
            parse([*base, "--edit"])
        with pytest.raises(CLIValidationError, match="--edit requires a value"):
            parse([*base, "--edit", "--dry"])
        with pytest.raises(CLIValidationError, match="--output-dir requires"):
            parse([*base, "--output-dir"])
        with pytest.raises(CLIValidationError, match="--format requires"):
            parse([*base, "--format"])

    def test_invalid_values_and_options_are_refused(self, tmp_path: Path) -> None:
        with pytest.raises(CLIValidationError, match="Path does not exist"):
            parse(["prog", str(tmp_path / "missing"), "--edit", "gain:-1"])
        with pytest.raises(CLIValidationError, match="Unknown edit"):
            parse(["prog", str(tmp_path), "--edit", "nope:0-1"])
        with pytest.raises(CLIValidationError, match="Format must be one of"):
            parse(
                [
                    "prog",
                    str(tmp_path),
                    "--edit",
                    "gain:-1",
                    "--format",
                    "mp3",
                ]
            )
        with pytest.raises(CLIValidationError, match="source format"):
            parse(
                [
                    "prog",
                    str(tmp_path),
                    "--edit",
                    "gain:-1",
                    "--format",
                    "wav",
                    "--in-place",
                ]
            )
        with pytest.raises(CLIValidationError, match="output folder"):
            parse(
                [
                    "prog",
                    str(tmp_path),
                    "--edit",
                    "gain:-1",
                    "--output-dir",
                    str(tmp_path),
                    "--in-place",
                ]
            )
