"""CDB-builder and relative-address HTOA tests for drive_handler (WP-9).

Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
"""

from __future__ import annotations

import ctypes
from unittest.mock import MagicMock, patch

from cd_ripper.core.drive_handler import (
    SECTOR_SIZE,
    build_read_cd_cdb,
    build_read_toc_cdb,
    read_htoa_pcm,
)


def test_read_toc_cdb_format_0x02_full_toc() -> None:
    cdb = build_read_toc_cdb(0x02, start_track=0, allocation_length=4096)
    assert cdb[0] == 0x43
    assert cdb[2] & 0x0F == 0x02
    assert cdb[1] & 0x02  # MSF bit required for full TOC
    assert cdb[6] == 0
    assert (cdb[7] << 8) | cdb[8] == 4096
    assert len(cdb) == 12


def test_read_toc_cdb_format_0x05_cdtext() -> None:
    cdb = build_read_toc_cdb(0x05, start_track=3, allocation_length=0x0300)
    assert cdb[0] == 0x43
    assert cdb[2] & 0x0F == 0x05
    assert cdb[6] == 3
    assert (cdb[7] << 8) | cdb[8] == 0x0300


def test_read_cd_cdb_absolute_and_c2_flags() -> None:
    cdb = build_read_cd_cdb(1234, 20)
    assert cdb[0] == 0xBE
    assert cdb[1] == 0x00
    assert int.from_bytes(cdb[2:6], "big") == 1234
    assert int.from_bytes(cdb[6:9], "big") == 20
    assert cdb[9] == 0xF8
    assert build_read_cd_cdb(0, 1, request_c2=True)[9] == 0xFA


def test_read_cd_cdb_relative_address_uses_twos_complement() -> None:
    cdb = build_read_cd_cdb(-150, 150, relative=True)
    assert cdb[0] == 0xBE
    assert cdb[1] & 0x01  # RelAdr
    assert int.from_bytes(cdb[2:6], "big", signed=True) == -150
    assert cdb[2:6] == bytes([0xFF, 0xFF, 0xFF, 0x6A])
    assert int.from_bytes(cdb[6:9], "big") == 150
    assert cdb[9] == 0xF8


def test_read_htoa_pcm_issues_relative_read_cd() -> None:
    fixture = bytes((i % 251) + 1 for i in range(150 * SECTOR_SIZE))
    calls: list[dict[str, object]] = []

    def fake_read(handle, lba, count, buf, log_cb, request_c2=False, relative=False):
        calls.append(
            {
                "handle": handle,
                "lba": lba,
                "count": count,
                "c2": request_c2,
                "relative": relative,
            }
        )
        ctypes.memmove(buf, fixture, len(fixture))
        return len(fixture)

    mock_kernel32 = MagicMock()
    with (
        patch(
            "cd_ripper.core.drive_handler._require_windows",
        ),
        patch("cd_ripper.core.drive_handler._open_device", return_value=9),
        patch("cd_ripper.core.drive_handler._kernel32", mock_kernel32),
        patch(
            "cd_ripper.core.drive_handler._read_cd_scsi",
            side_effect=fake_read,
        ),
    ):
        pcm = read_htoa_pcm(
            "D", lambda _m: None, track1_start_lba=0, pregap_sectors=150
        )

    assert pcm == fixture
    assert len(pcm) == 150 * SECTOR_SIZE
    assert calls == [
        {
            "handle": 9,
            "lba": -150,
            "count": 150,
            "c2": False,
            "relative": True,
        }
    ]
    mock_kernel32.CloseHandle.assert_called_once_with(9)
