"""CLI command for Library Statistics Dashboard.

Changed in 3.1.0: the QC pass prints the BS.1770 weighting once above the table
and the table carries each row's ``channel_layout`` / ``loudness_weighting``
(F-M3 phase 1).

Changed in 1.3.0: completeness covers the five primary fields (title, artist,
album, track number, year), each completeness run records a trend snapshot in
``LibraryCache``, and ``--trend`` / ``--history-limit`` / ``--no-history``
expose the recorded series (PLAN D41).

Changed in 1.4.0: emits and locks the shared CLI JSON schema (PLAN D82).
Changed in 1.4.1: a fatal scan failure raises ``RunFailure`` so ``--json``
publishes the schema's error document instead of an empty stdout, and still
exits 1 (PLAN D91).
Changed in 2.1.0: ``--no-plugin-analysis`` keeps the plugin system's analysis
contributions out of the report, and ``--json`` publishes their metrics under
``plugin_analysis`` / ``plugin_analysis_errors`` (Sprint 7).
Changed in 2.2.0: ``--export {m3u,csv,html}`` adds the playlist/HTML export
surface, with ``--export-columns`` and ``--camelot`` (functional backlog
F-05/F-06).  The export runs before the ``--json`` branch so the two are not
mutually exclusive.

Changed in 2.7.0: ``--qc`` adds the QC columns to a CSV/HTML export, while
``--qc-csv`` / ``--qc-json`` write the QC table on its own and ``--qc-workers``
sets how many files are measured at once (PLAN_2026-11-03_2.7.0_feature_wave_3
F-S7).  Measurement costs a decode per file, so nothing is measured unless one
of the three QC switches asks for it.
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.
Changed in 3.8.0: ``--export rekordbox`` writes the Rekordbox XML collection
(``<folder>_library.xml`` by default), with ``--export-path`` overriding the
destination; column, Camelot and QC flags are refused for it (WP-10).
Changed in 4.1.0: W4-9 derives the default Camelot option from the shared
parameter spec, adds ``--no-camelot``, and resolves omitted scan mode, export
paths and Camelot tick through the shared saved-value helper.  A saved Camelot
tick applies only to CSV/HTML exports and never makes an m3u or Rekordbox
XML export fail; an explicit ``--camelot`` for those formats is still refused.
"""

from __future__ import annotations

import dataclasses
import os
import sqlite3
import time
from typing import Any

import click

from audio_suite_shared.cli_base import RunFailure, _echo, _opt_dir, _opt_json, cli
from audio_suite_shared.cli_schema import build_payload
from audio_suite_shared.exceptions import AudioSuiteError
from library_stats.core import parameters
from library_stats.library_cache import LibraryCache


