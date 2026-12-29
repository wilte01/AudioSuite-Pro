"""CLI command for ReplayGain Analyzer.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).

Changed in 1.4.1: a fatal run now exits 1 instead of 0 (``finish_run``), while a
run whose only failures were per-file keeps its exit status (PLAN D92).

Changed in 2.9.0: --target-lufs uses the shared Click callback (A2).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: one run per folder, through the shared ``folder_run_lock``
from ``cli_base``.  A launcher that starts the command once per selected track
leaves one run tagging the album and refuses the rest before they read a file,
and a different tool over the same folder is refused too.

Changed in 3.2.0: text mode prints each folder's album gain and peak, then one
line per file, in filename order, with its loudness, the track gain and peak it
received and its status.  The run printed only ``[n/total]`` and ``Folder
done: <path>``, so a finished album referenced no track, gain or peak.

Changed in 3.2.0: offers the shared ``--recursive/--no-recursive`` pair, off by
default, so the run scans the selected folder unless sub-folders are asked for
(REC-2).

Changed in 3.8.0: offers ``--tag-mode auto|replaygain|r128``, defaulting to
``auto`` (R128 for Opus, ReplayGain elsewhere), and passes it to the run (plan
WP-11).

Changed in 4.1.0: option defaults and tag-mode choices come from
``core.parameters``, the one definition both surfaces also build from (W3-2).
"""

from __future__ import annotations

import json as _json_mod
from typing import Any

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
from audio_suite_shared.cli_dataclasses import validate_lufs_callback

from .core import parameters


def _format_tag_result(result: Any) -> str:
    """Render one ``tag_results`` entry as the text output prints it.

    ``_write_worker`` publishes ``(file_data, status, track_gain,
    track_peak)``, where ``file_data`` is that file's measurement record.

    A failed tag write carries its message in the ``track_gain`` slot and no
    peak; printing that message as a gain would report a value the file never
    received.

    Args:
        result: One element of the folder callback's ``tag_results``.

    Returns:
        The line to print for that file.
    """
    file_data, status, track_gain, track_peak = result
    name = file_data["name"]
    if not track_peak:
        return f"[{status}] {name}: {track_gain}"
    return (
        f"[{status}] {name} | LUFS {file_data['lufs']:.2f}"
        f" | Track gain: {track_gain} | Track peak: {track_peak}"
    )


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@_opt_recursive
@click.option(
    "--target-lufs",
    default=float(parameters.TARGET_LUFS.default),
    type=float,
    callback=validate_lufs_callback,
    help=(
        f"Target LUFS (default {parameters.TARGET_LUFS.default}; one of "
        f"{', '.join(parameters.TARGET_LUFS.stored_values())})."
    ),
)
@click.option(
    "--apply-gain/--no-apply-gain",
    default=bool(parameters.APPLY_GAIN.default),
    help="Bake the track gain into MP3 files losslessly after tagging.",
)
@click.option(
    "--tag-mode",
    type=click.Choice(list(parameters.TAG_MODE.stored_values()), case_sensitive=False),
    default=str(parameters.TAG_MODE.default),
    help=(
        "Tag format: auto writes R128 for Opus and ReplayGain elsewhere; "
        "replaygain keeps old Opus ReplayGain comments; r128 is Opus-only "
        f"(default: {parameters.TAG_MODE.default})."
    ),
)
@folder_run_lock
def replaygain(
    directory: str,
    dry_run: bool,
    json: bool,
    recursive: bool,
    target_lufs: float,
    apply_gain: bool,
    tag_mode: str,
) -> None:
    """Measure and write ReplayGain tags."""
    from replaygain_analyzer.core.file_processor import run_analysis

    def on_folder_complete(**kw: Any) -> None:
        """Print one folder's album values, then one line per file.

        The album gain only exists once every file in the folder has been
        measured, and the tag write is what fixes a file's ReplayGain values,
        so this is the single place a file's line is printed - one line per
        file, carrying every value it received, rather than a measure line and
        a tag line that repeat its name.

        The files are sorted by name because the measure workers finish in
        whichever order they happen to: the folder's own measurement order is
        not the album's, so an unsorted block printed a different order on
        every run.
        """
        _echo(f"  Folder: {kw.get('folder_path', '?')}", err=True)
        album_gain = kw.get("album_gain_str", "")
        album_peak = kw.get("album_peak_str", "")
        if album_gain or album_peak:
            _echo(
                f"  Album gain: {album_gain} | Album peak: {album_peak}",
                err=True,
            )
        for result in sorted(
            kw.get("tag_results") or (), key=lambda entry: entry[0]["name"]
        ):
            _echo(f"  {_format_tag_result(result)}", err=True)

    with active_batch("replaygain_analyzer", "tag_edit"):
        result = _run_tool(
            "ReplayGain Analyzer",
            run_analysis,
            dir_path=directory,
            target_lufs=target_lufs,
            is_dry_run=dry_run,
            apply_lossless_gain=apply_gain,
            recursive=recursive,
            tag_mode=tag_mode,
            on_folder_complete=on_folder_complete,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("replaygain", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        _echo(
            f"  Summary: {result.processed} files, "
            f"{result.errors} errors in {result.duration_secs:.1f}s"
        )
    finish_run(result)
