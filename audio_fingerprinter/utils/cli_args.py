"""
cli_args.py — CLI argument parser for Audio Fingerprinter.

Positional + named-flag layout heeded by the Master Driver:
    argv[1]               - input folder path
    --lookup/--no-lookup  - enable AcoustID lookup
    --write-tags          - write matched tags after lookup
    --write-mbids         - also write MusicBrainz identifiers on a match
    --mbid-region CC      - preferred release country when writing MBIDs
    --musicbrainz         - enrich matches from the MusicBrainz database
    --write-isrc          - also write the retrieved ISRCs (needs both above)
    --submit-isrc         - submit the files' own ISRCs to MusicBrainz
    --album-mode          - cluster each folder's matches by release
    --mb-auth / --mb-user - submission auth method (and username for digest)
    --threshold VALUE     - minimum AcoustID match score (0.0-1.0)
    --max-length VALUE    - fpcalc analysis window in seconds
    --fpcalc PATH         - explicit fpcalc binary path
    --api-key KEY         - one-off API key for this run
    --dry / --live        - run mode
    --start               - auto-start processing
    --end/--no-end        - auto-end
    display-only flags: --clear-logs|--no-clear-logs,
                        --parallel-run|--no-parallel-run

Changed in 1.2.0: parses ``--musicbrainz`` / ``--write-isrc`` into
``FingerprintArgs`` and ``FingerprintParams``, and ``--submit-isrc`` /
``--mb-auth`` / ``--mb-user`` for ISRC submission (Sprint 2 Items 2.1, 2.3).

The submission token itself is not accepted here: it resolves from
``MUSICBRAINZ_TOKEN`` or the encrypted store, never from argv.

Changed in 3.2.0: parses ``--recursive`` / ``--no-recursive`` into
``FingerprintArgs.recursive``, the Master Driver's *Include subfolders* choice
(REC-2).

Changed in 4.1.0: parses ``--album-mode`` / ``--no-album-mode`` into
``FingerprintArgs.album_mode`` and on to ``FingerprintParams`` (W2-6).
"""

import os
import sys
from dataclasses import dataclass
from typing import cast

from audio_suite_shared.cli_dataclasses import BaseCLIArgs
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    print_tool_usage_error,
)
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

from ..core.models import FingerprintParams
from ..core.musicbrainz_client import MBAAuthMethod

# Byte-exact per-tool handshake subset: the pre-change ladder handled --start
# but had no --no-start branch (that token skipped the loop), mirrored here so
# "--start --no-start" in one argv keeps raising auto_start as before.
ACCEPTED_HANDSHAKE = frozenset(
    {
        "--live",
        "--dry",
        "--start",
        "--end",
        "--no-end",
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
    }
)


@dataclass
class FingerprintArgs(BaseCLIArgs):
    """CLI arguments for Audio Fingerprinter."""

    lookup_enabled: bool = True
    recursive: bool = DEFAULT_RECURSIVE_SCAN
    write_tags: bool = False
    threshold: float = 0.5
    max_length: int = 120
    fpcalc_path: str = ""
    api_key: str = ""
    write_mbids: bool = False
    mbid_region: str = ""
    musicbrainz: bool = False
    write_isrc: bool = False
    submit_isrc: bool = False
    album_mode: bool = False
    mb_auth: MBAAuthMethod = "oauth"
    mb_user: str = ""
    clear_logs: bool = False  # Display only — driver-owned orchestration flag
    parallel_run: bool = False  # Display only — driver-owned orchestration flag

    def to_params(self) -> FingerprintParams:
        """Build immutable runtime params from these parsed args.

        Returns:
            A ``FingerprintParams`` instance mirroring this args object.
        """
        return FingerprintParams(
            lookup_enabled=self.lookup_enabled,
            write_tags=self.write_tags,
            is_dry_run=not self.live_mode,
            threshold=self.threshold,
            max_length=self.max_length,
            fpcalc_path=self.fpcalc_path,
            write_mbids=self.write_mbids,
            mbid_region=self.mbid_region,
            musicbrainz=self.musicbrainz,
            write_isrc=self.write_isrc,
            submit_isrc=self.submit_isrc,
            album_mode=self.album_mode,
        )


