"""
Tests for music_format_converter.utils.cli_args
Covers: parse(), validate_args(), ConverterArgs dataclass

Changed in 4.1.0: locks given-flag tracking and target-loudness validation
(audit).
"""

import sys

import pytest

from music_format_converter.utils.cli_args import ConverterArgs, parse, validate_args

# ═════════════════════════════════════════════════════════════════════════════
# validate_args
# ═════════════════════════════════════════════════════════════════════════════


class TestValidateArgs:
    def test_empty_args_returns_no_errors(self):
        assert validate_args(ConverterArgs()) == []

    def test_valid_existing_folder_no_error(self, tmp_path):
        args = ConverterArgs(folder_path=str(tmp_path))
        assert validate_args(args) == []

    def test_nonexistent_folder_returns_error(self):
        args = ConverterArgs(folder_path="/no/such/path/xyz")
        errors = validate_args(args)
        assert len(errors) == 1
        assert "does not exist" in errors[0]

    def test_file_path_as_folder_returns_error(self, tmp_path):
        f = tmp_path / "file.txt"
        f.write_bytes(b"x")
        args = ConverterArgs(folder_path=str(f))
        errors = validate_args(args)
        assert any("not a directory" in e for e in errors)

    def test_valid_output_format_no_error(self):
        args = ConverterArgs(output_format="mp3")
        assert validate_args(args) == []

    def test_invalid_output_format_returns_error(self):
        args = ConverterArgs(output_format="xyz")
        errors = validate_args(args)
        assert any("Invalid output format" in e for e in errors)

    def test_valid_quality_values_accepted(self):
        for q in ("highest", "high", "medium", "low"):
            args = ConverterArgs(quality=q)
            assert validate_args(args) == [], f"Quality '{q}' should be valid"

    def test_invalid_quality_returns_error(self):
        args = ConverterArgs(quality="ultra")
        errors = validate_args(args)
        assert any("Invalid quality" in e for e in errors)

    def test_valid_output_dir_no_error(self, tmp_path):
        args = ConverterArgs(output_dir=str(tmp_path))
        assert validate_args(args) == []

    def test_valid_sample_rate_values_accepted(self):
        for sr in ("source", "44100", "48000", "88200", "96000", "176400", "192000"):
            args = ConverterArgs(sample_rate=sr)
            assert validate_args(args) == [], f"Sample rate '{sr}' should be valid"

    def test_invalid_sample_rate_returns_error(self):
        args = ConverterArgs(sample_rate="12345")
        errors = validate_args(args)
        assert any("Invalid sample rate" in e for e in errors)

    def test_valid_bit_depth_values_accepted(self):
        for bd in ("auto", "16", "24", "32", "float"):
            args = ConverterArgs(bit_depth=bd)
            assert validate_args(args) == [], f"Bit depth '{bd}' should be valid"

    def test_invalid_bit_depth_returns_error(self):
        args = ConverterArgs(bit_depth="64")
        errors = validate_args(args)
        assert any("Invalid bit depth" in e for e in errors)

    def test_nonexistent_output_dir_returns_error(self):
        args = ConverterArgs(output_dir="/no/such/output")
        errors = validate_args(args)
        assert any("does not exist" in e for e in errors)

    def test_file_as_output_dir_returns_error(self, tmp_path):
        f = tmp_path / "file.txt"
        f.write_bytes(b"x")
        args = ConverterArgs(output_dir=str(f))
        errors = validate_args(args)
        assert any("not a directory" in e for e in errors)

    def test_delete_originals_with_output_dir_no_error(self, tmp_path):
        """
        Regression: delete_originals + output_dir together used to be
        rejected here (cli_args.py) even though file_processor.py's delete
        step removes the source file independent of where the converted
        output lands -- the restriction had no basis in the processing
        code. It has been removed; this combination is a legitimate
        "convert elsewhere, clean up source" workflow.
        """
        args = ConverterArgs(delete_originals=True, output_dir=str(tmp_path))
        assert validate_args(args) == []

    def test_delete_originals_without_output_dir_no_error(self):
        args = ConverterArgs(delete_originals=True)
        assert validate_args(args) == []

    def test_returns_list(self):
        assert isinstance(validate_args(ConverterArgs()), list)

    def test_multiple_errors_returned_together(self):
        args = ConverterArgs(
            folder_path="/no/such/path",
            output_format="xyz",
        )
        errors = validate_args(args)
        assert len(errors) >= 2

    # Changed in 3.6.0: the WP-4 encoding options are validated together.
    def test_valid_encoding_options_accepted(self):
        args = ConverterArgs(
            output_format="mp3",
            bitrate_kbps="192",
            rate_mode="cbr",
            resampler="swr",
            copy=False,
            overwrite="rename",
        )
        assert validate_args(args) == []

    def test_unsupported_bitrate_for_codec_is_reported(self):
        args = ConverterArgs(output_format="ogg", bitrate_kbps="128")
        errors = validate_args(args)
        assert any(
            "OGG does not accept an explicit bitrate" in error for error in errors
        )

    def test_unsupported_rate_mode_for_codec_is_reported(self):
        args = ConverterArgs(output_format="wma", rate_mode="vbr")
        errors = validate_args(args)
        assert any("WMA does not support VBR" in error for error in errors)

    def test_spx_explicit_sample_rate_is_reported(self):
        args = ConverterArgs(output_format="spx", sample_rate="48000")
        errors = validate_args(args)
        assert any("SPX accepts only 8, 16 or 32 kHz" in error for error in errors)

    def test_non_numeric_bitrate_is_reported(self):
        args = ConverterArgs(output_format="mp3", bitrate_kbps="fast")
        errors = validate_args(args)
        assert any("whole number of kbps" in error for error in errors)

    def test_invalid_resampler_and_overwrite_are_reported(self):
        args = ConverterArgs(resampler="sox", overwrite="merge")
        errors = validate_args(args)
        assert any("Invalid resampler" in error for error in errors)
        assert any("Invalid overwrite rule" in error for error in errors)

    def test_copy_conflicts_are_reported(self):
        args = ConverterArgs(
            output_format="mp3",
            copy=True,
            bitrate_kbps="128",
            sample_rate="48000",
        )
        errors = validate_args(args)
        assert any("Stream copy cannot set a bitrate" in error for error in errors)
        assert any(
            "Stream copy cannot change the sample rate" in error for error in errors
        )


