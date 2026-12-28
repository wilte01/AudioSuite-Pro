"""Tests for audio_fingerprinter.utils.cli_args.

Changed in 1.2.0: covers the ``--submit-isrc`` / ``--mb-auth`` / ``--mb-user``
argv parsing (Sprint 2 Item 2.3).
Changed in 3.2.0: covers ``--recursive`` / ``--no-recursive``.
Changed in 4.1.0: covers ``--album-mode`` / ``--no-album-mode`` (W2-6).
"""

from __future__ import annotations

import pytest

from audio_fingerprinter.utils.cli_args import (
    FingerprintArgs,
    parse,
    validate_args,
)


class TestParse:
    def test_empty_argv(self):
        args = parse(["prog"])
        assert args.folder_path == ""
        assert args.lookup_enabled is True
        assert args.write_tags is False

    def test_folder_path(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.folder_path == str(tmp_path)

    def test_no_lookup(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--no-lookup"])
        assert args.lookup_enabled is False

    def test_lookup(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--lookup"])
        assert args.lookup_enabled is True

    def test_write_tags(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--write-tags"])
        assert args.write_tags is True

    def test_threshold(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--threshold", "0.8"])
        assert args.threshold == 0.8

    def test_max_length(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--max-length", "300"])
        assert args.max_length == 300

    def test_fpcalc_path(self, tmp_path):
        exe = tmp_path / "fpcalc.exe"
        exe.write_bytes(b"\x00")
        args = parse(["prog", str(tmp_path), "--fpcalc", str(exe)])
        assert args.fpcalc_path == str(exe)

    def test_api_key(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--api-key", "mykey123"])
        assert args.api_key == "mykey123"

    def test_dry_mode(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--dry"])
        assert args.live_mode is False

    def test_live_mode(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--live"])
        assert args.live_mode is True

    def test_auto_start(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--start"])
        assert args.auto_start is True

    def test_end_no_end(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--end", "--no-end"])
        assert args.auto_end is False

    def test_clear_logs(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--clear-logs"])
        assert args.clear_logs is True

    def test_parallel_run(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--parallel-run"])
        assert args.parallel_run is True

    def test_invalid_threshold_ignored(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--threshold", "abc"])
        assert args.threshold == 0.5

    def test_invalid_max_length_ignored(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--max-length", "abc"])
        assert args.max_length == 120

    def test_write_mbids(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--write-mbids"])
        assert args.write_mbids is True

    def test_no_write_mbids(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--no-write-mbids"])
        assert args.write_mbids is False

    def test_mbid_region_normalised_to_uppercase(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--mbid-region", "gb"])
        assert args.mbid_region == "GB"

    def test_mbid_region_default_empty(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.mbid_region == ""

    def test_submit_isrc_defaults_off(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.submit_isrc is False
        assert args.mb_auth == "oauth"
        assert args.mb_user == ""

    def test_submit_isrc_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--submit-isrc"])
        assert args.submit_isrc is True

    def test_no_submit_isrc_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--submit-isrc", "--no-submit-isrc"])
        assert args.submit_isrc is False

    def test_mb_auth_and_user(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--submit-isrc",
                "--mb-auth",
                "APP-TOKEN",
                "--mb-user",
                "alice",
            ]
        )
        assert args.mb_auth == "app-token"
        assert args.mb_user == "alice"

    def test_unknown_mb_auth_is_ignored(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--mb-auth", "bogus"])
        assert args.mb_auth == "oauth"

    def test_album_mode_defaults_off(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.album_mode is False

    def test_album_mode_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--album-mode"])
        assert args.album_mode is True

    def test_no_album_mode_flag(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--album-mode", "--no-album-mode"])
        assert args.album_mode is False


class TestValidateArgs:
    def test_valid_args(self):
        args = FingerprintArgs(threshold=0.5, max_length=120)
        errors = validate_args(args)
        assert errors == []

    def test_threshold_below_zero(self):
        args = FingerprintArgs(threshold=-0.1)
        errors = validate_args(args)
        assert any("Min Score" in e for e in errors)

    def test_threshold_above_one(self):
        args = FingerprintArgs(threshold=1.5)
        errors = validate_args(args)
        assert any("Min Score" in e for e in errors)

    def test_threshold_off_step_is_refused(self):
        args = FingerprintArgs(threshold=0.33)
        errors = validate_args(args)
        assert any("steps of 0.05" in e for e in errors)

    def test_max_length_too_small(self):
        args = FingerprintArgs(max_length=0)
        errors = validate_args(args)
        assert any("Max Length" in e for e in errors)

    def test_max_length_too_large(self):
        args = FingerprintArgs(max_length=999)
        errors = validate_args(args)
        assert any("Max Length" in e for e in errors)

    def test_parser_refuses_off_step_threshold(self, tmp_path):
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "--threshold", "0.33"])

    def test_nonexistent_fpcalc_path(self):
        args = FingerprintArgs(fpcalc_path="/nonexistent/fpcalc")
        errors = validate_args(args)
        assert any("fpcalc" in e for e in errors)

    def test_nonexistent_folder(self):
        args = FingerprintArgs(folder_path="/nonexistent/path")
        errors = validate_args(args)
        assert any("does not exist" in e for e in errors)

    def test_folder_is_file(self, tmp_path):
        f = tmp_path / "file.txt"
        f.write_text("x")
        args = FingerprintArgs(folder_path=str(f))
        errors = validate_args(args)
        assert any("not a directory" in e for e in errors)


class TestFingerprintArgs:
    def test_to_params(self):
        args = FingerprintArgs(
            lookup_enabled=False,
            write_tags=True,
            live_mode=True,
            threshold=0.7,
            max_length=300,
            fpcalc_path="/path/to/fpcalc",
        )
        params = args.to_params()
        assert params.lookup_enabled is False
        assert params.write_tags is True
        assert params.is_dry_run is False
        assert params.threshold == 0.7
        assert params.max_length == 300
        assert params.fpcalc_path == "/path/to/fpcalc"

    def test_to_params_defaults_mbid_writes_off(self):
        params = FingerprintArgs().to_params()
        assert params.write_mbids is False
        assert params.mbid_region == ""

    def test_to_params_threads_mbid_preferences(self):
        args = FingerprintArgs(
            write_tags=True,
            live_mode=True,
            write_mbids=True,
            mbid_region="GB",
        )
        params = args.to_params()
        assert params.write_mbids is True
        assert params.mbid_region == "GB"

    def test_to_params_defaults_submission_off(self):
        params = FingerprintArgs().to_params()
        assert params.submit_isrc is False

    def test_to_params_threads_submission(self):
        params = FingerprintArgs(submit_isrc=True).to_params()
        assert params.submit_isrc is True

    def test_to_params_defaults_album_mode_off(self):
        assert FingerprintArgs().to_params().album_mode is False

    def test_to_params_threads_album_mode(self):
        params = FingerprintArgs(album_mode=True).to_params()
        assert params.album_mode is True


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


class TestExplicitFlagTracking:
    """Audit: only settings the launcher actually passed override saved values."""

    def test_folder_only_launch_marks_no_setting_given(self, tmp_path):
        args = parse(["prog", str(tmp_path)])

        assert args.recursive_given is False
        assert args.lookup_given is False
        assert args.write_tags_given is False
        assert args.write_mbids_given is False
        assert args.mbid_region_given is False
        assert args.musicbrainz_given is False
        assert args.write_isrc_given is False
        assert args.submit_isrc_given is False
        assert args.album_mode_given is False
        assert args.threshold_given is False
        assert args.max_length_given is False
        assert args.fpcalc_given is False

    def test_no_write_tags_is_parsed_and_marks_the_setting_given(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--write-tags", "--no-write-tags"])

        assert args.write_tags is False
        assert args.write_tags_given is True

    def test_every_driver_pair_marks_its_setting_given(self, tmp_path):
        fpcalc = tmp_path / "fpcalc"
        fpcalc.write_text("", encoding="utf-8")
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--lookup",
                "--no-write-tags",
                "--write-mbids",
                "--mbid-region",
                "GB",
                "--musicbrainz",
                "--write-isrc",
                "--submit-isrc",
                "--album-mode",
                "--threshold",
                "0.8",
                "--max-length",
                "300",
                "--fpcalc",
                str(fpcalc),
                "--recursive",
            ]
        )

        assert args.lookup_given is True
        assert args.write_tags_given is True
        assert args.write_mbids_given is True
        assert args.mbid_region_given is True
        assert args.musicbrainz_given is True
        assert args.write_isrc_given is True
        assert args.submit_isrc_given is True
        assert args.album_mode_given is True
        assert args.threshold_given is True
        assert args.max_length_given is True
        assert args.fpcalc_given is True
        assert args.recursive_given is True
