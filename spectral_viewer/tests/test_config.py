"""Tests for the Spectral Viewer's shared saved preferences.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-7).
All seven settings live in one top-level shared store with a one-time read of
an old nested ``card_settings`` copy.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from spectral_viewer.core import parameters
from spectral_viewer.utils import config as prefs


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
    def test_missing_store_returns_the_spec_defaults(
        self, isolated_preferences: Path
    ) -> None:
        assert prefs.load_output_dir() == ""
        assert prefs.load_start_s() == "0"
        assert prefs.load_end_s() == "0"
        assert prefs.load_max_freq() == "0"
        assert prefs.load_db_range() == "80"
        assert prefs.load_n_fft() == "2048"
        assert prefs.load_cmap() == "magma"

    def test_preference_savers_cover_every_parameter(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }


class TestRoundTrip:
    def test_each_setting_saves_and_loads_at_top_level(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_output_dir("  D:/exports  ")
        prefs.save_start_s("1.50")
        prefs.save_end_s(2.5)
        prefs.save_max_freq("4000")
        prefs.save_db_range("60.5")
        prefs.save_n_fft("1000")
        prefs.save_cmap("viridis")

        assert prefs.load_output_dir() == "D:/exports"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "2.5"
        assert prefs.load_max_freq() == "4000"
        assert prefs.load_db_range() == "60"
        assert prefs.load_n_fft() == "1024"
        assert prefs.load_cmap() == "viridis"
        data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        for spec in parameters.PARAMETERS:
            assert spec.saved_key in data
        assert "card_settings" not in data

    def test_invalid_saved_values_fall_back_to_defaults(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "spectral_output_dir": 7,
                    "spectral_start_s": "later",
                    "spectral_end_s": "",
                    "spectral_max_freq": "nan",
                    "spectral_db_range": "999",
                    "spectral_n_fft": "wide",
                    "spectral_cmap": "nope",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_output_dir() == ""
        assert prefs.load_start_s() == "0"
        assert prefs.load_end_s() == "0"
        assert prefs.load_max_freq() == "0"
        assert prefs.load_db_range() == "80"
        assert prefs.load_n_fft() == "2048"
        assert prefs.load_cmap() == "magma"


class TestLegacyNestedCardValues:
    def test_old_nested_card_values_are_read_once(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "spectral_output_dir": "D:/old",
                        "spectral_start_s": "1.5",
                        "spectral_end_s": "2.5",
                        "spectral_max_freq": "4000",
                        "spectral_db_range": "60",
                        "spectral_n_fft": "4096",
                        "spectral_cmap": "viridis",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_output_dir() == "D:/old"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "2.5"
        assert prefs.load_max_freq() == "4000"
        assert prefs.load_db_range() == "60"
        assert prefs.load_n_fft() == "4096"
        assert prefs.load_cmap() == "viridis"

    def test_a_shared_value_wins_over_the_legacy_copy(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "spectral_cmap": "plasma",
                    "card_settings": {"spectral_cmap": "viridis"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_cmap() == "plasma"


class TestRunSettings:
    def test_resolve_run_settings_loads_saved_values_and_validates(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_start_s("-1")

        values, problem = prefs.resolve_run_settings({}, set())

        assert values["start_s"] == -1.0
        assert values["end_s"] == 0.0
        assert values["n_fft"] == 2048
        assert problem == "Start must be 0 or greater."

    def test_resolve_run_settings_uses_given_values(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_start_s("0.5")
        prefs.save_end_s("0.7")

        values, problem = prefs.resolve_run_settings(
            {"start_s": 2.0, "end_s": 1.0, "max_freq": 0.0},
            {"start_s", "end_s", "max_freq"},
        )

        assert values["start_s"] == 2.0
        assert values["end_s"] == 1.0
        assert values["max_freq"] == 0.0
        assert problem == "End must be later than start."
