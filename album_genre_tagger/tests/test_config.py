"""Tests for album_genre_tagger.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-3).
Both settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from album_genre_tagger.core import parameters
from album_genre_tagger.utils import config as album_genre_config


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
        assert album_genre_config.load_recursive() is False
        assert album_genre_config.load_min_coverage() == "50"

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.MIN_COVERAGE.saved_key, "bogus")
        suite_config._invalidate_cache()

        assert album_genre_config.load_recursive() is False
        assert album_genre_config.load_min_coverage() == "50"

        suite_config.save_value(parameters.MIN_COVERAGE.saved_key, "101")
        suite_config._invalidate_cache()
        assert album_genre_config.load_min_coverage() == "50"


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        album_genre_config.save_recursive(True)
        album_genre_config.save_min_coverage(75)

        assert album_genre_config.load_recursive() is True
        assert album_genre_config.load_min_coverage() == "75"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["album_genre_recursive"] is True
        assert data["album_genre_coverage"] == "75"

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(album_genre_config.PREFERENCE_SAVERS) == {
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
                        "album_genre_recursive": True,
                        "album_genre_coverage": "75",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert album_genre_config.load_recursive() is True
        assert album_genre_config.load_min_coverage() == "75"
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "album_genre_recursive" not in data
        assert "album_genre_coverage" not in data

        album_genre_config.save_min_coverage(60)
        assert album_genre_config.load_min_coverage() == "60"
        assert album_genre_config.load_recursive() is True

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "album_genre_coverage": "80",
                    "card_settings": {"album_genre_coverage": "25"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert album_genre_config.load_min_coverage() == "80"
