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


class TestDefaults:
    """A fresh profile reads the product defaults."""

    def test_both_preferences_start_at_their_defaults(self) -> None:
        assert config.load_size() == "800"
        assert config.load_recursive() is DEFAULT_RECURSIVE_SCAN


class TestRoundTrip:
    """Each preference saves under its shared key and reads back."""

    def test_both_preferences_round_trip(self, scratch_suite_config: Path) -> None:
        config.save_size("1200")
        config.save_recursive(True)

        assert config.load_size() == "1200"
        assert config.load_recursive() is True
        data = json.loads(scratch_suite_config.read_text(encoding="utf-8"))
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

    def test_unusable_values_are_ignored(self, scratch_suite_config: Path) -> None:
        scratch_suite_config.write_text(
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
        self, scratch_suite_config: Path, stored: object
    ) -> None:
        scratch_suite_config.write_text(
            json.dumps({"art_normalizer_size": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert config.load_size() == "800"


class TestMigrationFromCardSettings:
    """The old nested card copy is read until the shared keys are saved."""

    def test_old_nested_values_are_read_and_top_level_wins_later(
        self, scratch_suite_config: Path
    ) -> None:
        scratch_suite_config.write_text(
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
        data = json.loads(scratch_suite_config.read_text(encoding="utf-8"))
        assert "art_normalizer_size" not in data
        config.save_size("600")
        data = json.loads(scratch_suite_config.read_text(encoding="utf-8"))
        assert data["art_normalizer_size"] == "600"
