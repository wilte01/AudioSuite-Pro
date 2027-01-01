"""cli.py — CUE sheet CLI commands (parse, generate, split).

Registers the nested ``cue`` command group on the shared ``cli`` group.
``cli_app.py`` imports this module to trigger registration (see the
``import X.cli`` pattern there).  This group shares its parameter definition,
saved store and dialog contract with the CUE Sheet Generator window and Master
Driver card, which is why its saved-option resolution uses the tool package.

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 1.4.1: ``cue generate`` publishes the shared payload, so the CLI
has no command left without ``--json`` (PLAN D95).

Changed in 2.6.0: ``cue generate`` builds its sheet through the shared
``cue_generator.build_folder_cue``, which the CUE Sheet Generator window also
calls.  The folder scan, the filename track-number fallback and the per-format
``FILE`` token move there, so the CLI keeps no private copy of either table, and
a duplicate track number is refused instead of producing an unreadable sheet.
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 4.1.0: W4-11 moves the module from the shared CLI layer into the
tool package and reads omitted ``--output``, ``--title`` and ``--artist``
options from the CUE Sheet Generator's shared saved store.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import click
from click.core import ParameterSource

from audio_suite_shared.cli_base import _echo, cli
from audio_suite_shared.cli_schema import build_payload
from audio_suite_shared.cue_generator import (
    build_folder_cue,
    scan_audio_files,
    write_cue,
)
from audio_suite_shared.cue_parser import CueParseError, CueSheet
from audio_suite_shared.cue_split import split_cue_file
from audio_suite_shared.exceptions import AudioSuiteError

from .core import parameters
from .utils import config as cue_config

_EXIT_ERROR = 1


@cli.group("cue")
def cue_group() -> None:
    """CUE sheet tools: parse sheets, generate a sheet from tracks, and split
    a single-file audio image using a sheet."""


def _sheet_to_json(sheet: CueSheet) -> dict[str, Any]:
    files_json: list[dict[str, Any]] = []
    for f in sheet.files:
        tracks_json: list[dict[str, Any]] = []
        for t in f.tracks:
            start = t.index01
            tracks_json.append(
                {
                    "number": t.number,
                    "mode": t.mode,
                    "title": t.title,
                    "performer": t.performer,
                    "songwriter": t.songwriter,
                    "isrc": t.isrc,
                    "pregap": t.pregap,
                    "postgap": t.postgap,
                    "start_ms": start.start_ms if start else None,
                    "indexes": [
                        {
                            "number": i.number,
                            "msf": f"{i.mm:02d}:{i.ss:02d}:{i.ff:02d}",
                            "start_ms": i.start_ms,
                        }
                        for i in t.indexes
                    ],
                }
            )
        files_json.append(
            {
                "filename": f.filename,
                "file_type": f.file_type,
                "title": f.title,
                "performer": f.performer,
                "rem": list(f.rem),
                "tracks": tracks_json,
            }
        )
    return {
        "catalog": sheet.catalog,
        "performer": sheet.performer,
        "title": sheet.title,
        "rem": list(sheet.rem),
        "files": files_json,
    }


def _print_sheet(sheet: CueSheet) -> None:
    if sheet.catalog:
        _echo(f"CATALOG:   {sheet.catalog}")
    if sheet.performer:
        _echo(f"PERFORMER: {sheet.performer}")
    if sheet.title:
        _echo(f"TITLE:     {sheet.title}")
    for f in sheet.files:
        _echo("")
        _echo(f"[FILE] {f.filename} {f.file_type or ''}".rstrip())
        for t in f.tracks:
            start = t.index01
            start_str = (
                f"{start.mm:02d}:{start.ss:02d}:{start.ff:02d}"
                if start
                else "----:--:--"
            )
            _echo(
                f"  {t.number:02d}  {start_str}  "
                f"{t.title or ''}  {t.performer or ''}".rstrip()
            )


@cue_group.command("parse")
@click.argument("cue_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--json/--text", "json_output", default=False, help="Emit JSON output.")
def cue_parse_cli(cue_file: str, json_output: bool) -> None:
    """Print the track layout described by CUE_FILE.

    Text mode prints a compact track table; ``--json`` emits the full parsed
    structure including REM comments, ISRC codes, PREGAP/POSTGAP and index
    timestamps in milliseconds.
    """
    started = time.monotonic()
    try:
        from audio_suite_shared.cue_parser import parse_cue_file

        sheet = parse_cue_file(cue_file)
    except (CueParseError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        data = _sheet_to_json(sheet)
        track_count = sum(len(f["tracks"]) for f in data["files"])
        _echo(
            json.dumps(
                build_payload(
                    "cue parse",
                    dry_run=False,
                    total=track_count,
                    processed=track_count,
                    duration_secs=time.monotonic() - started,
                    log_entries=[],
                    catalog=data["catalog"],
                    performer=data["performer"],
                    title=data["title"],
                    rem=data["rem"],
                    files=data["files"],
                ),
                indent=2,
            ),
            required=True,
        )
    else:
        _print_sheet(sheet)


def _resolve_generate_settings(
    *,
    output: str | None,
    title: str | None,
    artist: str | None,
) -> dict[str, Any]:
    """Resolve effective generate settings from options and the saved store."""
    ctx = click.get_current_context()
    explicit: dict[str, Any] = {}
    given: set[str] = set()
    for spec, name, value in (
        (parameters.SHEET_FILE, "output", output),
        (parameters.ALBUM_TITLE, "title", title),
        (parameters.ALBUM_ARTIST, "artist", artist),
    ):
        if (
            value is not None
            and ctx.get_parameter_source(name) is not ParameterSource.DEFAULT
        ):
            explicit[spec.key] = value
            given.add(spec.key)
    values, _problem = cue_config.resolve_run_settings(explicit, given)
    return values


@cue_group.command("generate")
@click.argument("target", type=click.Path(exists=True))
@click.option(
    "-o",
    "--output",
    "output",
    type=click.Path(dir_okay=False),
    default=None,
    help=(
        "Output .cue path. Omit to use the saved Sheet file; a blank value "
        "writes the default path for this run."
    ),
)
@click.option(
    "--title",
    default=None,
    help="Album title; omit to use the saved Album title.",
)
@click.option(
    "--artist",
    default=None,
    help="Album artist (PERFORMER); omit to use the saved Album artist.",
)
@click.option("--json/--text", "json_output", default=False, help="Emit JSON output.")
def cue_generate_cli(
    target: str,
    output: str | None,
    title: str | None,
    artist: str | None,
    json_output: bool,
) -> None:
    """Build a CUE sheet that matches the audio at TARGET.

    TARGET is a directory of ripped track files or a single audio file.
    Track numbers, titles and artists are read from embedded tags, falling
    back to ``"NN - Title.ext"`` filename prefixes for untagged files.
    Omitting ``--output``, ``--title`` or ``--artist`` uses the saved CUE
    Sheet Generator setting; a given option overrides it for this run only.
    ``--json`` reports the written path and the sheet's track count, so a
    caller can split it without re-reading the sheet.
    """
    started = time.monotonic()
    target_path = Path(target)
    files = scan_audio_files(target_path)
    if not files:
        raise click.ClickException(f"No supported audio files found at {target_path}")

    settings = _resolve_generate_settings(output=output, title=title, artist=artist)
    output_path = settings[parameters.SHEET_FILE.key]
    title_value = settings[parameters.ALBUM_TITLE.key]
    artist_value = settings[parameters.ALBUM_ARTIST.key]

    if target_path.is_dir():
        cue_name = (
            Path(output_path)
            if output_path
            else target_path / parameters.DEFAULT_SHEET_NAME
        )
    else:
        cue_name = Path(output_path) if output_path else target_path.with_suffix(".cue")

    try:
        cue_text = build_folder_cue(files, title=title_value, performer=artist_value)
    except ValueError as exc:
        # Duplicate track numbers describe an album no player can read, so the
        # sheet is refused rather than silently renumbered.  Nothing is written.
        raise click.ClickException(str(exc)) from exc
    try:
        write_cue(cue_name, cue_text)
    except OSError as exc:
        # A read-only folder or a missing parent is a run failure; raising
        # ClickException lets the group handler publish a schema payload for
        # it (PLAN D91) instead of an empty stdout.
        raise click.ClickException(f"Could not write {cue_name}: {exc}") from exc

    track_count = len(files)
    if json_output:
        _echo(
            json.dumps(
                build_payload(
                    "cue generate",
                    dry_run=False,
                    total=len(files),
                    processed=len(files),
                    duration_secs=time.monotonic() - started,
                    log_entries=[],
                    cue_path=str(cue_name),
                    tracks=track_count,
                    title=title_value,
                ),
                indent=2,
            ),
            required=True,
        )
        return
    _echo(f"Wrote CUE sheet: {cue_name}")
    _echo(f"  {track_count} track(s)")


@cue_group.command("split")
@click.argument("cue_file", type=click.Path(exists=True, dir_okay=False))
@click.option(
    "-o",
    "--output-dir",
    "output_dir",
    type=click.Path(file_okay=False),
    default=None,
    help="Destination folder (default: alongside the CUE sheet).",
)
@click.option(
    "--ffmpeg",
    "ffmpeg_bin",
    default="ffmpeg",
    help="FFmpeg executable (name on PATH or absolute path).",
)
@click.option("--json/--text", "json_output", default=False, help="Emit JSON output.")
def cue_split_cli(
    cue_file: str,
    output_dir: str | None,
    ffmpeg_bin: str,
    json_output: bool,
) -> None:
    """Split the single-file image referenced by CUE_FILE into per-track files.

    Each track is cut losslessly from the image (``-c copy``) at its INDEX 01
    timestamp and tagged with the sheet's title / performer.
    """
    out_dir = Path(output_dir) if output_dir else Path(cue_file).resolve().parent
    started = time.monotonic()
    try:
        written = split_cue_file(
            cue_file,
            out_dir,
            ffmpeg=ffmpeg_bin,
            progress_cb=lambda msg: _echo(f"  {msg}", err=True),
        )
    except (CueParseError, ValueError, OSError, AudioSuiteError) as exc:
        raise click.ClickException(str(exc)) from exc

    if json_output:
        _echo(
            json.dumps(
                build_payload(
                    "cue split",
                    dry_run=False,
                    total=len(written),
                    processed=len(written),
                    duration_secs=time.monotonic() - started,
                    log_entries=[],
                    cue_file=cue_file,
                    output_dir=str(out_dir),
                    tracks=written,
                ),
                indent=2,
            ),
            required=True,
        )
        return
    for path in written:
        _echo(f"  Created {path}")
    _echo(f"Split {len(written)} track(s) into {out_dir}")
