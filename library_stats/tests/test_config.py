"""Tests for library_stats.utils.config (W4-9).

Changed in 4.1.0: new file locks the one shared saved store for Library
Statistics: defaults, round trips, legacy nested card fallback, normalisation
and run-setting resolution (PLAN_2026-12-26_parameter_consistency.md W4-9).
"""

from __future__ import annotations

import json
from pathlib import Path

from audio_suite_shared import suite_config
from library_stats.core import parameters
from library_stats.utils import config as prefs


class TestDefaultsAndRoundTrip:
    def test_every_loader_returns_its_spec_default_when_nothing_is_saved(self) -> None:
        assert prefs.load_mode() == parameters.SCAN_MODE.default
        for spec in parameters.PARAMETERS:
            if spec.key == "mode":
                continue
            loader = prefs.SAVED_RUN_VALUES[spec.key]
            assert loader() == spec.default

    def test_every_saver_round_trips_through_the_shared_store(
        self, tmp_path: Path
    ) -> None:
        config_file = suite_config.CONFIG_PATH
        assert config_file.parent == tmp_path

        prefs.save_mode("Full Scan")
        prefs.save_export_csv("D:/a.csv")
        prefs.save_export_json("D:/a.json")
        prefs.save_export_m3u("D:/a.m3u")
        prefs.save_export_html("D:/a.html")
        prefs.save_export_rekordbox("D:/a.xml")
        prefs.save_camelot(True)

        assert prefs.load_mode() == "Full Scan"
        assert prefs.load_export_csv() == "D:/a.csv"
        assert prefs.load_export_json() == "D:/a.json"
        assert prefs.load_export_m3u() == "D:/a.m3u"
        assert prefs.load_export_html() == "D:/a.html"
        assert prefs.load_export_rekordbox() == "D:/a.xml"
        assert prefs.load_camelot() is True

        data = json.loads(config_file.read_text(encoding="utf-8"))
        for spec in parameters.PARAMETERS:
            assert spec.saved_key in data
        assert "card_settings" not in data

    def test_persisted_values_normalise_on_load(self, tmp_path: Path) -> None:
        config_file = suite_config.CONFIG_PATH
        config_file.write_text(
            json.dumps(
                {
                    "library_stats_incremental": "  full scan ",
                    "library_stats_export_csv": "  D:/a.csv  ",
                    "library_stats_camelot": "yes",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_mode() == "Full Scan"
        assert prefs.load_export_csv() == "D:/a.csv"
        assert prefs.load_camelot() is False


class TestLegacyNestedFallback:
    def test_old_card_settings_seed_every_loader(self, tmp_path: Path) -> None:
        config_file = suite_config.CONFIG_PATH
        config_file.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "library_stats_incremental": "Direct Scan",
                        "library_stats_export_csv": "D:/old.csv",
                        "library_stats_export_json": "D:/old.json",
                        "library_stats_export_m3u": "D:/old.m3u",
                        "library_stats_export_html": "D:/old.html",
                        "library_stats_export_rekordbox": "D:/old.xml",
                        "library_stats_camelot": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_mode() == "Direct Scan"
        assert prefs.load_export_csv() == "D:/old.csv"
        assert prefs.load_export_json() == "D:/old.json"
        assert prefs.load_export_m3u() == "D:/old.m3u"
        assert prefs.load_export_html() == "D:/old.html"
        assert prefs.load_export_rekordbox() == "D:/old.xml"
        assert prefs.load_camelot() is True

    def test_a_shared_value_wins_over_the_legacy_copy(self, tmp_path: Path) -> None:
        config_file = suite_config.CONFIG_PATH
        config_file.write_text(
            json.dumps(
                {
                    "library_stats_incremental": "Full Scan",
                    "card_settings": {"library_stats_incremental": "Direct Scan"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_mode() == "Full Scan"


class TestPreferenceSavers:
    def test_savers_cover_every_parameter_key(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }
        assert set(prefs.SAVED_RUN_VALUES) == {
            spec.key for spec in parameters.PARAMETERS
        }
        assert len(prefs.PREFERENCE_SAVERS) == 7


class TestResolveRunSettings:
    def test_given_values_override_and_omitted_values_read_the_store(self) -> None:
        prefs.save_mode("Full Scan")
        prefs.save_export_csv("D:/saved.csv")
        prefs.save_export_m3u("D:/saved.m3u")
        prefs.save_camelot(True)

        values, problem = prefs.resolve_run_settings(
            {
                "mode": "Direct Scan",
                "export_csv": "  D:/run.csv  ",
                "export_json": "D:/run.json",
                "camelot": False,
            },
            {"mode", "export_csv", "export_json", "camelot"},
        )

        assert problem == ""
        assert values == {
            "mode": "Direct Scan",
            "export_csv": "D:/run.csv",
            "export_json": "D:/run.json",
            "export_m3u": "D:/saved.m3u",
            "export_html": "",
            "export_rekordbox": "",
            "camelot": False,
        }

    def test_an_invalid_given_mode_is_reported(self) -> None:
        values, problem = prefs.resolve_run_settings({"mode": "Bogus"}, {"mode"})

        assert values["mode"] == "Bogus"
        assert "Scan Mode" in problem
        assert "Bogus" in problem
