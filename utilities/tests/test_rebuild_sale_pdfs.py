"""Tests for ``utilities/rebuild_sale_pdfs.py``.

Changed in 4.1.0: new file - locks the sale-pack commit-count sync so every
source follows HEAD while keeping CRLF endings and thousands separators.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from utilities import rebuild_sale_pdfs as sale  # noqa: E402


def test_sync_commit_counts_rewrites_every_source(tmp_path: Path) -> None:
    """Every Markdown source follows HEAD, preserving CRLF and commas."""
    sale_dir = tmp_path / "sale"
    sale_dir.mkdir()
    metrics = sale_dir / "Metrics.md"
    metrics.write_bytes(b"896 commits\r\n")
    other = sale_dir / "Other.md"
    other.write_bytes(b"2026-12-26\r\n12,345 lines\r\n")

    changed = sale.sync_commit_counts(sale_dir, count=1234)

    assert changed == [metrics]
    assert metrics.read_bytes() == b"1,234 commits\r\n"
    assert other.read_bytes() == b"2026-12-26\r\n12,345 lines\r\n"
    assert sale.sync_commit_counts(sale_dir, count=1234) == []
    assert sale.sync_commit_counts(tmp_path / "missing", count=1234) == []