@cli.command()
@_opt_dir
@_opt_json
@click.option(
    "--incremental/--full",
    default=False,
    help=(
        "Incremental scan using cache (only re-reads changed files); omit "
        "both mode flags to use the saved scan mode."
    ),
)
@click.option(
    "--refresh",
    is_flag=True,
    default=False,
    help="Full re-scan that rebuilds the cache from scratch.",
)
@click.option(
    "--export-csv",
    default=None,
    type=click.Path(writable=True),
    help=(
        "Export per-file metadata to CSV at this path; omit to use the "
        "saved path when one is set."
    ),
)
@click.option(
    "--export-json",
    default=None,
    type=click.Path(writable=True),
    help=(
        "Export full StatsReport as JSON at this path; omit to use the "
        "saved path when one is set."
    ),
)
@click.option(
    "--completeness",
    is_flag=True,
    default=False,
    help="Also report tag completeness (BPM, key, genre, mood, artwork, ReplayGain).",
)
@click.option(
    "--detail",
    default=None,
    type=click.Choice(
        [
            "title",
            "artist",
            "album",
            "track_number",
            "year",
            "bpm",
            "key",
            "genre",
            "mood",
            "tempo_marking",
            "album_art",
            "replaygain",
        ]
    ),
    help="With --completeness, list files missing the given tag.",
)
@click.option(
    "--trend",
    is_flag=True,
    default=False,
    help="Show the recorded completeness trend for this directory.",
)
@click.option(
    "--history-limit",
    default=12,
    show_default=True,
    type=click.IntRange(1, 100),
    help="Snapshots to show with --trend.",
)
@click.option(
    "--no-history",
    is_flag=True,
    default=False,
    help="Do not record this run's completeness snapshot.",
)
@click.option(
    "--no-plugin-analysis",
    is_flag=True,
    default=False,
    help="Skip analysis contributions from enabled plugins.",
)
@click.option(
    "--export",
    "export_format",
    type=click.Choice(["m3u", "csv", "html", "rekordbox"]),
    default=None,
    help=(
        "Export the scan as a playlist (m3u), a column-aware CSV, HTML, or a "
        "Rekordbox XML collection."
    ),
)
@click.option(
    "--export-path",
    default=None,
    type=click.Path(writable=True),
    help="Destination for --export; defaults to <folder>_library.<ext> in it.",
)
@click.option(
    "--export-columns",
    default=None,
    help="Comma-separated columns for --export csv/html (path,artist,title,...).",
)
@click.option(
    "--camelot/--no-camelot",
    default=bool(parameters.CAMELOT.default),
    help=(
        "Add a Camelot key column to the CSV/HTML export; omit to use the "
        "saved Camelot setting for those formats."
    ),
)
@click.option(
    "--qc",
    is_flag=True,
    default=False,
    help="Add the QC columns and section to the CSV/HTML export (measures files).",
)
@click.option(
    "--qc-csv",
    default=None,
    type=click.Path(writable=True),
    help="Write the per-file QC table as CSV to this path.",
)
@click.option(
    "--qc-json",
    default=None,
    type=click.Path(writable=True),
    help="Write the per-file QC table as JSON to this path.",
)
@click.option(
    "--qc-workers",
    type=click.IntRange(min=1, max=32),
    default=None,
    help=(
        "How many files the QC measurement reads at once "
        "(default: half the CPU cores, capped at 8)."
    ),
)
# Changed in 2.4.3: SS3.3 complexity ceiling — the command is split into cache
# selection, scan/history execution and report rendering; its output order and
# its JSON schema are unchanged.
def stats(
    directory: str,
    json: bool,
    incremental: bool,
    refresh: bool,
    export_csv: str | None,
    export_json: str | None,
    completeness: bool,
    detail: str | None,
    trend: bool,
    history_limit: int,
    no_history: bool,
    no_plugin_analysis: bool,
    export_format: str | None,
    export_path: str | None,
    export_columns: str | None,
    camelot: bool,
    qc: bool,
    qc_csv: str | None,
    qc_json: str | None,
    qc_workers: int | None,
) -> None:
    """Scan library and show aggregate tag statistics (read-only).

    With no mode flag the saved Scan Mode applies (Incremental Scan when none
    is saved); --incremental, --refresh and --full override it for this run.
    Use --incremental to skip unchanged files via the SQLite cache.
    Use --refresh to rebuild the cache from scratch.

    Use --export-csv PATH to write per-file metadata as a CSV spreadsheet.
    Use --export-json PATH to write the full StatsReport as a JSON file.
    Omitting either option uses the saved export path when one is set.

    Use --export {m3u,csv,html,rekordbox} for the playlist/report export
    surface: an extended M3U a player opens, the same column-aware CSV, a
    self-contained HTML page, or a Rekordbox XML collection.  --export-columns
    picks the columns and --camelot adds the harmonic-mixing (Camelot) key
    column.

    Add --qc to that export for the QC columns and its worst-offender section;
    --qc-csv / --qc-json write the per-file QC table on its own, and
    --qc-workers sets how many files are measured at once.

    Use --completeness to additionally report what percentage of files carry
    each tag.  Add --detail <tag> to list the specific files missing a tag.
    Each completeness run records a snapshot (used by --trend), unless
    --no-history is given or --incremental/--refresh already skips no work;
    --trend prints the newest --history-limit snapshots for this directory.
    """
    from click.core import ParameterSource

    from library_stats.library_stats import export_csv as _export_csv
    from library_stats.library_stats import export_json as _export_json
    from library_stats.library_stats import scan_directory
    from library_stats.utils import config as prefs

    ctx = click.get_current_context()
    mode_given = (
        ctx.get_parameter_source("incremental") is not ParameterSource.DEFAULT
        or ctx.get_parameter_source("refresh") is not ParameterSource.DEFAULT
    )
    explicit: dict[str, Any] = {}
    given: set[str] = set()
    if mode_given:
        if refresh:
            explicit[parameters.SCAN_MODE.key] = parameters.FULL_SCAN
        elif incremental:
            explicit[parameters.SCAN_MODE.key] = parameters.INCREMENTAL_SCAN
        else:
            explicit[parameters.SCAN_MODE.key] = parameters.DIRECT_SCAN
        given.add(parameters.SCAN_MODE.key)
    if ctx.get_parameter_source("export_csv") is not ParameterSource.DEFAULT:
        explicit[parameters.EXPORT_CSV.key] = export_csv
        given.add(parameters.EXPORT_CSV.key)
    if ctx.get_parameter_source("export_json") is not ParameterSource.DEFAULT:
        explicit[parameters.EXPORT_JSON.key] = export_json
        given.add(parameters.EXPORT_JSON.key)
    camelot_given = ctx.get_parameter_source("camelot") is not ParameterSource.DEFAULT
    if camelot_given:
        explicit[parameters.CAMELOT.key] = camelot
        given.add(parameters.CAMELOT.key)
    values, problem = prefs.resolve_run_settings(explicit, given)
    if problem:
        raise click.UsageError(problem)
    incremental, cache_refresh = parameters.cache_flags(
        values[parameters.SCAN_MODE.key]
    )
    export_csv = values[parameters.EXPORT_CSV.key] or None
    export_json = values[parameters.EXPORT_JSON.key] or None
    camelot = values[parameters.CAMELOT.key]
    camelot_for_export = camelot
    if export_format in ("m3u", "rekordbox") and not camelot_given:
        camelot_for_export = False

    want_completeness = completeness or detail is not None or trend
    use_cache = incremental or refresh
    cache = _open_stats_cache(
        use_cache=use_cache,
        want_completeness=want_completeness,
        trend=trend,
        no_history=no_history,
    )

    if cache_refresh and cache is not None:
        cache.clear_dir(directory)

    _echo(
        "Scanning library for statistics..."
        + (" (incremental)" if incremental else "")
        + (" (full refresh)" if cache_refresh else ""),
        err=True,
    )
    scan = _run_stats_scan(
        directory,
        use_cache=use_cache,
        refresh=cache_refresh,
        cache=cache,
        want_completeness=want_completeness,
        trend=trend,
        history_limit=history_limit,
        no_history=no_history,
        no_plugin_analysis=no_plugin_analysis,
        scan_directory=scan_directory,
    )

    columns = _parse_columns(export_columns)
    if qc:
        if export_format not in ("csv", "html"):
            raise click.UsageError(
                "--qc applies to --export csv or --export html; use --qc-csv / "
                "--qc-json for a QC table on its own."
            )
        columns = _with_qc_columns(columns)

    # Resolved once, so the table, the export and the message cannot disagree
    # about how many workers ran.
    from library_stats.core.qc import default_qc_workers

    workers = default_qc_workers() if qc_workers is None else qc_workers

    if qc_csv or qc_json:
        _run_qc_table(directory, qc_csv=qc_csv, qc_json=qc_json, workers=workers)

    if export_format is not None:
        _run_export(
            scan.report,
            export_format,
            export_path,
            directory=directory,
            columns=columns,
            camelot=camelot_for_export,
            qc=qc,
            qc_workers=workers,
        )
    elif camelot and camelot_given:
        _echo("  Warning: --camelot applies to --export csv/html only.", err=True)

    if json:
        _echo_stats_json(scan, trend)
        return

    _echo_stats_report(scan, detail, trend)

    if export_csv:
        try:
            _export_csv(scan.report, export_csv, columns=columns, camelot=camelot)
            _echo(f"\n  CSV exported to: {export_csv}", err=True)
        except (AudioSuiteError, OSError, ValueError) as exc:
            _echo(f"  CSV export failed: {exc}", err=True)

    if export_json:
        try:
            _export_json(scan.report, export_json)
            _echo(f"\n  JSON exported to: {export_json}", err=True)
        except (OSError, ValueError) as exc:
            _echo(f"  JSON export failed: {exc}", err=True)


