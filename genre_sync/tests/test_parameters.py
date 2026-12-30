"""Tests for genre_sync.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-10).
Locks the scan-scope parameter, its saved key, the card aliases and the
window/card state variable maps used by both Genre Sync surfaces.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from genre_sync.core import parameters


class TestGenreSyncParameters:
    """The canonical parameter contract for both Genre Sync surfaces."""

    def test_the_scope_parameter_matches_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == ["recursive"]
        assert [spec.label for spec in specs] == ["Include subfolders"]
        assert [spec.kind for spec in specs] == ["switch"]
        assert [spec.default for spec in specs] == [DEFAULT_RECURSIVE_SCAN]
        assert [spec.display_values() for spec in specs] == [()]
        assert [spec.saved_key for spec in specs] == ["genre_sync_recursive"]

    def test_the_scope_variable_maps_and_aliases_match_the_shared_key(self) -> None:
        assert parameters.STATE_VARIABLES == {"recursive": "genre_sync_recursive"}
        assert parameters.WINDOW_VARIABLES == {"recursive": "recursive"}
        assert parameters.EXTERNAL_CARD_SETTINGS == ("genre_sync_recursive",)
        assert parameters.CARD_SETTING_ALIASES == {
            "genre_sync_recursive": "genre_sync_recursive"
        }
