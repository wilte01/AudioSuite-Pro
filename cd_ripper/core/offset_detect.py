"""offset_detect.py — measure a drive's read offset against the AccurateRip DB.

Changed in 3.8.0: Frame450CRC grading for v2-submitted AccurateRip entries
and bounded read retries with backoff and a reopened handle on a transient
SCSI error.

The read offset is discovered empirically from the disc in the drive: read
each non-last track once with generous context on both sides, then sweep
every candidate frame shift and score how many track windows match the
AccurateRip database.  The primary submitted CRC is v1 or v2 depending on
the submitting ripper: v1 submissions are scored in O(1) per candidate via
modular prefix sums (exact production skip semantics), while entries whose
submitted CRC is v2 are graded with the database's Frame450CRC over the
single sector at frame 450 of the candidate-aligned window.  The winning
shift is then confirmed with the REAL ``compute_track_checksums`` +
``verify_track`` across every track before it is reported.

The margin reads intentionally avoid the lead-out: the final track reads
with a 16-sector lookback but no lookahead (drives refuse reads past the
end of the disc), which still leaves enough raw context to grade every
candidate shift since the offset never exceeds one sector. With a
multi-track disc the sweep is unanimous across the graded tracks before the
confirm phase runs; a candidate that is not unanimous is discarded and
nothing is persisted. Requires a live CD in the drive and a reachable
AccurateRip DB.
"""

from __future__ import annotations

import ctypes
import logging
import time
from collections.abc import Callable, Sequence
from typing import TypeAlias

import numpy as np
import numpy.typing as npt

from audio_suite_shared.exceptions import AudioIOError, AudioSuiteError
from cd_ripper.core.accuraterip import (
    EDGE_SKIP_FRAMES,
    FIRST_TRACK_SKIP_FRAMES,
    FRAMES_PER_SECTOR,
    AccurateRipClient,
    DBEntry,
    LookupFound,
    LookupNotFound,
    LookupOffline,
    VerificationStatus,
    compute_disc_ids,
    compute_track_checksums,
    verify_track,
)
from cd_ripper.core.drive_handler import (
    SECTOR_SIZE,
    _open_device,
    _read_cd_scsi,
    read_toc,
)
from cd_ripper.core.read_offset import (
    TrackReadLayout,
    aligned_track_pcm,
    compute_track_read_layout,
    pad_tail_shortfall,
    set_read_offset_frames,
)

logger = logging.getLogger(__name__)
MASK32 = 0xFFFFFFFF
MARGIN_SECTORS = 16
SEARCH_BAND_FRAMES = FRAMES_PER_SECTOR
FRAME450_START = 450 * FRAMES_PER_SECTOR
_READ_ATTEMPTS = 4
_READ_RETRY_DELAY_SECONDS = 0.75

_GradedRead: TypeAlias = tuple[
    int,
    int,
    npt.NDArray[np.uint64],
    npt.NDArray[np.uint64],
    int,
    int,
    int,
    dict[int, int],
]


def _read_raw_range(drive_letter: str, lba: int, count: int) -> bytes | None:
    """Single-pass, unverified raw READ CD of ``count`` sectors from ``lba``.

    A transient device error (seen live as Win32 error 1117) is retried with
    a short backoff and a reopened handle before the track is dropped.
    Returns ``None`` when the drive rejects the range (e.g. attempts to read
    past the lead-out), so callers can degrade gracefully.
    """
    handle: int | None = None
    try:
        handle = _open_device(drive_letter)
    except (AudioIOError, OSError, RuntimeError):
        return None
    try:
        out = bytearray()
        buf = ctypes.create_string_buffer(128 * SECTOR_SIZE)
        done = 0
        while done < count:
            c = min(128, count - done)
            attempt = 0
            while True:
                try:
                    assert handle is not None
                    _read_cd_scsi(handle, lba + done, c, buf, lambda _msg: None)
                    break
                except (AudioIOError, OSError, RuntimeError):
                    attempt += 1
                    if attempt >= _READ_ATTEMPTS:
                        raise
                    time.sleep(_READ_RETRY_DELAY_SECONDS * attempt)
                    closed = handle
                    handle = None
                    ctypes.windll.kernel32.CloseHandle(closed)
                    handle = _open_device(drive_letter)
            out += buf.raw[: c * SECTOR_SIZE]
            done += c
        return bytes(out)
    except (AudioIOError, OSError, RuntimeError) as exc:
        logger.warning(
            "Read-offset scan read at LBA %d (+%d sectors) failed: %s",
            lba,
            count,
            exc,
        )
        return None
    finally:
        if handle is not None:
            ctypes.windll.kernel32.CloseHandle(handle)


