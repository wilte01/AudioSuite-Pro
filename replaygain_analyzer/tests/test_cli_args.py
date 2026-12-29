"""
Tests for replaygain_analyzer.utils.cli_args

Covers:
    - validate_args: shared folder path and target LUFS checks
    - parse: happy path argument assignment (unique layout — argv[2]
      carries the target LUFS value)
    - parse: invalid folder path exits with errors printed to stderr
      (regression — previously exited silently with no message anywhere)
    - parse: the driver's --recursive / --no-recursive scan scope (3.2.0 REC-2)

Changed in 3.2.0: the scan-scope cases pin last-wins parsing of
--recursive/--no-recursive (REC-2).
Changed in 3.8.0: covers the --tag-mode choice and its named validation error
(plan WP-11).
Changed in 4.1.0: covers defaults derived from core.parameters and the given
markers that keep CLI overrides run-only (W3-2).
"""

import pytest

from replaygain_analyzer.core import parameters
from replaygain_analyzer.utils.cli_args import (
    ReplayGainArgs,
    parse,
    validate_args,
)

# ── validate_args ─────────────────────────────────────────────────────────────


class TestValidateArgs:
    def test_default_args_return_no_errors(self):
        assert validate_args(ReplayGainArgs()) == []

    def test_valid_directory_returns_no_errors(self, tmp_path):
        args = ReplayGainArgs(folder_path=str(tmp_path))
        assert validate_args(args) == []

    def test_nonexistent_folder_path_returns_error(self, tmp_path):
        missing = tmp_path / "does_not_exist"
        args = ReplayGainArgs(folder_path=str(missing))
        errors = validate_args(args)
        assert len(errors) == 1
        assert "does not exist" in errors[0]

    def test_file_path_instead_of_directory_returns_error(self, tmp_path):
        file_path = tmp_path / "not_a_dir.txt"
        file_path.write_text("hello")
        args = ReplayGainArgs(folder_path=str(file_path))
        errors = validate_args(args)
        assert len(errors) == 1
        assert "not a directory" in errors[0]

    @pytest.mark.parametrize("lufs", [-30.0, -5.0, 0.0])
    def test_invalid_target_lufs_returns_error(self, lufs):
        args = ReplayGainArgs(target_lufs=lufs)
        errors = validate_args(args)
        assert any("LUFS" in e for e in errors)


# ── parse — happy path ────────────────────────────────────────────────────────