@dataclasses.dataclass(frozen=True)
class _StatsScan:
    """One completed stats scan: its reports, history and timing."""

    report: Any
    completeness: Any
    history: list[dict[str, Any]]
    elapsed: float
    cache_info: str


def _open_stats_cache(
    *,
    use_cache: bool,
    want_completeness: bool,
    trend: bool,
    no_history: bool,
) -> LibraryCache | None:
    """Open the cache only for a surface that reads or records it."""
    # History needs the cache even without --incremental: reading a trend is
    # enough reason to open it, and `--no-history` keeps a plain completeness
    # run free of writes.
    needs_cache = use_cache or (want_completeness and (not no_history or trend))
    return LibraryCache() if needs_cache else None


def _run_stats_scan(
    directory: str,
    *,
    use_cache: bool,
    refresh: bool,
    cache: LibraryCache | None,
    want_completeness: bool,
    trend: bool,
    history_limit: int,
    no_history: bool,
    no_plugin_analysis: bool,
    scan_directory: Any,
) -> _StatsScan:
    """Scan the library, record/read completeness history, and time the run."""
    from library_stats.core.completeness import analyse_completeness

    start = time.monotonic()
    cache_info = ""
    try:
        report = scan_directory(
            directory,
            use_cache=use_cache,
            refresh_cache=refresh,
            cache=cache,
            plugins=not no_plugin_analysis,
        )
        completeness_report = (
            analyse_completeness(directory) if want_completeness else None
        )
        history: list[dict[str, Any]] = []
        if completeness_report is not None and cache is not None:
            if not no_history:
                try:
                    cache.record_completeness_snapshot(completeness_report)
                except sqlite3.Error as exc:
                    _echo(
                        f"  Warning: completeness history not recorded: {exc}",
                        err=True,
                    )
            if trend:
                history = cache.completeness_history(directory, limit=history_limit)
        elapsed = time.monotonic() - start
        if cache is not None and use_cache:
            cache_info = f" | {cache.row_count(directory)} cached"
    except (OSError, ValueError, sqlite3.Error, AudioSuiteError) as exc:
        # Before S5-1 this echoed FATAL and called ``sys.exit(1)``, so a
        # ``--json`` run failed with an empty stdout.  The group handler turns
        # the raise into the schema's error document and keeps exit 1, and the
        # ``FATAL:`` wording survives on stderr (PLAN D91).
        raise RunFailure(f"FATAL: {exc}") from exc
    finally:
        # The CLI owns the cache it created: close it or its SQLite
        # connection stays open for the lifetime of the process.
        if cache is not None:
            cache.close()

    return _StatsScan(
        report=report,
        completeness=completeness_report,
        history=history,
        elapsed=elapsed,
        cache_info=cache_info,
    )


