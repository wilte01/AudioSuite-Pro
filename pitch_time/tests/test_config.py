"""tests/test_config.py — W4-12 shared saved store locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-12).
"""

from __future__ import annotations

import json
from pathlib import Path

from audio_suite_shared import suite_config
from pitch_time.core import parameters
from pitch_time.utils import config as prefs


def test_an_empty_store_returns_the_spec_defaults() -> None:
    assert prefs.load_mode() == "tempo"
    assert prefs.load_rate() == "1"
    assert prefs.load_semitones() == "0"


def test_saved_values_land_in_the_shared_top_level_keys(
    isolated_preferences: Path,
) -> None:
    prefs.save_mode(" pitch ")
    prefs.save_rate(" 1.250 ")
    prefs.save_semitones(" -2.0 ")

    data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
    assert data["pitch_time_mode"] == "pitch"
    assert data["pitch_time_rate"] == "1.25"
    assert data["pitch_time_semitones"] == "-2"
    for key in (
        "pitch_time_mode",
        "pitch_time_rate",
        "pitch_time_semitones",
    ):
        assert key not in data.get("card_settings", {})
    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.25"
    assert prefs.load_semitones() == "-2"


def test_savers_normalize_bad_values(isolated_preferences: Path) -> None:
    prefs.save_mode("bogus")
    prefs.save_rate("soon")
    prefs.save_semitones(-99)

    assert prefs.load_mode() == "tempo"
    assert prefs.load_rate() == "1"
    assert prefs.load_semitones() == "0"


def test_invalid_stored_values_fall_back_to_defaults(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "pitch_time_mode": ["not", "text"],
                "pitch_time_rate": "nope",
                "pitch_time_semitones": 500,
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_mode() == "tempo"
    assert prefs.load_rate() == "1"
    assert prefs.load_semitones() == "0"


def test_legacy_nested_card_values_are_read_until_a_shared_value_is_saved(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "card_settings": {
                    "pitch_time_mode": "pitch",
                    "pitch_time_rate": "1.5",
                    "pitch_time_semitones": "-3",
                }
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.5"
    assert prefs.load_semitones() == "-3"

    prefs.save_rate("1.75")
    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.75"
    assert prefs.load_semitones() == "-3"
    data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
    assert parameters.RATE.saved_key in data
    assert parameters.MODE.saved_key not in data
    assert parameters.SEMITONES.saved_key not in data


def test_resolve_run_settings_uses_saved_values_for_omitted_options(
    isolated_preferences: Path,
) -> None:
    prefs.save_mode("pitch")
    prefs.save_rate("1.5")
    prefs.save_semitones("-3")

    values, problem = prefs.resolve_run_settings({}, set())
    assert problem == ""
    assert list(values) == ["mode", "rate", "semitones"]
    assert values == {"mode": "pitch", "rate": "1.5", "semitones": "-3"}


def test_resolve_run_settings_uses_only_the_given_overrides(
    isolated_preferences: Path,
) -> None:
    prefs.save_mode("pitch")
    prefs.save_rate("1.5")
    prefs.save_semitones("-3")

    values, problem = prefs.resolve_run_settings(
        {"mode": "tempo", "rate": "1.250"},
        {"mode", "rate"},
    )
    assert problem == ""
    assert values == {"mode": "tempo", "rate": "1.25", "semitones": "-3"}
    assert prefs.load_mode() == "pitch"
    assert prefs.load_rate() == "1.5"
    assert prefs.load_semitones() == "-3"


def test_resolve_run_settings_reports_a_slider_problem_and_saves_nothing(
    isolated_preferences: Path,
) -> None:
    prefs.save_rate("1.5")

    values, problem = prefs.resolve_run_settings({"rate": "1.23"}, {"rate"})
    assert problem == "Tempo rate (factor) must be in steps of 0.05."
    assert values["rate"] == "1.23"
    assert prefs.load_rate() == "1.5"