class TestGivenMarkers:
    """W3-2: only flags the launcher supplied may override saved values."""

    def test_no_args_marks_nothing_given(self):
        args = parse([])

        assert args.target_lufs_given is False
        assert args.recursive_given is False
        assert args.apply_lossless_gain_given is False
        assert args.tag_mode_given is False

    def test_folder_only_marks_nothing_given(self, tmp_path):
        args = parse(["prog", str(tmp_path)])

        assert args.target_lufs_given is False
        assert args.recursive_given is False
        assert args.apply_lossless_gain_given is False
        assert args.tag_mode_given is False

    def test_positional_target_marks_target_given(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-14.0"])

        assert args.target_lufs_given is True

    def test_non_numeric_positional_target_is_not_given(self, tmp_path):
        args = parse(["prog", str(tmp_path), "abc"])

        assert args.target_lufs_given is False

    @pytest.mark.parametrize(
        ("flag", "attribute"),
        [
            ("--apply-gain", "apply_lossless_gain"),
            ("--no-apply-gain", "apply_lossless_gain"),
        ],
    )
    def test_apply_gain_flags_mark_the_switch_given(self, tmp_path, flag, attribute):
        args = parse(["prog", str(tmp_path), flag])

        assert getattr(args, f"{attribute}_given") is True

    @pytest.mark.parametrize(
        ("flag", "attribute"),
        [("--recursive", "recursive"), ("--no-recursive", "recursive")],
    )
    def test_recursive_flags_mark_the_scope_given(self, tmp_path, flag, attribute):
        args = parse(["prog", str(tmp_path), flag])

        assert getattr(args, f"{attribute}_given") is True

    def test_tag_mode_spellings_mark_it_given(self, tmp_path):
        assert parse(["prog", str(tmp_path), "--tag-mode", "r128"]).tag_mode_given
        assert parse(["prog", str(tmp_path), "--tag-mode=r128"]).tag_mode_given

    def test_dataclass_defaults_come_from_the_shared_specs(self):
        args = ReplayGainArgs()

        assert args.target_lufs == float(parameters.TARGET_LUFS.default)
        assert args.recursive is bool(parameters.RECURSIVE.default)
        assert args.apply_lossless_gain is bool(parameters.APPLY_GAIN.default)
        assert args.tag_mode == parameters.TAG_MODE.default


class TestParseHappyPath:
    def test_no_args_returns_defaults(self):
        args = parse([])
        assert args.folder_path == ""
        assert args.target_lufs == -16.0
        assert args.live_mode is False
        assert args.auto_start is False
        assert args.auto_end is False

    def test_folder_path_set_from_argv_1(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.folder_path == str(tmp_path)

    def test_target_lufs_set_from_argv_2(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-14.0"])
        assert args.target_lufs == -14.0

    def test_non_numeric_lufs_keeps_default(self, tmp_path):
        args = parse(["prog", str(tmp_path), "abc"])
        assert args.target_lufs == -16.0

    def test_live_flag_at_argv_3(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--live"])
        assert args.live_mode is True

    def test_dry_flag_at_argv_3(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--dry"])
        assert args.live_mode is False

    def test_start_flag_at_argv_4(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--live", "--start"])
        assert args.auto_start is True

    def test_end_flag_at_argv_5(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--live", "--start", "--end"])
        assert args.auto_end is True


# ── parse — invalid folder path (regression) ─────────────────────────────────


class TestParseInvalidFolderPath:
    def test_nonexistent_folder_raises_systemexit(self, tmp_path):
        missing = tmp_path / "does_not_exist"
        with pytest.raises(SystemExit):
            parse(["prog", str(missing)])

    def test_nonexistent_folder_prints_error_to_stderr(self, tmp_path, capsys):
        missing = tmp_path / "does_not_exist"
        with pytest.raises(SystemExit):
            parse(["prog", str(missing)])
        captured = capsys.readouterr()
        assert "does not exist" in captured.err
        assert str(missing) in captured.err

    def test_file_instead_of_directory_prints_error_to_stderr(self, tmp_path, capsys):
        file_path = tmp_path / "not_a_dir.txt"
        file_path.write_text("hello")
        with pytest.raises(SystemExit):
            parse(["prog", str(file_path)])
        captured = capsys.readouterr()
        assert "not a directory" in captured.err

    def test_error_message_prefixed_with_tool_name(self, tmp_path, capsys):
        missing = tmp_path / "does_not_exist"
        with pytest.raises(SystemExit):
            parse(["prog", str(missing)])
        captured = capsys.readouterr()
        assert "ReplayGain Analyzer:" in captured.err

    def test_nothing_printed_to_stdout_on_invalid_path(self, tmp_path, capsys):
        missing = tmp_path / "does_not_exist"
        with pytest.raises(SystemExit):
            parse(["prog", str(missing)])
        captured = capsys.readouterr()
        assert captured.out == ""


class TestDriverDisplayFlags:
    """Clear Logs / Parallel handshake flags (argv[6]/argv[7])."""

    def test_flags_default_false(self):
        args = ReplayGainArgs()
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_parse_defaults_when_flags_absent(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--dry"])
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_positive_flags_at_positions_6_and_7(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "-16.0",
                "--dry",
                "--no-start",
                "--end",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_negative_flags_parsed(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "-16.0",
                "--live",
                "--start",
                "--no-end",
                "--no-clear-logs",
                "--no-parallel-run",
            ]
        )
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_flags_after_tool_options_are_read(self, tmp_path):
        """The driver appends display flags after the card's own options."""
        args = parse(
            [
                "prog",
                str(tmp_path),
                "-16.0",
                "--dry",
                "--no-start",
                "--no-end",
                "--recursive",
                "--tag-mode",
                "r128",
                "--apply-gain",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        assert args.clear_logs is True
        assert args.parallel_run is True
        assert args.recursive is True
        assert args.tag_mode == "r128"
        assert args.apply_lossless_gain is True


class TestApplyGainFlag:
    """--apply-gain / --no-apply-gain parsing (standalone-only flag)."""

    def test_default_is_false(self):
        args = ReplayGainArgs()
        assert args.apply_lossless_gain is False

    def test_apply_gain_flag_sets_true(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--apply-gain"])
        assert args.apply_lossless_gain is True

    def test_no_apply_gain_flag_sets_false(self, tmp_path):
        args = parse(
            ["prog", str(tmp_path), "-16.0", "--apply-gain", "--no-apply-gain"]
        )
        assert args.apply_lossless_gain is False

    def test_apply_gain_at_any_position(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--apply-gain", "-16.0", "--live"])
        assert args.apply_lossless_gain is True

    def test_absent_flag_keeps_default(self, tmp_path):
        args = parse(["prog", str(tmp_path), "-16.0", "--live", "--start"])
        assert args.apply_lossless_gain is False

    def test_multiple_flags_last_wins(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "-16.0",
                "--apply-gain",
                "--no-apply-gain",
                "--apply-gain",
            ]
        )
        assert args.apply_lossless_gain is True


class TestRecursiveArgs:
    """The window's own argv carries the driver's scan scope (REC-2)."""

    def test_off_by_default(self, tmp_path):
        args = parse(["prog", str(tmp_path)])

        assert args.recursive is False

    def test_recursive_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--recursive"])

        assert args.recursive is True

    def test_no_recursive_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--recursive", "--no-recursive"])

        assert args.recursive is False


class TestTagModeArgs:
    """The --tag-mode choice reaches the app parser (plan WP-11)."""

    def test_default_is_auto(self, tmp_path):
        args = parse(["prog", str(tmp_path)])

        assert args.tag_mode == "auto"

    @pytest.mark.parametrize("mode", ["auto", "replaygain", "r128"])
    def test_flag_parses_each_mode(self, tmp_path, mode):
        args = parse(["prog", str(tmp_path), "--tag-mode", mode])

        assert args.tag_mode == mode

    def test_equals_spelling_parses(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--tag-mode=r128"])

        assert args.tag_mode == "r128"

    def test_case_is_normalised(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--tag-mode", "RePlayGain"])

        assert args.tag_mode == "replaygain"

    def test_last_occurrence_wins(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--tag-mode",
                "r128",
                "--tag-mode",
                "replaygain",
            ]
        )

        assert args.tag_mode == "replaygain"

    def test_invalid_mode_exits_with_named_error(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--tag-mode", "bogus"])

        captured = capsys.readouterr()
        assert "ReplayGain Analyzer:" in captured.err
        assert "Tag mode must be auto, replaygain or r128" in captured.err

    def test_missing_value_exits(self, tmp_path):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--tag-mode"])