def _echo_stats_json(scan: _StatsScan, trend: bool) -> None:
    """Publish the shared JSON schema for a stats run."""
    import json as _json

    report_fields = dataclasses.asdict(scan.report)
    # The report's duration is the library's audio length, not the run's
    # wall-clock time; publish it under the distinct library_* names so
    # the shared duration_secs keeps one meaning in every payload.
    library_secs = float(report_fields.pop("duration_secs"))
    payload = build_payload(
        "stats",
        dry_run=False,
        total=scan.report.total_files,
        processed=scan.report.total_files,
        duration_secs=scan.elapsed,
        log_entries=[],
        library_duration_secs=library_secs,
        library_duration_str=f"{library_secs:.1f}s",
        **report_fields,
    )
    if scan.completeness is not None:
        payload["completeness"] = scan.completeness.to_dict()
    if trend:
        payload["trend"] = scan.history
    _echo(_json.dumps(payload, indent=2, default=str), required=True)


def _echo_stats_report(scan: _StatsScan, detail: str | None, trend: bool) -> None:
    """Print the human-readable statistics summary."""
    report = scan.report
    _echo("")
    _echo(f"  Total files scanned   : {report.total_files}")
    _echo(f"  Total albums          : {report.total_albums}")
    _echo(f"  Total artists         : {report.total_artists}")
    _echo(f"  Unique genres         : {len(report.genre_distribution)}")
    _echo(f"  Unique keys           : {len(report.key_distribution)}")
    _echo(f"  Scan duration         : {scan.elapsed:.1f}s{scan.cache_info}")
    _echo("")
    if report.format_breakdown:
        _echo("  Format breakdown:")
        for ext, count in sorted(report.format_breakdown.items(), key=lambda x: -x[1]):
            _echo(f"    {ext:>8}: {count}")
    if report.missing_data:
        _echo("")
        _echo("  Missing data:")
        total = report.total_files or 1
        for label, key in (
            ("BPM", "no_bpm"),
            ("Key", "no_key"),
            ("Genre", "no_genre"),
            ("Mood", "no_mood"),
            ("Tempo Marking", "no_tempo_marking"),
            # Changed in 2.6.0: artwork coverage (F-E10).
            ("Artwork", "no_art"),
        ):
            count = report.missing_data.get(key, 0)
            _echo(f"    {label:<20}: {count:>5}  ({count / total * 100:5.1f}%)")

    if scan.completeness is not None:
        _echo_completeness(scan.completeness, detail)

    if trend:
        _echo_trend(scan.history)


