"""
cd_ripper/core/rip_log.py — Plain-text log file writer for log_cb output.

Distinct from audio_suite_shared's centralized RotatingFileHandler logging
(see audio_suite_shared/error_logger.py): this module writes CD-Ripper-
specific extraction and diagnostic messages passed to log_cb throughout
core/ripper.py to a small file in the cd_ripper package folder, so
they're easy to find without digging through the suite-wide log.

Changed in 3.8.0: adds the EAC-style ``RipLogRecord`` / ``format_eac_log``
record and ``write_rip_log`` writer covering drive, TOC, HTOA, CD-TEXT, read
mode, retries, C2/SCSI errors, AccurateRip/CTDB results and per-track outcomes
(WP-9).
"""

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from cd_ripper.core.cd_ripper_config import get_log_path

logger = logging.getLogger(__name__)

_write_lock = threading.Lock()


def write_log_line(message: str) -> None:
    """
    Append a single timestamped line to the CD Ripper log file.

    Best-effort by design: a failure to write the log must never interrupt
    a rip in progress (this mirrors cd_ripper_config.save()'s existing
    best-effort-write pattern for the same reason), so I/O errors here are
    caught and silently discarded rather than raised.

    Args:
        message: The log_cb message to record.
    """
    line = f"{datetime.now().isoformat(timespec='seconds')}  {message}\n"
    try:
        with _write_lock, open(get_log_path(), "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        # Best-effort by design (see docstring): never raise during a rip.
        logger.debug("Could not write CD Ripper log line", exc_info=True)


@dataclass
class TrackLogEntry:
    """One track's line items in the EAC-style rip record."""

    number: int
    title: str = ""
    status: str = ""
    verification: str = ""
    ctdb: str = ""
    retries: int = 0
    c2_errors: int = 0
    scsi_errors: int = 0
    reads: int = 0
    output: str = ""
    error: str = ""


@dataclass
class RipLogRecord:
    """Everything the EAC-style rip log records for one session."""

    drive: str = ""
    toc: list[dict[str, int]] = field(default_factory=list)
    htoa_status: str = "none"
    htoa_sectors: int = 0
    cdtext_summary: str = "none"
    read_mode: str = "secure"
    read_attempts: int = 4
    test_and_copy: bool = False
    accurate_rip_summary: str = ""
    ctdb_summary: str = ""
    tracks: list[TrackLogEntry] = field(default_factory=list)
    timestamp: str = ""


def format_eac_log(record: RipLogRecord) -> str:
    """Render *record* as an EAC-style plain-text rip log."""
    timestamp = record.timestamp or datetime.now().isoformat(timespec="seconds")
    lines: list[str] = [
        "Exact Audio Copy-style Rip Log (AudioSuite-Pro CD Ripper)",
        f"Date: {timestamp}",
        f"Drive: {record.drive}",
        f"Read mode: {record.read_mode} (paranoid attempts: {record.read_attempts})",
        f"Test and copy: {'yes' if record.test_and_copy else 'no'}",
        f"CD-TEXT: {record.cdtext_summary}",
        f"HTOA: {record.htoa_status}"
        + (
            f" ({record.htoa_sectors} sectors)"
            if record.htoa_sectors and record.htoa_status != "none"
            else ""
        ),
        "",
        "TOC:",
    ]
    for entry in record.toc:
        start = entry.get("start_lba", 0)
        sectors = entry.get("sectors", 0)
        lines.append(
            f"  Track {entry.get('number', 0):02d}: start LBA {start}, "
            f"{sectors} sectors"
        )
    if not record.toc:
        lines.append("  (none)")
    lines += [
        "",
        f"AccurateRip: {record.accurate_rip_summary or 'not looked up'}",
        f"CTDB: {record.ctdb_summary or 'not looked up'}",
        "",
        "Tracks:",
    ]
    if not record.tracks:
        lines.append("  (none)")
    for track in record.tracks:
        lines.append(f"  Track {track.number:02d}: {track.title or 'Untitled'}")
        lines.append(f"    Status: {track.status or 'not attempted'}")
        if track.verification:
            lines.append(f"    Verification: {track.verification}")
        if track.ctdb:
            lines.append(f"    CTDB: {track.ctdb}")
        lines.append(
            f"    Reads: {track.reads}, retries: {track.retries}, "
            f"C2 errors: {track.c2_errors}, SCSI errors: {track.scsi_errors}"
        )
        if track.output:
            lines.append(f"    Output: {track.output}")
        if track.error:
            lines.append(f"    Error: {track.error}")
    return "\n".join(lines).rstrip("\n") + "\n"


def write_rip_log(path: str | Path, record: RipLogRecord) -> bool:
    """Write the EAC-style record to *path*; failures are logged, not raised."""
    try:
        Path(path).write_text(format_eac_log(record), encoding="utf-8", newline="")
    except OSError as exc:
        logger.warning("Could not write CD Ripper rip log %s: %s", path, exc)
        return False
    return True
