"""
cli_args.py — CLI argument parser for Metadata Scrubber.

Master Driver handshake layout:
    argv[1]  - folder path
    argv[3]  - '--live' | '--dry'
    argv[4]  - '--start' | '--no-start'
    argv[5]  - '--end' | '--no-end'
    argv[6+] - --preserve-lyrics | --no-preserve-lyrics
               --preserve-album-artist | --no-preserve-album-artist
               --preserve-embedded-art | --no-preserve-embedded-art
               --recursive | --no-recursive             (scan scope)
               --clear-logs | --no-clear-logs           (display only)
               --parallel-run | --no-parallel-run       (display only)

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

Changed in 3.2.0: accepts the ``--recursive``/``--no-recursive`` scan pair,
defaulting to ``DEFAULT_RECURSIVE_SCAN`` (REC-4).
Changed in 4.1.0: the defaults come from the shared parameter specs and the
 parser records which switch flags the launcher passed, so a folder-only
launch keeps the saved preferences (W3-1).
"""

import os
import sys
from dataclasses import dataclass, field
from typing import Any

from audio_suite_shared.cli_dataclasses import BaseCLIArgs
from audio_suite_shared.cli_helpers import (
    apply_handshake_membership,
    consume_handshake_token,
    print_tool_usage_error,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

from ..core import parameters

#: The scan-scope pair, named as the subset this parser accepts.  The tokens
#: themselves belong to the shared handshake table, so they are never compared
#: or renamed here; the display flags keep their membership semantics.
_SCOPE_TOKENS = frozenset({"--recursive", "--no-recursive"})

#: Preservation flag token -> (value attribute, value, given attribute).
_PRESERVE_BOOL_FLAGS: dict[str, tuple[str, bool, str]] = {
    "--preserve-lyrics": ("preserve_lyrics", True, "preserve_lyrics_given"),
    "--no-preserve-lyrics": ("preserve_lyrics", False, "preserve_lyrics_given"),
    "--preserve-album-artist": (
        "preserve_album_artist",
        True,
        "preserve_album_artist_given",
    ),
    "--no-preserve-album-artist": (
        "preserve_album_artist",
        False,
        "preserve_album_artist_given",
    ),
    "--preserve-embedded-art": (
        "preserve_embedded_art",
        True,
        "preserve_embedded_art_given",
    ),
    "--no-preserve-embedded-art": (
        "preserve_embedded_art",
        False,
        "preserve_embedded_art_given",
    ),
}


@dataclass
class ScrubberArgs(BaseCLIArgs):
    """CLI arguments for Metadata Scrubber."""

    preserve_lyrics: bool = bool(parameters.PRESERVE_LYRICS.default)
    preserve_album_artist: bool = bool(parameters.PRESERVE_ALBUM_ARTIST.default)
    preserve_embedded_art: bool = bool(parameters.PRESERVE_EMBEDDED_ART.default)
    recursive: bool = bool(parameters.RECURSIVE.default)
    clear_logs: bool = False
    parallel_run: bool = False
    preserve_lyrics_given: bool = field(default=False, repr=False, compare=False)
    preserve_album_artist_given: bool = field(default=False, repr=False, compare=False)
    preserve_embedded_art_given: bool = field(default=False, repr=False, compare=False)
    recursive_given: bool = field(default=False, repr=False, compare=False)


def validate_args(args: ScrubberArgs) -> list[Any]:
    """Validate CLI arguments and return list of error strings."""
    errors = []
    if args.folder_path:
        if not os.path.exists(args.folder_path):
            errors.append(f"Folder path does not exist: {args.folder_path}")
        elif not os.path.isdir(args.folder_path):
            errors.append(f"Path is not a directory: {args.folder_path}")
    return errors


def parse(argv: list[str] | None = None) -> ScrubberArgs:
    """Parse sys.argv (or a supplied list) into a ScrubberArgs instance."""
    if argv is None:
        argv = sys.argv
    args = ScrubberArgs()
    if len(argv) < 2:
        return args
    args.folder_path = argv[1]
    apply_handshake_membership(argv, args)

    # Preservation switches: the last spelling wins, and presence records the
    # switch so the window leaves its saved value alone when argv omits it.
    for token in argv:
        flag = _PRESERVE_BOOL_FLAGS.get(token)
        if flag is not None:
            attr, value, given_attr = flag
            setattr(args, attr, value)
            setattr(args, given_attr, True)

    # Scan scope: consumed through the shared table, and the last spelling wins
    # so the pair means the same thing here as on the command line.
    for token in argv:
        consume_handshake_token(token, args, _SCOPE_TOKENS)
    args.recursive_given = any(token in _SCOPE_TOKENS for token in argv)

    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("Metadata Scrubber", error)
        raise SystemExit(1)
    return args
