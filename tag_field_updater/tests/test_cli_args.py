"""Tests for tag_field_updater.utils.cli_args.

Covers the G2.2 contract: ``Tag_Field_Updater.pyw`` (via
``tag_field_updater.ui.app.main``) must parse the Master Driver's argv and
pre-fill the directory and dry-run mode.

Changed in 1.0.1: adds parser tests for the driver handshake.

Changed in 3.4.0: covers the Tag from Filenames block the Master Driver card
sends — ``--pattern`` and ``--overwrite``/``--only-fill-blanks``.
Changed in 4.1.0: locks the ``*_given`` flags that keep launcher overrides
run-only (W4-3).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tag_field_updater.utils.cli_args import (
    TagFieldUpdaterArgs,
    parse,
    was_launched_from_driver,
)


class TestTagFieldUpdaterArgs:
    def test_default_values(self) -> None:
        args = TagFieldUpdaterArgs()
        assert args.folder_path == ""
        assert args.live_mode is False
        assert args.auto_start is False
        assert args.auto_end is False
        assert args.clear_logs is False
        assert args.parallel_run is False


class TestParse:
    def test_bare_launch_returns_defaults(self) -> None:
        assert parse(["tag_field_updater"]) == TagFieldUpdaterArgs()

    def test_positional_directory(self, tmp_path: Path) -> None:
        args = parse(["tag_field_updater", str(tmp_path)])
        assert args.folder_path == str(tmp_path)
        assert args.live_mode is False

    def test_live_mode(self, tmp_path: Path) -> None:
        args = parse(["tag_field_updater", str(tmp_path), "--live"])
        assert args.live_mode is True

    def test_driver_argv_is_fully_parsed(self, tmp_path: Path) -> None:
        args = parse(
            [
                "tag_field_updater",
                str(tmp_path),
                "--dry",
                "--start",
                "--end",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        assert args.folder_path == str(tmp_path)
        assert args.live_mode is False
        assert args.auto_start is True
        assert args.auto_end is True
        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_unknown_flags_are_ignored(self, tmp_path: Path) -> None:
        args = parse(["tag_field_updater", str(tmp_path), "--future-flag", "x"])
        assert args.folder_path == str(tmp_path)

    def test_pattern_and_overwrite_are_read(self, tmp_path: Path) -> None:
        args = parse(
            [
                "tag_field_updater",
                str(tmp_path),
                "--live",
                "--no-start",
                "--no-end",
                "--pattern",
                "%artist% - %title%",
                "--overwrite",
                "--no-clear-logs",
                "--no-parallel-run",
            ]
        )
        assert args.patterns == ("%artist% - %title%",)
        assert args.only_fill_blanks is False

    def test_only_fill_blanks_is_the_default(self, tmp_path: Path) -> None:
        args = parse(["tag_field_updater", str(tmp_path), "--dry"])
        assert args.patterns == ()
        assert args.only_fill_blanks is True

    def test_pattern_repeats_in_the_order_it_is_given(self, tmp_path: Path) -> None:
        """Changed in 3.4.0: several patterns arrive as several tokens."""
        args = parse(
            [
                "tag_field_updater",
                str(tmp_path),
                "--live",
                "--no-start",
                "--no-end",
                "--pattern",
                "%artist% - %title%",
                "--pattern",
                "%artist%_%title%",
                "--action-group",
                "Bandcamp",
            ]
        )
        assert args.patterns == ("%artist% - %title%", "%artist%_%title%")
        assert args.action_group == "Bandcamp"
        assert args.patterns_given is True
        assert args.action_group_given is True
        assert args.only_fill_blanks_given is False
        assert args.rule_template_given is False

    def test_only_fill_blanks_flag_marks_it_given(self, tmp_path: Path) -> None:
        args = parse(
            [
                "tag_field_updater",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--only-fill-blanks",
            ]
        )
        assert args.only_fill_blanks is True
        assert args.only_fill_blanks_given is True

    def test_template_flag_marks_it_given(self, tmp_path: Path) -> None:
        args = parse(
            [
                "tag_field_updater",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--template",
                "GenreClean",
            ]
        )
        assert args.rule_template == "GenreClean"
        assert args.rule_template_given is True

    def test_no_optional_flag_leaves_every_given_flag_false(
        self, tmp_path: Path
    ) -> None:
        args = parse(["tag_field_updater", str(tmp_path), "--dry"])
        assert args.patterns_given is False
        assert args.action_group_given is False
        assert args.only_fill_blanks_given is False
        assert args.rule_template_given is False

    def test_invalid_path_exits(self, tmp_path: Path, capsys) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse(["tag_field_updater", str(tmp_path / "missing")])
        assert exc_info.value.code == 1
        assert "does not exist" in capsys.readouterr().err

    def test_reexports_driver_helper(self) -> None:
        assert callable(was_launched_from_driver)
        assert "tag_field_updater.utils.cli_args" in sys.modules