# ═════════════════════════════════════════════════════════════════════════════
# parse()
# ═════════════════════════════════════════════════════════════════════════════


class TestParse:
    def test_no_args_returns_empty_converter_args(self):
        result = parse(["prog"])
        assert isinstance(result, ConverterArgs)
        # BaseCLIArgs.folder_path defaults to "" (empty string), not None â€”
        # this is the shared convention used across all AudioSuite-Pro
        # tools built on BaseCLIArgs (see audio_suite_shared.cli_dataclasses).
        assert result.folder_path == ""

    def test_positional_folder_path(self, tmp_path):
        result = parse(["prog", str(tmp_path)])
        assert result.folder_path == str(tmp_path)

    def test_positional_output_format_valid(self, tmp_path):
        result = parse(["prog", str(tmp_path), "mp3"])
        assert result.output_format == "mp3"

    def test_positional_output_format_with_dot(self, tmp_path):
        result = parse(["prog", str(tmp_path), ".flac"])
        assert result.output_format == "flac"

    def test_positional_output_format_invalid_ignored(self, tmp_path):
        result = parse(["prog", str(tmp_path), "xyz"])
        assert result.output_format is None

    def test_start_flag_sets_auto_start(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--start"])
        assert result.auto_start is True

    def test_dry_flag_sets_live_mode_false(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--dry"])
        assert result.live_mode is False

    def test_live_flag_sets_live_mode_true(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--live"])
        assert result.live_mode is True

    def test_quality_flag_highest(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--quality", "highest"])
        assert result.quality == "highest"

    def test_quality_flag_invalid_ignored(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--quality", "ultra"])
        assert result.quality is None

    def test_sample_rate_flag_parsed(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--sample-rate", "48000"])
        assert result.sample_rate == "48000"

    def test_sample_rate_flag_invalid_ignored(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--sample-rate", "12345"])
        assert result.sample_rate is None

    def test_bit_depth_flag_parsed(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--bit-depth", "24"])
        assert result.bit_depth == "24"

    def test_bit_depth_flag_invalid_ignored(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--bit-depth", "64"])
        assert result.bit_depth is None

    def test_sample_rate_and_bit_depth_flags_combined(self, tmp_path):
        result = parse(
            [
                "prog",
                str(tmp_path),
                "--sample-rate",
                "96000",
                "--bit-depth",
                "float",
                "--quality",
                "high",
            ]
        )
        assert result.sample_rate == "96000"
        assert result.bit_depth == "float"
        assert result.quality == "high"

    def test_flags_default_to_source_and_auto(self, tmp_path):
        result = parse(["prog", str(tmp_path)])
        assert result.sample_rate is None
        assert result.bit_depth is None

    def test_delete_originals_flag(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--delete-originals"])
        assert result.delete_originals is True

    def test_output_dir_flag(self, tmp_path):
        out = tmp_path / "out"
        out.mkdir()
        result = parse(["prog", str(tmp_path), "--output-dir", str(out)])
        assert result.output_dir == str(out)

    def test_unknown_flag_ignored(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--unknown-flag"])
        assert result.folder_path == str(tmp_path)

    def test_invalid_args_raises_system_exit(self):
        with pytest.raises(SystemExit):
            parse(["prog", "/no/such/path/xyz"])

    def test_delete_originals_with_output_dir_parses_without_error(self, tmp_path):
        """Regression: this combination previously hit validate_args()'s
        removed mutual-exclusion rule and raised SystemExit(1)."""
        out = tmp_path / "out"
        out.mkdir()
        result = parse(
            [
                "prog",
                str(tmp_path),
                "--delete-originals",
                "--output-dir",
                str(out),
            ]
        )
        assert result.delete_originals is True
        assert result.output_dir == str(out)

    # ── Regression: flag immediately after folder path (no output-format
    # positional given) must still be recognized, not silently dropped. ──

    def test_start_flag_at_position_two_recognized(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--start"])
        assert result.auto_start is True
        assert result.output_format is None

    def test_live_flag_at_position_two_recognized(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--live"])
        assert result.live_mode is True

    def test_quality_flag_at_position_two_recognized(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--quality", "high"])
        assert result.quality == "high"

    def test_delete_originals_flag_at_position_two_recognized(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--delete-originals"])
        assert result.delete_originals is True

    def test_output_dir_flag_at_position_two_recognized(self, tmp_path):
        out = tmp_path / "out"
        out.mkdir()
        result = parse(["prog", str(tmp_path), "--output-dir", str(out)])
        assert result.output_dir == str(out)

    def test_multiple_flags_with_no_format_all_recognized(self, tmp_path):
        """All flags should be recognized together when no output-format
        positional is supplied — none should be skipped due to position."""
        result = parse(["prog", str(tmp_path), "--start", "--live"])
        assert result.auto_start is True
        assert result.live_mode is True
        assert result.output_format is None

    def test_no_argv_uses_sys_argv(self, tmp_path, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["prog", str(tmp_path)])
        result = parse()
        assert result.folder_path == str(tmp_path)

    # Changed in 3.6.0: the WP-4 encoding flags (parser + validator).
    def test_encoding_flags_parsed_and_normalised(self, tmp_path):
        result = parse(
            [
                "prog",
                str(tmp_path),
                "--bitrate",
                "192",
                "--rate-mode",
                "CBR",
                "--resampler",
                "SWR",
                "--overwrite",
                "RENAME",
            ]
        )
        assert result.bitrate_kbps == "192"
        assert result.rate_mode == "cbr"
        assert result.resampler == "swr"
        assert result.copy is None
        assert result.overwrite == "rename"

    def test_copy_flag_parsed(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--copy"])
        assert result.copy is True

    def test_no_copy_flag_sets_false(self, tmp_path):
        result = parse(["prog", str(tmp_path), "--no-copy"])
        assert result.copy is False

    def test_encoding_flags_default_to_none(self, tmp_path):
        result = parse(["prog", str(tmp_path)])
        assert result.bitrate_kbps is None
        assert result.rate_mode is None
        assert result.resampler is None
        assert result.copy is None
        assert result.overwrite is None

    def test_invalid_rate_mode_raises_system_exit(self, tmp_path):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--rate-mode", "fast"])

    def test_copy_with_bitrate_raises_system_exit(self, tmp_path):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--bitrate", "128", "--copy"])


class TestParseInvalidFolderPath:
    """Regression: parse() used to discard validation errors and exit
    silently with SystemExit(1). Errors must now reach stderr."""

    def test_nonexistent_folder_raises_systemexit(self):
        with pytest.raises(SystemExit):
            parse(["prog", "/no/such/path/xyz"])

    def test_nonexistent_folder_prints_error_to_stderr(self, capsys):
        with pytest.raises(SystemExit):
            parse(["prog", "/no/such/path/xyz"])
        captured = capsys.readouterr()
        assert "does not exist" in captured.err
        assert "/no/such/path/xyz" in captured.err

    def test_file_instead_of_directory_prints_error_to_stderr(self, tmp_path, capsys):
        file_path = tmp_path / "not_a_dir.txt"
        file_path.write_text("hello")
        with pytest.raises(SystemExit):
            parse(["prog", str(file_path)])
        captured = capsys.readouterr()
        assert "not a directory" in captured.err

    def test_invalid_output_dir_prints_error_to_stderr(self, capsys):
        with pytest.raises(SystemExit):
            parse(["prog", "--output-dir", "/no/such/output/dir"])
        captured = capsys.readouterr()
        assert "does not exist" in captured.err

    def test_error_message_prefixed_with_tool_name(self, capsys):
        with pytest.raises(SystemExit):
            parse(["prog", "/no/such/path/xyz"])
        captured = capsys.readouterr()
        assert "Music Format Converter:" in captured.err

    def test_nothing_printed_to_stdout_on_invalid_path(self, capsys):
        with pytest.raises(SystemExit):
            parse(["prog", "/no/such/path/xyz"])
        captured = capsys.readouterr()
        assert captured.out == ""


class TestDriverDisplayFlags:
    def test_flags_default_false(self):
        args = ConverterArgs()
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_positive_flags_parsed(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--dry",
                "--start",
                "--quality",
                "high",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        assert args.clear_logs is True
        assert args.parallel_run is True
        assert args.quality == "high"

    def test_negative_flags_parsed(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--live",
                "--no-clear-logs",
                "--no-parallel-run",
            ]
        )
        assert args.clear_logs is False
        assert args.parallel_run is False


class TestAutoEndFlag:
    def test_end_flag_sets_auto_end(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--start", "--end"])
        assert args.auto_end is True

    def test_no_end_flag_clears_auto_end(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--start", "--end", "--no-end"])
        assert args.auto_end is False


class TestNormalizeMp3Flag:
    def test_flags_default_false(self):
        args = ConverterArgs()
        assert args.normalize_mp3 is False
        assert args.target_lufs == -16.0

    def test_normalize_flag_parsed(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--normalize-mp3"])
        assert args.normalize_mp3 is True

    def test_target_lufs_parsed(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--normalize-mp3", "--target-lufs", "-14"])
        assert args.normalize_mp3 is True
        assert args.target_lufs == -14.0

    def test_target_lufs_flag_alone(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--target-lufs", "-12.5"])
        assert args.target_lufs == -12.5

    def test_invalid_target_lufs_keeps_default(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--target-lufs", "not-a-number"])
        assert args.target_lufs == -16.0

    @pytest.mark.parametrize("value", ["-40.5", "-4.5", "-14.3"])
    def test_target_lufs_outside_bounds_or_step_is_refused(self, tmp_path, value):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--target-lufs", value])

    def test_explicit_default_target_lufs_is_marked_given(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--target-lufs", "-16"])
        assert args.target_lufs == -16.0
        assert args.target_lufs_given is True

    def test_absent_mode_flag_is_not_given(self, tmp_path):
        assert parse(["prog", str(tmp_path)]).mode_given is False
        assert parse(["prog", str(tmp_path), "--dry"]).mode_given is True
        assert parse(["prog", str(tmp_path), "--live"]).mode_given is True

    def test_position_two_flags_recognized(self, tmp_path):
        """--normalize-mp3 immediately after the folder is a valid layout."""
        args = parse(["prog", str(tmp_path), "--normalize-mp3"])
        assert args.normalize_mp3 is True


class TestDitherFlag:
    """The --dither/--no-dither opt-out (plan E1, decision D1 option A)."""

    def test_absent_flag_stays_tri_state_none(self, tmp_path):
        """None must survive so the GUI default (dither on) is not clobbered
        by a driver's argv that simply never mentions the flag."""
        assert ConverterArgs().dither is None
        assert parse(["prog", str(tmp_path)]).dither is None
        assert parse(["prog", str(tmp_path), "wav"]).dither is None

    def test_no_dither_parses_false(self, tmp_path):
        assert parse(["prog", str(tmp_path), "--no-dither"]).dither is False

    def test_dither_parses_true(self, tmp_path):
        assert parse(["prog", str(tmp_path), "--dither"]).dither is True

    def test_dither_is_the_documented_opt_out_only(self, tmp_path):
        """There must be exactly one opt-out token, and it must win when both
        appear last (click's own --flag/--no-flag semantics)."""
        args = parse(["prog", str(tmp_path), "--dither", "--no-dither"])
        assert args.dither is False

    def test_parsed_mid_flag_ladder(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "wav",
                "--quality",
                "high",
                "--bit-depth",
                "16",
                "--no-dither",
            ]
        )
        assert args.dither is False
        assert args.output_format == "wav"
        assert args.bit_depth == "16"

    def test_flag_is_not_a_handshake_token(self, tmp_path):
        """--dither must reach the converter, not be swallowed by the shared
        driver handshake consumer."""
        args = parse(["prog", str(tmp_path), "--dither"])
        assert args.dither is True
        assert args.auto_start is False
        assert args.auto_end is False
