"""Tests for replaygain_analyzer.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-2).
The four settings save once under the shared keys and read an old nested
``card_settings`` copy until the shared key is written.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from replaygain_analyzer.core import parameters
from replaygain_analyzer.utils import config as replaygain_config

_SHARED_KEYS = {
    parameters.RECURSIVE.saved_key: "rg_recursive",
    parameters.TARGET_LUFS.saved_key: "rg_lufs",
    parameters.TAG_MODE.saved_key: "rg_tag_mode",
    parameters.APPLY_GAIN.saved_key: "rg_apply_gain",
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
        assert replaygain_config.load_recursive() is False
        assert replaygain_config.load_target_lufs() == "-16.0"
        assert replaygain_config.load_tag_mode() == "auto"
        assert replaygain_config.load_apply_lossless_gain() is False

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config.save_value(parameters.TARGET_LUFS.saved_key, "bogus")
        suite_config.save_value(parameters.TAG_MODE.saved_key, "bogus")
        suite_config.save_value(parameters.APPLY_GAIN.saved_key, "not-a-boolean")
        suite_config._invalidate_cache()

        assert replaygain_config.load_recursive() is False
        assert replaygain_config.load_target_lufs() == "-16.0"
        assert replaygain_config.load_tag_mode() == "auto"
        assert replaygain_config.load_apply_lossless_gain() is False


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        replaygain_config.save_recursive(True)
        replaygain_config.save_target_lufs("-23")
        replaygain_config.save_tag_mode("R128")
        replaygain_config.save_apply_lossless_gain(True)

        assert replaygain_config.load_recursive() is True
        assert replaygain_config.load_target_lufs() == "-23.0"
        assert replaygain_config.load_tag_mode() == "r128"
        assert replaygain_config.load_apply_lossless_gain() is True
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert {key: data[key] for key in _SHARED_KEYS} == {
            "replaygain_recursive": True,
            "replaygain_target_lufs": "-23.0",
            "replaygain_tag_mode": "r128",
            "replaygain_apply_gain": True,
        }

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(replaygain_config.PREFERENCE_SAVERS) == {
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
                        "rg_recursive": True,
                        "rg_lufs": "-23",
                        "rg_tag_mode": "r128",
                        "rg_apply_gain": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert replaygain_config.load_recursive() is True
        assert replaygain_config.load_target_lufs() == "-23.0"
        assert replaygain_config.load_tag_mode() == "r128"
        assert replaygain_config.load_apply_lossless_gain() is True

        replaygain_config.save_target_lufs("-14.0")
        assert replaygain_config.load_target_lufs() == "-14.0"
        assert replaygain_config.load_tag_mode() == "r128"

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "replaygain_target_lufs": "-14.0",
                    "card_settings": {"rg_lufs": "-23.0"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert replaygain_config.load_target_lufs() == "-14.0"
