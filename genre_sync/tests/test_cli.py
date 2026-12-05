"""Tests for genre_sync.cli - the command's own options.

Changed in 3.2.0: the sub-folder scope switch is asserted to be offered,
defaulted and forwarded to the run.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from click.testing import CliRunner

from audio_suite_shared.cli_app import cli


class TestRecursiveScanOption:
    """--recursive is this tool's own: off by default, and it reaches the run."""

    @classmethod
    def _delivered(cls, audio_dir: Path, *extra: str) -> dict:
        from genre_sync.core import file_processor

        with patch.object(file_processor, "run_processing") as fake_run:
            result = CliRunner().invoke(
                cli, ["genre-sync", str(audio_dir), "--dry", *extra]
            )
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs

    def test_the_default_run_is_flat(self, tmp_path: Path) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert self._delivered(tmp_path)["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path, "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path, "--no-recursive")["recursive"] is False
