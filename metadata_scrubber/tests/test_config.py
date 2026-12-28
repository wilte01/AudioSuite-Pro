"""Tests for metadata_scrubber.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-1).
The four switches save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from metadata_scrubber.core import parameters
from metadata_scrubber.utils import config as scrubber_config

_OLD_CARD_KEYS = {
    parameters.RECURSIVE.saved_key: "scrubber_recursive",
    parameters.PRESERVE_LYRICS.saved_key: "scrubber_preserve_lyrics",
    parameters.PRESERVE_ALBUM_ARTIST.saved_key: "scrubber_preserve_album_artist",
    parameters.PRESERVE_EMBEDDED_ART.saved_key: "scrubber_preserve_embedded_art",
}


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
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
        assert scrubber_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert scrubber_config.load_preserve_lyrics() is True
        assert scrubber_config.load_preserve_album_artist() is True
        assert scrubber_config.load_preserve_embedded_art() is True

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        for key in _OLD_CARD_KEYS:
            suite_config.save_value(key, "not-a-boolean")
        suite_config._invalidate_cache()

        assert scrubber_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert scrubber_config.load_preserve_lyrics() is True
        assert scrubber_config.load_preserve_album_artist() is True
        assert scrubber_config.load_preserve_embedded_art() is True


class TestSharedRoundTrip:
    def test_every_switch_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        scrubber_config.save_recursive(True)
        scrubber_config.save_preserve_lyrics(False)
        scrubber_config.save_preserve_album_artist(False)
        scrubber_config.save_preserve_embedded_art(False)

        assert scrubber_config.load_recursive() is True
        assert scrubber_config.load_preserve_lyrics() is False
        assert scrubber_config.load_preserve_album_artist() is False
        assert scrubber_config.load_preserve_embedded_art() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert {key: data[key] for key in _OLD_CARD_KEYS} == {
            "metadata_scrubber_recursive": True,
            "metadata_scrubber_preserve_lyrics": False,
            "metadata_scrubber_preserve_album_artist": False,
            "metadata_scrubber_preserve_embedded_art": False,
        }


class TestLegacyCardFallback:
    def test_old_nested_card_values_are_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "scrubber_recursive": True,
                        "scrubber_preserve_lyrics": False,
                        "scrubber_preserve_album_artist": False,
                        "scrubber_preserve_embedded_art": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert scrubber_config.load_recursive() is True
        assert scrubber_config.load_preserve_lyrics() is False
        assert scrubber_config.load_preserve_album_artist() is False
        assert scrubber_config.load_preserve_embedded_art() is False

        scrubber_config.save_preserve_lyrics(True)
        assert scrubber_config.load_preserve_lyrics() is True
        assert scrubber_config.load_recursive() is True

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "metadata_scrubber_preserve_lyrics": True,
                    "card_settings": {"scrubber_preserve_lyrics": False},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert scrubber_config.load_preserve_lyrics() is True
