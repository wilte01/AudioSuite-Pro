"""Tests for mood_analyzer.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-7).
All four settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from mood_analyzer.core import parameters
from mood_analyzer.utils import config as mood_config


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
        assert mood_config.load_recursive() is False
        assert mood_config.load_duration() == "90"
        assert mood_config.load_parallel() is False
        assert mood_config.load_workers() == str(parameters.WORKERS.default)

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.DURATION.saved_key, "999")
        suite_config.save_value(parameters.PARALLEL.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.WORKERS.saved_key, "12")
        suite_config._invalidate_cache()

        assert mood_config.load_recursive() is False
        assert mood_config.load_duration() == "90"
        assert mood_config.load_parallel() is False
        assert mood_config.load_workers() == str(parameters.WORKERS.default)


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        mood_config.save_recursive(True)
        mood_config.save_duration("50")
        mood_config.save_parallel(True)
        mood_config.save_workers(2)

        assert mood_config.load_recursive() is True
        assert mood_config.load_duration() == "50"
        assert mood_config.load_parallel() is True
        assert mood_config.load_workers() == "2"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["mood_recursive"] is True
        assert data["mood_duration"] == "50"
        assert data["mood_parallel_mode"] is True
        assert data["mood_max_workers"] == "2"

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(mood_config.PREFERENCE_SAVERS) == {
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
                        "mood_recursive": True,
                        "mood_duration": "120",
                        "mood_parallel": True,
                        "mood_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert mood_config.load_recursive() is True
        assert mood_config.load_duration() == "120"
        assert mood_config.load_parallel() is True
        assert mood_config.load_workers() == "2"
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "mood_duration" not in data

        mood_config.save_duration("50")
        assert mood_config.load_duration() == "50"
        assert mood_config.load_parallel() is True

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "mood_parallel_mode": True,
                    "card_settings": {"mood_parallel": False},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert mood_config.load_parallel() is True
