"""
Tests for metadata_scrubber.utils.cli_args
Gap: no tests existed for CLI argument parsing and validation.

Changed in 3.2.0: the sub-folder scope pair and its shared default (REC-4).
Changed in 4.1.0: records which switch flags the launcher passed, so a
folder-only launch keeps the saved preferences (W3-1).
"""

import pytest

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from metadata_scrubber.utils.cli_args import (
    ScrubberArgs,
    parse,
    validate_args,
)


class TestScrubberArgsDefaults:
    def test_all_defaults(self):
        args = ScrubberArgs()
        assert args.folder_path == ""
        assert args.live_mode is False
        assert args.auto_start is False
        assert args.auto_end is False
        assert args.preserve_lyrics is True
        assert args.preserve_album_artist is True
        assert args.preserve_embedded_art is True
        assert args.recursive is DEFAULT_RECURSIVE_SCAN
        assert args.preserve_lyrics_given is False
        assert args.preserve_album_artist_given is False
        assert args.preserve_embedded_art_given is False
        assert args.recursive_given is False


class TestParse:
    def test_empty_argv_returns_defaults(self):
        args = parse([])
        assert args.folder_path == ""
        assert args.live_mode is False
        assert args.auto_start is False
        assert args.auto_end is False

    def test_folder_path_extracted(self, tmp_path):
        folder = str(tmp_path)
        args = parse(["ignored", folder])
        assert args.folder_path == folder

    def test_live_mode_flag(self, tmp_path):
        args = parse(["ignored", str(tmp_path), "ignored", "--live"])
        assert args.live_mode is True

    def test_dry_mode_default(self, tmp_path):
        args = parse(["ignored", str(tmp_path)])
        assert args.live_mode is False

    def test_auto_start_flag(self, tmp_path):
        args = parse(["ignored", str(tmp_path), "ignored", "ignored", "--start"])
        assert args.auto_start is True

    def test_auto_end_flag(self, tmp_path):
        args = parse(
            ["ignored", str(tmp_path), "ignored", "ignored", "ignored", "--end"]
        )
        assert args.auto_end is True

    def test_no_preserve_lyrics(self, tmp_path):
        folder = str(tmp_path)
        args = parse(
            ["ignored", folder, "ignored", "ignored", "ignored", "--no-preserve-lyrics"]
        )
        assert args.preserve_lyrics is False

    def test_preserve_lyrics_default(self, tmp_path):
        args = parse(["ignored", str(tmp_path)])
        assert args.preserve_lyrics is True

    def test_no_preserve_album_artist(self, tmp_path):
        folder = str(tmp_path)
        args = parse(
            [
                "ignored",
                folder,
                "ignored",
                "ignored",
                "ignored",
                "--no-preserve-album-artist",
            ]
        )
        assert args.preserve_album_artist is False

    def test_no_preserve_embedded_art(self, tmp_path):
        folder = str(tmp_path)
        args = parse(
            [
                "ignored",
                folder,
                "ignored",
                "ignored",
                "ignored",
                "--no-preserve-embedded-art",
            ]
        )
        assert args.preserve_embedded_art is False

    def test_all_flags_combined(self, tmp_path):
        folder = str(tmp_path)
        argv = [
            "ignored",
            folder,
            "--live",
            "--start",
            "--end",
            "--no-preserve-lyrics",
            "--no-preserve-album-artist",
            "--no-preserve-embedded-art",
        ]
        args = parse(argv)
        assert args.folder_path == folder
        assert args.live_mode is True
        assert args.auto_start is True
        assert args.auto_end is True
        assert args.preserve_lyrics is False
        assert args.preserve_album_artist is False
        assert args.preserve_embedded_art is False


