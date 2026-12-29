"""Tests for bpm_analyzer.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-5).
Locks the six parameter labels, controls, bounds, defaults, saved keys and
normalizers the window, card, CLI and launcher share.
"""

from __future__ import annotations

from audio_suite_shared.constants import default_max_workers
from bpm_analyzer.core import parameters


class TestSharedContract:
    def test_the_six_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "bpm_min",
            "bpm_max",
            "duration",
            "parallel_mode",
            "max_workers",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "BPM Range (Min - Max):",
            "BPM Range (Min - Max):",
            "Analysis Duration (s):",
            "Parallel Processing",
            "Workers:",
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "slider",
            "slider",
            "slider",
            "switch",
            "slider",
        ]
        assert [spec.default for spec in specs] == [
            False,
            75,
            175,
            30,
            False,
            default_max_workers(),
        ]
        assert parameters.RANGE_LABEL == "BPM Range (Min - Max):"
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [
            (40, 300, 1),
            (60, 400, 1),
            (10, 300, 10),
            (1, 8, 1),
        ]

    def test_the_saved_keys_and_variable_maps_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "bpm_recursive",
            "bpm_min",
            "bpm_max",
            "bpm_duration",
            "bpm_parallel_mode",
            "bpm_max_workers",
        ]
        assert parameters.STATE_VARIABLES == {
            "recursive": "bpm_recursive",
            "bpm_min": "bpm_range_min",
            "bpm_max": "bpm_range_max",
            "duration": "bpm_duration",
            "parallel_mode": "bpm_parallel",
            "max_workers": "bpm_workers",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "bpm_min": "bpm_range_min",
            "bpm_max": "bpm_range_max",
            "duration": "analysis_duration",
            "parallel_mode": "parallel_mode",
            "max_workers": "max_workers",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "bpm_recursive",
            "bpm_range_min",
            "bpm_range_max",
            "bpm_duration",
            "bpm_parallel",
            "bpm_workers",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "bpm_recursive": "bpm_recursive",
            "bpm_range_min": "bpm_min",
            "bpm_range_max": "bpm_max",
            "bpm_duration": "bpm_duration",
            "bpm_parallel": "bpm_parallel_mode",
            "bpm_workers": "bpm_max_workers",
        }


class TestNormalizers:
    def test_in_range_values_keep_their_canonical_text(self) -> None:
        assert parameters.normalize_bpm_min(60) == "60"
        assert parameters.normalize_bpm_min(" 75 ") == "75"
        assert parameters.normalize_bpm_max("200") == "200"
        assert parameters.normalize_duration("90") == "90"
        assert parameters.normalize_workers("4") == "4"

    def test_values_snap_to_the_step_or_fall_back_to_the_default(self) -> None:
        assert parameters.normalize_duration("25") == "30"
        assert parameters.normalize_bpm_min("10") == "75"
        assert parameters.normalize_bpm_min("not-a-number") == "75"
        assert parameters.normalize_bpm_max("999") == "175"
        assert parameters.normalize_workers("12") == str(default_max_workers())
        assert parameters.normalize_workers(None) == str(default_max_workers())
