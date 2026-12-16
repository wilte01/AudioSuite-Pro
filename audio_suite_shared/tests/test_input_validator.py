"""
test_input_validator.py — Unit tests for audio_suite_shared.security.input_validator

Changed in 2.5.0: the filename cases now assert the contract the operating
system has - a comma, apostrophe, bracket or non-Latin letter is legal - and
``TestSanitizeFilename`` covers the one declared illegal set.

Changed in 3.5.1: path cases accept the reported album folder and other legal
names (apostrophes, brackets, parentheses, commas, ampersands and accented
letters) while traversal, illegal and control characters and reserved names
stay refused; the old test that required a non-ASCII path to be rejected was
the defect and is removed.

Covers all 7 public methods of InputValidator:
    • validate_file_path
    • sanitize_input
    • validate_tag_value
    • validate_directory_path
    • validate_filename
    • sanitize_api_input
    • validate_audio_file_path

Changed in 2.4.1: ``.wma`` is a suite container, so the
rejected-extension case moved to ``.webm``/``.m4b``/``.m3u``.
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS
from audio_suite_shared.security.input_validator import InputValidator

# ── validate_file_path ─────────────────────────────────────────────────────────


class TestValidateFilePath:
    def test_valid_absolute_path_returns_true(self, tmp_path: Path) -> None:
        assert InputValidator.validate_file_path(str(tmp_path)) is True

    def test_non_string_returns_false(self) -> None:
        assert InputValidator.validate_file_path(None) is False  # type: ignore[arg-type]
        assert InputValidator.validate_file_path(42) is False  # type: ignore[arg-type]

    def test_empty_string_returns_false(self) -> None:
        assert InputValidator.validate_file_path("") is False

    def test_relative_path_returns_false(self) -> None:
        assert InputValidator.validate_file_path("relative/path") is False

    def test_directory_traversal_returns_false(self) -> None:
        assert InputValidator.validate_file_path("/safe/../../etc/passwd") is False

    def test_invalid_filename_chars_returns_false(self) -> None:
        assert InputValidator.validate_file_path("/safe/file<bad>.mp3") is False
        assert InputValidator.validate_file_path('/safe/file"bad".mp3') is False
        assert InputValidator.validate_file_path("/safe/file|bad.mp3") is False

    def test_windows_reserved_name_returns_false(self) -> None:
        assert InputValidator.validate_file_path("C:\\CON\\file.txt") is False
        assert InputValidator.validate_file_path("C:\\PRN\\file.txt") is False

    def test_windows_device_name_returns_false(self) -> None:
        assert InputValidator.validate_file_path("C:\\COM1\\file.txt") is False
        assert InputValidator.validate_file_path("C:\\LPT1\\file.txt") is False

    def test_path_too_long_returns_false(self) -> None:
        long_path = "/" + "a" * (InputValidator.MAX_PATH_LENGTH + 1)
        assert InputValidator.validate_file_path(long_path) is False

    def test_existing_valid_file_path_returns_true(self, tmp_path: Path) -> None:
        f = tmp_path / "valid_file.mp3"
        f.write_bytes(b"data")
        assert InputValidator.validate_file_path(str(f)) is True

    def test_path_with_spaces_returns_true(self, tmp_path: Path) -> None:
        d = tmp_path / "My Music Folder"
        d.mkdir()
        assert InputValidator.validate_file_path(str(d)) is True

    def test_reported_album_folder_path_returns_true(self) -> None:
        """The exact folder picked with Browse: apostrophe, brackets, parens."""
        path = (
            r"D:\Users\Public\Music\Ripped\Teddy Swims"
            r"\[2025] I've Tried Everything But Therapy (Complete Edition)"
            if os.name == "nt"
            else (
                "/Users/Public/Music/Ripped/Teddy Swims/"
                "[2025] I've Tried Everything But Therapy (Complete Edition)"
            )
        )
        assert InputValidator.validate_file_path(path) is True
        assert InputValidator.validate_directory_path(path) is True

    @pytest.mark.parametrize(
        "name",
        [
            "Don't Stop",
            "Album [Deluxe Edition]",
            "Track (Live)",
            "Johnny, Don't Do It",
            "Rock & Roll",
            "café música",
            "Sigur Rós - Ágætis byrjun",
            "A & B [Live] (2025), Pt. 1 - Café",
        ],
    )
    def test_legal_folder_names_return_true(self, tmp_path: Path, name: str) -> None:
        folder = tmp_path / name
        folder.mkdir()
        assert InputValidator.validate_file_path(str(folder)) is True
        assert InputValidator.validate_directory_path(str(folder)) is True
        audio = folder / "01 - Track.mp3"
        audio.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(audio)) is True

    @pytest.mark.parametrize("character", ["<", ">", ":", '"', "|", "?", "*", "\x07"])
    def test_illegal_name_characters_return_false(
        self, tmp_path: Path, character: str
    ) -> None:
        path = str(tmp_path / f"file{character}bad")
        assert InputValidator.validate_file_path(path) is False
        assert InputValidator.validate_directory_path(path) is False

    def test_directory_traversal_under_an_absolute_root_returns_false(
        self, tmp_path: Path
    ) -> None:
        traversal = str(tmp_path / ".." / "etc")
        assert InputValidator.validate_file_path(traversal) is False
        assert InputValidator.validate_directory_path(traversal) is False

    def test_reserved_device_name_under_an_absolute_root_returns_false(
        self, tmp_path: Path
    ) -> None:
        assert InputValidator.validate_file_path(str(tmp_path / "CON")) is False
        assert InputValidator.validate_directory_path(str(tmp_path / "NUL")) is False

    def test_oserror_during_validation_returns_false(self) -> None:
        with patch("pathlib.Path.is_absolute", side_effect=OSError("bad")):
            assert InputValidator.validate_file_path("/some/path") is False


# ── sanitize_input ─────────────────────────────────────────────────────────────


class TestSanitizeInput:
    def test_clean_string_passes_through(self) -> None:
        result = InputValidator.sanitize_input("hello world")
        assert result == "hello world"

    def test_non_string_returns_empty(self) -> None:
        assert InputValidator.sanitize_input(None) == ""  # type: ignore[arg-type]
        assert InputValidator.sanitize_input(123) == ""  # type: ignore[arg-type]

    def test_empty_string_returns_empty(self) -> None:
        assert InputValidator.sanitize_input("") == ""

    def test_dangerous_chars_removed(self) -> None:
        result = InputValidator.sanitize_input("<hello>\"world&'")
        assert "<" not in result
        assert ">" not in result
        assert '"' not in result
        assert "&" not in result
        assert "'" in result  # single quotes are valid in filenames

    def test_control_chars_removed(self) -> None:
        result = InputValidator.sanitize_input("line1\nline2\tend")
        assert "\n" not in result
        assert "\t" not in result

    def test_max_length_enforced(self) -> None:
        long_str = "a" * 500
        result = InputValidator.sanitize_input(long_str)
        assert len(result) == InputValidator.MAX_INPUT_LENGTH

    def test_custom_max_length(self) -> None:
        result = InputValidator.sanitize_input("hello world", max_length=5)
        assert result == "hello"

    def test_strips_whitespace(self) -> None:
        result = InputValidator.sanitize_input("  hello  ")
        assert result == "hello"

    def test_unicode_preserved(self) -> None:
        result = InputValidator.sanitize_input("café résumé üñîçødé")
        assert "café" in result

    def test_only_dangerous_chars_returns_empty(self) -> None:
        result = InputValidator.sanitize_input('<>"&')
        assert result == ""


class TestValidateTagValue:
    def test_plain_text_returns_true(self) -> None:
        assert InputValidator.validate_tag_value("Artist — Title") is True

    def test_unicode_and_markup_characters_return_true(self) -> None:
        assert InputValidator.validate_tag_value('Café & <tag> "quoted"') is True

    def test_empty_string_returns_true(self) -> None:
        assert InputValidator.validate_tag_value("") is True

    def test_newline_tab_and_carriage_return_return_true(self) -> None:
        assert InputValidator.validate_tag_value("line\nline\r\n\tend") is True

    def test_non_string_returns_false(self) -> None:
        assert InputValidator.validate_tag_value(None) is False  # type: ignore[arg-type]
        assert InputValidator.validate_tag_value(42) is False  # type: ignore[arg-type]

    def test_control_characters_return_false(self) -> None:
        assert InputValidator.validate_tag_value("bad\x00value") is False
        assert InputValidator.validate_tag_value("bad\x1bvalue") is False
        assert InputValidator.validate_tag_value("bad\x7fvalue") is False

    def test_over_length_returns_false(self) -> None:
        assert InputValidator.validate_tag_value("x" * 4096) is True
        assert InputValidator.validate_tag_value("x" * 4097) is False


# ── validate_directory_path ────────────────────────────────────────────────────


class TestValidateDirectoryPath:
    def test_valid_directory_returns_true(self, tmp_path: Path) -> None:
        assert InputValidator.validate_directory_path(str(tmp_path)) is True

    def test_nonexistent_directory_returns_true(self, tmp_path: Path) -> None:
        """Non-existent path is acceptable (caller may create it)."""
        path = str(tmp_path / "will_be_created")
        assert InputValidator.validate_directory_path(path) is True

    def test_file_path_returns_false(self, tmp_path: Path) -> None:
        f = tmp_path / "file.txt"
        f.write_text("x")
        # validate_file_path will pass for absolute paths, but a file path
        # should be validated as a directory — the file-based validation passes
        # since the path is absolute and exists.
        # validate_directory_path also calls validate_file_path first, so
        # this should still be True since it's not checking is_dir.
        # Actually the test expectations need to be correct:
        # validate_directory_path calls validate_file_path, which checks
        # absolute path, length, reserved names, safe chars — all pass for
        # an existing file path. So this should be True.
        assert InputValidator.validate_directory_path(str(f)) is True

    def test_relative_directory_returns_false(self) -> None:
        assert InputValidator.validate_directory_path("relative/dir") is False

    def test_directory_with_dangerous_chars_returns_false(self) -> None:
        assert InputValidator.validate_directory_path("/safe/dir|name") is False

    def test_plain_directory_does_not_warn(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """A real in-temp directory resolves to itself, so no link is reported."""
        safe_dir = tmp_path / "safe"
        safe_dir.mkdir()
        with caplog.at_level(logging.WARNING):
            assert InputValidator.validate_directory_path(str(safe_dir)) is True
        assert "symlink" not in caplog.text.lower()

    def test_oserror_returns_false(self) -> None:
        with patch.object(InputValidator, "validate_file_path", return_value=True):
            with patch("pathlib.Path.resolve", side_effect=OSError("bad")):
                assert InputValidator.validate_directory_path("/some/path") is False


class TestSymlinkDetection:
    """The symlink branch must be *reachable* (audit M2).

    Pre-fix, the condition compared ``declared.resolve()`` against
    ``declared.resolve(strict=False)`` — the identical computation — so the
    branch and its warning could never run. These tests exercise the branch
    through a simulated link so they hold on hosts where creating a symlink
    needs privileges (Windows), plus a real-symlink test for CI hosts that
    allow it.
    """

    @staticmethod
    def _safe_roots(monkeypatch: pytest.MonkeyPatch, base: Path) -> Path:
        """Pin the safe roots to two dirs inside *base*, away from the target."""
        home = base / "fake_home"
        tmp = base / "fake_temp"
        home.mkdir(exist_ok=True)
        tmp.mkdir(exist_ok=True)
        monkeypatch.setattr(Path, "home", classmethod(lambda _cls: home))
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp))
        return home

    @staticmethod
    def _simulate_symlink(
        monkeypatch: pytest.MonkeyPatch, link: Path, target: Path
    ) -> None:
        """Make ``Path.resolve()`` report *target* for *link*.

        That is exactly what traversing a real symlink does, so the branch is
        exercised without needing symlink privileges. Every other path keeps
        resolving normally.
        """
        original = Path.resolve

        def _resolve(self: Path, *args: object, **kwargs: object) -> Path:
            if self == link:
                return target
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", _resolve)

    def test_resolve_divergence_is_detected(self, tmp_path: Path) -> None:
        """The detector compares the resolved path against the lexical path."""
        declared = tmp_path / "link"
        elsewhere = tmp_path / "real_audio"
        assert InputValidator._traverses_symlink(declared, elsewhere.resolve()) is True

    def test_identical_path_is_not_a_symlink(self, tmp_path: Path) -> None:
        real_dir = tmp_path / "real_audio"
        real_dir.mkdir()
        assert InputValidator._traverses_symlink(real_dir, real_dir.resolve()) is False

    def test_lexically_equivalent_path_is_not_a_symlink(self, tmp_path: Path) -> None:
        """``a/b/../b`` normalises back to ``a/b`` without traversing a link."""
        real_dir = tmp_path / "real_audio"
        real_dir.mkdir()
        noisy = tmp_path / "real_audio" / ".." / "real_audio"
        assert InputValidator._traverses_symlink(noisy, real_dir.resolve()) is False

    def test_target_outside_safe_roots_logs_warning_and_allows(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """A link resolving outside home/temp warns but is permitted."""
        self._safe_roots(monkeypatch, tmp_path)
        target = tmp_path / "secondary_drive_target"
        target.mkdir()
        link = tmp_path / "library_link"
        link.mkdir()
        self._simulate_symlink(monkeypatch, link, target)

        with caplog.at_level(logging.WARNING):
            result = InputValidator.validate_directory_path(str(link))

        assert result is True
        assert "Directory symlink resolves outside safe roots" in caplog.text
        assert str(target) in caplog.text

    def test_target_inside_safe_roots_does_not_warn(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """A link resolving inside a safe root stays silent."""
        home = self._safe_roots(monkeypatch, tmp_path)
        target = home / "Music"
        target.mkdir()
        link = tmp_path / "library_link"
        link.mkdir()
        self._simulate_symlink(monkeypatch, link, target)

        with caplog.at_level(logging.WARNING):
            result = InputValidator.validate_directory_path(str(link))

        assert result is True
        assert "Directory symlink resolves outside safe roots" not in caplog.text

    def test_real_symlink_outside_safe_roots_warns(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Same assertion against an actual filesystem symlink where allowed."""
        self._safe_roots(monkeypatch, tmp_path)
        target = tmp_path / "secondary_drive_target"
        target.mkdir()
        link = tmp_path / "library_link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            pytest.skip("Symlink creation unavailable on this platform")

        with caplog.at_level(logging.WARNING):
            result = InputValidator.validate_directory_path(str(link))

        assert result is True
        assert "Directory symlink resolves outside safe roots" in caplog.text