class TestGivenMarkers:
    """W3-1: only switch flags present in argv override saved values."""

    def test_absent_flags_are_not_recorded_as_given(self, tmp_path):
        args = parse(["prog", str(tmp_path)])
        assert args.preserve_lyrics_given is False
        assert args.preserve_album_artist_given is False
        assert args.preserve_embedded_art_given is False
        assert args.recursive_given is False

    def test_negative_preserve_flags_are_recorded_as_given(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--no-preserve-lyrics",
                "--no-preserve-album-artist",
                "--no-preserve-embedded-art",
            ]
        )
        assert args.preserve_lyrics is False
        assert args.preserve_lyrics_given is True
        assert args.preserve_album_artist is False
        assert args.preserve_album_artist_given is True
        assert args.preserve_embedded_art is False
        assert args.preserve_embedded_art_given is True

    def test_positive_preserve_flags_are_recorded_as_given(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--preserve-lyrics",
                "--preserve-album-artist",
                "--preserve-embedded-art",
            ]
        )
        assert args.preserve_lyrics is True
        assert args.preserve_lyrics_given is True
        assert args.preserve_album_artist is True
        assert args.preserve_album_artist_given is True
        assert args.preserve_embedded_art is True
        assert args.preserve_embedded_art_given is True

    def test_recursive_pair_records_given(self, tmp_path):
        assert parse(["prog", str(tmp_path), "--recursive"]).recursive_given is True
        assert parse(["prog", str(tmp_path), "--no-recursive"]).recursive_given is True

    def test_last_preserve_spelling_wins_and_records_given(self, tmp_path):
        args = parse(
            [
                "prog",
                str(tmp_path),
                "--no-preserve-lyrics",
                "--preserve-lyrics",
                "--preserve-album-artist",
                "--no-preserve-album-artist",
            ]
        )
        assert args.preserve_lyrics is True
        assert args.preserve_album_artist is False
        assert args.preserve_lyrics_given is True
        assert args.preserve_album_artist_given is True


class TestValidateArgs:
    def test_no_folder_path_passes(self):
        args = ScrubberArgs()
        errors = validate_args(args)
        assert errors == []

    def test_valid_folder_path_passes(self, tmp_path):
        args = ScrubberArgs(folder_path=str(tmp_path))
        errors = validate_args(args)
        assert errors == []

    def test_nonexistent_path_returns_error(self):
        args = ScrubberArgs(folder_path="/no/such/path")
        errors = validate_args(args)
        assert len(errors) == 1
        assert "does not exist" in errors[0].lower()

    def test_file_path_returns_error(self, tmp_path):
        file_path = tmp_path / "file.txt"
        file_path.write_bytes(b"x")
        args = ScrubberArgs(folder_path=str(file_path))
        errors = validate_args(args)
        assert len(errors) == 1
        assert "not a directory" in errors[0].lower()


class TestParseInvalidFolderPath:
    """Regression: parse() used to discard validation errors and exit
    silently with SystemExit(1). Errors must now reach stderr."""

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
        assert "Metadata Scrubber:" in captured.err

    def test_nothing_printed_to_stdout_on_invalid_path(self, tmp_path, capsys):
        missing = tmp_path / "does_not_exist"
        with pytest.raises(SystemExit):
            parse(["prog", str(missing)])
        captured = capsys.readouterr()
        assert captured.out == ""


class TestDriverDisplayFlags:
    """Clear Logs / Parallel handshake flags are display-only state."""

    def test_flags_absent_by_default(self):
        args = parse(["prog"])
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_positive_flags_parsed(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--clear-logs", "--parallel-run"])
        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_negative_flags_parsed(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--no-clear-logs", "--no-parallel-run"])
        assert args.clear_logs is False
        assert args.parallel_run is False


class TestRecursiveScope:
    """The scan scope pair, and the shared default when it is absent."""

    def test_positive_token_turns_it_on(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--recursive"])
        assert args.recursive is True

    def test_negative_token_turns_it_off(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--no-recursive"])
        assert args.recursive is False

    def test_the_last_token_wins(self, tmp_path):
        args = parse(["prog", str(tmp_path), "--recursive", "--no-recursive"])
        assert args.recursive is False
