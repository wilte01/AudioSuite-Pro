"""CLI command for Metadata Scrubber.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.1.0: the preserved custom-tag set is the one the window's
checklist saved under ``metadata_scrubber_kept_tags``.  The command built its
preserve list from the three boolean flags alone, so every TXXX/Vorbis custom
tag the GUI would have kept was cleared by ``audiosuite scrub``.

Changed in 3.2.0: the command offers the shared ``--recursive/--no-recursive``
pair, so one run can scrub a whole tree (REC-4).

Changed in 3.8.0: adds ``--keep-tags`` (comma-separated custom tags; an empty
value keeps none), which overrides the saved ``metadata_scrubber_kept_tags``
preference for that run only.  Omitting the flag still uses the saved set.

Changed in 4.1.0: the preservation option defaults come from the shared
parameter definitions (W3-1).
"""

from __future__ import annotations

import json as _json_mod

import click

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _opt_recursive,
    _run_tool,
    cli,
    finish_run,
    folder_run_lock,
)

from .core import parameters


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@_opt_recursive
@click.option(
    "--preserve-lyrics/--no-preserve-lyrics",
    default=bool(parameters.PRESERVE_LYRICS.default),
)
@click.option(
    "--preserve-album-artist/--no-preserve-album-artist",
    default=bool(parameters.PRESERVE_ALBUM_ARTIST.default),
)
@click.option(
    "--preserve-embedded-art/--no-preserve-embedded-art",
    default=bool(parameters.PRESERVE_EMBEDDED_ART.default),
)
@click.option(
    "--keep-tags",
    default=None,
    help=(
        "Comma-separated custom tags to keep; an empty value keeps none. "
        "Overrides the saved checklist for this run only."
    ),
)
@folder_run_lock
def scrub(
    directory: str,
    dry_run: bool,
    json: bool,
    recursive: bool,
    preserve_lyrics: bool,
    preserve_album_artist: bool,
    preserve_embedded_art: bool,
    keep_tags: str | None,
) -> None:
    # Changed in 3.4.0: the help names every supported audio and video format.
    """Scrub metadata from the supported audio and video files."""
    from metadata_scrubber.core.scrubber import run_scrubbing
    from metadata_scrubber.utils import tag_prefs

    # A custom tag the window's checklist kept is a saved preference; the
    # explicit --keep-tags flag overrides it for this run.  Omitting the flag
    # uses the saved set, the same set a GUI run would have preserved.
    if keep_tags is not None:
        kept_tags = {tag.strip() for tag in keep_tags.split(",") if tag.strip()}
    else:
        kept_tags = tag_prefs.load_kept_tags()
    preserve_list: list[str] = sorted(kept_tags)
    if preserve_lyrics:
        preserve_list.append("USLT")
    if preserve_album_artist:
        preserve_list.append("TPE2")
    if preserve_embedded_art:
        preserve_list.append("APIC")

    with active_batch("metadata_scrubber", "tag_edit"):
        result = _run_tool(
            "Metadata Scrubber",
            run_scrubbing,
            dir_path=directory,
            is_dry_run=dry_run,
            preserve_list=preserve_list,
            preserve_lyrics=preserve_lyrics,
            preserve_album_artist=preserve_album_artist,
            preserve_embedded_art=preserve_embedded_art,
            recursive=recursive,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("scrub", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.skipped} skipped, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)
