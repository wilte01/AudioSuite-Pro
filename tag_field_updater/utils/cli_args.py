"""cli_args.py — Launcher argument parsing for the Tag Field Updater.

The Master Driver's argv layout is the one every folder tool reads, so this
parser is the shared positional reader rather than its own token scan:

    argv[0]  - program name
    argv[1]  - music directory (scanned recursively)
    argv[2]  - '--live' | '--dry'
    argv[3]  - '--start' | '--no-start'
    argv[4]  - '--end'   | '--no-end'
    argv[5+] - display-only flags: --clear-logs/--no-clear-logs,
               --parallel-run/--no-parallel-run

The indices match the argument list the Master Driver's builder emits for this
enrich tool (``[path, mode, start, end]``), the same prefix
``album_genre_tagger`` reads.

BaseCLIArgs provides: folder_path, live_mode, auto_start, auto_end.

Changed in 1.0.1: adds the driver argv parser.
Changed in 2.2.1: reads the fixed positional slots through
``read_positional_handshake`` (U4).  The old parser scanned every token, so it
accepted a layout the driver does not produce and would have read a shifted
argv as "no mode passed" instead of failing the way its peers do.

Changed in 2.4.1: ``looks_like_driver_argv`` delegates to the one
shared implementation, which requires a mode flag plus an
orchestration token (WP-4, C-M8).

Changed in 3.4.0: reads the Tag from Filenames block the Master Driver card
now sends — ``--pattern`` and ``--overwrite``/``--only-fill-blanks`` — after
the fixed positional slots, so a batch tags the same fields a hand run does.

Changed in 3.4.0: ``--pattern`` repeats, one pattern per token, and
``--action-group`` names a saved group.  The window tries the patterns in the
order it receives them, which is the order the box lists them.

Changed in 3.8.0: reads ``--template NAME``, the saved rule template the
Master Driver card passes (plan WP-8).

Changed in 4.1.0: records which flags the launcher actually gave
(``patterns_given``, ``action_group_given``, ``only_fill_blanks_given`` and
``rule_template_given``), so the window can apply only those values for the
run and keep every saved preference the argv omitted (W4-3).
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import BaseCLIArgs, validate_folder_path
from audio_suite_shared.cli_helpers import (
    consume_handshake_token,
    print_tool_usage_error,
    read_positional_handshake,
)
from audio_suite_shared.cli_helpers import looks_like_driver_argv as _shared_looks_like
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)

from ..core import parameters

logger = logging.getLogger(__name__)

#: The display-only pair the driver appends after the positional block.  The
#: mode / start / end flags live in fixed slots, so they are not tokens this
#: loop may see.
ACCEPTED_HANDSHAKE = frozenset(
    {
        "--clear-logs",
        "--no-clear-logs",
        "--parallel-run",
        "--no-parallel-run",
    }
)


@dataclass
class TagFieldUpdaterArgs(BaseCLIArgs):
    """Parsed Tag Field Updater launcher arguments."""

    #: Filename patterns from repeated ``--pattern``, in order; empty keeps the
    #: slash rule.
    patterns: tuple[str, ...] = ()
    #: A saved action group named by ``--action-group``; empty for none.
    action_group: str = parameters.DEFAULT_ACTION_GROUP
    #: ``--only-fill-blanks`` (the default) or ``--overwrite``.
    only_fill_blanks: bool = parameters.DEFAULT_ONLY_FILL_BLANKS
    #: A saved rule template named by ``--template``; empty for none.
    rule_template: str = parameters.DEFAULT_RULE_TEMPLATE
    #: Whether the launcher gave each run-only option.
    patterns_given: bool = False
    action_group_given: bool = False
    only_fill_blanks_given: bool = False
    rule_template_given: bool = False
    clear_logs: bool = False
    parallel_run: bool = False


def looks_like_driver_argv(argv: list[str] | None = None) -> bool:
    """Return whether *argv* carries the Master Driver's handshake layout.

    ``parse`` validates the folder it is handed and exits 1 when it is not a
    directory.  That is right for a handshake and wrong for any other argv the
    process may see — an interpreter's own switches under a test runner, for
    one — so the window applies the handshake only when the mode slot holds
    the flag the driver always passes.

    Args:
        argv: Full argument vector; defaults to ``sys.argv``.

    Returns:
        True when the argv has a driver-shaped mode slot.
    """
    if argv is None:
        argv = sys.argv
    return _shared_looks_like(argv)


def parse(argv: list[str] | None = None) -> TagFieldUpdaterArgs:
    """Parse launcher arguments passed by the Master Driver or a user.

    Args:
        argv: Argument vector; defaults to ``sys.argv``.

    Returns:
        A :class:`TagFieldUpdaterArgs` instance.

    Raises:
        SystemExit: With code 1 when the folder path does not exist.
    """
    if argv is None:
        argv = sys.argv

    args = TagFieldUpdaterArgs()
    if len(argv) < 2:
        return args

    args.folder_path = argv[1]

    read_positional_handshake(argv, args, mode_idx=2, start_idx=3, end_idx=4)

    # Display-only flags from position 5 onwards — the first index after every
    # positional slot, so the already-read ``--end`` is not re-visited.  The
    # loop stays tolerant of unknown tokens: a flag added by a newer driver
    # must not kill the window.
    patterns: list[str] = []
    i = 5
    while i < len(argv):
        token = argv[i]
        if token == "--pattern" and i + 1 < len(argv):
            patterns.append(argv[i + 1])
            args.patterns_given = True
            i += 2
            continue
        if token == "--action-group" and i + 1 < len(argv):
            args.action_group = argv[i + 1]
            args.action_group_given = True
            i += 2
            continue
        if token == "--template" and i + 1 < len(argv):
            args.rule_template = argv[i + 1]
            args.rule_template_given = True
            i += 2
            continue
        if token == "--overwrite":
            args.only_fill_blanks = False
            args.only_fill_blanks_given = True
        elif token == "--only-fill-blanks":
            args.only_fill_blanks = True
            args.only_fill_blanks_given = True
        else:
            consume_handshake_token(token, args, accepted=ACCEPTED_HANDSHAKE)
        i += 1
    args.patterns = tuple(patterns)

    errors = validate_folder_path(args.folder_path)
    if errors:
        for error in errors:
            print_tool_usage_error("Tag Field Updater", error)
        raise SystemExit(1)

    logger.debug("cli_args parsed: %s", args)
    return args