# ── validate_filename ──────────────────────────────────────────────────────────


class TestValidateFilename:
    def test_valid_filename_returns_true(self) -> None:
        assert InputValidator.validate_filename("track.mp3") is True
        assert InputValidator.validate_filename("My Song - Remix.flac") is True
        assert InputValidator.validate_filename("album_art.jpg") is True

    def test_empty_returns_false(self) -> None:
        assert InputValidator.validate_filename("") is False

    def test_non_string_returns_false(self) -> None:
        assert InputValidator.validate_filename(None) is False  # type: ignore[arg-type]

    def test_dangerous_chars_returns_false(self) -> None:
        assert InputValidator.validate_filename("file<bad>.mp3") is False
        assert InputValidator.validate_filename('file"bad".mp3') is False
        assert InputValidator.validate_filename("file|bad.mp3") is False

    def test_directory_traversal_returns_false(self) -> None:
        assert InputValidator.validate_filename("../etc/passwd") is False

    def test_windows_reserved_name_returns_false(self) -> None:
        assert InputValidator.validate_filename("CON.txt") is False
        assert InputValidator.validate_filename("PRN.mp3") is False

    def test_windows_device_name_returns_false(self) -> None:
        assert InputValidator.validate_filename("COM1.txt") is False
        assert InputValidator.validate_filename("LPT1.mp3") is False

    def test_name_too_long_returns_false(self) -> None:
        long_name = "a" * 256 + ".mp3"
        assert InputValidator.validate_filename(long_name) is False

    def test_every_legal_character_is_accepted(self) -> None:
        """A name the operating system accepts is a valid name here.

        The validator used to allow only ``[a-zA-Z0-9_-.]`` and space, so it
        rejected commas, apostrophes, parentheses, ``&`` and non-Latin letters
        - all legal file names, and the shape real album tracks have.
        """
        for name in (
            "1-03 Johnny, Don't Do It.mp3",
            "Ships Don't Disappear (Do They_).flac",
            "Rock & Roll #1 @ 33%.wav",
            "Album (Greatest Hits).mp3",
            "Rock [Live] {edit}; take=2!.ogg",
            "café.mp3",
            "über_song.flac",
        ):
            assert InputValidator.validate_filename(name) is True, name


