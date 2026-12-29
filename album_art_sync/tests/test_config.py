"""Tests for album_art_sync.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-4).
All five settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from album_art_sync.core import parameters
from album_art_sync.utils import config as album_art_config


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
        assert album_art_config.load_recursive() is False
        assert album_art_config.load_embed_size() == "800"
        assert album_art_config.load_min_dimension() == "500"
        assert album_art_config.load_match_threshold() == "0.85"
        assert album_art_config.load_purge() is True

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.EMBED_SIZE.saved_key, "900")
        suite_config.save_value(parameters.MIN_DIMENSION.saved_key, "700")
        suite_config.save_value(parameters.MATCH_THRESHOLD.saved_key, "0.75")
        suite_config.save_value(parameters.PURGE.saved_key, "not-a-boolean")
        suite_config._invalidate_cache()

        assert album_art_config.load_recursive() is False
        assert album_art_config.load_embed_size() == "800"
        assert album_art_config.load_min_dimension() == "500"
        assert album_art_config.load_match_threshold() == "0.85"
        assert album_art_config.load_purge() is True


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        album_art_config.save_recursive(True)
        album_art_config.save_embed_size("1200")
        album_art_config.save_min_dimension("800")
        album_art_config.save_match_threshold(0.9)
        album_art_config.save_purge(False)

        assert album_art_config.load_recursive() is True
        assert album_art_config.load_embed_size() == "1200"
        assert album_art_config.load_min_dimension() == "800"
        assert album_art_config.load_match_threshold() == "0.90"
        assert album_art_config.load_purge() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["album_art_sync_recursive"] is True
        assert data["album_art_sync_embed_size"] == "1200"
        assert data["album_art_sync_min_dimension"] == "800"
        assert data["album_art_sync_match_threshold"] == "0.90"
        assert data["album_art_sync_purge"] is False

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(album_art_config.PREFERENCE_SAVERS) == {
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
                        "art_sync_recursive": True,
                        "art_res": "1200",
                        "art_min_dim": "800",
                        "art_match_threshold": "0.90",
                        "art_purge": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert album_art_config.load_recursive() is True
        assert album_art_config.load_embed_size() == "1200"
        assert album_art_config.load_min_dimension() == "800"
        assert album_art_config.load_match_threshold() == "0.90"
        assert album_art_config.load_purge() is False
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "album_art_sync_recursive" not in data
        assert "album_art_sync_embed_size" not in data

        album_art_config.save_embed_size("600")
        assert album_art_config.load_embed_size() == "600"
        assert album_art_config.load_min_dimension() == "800"

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "album_art_sync_purge": False,
                    "card_settings": {"art_purge": True},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert album_art_config.load_purge() is False
