"""Saved Album Art Normalizer preferences: defaults, round trips and migration.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-4).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from album_art_normalizer.utils import config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the shared config at a temp file for every test."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    """A fresh profile reads the product defaults."""

    def test_both_preferences_start_at_their_defaults(self) -> None:
        assert config.load_size() == "800"
        assert config.load_recursive() is DEFAULT_RECURSIVE_SCAN


class TestRoundTrip:
    """Each preference saves under its shared key and reads back."""

    def test_both_preferences_round_trip(self, isolated_config: Path) -> None:
        config.save_size("1200")
        config.save_recursive(True)

        assert config.load_size() == "1200"
        assert config.load_recursive() is True
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["art_normalizer_size"] == "1200"
        assert data["art_normalizer_recursive"] is True

    @pytest.mark.parametrize(
        ("size", "expected"),
        [("600", "600"), (1000, "1000"), ("800×800", "800"), ("999", "800")],
    )
    def test_save_size_keeps_the_stored_number(
        self, size: str | int, expected: str
    ) -> None:
        config.save_size(size)
        assert config.load_size() == expected

    def test_save_size_falls_back_to_the_default_stop(self) -> None:
        config.save_size("not-a-size")
        assert config.load_size() == "800"


class TestInvalidStoredValues:
    """A bad stored value falls back to the product default."""

    def test_unusable_values_are_ignored(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "art_normalizer_size": "999",
                    "art_normalizer_recursive": "yes",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_size() == "800"
        assert config.load_recursive() is DEFAULT_RECURSIVE_SCAN

    @pytest.mark.parametrize("stored", [True, None, 900, "", "wide"])
    def test_a_bad_size_reads_as_800(
        self, isolated_config: Path, stored: object
    ) -> None:
        isolated_config.write_text(
            json.dumps({"art_normalizer_size": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert config.load_size() == "800"


class TestMigrationFromCardSettings:
    """The old nested card copy is read until the shared keys are saved."""

    def test_old_nested_values_are_read_and_top_level_wins_later(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "art_normalizer_size": "1200",
                        "art_normalizer_recursive": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_size() == "1200"
        assert config.load_recursive() is True
        # A read does not rewrite the file; the first save lands the key.
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert "art_normalizer_size" not in data
        config.save_size("600")
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["art_normalizer_size"] == "600"
