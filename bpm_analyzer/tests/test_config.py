"""Tests for bpm_analyzer.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-5).
All six settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from bpm_analyzer.core import parameters
from bpm_analyzer.utils import config as bpm_config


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
        assert bpm_config.load_recursive() is False
        assert bpm_config.load_bpm_min() == "75"
        assert bpm_config.load_bpm_max() == "175"
        assert bpm_config.load_duration() == "30"
        assert bpm_config.load_parallel() is False
        assert bpm_config.load_workers() == str(parameters.WORKERS.default)

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.BPM_MIN.saved_key, "10")
        suite_config.save_value(parameters.BPM_MAX.saved_key, "999")
        suite_config.save_value(parameters.DURATION.saved_key, "25")
        suite_config.save_value(parameters.PARALLEL.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.WORKERS.saved_key, "12")
        suite_config._invalidate_cache()

        assert bpm_config.load_recursive() is False
        assert bpm_config.load_bpm_min() == "75"
        assert bpm_config.load_bpm_max() == "175"
        assert bpm_config.load_duration() == "30"
        assert bpm_config.load_parallel() is False
        assert bpm_config.load_workers() == str(parameters.WORKERS.default)


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        bpm_config.save_recursive(True)
        bpm_config.save_bpm_min("60")
        bpm_config.save_bpm_max(200)
        bpm_config.save_duration("50")
        bpm_config.save_parallel(True)
        bpm_config.save_workers(2)

        assert bpm_config.load_recursive() is True
        assert bpm_config.load_bpm_min() == "60"
        assert bpm_config.load_bpm_max() == "200"
        assert bpm_config.load_duration() == "50"
        assert bpm_config.load_parallel() is True
        assert bpm_config.load_workers() == "2"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["bpm_recursive"] is True
        assert data["bpm_min"] == "60"
        assert data["bpm_max"] == "200"
        assert data["bpm_duration"] == "50"
        assert data["bpm_parallel_mode"] is True
        assert data["bpm_max_workers"] == "2"

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(bpm_config.PREFERENCE_SAVERS) == {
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
                        "bpm_recursive": True,
                        "bpm_range_min": "60",
                        "bpm_range_max": "200",
                        "bpm_duration": "50",
                        "bpm_parallel": True,
                        "bpm_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert bpm_config.load_recursive() is True
        assert bpm_config.load_bpm_min() == "60"
        assert bpm_config.load_bpm_max() == "200"
        assert bpm_config.load_duration() == "50"
        assert bpm_config.load_parallel() is True
        assert bpm_config.load_workers() == "2"
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "bpm_min" not in data

        bpm_config.save_bpm_min("90")
        assert bpm_config.load_bpm_min() == "90"
        assert bpm_config.load_bpm_max() == "200"

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "bpm_parallel_mode": True,
                    "card_settings": {"bpm_parallel": False},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert bpm_config.load_parallel() is True
