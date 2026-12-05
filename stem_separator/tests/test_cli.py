"""Tests for the ``audiosuite stems`` command.

The worker is patched, so these tests only pin what the command itself does:
the scan pair the driver appends must reach ``run_stem_separation``.

Changed in 3.2.0: initial version, covering the recursive scan pair.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from stem_separator.cli import stems


class TestRecursiveScanOption:
    """--recursive is offered, and the choice reaches the run."""

    @classmethod
    def _delivered(cls, output: Path, *extra: str) -> dict:
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [str(output.parent), "--output-dir", str(output), "--dry", *extra],
            )
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs

    def test_the_positive_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path / "out", "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path / "out", "--no-recursive")["recursive"] is False

    def test_the_scope_follows_the_shared_default(self, tmp_path: Path) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        delivered = self._delivered(tmp_path / "out")

        assert delivered["recursive"] is DEFAULT_RECURSIVE_SCAN


@pytest.mark.parametrize("flag", ["--recursive", "--no-recursive"])
def test_the_pair_is_accepted_by_the_command(tmp_path: Path, flag: str) -> None:
    with patch("stem_separator.core.file_processor.run_stem_separation"):
        result = CliRunner().invoke(
            stems, [str(tmp_path), "--output-dir", str(tmp_path / "out"), "--dry", flag]
        )

    assert result.exit_code == 0, result.output
