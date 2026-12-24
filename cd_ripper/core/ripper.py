"""
core/ripper.py  –  CD audio extraction for Windows via SCSI Pass-Through.

Uses IOCTL_SCSI_PASS_THROUGH_DIRECT with the MMC "READ CD" command (0xBE)
to read raw CDDA sectors. This is the method used by modern rippers on
Windows 10/11 where IOCTL_CDROM_RAW_READ is restricted.

This module re-exports all public names from its sub-modules for backward
compatibility.  See the individual sub-modules for implementation details:

    drive_handler      –  Low-level device control (TOC, SCSI, spin-down)
    track_processor    –  Read verification, C2 diagnostics, extraction
    metadata_resolver  –  Format definitions, FFmpeg probing, metadata
    encoding_pipeline  –  Per-track RipTask orchestration
    accuraterip        –  AccurateRip disc IDs, checksums, database client

Changed in 1.2.0: re-exports the new verification surface
(``DBMatch``, ``match_track``, ``VerificationMethod``,
``describe_verification``, ``TrackVerification``).
Changed in 1.4.0: a session always signals completion (an unhandled
``AudioIOError`` used to kill the thread and hang the CLI forever), records a
fatal TOC/drive error for the caller, and treats a failed spin-down as
non-fatal.
Changed in 3.3.1: the track loop honours the shared stop signal.
Changed in 3.8.0: adds read modes, CTDB lookup, HTOA archival, test-and-copy
staging and the EAC-style rip log (WP-9), and ``is_running`` for the Rip tab's
event-pump poller (D53).
"""

import dataclasses
import logging as _logging
import os
import shutil
import tempfile
import threading
from collections.abc import Callable
from typing import Any, cast

from audio_suite_shared.cue_generator import (
    CueFileSpec,
    TrackSpec,
    build_cue,
    write_cue,
)
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.run_stop import stop_requested, stopped_note

# ── Re-exports from accuraterip ────────────────────────────────────────────
from cd_ripper.core.accuraterip import (  # noqa: F401
    ACCURATERIP_URL,
    DEFAULT_TIMEOUT_SECS,
    EDGE_SKIP_FRAMES,
    FRAMES_PER_SECTOR,
    AccurateRipClient,
    DBEntry,
    DBMatch,
    DBTrackEntry,
    DiscIds,
    LookupFound,
    LookupNotFound,
    LookupOffline,
    LookupResult,
    TrackChecksums,
    VerificationMethod,
    VerificationStatus,
    compute_disc_ids,
    compute_track_checksums,
    describe_verification,
    match_track,
    parse_db_entry,
    parse_db_payload,
    verify_track,
    with_gap_window,
)

# ── Re-exports from ctdb ──────────────────────────────────────────────────
from cd_ripper.core.ctdb import (  # noqa: F401
    CTDB_LOOKUP_URL,
    CtdbClient,
    CtdbEntry,
    CtdbFound,
    CtdbLookupResult,
    CtdbNotFound,
    CtdbOffline,
    CtdbStatus,
    CtdbTrackOutcome,
    build_ctdb_toc,
    compute_disc_crc,
    compute_track_crc,
    evaluate_track,
    lookup_ctdb,
    parse_ctdb_xml,
)

# ── Re-exports from drive_handler ─────────────────────────────────────────
from cd_ripper.core.drive_handler import (  # noqa: F401
    _CDROM_TOC,
    C2_FLAG_BYTES_PER_SECTOR,
    INVALID_HANDLE_VALUE,
    SCSI_PASS_THROUGH_DIRECT,
    SECTOR_SIZE,
    _bytes_per_sector,
    _msf_to_lba,
    _open_device,
    _read_cd_scsi,
    build_read_cd_cdb,
    build_read_toc_cdb,
    read_cdtext,
    read_full_toc,
    read_htoa_pcm,
    read_toc,
    spin_down_drive,
)

# ── Re-exports from encoding_pipeline ─────────────────────────────────────
from cd_ripper.core.encoding_pipeline import RipTask  # noqa: F401

# ── Re-exports from metadata_resolver ─────────────────────────────────────
from cd_ripper.core.metadata_resolver import (  # noqa: F401
    FLAC_QUALITY_ARGS,
    FORMAT_OPTIONS,
    M4A_QUALITY_ARGS,
    MP3_QUALITY_ARGS,
    OGG_QUALITY_ARGS,
    OPUS_QUALITY_ARGS,
    _build_metadata_args,
    _run_ffmpeg_streaming,
    _safe_filename,
    get_quality_options,
    probe_ffmpeg,
)

