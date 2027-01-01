"""Tests for the CUE Sheet Generator's launcher arguments.

Changed in 2.6.0: new module (PLAN_2026-11-03_2.6.0_feature_wave_2.md F-E8).
Changed in 4.1.0: W4-11 derives the defaults and flag names from the shared
parameter definitions and records which options the argv supplied.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cue_sheet.core import parameters
from cue_sheet.utils.cli_args import CueSheetArgs, parse


def test_a_bare_launch_parses_to_defaults() -> None:
    args = parse(["prog"])

    assert args.output == parameters.SHEET_FILE.default == ""
    assert args.album_title == parameters.ALBUM_TITLE.default == ""
    assert args.album_artist == parameters.ALBUM_ARTIST.default == ""
    assert args.run_mode_given is False
    for spec in parameters.PARAMETERS:
        assert getattr(args, f"{spec.key}_given") is False


def test_the_driver_handshake_values_survive(tmp_path: Path) -> None:
    args = parse(
        [
            "prog",
            str(tmp_path),
            "--dry",
            "--start",
            "--output",
            str(tmp_path / "x.cue"),
            "--album-title",
            "Gig",
            "--album-artist",
            "The Band",
        ]
    )

    assert isinstance(args, CueSheetArgs)
    assert args.folder_path == str(tmp_path)
    assert args.live_mode is False
    assert args.run_mode_given is True
    assert args.auto_start is True
    assert args.output == str(tmp_path / "x.cue")
    assert args.album_title == "Gig"
    assert args.album_artist == "The Band"
    assert args.sheet_file_given is True
    assert args.album_title_given is True
    assert args.album_artist_given is True


def test_a_silent_launch_with_a_folder_leaves_every_given_marker_false(
    tmp_path: Path,
) -> None:
    args = parse(["prog", str(tmp_path)])

    assert args.folder_path == str(tmp_path)
    assert args.run_mode_given is False
    assert args.sheet_file_given is False
    assert args.album_title_given is False
    assert args.album_artist_given is False
    assert args.output == parameters.SHEET_FILE.default
    assert args.album_title == parameters.ALBUM_TITLE.default
    assert args.album_artist == parameters.ALBUM_ARTIST.default


def test_explicit_blank_values_are_marked_given(tmp_path: Path) -> None:
    args = parse(
        [
            "prog",
            str(tmp_path),
            "--output",
            "",
            "--album-title",
            "",
            "--album-artist",
            "",
        ]
    )

    assert args.output == ""
    assert args.album_title == ""
    assert args.album_artist == ""
    assert args.sheet_file_given is True
    assert args.album_title_given is True
    assert args.album_artist_given is True


def test_output_and_album_text_are_trimmed(tmp_path: Path) -> None:
    args = parse(
        [
            "prog",
            str(tmp_path),
            "--output",
            "  D:/custom.cue  ",
            "--album-title",
            "  Album  ",
            "--album-artist",
            "  The Band  ",
        ]
    )

    assert args.output == "D:/custom.cue"
    assert args.album_title == "Album"
    assert args.album_artist == "The Band"


def test_a_missing_folder_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        parse(["prog", str(tmp_path / "nope")])
