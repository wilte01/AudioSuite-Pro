"""Tests for Waveform Editor's shared saved preferences.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-6).
Every setting is stored once in the shared top-level store, reads an old
nested ``card_settings`` copy when no shared value exists, and returns a
canonical value whichever surface saved it.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from waveform_editor.core import parameters
from waveform_editor.utils import config as prefs


@pytest.fixture()
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Point the shared preference store at a scratch file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_a_fresh_store_returns_the_spec_defaults(
        self, isolated_preferences: Path
    ) -> None:
        assert prefs.load_edits() == ""
        assert prefs.load_in_place() is False
        assert prefs.load_output_dir() == ""
        assert prefs.load_format() == "auto"


class TestRoundTrip:
    def test_saved_values_load_back_normalized(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_edits(" crop:0-1,gain:-3 ")
        prefs.save_in_place(True)
        prefs.save_output_dir(" D:/out ")
        prefs.save_format("flac")

        assert prefs.load_edits() == "crop:0-1,gain:-3"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/out"
        assert prefs.load_format() == "flac"

        data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        assert data["waveform_edits"] == "crop:0-1,gain:-3"
        assert data["waveform_in_place"] is True
        assert data["waveform_output_dir"] == "D:/out"
        assert data["waveform_format"] == "flac"

    def test_bad_saved_values_fall_back_to_defaults(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "waveform_edits": 5,
                    "waveform_in_place": "yes",
                    "waveform_output_dir": 7,
                    "waveform_format": "mp3",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_edits() == ""
        assert prefs.load_in_place() is False
        assert prefs.load_output_dir() == ""
        assert prefs.load_format() == "auto"


class TestLegacyFallback:
    def test_nested_card_settings_seed_the_loaders_until_shared_is_saved(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "waveform_edits": "delete:1-2",
                        "waveform_in_place": True,
                        "waveform_output_dir": "D:/legacy",
                        "waveform_format": "flac",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_edits() == "delete:1-2"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/legacy"
        assert prefs.load_format() == "flac"

        prefs.save_output_dir("D:/shared")
        assert prefs.load_output_dir() == "D:/shared"
        assert prefs.load_edits() == "delete:1-2"


class TestSaverTable:
    def test_every_parameter_has_a_saver(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }

    def test_savers_write_through_the_shared_store(
        self, isolated_preferences: Path
    ) -> None:
        savers = prefs.PREFERENCE_SAVERS
        savers["edits"]("gain:-3")
        savers["in_place"](True)
        savers["output_dir"]("D:/card")
        savers["format"]("wav")

        assert prefs.load_edits() == "gain:-3"
        assert prefs.load_in_place() is True
        assert prefs.load_output_dir() == "D:/card"
        assert prefs.load_format() == "wav"