# ── Re-exports from offset_detect ─────────────────────────────────────────
from cd_ripper.core.offset_detect import (  # noqa: F401
    ReadOffsetDetectionError,
    detect_read_offset_frames,
    run_read_offset_detection,
)

# ── Re-exports from read_offset ───────────────────────────────────────────
from cd_ripper.core.read_offset import (  # noqa: F401
    READ_OFFSET_CONFIG_KEY,
    TrackReadLayout,
    aligned_track_pcm,
    compute_track_read_layout,
    get_read_offset_frames,
    pad_tail_shortfall,
    set_read_offset_frames,
)

# ── Re-exports from rip_log ───────────────────────────────────────────────
from cd_ripper.core.rip_log import (  # noqa: F401
    RipLogRecord,
    TrackLogEntry,
    format_eac_log,
    write_rip_log,
)

# ── Re-exports from toc_parser ────────────────────────────────────────────
from cd_ripper.core.toc_parser import (  # noqa: F401
    CdText,
    CdTextTrack,
    parse_cdtext_packs,
    parse_full_toc,
)

# ── Re-exports from track_processor ───────────────────────────────────────
from cd_ripper.core.track_processor import (  # noqa: F401
    HtoaResult,
    ReadMode,
    ReadStatistics,
    RipVerificationConfig,
    RipVerificationMode,
    TrackVerification,
    UnresolvedSectorError,
    VerificationPlan,
    _read_verified_chunk,
    _resolve_by_majority,
    diagnose_c2_reliability,
    extract_htoa,
    extract_track_scsi,
    read_track_pcm,
    read_wav_pcm,
    verify_extracted_track,
    write_pcm_wav,
)

__all__ = [
    "ACCURATERIP_URL",
    "CTDB_LOOKUP_URL",
    "C2_FLAG_BYTES_PER_SECTOR",
    "CtdbClient",
    "CtdbEntry",
    "CtdbFound",
    "CtdbNotFound",
    "CtdbOffline",
    "CtdbStatus",
    "CtdbTrackOutcome",
    "HtoaResult",
    "ReadMode",
    "ReadStatistics",
    "RipLogRecord",
    "TrackLogEntry",
    "DBEntry",
    "DBMatch",
    "DBTrackEntry",
    "DEFAULT_TIMEOUT_SECS",
    "DiscIds",
    "EDGE_SKIP_FRAMES",
    "FLAC_QUALITY_ARGS",
    "FORMAT_OPTIONS",
    "FRAMES_PER_SECTOR",
    "INVALID_HANDLE_VALUE",
    "AccurateRipClient",
    "LookupFound",
    "LookupNotFound",
    "LookupOffline",
    "LookupResult",
    "M4A_QUALITY_ARGS",
    "MP3_QUALITY_ARGS",
    "OGG_QUALITY_ARGS",
    "OPUS_QUALITY_ARGS",
    "RipSession",
    "RipTask",
    "RipVerificationConfig",
    "RipVerificationMode",
    "READ_OFFSET_CONFIG_KEY",
    "ReadOffsetDetectionError",
    "SCSI_PASS_THROUGH_DIRECT",
    "SECTOR_SIZE",
    "TrackChecksums",
    "TrackReadLayout",
    "TrackVerification",
    "UnresolvedSectorError",
    "VerificationMethod",
    "VerificationPlan",
    "VerificationStatus",
    "_CDROM_TOC",
    "_build_metadata_args",
    "_bytes_per_sector",
    "_msf_to_lba",
    "_open_device",
    "_read_cd_scsi",
    "_read_verified_chunk",
    "_resolve_by_majority",
    "_safe_filename",
    "aligned_track_pcm",
    "build_ctdb_toc",
    "build_read_cd_cdb",
    "build_read_toc_cdb",
    "compute_disc_crc",
    "compute_disc_ids",
    "compute_track_crc",
    "compute_track_checksums",
    "compute_track_read_layout",
    "describe_verification",
    "detect_read_offset_frames",
    "diagnose_c2_reliability",
    "evaluate_track",
    "extract_htoa",
    "extract_track_scsi",
    "format_eac_log",
    "get_quality_options",
    "get_read_offset_frames",
    "lookup_ctdb",
    "match_track",
    "pad_tail_shortfall",
    "parse_cdtext_packs",
    "parse_ctdb_xml",
    "parse_db_entry",
    "parse_db_payload",
    "parse_full_toc",
    "probe_ffmpeg",
    "read_cdtext",
    "read_full_toc",
    "read_htoa_pcm",
    "read_toc",
    "read_track_pcm",
    "read_wav_pcm",
    "run_read_offset_detection",
    "set_read_offset_frames",
    "spin_down_drive",
    "verify_extracted_track",
    "verify_track",
    "with_gap_window",
    "write_pcm_wav",
    "write_rip_log",
]

