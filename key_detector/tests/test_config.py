"""Tests for key_detector.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-6).
All four settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from key_detector.core import parameters
from key_detector.utils import config as key_config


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
    def test_fresh_config_reads_the_canonical_defaults(self) -> None:
        assert key_config.load_recursive() is False
        assert key_config.load_duration() == "90"
        assert key_config.load_parallel() is False
        assert key_config.load_workers() == str(parameters.WORKERS.default)

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.DURATION.saved_key, "999")
        suite_config.save_value(parameters.PARALLEL.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.WORKERS.saved_key, "12")
        suite_config._invalidate_cache()

        assert key_config.load_recursive() is False
        assert key_config.load_duration() == "90"
        assert key_config.load_parallel() is False
        assert key_config.load_workers() == str(parameters.WORKERS.default)


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        key_config.save_recursive(True)
        key_config.save_duration("50")
        key_config.save_parallel(True)
        key_config.save_workers(2)

        assert key_config.load_recursive() is True
        assert key_config.load_duration() == "50"
        assert key_config.load_parallel() is True
        assert key_config.load_workers() == "2"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["key_recursive"] is True
        assert data["key_duration"] == "50"
        assert data["key_parallel_mode"] is True
        assert data["key_max_workers"] == "2"

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(key_config.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }


class TestLegacyCardFallback:
    def test_old_nested_card_values_are_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "key_recursive": True,
                        "key_duration": "120",
                        "key_parallel": True,
                        "key_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert key_config.load_recursive() is True
        assert key_config.load_duration() == "120"
        assert key_config.load_parallel() is True
        assert key_config.load_workers() == "2"
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "key_duration" not in data

        key_config.save_duration("50")
        assert key_config.load_duration() == "50"
        assert key_config.load_parallel() is True

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "key_parallel_mode": True,
                    "card_settings": {"key_parallel": False},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert key_config.load_parallel() is True