def _prefix_arrays(
    frames_bytes: bytes,
) -> tuple[npt.NDArray[np.uint64], npt.NDArray[np.uint64], int]:
    """Modular prefix sums for O(1) v1 evaluation.

    ``Pj[i] = sum_{k<i} (k*v[k] mod 2^32)`` and ``Pw[i] = sum_{k<i} v[k]``,
    both in uint64 so a long track's cumsum stays inside uint64; per-window
    reductions to mod 2^32 happen at evaluation time.
    """
    v: npt.NDArray[np.uint32] = np.frombuffer(frames_bytes, dtype="<u4")
    n = int(v.size)
    vu: npt.NDArray[np.uint64] = v.astype(np.uint64)
    j: npt.NDArray[np.uint64] = np.arange(n, dtype=np.uint64)
    pj: npt.NDArray[np.uint64] = np.empty(n + 1, dtype=np.uint64)
    pw: npt.NDArray[np.uint64] = np.empty(n + 1, dtype=np.uint64)
    pj[0] = 0
    pw[0] = 0
    pj[1:] = np.cumsum((j * vu) & np.uint64(MASK32), dtype=np.uint64)
    pw[1:] = np.cumsum(vu, dtype=np.uint64)
    return pj, pw, n


def _v1_fast(
    pj: npt.NDArray[np.uint64],
    pw: npt.NDArray[np.uint64],
    s: int,
    start_idx: int,
    end_idx: int,
) -> int:
    """Production v1 for the window ``E[s : s + frames_total]`` at shift ``s``.

    Mirrors the production checksum: hashed frame ``k`` of the read buffer
    contributes ``(k - s + 1) * v[k]`` (positions restart at 1 per track),
    so ``v1 = (Pj[b] - Pj[a]) - (s - 1) * (Pw[b] - Pw[a]) mod 2^32``.
    """
    a = s + start_idx
    b = s + end_idx
    dj = int(pj[b]) - int(pj[a])
    dw = (int(pw[b]) - int(pw[a])) & MASK32
    return (dj - ((s - 1) & MASK32) * dw) & MASK32


def _window_bounds(
    frames_total: int, track_number: int, track_count: int
) -> tuple[int, int]:
    """The checksum's hashed sub-window, matching the production semantics."""
    start = FIRST_TRACK_SKIP_FRAMES if track_number == 1 else 0
    end = frames_total - (EDGE_SKIP_FRAMES if track_number == track_count else 0)
    return start, max(end, 0)


def _db_crc_set(entries: Sequence[DBEntry], track_index: int) -> set[int]:
    """Primary submitted CRCs (v1 or v2) for one track position."""
    return {e.tracks[track_index].crc for e in entries if track_index < len(e.tracks)}


def _db_frame450_set(entries: Sequence[DBEntry], track_index: int) -> set[int]:
    """Frame450CRCs for one track position (empty when entries predate it)."""
    return {
        e.tracks[track_index].frame450_crc
        for e in entries
        if track_index < len(e.tracks) and e.tracks[track_index].frame450_crc
    }


def _frame450_values(raw: bytes, base: int) -> dict[int, int]:
    """Frame450CRC for every candidate offset in the search band.

    Each value is the AccurateRip v1 checksum of the single sector at frame
    450 of the candidate-aligned track window (positions restart at 1
    inside that sector), which is the database's Frame450CRC field.
    """
    frames: npt.NDArray[np.uint32] = np.frombuffer(raw, dtype="<u4")
    total = int(frames.size)
    positions: npt.NDArray[np.uint64] = np.arange(
        1, FRAMES_PER_SECTOR + 1, dtype=np.uint64
    )
    centre = base + FRAME450_START
    values: dict[int, int] = {}
    for candidate in range(-SEARCH_BAND_FRAMES, SEARCH_BAND_FRAMES + 1):
        start = centre + candidate
        if start < 0 or start + FRAMES_PER_SECTOR > total:
            continue
        window: npt.NDArray[np.uint64] = frames[
            start : start + FRAMES_PER_SECTOR
        ].astype(np.uint64)
        values[candidate] = int(np.sum(window * positions)) & MASK32
    return values


