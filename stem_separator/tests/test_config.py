"""Tests for the Stem Separator's shared saved preferences.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from audio_suite_shared import suite_config
from stem_separator.core import parameters
from stem_separator.utils import config as prefs


@pytest.fixture()
def isolated_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the shared preference store at a scratch file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def test_a_fresh_store_returns_the_shared_defaults(
    isolated_preferences: Path,
) -> None:
    assert prefs.load_recursive() is False
    assert prefs.load_output_dir() == ""
    assert prefs.load_format() == "wav"
    assert prefs.load_bit_depth() == "16"
    assert prefs.load_sample_rate() == "model"
    assert prefs.load_model() == "htdemucs"
    assert prefs.load_device() == "auto"
    assert prefs.load_two_stem() is False
    for stem in parameters.SIX_STEM_NAMES:
        assert getattr(prefs, f"load_{stem}")() is True
    assert prefs.load_mix() is False


def test_all_fifteen_settings_round_trip_in_the_shared_store(
    isolated_preferences: Path,
) -> None:
    prefs.save_recursive(True)
    prefs.save_output_dir("  D:/stems  ")
    prefs.save_format("flac")
    prefs.save_bit_depth("24")
    prefs.save_sample_rate("source")
    prefs.save_model("htdemucs_6s")
    prefs.save_device("cpu")
    prefs.save_two_stem(True)
    prefs.save_vocals(False)
    prefs.save_drums(True)
    prefs.save_bass(False)
    prefs.save_other(True)
    prefs.save_guitar(False)
    prefs.save_piano(True)
    prefs.save_mix(True)

    assert prefs.load_recursive() is True
    assert prefs.load_output_dir() == "D:/stems"
    assert prefs.load_format() == "flac"
    assert prefs.load_bit_depth() == "24"
    assert prefs.load_sample_rate() == "source"
    assert prefs.load_model() == "htdemucs_6s"
    assert prefs.load_device() == "cpu"
    assert prefs.load_two_stem() is True
    assert prefs.load_vocals() is False
    assert prefs.load_drums() is True
    assert prefs.load_bass() is False
    assert prefs.load_other() is True
    assert prefs.load_guitar() is False
    assert prefs.load_piano() is True
    assert prefs.load_mix() is True

    data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
    assert data["stem_recursive"] is True
    assert data["stem_separator_output_dir"] == "D:/stems"
    assert data["stem_separator_format"] == "flac"
    assert data["stem_separator_bit_depth"] == "24"
    assert data["stem_separator_sample_rate"] == "source"
    assert data["stem_separator_model"] == "htdemucs_6s"
    assert data["stem_separator_device"] == "cpu"
    assert data["stem_separator_two_stem"] is True
    assert data["stem_separator_vocals"] is False
    assert data["stem_separator_piano"] is True
    assert data["stem_separator_mix"] is True


def test_every_spec_has_a_saver() -> None:
    assert set(prefs.PREFERENCE_SAVERS) == {spec.key for spec in parameters.PARAMETERS}


def test_invalid_saved_choices_fall_back_to_their_spec_defaults(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "stem_recursive": "yes",
                "stem_separator_output_dir": 42,
                "stem_separator_format": "ogg",
                "stem_separator_bit_depth": "32",
                "stem_separator_sample_rate": "48000",
                "stem_separator_model": "mdx",
                "stem_separator_device": "tpu",
                "stem_separator_two_stem": "true",
                "stem_separator_vocals": 0,
                "stem_separator_mix": 1,
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_recursive() is False
    assert prefs.load_output_dir() == ""
    assert prefs.load_format() == "wav"
    assert prefs.load_bit_depth() == "16"
    assert prefs.load_sample_rate() == "model"
    assert prefs.load_model() == "htdemucs"
    assert prefs.load_device() == "auto"
    assert prefs.load_two_stem() is False
    assert prefs.load_vocals() is True
    assert prefs.load_mix() is False


def test_old_nested_card_values_are_read_until_a_shared_value_is_saved(
    isolated_preferences: Path, root: Any
) -> None:
    legacy: dict[str, object] = {
        "stem_recursive": True,
        "stem_separator_output_dir": "D:/old-stems",
        "stem_separator_format": "flac",
        "stem_separator_bit_depth": "24",
        "stem_separator_sample_rate": "source",
        "stem_separator_model": "htdemucs_6s",
        "stem_separator_device": "cpu",
        "stem_separator_two_stem": True,
        "stem_separator_vocals": False,
        "stem_separator_drums": False,
        "stem_separator_bass": True,
        "stem_separator_other": False,
        "stem_separator_guitar": True,
        "stem_separator_piano": False,
        "stem_separator_mix": True,
    }
    isolated_preferences.write_text(
        json.dumps({"card_settings": legacy}), encoding="utf-8"
    )
    suite_config._invalidate_cache()

    assert prefs.load_recursive() is True
    assert prefs.load_output_dir() == "D:/old-stems"
    assert prefs.load_format() == "flac"
    assert prefs.load_bit_depth() == "24"
    assert prefs.load_sample_rate() == "source"
    assert prefs.load_model() == "htdemucs_6s"
    assert prefs.load_device() == "cpu"
    assert prefs.load_two_stem() is True
    assert prefs.load_vocals() is False
    assert prefs.load_drums() is False
    assert prefs.load_bass() is True
    assert prefs.load_other() is False
    assert prefs.load_guitar() is True
    assert prefs.load_piano() is False
    assert prefs.load_mix() is True
