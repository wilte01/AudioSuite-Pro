r"""
input_validator.py — Secure input validation and sanitisation utilities.

Changed in 1.0.1: added tilde (~) to SAFE_PATH_PATTERN to allow Windows
short username paths (e.g., C:\Users\RUNNER~1\AppData\Local\Temp).
Changed in 1.0.1: changed docstring to raw string (r"") to avoid unicode
escape error with backslashes in Windows path example.

Provides validation for file paths, user inputs, and other potentially
dangerous data to prevent injection attacks and security vulnerabilities.

Changed in 2.5.0: the illegal-filename set is declared once here
(``ILLEGAL_FILENAME_PATTERN``), ``sanitize_filename`` renders a name through
it, and ``validate_filename`` rejects on that set instead of an ASCII
allowlist that called legal names unsafe. The Track Splitter, the CUE splitter
and the Audio Joiner all use these methods (``tests/test_filename_safety.py``).

Changed in 3.5.1: ``validate_file_path`` now screens every path component with
the declared ``ILLEGAL_FILENAME_PATTERN`` instead of the ASCII
``SAFE_PATH_PATTERN`` allowlist, so legal folder names with brackets,
parentheses, apostrophes, commas, ampersands or accented letters are accepted
while illegal characters, control characters, traversal and reserved device
names stay refused.
"""

import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Optional

from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS

logger = logging.getLogger(f"audio_suite.{__name__}")