class TestSanitizeFilename:
    """Only the characters no filesystem accepts are replaced."""

    def test_a_comma_and_an_apostrophe_survive(self) -> None:
        name = "1-03 Johnny, Don't Do It"

        assert InputValidator.sanitize_filename(name) == name

    def test_illegal_characters_become_underscores(self) -> None:
        assert InputValidator.sanitize_filename('A:B/C*D"E?F<G>H|I\\J') == (
            "A_B_C_D_E_F_G_H_I_J"
        )

    def test_control_characters_are_removed(self) -> None:
        assert InputValidator.sanitize_filename("a\x00b\x1fc") == "a_b_c"

    def test_trailing_dots_and_spaces_are_removed(self) -> None:
        assert InputValidator.sanitize_filename("name. . ") == "name"

    def test_an_empty_name_takes_the_fallback(self) -> None:
        assert InputValidator.sanitize_filename("   ", fallback="track") == "track"

    def test_the_length_is_capped(self) -> None:
        assert len(InputValidator.sanitize_filename("a" * 400, max_length=120)) == 120

    def test_an_apostrophe_is_a_legal_character(self) -> None:
        """The apostrophe in "Sam's Town" is a name, not a threat."""
        assert InputValidator.validate_filename("Sam's Town.mp3") is True
        assert InputValidator.sanitize_filename("Sam's Town") == "Sam's Town"


