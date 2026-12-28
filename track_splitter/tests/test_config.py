"""Saved Track Splitter preferences: defaults, round trips and migration.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-1).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from track_splitter.core.models import DEFAULT_NAMING
from track_splitter.utils import config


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

    def test_every_preference_starts_at_its_default(self) -> None:
        assert config.load_output_dir() == ""
        assert config.load_min_silence() == "700"
        assert config.load_silence_db() == "-45"
        assert config.load_min_track() == "5000"
        assert config.load_boundary() == "midpoint"
        assert config.load_naming() == DEFAULT_NAMING
        assert config.load_cue() is True


class TestRoundTrip:
    """Each preference saves under its shared key and reads back."""

    def test_all_seven_preferences_round_trip(self, isolated_config: Path) -> None:
        config.save_output_dir("D:/Split")
        config.save_min_silence("900")
        config.save_silence_db("-40")
        config.save_min_track("3000")
        config.save_boundary("end")
        config.save_naming("{track} - {title}")
        config.save_cue(False)

        assert config.load_output_dir() == "D:/Split"
        assert config.load_min_silence() == "900"
        assert config.load_silence_db() == "-40"
        assert config.load_min_track() == "3000"
        assert config.load_boundary() == "end"
        assert config.load_naming() == "{track} - {title}"
        assert config.load_cue() is False
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["track_splitter_output_dir"] == "D:/Split"
        assert data["track_splitter_min_silence"] == "900"
        assert data["track_splitter_silence_db"] == "-40"
        assert data["track_splitter_min_track"] == "3000"
        assert data["track_splitter_boundary"] == "end"
        assert data["track_splitter_naming"] == "{track} - {title}"
        assert data["track_splitter_cue"] is False


class TestInvalidStoredValues:
    """A bad stored value falls back to the product default."""

    def test_unusable_values_are_ignored(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "track_splitter_output_dir": 123,
                    "track_splitter_min_silence": "soon",
                    "track_splitter_silence_db": "0",
                    "track_splitter_min_track": "-1",
                    "track_splitter_boundary": "middle",
                    "track_splitter_naming": "",
                    "track_splitter_cue": "yes",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_output_dir() == ""
        assert config.load_min_silence() == "700"
        assert config.load_silence_db() == "-45"
        assert config.load_min_track() == "5000"
        assert config.load_boundary() == "midpoint"
        assert config.load_naming() == DEFAULT_NAMING
        assert config.load_cue() is True


class TestMigrationFromCardSettings:
    """The old nested card copy is read until the shared keys are saved."""

    def test_old_nested_values_are_read_and_top_level_wins_later(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "track_splitter_output_dir": "D:/Old",
                        "track_splitter_min_silence": "900",
                        "track_splitter_silence_db": "-40",
                        "track_splitter_min_track": "3000",
                        "track_splitter_boundary": "start",
                        "track_splitter_naming": "{track} - {title}",
                        "track_splitter_cue": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_output_dir() == "D:/Old"
        assert config.load_min_silence() == "900"
        assert config.load_silence_db() == "-40"
        assert config.load_min_track() == "3000"
        assert config.load_boundary() == "start"
        assert config.load_naming() == "{track} - {title}"
        assert config.load_cue() is False
        # A read does not rewrite the file; the first save lands the key.
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert "track_splitter_output_dir" not in data
        config.save_output_dir("D:/New")
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["track_splitter_output_dir"] == "D:/New"


class TestSliderCanonicalText:
    """Audit: legacy decimal slider text loads as whole-step canonical text."""

    def test_decimal_text_from_an_old_slider_loads_as_whole_text(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "track_splitter_min_silence": "900.0",
                    "track_splitter_silence_db": "-40.0",
                    "track_splitter_min_track": "3000.0",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert config.load_min_silence() == "900"
        assert config.load_silence_db() == "-40"
        assert config.load_min_track() == "3000"

    def test_save_snaps_to_the_step_and_bounds(self) -> None:
        config.save_min_silence("904.0")
        config.save_silence_db("0")
        config.save_min_track("-50")

        assert config.load_min_silence() == "900"
        assert config.load_silence_db() == "-45"
        assert config.load_min_track() == "5000"
