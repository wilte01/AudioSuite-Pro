"""Tests for key_detector.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-6).
Locks the four parameter labels, controls, bounds, defaults, saved keys and
normalizers the window, card, CLI and launcher share.
"""

from __future__ import annotations

from audio_suite_shared.constants import default_max_workers
from key_detector.core import parameters


class TestSharedContract:
    def test_the_four_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "duration",
            "parallel_mode",
            "max_workers",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Analysis Duration (s):",
            "Parallel Processing",
            "Workers:",
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "slider",
            "switch",
            "slider",
        ]
        assert [spec.default for spec in specs] == [
            False,
            90,
            False,
            default_max_workers(),
        ]
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [(10, 600, 10), (1, 8, 1)]

    def test_the_saved_keys_and_variable_maps_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "key_recursive",
            "key_duration",
            "key_parallel_mode",
            "key_max_workers",
        ]
        assert parameters.STATE_VARIABLES == {
            "recursive": "key_recursive",
            "duration": "key_duration",
            "parallel_mode": "key_parallel",
            "max_workers": "key_workers",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "duration": "analysis_duration",
            "parallel_mode": "parallel_mode",
            "max_workers": "max_workers",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "key_recursive",
            "key_duration",
            "key_parallel",
            "key_workers",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "key_recursive": "key_recursive",
            "key_duration": "key_duration",
            "key_parallel": "key_parallel_mode",
            "key_workers": "key_max_workers",
        }


class TestNormalizers:
    def test_in_range_values_keep_their_canonical_text(self) -> None:
        assert parameters.normalize_duration(90) == "90"
        assert parameters.normalize_duration(" 120 ") == "120"
        assert parameters.normalize_duration("600") == "600"
        assert parameters.normalize_workers("4") == "4"
        assert parameters.normalize_workers(8) == "8"

    def test_values_snap_to_the_step_or_fall_back_to_the_default(self) -> None:
        assert parameters.normalize_duration("96") == "100"
        assert parameters.normalize_duration("25") == "30"
        assert parameters.normalize_duration("5") == "90"
        assert parameters.normalize_duration("999") == "90"
        assert parameters.normalize_duration("not-a-number") == "90"
        assert parameters.normalize_workers("0") == str(default_max_workers())
        assert parameters.normalize_workers("12") == str(default_max_workers())
        assert parameters.normalize_workers(None) == str(default_max_workers())