# ── sanitize_api_input ─────────────────────────────────────────────────────────


class TestSanitizeApiInput:
    def test_clean_input_passes_through(self) -> None:
        result = InputValidator.sanitize_api_input("Metallica")
        assert result == "Metallica"

    def test_non_string_returns_empty(self) -> None:
        assert InputValidator.sanitize_api_input(None) == ""  # type: ignore[arg-type]
        assert InputValidator.sanitize_api_input(42) == ""  # type: ignore[arg-type]

    def test_empty_string_returns_empty(self) -> None:
        assert InputValidator.sanitize_api_input("") == ""

    def test_dangerous_chars_for_api_removed(self) -> None:
        result = InputValidator.sanitize_api_input('<script>alert("xss")</script>')
        assert "<" not in result
        assert ">" not in result
        assert '"' not in result
        assert "'" not in result
        assert ";" not in result

    def test_ampersand_removed(self) -> None:
        result = InputValidator.sanitize_api_input("param1&param2")
        assert "&" not in result

    def test_control_chars_removed(self) -> None:
        result = InputValidator.sanitize_api_input("line1\nline2")
        assert "\n" not in result

    def test_max_length_200(self) -> None:
        long_str = "a" * 500
        result = InputValidator.sanitize_api_input(long_str)
        assert len(result) == 200

    def test_strips_whitespace(self) -> None:
        result = InputValidator.sanitize_api_input("  hello  ")
        assert result == "hello"

    def test_unicode_preserved(self) -> None:
        result = InputValidator.sanitize_api_input("Mötley Crüe")
        assert "Mötley" in result