# ── RipSession (orchestration) ─────────────────────────────────────────────


class RipSession:
    """CD ripping session for multiple tracks."""

    def __init__(
        self,
        drive: str,
        tracks: list[dict[str, Any]],
        out_dir: str,
        fmt: str,
        quality_args: list[str] | None,
        progress_cb: Callable[[int, int, str], None],
        track_done_cb: Callable[[int, bool, str, str], None],
        session_done_cb: Callable[[], None],
        ffmpeg_path: str = "ffmpeg",
        log_cb: Callable[[str], None] | None = None,
        write_cue: bool = False,
        verification_config: RipVerificationConfig | None = None,
        verify_mode: str | RipVerificationMode = "off",
        read_mode: str | ReadMode | None = None,
        read_attempts: int | None = None,
        test_and_copy: bool = False,
        enable_htoa: bool = True,
        ctdb_client: CtdbClient | None = None,
        cdtext_summary: str = "none",
    ) -> None:
        self.drive = drive
        self.tracks = tracks
        self.out_dir = out_dir
        # FORMAT_OPTIONS is keyed by display name ('WAV', 'Opus') while the
        # CLI passes lowercase values ('wav', 'opus'). Resolve to the
        # canonical key so the codec_args default and the RipTask extension
        # lookup never KeyError on a valid format.
        self.fmt = next(
            (key for key in FORMAT_OPTIONS if key.lower() == fmt.lower()), fmt
        )
        # FORMAT_OPTIONS values are always list[str]; cast keeps the union honest.
        self.codec_args = (
            quality_args
            if quality_args
            else cast(list[str], FORMAT_OPTIONS[self.fmt]["codec_args"])
        )
        self.progress_cb = progress_cb
        self.track_done_cb = track_done_cb
        self.session_done_cb = session_done_cb
        self.ffmpeg = ffmpeg_path
        self.log_cb = log_cb or (lambda msg: None)
        self.write_cue = write_cue
        base_config = verification_config or RipVerificationConfig()
        stored_offset = get_read_offset_frames(self.drive)
        if stored_offset and base_config.read_offset_frames == 0:
            self.log_cb(
                f"[Offset] drive read offset {stored_offset:+d} frame(s) "
                "applied from shared config"
            )
            base_config = dataclasses.replace(
                base_config, read_offset_frames=stored_offset
            )
        overrides: dict[str, Any] = {}
        if read_mode is not None:
            overrides["read_mode"] = read_mode
        if read_attempts is not None:
            overrides["read_attempts"] = read_attempts
        if overrides:
            base_config = dataclasses.replace(base_config, **overrides)
        self.verification_config = base_config
        if isinstance(verify_mode, RipVerificationMode):
            self.verify_mode = verify_mode
        else:
            self.verify_mode = RipVerificationMode(str(verify_mode or "off"))
        self.test_and_copy = test_and_copy
        if self.test_and_copy and self.verify_mode is RipVerificationMode.OFF:
            self.verify_mode = RipVerificationMode.TWICE
            self.log_cb("[Verify] Test and copy requires verification; using rip-twice")
        self.enable_htoa = enable_htoa
        self._ctdb_client = ctdb_client
        self.htoa_result = HtoaResult("none")
        self.cdtext_summary = cdtext_summary or "none"
        self._cancelled = False
        self._current_task: RipTask | None = None
        self._thread: threading.Thread | None = None
        #: Set when the session could not run at all (no disc, unreadable
        #: drive, missing FFmpeg).  The CLI turns this into a non-zero exit so
        #: an empty rip is never reported as success.
        self.fatal_error: str | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def is_running(self) -> bool:
        """Whether the session's worker thread is still running."""
        return self._thread is not None and self._thread.is_alive()

    def cancel(self) -> None:
        self._cancelled = True
        if self._current_task:
            self._current_task.cancel()

    def _run(self) -> None:
        """Thread entry point: always signals completion, even on failure."""
        try:
            self._run_session()
        except Exception as exc:  # noqa: BLE001 - a dead thread would hang the CLI
            _logging.getLogger(__name__).error(
                "Rip session failed for drive %s: %s", self.drive, exc, exc_info=True
            )
            self.fatal_error = str(exc) or type(exc).__name__
            self.log_cb(f"[ERROR] Rip session failed: {self.fatal_error}")
        finally:
            self.session_done_cb()

    def _run_session(self) -> None:
        os.makedirs(self.out_dir, exist_ok=True)
        info = probe_ffmpeg(self.ffmpeg)
        self.log_cb(f"FFmpeg version : {info['version']}")
        self.log_cb("Extraction     : Win32 SCSI Pass-Through (READ CD 0xBE)")
        self.log_cb("\u2500" * 60)

        drive_letter = self.drive.rstrip("/\\").rstrip(":")
        try:
            toc = read_toc(drive_letter, self.log_cb)
        except (OSError, RuntimeError, AudioSuiteError) as e:
            # A missing disc or an unavailable drive is an expected outcome,
            # not a crash: log the message without a traceback, and let the
            # session finish so the caller reports "failed", never hangs.
            _logging.getLogger(__name__).warning(
                "TOC read failed for drive %s: %s", self.drive, e
            )
            self.log_cb(f"TOC read failed: {e}")
            self.fatal_error = str(e) or type(e).__name__
            toc = []

        if toc:
            try:
                full_toc = read_full_toc(drive_letter, self.log_cb)
            except (OSError, RuntimeError, AudioSuiteError, ValueError) as exc:
                _logging.getLogger(__name__).debug("Full TOC read skipped: %s", exc)
                full_toc = []
            if full_toc:
                toc = full_toc

        toc_map = {e["number"]: e for e in toc}
        verification_plan = self._build_verification_plan(toc)

        done_paths: list[tuple[int, str]] = []
        track_log: dict[int, TrackLogEntry] = {}
        for track in self.tracks:
            num = int(track["number"])
            track_log[num] = TrackLogEntry(
                number=num, title=str(track.get("title", ""))
            )

        def _track_done_wrap(num: int, ok: bool, path: str, msg: str) -> None:
            entry = track_log.setdefault(num, TrackLogEntry(number=num))
            entry.status = "OK" if ok else "Failed"
            entry.output = path if ok else ""
            if ok:
                entry.verification = msg or entry.verification
            else:
                entry.error = msg
            if ok and path:
                done_paths.append((num, path))
            self.track_done_cb(num, ok, path, msg)

        if toc and self.enable_htoa:
            first = toc[0]
            pregap_sectors = int(first.get("pregap_sectors", 150))
            pregap_start = int(
                first.get(
                    "pregap_start_lba",
                    int(first.get("start_lba", 0)) - pregap_sectors,
                )
            )
            self.htoa_result = extract_htoa(
                drive_letter,
                self._htoa_target_dir(),
                self.log_cb,
                pregap_sectors=pregap_sectors,
                pregap_start_lba=pregap_start,
            )
        else:
            self.htoa_result = HtoaResult("none")

        if self.test_and_copy:
            self._run_test_and_copy(
                drive_letter,
                toc_map,
                verification_plan,
                _track_done_wrap,
                track_log,
            )
        else:
            for index, track in enumerate(self.tracks):
                if self._cancelled:
                    break
                if stop_requested():
                    self.log_cb(
                        stopped_note(len(self.tracks) - index, "track").rstrip()
                    )
                    break
                toc_entry = toc_map.get(track["number"])
                if not toc_entry:
                    self.log_cb(f"[WARN] No TOC entry for track {track['number']}")
                    _track_done_wrap(track["number"], False, "", "No TOC entry found")
                    continue
                task = RipTask(
                    drive=self.drive,
                    track=track,
                    toc_entry=toc_entry,
                    out_dir=self.out_dir,
                    fmt=self.fmt,
                    codec_args=self.codec_args,
                    progress_cb=self.progress_cb,
                    done_cb=_track_done_wrap,
                    ffmpeg_path=self.ffmpeg,
                    log_cb=self.log_cb,
                    verification_config=self.verification_config,
                    verification=verification_plan,
                )
                self._current_task = task
                task.run()
                self._merge_task_log(track_log, task)
        # Spin down the drive now ripping is complete.
        # Best-effort: a spin-down failure must not abort the session, but it
        # must never be silently swallowed -- we log it at WARNING level.
        try:
            spin_down_drive(self.drive.rstrip("/\\").rstrip(":"), self.log_cb)
        except (OSError, RuntimeError, AudioSuiteError) as _sd_exc:
            # AudioIOError is an AudioSuiteError, not an OSError: a drive that
            # has already gone away (or never opened) must not fail the
            # session after the tracks were reported.
            _logging.getLogger(__name__).warning(
                "Drive spin-down failed after rip (non-fatal): %s", _sd_exc
            )
        if self.write_cue and done_paths:
            self._write_rip_cue(done_paths)
        self._write_session_log(toc, verification_plan, track_log)

    def _htoa_target_dir(self) -> str:
        """Return the album folder where ``HTOA.wav`` belongs."""
        if not self.tracks:
            return self.out_dir
        t = self.tracks[0]
        track_artist = _safe_filename(t.get("artist", ""))
        album_artist = _safe_filename(t.get("album_artist", "")) or track_artist
        album = _safe_filename(t.get("album", "Unknown Album"))
        year = _safe_filename(t.get("year", ""))
        album_folder = f"[{year}] {album}" if year else album
        return os.path.join(
            self.out_dir, album_artist or "Unknown Artist", album_folder
        )

    @staticmethod
    def _merge_task_log(track_log: dict[int, TrackLogEntry], task: RipTask) -> None:
        track = getattr(task, "track", None) or {}
        number = track.get("number") if isinstance(track, dict) else None
        if number is None:
            return
        num = int(number)
        entry = track_log.setdefault(num, TrackLogEntry(number=num))
        stats = getattr(task, "stats", None)
        if stats is not None:
            entry.reads = stats.reads
            entry.retries = stats.retries
            entry.c2_errors = stats.c2_errors
            entry.scsi_errors = stats.scsi_errors
        label = getattr(task, "verification_label", "")
        if label:
            entry.verification = label
        outcome = getattr(task, "verification_outcome", None)
        if outcome is not None and getattr(outcome, "ctdb", None) is not None:
            entry.ctdb = outcome.ctdb.label

    def _run_test_and_copy(
        self,
        drive_letter: str,
        toc_map: dict[int, dict[str, int]],
        verification_plan: VerificationPlan,
        track_done_cb: Callable[[int, bool, str, str], None],
        track_log: dict[int, TrackLogEntry],
    ) -> None:
        """Extract and verify every track first, then encode only passes."""
        tmp_root = tempfile.mkdtemp(prefix="cd_ripper_test_copy_")
        staged: list[tuple[dict[str, Any], RipTask, str]] = []
        try:
            for index, track in enumerate(self.tracks):
                if self._cancelled:
                    break
                if stop_requested():
                    self.log_cb(
                        stopped_note(len(self.tracks) - index, "track").rstrip()
                    )
                    break
                num = int(track["number"])
                toc_entry = toc_map.get(num)
                if not toc_entry:
                    self.log_cb(f"[WARN] No TOC entry for track {num}")
                    track_done_cb(num, False, "", "No TOC entry found")
                    continue
                stage_path = os.path.join(tmp_root, f"track_{num:02d}.wav")
                result: dict[str, Any] = {"ok": False, "msg": "Cancelled"}

                def _stage_done(
                    _n: int,
                    ok: bool,
                    _path: str,
                    msg: str,
                    captured: dict[str, Any] = result,
                ) -> None:
                    captured["ok"] = ok
                    captured["msg"] = msg

                stage_task = RipTask(
                    drive=self.drive,
                    track=track,
                    toc_entry=toc_entry,
                    out_dir=self.out_dir,
                    fmt=self.fmt,
                    codec_args=self.codec_args,
                    progress_cb=self.progress_cb,
                    done_cb=_stage_done,
                    ffmpeg_path=self.ffmpeg,
                    log_cb=self.log_cb,
                    verification_config=self.verification_config,
                    verification=verification_plan,
                    stage_only=True,
                    staged_wav_path=stage_path,
                )
                self._current_task = stage_task
                stage_task.run()
                self._merge_task_log(track_log, stage_task)
                if result["ok"] and not self._cancelled and os.path.exists(stage_path):
                    staged.append((track, stage_task, stage_path))
                else:
                    track_done_cb(num, False, "", str(result["msg"]))

            for track, stage_task, stage_path in staged:
                if self._cancelled or stop_requested():
                    break

                task = RipTask(
                    drive=self.drive,
                    track=track,
                    toc_entry=toc_map[int(track["number"])],
                    out_dir=self.out_dir,
                    fmt=self.fmt,
                    codec_args=self.codec_args,
                    progress_cb=self.progress_cb,
                    done_cb=track_done_cb,
                    ffmpeg_path=self.ffmpeg,
                    log_cb=self.log_cb,
                    verification_config=self.verification_config,
                    verification=verification_plan,
                    staged_wav_path=stage_path,
                )
                task.verification_label = stage_task.verification_label
                task.verification_outcome = stage_task.verification_outcome
                task.stats = stage_task.stats
                self._current_task = task
                task.run()
                self._merge_task_log(track_log, task)
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

    def _write_session_log(
        self,
        toc: list[dict[str, int]],
        plan: VerificationPlan,
        track_log: dict[int, TrackLogEntry],
    ) -> None:
        """Write the EAC-style rip log into the output folder."""
        ar_summary = "not looked up"
        if isinstance(plan.lookup, LookupFound):
            ar_summary = f"{len(plan.lookup.entries)} record(s)"
        elif isinstance(plan.lookup, LookupNotFound):
            ar_summary = f"not found ({plan.lookup.reason})"
        elif isinstance(plan.lookup, LookupOffline):
            ar_summary = f"offline ({plan.lookup.reason})"
        ctdb_summary = "not looked up"
        if isinstance(plan.ctdb_lookup, CtdbFound):
            ctdb_summary = f"{len(plan.ctdb_lookup.entries)} entry(ies)"
        elif isinstance(plan.ctdb_lookup, CtdbNotFound):
            ctdb_summary = f"not found ({plan.ctdb_lookup.reason})"
        elif isinstance(plan.ctdb_lookup, CtdbOffline):
            ctdb_summary = f"offline ({plan.ctdb_lookup.reason})"
        read_mode = self.verification_config.read_mode
        record = RipLogRecord(
            drive=self.drive,
            toc=list(toc),
            htoa_status=self.htoa_result.status,
            htoa_sectors=self.htoa_result.sectors,
            cdtext_summary=self.cdtext_summary,
            read_mode=read_mode.value
            if isinstance(read_mode, ReadMode)
            else str(read_mode),
            read_attempts=self.verification_config.read_attempts,
            test_and_copy=self.test_and_copy,
            accurate_rip_summary=ar_summary,
            ctdb_summary=ctdb_summary,
            tracks=[track_log[k] for k in sorted(track_log)],
        )
        path = os.path.join(self.out_dir, "rip.log")
        if write_rip_log(path, record):
            self.log_cb(f"Rip log written: {path}")

    def _build_verification_plan(self, toc: list[dict[str, int]]) -> VerificationPlan:
        """Resolve the disc-level verification plan once per session.

        For ACCURATERIP the disc IDs are computed from the TOC and looked up
        in a single network call reused by every track. Lookup failures
        degrade to OFFLINE so ripping still proceeds; only a found but
        mismatching record blocks a write.
        """
        if self.verify_mode is RipVerificationMode.OFF or not toc:
            return VerificationPlan(mode=self.verify_mode, toc=tuple(toc))
        if self.verify_mode is RipVerificationMode.TWICE:
            return VerificationPlan(mode=self.verify_mode, toc=tuple(toc))

        starts = [entry["start_lba"] for entry in toc]
        leadout = toc[-1]["start_lba"] + toc[-1]["sectors"]
        try:
            disc_ids = compute_disc_ids(starts, leadout)
        except ValueError as exc:
            self.log_cb(f"[Verify] AccurateRip disc ID failed: {exc}")
            return VerificationPlan(
                mode=self.verify_mode,
                lookup=LookupOffline(reason=f"disc ID: {exc}"),
                toc=tuple(toc),
            )
        self.log_cb(
            f"[Verify] Disc ID ({disc_ids.track_count} tracks): "
            f"{disc_ids.disc_id1:08X} / {disc_ids.disc_id2:08X} / "
            f"CDDB {disc_ids.cddb_id:08X}"
        )
        try:
            lookup = AccurateRipClient().resolve(disc_ids.accuraterip_path)
        except Exception as exc:  # never crash a rip on a lookup bug
            _logging.getLogger(__name__).error(
                "AccurateRip lookup raised unexpectedly: %s", exc, exc_info=True
            )
            lookup = LookupOffline(reason=f"lookup error: {exc}")
        if isinstance(lookup, LookupFound):
            self.log_cb(
                f"[Verify] AccurateRip: {len(lookup.entries)} record(s) for this disc"
            )
        elif isinstance(lookup, LookupNotFound):
            self.log_cb(f"[Verify] AccurateRip: {lookup.reason}")
        else:
            reason = lookup.reason if isinstance(lookup, LookupOffline) else str(lookup)
            self.log_cb(f"[Verify] AccurateRip: offline \u2014 {reason}")
        ctdb_lookup = lookup_ctdb(toc, self._ctdb_client)
        if isinstance(ctdb_lookup, CtdbFound):
            self.log_cb(
                f"[Verify] CTDB: {len(ctdb_lookup.entries)} entry(ies) for this disc"
            )
        elif isinstance(ctdb_lookup, CtdbNotFound):
            self.log_cb(f"[Verify] CTDB: {ctdb_lookup.reason}")
        else:
            self.log_cb(f"[Verify] CTDB: offline \u2014 {ctdb_lookup.reason}")
        return VerificationPlan(
            mode=self.verify_mode,
            lookup=lookup,
            toc=tuple(toc),
            ctdb_lookup=ctdb_lookup,
        )

    def _write_rip_cue(self, done_paths: list[tuple[int, str]]) -> None:
        """Write one .cue sheet per album folder once all tracks succeeded.

        A track-per-file rip emits **one** ``FILE`` block per encoded track,
        each holding that track's single ``TRACK`` at ``INDEX 01 00:00:00``.
        That is the only structure a cue-aware player can resolve for this
        layout: a sheet with one ``FILE`` naming every track, all at offset
        zero, describes a single continuous image the rip never produced.

        Args:
            done_paths: ``(track_number, output_path)`` pairs for tracks whose
                encode finished successfully and produced a file.
        """
        track_by_number = {str(t.get("number")): t for t in self.tracks}
        grouped: dict[str, list[tuple[int, str]]] = {}
        for num, path in done_paths:
            grouped.setdefault(os.path.dirname(path), []).append((num, path))

        for album_dir, entries in grouped.items():
            entries.sort(key=lambda item: item[0])
            first = track_by_number.get(str(entries[0][0]), {})
            album_title = first.get("album", "") or ""
            album_artist = (
                first.get("album_artist", "") or first.get("artist", "") or ""
            )
            try:
                cue_name = os.path.join(
                    album_dir,
                    f"{_safe_filename(album_title) or 'album'}.cue",
                )
                os.makedirs(album_dir, exist_ok=True)
                files: list[CueFileSpec] = []
                for num, path in entries:
                    track = track_by_number.get(str(num), {})
                    title = track.get("title", "") or f"Track {num:02d}"
                    artist = track.get("artist", "") or ""
                    # ``path`` is captured here, inside the loop: every FILE
                    # must name its own encoded image.  ``start_ms`` is stated
                    # explicitly rather than leaning on TrackSpec's default —
                    # each file begins at its own zero.
                    files.append(
                        CueFileSpec(
                            filename=os.path.basename(path),
                            tracks=(
                                TrackSpec(
                                    number=num,
                                    title=title,
                                    performer=artist,
                                    start_ms=0,
                                ),
                            ),
                        )
                    )
                rem = (
                    (
                        f"HTOA: {self.htoa_result.sectors} sectors",
                        "HTOA file: HTOA.wav",
                    )
                    if self.htoa_result.present
                    else ()
                )
                cue_text = build_cue(
                    title=album_title,
                    performer=album_artist,
                    rem=rem,
                    files=tuple(files),
                )
                write_cue(cue_name, cue_text)
                self.log_cb(f"CUE sheet written: {cue_name}")
            except Exception as _cue_exc:  # never abort the session for a CUE write
                _logging.getLogger(__name__).error(
                    "Failed to write CUE sheet for %s: %s",
                    album_dir,
                    _cue_exc,
                    exc_info=True,
                )
                self.log_cb(f"[WARN] CUE sheet not written: {_cue_exc}")
