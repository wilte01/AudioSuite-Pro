"""
consolidator.py
Two-phase album genre consolidation logic.

Phase 1 — reads TITLEGENRE from every supported audio file in the directory.
Coverage gate — aborts if too few files have the tag.
Phase 2 — writes the consolidated ALBUMGENRE / ALBUMDERIVED to every file.

No tkinter imports. All progress and completion reporting via injected
callbacks so this module is independently testable.

Changed in 2.9.0: the report's summary marker is ``SUMMARY:`` like every other
window's, so the suite's run-report lock reads this report the way it reads the
shell's (C1 stage 3, D50). A file the tag layer has no handler for (a raw
``.aac`` file) is reported as a read error but left out of the coverage
denominator, so a fully tagged album still passes the gate, and Phase 2 skips
it instead of attempting a write that has no handler either.

Changed in 2.9.1: a directory that is nothing but such containers reports that
no file could be read, instead of measuring 0 percent coverage and failing the
gate over files this tool can never tag.

Changed in 3.3.1: the folder loop checks the shared stop signal.

Changed in 3.2.0: the scan is the shared ``discover_by_folder`` and the tool
takes the batch's *Include subfolders* switch (Q-2's album-grouping item).  A
recursive run keeps each folder as its own album: every folder is read, gated
and written separately, so one folder's genres never reach another folder's
files.  The report names the scan scope, and a run covering more than one
folder reports one ``folder: genres`` line per album.

Changed in 3.7.0: WMA/ASF has a handler now, so ``.aac`` is the remaining
no-handler container (plan WP-7).
"""

from __future__ import annotations

