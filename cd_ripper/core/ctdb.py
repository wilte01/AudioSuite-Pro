"""ctdb.py - Verify-only CUETools Database (CTDB) client and CRC matcher.

CTDB verification computes standard zlib CRC-32 values over raw CDDA PCM:

* Whole-disc CRC: trim ``front_frames = 5880`` frames from the start and
  ``back_frames = laststride // 2`` frames from the end, where
  ``laststride = 11760 + (2 * total_frames) % 11760``.
* Per-track CRC: the same CRC-32 over the track PCM; track 1 skips the
  leading 5880 frames and the final track skips the trailing back trim, while
  middle tracks are hashed whole.

The lookup is verification only: nothing is submitted to CTDB.  Network and
HTTP failures are typed outcomes (never exceptions), like AccurateRip.

Changed in 3.8.0: new module — WP-9 CTDB verification client.
"""

from __future__ import annotations

import logging as _logging
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

import requests

from cd_ripper.core.accuraterip import FRAMES_PER_SECTOR

CTDB_LOOKUP_URL = "https://db.cue.tools/lookup2.php"
CTDB_VERSION = 3
CTDB_TIMEOUT_SECS = 10.0
CTDB_USER_AGENT = "AudioSuite-Pro-CDRipper/1.0"

#: CTDB guard-band constants (in 16-bit stereo frames).
CTDB_STRIDE = 10 * FRAMES_PER_SECTOR * 2  # 11760
CTDB_FRONT_FRAMES = CTDB_STRIDE // 2  # 5880

logger = _logging.getLogger(__name__)


def build_ctdb_toc(toc: Sequence[dict[str, int]]) -> str:
    """Return the CTDB TOC string for *toc*.

    Track starts and the lead-out are expressed in CD frames (sectors)
    relative to track 1, whose value is always ``0``.
    """
    if not toc:
        raise ValueError("cannot build a CTDB TOC from an empty disc TOC")
    first_start = toc[0]["start_lba"]
    leadout = toc[-1]["start_lba"] + toc[-1]["sectors"]
    offsets = [entry["start_lba"] - first_start for entry in toc]
    offsets.append(leadout - first_start)
    if any(offset < 0 for offset in offsets):
        raise ValueError("CTDB TOC offsets must not be negative")
    return ":".join(str(offset) for offset in offsets)


def ctdb_last_stride(total_frames: int) -> int:
    """Return ``laststride`` for a disc of *total_frames* stereo frames."""
    if total_frames < 0:
        raise ValueError("total_frames must be >= 0")
    return CTDB_STRIDE + (2 * total_frames) % CTDB_STRIDE


def ctdb_back_frames(total_frames: int) -> int:
    """Return the whole-disc trailing frame trim for *total_frames*."""
    return ctdb_last_stride(total_frames) // 2


def compute_disc_crc(pcm: bytes, total_frames: int) -> int:
    """Compute the whole-disc CTDB CRC-32."""
    if len(pcm) % 4:
        raise ValueError("PCM length is not a whole number of stereo frames")
    start = CTDB_FRONT_FRAMES * 4
    end = len(pcm) - ctdb_back_frames(total_frames) * 4
    if start < 0 or end < start:
        return zlib.crc32(b"") & 0xFFFFFFFF
    return zlib.crc32(pcm[start:end]) & 0xFFFFFFFF


def compute_track_crc(
    pcm: bytes,
    track_number: int,
    track_count: int,
    total_frames: int,
) -> int:
    """Compute one track's CTDB CRC-32.

    Track 1 trims ``5880`` leading frames; the last track trims
    ``back_frames`` trailing frames.  A single-track disc applies both.
    """
    if len(pcm) % 4:
        raise ValueError("PCM length is not a whole number of stereo frames")
    if track_number < 1 or track_number > track_count:
        raise ValueError("track_number is outside 1..track_count")
    start = CTDB_FRONT_FRAMES * 4 if track_number == 1 else 0
    end = (
        len(pcm) - ctdb_back_frames(total_frames) * 4
        if track_number == track_count
        else len(pcm)
    )
    if start < 0 or end < start:
        return zlib.crc32(b"") & 0xFFFFFFFF
    return zlib.crc32(pcm[start:end]) & 0xFFFFFFFF


