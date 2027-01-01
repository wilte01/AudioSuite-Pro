"""Tests for the Artwork Extractor's launcher arguments.

Changed in 2.6.0: new module — the Artwork Extractor's handshake.
Changed in 4.1.0: W4-10 derives the defaults and flag names from the shared
parameter definitions and records which options the argv supplied.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from artwork_extractor.core import parameters
from artwork_extractor.utils.cli_args import ArtworkArgs, parse


def test_a_bare_launch_parses_to_defaults() -> None:
    args = parse(["prog"])

    assert args.sidecar_name == parameters.SIDECAR_NAME.default == "cover"
    assert args.force is parameters.FORCE.default is False
    assert args.recursive is parameters.RECURSIVE.default
    assert args.run_mode_given is False
    assert args.sidecar_name_given is False
    assert args.force_given is False
    assert args.recursive_given is False


def test_the_driver_handshake_values_survive(tmp_path: Path) -> None:
    args = parse(
        [
            "prog",
            str(tmp_path),
            "--dry",
            "--start",
            "--name",
            "folder",
            "--force",
            "--recursive",
        ]
    )

    assert isinstance(args, ArtworkArgs)
    assert args.folder_path == str(tmp_path)
    assert args.live_mode is False
    assert args.run_mode_given is True
    assert args.auto_start is True
    assert args.sidecar_name == "folder"
    assert args.sidecar_name_given is True
    assert args.force is True
    assert args.force_given is True
    assert args.recursive is True
    assert args.recursive_given is True


def test_the_last_spelling_of_a_pair_wins(tmp_path: Path) -> None:
    """A builder that repeats a pair must read the way the argv is written."""
    args = parse(["prog", str(tmp_path), "--force", "--no-force", "--recursive"])

    assert args.force is False
    assert args.force_given is True
    assert args.recursive is True
    assert args.recursive_given is True


def test_a_silent_launch_leaves_every_given_marker_false(tmp_path: Path) -> None:
    args = parse(["prog", str(tmp_path)])

    assert args.run_mode_given is False
    assert args.sidecar_name_given is False
    assert args.force_given is False
    assert args.recursive_given is False
    assert args.sidecar_name == parameters.SIDECAR_NAME.default
    assert args.force is parameters.FORCE.default
    assert args.recursive is parameters.RECURSIVE.default


def test_an_explicit_no_force_is_given_and_false(tmp_path: Path) -> None:
    args = parse(["prog", str(tmp_path), "--no-force", "--no-recursive"])

    assert args.force is False
    assert args.force_given is True
    assert args.recursive is False
    assert args.recursive_given is True


def test_a_name_carrying_a_path_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        parse(["prog", str(tmp_path), "--name", "../escape"])


def test_a_missing_folder_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        parse(["prog", str(tmp_path / "nope")])
