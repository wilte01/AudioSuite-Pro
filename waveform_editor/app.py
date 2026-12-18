"""app.py — Waveform Editor entry point.

The tool has no Tk window in this release.  The launcher and the Master Driver
batch run the same edit script headlessly: argv is parsed with the shared
launcher grammar and the batch runs through the file processor, so a driver
step works while the standalone window is still to come.

Changed in 3.6.0: new module — headless launch path for the Waveform Editor
(PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import sys

from audio_suite_shared.cli_base import _echo
from audio_suite_shared.cli_dataclasses import CLIValidationError
from audio_suite_shared.waveform_edits import EditError
from waveform_editor.core.file_processor import BatchOptions, run_edit_batch
from waveform_editor.utils import cli_args


def main() -> None:
    """Parse the launcher argv and run the batch headlessly.

    Raises:
        SystemExit: With status 2 on invalid arguments or a missing path, and
            status 1 when a file fails.
    """
    try:
        args = cli_args.parse(sys.argv)
    except CLIValidationError as exc:
        _echo(f"Waveform Editor: {exc}", err=True)
        sys.exit(2)
    if not args.folder_path:
        _echo(
            "Waveform Editor has no window in this release. "
            "Run: audiosuite waveform PATH --edit SPEC",
            err=True,
        )
        sys.exit(2)

    options = BatchOptions(
        edits=args.edits,
        output_dir=args.output_dir,
        format=args.format,
        in_place=args.in_place,
    )
    dry_run = not args.live_mode
    try:
        result = run_edit_batch(args.folder_path, options, dry_run=dry_run)
    except OSError as exc:
        _echo(f"Waveform Editor: {exc}", err=True)
        sys.exit(1)
    except (EditError, ValueError) as exc:
        _echo(f"Waveform Editor: {exc}", err=True)
        sys.exit(2)
    if result.total == 0:
        _echo(f"No supported audio files found in {args.folder_path}", err=True)
        sys.exit(1)
    for outcome in result.files:
        if outcome.status == "failed":
            _echo(f"  [ERROR] {outcome.source}: {outcome.error}", err=True)
        elif outcome.status == "planned":
            _echo(f"  [DRY] would write {outcome.output}")
        else:
            _echo(f"  [OK] {outcome.output}")
    if result.errors:
        sys.exit(1)