import logging
import os
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.exceptions import (
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.file_discovery import discover_by_folder
from audio_suite_shared.run_stop import stop_requested, stopped_note

from .tag_reader import is_unreadable_container, read_titlegenre
from .tag_writer import write_album_genre

logger = logging.getLogger(__name__)

_RULE = "=" * 60
_SECTION = "-" * 60

#: Reported when every audio file in the scope is a container the tag layer has
#: no handler for, so there is no coverage figure to measure.
NO_READABLE_FILE = (
    "No file could be read in the selected directory: every audio file found "
    "is a container the tag layer has no handler for (.aac)."
)


@dataclass
class _FolderRun:
    """The work and outcome for one album folder.

    Attributes:
        folder: Absolute or root-joined directory this album lives in.
        label: The folder's name inside the scanned root (``.`` for the root).
        files: The folder's audio file names.
        title_genres: TITLEGENRE values read from the folder's files.
        files_with_genre: How many files carried a TITLEGENRE value.
        read_errors: Files whose TITLEGENRE could not be read.
        unreadable: Files with no tag handler, outside the coverage denominator.
        unreadable_names: Those files' names, skipped in Phase 2.
        measurable: Files a coverage percentage can be measured over.
        coverage_pct: The folder's measured coverage.
        unique_genres: Sorted unique genres the folder holds.
        album_genre: The consolidated ALBUMGENRE string.
        write_count: Files the folder's Phase 2 wrote (or would write).
        write_errors: Phase 2 failures for the folder.
        measured: Whether the folder had any readable file to measure.
        passed: Whether the folder cleared the coverage gate and was written.
    """

    folder: str
    label: str
    files: list[str]
    title_genres: list[str] = field(default_factory=list)
    files_with_genre: int = 0
    read_errors: int = 0
    unreadable: int = 0
    unreadable_names: set[str] = field(default_factory=set)
    measurable: int = 0
    coverage_pct: float = 0.0
    unique_genres: list[str] = field(default_factory=list)
    album_genre: str = ""
    write_count: int = 0
    write_errors: int = 0
    measured: bool = False
    passed: bool = False


@dataclass
class _Progress:
    """The run-wide counters the Phase 1 ticks report."""

    total: int = 0
    processed: int = 0
    files_with_genre: int = 0
    read_errors: int = 0


def _label(root: str, folder: str) -> str:
    """Return *folder*'s name inside *root*, or ``.`` for the root itself."""
    relative = os.path.relpath(folder, root)
    return "." if relative == os.curdir else relative


def _shown_name(root: str, folder: str, name: str, *, multi: bool) -> str:
    """Return the name a file is reported by.

    A single-folder run keeps the bare file name its report has always used;
    a run over several folders names each file by its path inside the scanned
    root, because the same track name can exist in two albums.
    """
    if not multi:
        return name
    return os.path.relpath(os.path.join(folder, name), root)


def _read_folder(
    root: str,
    folder: str,
    files: list[str],
    *,
    multi: bool,
    progress: _Progress,
    on_phase1_progress: Callable[..., None],
    log_entries: list[str],
) -> _FolderRun:
    """Read one folder's TITLEGENRE values, reporting each file as it goes."""
    run = _FolderRun(folder=folder, label=_label(root, folder), files=files)
    for name in files:
        shown = _shown_name(root, folder, name, multi=multi)
        genre, error = read_titlegenre(os.path.join(folder, name))

        if genre:
            run.title_genres.append(genre)
            run.files_with_genre += 1
            progress.files_with_genre += 1
            display = f"[OK] {shown}: {genre}"
        else:
            run.read_errors += 1
            progress.read_errors += 1
            if is_unreadable_container(error):
                # The container has no tag handler, so this file can never
                # carry TITLEGENRE: report the skip, but keep it out of the
                # coverage denominator so it cannot fail the gate.
                run.unreadable += 1
                run.unreadable_names.add(name)
                display = f"[SKIP] {shown}: {error} (not counted in coverage)"
            else:
                display = f"[SKIP] {shown}: {error}"

        log = display + "\n"
        progress.processed += 1
        log_entries.append(log)
        on_phase1_progress(
            processed=progress.processed,
            total=progress.total,
            files_with_genre=progress.files_with_genre,
            errors=progress.read_errors,
            display_text=display,
            log_text=log,
        )

    run.measurable = len(files) - run.unreadable
    return run


def _measure_coverage(run: _FolderRun) -> bool:
    """Measure *run*'s coverage; False when it holds no readable file."""
    run.measured = run.measurable > 0
    if not run.measured:
        return False
    run.coverage_pct = run.files_with_genre / run.measurable * 100
    return True


def _coverage_failure_lines(
    run: _FolderRun, min_coverage: int, *, multi: bool
) -> list[str]:
    """Return the report section for a folder that failed the gate."""
    heading = "COVERAGE CHECK FAILED"
    verdict = "Processing aborted.\n"
    if multi:
        heading = f"COVERAGE CHECK FAILED: {run.label}"
        verdict = "Folder skipped; the run continues.\n"
    return [
        "\n",
        f"{_RULE}\n",
        f"{heading}\n",
        f"{_SECTION}\n",
        f"Files with TITLEGENRE: {run.files_with_genre} ({run.coverage_pct:.1f}%)\n",
        f"Required coverage: {min_coverage}%\n",
        verdict,
        f"{_RULE}\n",
    ]


def _write_folder(
    run: _FolderRun,
    *,
    root: str,
    multi: bool,
    is_dry_run: bool,
    on_phase2_progress: Callable[..., None],
    log_entries: list[str],
) -> None:
    """Consolidate one folder's genres and write them to that folder's files."""
    run.unique_genres = sorted(set(run.title_genres))
    run.album_genre = "; ".join(run.unique_genres)
    genre_counts = Counter(run.title_genres)

    log_entries += [
        "\n",
        f"{_RULE}\n",
        "UNIQUE GENRES FOUND\n",
        f"{_SECTION}\n",
    ]
    for genre in run.unique_genres:
        count = genre_counts[genre]
        log_entries.append(f"  {genre} ({count} file{'s' if count > 1 else ''})\n")

    log_entries += [
        "\n",
        f"{_RULE}\n",
        "CONSOLIDATED TAGS\n",
        f"{_SECTION}\n",
        f"ALBUMGENRE: {run.album_genre}\n",
        "ALBUMDERIVED: Y\n",
        "\n",
        f"{_RULE}\n",
        "PHASE 2: WRITING TAGS TO FILES\n",
        f"{_SECTION}\n",
    ]

    for name in run.files:
        shown = _shown_name(root, run.folder, name, multi=multi)
        if name in run.unreadable_names:
            # No tag handler means no write path either: attempting the write
            # would snapshot the file for undo and then report a write error
            # for one already known untaggable, so it is reported as skipped.
            display = f"[SKIPPED] {shown}: unreadable container, not written"
        else:
            success, message = write_album_genre(
                os.path.join(run.folder, name), run.album_genre, is_dry_run
            )
            if success:
                run.write_count += 1
                status = "[DRY RUN]" if is_dry_run else "[UPDATED]"
                display = f"{status} {shown}"
            else:
                run.write_errors += 1
                display = f"[WRITE ERROR] {shown}: {message}"

        log = display + "\n"
        log_entries.append(log)
        on_phase2_progress(display_text=display, log_text=log)

    run.passed = True


@handle_audio_errors(reraise=False, context="genre_tagger_run_analysis")
def run_analysis(
    dir_path: str,
    is_dry_run: bool,
    min_coverage: int,
    on_phase1_progress: Callable[..., None],
    on_coverage_fail: Callable[..., None],
    on_phase2_progress: Callable[..., None],
    on_complete: Callable[..., None],
    on_error: Callable[[str], None],
    recursive: bool | None = None,
) -> None:
    """
    Run the full two-phase genre consolidation for a directory.

    Each folder is its own album: the selected folder alone in flat mode, or
    every folder holding audio under the tree when *recursive* is on.  Called
    from a background thread; never touches tkinter directly.

    Args:
        dir_path: Root directory to scan.
        is_dry_run: When True, no tags are written.
        min_coverage: Minimum percentage of readable files carrying TITLEGENRE
            before a folder's Phase 2 runs.
        on_phase1_progress: ``(processed, total, files_with_genre, errors,
            display_text, log_text)`` after each read.
        on_coverage_fail: ``(total, files_with_genre, coverage_pct,
            min_coverage, duration_secs, log_entries)`` when no folder can be
            written.
        on_phase2_progress: ``(display_text, log_text)`` after each write.
        on_complete: ``(total, files_with_genre, coverage_pct, unique_genres,
            album_genre_string, write_count, write_errors, read_errors,
            duration_secs, log_entries)`` when at least one folder was written.
        on_error: ``(message)`` on a fatal scan or unreadable-scope error.
        recursive: Whether sub-folders join the scan, each kept as its own
            album. ``None`` follows :data:`DEFAULT_RECURSIVE_SCAN`.
    """
    start = time.time()
    if recursive is None:
        recursive = DEFAULT_RECURSIVE_SCAN

    # ── Scan directory ────────────────────────────────────────────────────────
    try:
        groups = discover_by_folder(dir_path, SUPPORTED_EXTENSIONS, recursive=recursive)
    except (OSError, ValueError) as exc:
        mapped = map_to_audio_error(exc)
        logger.error("Directory scan failed: %s", mapped, exc_info=True)
        on_error(user_message_for(mapped))
        return

    if not groups:
        on_error("No supported audio files found in the selected directory.")
        return

    total = sum(len(files) for _, files in groups)
    multi = len(groups) > 1
    progress = _Progress(total=total)

    log_entries: list[str] = [
        f"{_RULE}\n",
        "ALBUM GENRE TAGGER LOG\n",
        f"{_RULE}\n",
        f"Mode: {'DRY RUN' if is_dry_run else 'LIVE UPDATE'}\n",
        f"Directory: {dir_path}\n",
        f"Sub-folders: {'yes' if recursive else 'no'}\n",
        f"Total audio files: {total}\n",
        f"Minimum coverage required: {min_coverage}%\n",
    ]

    runs: list[_FolderRun] = []
    stopped_early = False

    for folder_index, (folder, files) in enumerate(groups):
        # A stop lands between albums, never inside one: a folder's genre is
        # decided from all of its files and written to all of them together, so
        # half an album would be the worst state to leave behind (phase 2b).
        if stop_requested():
            stopped_early = True
            unstarted = len(groups) - folder_index
            log_entries.append(stopped_note(unstarted, "folder"))
            break
        if multi:
            log_entries.append(f"\nFOLDER: {_label(dir_path, folder)}\n")
        log_entries += [
            "\n",
            f"{_RULE}\n",
            "PHASE 1: READING TITLEGENRE TAGS\n",
            f"{_SECTION}\n",
        ]

        run = _read_folder(
            dir_path,
            folder,
            files,
            multi=multi,
            progress=progress,
            on_phase1_progress=on_phase1_progress,
            log_entries=log_entries,
        )
        runs.append(run)

        if run.unreadable:
            log_entries.append(
                f"Unreadable containers (not counted in coverage): {run.unreadable}\n"
            )

        # ── Coverage gate (per folder) ───────────────────────────────────────
        if not _measure_coverage(run):
            # Every file was one of those containers, so there is no read to
            # report on: a 0% coverage verdict would blame missing tags for
            # files this tool can never tag. Say what actually happened.
            if not multi:
                logger.warning(
                    "No readable audio files in %s: all %d are containers "
                    "without a tag handler",
                    dir_path,
                    total,
                )
                on_error(NO_READABLE_FILE)
                return
            log_entries.append(
                "[SKIP FOLDER] every audio file is a container without a tag handler\n"
            )
            continue

        if run.coverage_pct < min_coverage:
            log_entries += _coverage_failure_lines(run, min_coverage, multi=multi)
            if not multi:
                on_coverage_fail(
                    total=total,
                    files_with_genre=progress.files_with_genre,
                    coverage_pct=run.coverage_pct,
                    min_coverage=min_coverage,
                    duration_secs=time.time() - start,
                    log_entries=log_entries,
                )
                return
            continue

        # ── Phase 2: consolidate and write this album ────────────────────────
        _write_folder(
            run,
            root=dir_path,
            multi=multi,
            is_dry_run=is_dry_run,
            on_phase2_progress=on_phase2_progress,
            log_entries=log_entries,
        )

    duration = time.time() - start
    passed = [run for run in runs if run.passed]
    measurable = sum(run.measurable for run in runs)
    coverage_pct = progress.files_with_genre / measurable * 100 if measurable else 0.0

    if not passed:
        if stopped_early:
            on_error("The run was stopped before any folder was read.")
            return
        if not measurable:
            logger.warning(
                "No readable audio files in %s: every audio file found is a "
                "container without a tag handler",
                dir_path,
            )
            on_error(NO_READABLE_FILE)
            return
        # Every readable folder failed its gate, so the run's outcome is the
        # coverage failure its report already describes, one folder at a time.
        on_coverage_fail(
            total=total,
            files_with_genre=progress.files_with_genre,
            coverage_pct=coverage_pct,
            min_coverage=min_coverage,
            duration_secs=duration,
            log_entries=log_entries,
        )
        return

    unique_genres = sorted({genre for run in passed for genre in run.unique_genres})
    if multi:
        # One line per album: a single joined string would attribute every
        # folder's genres to the whole tree.
        album_genre_string = "\n".join(
            f"{run.label}: {run.album_genre}" for run in passed
        )
    else:
        album_genre_string = passed[0].album_genre

    write_count = sum(run.write_count for run in passed)
    write_errors = sum(run.write_errors for run in passed)
    unreadable = sum(run.unreadable for run in runs)

    # ── Summary ───────────────────────────────────────────────────────────────
    minutes = int(duration // 60)
    seconds = int(duration % 60)

    log_entries += [
        "\n",
        f"{_RULE}\n",
        "SUMMARY:\n",
        f"{_SECTION}\n",
        f"Total files: {total}\n",
        f"Files with TITLEGENRE: {progress.files_with_genre} ({coverage_pct:.1f}%)\n",
        f"Unique genres: {len(unique_genres)}\n",
        f"Files {'would be ' if is_dry_run else ''}updated: {write_count}\n",
    ]
    if multi:
        log_entries.append(f"Folders written: {len(passed)} of {len(runs)}\n")
    if write_errors:
        log_entries.append(f"Write errors: {write_errors}\n")
    if unreadable:
        log_entries.append(f"Unreadable containers: {unreadable}\n")
    log_entries += [
        f"Read errors: {progress.read_errors}\n",
        f"Time: {minutes:02d}:{seconds:02d}\n",
        f"{_RULE}\n",
    ]

    on_complete(
        total=total,
        files_with_genre=progress.files_with_genre,
        coverage_pct=coverage_pct,
        unique_genres=unique_genres,
        album_genre_string=album_genre_string,
        write_count=write_count,
        write_errors=write_errors,
        read_errors=progress.read_errors,
        duration_secs=duration,
        log_entries=log_entries,
    )