def detect_read_offset_frames(
    drive_letter: str,
    toc: Sequence[dict[str, int]],
    entries: Sequence[DBEntry],
    log_cb: Callable[[str], None],
) -> int | None:
    """Measure the drive's read offset (frames) against ``entries``.

    Reads each track once with 16-sector margin (no lead-out reads on the final
    track), sweeps every candidate frame shift in
    ``[-(sectors), +(sectors)]``, and requires a unanimous match across the
    evaluable tracks; the winner is re-confirmed with the production
    ``compute_track_checksums`` + ``verify_track`` on every track before being
    returned.

    Args:
        drive_letter: Bare drive letter (or 'D:' form).
        toc: Disc TOC from ``read_toc`` (track order and 1-based numbers).
        entries: AccurateRip ``DBEntry`` records for this disc.
        log_cb: Progress/log sink.

    Returns:
        The unanimous offset in whole frames, or ``None`` when no candidate
        is conclusive (ambiguous sweep or a confirmation failure) — callers
        must not persist anything.
    """
    track_count = len(toc)
    if track_count == 0:
        return None

    graded: list[_GradedRead] = []
    for idx, t in enumerate(toc):
        start_lba = t["start_lba"]
        sectors = t["sectors"]
        lookback = min(MARGIN_SECTORS, start_lba)
        lookahead = MARGIN_SECTORS if idx < track_count - 1 else 0
        ext = _read_raw_range(
            drive_letter, start_lba - lookback, lookback + sectors + lookahead
        )
        if ext is None:
            log_cb(f"[Offset] Track {t['number']:02d}: unreadable, skipped for grading")
            continue
        pj, pw, n_frames = _prefix_arrays(ext)
        frames_total = sectors * FRAMES_PER_SECTOR
        start_idx, end_idx = _window_bounds(frames_total, t["number"], track_count)
        base = lookback * FRAMES_PER_SECTOR
        graded.append(
            (
                idx,
                base,
                pj,
                pw,
                n_frames,
                start_idx,
                end_idx,
                _frame450_values(ext, base),
            )
        )

    if not graded:
        return None

    match_counts: dict[int, int] = {}
    eval_counts: dict[int, int] = {}
    for reader in graded:
        gidx, base, pj, pw, n_frames, start_idx, end_idx, crc450 = reader
        db_crcs = _db_crc_set(entries, gidx)
        db_450s = _db_frame450_set(entries, gidx)
        if not db_crcs and not db_450s:
            continue
        for candidate in range(-SEARCH_BAND_FRAMES, SEARCH_BAND_FRAMES + 1):
            s = base + candidate
            evaluated = False
            matched = False
            # v1 fast path: grade on the frames the checksum actually hashes.
            # The last track's final 2940 frames are skipped by AccurateRip,
            # so a candidate whose un-hashed tail spills past the read margin
            # is still fully comparable.
            if db_crcs and s >= 0 and s + end_idx <= n_frames:
                evaluated = True
                if _v1_fast(pj, pw, s, start_idx, end_idx) in db_crcs:
                    matched = True
            # Frame450CRC grades entries whose primary CRC was submitted as
            # v2 (the database stores one CRC per entry, with no version tag).
            if db_450s and candidate in crc450:
                evaluated = True
                if crc450[candidate] in db_450s:
                    matched = True
            if not evaluated:
                continue
            eval_counts[candidate] = eval_counts.get(candidate, 0) + 1
            if matched:
                match_counts[candidate] = match_counts.get(candidate, 0) + 1

    if not eval_counts:
        return None
    if max(match_counts.values(), default=0) == 0:
        log_cb("[Offset] no candidate checksum matched the database")
        return None
    best = max(eval_counts, key=lambda candidate: match_counts.get(candidate, 0))
    if match_counts.get(best, 0) < eval_counts[best]:
        log_cb(
            f"[Offset] no unanimous candidate (best {best:+d}: "
            f"{match_counts.get(best, 0)}/{eval_counts[best]} graded tracks)"
        )
        return None
    log_cb(f"[Offset] candidate {best:+d} frames unanimous across graded tracks")

    return _confirm_with_production(drive_letter, toc, entries, best, log_cb)


