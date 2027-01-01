"""Tests for library_stats.utils.cli_args.

Covers the G2.3 contract: ``Library_Stats.pyw`` (via
``library_stats.app.main``) must parse the Master Driver's argv and
pre-fill the GUI widgets.

Changed in 1.0.1: adds parser tests for the driver handshake.

Changed in 3.4.0: covers ``--direct`` and ``--camelot``, the two flags the
Master Driver card now sends.
Changed in 3.8.0: covers ``--export-rekordbox`` (WP-10).

Changed in 4.1.0: W4-9 adds the mode/camelot/export given markers and checks
that defaults come from ``library_stats.core.parameters``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from library_stats.utils.cli_args import (
    LibraryStatsArgs,
    parse,
    was_launched_from_driver,
)


class TestLibraryStatsArgs:
    def test_default_values(self) -> None:
        from library_stats.core import parameters

        args = LibraryStatsArgs()
        assert args.folder_path == ""
        assert args.incremental is False
        assert args.refresh is False
        assert args.direct is False
        assert args.camelot is parameters.CAMELOT.default
        assert args.export_csv == parameters.EXPORT_CSV.default
        assert args.export_json == parameters.EXPORT_JSON.default
        assert args.export_m3u == parameters.EXPORT_M3U.default
        assert args.export_html == parameters.EXPORT_HTML.default
        assert args.export_rekordbox == parameters.EXPORT_REKORDBOX.default
        assert args.mode_given is False
        assert args.run_mode_given is False
        assert args.camelot_given is False
        assert args.export_csv_given is False
        assert args.export_json_given is False
        assert args.export_m3u_given is False
        assert args.export_html_given is False
        assert args.export_rekordbox_given is False
        assert args.live_mode is False
        assert args.auto_start is False
        assert args.auto_end is False
        assert args.clear_logs is False
        assert args.parallel_run is False


class TestParse:
    def test_bare_launch_returns_defaults(self) -> None:
        assert parse(["library_stats"]) == LibraryStatsArgs()

    def test_positional_directory(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path)])
        assert args.folder_path == str(tmp_path)

    def test_incremental_flag(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--incremental"])
        assert args.incremental is True
        assert args.mode_given is True

    def test_refresh_flag(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--refresh"])
        assert args.refresh is True
        assert args.mode_given is True

    def test_direct_flag(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--direct"])
        assert args.direct is True
        assert args.incremental is False
        assert args.refresh is False
        assert args.mode_given is True

    def test_bare_launch_marks_nothing_given(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path)])
        assert args.mode_given is False
        assert args.run_mode_given is False
        assert args.camelot_given is False
        assert args.export_csv_given is False
        assert args.export_json_given is False
        assert args.export_m3u_given is False
        assert args.export_html_given is False
        assert args.export_rekordbox_given is False

    def test_camelot_flag(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--camelot"])
        assert args.camelot is True
        assert args.camelot_given is True

    def test_no_camelot_flag_is_given_false(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--no-camelot"])
        assert args.camelot is False
        assert args.camelot_given is True

    def test_last_camelot_flag_wins(self, tmp_path: Path) -> None:
        args = parse(
            [
                "library_stats",
                str(tmp_path),
                "--camelot",
                "--no-camelot",
            ]
        )
        assert args.camelot is False
        assert args.camelot_given is True

    def test_driver_argv_is_fully_parsed(self, tmp_path: Path) -> None:
        args = parse(
            [
                "library_stats",
                str(tmp_path),
                "--incremental",
                "--refresh",
                "--export-csv",
                str(tmp_path / "stats.csv"),
                "--export-json",
                str(tmp_path / "stats.json"),
                "--dry",
                "--start",
                "--end",
            ]
        )
        assert args.folder_path == str(tmp_path)
        assert args.incremental is True
        assert args.refresh is True
        assert args.export_csv == str(tmp_path / "stats.csv")
        assert args.export_json == str(tmp_path / "stats.json")
        assert args.mode_given is True
        assert args.run_mode_given is True
        assert args.export_csv_given is True
        assert args.export_json_given is True
        assert args.export_m3u_given is False
        assert args.export_html_given is False
        assert args.export_rekordbox_given is False
        assert args.camelot_given is False
        assert args.live_mode is False
        assert args.auto_start is True
        assert args.auto_end is True

    def test_live_and_dry_mark_the_strip_mode_given(self, tmp_path: Path) -> None:
        live = parse(["library_stats", str(tmp_path), "--live"])
        assert live.live_mode is True
        assert live.run_mode_given is True
        assert live.mode_given is False
        dry = parse(["library_stats", str(tmp_path), "--dry"])
        assert dry.live_mode is False
        assert dry.run_mode_given is True
        assert dry.mode_given is False
        bare = parse(["library_stats", str(tmp_path)])
        assert bare.live_mode is False
        assert bare.run_mode_given is False

    def test_export_rekordbox_is_parsed(self, tmp_path: Path) -> None:
        target = tmp_path / "collection.xml"
        args = parse(
            ["library_stats", str(tmp_path), "--export-rekordbox", str(target)]
        )
        assert args.export_rekordbox == str(target)
        assert args.export_rekordbox_given is True

    def test_unknown_flags_are_ignored(self, tmp_path: Path) -> None:
        args = parse(["library_stats", str(tmp_path), "--future-flag", "x"])
        assert args.folder_path == str(tmp_path)

    def test_invalid_path_exits(self, tmp_path: Path, capsys) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse(["library_stats", str(tmp_path / "missing")])
        assert exc_info.value.code == 1
        assert "does not exist" in capsys.readouterr().err

    def test_reexports_driver_helper(self) -> None:
        assert callable(was_launched_from_driver)
        assert "library_stats.utils.cli_args" in sys.modules