def compute_track_crcs(
    track_pcms: Sequence[bytes],
    total_frames: int,
) -> tuple[int, ...]:
    """Compute per-track CTDB CRCs for all tracks in order."""
    count = len(track_pcms)
    return tuple(
        compute_track_crc(pcm, index, count, total_frames)
        for index, pcm in enumerate(track_pcms, 1)
    )


# ── Lookup result types ────────────────────────────────────────────────────


@dataclass(frozen=True)
class CtdbEntry:
    """One ``<entry>`` element from a CTDB lookup response."""

    confidence: int
    track_crcs: tuple[int, ...]
    crc32: int


@dataclass(frozen=True)
class CtdbFound:
    """The database returned one or more matching disc entries."""

    entries: tuple[CtdbEntry, ...]
    url: str


@dataclass(frozen=True)
class CtdbNotFound:
    """The database has no entry for this TOC."""

    reason: str


@dataclass(frozen=True)
class CtdbOffline:
    """The lookup could not be completed (network, HTTP or XML failure)."""

    reason: str


CtdbLookupResult = CtdbFound | CtdbNotFound | CtdbOffline


class CtdbStatus(str, Enum):
    """Per-track CTDB verification outcome."""

    MATCH = "match"
    MISMATCH = "mismatch"
    NOT_FOUND = "not found"
    OFFLINE = "offline"


@dataclass(frozen=True)
class CtdbTrackOutcome:
    """Result of comparing one track's CRC against a CTDB lookup."""

    status: CtdbStatus
    confidence: int = 0
    detail: str = ""

    @property
    def label(self) -> str:
        """Short label for the track row and the rip log."""
        if self.status is CtdbStatus.MATCH:
            return f"CTDB match (confidence {self.confidence})"
        if self.status is CtdbStatus.MISMATCH:
            return "CTDB mismatch"
        if self.status is CtdbStatus.NOT_FOUND:
            return "Not in CTDB"
        return "CTDB unavailable (offline)"


def _parse_hex_crc(value: str) -> int | None:
    text = value.strip().lower()
    if text.startswith("0x"):
        text = text[2:]
    if not text or len(text) > 8:
        return None
    try:
        return int(text, 16)
    except ValueError:
        return None


def parse_ctdb_xml(
    payload: bytes | str, url: str = CTDB_LOOKUP_URL
) -> CtdbLookupResult:
    """Parse a CTDB lookup XML response into a typed result.

    A response with at least one well-formed ``<entry>`` is ``CtdbFound``;
    an empty/negative response is ``CtdbNotFound``; malformed XML is
    ``CtdbOffline`` so callers degrade exactly like a network error.
    """
    text = (
        payload.decode("utf-8", errors="replace")
        if isinstance(payload, bytes)
        else payload
    )
    stripped = text.strip()
    if not stripped:
        return CtdbNotFound("CTDB returned an empty response")
    if stripped.lower() in {"not found", "notfound", "no entry"}:
        return CtdbNotFound("Disc has no CTDB entry")
    try:
        # ElementTree does not resolve external entities; the payload is
        # response XML from the CTDB endpoint and parse errors are caught.
        root = ET.fromstring(stripped)  # noqa: S314  # nosec B314
    except ET.ParseError as exc:
        return CtdbOffline(f"Malformed CTDB XML: {exc}")

    entries: list[CtdbEntry] = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1].lower() != "entry":
            continue
        confidence_text = node.attrib.get("confidence", "0")
        try:
            confidence = int(confidence_text)
        except ValueError:
            confidence = 0
        crcs: list[int] = []
        for token in node.attrib.get("trackcrcs", "").split():
            parsed = _parse_hex_crc(token)
            if parsed is not None:
                crcs.append(parsed)
        disc_crc = _parse_hex_crc(node.attrib.get("crc32", ""))
        if disc_crc is None:
            disc_crc = 0
        entries.append(CtdbEntry(confidence, tuple(crcs), disc_crc))
    if entries:
        return CtdbFound(tuple(entries), url)
    status_text = " ".join(stripped.lower().split())
    if "not found" in status_text or "no entry" in status_text:
        return CtdbNotFound("Disc has no CTDB entry")
    return CtdbNotFound("CTDB returned no usable entries")


