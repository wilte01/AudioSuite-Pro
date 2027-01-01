"""tests/test_config.py — W4-10 shared saved store locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-10).
"""

from __future__ import annotations

import json
from pathlib import Path

from artwork_extractor.core import parameters
from artwork_extractor.utils import config as prefs
from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


def test_an_empty_store_returns_the_spec_defaults() -> None:
    assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN
    assert prefs.load_sidecar_name() == parameters.DEFAULT_SIDECAR_NAME
    assert prefs.load_force() is False


def test_saved_values_land_in_the_shared_top_level_keys(
    isolated_preferences: Path,
) -> None:
    prefs.save_recursive(True)
    prefs.save_sidecar_name("  folder  ")
    prefs.save_force(True)

    data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
    assert data[parameters.RECURSIVE.saved_key] is True
    assert data[parameters.SIDECAR_NAME.saved_key] == "folder"
    assert data[parameters.FORCE.saved_key] is True
    assert parameters.RECURSIVE.saved_key not in data.get("card_settings", {})
    assert prefs.load_recursive() is True
    assert prefs.load_sidecar_name() == "folder"
    assert prefs.load_force() is True


def test_savers_normalize_bad_values(isolated_preferences: Path) -> None:
    prefs.save_recursive("yes")
    prefs.save_sidecar_name("  valid  ")
    prefs.save_sidecar_name("../escape")
    prefs.save_force("true")

    assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN
    assert prefs.load_sidecar_name() == "valid"
    assert prefs.load_force() is False


def test_invalid_stored_values_fall_back_to_defaults(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "artwork_recursive": "yes",
                "artwork_sidecar_name": "../escape",
                "artwork_force": 1,
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN
    assert prefs.load_sidecar_name() == parameters.DEFAULT_SIDECAR_NAME
    assert prefs.load_force() is False


def test_legacy_nested_card_values_are_read_until_a_shared_value_is_saved(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "card_settings": {
                    "artwork_recursive": True,
                    "artwork_sidecar_name": "legacy",
                    "artwork_force": True,
                }
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_recursive() is True
    assert prefs.load_sidecar_name() == "legacy"
    assert prefs.load_force() is True
    assert parameters.RECURSIVE.saved_key not in json.loads(
        isolated_preferences.read_text(encoding="utf-8")
    )


def test_resolve_run_settings_uses_saved_values_for_omitted_options(
    isolated_preferences: Path,
) -> None:
    prefs.save_recursive(True)
    prefs.save_sidecar_name("saved")
    prefs.save_force(True)

    values, problem = prefs.resolve_run_settings({}, set())
    assert problem == ""
    assert values == {
        "recursive": True,
        "sidecar_name": "saved",
        "force": True,
    }


def test_resolve_run_settings_uses_only_the_given_overrides(
    isolated_preferences: Path,
) -> None:
    prefs.save_recursive(True)
    prefs.save_sidecar_name("saved")
    prefs.save_force(True)

    values, problem = prefs.resolve_run_settings({"force": False}, {"force"})
    assert problem == ""
    assert values == {
        "recursive": True,
        "sidecar_name": "saved",
        "force": False,
    }
    assert prefs.load_force() is True


def test_resolve_run_settings_trims_a_valid_explicit_name() -> None:
    values, problem = prefs.resolve_run_settings(
        {"sidecar_name": "  run  "}, {"sidecar_name"}
    )
    assert problem == ""
    assert values["sidecar_name"] == "run"


def test_resolve_run_settings_refuses_an_explicit_name_with_a_path() -> None:
    values, problem = prefs.resolve_run_settings(
        {"sidecar_name": "../escape"}, {"sidecar_name"}
    )
    assert "bare file name" in problem
    assert values["sidecar_name"] == "../escape"
