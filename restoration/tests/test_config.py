"""Tests for restoration.utils.config shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-1).
The nine saved settings live in one top-level shared store, read an old nested
``card_settings`` copy until a shared value is saved, and expose the saver
table the window and card trace.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

import audio_suite_shared.suite_config as suite_config
from restoration.core import parameters
from restoration.utils import config as restoration_config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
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
    def test_fresh_config_reads_every_canonical_default(self) -> None:
        assert restoration_config.load_recursive() is bool(parameters.RECURSIVE.default)
        assert restoration_config.load_stages() == ""
        assert restoration_config.load_mode() == "declip"
        assert restoration_config.load_threshold() == "0.98"
        assert restoration_config.load_max_run() == "50"
        assert restoration_config.load_crackle_ratio() == "4"
        assert restoration_config.load_crackle_max_ms() == "2"
        assert restoration_config.load_wow_drift() == "3"
        assert restoration_config.load_dereverb_rt60() == "0.6"

    @pytest.mark.parametrize(
        ("saver_name", "loader_name", "stored"),
        [
            ("save_threshold", "load_threshold", "nope"),
            ("save_max_run", "load_max_run", 0),
            ("save_crackle_ratio", "load_crackle_ratio", 1.0),
            ("save_crackle_max_ms", "load_crackle_max_ms", 0),
            ("save_wow_drift", "load_wow_drift", 0),
            ("save_dereverb_rt60", "load_dereverb_rt60", 0),
        ],
    )
    def test_unusable_stored_slider_value_falls_back_to_the_default(
        self,
        isolated_config: Path,
        saver_name: str,
        loader_name: str,
        stored: object,
    ) -> None:
        spec = next(
            spec
            for spec in parameters.PARAMETERS
            if spec.saved_key
            == {
                "save_threshold": "restore_threshold",
                "save_max_run": "restore_max_run",
                "save_crackle_ratio": "restore_crackle_ratio",
                "save_crackle_max_ms": "restore_crackle_max_ms",
                "save_wow_drift": "restore_wow_drift",
                "save_dereverb_rt60": "restore_dereverb_rt60",
            }[saver_name]
        )
        suite_config.save_value(spec.saved_key, stored)
        suite_config._invalidate_cache()

        loader = getattr(restoration_config, loader_name)
        assert loader() == parameters.canonical_slider_text(spec, spec.default)

    def test_unusable_mode_and_stages_and_scope_fall_back(self) -> None:
        suite_config.save_value("restore_mode", "nope")
        suite_config.save_value("restore_stages", "declip,nope")
        suite_config.save_value("restoration_recursive", "nope")
        suite_config._invalidate_cache()

        assert restoration_config.load_mode() == "declip"
        assert restoration_config.load_stages() == ""
        assert restoration_config.load_recursive() is bool(parameters.RECURSIVE.default)


class TestSharedRoundTrip:
    @pytest.mark.parametrize(
        ("saver_name", "loader_name", "key", "value", "expected"),
        [
            ("save_recursive", "load_recursive", "restoration_recursive", True, True),
            (
                "save_stages",
                "load_stages",
                "restore_stages",
                "decrackle,declip",
                "decrackle,declip",
            ),
            ("save_mode", "load_mode", "restore_mode", "decrackle", "decrackle"),
            ("save_threshold", "load_threshold", "restore_threshold", 0.75, "0.75"),
            ("save_max_run", "load_max_run", "restore_max_run", 12, "12"),
            (
                "save_crackle_ratio",
                "load_crackle_ratio",
                "restore_crackle_ratio",
                5.5,
                "5.5",
            ),
            (
                "save_crackle_max_ms",
                "load_crackle_max_ms",
                "restore_crackle_max_ms",
                3.5,
                "3.5",
            ),
            (
                "save_wow_drift",
                "load_wow_drift",
                "restore_wow_drift",
                4.5,
                "4.5",
            ),
            (
                "save_dereverb_rt60",
                "load_dereverb_rt60",
                "restore_dereverb_rt60",
                0.9,
                "0.9",
            ),
        ],
    )
    def test_each_setting_round_trips_under_its_shared_key(
        self,
        isolated_config: Path,
        saver_name: str,
        loader_name: str,
        key: str,
        value: object,
        expected: object,
    ) -> None:
        getattr(restoration_config, saver_name)(value)

        assert getattr(restoration_config, loader_name)() == expected
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data[key] == expected
        assert "card_settings" not in data

    def test_saving_strings_stores_a_real_boolean_and_normalized_values(
        self, isolated_config: Path
    ) -> None:
        restoration_config.save_recursive("yes")
        restoration_config.save_stages(" declip , decrackle ")
        restoration_config.save_mode("nope")

        assert restoration_config.load_recursive() is True
        assert restoration_config.load_stages() == "declip,decrackle"
        assert restoration_config.load_mode() == "declip"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["restoration_recursive"] is True
        assert data["restore_stages"] == "declip,decrackle"
        assert data["restore_mode"] == "declip"

    @pytest.mark.parametrize(
        "saver_name",
        sorted(name for name in dir(restoration_config) if name.startswith("save_")),
    )
    def test_a_failed_write_does_not_raise(self, saver_name: str) -> None:
        saver = getattr(restoration_config, saver_name)
        with patch(
            "audio_suite_shared.suite_config.save_value",
            side_effect=PermissionError("mock"),
        ):
            saver(True)

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(restoration_config.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }
        for spec in parameters.PARAMETERS:
            assert callable(restoration_config.PREFERENCE_SAVERS[spec.key])


class TestLegacyCardFallback:
    def test_old_nested_card_values_are_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        legacy = {
            "restoration_recursive": True,
            "restore_stages": "decrackle,declip",
            "restore_mode": "decrackle",
            "restore_threshold": "0.75",
            "restore_max_run": "12",
            "restore_crackle_ratio": "5.5",
            "restore_crackle_max_ms": "3.5",
            "restore_wow_drift": "4.5",
            "restore_dereverb_rt60": "0.9",
        }
        isolated_config.write_text(
            json.dumps({"card_settings": legacy}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert restoration_config.load_recursive() is True
        assert restoration_config.load_stages() == "decrackle,declip"
        assert restoration_config.load_mode() == "decrackle"
        assert restoration_config.load_threshold() == "0.75"
        assert restoration_config.load_max_run() == "12"
        assert restoration_config.load_crackle_ratio() == "5.5"
        assert restoration_config.load_crackle_max_ms() == "3.5"
        assert restoration_config.load_wow_drift() == "4.5"
        assert restoration_config.load_dereverb_rt60() == "0.9"
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "restore_threshold" not in data

        restoration_config.save_threshold(0.8)
        assert restoration_config.load_threshold() == "0.8"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["restore_threshold"] == "0.8"

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "restore_threshold": "0.8",
                    "restoration_recursive": False,
                    "card_settings": {
                        "restore_threshold": "0.75",
                        "restoration_recursive": True,
                    },
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert restoration_config.load_threshold() == "0.8"
        assert restoration_config.load_recursive() is False
