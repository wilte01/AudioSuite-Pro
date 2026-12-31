"""Tests for the Audio Joiner's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from audio_joiner.core import parameters
from audio_joiner.utils import config as prefs
from audio_suite_shared import suite_config


@pytest.fixture()
def cfg_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_a_fresh_store_returns_the_shared_defaults(self, cfg_path: Path) -> None:
        assert prefs.load_order() == ""
        assert prefs.load_output() == ""
        assert prefs.load_gap_ms() == "0"
        assert prefs.load_crossfade_ms() == "0"
        assert prefs.load_copy() is True


class TestRoundTrip:
    def test_every_saved_value_round_trips(self, cfg_path: Path) -> None:
        prefs.save_order("b.wav,a.wav")
        prefs.save_output("D:/Music/set.flac")
        prefs.save_gap_ms("300")
        prefs.save_crossfade_ms("0")
        prefs.save_copy(False)

        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == "D:/Music/set.flac"
        assert prefs.load_gap_ms() == "300"
        assert prefs.load_crossfade_ms() == "0"
        assert prefs.load_copy() is False

    def test_a_saved_slider_value_is_canonical(self, cfg_path: Path) -> None:
        prefs.save_gap_ms("500.0")
        assert prefs.load_gap_ms() == "500"

    def test_an_unusable_saved_slider_value_falls_back(self, cfg_path: Path) -> None:
        prefs.save_gap_ms("soon")
        assert prefs.load_gap_ms() == "0"

    def test_order_and_output_are_trimmed(self, cfg_path: Path) -> None:
        prefs.save_order("  b.wav,a.wav  ")
        prefs.save_output("  out.wav  ")

        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == "out.wav"

    def test_the_savers_cover_every_parameter(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }


class TestLegacyCardSettings:
    def test_old_nested_card_values_are_read_once(self, cfg_path: Path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "audio_joiner_order": "b.wav,a.wav",
                        "audio_joiner_output": "old.wav",
                        "audio_joiner_gap_ms": "400",
                        "audio_joiner_crossfade_ms": "0",
                        "audio_joiner_copy": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == "old.wav"
        assert prefs.load_gap_ms() == "400"
        assert prefs.load_crossfade_ms() == "0"
        assert prefs.load_copy() is False

    def test_a_shared_save_replaces_the_legacy_fallback(self, cfg_path: Path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "audio_joiner_gap_ms": "400",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        prefs.save_gap_ms("700")

        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["audio_joiner_gap_ms"] == "700"
        assert prefs.load_gap_ms() == "700"
