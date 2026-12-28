"""Shared saved preferences for the Music Format Converter (audit).

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md audit).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from audio_suite_shared import suite_config
from music_format_converter.utils import config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_every_preference_starts_at_its_parameter_default(self) -> None:
        assert config.load_output_dir() == ""
        assert config.load_output_format() == "mp3"
        assert config.load_overwrite() == "ask"
        assert config.load_card_overwrite() == "replace"
        assert config.load_copy_stream() is False
        assert config.load_quality() == "highest"
        assert config.load_rate_mode() == "auto"
        assert config.load_bitrate() == ""
        assert config.load_sample_rate() == "source"
        assert config.load_resampler() == "soxr"
        assert config.load_bit_depth() == "auto"
        assert config.load_delete_originals() is False
        assert config.load_normalize_mp3() is False
        assert config.load_target_lufs() == -16.0
        assert config.load_target_lufs_text() == "-16.0"
        assert config.load_dither() is True


class TestRoundTrip:
    def test_all_fourteen_preferences_round_trip(self, isolated_config: Path) -> None:
        config.save_output_dir("D:/Out")
        config.save_output_format("flac")
        config.save_overwrite("skip")
        config.save_copy_stream(True)
        config.save_quality("medium")
        config.save_rate_mode("vbr")
        config.save_bitrate("320")
        config.save_sample_rate("48000")
        config.save_resampler("swr")
        config.save_bit_depth("24")
        config.save_delete_originals(True)
        config.save_normalize_mp3(True)
        config.save_target_lufs("-14.5")
        config.save_dither(False)

        assert config.load_output_dir() == "D:/Out"
        assert config.load_output_format() == "flac"
        assert config.load_overwrite() == "skip"
        assert config.load_copy_stream() is True
        assert config.load_quality() == "medium"
        assert config.load_rate_mode() == "vbr"
        assert config.load_bitrate() == "320"
        assert config.load_sample_rate() == "48000"
        assert config.load_resampler() == "swr"
        assert config.load_bit_depth() == "24"
        assert config.load_delete_originals() is True
        assert config.load_normalize_mp3() is True
        assert config.load_target_lufs() == -14.5
        assert config.load_dither() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["converter_output_format"] == "flac"
        assert data["converter_target_lufs"] == -14.5
        assert data["converter_bitrate_kbps"] == "320"


class TestNormalization:
    def test_unsupported_output_format_and_bad_choices_fall_back(self) -> None:
        config.save_output_format("ape")
        config.save_overwrite("never")
        config.save_quality("ultra")
        config.save_sample_rate("12345")
        config.save_resampler("bogus")
        config.save_bit_depth("64")
        config.save_bitrate("abc")
        config.save_target_lufs("999")

        assert config.load_output_format() == "mp3"
        assert config.load_overwrite() == "ask"
        assert config.load_quality() == "highest"
        assert config.load_sample_rate() == "source"
        assert config.load_resampler() == "soxr"
        assert config.load_bit_depth() == "auto"
        assert config.load_bitrate() == ""
        assert config.load_target_lufs() == -5.0

    def test_target_loudness_snaps_to_its_half_point_step(self) -> None:
        config.save_target_lufs("-14.3")
        assert config.load_target_lufs() == -14.5
        assert config.load_target_lufs_text() == "-14.5"

    def test_bad_boolean_stored_value_falls_back(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps({"converter_dither": "no", "converter_copy_stream": 1}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_dither() is True
        assert config.load_copy_stream() is False


class TestLegacyNestedFallback:
    def test_all_fourteen_old_nested_values_are_read(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "converter_output_dir": "D:/Old",
                        "converter_output_format": "ogg",
                        "converter_overwrite": "ask",
                        "converter_copy_stream": True,
                        "converter_quality": "low",
                        "converter_rate_mode": "cbr",
                        "converter_bitrate_kbps": "192",
                        "converter_sample_rate": "96000",
                        "converter_resampler": "swr",
                        "converter_bit_depth": "16",
                        "converter_delete_originals": True,
                        "converter_normalize_mp3": True,
                        "converter_target_lufs": "-18.0",
                        "converter_dither": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_output_dir() == "D:/Old"
        assert config.load_output_format() == "ogg"
        assert config.load_overwrite() == "ask"
        assert config.load_card_overwrite() == "replace"
        assert config.load_copy_stream() is True
        assert config.load_quality() == "low"
        assert config.load_rate_mode() == "cbr"
        assert config.load_bitrate() == "192"
        assert config.load_sample_rate() == "96000"
        assert config.load_resampler() == "swr"
        assert config.load_bit_depth() == "16"
        assert config.load_delete_originals() is True
        assert config.load_normalize_mp3() is True
        assert config.load_target_lufs() == -18.0
        assert config.load_dither() is False

    def test_shared_top_level_value_wins_over_nested(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "converter_quality": "high",
                    "card_settings": {"converter_quality": "low"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_quality() == "high"