class InputValidator:
    """Validates and sanitises user inputs for security."""

    # The audio extensions this validator accepts. Derived from the suite's
    # single declared source of truth (audio_suite_shared.audio_formats) so a
    # newly supported format cannot drift out of the security gate.
    AUDIO_EXTENSIONS = frozenset(SUPPORTED_EXTENSIONS)

    # Dangerous patterns to block.
    DANGEROUS_PATTERNS = [
        r"\\\.\.\\|/\.\./|^\\\.\.| /\.\.|\\\.\.$|/\.\.$",  # directory traversal
        r'[<>"|?*]',  # invalid filename chars
        r"COM[1-9]|LPT[1-9]",  # reserved device names (anywhere in path)
    ]

    # Reserved Windows device names — checked per path component.
    _RESERVED_NAMES = frozenset(
        {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }
    )

    # The characters no Windows filename may contain, and the control range
    # that is illegal on every platform.  This is the suite's one declared set:
    # everything the operating system accepts is accepted here, including the
    # comma and apostrophe real titles carry (``1-03 Johnny, Don't Do It.mp3``),
    # parentheses, ``&``, ``#``, ``@`` and non-Latin script.  An allowlist of
    # "safe" characters is how a legal name became an invalid one.
    ILLEGAL_FILENAME_CHARS = '<>:"/\\|?*'
    ILLEGAL_FILENAME_PATTERN = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')

    # Maximum allowed path length, platform-dependent.
    # Windows MAX_PATH is 260; Linux/macOS PATH_MAX is 4096.
    MAX_PATH_LENGTH = 260 if os.name == "nt" else 4096
    MAX_INPUT_LENGTH = 100

    @classmethod
    def validate_file_path(cls, file_path: str) -> bool:
        """
        Validate a file path for security vulnerabilities.

        Changed in 3.4.0: this stays the shared core of the UI path checks.
        ``validate_directory_path`` calls it, and the Master Driver and the
        Refinery tab call ``validate_directory_path`` when a folder is picked;
        removing it would leave those checks and ``validate_audio_file_path``
        with no path screen.

        Changed in 3.5.1: every path component is checked against the shared
        ``ILLEGAL_FILENAME_PATTERN`` instead of the old ASCII allowlist, so
        legal names with brackets, parentheses, apostrophes, commas, ampersands
        or accented letters pass while illegal, control and reserved names stay
        refused.

        Args:
            file_path: File path to validate.

        Returns:
            True if the path is safe, False otherwise.
        """
        if not file_path or not isinstance(file_path, str):
            return False

        # Reject dangerous patterns.
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, file_path, re.IGNORECASE):
                return False

        try:
            path = Path(file_path)
            if not path.is_absolute():
                return False

            if len(str(path)) > cls.MAX_PATH_LENGTH:
                return False

            # Reject characters no filesystem accepts in any path component.
            # The anchor is skipped because its colon belongs to the drive
            # letter; separators never appear inside a component.  This is the
            # suite's single declared illegal-filename set, not a second copy.
            anchor = path.anchor
            if any(
                cls.ILLEGAL_FILENAME_PATTERN.search(part)
                for part in path.parts
                if part != anchor
            ):
                return False

            # Reject reserved Windows device names in any path component.
            for part in path.parts:
                if part.upper().rstrip(".") in cls._RESERVED_NAMES:
                    return False

            # Additional Windows-specific reserved-name checks.
            if os.name == "nt":
                for part in path.parts:
                    for pattern in cls.DANGEROUS_PATTERNS:
                        if re.fullmatch(pattern, part, re.IGNORECASE):
                            return False

        except (OSError, ValueError):
            return False

        return True

    @classmethod
    def sanitize_input(cls, input_str: str, max_length: Optional[int] = None) -> str:
        """
        Sanitise user input by removing dangerous characters.

        Args:
            input_str:  Input string to sanitise.
            max_length: Maximum allowed length (defaults to MAX_INPUT_LENGTH).

        Returns:
            Sanitised string.
        """
        if not input_str or not isinstance(input_str, str):
            return ""

        if max_length is None:
            max_length = cls.MAX_INPUT_LENGTH

        # Remove dangerous characters (keep single quotes — valid in filenames).
        sanitised = re.sub(r'[<>"&]', "", input_str)
        # Remove control characters.
        sanitised = re.sub(r"[\x00-\x1f\x7f]", "", sanitised)
        # Enforce maximum length, then strip whitespace.
        return sanitised[:max_length].strip()

    @classmethod
    def sanitize_filename(
        cls, name: str, *, fallback: str = "track", max_length: int = 120
    ) -> str:
        """Turn *name* into a filename the filesystem will hold.

        Only characters the operating system forbids are replaced; a comma, an
        apostrophe, parentheses, ``&`` or a non-Latin letter is left exactly as
        it is.  Whitespace runs collapse, trailing dots and spaces are removed
        (Windows silently drops them, which renames the file), and the result is
        capped at *max_length*.

        Args:
            name: The rendered name, possibly carrying tag text.
            fallback: The name returned when nothing usable is left.
            max_length: The longest stem this method will return.

        Returns:
            A filename stem that is legal on every supported platform.
        """
        if not name or not isinstance(name, str):
            return fallback
        cleaned = cls.ILLEGAL_FILENAME_PATTERN.sub("_", name)
        cleaned = " ".join(cleaned.split())
        cleaned = cleaned.strip(" .")[:max_length].strip(" .")
        return cleaned or fallback

    @classmethod
    def validate_tag_value(cls, value: str, max_length: int = 4096) -> bool:
        """
        Validate a freeform audio tag value.

        Allows every Unicode code point except the C0 control range (other
        than tab, newline and carriage return) and DEL, plus values up to
        *max_length* code points. C1 control code points (U+0080–U+009F) are
        permitted, since tag metadata routinely carries non-Latin scripts.

        Rejects disallowed characters and over-length values without
        altering the caller's string.

        Args:
            value: Tag value to validate.
            max_length: Maximum number of Unicode code points.

        Returns:
            True if the value is safe to store in an audio tag.
        """
        if not isinstance(value, str) or len(value) > max_length:
            return False
        return not any(
            (ord(char) < 32 and char not in "\t\n\r") or ord(char) == 127
            for char in value
        )

    @classmethod
    def validate_directory_path(cls, dir_path: str) -> bool:
        """
        Validate a directory path for security vulnerabilities.

        In addition to the checks in validate_file_path, this method detects
        a path that traverses a symlink (or Windows junction) and whose real
        target lies outside the user's home directory and the system temp
        directory.  Such paths are permitted with a logged warning rather than
        hard-blocked, because legitimate audio libraries on secondary drives
        (e.g. D:\\Music) would otherwise be rejected.

        A symlink is detected by comparing the *filesystem-resolved* path
        against the *lexically normalised* absolute path.  ``resolve()``
        follows links and normalises the on-disk casing; ``abspath`` +
        ``normpath`` only collapses ``.``/``..`` textually.  A difference
        between the two therefore means at least one component was a link.
        Both sides go through ``os.path.normcase`` so a plain directory whose
        declared casing differs from the on-disk casing is not misreported as
        a symlink on Windows.

        Args:
            dir_path: Directory path to validate.

        Returns:
            True if the path is considered safe, False otherwise.
        """
        if not cls.validate_file_path(dir_path):
            return False

        try:
            declared = Path(dir_path)
            resolved = declared.resolve()

            # If the resolved path does not exist yet that is fine —
            # the caller may be about to create it.
            if not resolved.exists():
                return True

            # Detect symlinks that redirect outside expected locations.
            if cls._traverses_symlink(declared, resolved):
                # The path involved at least one symlink.
                safe_roots = (
                    Path.home(),
                    Path(tempfile.gettempdir()),
                )
                in_safe_root = any(
                    resolved == r or resolved.is_relative_to(r) for r in safe_roots
                )
                if not in_safe_root:
                    logger.warning(
                        "Directory symlink resolves outside safe roots: %s -> %s",
                        dir_path,
                        resolved,
                    )
                    # Warn but allow — secondary drives are legitimate.

        except (OSError, ValueError):
            return False

        return True

    @staticmethod
    def _traverses_symlink(declared: Path, resolved: Path) -> bool:
        """
        Report whether *declared* reaches *resolved* via a symlink.

        Args:
            declared: The path exactly as the caller supplied it.
            resolved: The same path after ``Path.resolve()``.

        Returns:
            True if resolving the path changed it, which can only happen when
            a symlink or junction was traversed. The comparison is
            case-insensitive on platforms where casing is not significant, so
            a real directory declared with different casing is not flagged.
        """
        lexical = Path(os.path.normpath(os.path.abspath(declared)))
        return os.path.normcase(str(lexical)) != os.path.normcase(str(resolved))

    @classmethod
    def validate_filename(cls, filename: str) -> bool:
        """
        Validate an individual filename (not a full path).

        Args:
            filename: Filename to validate.

        Returns:
            True if the filename is safe, False otherwise.
        """
        if not filename or not isinstance(filename, str):
            return False

        # Reject only what the filesystem refuses.  Every other character is
        # legal, so an allowlist here rejects names Windows, macOS and Linux
        # all accept: "1-03 Johnny, Don't Do It.mp3" is a real file.
        if cls.ILLEGAL_FILENAME_PATTERN.search(filename):
            return False

        if len(filename) > 255:
            return False

        name_without_ext = os.path.splitext(filename)[0]
        if not name_without_ext.strip(" ."):
            return False

        # Check reserved Windows device names
        if name_without_ext.upper().rstrip(".") in cls._RESERVED_NAMES:
            return False

        return True

    @classmethod
    def sanitize_api_input(cls, input_str: str) -> str:
        """
        Sanitise input specifically for API calls.

        Args:
            input_str: Raw API input string.

        Returns:
            Sanitised string safe for inclusion in an API request.
        """
        if not input_str or not isinstance(input_str, str):
            return ""

        sanitised = re.sub(r'[<>"\'&;]', "", input_str)
        sanitised = re.sub(r"[\x00-\x1f\x7f]", "", sanitised)
        return sanitised[:200].strip()

    @classmethod
    def validate_audio_file_path(cls, file_path: str) -> bool:
        """
        Validate an audio file path specifically.

        Checks that the path passes general security validation, carries an
        extension from ``InputValidator.AUDIO_EXTENSIONS`` (derived from the
        suite's declared ``SUPPORTED_EXTENSIONS``), and refers to an existing
        regular file.

        Args:
            file_path: Audio file path to validate.

        Returns:
            True if the path is safe and points to an audio file.
        """
        if not cls.validate_file_path(file_path):
            return False

        try:
            path = Path(file_path)
            if path.suffix.lower() not in cls.AUDIO_EXTENSIONS:
                return False

            return path.exists() and path.is_file()

        except (OSError, ValueError):
            return False
