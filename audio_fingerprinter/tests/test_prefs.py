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
