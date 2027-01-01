"""Tests for the Duplicate Finder's shared saved preferences.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-8).
All four settings live in one top-level shared store with a one-time read of
an old nested ``card_settings`` copy.
"""

from __future__ import annotations

import json
from pathlib import Path

import audio_suite_shared.suite_config as suite_config
from duplicate_finder.core import parameters
from duplicate_finder.utils import config as prefs


class TestDefaults:
    def test_missing_store_returns_the_spec_defaults(
        self, isolated_preferences: Path
    ) -> None:
        assert prefs.load_exact_mode() == "off"
        assert prefs.load_threshold() == "0.1"
        assert prefs.load_disposition() == "quarantine"
        assert prefs.load_quarantine_dir() == ""

    def test_preference_savers_cover_every_parameter(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }


class TestRoundTrip:
    def test_each_setting_saves_and_loads_at_top_level(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_exact_mode(" only ")
        prefs.save_threshold("0.25")
        prefs.save_disposition("stub")
        prefs.save_quarantine_dir("  D:/quarantine  ")

        assert prefs.load_exact_mode() == "only"
        assert prefs.load_threshold() == "0.25"
        assert prefs.load_disposition() == "asx-stub"
        assert prefs.load_quarantine_dir() == "D:/quarantine"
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
                    "duplicate_exact_mode": "sometimes",
                    "duplicate_threshold": "0.95",
                    "duplicate_disposition": "bogus",
                    "duplicate_quarantine_dir": 7,
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_exact_mode() == "off"
        assert prefs.load_threshold() == "0.1"
        assert prefs.load_disposition() == "quarantine"
        assert prefs.load_quarantine_dir() == ""


class TestLegacyNestedCardValues:
    def test_old_nested_card_values_are_read_once(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "duplicate_exact_mode": "only",
                        "duplicate_threshold": "0.25",
                        "duplicate_disposition": "delete",
                        "duplicate_quarantine_dir": "D:/old",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_exact_mode() == "only"
        assert prefs.load_threshold() == "0.25"
        assert prefs.load_disposition() == "delete"
        assert prefs.load_quarantine_dir() == "D:/old"

    def test_a_shared_value_wins_over_the_legacy_copy(
        self, isolated_preferences: Path
    ) -> None:
        isolated_preferences.write_text(
            json.dumps(
                {
                    "duplicate_threshold": "0.3",
                    "card_settings": {"duplicate_threshold": "0.2"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_threshold() == "0.3"


class TestRunSettings:
    def test_resolve_run_settings_loads_saved_values_and_validates(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_exact_mode("only")
        prefs.save_threshold("0.25")
        prefs.save_disposition("delete")
        prefs.save_quarantine_dir("D:/saved")

        values, problem = prefs.resolve_run_settings({}, set())

        assert values == {
            "exact_mode": "only",
            "threshold": 0.25,
            "disposition": "delete",
            "quarantine_dir": "D:/saved",
        }
        assert problem == ""

    def test_resolve_run_settings_uses_given_values(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_threshold("0.2")
        prefs.save_quarantine_dir("D:/saved")

        values, problem = prefs.resolve_run_settings(
            {"threshold": 0.105, "quarantine_dir": "", "disposition": "delete"},
            {"threshold", "quarantine_dir", "disposition"},
        )

        assert values["threshold"] == 0.105
        assert values["quarantine_dir"] == ""
        assert values["disposition"] == "delete"
        assert values["exact_mode"] == "off"
        assert problem == "Similarity threshold must be in steps of 0.01."

    def test_resolve_run_settings_trims_a_given_quarantine_folder(
        self, isolated_preferences: Path
    ) -> None:
        prefs.save_quarantine_dir("D:/saved")

        values, problem = prefs.resolve_run_settings(
            {"quarantine_dir": "   "},
            {"quarantine_dir"},
        )

        assert values["quarantine_dir"] == ""
        assert problem == ""

    def test_resolve_run_settings_reports_a_bad_saved_choice(
        self, isolated_preferences: Path
    ) -> None:
        values, problem = prefs.resolve_run_settings(
            {"disposition": "bogus"},
            {"disposition"},
        )

        assert values["disposition"] == "bogus"
        assert problem == (
            "On duplicate must be one of quarantine, delete, asx-stub, not 'bogus'."
        )
