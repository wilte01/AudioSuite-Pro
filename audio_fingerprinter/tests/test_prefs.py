"""Tests for audio_fingerprinter.utils.prefs.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-6).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from audio_fingerprinter.utils import prefs
from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestNormalizeMbidRegion:
    def test_upper_cases_a_two_letter_code(self) -> None:
        assert prefs.normalize_mbid_region(" gb ") == "GB"

    def test_rejects_anything_but_two_letters(self) -> None:
        assert prefs.normalize_mbid_region("Europe") == ""
        assert prefs.normalize_mbid_region("g") == ""
        assert prefs.normalize_mbid_region("12") == ""
        assert prefs.normalize_mbid_region("") == ""

    def test_rejects_non_ascii_letters(self) -> None:
        assert prefs.normalize_mbid_region("ÄÖ") == ""
        assert prefs.normalize_mbid_region("İİ") == ""
        assert prefs.normalize_mbid_region("ß") == ""

    def test_non_string_is_empty(self) -> None:
        assert prefs.normalize_mbid_region(None) == ""


class TestMbidRegionPreference:
    def test_default_is_empty(self) -> None:
        assert prefs.load_mbid_region() == ""

    def test_save_normalises_and_load_reads_the_shared_key(self) -> None:
        prefs.save_mbid_region(" gb ")

        assert suite_config.load_value("mbid_region") == "GB"
        assert prefs.load_mbid_region() == "GB"

    def test_invalid_region_is_stored_as_empty(self) -> None:
        prefs.save_mbid_region("Europe")

        assert suite_config.load_value("mbid_region") == ""
        assert prefs.load_mbid_region() == ""

    def test_old_nested_card_value_is_read(self, _isolated_config: Path) -> None:
        _isolated_config.write_text(
            json.dumps({"card_settings": {"fingerprinter_mbid_region": "gb"}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_mbid_region() == "GB"

    def test_shared_value_wins_over_old_nested_copy(
        self, _isolated_config: Path
    ) -> None:
        _isolated_config.write_text(
            json.dumps(
                {
                    "mbid_region": "US",
                    "card_settings": {"fingerprinter_mbid_region": "gb"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_mbid_region() == "US"


class TestRecursivePreference:
    def test_default_is_the_shared_constant(self) -> None:
        assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN

    def test_save_and_load_round_trip(self) -> None:
        prefs.save_recursive(True)
        assert suite_config.load_value("fingerprinter_recursive") is True
        assert prefs.load_recursive() is True

    def test_old_window_key_is_read(self) -> None:
        suite_config.save_value("fingerprint_recursive", True)

        assert prefs.load_recursive() is True

    def test_shared_key_wins_over_old_window_key(self) -> None:
        suite_config.save_value("fingerprint_recursive", True)
        prefs.save_recursive(False)

        assert prefs.load_recursive() is False

    def test_old_nested_card_value_is_read(self, _isolated_config: Path) -> None:
        _isolated_config.write_text(
            json.dumps({"card_settings": {"fingerprinter_recursive": True}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_recursive() is True

    def test_non_boolean_shared_value_falls_back(self) -> None:
        suite_config.save_value("fingerprinter_recursive", "nope")

        assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN


class TestMaxLengthPreference:
    def test_default_is_120(self) -> None:
        assert prefs.load_max_length() == "120"

    def test_save_and_load_round_trip(self) -> None:
        prefs.save_max_length("180")
        assert suite_config.load_value("fingerprinter_max_length") == "180"
        assert prefs.load_max_length() == "180"

    def test_invalid_text_falls_back_to_default(self) -> None:
        prefs.save_max_length("nope")
        assert prefs.load_max_length() == "120"

    def test_values_are_clamped_to_the_parser_bounds(self) -> None:
        prefs.save_max_length("0")
        assert prefs.load_max_length() == "1"
        prefs.save_max_length("9999")
        assert prefs.load_max_length() == "600"

    def test_decimal_text_from_the_value_box_becomes_whole_seconds(self) -> None:
        prefs.save_max_length("180.0")
        assert prefs.load_max_length() == "180"

    def test_old_rounded_card_default_121_reads_as_120(
        self, _isolated_config: Path
    ) -> None:
        _isolated_config.write_text(
            json.dumps({"card_settings": {"fingerprinter_max_length": "121"}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_max_length() == "120"

    def test_old_nested_other_value_is_read(self, _isolated_config: Path) -> None:
        _isolated_config.write_text(
            json.dumps({"card_settings": {"fingerprinter_max_length": "180"}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_max_length() == "180"

    def test_shared_value_wins_over_old_nested_copy(
        self, _isolated_config: Path
    ) -> None:
        _isolated_config.write_text(
            json.dumps(
                {
                    "fingerprinter_max_length": "121",
                    "card_settings": {"fingerprinter_max_length": "121"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_max_length() == "121"

    def test_adopt_moves_old_nested_value_and_corrects_121(
        self, _isolated_config: Path
    ) -> None:
        _isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "fingerprinter_max_length": "121",
                        "fingerprinter_lookup": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.adopt_legacy_card_max_length() is True

        assert prefs.load_max_length() == "120"
        data = json.loads(_isolated_config.read_text(encoding="utf-8"))
        assert data["fingerprinter_max_length"] == "120"
        assert prefs.adopt_legacy_card_max_length() is False


class TestAllSharedPreferences:
    """Audit: all twelve non-credential settings use the one shared store."""

    def test_defaults_match_the_parameter_specs(self) -> None:
        assert prefs.load_fpcalc() == ""
        assert prefs.load_lookup() is True
        assert prefs.load_write_tags() is False
        assert prefs.load_write_mbids() is False
        assert prefs.load_musicbrainz() is False
        assert prefs.load_write_isrc() is False
        assert prefs.load_submit_isrc() is False
        assert prefs.load_album_mode() is False
        assert prefs.load_threshold() == "0.5"

    def test_all_values_round_trip(self) -> None:
        prefs.save_fpcalc("C:/Tools/fpcalc.exe")
        prefs.save_lookup(False)
        prefs.save_write_tags(True)
        prefs.save_write_mbids(True)
        prefs.save_musicbrainz(True)
        prefs.save_write_isrc(True)
        prefs.save_submit_isrc(True)
        prefs.save_album_mode(True)
        prefs.save_threshold("0.7000000000000001")

        assert prefs.load_fpcalc() == "C:/Tools/fpcalc.exe"
        assert prefs.load_lookup() is False
        assert prefs.load_write_tags() is True
        assert prefs.load_write_mbids() is True
        assert prefs.load_musicbrainz() is True
        assert prefs.load_write_isrc() is True
        assert prefs.load_submit_isrc() is True
        assert prefs.load_album_mode() is True
        assert prefs.load_threshold() == "0.7"
        assert suite_config.load_value("fingerprinter_threshold") == "0.7"

    def test_threshold_snaps_clamps_and_falls_back(self) -> None:
        prefs.save_threshold("0.73")
        assert prefs.load_threshold() == "0.75"
        prefs.save_threshold("-1")
        assert prefs.load_threshold() == "0"
        prefs.save_threshold("2")
        assert prefs.load_threshold() == "1"
        prefs.save_threshold("not-a-score")
        assert prefs.load_threshold() == "0.5"

    def test_old_nested_card_values_are_read(self, _isolated_config: Path) -> None:
        _isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "fingerprinter_fpcalc": "C:/Old/fpcalc.exe",
                        "fingerprinter_lookup": False,
                        "fingerprinter_write_tags": True,
                        "fingerprinter_write_mbids": True,
                        "fingerprinter_musicbrainz": True,
                        "fingerprinter_write_isrc": True,
                        "fingerprinter_submit_isrc": True,
                        "fingerprinter_album_mode": True,
                        "fingerprinter_threshold": "0.75",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_fpcalc() == "C:/Old/fpcalc.exe"
        assert prefs.load_lookup() is False
        assert prefs.load_write_tags() is True
        assert prefs.load_write_mbids() is True
        assert prefs.load_musicbrainz() is True
        assert prefs.load_write_isrc() is True
        assert prefs.load_submit_isrc() is True
        assert prefs.load_album_mode() is True
        assert prefs.load_threshold() == "0.75"

    def test_shared_top_level_value_wins_over_nested(
        self, _isolated_config: Path
    ) -> None:
        _isolated_config.write_text(
            json.dumps(
                {
                    "fingerprinter_lookup": True,
                    "card_settings": {"fingerprinter_lookup": False},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert prefs.load_lookup() is True
