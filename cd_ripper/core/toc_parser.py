"""toc_parser.py - Parse MMC full TOC (format 0x02) and CD-TEXT packs (0x05).

The CD ripper's original TOC reader used the Windows ``IOCTL_CDROM_READ_TOC``
response, which carries track start LBAs only.  WP-9 needs the raw/full TOC
(READ TOC format 0x02) for index-00/pregap descriptors and READ TOC format
0x05 for CD-TEXT packs.  This module keeps both byte-level parsers free of
ctypes so they can be tested from fixed fixtures.

Changed in 3.8.0: new module — full TOC and CD-TEXT pack parsers (WP-9).
CD-TEXT text is joined across packs in sequence order before NUL splitting,
so strings that span packs (or share a pack with the next track) are whole.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cd_ripper.core.drive_handler import SECTORS_PER_SEC, _msf_to_lba

#: The two-second pregap before track 1 (index 00 / HTOA region).
DEFAULT_PREGAP_SECTORS = 2 * SECTORS_PER_SEC


@dataclass(frozen=True)
class CdTextTrack:
    """Per-track CD-TEXT title and artist."""

    title: str = ""
    artist: str = ""


@dataclass(frozen=True)
class CdText:
    """Album-level and per-track CD-TEXT metadata."""

    album_title: str = ""
    album_artist: str = ""
    tracks: dict[int, CdTextTrack] = field(default_factory=dict)
    pack_count: int = 0

    @property
    def has_text(self) -> bool:
        """Whether any title or artist was recovered from the packs."""
        return bool(
            self.album_title
            or self.album_artist
            or any(t.title or t.artist for t in self.tracks.values())
        )

    def summary(self) -> str:
        """Return a short one-line summary for the rip log."""
        if not self.has_text:
            return "none"
        parts: list[str] = []
        if self.album_title:
            parts.append(f"album={self.album_title!r}")
        if self.album_artist:
            parts.append(f"artist={self.album_artist!r}")
        tracks = sum(1 for t in self.tracks.values() if t.title or t.artist)
        if tracks:
            parts.append(f"tracks={tracks}")
        return ", ".join(parts)


def _be16(data: bytes, offset: int) -> int:
    return (data[offset] << 8) | data[offset + 1]


def parse_full_toc(data: bytes) -> list[dict[str, int]]:
    """Parse a SCSI READ TOC format 0x02 (full/raw TOC) response.

    The full TOC descriptor is 11 bytes::

        session, ADR/CONTROL, TNO, POINT, MIN, SEC, FRAME, ZERO, PMIN, PSEC, PFRAME

    POINT 0xA0/0xA1/0xA2 carry first track, last track and lead-out in the
    PMIN/PSEC/PFRAME fields.  Track POINTs (1..99) carry the track's start
    address there too; the MIN/SEC/FRAME bytes are the lead-in ATIME and are
    not the program-area position.

    Track 1 always has a two-second index-00/pregap region immediately before
    its index-01 start.  Each returned track dict carries ``pregap_start_lba``
    and ``pregap_sectors`` for that region (0 when there is no room for one).

    Raises:
        ValueError: If the response is truncated or has no track descriptors.
    """
    if len(data) < 4:
        raise ValueError("full TOC response is shorter than its 4-byte header")
    declared = _be16(data, 0)
    end = min(len(data), declared + 2)
    if end < 4:
        raise ValueError("full TOC data length does not cover the header")
    body = data[4:end]
    if len(body) < 11 or len(body) % 11:
        raise ValueError(
            f"full TOC descriptor area is {len(body)} bytes, not a multiple of 11"
        )

    starts: dict[int, int] = {}
    leadout: int | None = None
    for offset in range(0, len(body), 11):
        desc = body[offset : offset + 11]
        point = desc[3]
        pmin, psec, pframe = desc[8], desc[9], desc[10]
        if pframe >= SECTORS_PER_SEC or psec >= 60:
            continue
        if point == 0xA2:
            leadout = _msf_to_lba(pmin, psec, pframe)
        elif 1 <= point <= 99:
            starts[point] = _msf_to_lba(pmin, psec, pframe)

    if not starts:
        raise ValueError("full TOC contains no track descriptors")
    if leadout is None:
        raise ValueError("full TOC contains no lead-out descriptor")

    ordered = sorted(starts)
    tracks: list[dict[str, int]] = []
    for index, number in enumerate(ordered):
        start = starts[number]
        end_lba = starts[ordered[index + 1]] if index + 1 < len(ordered) else leadout
        sectors = end_lba - start
        if sectors < 0:
            raise ValueError(f"full TOC track {number} has negative length")
        pregap_sectors = 0
        pregap_start = start
        if number == ordered[0]:
            # Index 00 sits two seconds before track 1's index-01 start even
            # when track 1's program-area LBA is 0 (negative LBAs address it).
            pregap_sectors = DEFAULT_PREGAP_SECTORS
            pregap_start = start - DEFAULT_PREGAP_SECTORS
        tracks.append(
            {
                "number": number,
                "start_lba": start,
                "end_lba": end_lba - 1,
                "sectors": sectors,
                "pregap_start_lba": pregap_start,
                "pregap_sectors": pregap_sectors,
            }
        )
    return tracks


def _pack_payload_start(data: bytes) -> int:
    """Return the offset of the first 18-byte CD-TEXT pack in *data*.

    READ TOC format 0x05 responses carry a 2-byte data length followed by
    either the packs directly or a 2-byte reserved field before them,
    depending on the transport.  Both shapes are accepted.
    """
    for start in (4, 2):
        remaining = len(data) - start
        if remaining < 18 or remaining % 18:
            continue
        if 0x80 <= data[start] <= 0x8F:
            return start
    return 4


def parse_cdtext_packs(data: bytes) -> CdText:
    """Parse READ TOC format 0x05 CD-TEXT packs into album/track metadata.

    Each 18-byte pack has a type, track number (0 = album), sequence number,
    block/character-position byte, 12 text bytes and a CRC.  Within one block
    the title (0x80) and performer (0x81) packs form one continuous stream of
    NUL-terminated strings: album first, then tracks 1, 2, ...; a string (and
    even a pack) can cross track boundaries.  Packs are joined in sequence
    order per type and block before splitting on NUL.  Other pack types are
    counted but ignored.  Invalid/truncated packs are skipped rather than
    raising, so a partially padded drive response still yields usable
    metadata.
    """
    if len(data) < 20:
        return CdText()
    start = _pack_payload_start(data)
    packs = data[start:]
    pack_count = len(packs) // 18
    if pack_count == 0:
        return CdText()

    chunks: dict[tuple[int, int], list[tuple[int, bytes]]] = {}
    for index in range(pack_count):
        pack = packs[index * 18 : index * 18 + 18]
        pack_type = pack[0]
        if pack_type not in (0x80, 0x81) or (pack[1] & 0x80):
            continue
        block = (pack[3] >> 4) & 0x07
        chunks.setdefault((pack_type, block), []).append((pack[2], pack[4:16]))

    def _lines(pack_type: int) -> list[str]:
        blocks = sorted(block for ptype, block in chunks if ptype == pack_type)
        if not blocks:
            return []
        block = 0 if 0 in blocks else blocks[0]
        parts = sorted(chunks[(pack_type, block)], key=lambda item: item[0])
        stream = b"".join(payload for _seq, payload in parts)
        lines = [
            part.decode("latin-1", errors="replace").strip()
            for part in stream.split(b"\x00")
        ]
        while lines and not lines[-1]:
            lines.pop()
        return lines

    title_lines = _lines(0x80)
    artist_lines = _lines(0x81)
    max_track = min(99, max(0, max(len(title_lines), len(artist_lines)) - 1))
    tracks: dict[int, CdTextTrack] = {}
    for number in range(1, max_track + 1):
        title = title_lines[number] if number < len(title_lines) else ""
        artist = artist_lines[number] if number < len(artist_lines) else ""
        if title or artist:
            tracks[number] = CdTextTrack(title=title, artist=artist)

    return CdText(
        album_title=title_lines[0] if title_lines else "",
        album_artist=artist_lines[0] if artist_lines else "",
        tracks=tracks,
        pack_count=pack_count,
    )


__all__ = [
    "CdText",
    "CdTextTrack",
    "DEFAULT_PREGAP_SECTORS",
    "parse_cdtext_packs",
    "parse_full_toc",
]
