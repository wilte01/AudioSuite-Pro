"""Non-interactive pipeline — resolve artwork and apply to all files in a directory.

Changed in 1.0.1: when an unexpected error escapes, resolve_and_apply now
returns a failure ArtSyncReport instead of None, honouring its -> ArtSyncReport
contract so the CLI can no longer crash with an AttributeError.
Changed in 1.4.0: the album-identity reads (artist/album, album artist and
MusicBrainz album id) share one handler load (PLAN D55).
Changed in 2.1.3: reads the album-art config through ``load_config()`` with no
argument, so the CLI/batch path and the GUI resolve the same file (audit R-04,
plan B1). The call used to pass ``__file__`` and therefore read
``album_art_sync/core/album_art_config.json``, which is empty on an install
where the keys were entered in the GUI.

Changed in 2.4.1: takes ``TagHandlerFactory`` from
``audio_suite_shared.tag_handler_factory``, the leaf module that owns the
handler table (WP-2).

Changed in 2.7.0: the blind-``except`` boundary is named for the BLE001 triage
(WP-7 of ``PLAN_2026-11-03_2.4.1_stop_the_drift.md``, section 10).

Changed in 3.3.1: the folder loop checks the shared stop signal.

Changed in 3.3.0: one album lookup per folder, through the shared
``discover_by_folder``. With *Include subfolders* off the root is resolved
exactly as before; with it on, every folder holding audio is read, resolved and
written as its own album, so one album's cover can never be stamped across a
tree. A folder whose identity cannot be read or whose lookup fails is reported
and skipped while the others run, and a flat run keeps its whole-call failure
contract.

Changed in 4.1.0: the embedded resolution, purge, minimum dimension and album
match defaults come from ``core.parameters`` instead of repeating literal
values in the signature (W3-4).

"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import requests

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.exceptions import (
    AudioConfigurationError,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.file_discovery import discover_by_folder
from audio_suite_shared.run_stop import stop_requested, stopped_note
from audio_suite_shared.tag_handler_factory import TagHandlerFactory
from audio_suite_shared.tag_helper import SUPPORTED_EXTENSIONS

from ..api import source_resolver
from ..config.settings import CONFIG, load_config
from . import parameters
from .artwork_applier import apply as apply_artwork
from .ranker import RankedCandidate

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ArtSyncReport:
    """Result of one ``resolve_and_apply()`` call."""

    success: bool
    source: str | None
    total_files: int
    processed: int
    skipped: int
    errors: int
    duration_secs: float
    log_entries: list[str] = field(default_factory=list)
    selection_audit: str | None = None
    #: How many folders the scan produced; one for a flat run.
    folders: int = 1


def _no_op(**kwargs: Any) -> None:
    pass


def _auto_select_pick(
    ranked_candidates: list[RankedCandidate],
    artist: str,
    engine: str,
) -> bytes | None:
    """Auto-select the top-ranked candidate and download its image bytes.

    Used by both the CLI and Master Driver (headless) paths.
    """
    if not ranked_candidates:
        return None
    best = ranked_candidates[0]
    logger.info(
        "Auto-selected from %s: %s (%dx%d)",
        engine,
        best.title,
        best.width,
        best.height,
    )
    return _download_image(best.url)


def _label(root: str, folder: str) -> str:
    """Return *folder*'s path inside *root*, or ``"."`` for the root itself."""
    relative = os.path.relpath(folder, root)
    return "." if relative == os.curdir else relative


def _download_image(url: str) -> bytes | None:
    """Download full image bytes from *url*."""
    from album_art_sync.api.session import http

    try:
        resp = http.get(url, timeout=CONFIG["REQUEST_TIMEOUT"])
        resp.raise_for_status()
        return resp.content
    except (requests.RequestException, OSError) as exc:
        logger.warning("Failed to download image from %s: %s", url, exc)
        return None


