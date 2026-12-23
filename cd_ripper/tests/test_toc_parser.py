"""Tests for the full TOC and CD-TEXT pack parsers (WP-9).

Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
"""

from __future__ import annotations

import pytest

from cd_ripper.core.toc_parser import (
    CdText,
    CdTextTrack,
    parse_cdtext_packs,
    parse_full_toc,
)


def _full_toc_desc(
    point: int,
    pmin: int,
    psec: int,
    pframe: int,
    *,
    session: int = 1,
    adr_ctl: int = 0x11,
    tno: int = 0,
) -> bytes:
    return bytes([session, adr_ctl, tno, point, 0, 0, 0, 0, pmin, psec, pframe])


def _full_toc_response(descriptors: list[bytes]) -> bytes:
    body = b"".join(descriptors)
    length = len(body) + 4
    return bytes([(length >> 8) & 0xFF, length & 0xFF, 1, 2]) + body


def test_parse_full_toc_reads_track_starts_and_leadout() -> None:
    data = _full_toc_response(
        [
            _full_toc_desc(0xA0, 1, 0, 0),
            _full_toc_desc(0xA1, 2, 0, 0),
            _full_toc_desc(0xA2, 4, 2, 0),  # MSF 04:02:00 -> LBA 18000
            _full_toc_desc(1, 0, 2, 0),  # MSF 00:02:00 -> LBA 0
            _full_toc_desc(2, 2, 2, 0),  # MSF 02:02:00 -> LBA 9000
        ]
    )
    tracks = parse_full_toc(data)
    assert [t["number"] for t in tracks] == [1, 2]
    assert tracks[0]["start_lba"] == 0
    assert tracks[0]["end_lba"] == 8999
    assert tracks[0]["sectors"] == 9000
    assert tracks[1]["start_lba"] == 9000
    assert tracks[1]["sectors"] == 9000


def test_parse_full_toc_reports_two_second_index00_pregap() -> None:
    data = _full_toc_response(
        [
            _full_toc_desc(0xA0, 1, 0, 0),
            _full_toc_desc(0xA1, 1, 0, 0),
            _full_toc_desc(0xA2, 0, 4, 0),
            _full_toc_desc(1, 0, 2, 0),
        ]
    )
    tracks = parse_full_toc(data)
    assert tracks[0]["pregap_start_lba"] == -150
    assert tracks[0]["pregap_sectors"] == 150


def test_parse_full_toc_rejects_truncated_data() -> None:
    with pytest.raises(ValueError):
        parse_full_toc(b"\x00")


def test_parse_full_toc_rejects_missing_leadout() -> None:
    data = _full_toc_response([_full_toc_desc(1, 0, 2, 0)])
    with pytest.raises(ValueError, match="lead-out"):
        parse_full_toc(data)


def _cdtext_stream_packs(
    pack_type: int,
    texts: list[str],
    *,
    block: int = 0,
    start_sequence: int = 0,
) -> list[bytes]:
    """Build compliant packs for one type: album, track 1, track 2, ..."""
    encoded = [text.encode("latin-1") for text in texts]
    stream = b"".join(part + b"\x00" for part in encoded)
    if len(stream) % 12:
        stream += b"\x00" * (12 - len(stream) % 12)
    starts: list[tuple[int, int]] = []
    cursor = 0
    for track, part in enumerate(encoded):
        starts.append((cursor, track))
        cursor += len(part) + 1
    packs: list[bytes] = []
    for offset in range(0, len(stream), 12):
        track = 0
        for start_offset, number in starts:
            if start_offset <= offset:
                track = number
            else:
                break
        chunk = stream[offset : offset + 12]
        header = bytes(
            [
                pack_type,
                track,
                (start_sequence + len(packs)) & 0xFF,
                (block & 7) << 4,
            ]
        )
        packs.append(header + chunk + b"\x00\x00")
    return packs


def _cdtext_response(packs: list[bytes]) -> bytes:
    body = b"".join(packs)
    length = len(body) + 2  # format 0x05 header is length + reserved
    return bytes([(length >> 8) & 0xFF, length & 0xFF, 0, 0]) + body


def test_parse_cdtext_packs_reads_album_and_tracks() -> None:
    packs = (
        _cdtext_stream_packs(
            0x80, ["My Album", "First Song", "A Very Long Track Title"]
        )
        + _cdtext_stream_packs(
            0x81, ["Album Artist", "Track Artist", "Artist Two"], start_sequence=4
        )
        + _cdtext_stream_packs(0x87, ["Rock"], start_sequence=8)
    )
    text = parse_cdtext_packs(_cdtext_response(packs))
    assert text.album_title == "My Album"
    assert text.album_artist == "Album Artist"
    assert text.tracks[1] == CdTextTrack("First Song", "Track Artist")
    assert text.tracks[2] == CdTextTrack("A Very Long Track Title", "Artist Two")
    assert text.pack_count == len(packs)
    assert text.has_text
    assert "tracks=2" in text.summary()


def test_parse_cdtext_packs_joins_strings_that_span_packs() -> None:
    """A pack can hold one title's end and the next title's start."""
    album = "I've Tried Everything But Therapy (Complete Edition)"
    titles = [
        "Some Things I'll Never Know - Teddy Swims",
        "Lose Control",
        "The Door - Teddy Swims",
    ]
    packs = _cdtext_stream_packs(0x80, [album, *titles]) + _cdtext_stream_packs(
        0x81, ["Teddy Swims", "", "", ""], start_sequence=20
    )
    text = parse_cdtext_packs(_cdtext_response(packs))
    assert text.album_title == album
    assert text.album_artist == "Teddy Swims"
    assert text.tracks[1] == CdTextTrack(titles[0], "")
    assert text.tracks[2] == CdTextTrack(titles[1], "")
    assert text.tracks[3] == CdTextTrack(titles[2], "")


def test_parse_cdtext_packs_accepts_packs_without_reserved_header() -> None:
    packs = _cdtext_stream_packs(0x80, ["No Reserve"])
    body = b"".join(packs)
    # 2-byte data length followed directly by the first pack.
    raw = bytes([((len(body) + 2) >> 8) & 0xFF, (len(body) + 2) & 0xFF]) + body
    text = parse_cdtext_packs(raw)
    assert text.album_title == "No Reserve"


def test_empty_cdtext_response_has_no_text() -> None:
    text = parse_cdtext_packs(b"")
    assert text == CdText()
    assert not text.has_text
    assert text.summary() == "none"