def _parse_columns(value: str | None) -> tuple[str, ...] | None:
    """Split ``--export-columns`` into a column tuple.

    Args:
        value: Comma-separated column names, or None.

    Returns:
        The requested names, or None when the flag was not given.

    Raises:
        click.UsageError: If the flag is given but names nothing, because an
            empty column set would silently produce an empty spreadsheet.
    """
    if value is None:
        return None
    names = tuple(part.strip() for part in value.split(",") if part.strip())
    if not names:
        raise click.UsageError("--export-columns needs at least one column name.")
    return names


def _default_export_path(directory: str, export_format: str) -> str:
    """Return the default destination for ``--export``.

    Args:
        directory: The scanned folder.
        export_format: ``m3u``, ``csv``, ``html`` or ``rekordbox``.

    Returns:
        ``<folder>/<folder-name>_library<ext>``, so the artefact sits with the
        library it describes and is named after it.
    """
    root = os.path.normpath(directory)
    name = os.path.basename(root) or "library"
    extension = "xml" if export_format == "rekordbox" else export_format
    return os.path.join(root, f"{name}_library.{extension}")


def _run_export(
    report: Any,
    export_format: str,
    export_path: str | None,
    *,
    directory: str,
    columns: tuple[str, ...] | None,
    camelot: bool,
    qc: bool,
    qc_workers: int | None,
) -> None:
    """Write one ``--export`` artefact and report it on stderr.

    Args:
        report: The completed scan report.
        export_format: ``m3u``, ``csv``, ``html`` or ``rekordbox``.
        export_path: Destination, or None for the default name.
        directory: The scanned folder (used for the default name).
        columns: Requested CSV/HTML columns, or None for the default set.
        camelot: Whether to add the Camelot column.
        qc: Whether the caller asked for the QC columns and section.
        qc_workers: Threads for the QC measurement.

    Raises:
        click.UsageError: If columns are requested for a playlist export, which
            has no columns to choose; silently ignoring them would leave the
            caller believing their selection took effect.
    """
    from library_stats.core.playlist_export import export_html, export_m3u
    from library_stats.core.rekordbox_export import export_rekordbox
    from library_stats.library_stats import export_csv as _export_csv

    if export_format in ("m3u", "rekordbox") and (columns is not None or camelot or qc):
        raise click.UsageError(
            "--export-columns/--camelot/--qc apply to csv and html exports, "
            f"not to {export_format}."
        )

    destination = export_path or _default_export_path(directory, export_format)
    try:
        if export_format == "m3u":
            count = export_m3u(report.scan_path, destination)
        elif export_format == "rekordbox":
            count = export_rekordbox(report.scan_path, destination)
        elif export_format == "html":
            count = export_html(
                report.scan_path,
                destination,
                columns=columns,
                camelot=camelot,
                qc=qc,
                qc_workers=qc_workers,
            )
        else:
            # The writer's own count, not the scan's total: an unreadable file
            # is skipped by the export, so quoting the total would overstate it.
            count = _export_csv(
                report,
                destination,
                columns=columns,
                camelot=camelot,
                qc=qc,
                qc_workers=qc_workers,
            )
    except (OSError, ValueError) as exc:
        _echo(f"  Export failed: {exc}", err=True)
        return
    _echo(f"\n  Exported {count} file(s) to: {destination}", err=True)


def _with_qc_columns(columns: tuple[str, ...] | None) -> tuple[str, ...]:
    """Return *columns* with the QC group appended, without duplicates.

    ``--qc`` with no ``--export-columns`` starts from the default column set:
    otherwise the switch would add the QC group to nothing.

    Args:
        columns: Requested columns, or None when the caller named none.

    Returns:
        The columns in request order, then any QC column not already there.
    """
    from library_stats.core.playlist_export import DEFAULT_EXPORT_COLUMNS, QC_COLUMNS

    base = columns if columns is not None else DEFAULT_EXPORT_COLUMNS
    return tuple(dict.fromkeys((*base, *QC_COLUMNS)))