class CtdbClient:
    """Small requests-based verify-only CTDB lookup client."""

    def __init__(
        self,
        *,
        timeout: float = CTDB_TIMEOUT_SECS,
        lookup_url: str = CTDB_LOOKUP_URL,
        user_agent: str = CTDB_USER_AGENT,
        session: requests.Session | None = None,
    ) -> None:
        self._timeout = timeout
        self._lookup_url = lookup_url
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": user_agent})
        self.last_url = ""

    def lookup(self, toc: str) -> CtdbLookupResult:
        """Look up a CTDB TOC string and parse the XML response."""
        url = f"{self._lookup_url}?version={CTDB_VERSION}&ctdb=1&fuzzy=1&toc={toc}"
        self.last_url = url
        try:
            response = self._session.get(url, timeout=self._timeout)
        except requests.RequestException as exc:
            logger.warning("CTDB lookup failed for %s: %s", url, exc)
            return CtdbOffline(f"Network error querying CTDB: {exc}")
        if response.status_code == 404:
            return CtdbNotFound("Disc has no CTDB entry")
        if response.status_code != 200:
            logger.warning("CTDB returned HTTP %s for %s", response.status_code, url)
            return CtdbOffline(f"CTDB returned HTTP {response.status_code}")
        body = response.content or response.text
        if not body:
            return CtdbNotFound("CTDB returned an empty response")
        return parse_ctdb_xml(body, url)


def lookup_ctdb(
    toc: Sequence[dict[str, int]], client: CtdbClient | None = None
) -> CtdbLookupResult:
    """Build the TOC string and run one CTDB lookup, never raising."""
    try:
        toc_string = build_ctdb_toc(toc)
    except ValueError as exc:
        return CtdbOffline(f"CTDB TOC: {exc}")
    try:
        return (client or CtdbClient()).lookup(toc_string)
    except Exception as exc:  # never crash a rip on a lookup bug
        logger.error("CTDB lookup raised unexpectedly: %s", exc, exc_info=True)
        return CtdbOffline(f"lookup error: {exc}")


def evaluate_track(
    lookup: CtdbLookupResult | None,
    local_crc: int,
    track_index: int,
    *,
    local_disc_crc: int | None = None,
) -> CtdbTrackOutcome:
    """Compare one track CRC (and optional disc CRC) to CTDB.

    Matching entries' confidence values are summed, as CUETools does when
    several pressings agree on the track CRC.  ``local_disc_crc`` is the
    whole-disc CRC for a single-track disc, where it can stand in for the
    per-track CRC.
    """
    if lookup is None:
        return CtdbTrackOutcome(CtdbStatus.OFFLINE, detail="no CTDB lookup performed")
    if isinstance(lookup, CtdbOffline):
        return CtdbTrackOutcome(CtdbStatus.OFFLINE, detail=lookup.reason)
    if isinstance(lookup, CtdbNotFound):
        return CtdbTrackOutcome(CtdbStatus.NOT_FOUND, detail=lookup.reason)
    total_confidence = 0
    matched_track = False
    matched_disc = False
    for entry in lookup.entries:
        track_match = (
            0 <= track_index < len(entry.track_crcs)
            and entry.track_crcs[track_index] == local_crc
        )
        disc_match = (
            local_disc_crc is not None
            and entry.crc32 != 0
            and entry.crc32 == local_disc_crc
        )
        if track_match or disc_match:
            total_confidence += entry.confidence
            matched_track = matched_track or track_match
            matched_disc = matched_disc or disc_match
    if matched_track or matched_disc:
        detail = (
            f"matched CTDB (confidence {total_confidence})"
            if matched_track
            else f"matched CTDB disc ID (confidence {total_confidence})"
        )
        return CtdbTrackOutcome(
            CtdbStatus.MATCH,
            confidence=total_confidence,
            detail=detail,
        )
    return CtdbTrackOutcome(
        CtdbStatus.MISMATCH,
        detail=f"CTDB CRC not found for this track (local {local_crc:08x})",
    )


__all__ = [
    "CTDB_FRONT_FRAMES",
    "CTDB_LOOKUP_URL",
    "CTDB_STRIDE",
    "CTDB_TIMEOUT_SECS",
    "CtdbClient",
    "CtdbEntry",
    "CtdbFound",
    "CtdbLookupResult",
    "CtdbNotFound",
    "CtdbOffline",
    "CtdbStatus",
    "CtdbTrackOutcome",
    "build_ctdb_toc",
    "compute_disc_crc",
    "compute_track_crc",
    "compute_track_crcs",
    "ctdb_back_frames",
    "ctdb_last_stride",
    "evaluate_track",
    "lookup_ctdb",
    "parse_ctdb_xml",
]
