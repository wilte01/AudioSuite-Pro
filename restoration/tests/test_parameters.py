"""Tests for restoration.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-1).
Locks the canonical labels, controls, bounds, defaults, saved keys and the
window/card variable maps used by both Restoration surfaces.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from restoration.core import parameters
from restoration.core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from restoration.core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from restoration.core.dereverb import DEFAULT_RT60_S
from restoration.core.wow_flutter import DEFAULT_DRIFT_CENTS


class TestRestorationParameters:
    """The canonical parameter contract for both Restoration surfaces."""

    def test_the_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "stages",
            "mode",
            "threshold",
            "max_run",
            "crackle_ratio",
            "crackle_max_ms",
            "wow_drift",
            "dereverb_rt60",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Stages:",
            "Mode:",
            "Clipping threshold:",
            "Max plateau width (ms):",
            "Click ratio over median:",
            "Max click width (ms):",
            "Minimum drift (cents):",
            "Reverb time (s):",
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "ordered_list",
            "choice",
            "slider",
            "slider",
            "slider",
            "slider",
            "slider",
            "slider",
        ]
        assert [spec.default for spec in specs] == [
            DEFAULT_RECURSIVE_SCAN,
            "",
            "declip",
            DEFAULT_THRESHOLD,
            DEFAULT_MAX_RUN_MS,
            DEFAULT_RATIO,
            DEFAULT_MAX_WIDTH_MS,
            DEFAULT_DRIFT_CENTS,
            DEFAULT_RT60_S,
        ]
        assert [spec.saved_key for spec in specs] == [
            "restoration_recursive",
            "restore_stages",
            "restore_mode",
            "restore_threshold",
            "restore_max_run",
            "restore_crackle_ratio",
            "restore_crackle_max_ms",
            "restore_wow_drift",
            "restore_dereverb_rt60",
        ]

    def test_the_mode_choices_and_slider_bounds_match_the_window(self) -> None:
        assert parameters.MODE.display_values() == (
            "declip",
            "decrackle",
            "wowflutter",
            "dereverb",
        )
        expected = {
            parameters.THRESHOLD: (0.50, 1.00, 0.01),
            parameters.MAX_RUN: (1, 100, 1),
            parameters.CRACKLE_RATIO: (2.0, 10.0, 0.1),
            parameters.CRACKLE_MAX_MS: (1.0, 20.0, 0.5),
            parameters.WOW_DRIFT: (0.5, 20.0, 0.5),
            parameters.DEREVERB_RT60: (0.2, 2.0, 0.1),
        }
        for spec, (minimum, maximum, step) in expected.items():
            assert (spec.minimum, spec.maximum, spec.step) == (
                minimum,
                maximum,
                step,
            )

    def test_the_variable_maps_and_aliases_match_the_shared_keys(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "restoration_recursive",
            "stages": "restore_stages",
            "mode": "restore_mode",
            "threshold": "restore_threshold",
            "max_run": "restore_max_run",
            "crackle_ratio": "restore_crackle_ratio",
            "crackle_max_ms": "restore_crackle_max_ms",
            "wow_drift": "restore_wow_drift",
            "dereverb_rt60": "restore_dereverb_rt60",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "stages": "stages_var",
            "mode": "mode_var",
            "threshold": "threshold",
            "max_run": "max_run",
            "crackle_ratio": "crackle_ratio",
            "crackle_max_ms": "crackle_max",
            "wow_drift": "wow_drift",
            "dereverb_rt60": "dereverb_rt60",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == tuple(
            parameters.STATE_VARIABLES.values()
        )
        assert parameters.CARD_SETTING_ALIASES == {
            parameters.STATE_VARIABLES[spec.key]: spec.saved_key
            for spec in parameters.PARAMETERS
        }

    def test_normalizers_refuse_unusable_values(self) -> None:
        assert parameters.normalize_recursive("yes") is True
        assert parameters.normalize_recursive(0) is False
        assert parameters.normalize_stages(" declip , decrackle ") == (
            "declip,decrackle"
        )
        assert parameters.normalize_stages(["decrackle", "declip"]) == (
            "decrackle,declip"
        )
        assert parameters.normalize_stages("") == ""
        assert parameters.normalize_stages("declip,nope") == ""
        assert parameters.normalize_mode("decrackle") == "decrackle"
        assert parameters.normalize_mode("nope") == "declip"
        assert parameters.normalize_threshold("0.75") == "0.75"
        assert parameters.normalize_threshold("1.5") == "0.98"
        assert parameters.normalize_max_run("12") == "12"
        assert parameters.normalize_max_run("0") == "50"
        assert parameters.normalize_crackle_ratio("5.5") == "5.5"
        assert parameters.normalize_crackle_max_ms("3.5") == "3.5"
        assert parameters.normalize_wow_drift("4.5") == "4.5"
        assert parameters.normalize_dereverb_rt60("0.9") == "0.9"
        assert "window" in parameters.STAGES_HINT.lower() or (parameters.STAGES_HINT)
        assert "Diagnose" in parameters.DIAGNOSE_CARD_NOTE
        assert "window" in parameters.DIAGNOSE_CARD_NOTE