def validate_args(args: FingerprintArgs) -> list[str]:
    """Validate CLI arguments and return a list of errors."""
    errors: list[str] = []
    if args.folder_path:
        if not os.path.exists(args.folder_path):
            errors.append(f"Folder path does not exist: {args.folder_path}")
        elif not os.path.isdir(args.folder_path):
            errors.append(f"Path is not a directory: {args.folder_path}")
    if args.threshold < 0.0 or args.threshold > 1.0:
        errors.append("Threshold must be between 0.0 and 1.0.")
    if args.max_length < 1 or args.max_length > 600:
        errors.append("Max length must be between 1 and 600 seconds.")
    if args.fpcalc_path and not os.path.isfile(args.fpcalc_path):
        errors.append(f"fpcalc binary does not exist: {args.fpcalc_path}")
    return errors


def parse(argv: list[str] | None = None) -> FingerprintArgs:
    """Parse an argument vector into a ``FingerprintArgs``.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        Parsed arguments.

    Raises:
        SystemExit: With code 1 when validation fails, after printing each
            error to stderr prefixed with the tool name.
    """
    if argv is None:
        argv = sys.argv
    args = FingerprintArgs()
    if len(argv) < 2:
        return args
    args.folder_path = argv[1]
    i = 2
    while i < len(argv):
        arg = argv[i]
        if arg == "--recursive":
            args.recursive = True
            i += 1
        elif arg == "--no-recursive":
            args.recursive = False
            i += 1
        elif arg == "--lookup":
            args.lookup_enabled = True
            i += 1
        elif arg == "--no-lookup":
            args.lookup_enabled = False
            i += 1
        elif arg == "--write-tags":
            args.write_tags = True
            i += 1
        elif arg == "--write-mbids":
            args.write_mbids = True
            i += 1
        elif arg == "--no-write-mbids":
            args.write_mbids = False
            i += 1
        elif arg == "--musicbrainz":
            args.musicbrainz = True
            i += 1
        elif arg == "--no-musicbrainz":
            args.musicbrainz = False
            i += 1
        elif arg == "--write-isrc":
            args.write_isrc = True
            i += 1
        elif arg == "--no-write-isrc":
            args.write_isrc = False
            i += 1
        elif arg == "--submit-isrc":
            args.submit_isrc = True
            i += 1
        elif arg == "--no-submit-isrc":
            args.submit_isrc = False
            i += 1
        elif arg == "--album-mode":
            args.album_mode = True
            i += 1
        elif arg == "--no-album-mode":
            args.album_mode = False
            i += 1
        elif arg == "--mb-auth" and i + 1 < len(argv):
            auth_method = argv[i + 1].strip().lower()
            if auth_method in ("oauth", "app-token"):
                args.mb_auth = cast(MBAAuthMethod, auth_method)
            i += 2
        elif arg == "--mb-user" and i + 1 < len(argv):
            args.mb_user = argv[i + 1]
            i += 2
        elif arg == "--mbid-region" and i + 1 < len(argv):
            args.mbid_region = argv[i + 1].strip().upper()
            i += 2
        elif arg == "--threshold" and i + 1 < len(argv):
            try:
                value = float(argv[i + 1])
                if 0.0 <= value <= 1.0:
                    args.threshold = value
            except ValueError:
                pass
            i += 2
        elif arg == "--max-length" and i + 1 < len(argv):
            try:
                value = int(argv[i + 1])
                if 1 <= value <= 600:
                    args.max_length = value
            except ValueError:
                pass
            i += 2
        elif arg == "--fpcalc" and i + 1 < len(argv):
            args.fpcalc_path = argv[i + 1]
            i += 2
        elif arg == "--api-key" and i + 1 < len(argv):
            args.api_key = argv[i + 1]
            i += 2
        elif consume_handshake_token(arg, args, accepted=ACCEPTED_HANDSHAKE) is True:
            i += 1
        else:
            i += 1

    errors = validate_args(args)
    if errors:
        for error in errors:
            print_tool_usage_error("Audio Fingerprinter", error)
        raise SystemExit(1)
    return args