def _run_qc_table(
    directory: str, *, qc_csv: str | None, qc_json: str | None, workers: int
) -> None:
    """Write the per-file QC table as CSV and/or JSON and report it.

    The table is measured once for both destinations: two formats of the same
    report must not measure the library twice and then disagree.

    Args:
        directory: The scanned folder.
        qc_csv: Destination CSV path, or None.
        qc_json: Destination JSON path, or None.
        workers: Threads for the measurement.
    """
    import csv as csv_mod
    import json as json_mod
    from pathlib import Path

    from audio_suite_shared.audio_probe import BS1770_WEIGHTING
    from library_stats.core.playlist_export import collect_export_rows
    from library_stats.core.qc import qc_summary

    try:
        rows = collect_export_rows(directory, qc=True, qc_workers=workers)
    except (OSError, ValueError) as exc:
        _echo(f"  QC pass failed: {exc}", err=True)
        return
    measured = [row.qc for row in rows if row.qc is not None]
    if not measured:
        _echo("  No audio files to measure for QC.", err=True)
        return
    summary = qc_summary(measured)
    worst = summary.offenders[0].file if summary.offenders else "none"
    _echo(
        f"  QC: {summary.measured} of {summary.total} file(s) measured, "
        f"{summary.clipped} clipped, {summary.with_dropouts} with dropouts; "
        f"worst: {worst}",
        err=True,
    )
    _echo(
        f"  Loudness: {BS1770_WEIGHTING}. Each row names the layout it applies to.",
        err=True,
    )

    if qc_csv:
        fieldnames = [
            "file",
            "integrated_lufs",
            "lra_lu",
            "lra_note",
            "true_peak_dbtp",
            "sample_peak_dbfs",
            "crest_factor_db",
            "phase_correlation",
            "phase_note",
            "clipped_samples",
            "dropouts",
            "channel_layout",
            "loudness_weighting",
            "qc_error",
        ]
        try:
            with open(qc_csv, "w", encoding="utf-8", newline="") as handle:
                writer = csv_mod.DictWriter(
                    handle, fieldnames=fieldnames, extrasaction="ignore"
                )
                writer.writeheader()
                for item in measured:
                    writer.writerow(item.as_dict())
        except OSError as exc:
            _echo(f"  QC CSV failed: {exc}", err=True)
        else:
            _echo(f"\n  QC table for {len(measured)} file(s) to: {qc_csv}", err=True)

    if qc_json:
        # The summary's keys sit beside ``files`` so the ranking and the counts
        # a reader compares against it come from the same value.
        payload = {"files": [item.as_dict() for item in measured], **summary.as_dict()}
        try:
            Path(qc_json).write_text(
                json_mod.dumps(payload, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            _echo(f"  QC JSON failed: {exc}", err=True)
        else:
            _echo(f"  QC JSON for {len(measured)} file(s) to: {qc_json}", err=True)


def _echo_completeness(report: Any, detail: str | None = None) -> None:
    """Print the completeness table and, optionally, per-tag missing files."""
    from library_stats.core.completeness import TAG_FIELDS

    _echo("")
    _echo("  Tag Completeness:")
    _echo(
        f"    {'Tag':<15} {'Total':>6} {'Present':>8} {'Missing':>8} {'%':>8}   Status"
    )
    for field in TAG_FIELDS:
        tc = report.tag_results[field]
        status = _completeness_status(tc.pct_complete)
        _echo(
            f"    {tc.label:<15} {tc.total:>6} {tc.present:>8} "
            f"{tc.missing:>8} {tc.pct_complete:>7.1f}%   {status}"
        )
    _echo(f"    {'Overall':<15} {'':>6} {'':>8} {'':>8} {report.overall_pct:>7.1f}%")
    if report.total_files:
        _echo(f"    {report.duration_secs:.1f}s")

    if detail is not None:
        tc = report.tag_results[detail]
        _echo("")
        _echo(f"  Files missing {tc.label} ({tc.missing}):")
        for path in tc.missing_files:
            _echo(f"    {path}")


def _echo_trend(history: list[dict[str, Any]]) -> None:
    """Print the recorded completeness trend, oldest first."""
    _echo("")
    if not history:
        _echo("  Completeness Trend: no snapshots recorded yet for this directory.")
        return
    _echo(f"  Completeness Trend (last {len(history)} scans):")
    for snapshot in history:
        recorded = str(snapshot.get("recorded_at", ""))[:19]
        _echo(
            f"    {recorded:<19} {int(snapshot.get('total_files', 0)):>6} files"
            f"   {float(snapshot.get('overall_pct', 0.0)):>6.1f}% complete"
        )


def _completeness_status(pct: float) -> str:
    """Return a green/amber/red label for a completeness percentage."""
    if pct > 80.0:
        return "complete"
    if pct >= 50.0:
        return "partial"
    return "needs work"
