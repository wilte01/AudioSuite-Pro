"""Tests for tempo_analyzer.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-9).
Locks the two parameter labels, controls, choices, defaults, saved keys and
normalizer the window, card, CLI and launcher share.
"""

from __future__ import annotations

from tempo_analyzer.core import parameters
from tempo_analyzer.core.tempo_schemes import DEFAULT_SCHEME, TEMPO_SCHEMES

SCHEMES = (
    "Italian",
    "English",
    "Descriptive",
    "Numeric",
    "Simplified",
    "Dance",
    "Running",
)


class TestSharedContract:
    def test_the_two_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == ["recursive", "scheme"]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Tempo Naming Scheme:",
        ]
        assert [spec.kind for spec in specs] == ["switch", "choice"]
        assert [spec.default for spec in specs] == [False, "Italian"]

    def test_the_choice_list_is_the_tool_set(self) -> None:
        assert parameters.SCHEME.display_values() == SCHEMES
        assert parameters.SCHEME.stored_values() == SCHEMES
        assert tuple(TEMPO_SCHEMES) == SCHEMES
        assert DEFAULT_SCHEME == parameters.SCHEME.default

    def test_the_saved_keys_and_variable_maps_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "tempo_recursive",
            "tempo_scheme",
        ]
        assert parameters.STATE_VARIABLES == {
            "recursive": "tempo_recursive",
            "scheme": "tempo_scheme",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "scheme": "tempo_scheme",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "tempo_recursive",
            "tempo_scheme",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "tempo_recursive": "tempo_recursive",
            "tempo_scheme": "tempo_scheme",
        }


class TestNormalizers:
    def test_known_schemes_are_kept(self) -> None:
        for scheme in SCHEMES:
            assert parameters.normalize_scheme(scheme) == scheme

    def test_unknown_or_non_text_falls_back_to_the_default(self) -> None:
        assert parameters.normalize_scheme("Klingon") == "Italian"
        assert parameters.normalize_scheme(" english") == "Italian"
        assert parameters.normalize_scheme(None) == "Italian"
        assert parameters.normalize_scheme(42) == "Italian"
