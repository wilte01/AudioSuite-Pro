"""Tests for album_genre_tagger.core.parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-3).
Locks the two shared parameter definitions, the saved keys, the card aliases
and the window/card state variable maps used by both Album Genre Tagger
surfaces.
"""

from album_genre_tagger.core import parameters
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


class TestAlbumGenreParameters:
    """The canonical parameter contract for both Album Genre Tagger surfaces."""

    def test_the_two_parameters_are_in_window_and_card_order(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == ["recursive", "min_coverage"]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Minimum Coverage (%):",
        ]
        assert [spec.kind for spec in specs] == ["switch", "slider"]
        assert [spec.default for spec in specs] == [
            DEFAULT_RECURSIVE_SCAN,
            50,
        ]
        assert [spec.display_values() for spec in specs] == [(), ()]
        assert [spec.saved_key for spec in specs] == [
            "album_genre_recursive",
            "album_genre_coverage",
        ]

    def test_the_coverage_slider_spans_zero_to_one_hundred(self) -> None:
        spec = parameters.MIN_COVERAGE
        assert spec.minimum == 0
        assert spec.maximum == 100
        assert spec.step == 1

    def test_the_card_variables_and_aliases_match_the_shared_keys(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "album_genre_recursive",
            "min_coverage": "album_genre_coverage",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "min_coverage": "min_coverage",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "album_genre_recursive",
            "album_genre_coverage",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "album_genre_recursive": "album_genre_recursive",
            "album_genre_coverage": "album_genre_coverage",
        }

    def test_the_coverage_normalizer_returns_canonical_text(self) -> None:
        assert parameters.normalize_min_coverage("50") == "50"
        assert parameters.normalize_min_coverage(75) == "75"
        assert parameters.normalize_min_coverage(75.0) == "75"
        assert parameters.normalize_min_coverage(" 80 ") == "80"
        assert parameters.normalize_min_coverage("101") == "50"
        assert parameters.normalize_min_coverage("-1") == "50"
        assert parameters.normalize_min_coverage("bogus") == "50"
        assert parameters.normalize_min_coverage(True) == "50"
        assert parameters.normalize_min_coverage(None) == "50"
