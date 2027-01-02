"""Tests for asx_extractor.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-14).
The saved scope lives in one top-level shared key, reads an old nested
``card_settings`` copy until a shared value is saved, and exposes the saver
table the window and card trace.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

import audio_suite_shared.suite_config as suite_config
from asx_extractor.core import parameters
from asx_extractor.utils import config as asx_config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every test away from the developer's suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_fresh_config_reads_the_canonical_default(self) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert asx_config.load_recursive() is DEFAULT_RECURSIVE_SCAN

    def test_unusable_stored_value_falls_back_to_the_default(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config._invalidate_cache()

        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert asx_config.load_recursive() is DEFAULT_RECURSIVE_SCAN


class TestSharedRoundTrip:
    def test_the_scope_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        asx_config.save_recursive(True)

        assert asx_config.load_recursive() is True
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is True

    def test_saving_a_string_falls_back_to_the_real_default(
        self, isolated_config: Path
    ) -> None:
        asx_config.save_recursive("yes")

        assert asx_config.load_recursive() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is False

    def test_a_failed_write_does_not_raise(self) -> None:
        with patch(
            "audio_suite_shared.suite_config.save_value",
            side_effect=PermissionError("mock"),
        ):
            asx_config.save_recursive(True)

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(asx_config.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }
        for spec in parameters.PARAMETERS:
            assert callable(asx_config.PREFERENCE_SAVERS[spec.key])


class TestLegacyCardFallback:
    def test_old_nested_card_value_is_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"card_settings": {"asx_recursive": True}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert asx_config.load_recursive() is True
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "asx_recursive" not in data

        asx_config.save_recursive(False)
        assert asx_config.load_recursive() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is False

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "asx_recursive": False,
                    "card_settings": {"asx_recursive": True},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert asx_config.load_recursive() is False