def _confirm_with_production(
    drive_letter: str,
    toc: Sequence[dict[str, int]],
    entries: Sequence[DBEntry],
    offset_frames: int,
    log_cb: Callable[[str], None],
) -> int | None:
    """Re-verify ``offset_frames`` with the real checksum pipeline on every
    readable track, skipping tracks the drive cannot read and requiring at
    least one verified track.
    """
    track_count = len(toc)
    verified = 0
    for idx, t in enumerate(toc):
        layout: TrackReadLayout = compute_track_read_layout(
            t["start_lba"], t["sectors"], offset_frames, idx == track_count - 1
        )
        ext = _read_raw_range(drive_letter, layout.read_start_lba, layout.read_sectors)
        if ext is None or len(ext) <= layout.skip_bytes:
            log_cb(
                f"[Offset] Track {t['number']:02d}: unreadable, confirmation skipped"
            )
            continue
        pcm = aligned_track_pcm(ext, layout, t["sectors"])
        # Pad a short final-track window to nominal length: the checksum's
        # skip boundary derives from the PCM length, and the padding lies
        # inside the never-hashed 2940-frame skip.
        pcm = pad_tail_shortfall(pcm, layout, t["sectors"])
        sums = compute_track_checksums(pcm, t["number"], track_count)
        status = verify_track(sums, entries, idx)
        log_cb(
            f"[Offset] Track {t['number']:02d}: v1={sums.crc1:08x} "
            f"v2={sums.crc2:08x} -> {status.value}"
        )
        if status is not VerificationStatus.VERIFIED:
            return None
        verified += 1
    return offset_frames if verified else None


# ── Shared detection pipeline (CLI + GUI) ──────────────────────────────────


class ReadOffsetDetectionError(AudioSuiteError):
    """A read-offset detection attempt failed with a user-readable cause.

    Raised by ``run_read_offset_detection`` for every expected failure:
    no TOC, the disc missing from the AccurateRip database, the network
    lookup failing, or no unanimous offset being confirmable. Nothing is
    persisted when it is raised.
    """


def run_read_offset_detection(drive_letter: str, log_cb: Callable[[str], None]) -> int:
    """Measure and persist a drive's read offset against the live database.

    Single source of truth for both the ``cd-rip --detect-read-offset``
    CLI command and the GUI's Detect Read Offset button: reads the TOC,
    resolves the disc's AccurateRip database records, sweeps for the
    offset, re-confirms every track with the production checksum pipeline,
    and persists the result for the drive in the shared suite config.

    Args:
        drive_letter: Drive specifier ('E', 'E:', 'E:\\' are all accepted
            and normalised to the bare letter).
        log_cb: Progress/log sink for TOC and per-track messages.

    Returns:
        The measured offset in whole frames.

    Raises:
        ReadOffsetDetectionError: The disc has no usable AccurateRip
            records, or no unanimous offset could be confirmed. Nothing
            is persisted in that case.
        AudioIOError: The drive could not be opened or the disc could
            not be read (e.g. no disc inserted).
    """
    drive = drive_letter.rstrip("/\\").rstrip(":")
    toc = read_toc(drive, log_cb)
    leadout_lba = toc[-1]["start_lba"] + toc[-1]["sectors"]
    disc_ids = compute_disc_ids([entry["start_lba"] for entry in toc], leadout_lba)
    log_cb(f"[Offset] disc id {disc_ids.disc_id1:08x} at {disc_ids.accuraterip_path}")

    found = AccurateRipClient().resolve(disc_ids.accuraterip_path)
    if isinstance(found, (LookupNotFound, LookupOffline)):
        raise ReadOffsetDetectionError(f"AccurateRip lookup failed: {found.reason}")
    assert isinstance(found, LookupFound)
    log_cb(f"[Offset] {len(found.entries)} database record(s)")

    offset = detect_read_offset_frames(drive, toc, found.entries, log_cb)
    if offset is None:
        raise ReadOffsetDetectionError(
            "could not determine a unanimous read offset for this disc"
        )
    set_read_offset_frames(drive, offset)
    return offset