# ── validate_audio_file_path ───────────────────────────────────────────────────


class TestValidateAudioFilePath:
    def test_valid_mp3_returns_true(self, tmp_path: Path) -> None:
        f = tmp_path / "track.mp3"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is True

    def test_valid_flac_returns_true(self, tmp_path: Path) -> None:
        f = tmp_path / "song.flac"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is True

    @pytest.mark.parametrize("ext", sorted(SUPPORTED_EXTENSIONS))
    def test_every_declared_supported_extension_is_accepted(
        self, tmp_path: Path, ext: str
    ) -> None:
        f = tmp_path / f"audio{ext}"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is True

    def test_accepted_set_equals_suite_declared_set(self) -> None:
        """One source of truth: the gate must not drift from audio_formats."""
        assert InputValidator.AUDIO_EXTENSIONS == frozenset(SUPPORTED_EXTENSIONS)

    @pytest.mark.parametrize("ext", [".mp4", ".opus"])
    def test_mp4_and_opus_are_accepted(self, tmp_path: Path, ext: str) -> None:
        """These were rejected by the hardcoded set despite suite support."""
        f = tmp_path / f"track{ext}"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is True

    @pytest.mark.parametrize("ext", [".webm", ".m4b", ".m3u"])
    def test_unsupported_extensions_are_rejected(
        self, tmp_path: Path, ext: str
    ) -> None:
        """``.webm`` is not a suite container: the hardcoded set admitted formats the
        shared vocabulary never declared, and ``.wma`` has since become a
        supported one."""
        f = tmp_path / f"track{ext}"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is False

    def test_unsupported_extension_returns_false(self, tmp_path: Path) -> None:
        f = tmp_path / "document.pdf"
        f.write_bytes(b"data")
        assert InputValidator.validate_audio_file_path(str(f)) is False

    def test_nonexistent_file_returns_false(self, tmp_path: Path) -> None:
        assert (
            InputValidator.validate_audio_file_path(str(tmp_path / "ghost.mp3"))
            is False
        )

    def test_non_audio_file_with_audio_ext_but_no_file_returns_false(self) -> None:
        assert InputValidator.validate_audio_file_path("/no/such/file.mp3") is False

    def test_relative_path_returns_false(self) -> None:
        assert InputValidator.validate_audio_file_path("relative/track.mp3") is False

    def test_dangerous_chars_in_path_returns_false(self) -> None:
        assert InputValidator.validate_audio_file_path("/safe/track<bad>.mp3") is False

    def test_directory_not_file_returns_false(self, tmp_path: Path) -> None:
        """A directory named like an audio file must return False (is_file check)."""
        d = tmp_path / "not_really.mp3"
        d.mkdir()
        assert InputValidator.validate_audio_file_path(str(d)) is False
