"""Tests for asx_extractor.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-14).
Locks the scan-scope parameter, its saved key, the card aliases and the
window/card state variable maps used by both ASX Playlist Extractor surfaces.
"""

from __future__ import annotations

from asx_extractor.core import parameters
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


class TestASXExtractorParameters:
    """The canonical parameter contract for both ASX Playlist Extractor surfaces."""

    def test_the_scope_parameter_matches_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == ["recursive"]
        assert [spec.label for spec in specs] == ["Include subfolders"]
        assert [spec.kind for spec in specs] == ["switch"]
        assert [spec.default for spec in specs] == [DEFAULT_RECURSIVE_SCAN]
        assert [spec.display_values() for spec in specs] == [()]
        assert [spec.saved_key for spec in specs] == ["asx_recursive"]
        assert parameters.RECURSIVE_ON_FLAG == "--recursive"
        assert parameters.RECURSIVE_OFF_FLAG == "--no-recursive"

    def test_the_scope_variable_maps_and_aliases_match_the_shared_key(self) -> None:
        assert parameters.STATE_VARIABLES == {"recursive": "asx_recursive"}
        assert parameters.WINDOW_VARIABLES == {"recursive": "recursive_var"}
        assert parameters.EXTERNAL_CARD_SETTINGS == ("asx_recursive",)
        assert parameters.CARD_SETTING_ALIASES == {"asx_recursive": "asx_recursive"}

    def test_normalize_recursive_accepts_only_a_real_bool(self) -> None:
        assert parameters.normalize_recursive(True) is True
        assert parameters.normalize_recursive(False) is False
        assert parameters.normalize_recursive("yes") is DEFAULT_RECURSIVE_SCAN
