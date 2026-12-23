"""
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
Tests for cd_ripper.core.rip_log.

Coverage strategy
-----------------
- write_log_line appends a timestamped line to the path get_log_path()
  returns, and appends (doesn't overwrite) across multiple calls.
- A write failure (OSError) is swallowed, never raised to the caller --
  logging must never be able to interrupt an in-progress rip.
- All tests use tmp_path and patch get_log_path so the real prefs
  directory is never touched.
"""

import sys
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Stub audio_suite_shared.error_logger before importing cd_ripper_config.py
# (rip_log imports cd_ripper_config, which imports audio_suite_shared)
# ---------------------------------------------------------------------------
_error_logger_stub = MagicMock()
_error_logger_stub.get_logger = MagicMock(return_value=MagicMock())
sys.modules.setdefault("audio_suite_shared", MagicMock())
sys.modules.setdefault("audio_suite_shared.error_logger", _error_logger_stub)


class TestWriteLogLine:
    def test_appends_message_to_log_file(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import write_log_line

        log_file = tmp_path / "cd_ripper.log"
        with patch("cd_ripper.core.rip_log.get_log_path", return_value=str(log_file)):
            write_log_line("first message")

        content = log_file.read_text()
        assert "first message" in content

    def test_multiple_calls_append_rather_than_overwrite(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import write_log_line

        log_file = tmp_path / "cd_ripper.log"
        with patch("cd_ripper.core.rip_log.get_log_path", return_value=str(log_file)):
            write_log_line("line one")
            write_log_line("line two")

        content = log_file.read_text()
        assert "line one" in content
        assert "line two" in content
        assert content.index("line one") < content.index("line two")

    def test_line_includes_a_timestamp(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import write_log_line

        log_file = tmp_path / "cd_ripper.log"
        with patch("cd_ripper.core.rip_log.get_log_path", return_value=str(log_file)):
            write_log_line("timestamped message")

        line = log_file.read_text().strip()
        timestamp_part = line.split("  ", 1)[0]
        # ISO-format timestamps (timespec="seconds") always contain 'T'.
        assert "T" in timestamp_part

    def test_write_failure_is_swallowed_not_raised(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import write_log_line

        log_file = tmp_path / "cd_ripper.log"
        with (
            patch("cd_ripper.core.rip_log.get_log_path", return_value=str(log_file)),
            patch("builtins.open", side_effect=OSError("disk full")),
        ):
            write_log_line("should not raise")  # must not raise

    def test_creates_file_on_first_write_if_absent(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import write_log_line

        log_file = tmp_path / "does_not_exist_yet.log"
        assert not log_file.exists()

        with patch("cd_ripper.core.rip_log.get_log_path", return_value=str(log_file)):
            write_log_line("creates the file")

        assert log_file.exists()


class TestEacRipLog:
    """WP-9: EAC-style log formatting and writing."""

    def test_format_contains_drive_toc_htoa_cdtext_and_track_stats(self) -> None:
        from cd_ripper.core.rip_log import (
            RipLogRecord,
            TrackLogEntry,
            format_eac_log,
        )

        record = RipLogRecord(
            drive="D:",
            toc=[{"number": 1, "start_lba": 0, "sectors": 100}],
            htoa_status="present",
            htoa_sectors=150,
            cdtext_summary="album='Album', tracks=1",
            read_mode="paranoid",
            read_attempts=5,
            test_and_copy=True,
            accurate_rip_summary="1 record(s)",
            ctdb_summary="offline (down)",
            tracks=[
                TrackLogEntry(
                    number=1,
                    title="One",
                    status="OK",
                    verification="Accurately ripped (confidence 4)",
                    ctdb="CTDB match (confidence 3)",
                    reads=6,
                    retries=5,
                    c2_errors=1,
                    scsi_errors=2,
                    output="out.flac",
                )
            ],
            timestamp="2026-12-23T12:00:00",
        )
        text = format_eac_log(record)
        assert "Date: 2026-12-23T12:00:00" in text
        assert "Drive: D:" in text
        assert "Read mode: paranoid (paranoid attempts: 5)" in text
        assert "Test and copy: yes" in text
        assert "CD-TEXT: album='Album', tracks=1" in text
        assert "HTOA: present (150 sectors)" in text
        assert "Track 01: start LBA 0, 100 sectors" in text
        assert "AccurateRip: 1 record(s)" in text
        assert "CTDB: offline (down)" in text
        assert "Track 01: One" in text
        assert "Verification: Accurately ripped (confidence 4)" in text
        assert "CTDB: CTDB match (confidence 3)" in text
        assert "Reads: 6, retries: 5, C2 errors: 1, SCSI errors: 2" in text
        assert "Output: out.flac" in text

    def test_write_rip_log_writes_and_swallows_io_errors(self, tmp_path) -> None:
        from cd_ripper.core.rip_log import RipLogRecord, write_rip_log

        path = tmp_path / "rip.log"
        assert write_rip_log(path, RipLogRecord(drive="D:")) is True
        assert "Drive: D:" in path.read_text(encoding="utf-8")
        assert write_rip_log(tmp_path, RipLogRecord()) is False