def resolve_and_apply(
    directory: str | os.PathLike[str],
    *,
    embed_size: int = int(parameters.EMBED_SIZE.default),
    purge: bool = bool(parameters.PURGE.default),
    auto_select: bool = True,
    dry_run: bool = False,
    min_art_dimension: int = int(parameters.MIN_DIMENSION.default),
    album_match_threshold: float = float(parameters.MATCH_THRESHOLD.default),
    recursive: bool | None = None,
    progress_callback: Callable[..., Any] | None = None,
    log_callback: Callable[..., Any] | None = None,
) -> ArtSyncReport:
    """Resolve artwork from all sources and apply to all files in *directory*.

    Parameters
    ----------
    directory:
        Path to a directory containing audio files.
    embed_size:
        Maximum pixel dimension for embedded tag image (200–2000).
    purge:
        Whether to delete hidden Windows thumbnail files before writing.
    auto_select:
        If True, automatically pick the highest-ranked candidate.
    dry_run:
        If True, fetch and rank candidates but do not write anything.
    min_art_dimension:
        Minimum image dimension in pixels; smaller candidates are rejected.
    album_match_threshold:
        Fuzzy-match threshold (0.0–1.0) for album name verification.
    recursive:
        Whether sub-folders join the scan, each kept as its own album.
        ``None`` follows :data:`DEFAULT_RECURSIVE_SCAN`, so a caller with no
        opinion inherits the product default.
    progress_callback:
        Called with keyword arguments (processed=, total=, display_text=)
        matching the convention used by other AudioSuite CLI tools.
    log_callback:
        Called with ``display_text=`` keyword for each log line.

    Returns
    -------
    ArtSyncReport
        Summary of the operation including audit trail.  An unexpected error
        yields a ``success=False`` report (never ``None``) so callers can read
        every field safely.
    """
    if progress_callback is None:
        progress_callback = _no_op
    if log_callback is None:
        log_callback = _no_op

    path = os.fspath(directory)
    log_entries: list[str] = []
    selection_audit_lines: list[str] = []
    start = time.monotonic()

    def _log(msg: str) -> None:
        log_entries.append(msg + "\n")
        log_callback(display_text=msg)

    def _audit(msg: str) -> None:
        selection_audit_lines.append(msg)
        _log(msg)

    try:
        if not os.path.isdir(path):
            _log(f"Error: directory does not exist: {path}")
            return ArtSyncReport(
                success=False,
                source=None,
                total_files=0,
                processed=0,
                skipped=0,
                errors=1,
                duration_secs=time.monotonic() - start,
                log_entries=log_entries,
            )

        if recursive is None:
            recursive = DEFAULT_RECURSIVE_SCAN
        groups = discover_by_folder(path, SUPPORTED_EXTENSIONS, recursive=recursive)
        if not groups:
            _log("Error: no supported audio files found in directory")
            return ArtSyncReport(
                success=False,
                source=None,
                total_files=0,
                processed=0,
                skipped=0,
                errors=1,
                duration_secs=time.monotonic() - start,
                log_entries=log_entries,
            )

        app_config = load_config()
        on_pick: Callable[..., Any]
        if auto_select:
            on_pick = _auto_select_pick
        else:
            raise AudioConfigurationError(
                "Non-auto-select mode requires a custom on_pick callback; "
                "use source_resolver.resolve() directly for interactive use."
            )

        multi = len(groups) > 1
        total_files = sum(len(names) for _, names in groups)
        _log(f"Sub-folders: {'yes' if recursive else 'no'}")
        _log(f"Files: {total_files} audio file(s)")

        processed = 0
        skipped = 0
        errors = 0
        examined = 0
        sources: list[str] = []
        folders_done = len(groups)

        for folder_index, (folder, names) in enumerate(groups):
            # A stop lands between albums, never inside one: one lookup and one
            # write cover the folder's files together, so stopping part-way
            # through would leave an album with half a cover set (phase 2b).
            if stop_requested():
                folders_done = folder_index
                unstarted = len(groups) - folder_index
                _log(stopped_note(unstarted, "folder").rstrip())
                break
            label = _label(path, folder)
            if multi:
                _audit(f"FOLDER: {label}")

            first_file = os.path.join(folder, names[0])
            try:
                handler = TagHandlerFactory.get_handler(first_file)
                artist, album = handler.read_artist_album()
                album_artist = handler.read_album_artist()
                album_mbid = handler.read_custom_field("MUSICBRAINZ_ALBUMID") or ""
            # Changed in 2.4.1: BLE001 triage (WP-7 of
            # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
            # BLE001 boundary: an unreadable album is reported, never raised.
            except Exception as exc:  # noqa: BLE001
                mapped = map_to_audio_error(exc)
                if not multi:
                    _log(f"Error reading file metadata: {user_message_for(mapped)}")
                    return ArtSyncReport(
                        success=False,
                        source=None,
                        total_files=total_files,
                        processed=0,
                        skipped=0,
                        errors=1,
                        duration_secs=time.monotonic() - start,
                        log_entries=log_entries,
                        folders=len(groups),
                    )
                _log(f"[SKIP FOLDER] {label}: {user_message_for(mapped)}")
                errors += 1
                skipped += len(names)
                examined += len(names)
                continue

            lookup_artist = album_artist if album_artist else artist
            _audit(f'Artist: "{lookup_artist}"  Album: "{album}"')
            _audit(
                "Sources queried: Cover Art Archive → MusicBrainz → "
                "Fanart.tv → Deezer → iTunes"
            )
            if album_mbid:
                _audit(f'MusicBrainz release ID from tags: "{album_mbid}"')
            _audit("")

            try:
                img_raw, source_used = source_resolver.resolve(
                    artist=lookup_artist,
                    album=album,
                    fanart_config=app_config.get("fanart", {}),
                    log=_log,
                    cancel_flag=lambda: False,
                    on_pick=on_pick,
                    min_art_dimension=min_art_dimension,
                    album_match_threshold=album_match_threshold,
                    album_mbid=album_mbid,
                )

                if img_raw and source_used:
                    _audit(f"✓ Selected from {source_used}")
                    _log("")

                    if dry_run:
                        _log(f"[Dry Run] Would apply artwork from {source_used}")
                        _log(f"[Dry Run] Would embed at {embed_size}×{embed_size}")
                        _log(f"[Dry Run] Purge={'yes' if purge else 'no'}")
                        processed += len(names)
                    else:
                        _log(f"Artwork retrieved from {source_used}")

                        def _on_progress(i: int) -> None:
                            progress_callback(
                                processed=examined + i,
                                total=total_files,
                                display_text=(
                                    f"Processed {examined + i}/{total_files} files"
                                ),
                            )

                        success_flag = apply_artwork(
                            path=folder,
                            files=names,
                            img_raw=img_raw,
                            mode="Update Artwork",
                            embed_size=embed_size,
                            purge=purge,
                            log=_log,
                            cancel_flag=lambda: False,
                            on_file_progress=_on_progress,
                        )
                        processed += len(names) if success_flag else 0
                    sources.append(source_used)
                else:
                    _audit("✗ No artwork found from any source")
                    if multi:
                        skipped += len(names)
            except Exception as exc:  # noqa: BLE001 - per-folder boundary
                if not multi:
                    # A flat run keeps its whole-call failure contract: the
                    # caller sees one failure report, not a partial one.
                    raise
                mapped = map_to_audio_error(
                    exc, context={"operation": "art_sync_folder"}
                )
                _log(f"[SKIP FOLDER] {label}: {user_message_for(mapped)}")
                errors += 1
                skipped += len(names)
            examined += len(names)

        elapsed = time.monotonic() - start
        return ArtSyncReport(
            success=bool(sources),
            source=", ".join(dict.fromkeys(sources)) if sources else None,
            total_files=total_files,
            processed=processed,
            skipped=skipped,
            errors=errors,
            duration_secs=elapsed,
            log_entries=log_entries,
            selection_audit="\n".join(selection_audit_lines),
            folders=folders_done,
        )
    except Exception as exc:  # noqa: BLE001 - boundary returns a report
        mapped = map_to_audio_error(
            exc, context={"operation": "art_sync_resolve_and_apply"}
        )
        logger.error(
            "[%s] art_sync_resolve_and_apply: %s",
            type(mapped).__name__,
            mapped.message,
        )
        logger.debug("Artwork pipeline failure detail", exc_info=True)
        _log(f"Error: {user_message_for(mapped)}")
        return ArtSyncReport(
            success=False,
            source=None,
            total_files=0,
            processed=0,
            skipped=0,
            errors=1,
            duration_secs=time.monotonic() - start,
            log_entries=log_entries,
        )
