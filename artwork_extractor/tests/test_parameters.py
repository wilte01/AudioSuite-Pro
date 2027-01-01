"""tests/test_parameters.py — W4-10 shared parameter contract locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-10).
"""

from __future__ import annotations

from artwork_extractor.core import parameters
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


def test_the_parameters_are_ordered_and_named_canonically() -> None:
    assert [spec.label for spec in parameters.PARAMETERS] == [
        "Include subfolders",
        "Sidecar name:",
        "Replace an existing sidecar",
    ]
    assert [spec.kind for spec in parameters.PARAMETERS] == [
        "switch",
        "text",
        "switch",
    ]
    assert [spec.default for spec in parameters.PARAMETERS] == [
        DEFAULT_RECURSIVE_SCAN,
        "cover",
        False,
    ]
    assert [spec.saved_key for spec in parameters.PARAMETERS] == [
        "artwork_recursive",
        "artwork_sidecar_name",
        "artwork_force",
    ]
    assert parameters.DEFAULT_SIDECAR_NAME == "cover"
    assert parameters.RECURSIVE.default is DEFAULT_RECURSIVE_SCAN


def test_state_and_window_variable_names_share_one_table() -> None:
    assert parameters.STATE_VARIABLES == {
        "recursive": "artwork_recursive",
        "sidecar_name": "artwork_sidecar_name",
        "force": "artwork_force",
    }
    assert parameters.WINDOW_VARIABLES == {
        "recursive": "recursive_var",
        "sidecar_name": "sidecar_name",
        "force": "force_var",
    }
    assert parameters.EXTERNAL_CARD_SETTINGS == (
        "artwork_recursive",
        "artwork_sidecar_name",
        "artwork_force",
    )
    assert parameters.CARD_SETTING_ALIASES == {
        "artwork_recursive": "artwork_recursive",
        "artwork_sidecar_name": "artwork_sidecar_name",
        "artwork_force": "artwork_force",
    }


def test_the_launcher_and_cli_flag_names_come_from_the_specs() -> None:
    assert parameters.NAME_FLAG == "--name"
    assert parameters.FORCE_ON_FLAG == "--force"
    assert parameters.FORCE_OFF_FLAG == "--no-force"
    assert parameters.RECURSIVE_ON_FLAG == "--recursive"
    assert parameters.RECURSIVE_OFF_FLAG == "--no-recursive"


def test_stored_values_normalize_to_the_canonical_types() -> None:
    assert parameters.normalize_recursive(True) is True
    assert parameters.normalize_recursive(False) is False
    assert parameters.normalize_recursive("yes") is False
    assert parameters.normalize_recursive(1) is False
    assert parameters.normalize_force(True) is True
    assert parameters.normalize_force(False) is False
    assert parameters.normalize_force("true") is False
    assert parameters.normalize_sidecar_name("  folder  ") == "folder"
    assert parameters.normalize_sidecar_name("") == "cover"
    assert parameters.normalize_sidecar_name("../escape") == "cover"
    assert parameters.normalize_sidecar_name(123) == "cover"
    assert parameters.normalize_value("recursive", True) is True
    assert parameters.normalize_value("sidecar_name", "  art  ") == "art"
    assert parameters.normalize_value("force", False) is False


def test_sidecar_name_validation_uses_plain_ui_wording() -> None:
    assert parameters.sidecar_name_error("folder") == ""
    assert parameters.sidecar_name_error("cover.jpg") == ""
    assert parameters.sidecar_name_error("") == "Sidecar name must not be empty."
    assert parameters.sidecar_name_error("   ") == "Sidecar name must not be empty."
    for bad in (".", "..", "../escape", "sub/folder", "sub\\folder"):
        problem = parameters.sidecar_name_error(bad)
        assert "bare file name" in problem, bad
        assert "--name" not in problem
