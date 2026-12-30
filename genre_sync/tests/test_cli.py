"""Tests for genre_sync.cli - the command's own options.

Changed in 3.2.0: the sub-folder scope switch is asserted to be offered,
defaulted and forwarded to the run.
Changed in 4.1.0: W3-10 makes an omitted --recursive use the shared saved scope
while an explicit flag still overrides it for that run.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.cli_app import cli


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep the command away from the developer's real suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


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

    def test_the_saved_scope_is_the_default(
        self, tmp_path: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text('{"genre_sync_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        assert self._delivered(tmp_path)["recursive"] is True

    def test_an_explicit_scope_beats_the_saved_one(
        self, tmp_path: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text('{"genre_sync_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        assert self._delivered(tmp_path, "--no-recursive")["recursive"] is False

    def test_an_old_nested_card_value_is_read_as_the_default(
        self, tmp_path: Path, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            '{"card_settings": {"genre_sync_recursive": true}}', encoding="utf-8"
        )
        suite_config._invalidate_cache()

        assert self._delivered(tmp_path)["recursive"] is True
