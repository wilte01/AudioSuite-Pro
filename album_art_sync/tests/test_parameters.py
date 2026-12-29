"""Tests for album_art_sync.core.parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-4).
Locks the five shared parameter definitions, the saved keys, the card aliases
and the window/card state variable maps used by both Album Art Sync surfaces.
"""

from album_art_sync.core import parameters
from audio_suite_shared.constants import (
    ART_EMBED_SIZE_CHOICES,
    ART_MATCH_THRESHOLD_CHOICES,
    ART_MIN_DIMENSION_CHOICES,
    DEFAULT_RECURSIVE_SCAN,
)


class TestAlbumArtSyncParameters:
    """The canonical parameter contract for both Album Art Sync surfaces."""

    def test_the_five_parameters_are_in_window_and_card_order(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "embed_size",
            "min_dimension",
            "match_threshold",
            "purge",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Embedded Res:",
            "Min Image Dimension (px):",
            "Album Match Threshold:",
            "Purge Hidden System Art",
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "choice_slider",
            "choice_slider",
            "choice_slider",
            "switch",
        ]
        assert [spec.default for spec in specs] == [
            DEFAULT_RECURSIVE_SCAN,
            "800",
            "500",
            "0.85",
            True,
        ]
        assert [spec.saved_key for spec in specs] == [
            "album_art_sync_recursive",
            "album_art_sync_embed_size",
            "album_art_sync_min_dimension",
            "album_art_sync_match_threshold",
            "album_art_sync_purge",
        ]

    def test_the_choice_sliders_use_the_shared_stops(self) -> None:
        assert parameters.EMBED_SIZE.display_values() == tuple(
            str(size) for size in ART_EMBED_SIZE_CHOICES
        )
        assert parameters.EMBED_SIZE.stored_values() == tuple(
            str(size) for size in ART_EMBED_SIZE_CHOICES
        )
        assert parameters.MIN_DIMENSION.display_values() == tuple(
            str(size) for size in ART_MIN_DIMENSION_CHOICES
        )
        assert parameters.MIN_DIMENSION.stored_values() == tuple(
            str(size) for size in ART_MIN_DIMENSION_CHOICES
        )
        assert parameters.MATCH_THRESHOLD.display_values() == tuple(
            f"{value:.2f}" for value in ART_MATCH_THRESHOLD_CHOICES
        )
        assert parameters.MATCH_THRESHOLD.stored_values() == tuple(
            f"{value:.2f}" for value in ART_MATCH_THRESHOLD_CHOICES
        )
        assert parameters.EMBED_SIZE_RANGE_TEXT == "600 to 1200 px"

    def test_the_card_variables_and_aliases_match_the_shared_keys(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "art_sync_recursive",
            "embed_size": "art_res",
            "min_dimension": "art_min_dim",
            "match_threshold": "art_match_threshold",
            "purge": "art_purge",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "embed_size": "size_var",
            "min_dimension": "min_dim_var",
            "match_threshold": "match_threshold_var",
            "purge": "purge_var",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "art_sync_recursive",
            "art_res",
            "art_min_dim",
            "art_match_threshold",
            "art_purge",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "art_sync_recursive": "album_art_sync_recursive",
            "art_res": "album_art_sync_embed_size",
            "art_min_dim": "album_art_sync_min_dimension",
            "art_match_threshold": "album_art_sync_match_threshold",
            "art_purge": "album_art_sync_purge",
        }

    def test_the_cli_bounds_are_wider_than_the_slider_stops(self) -> None:
        assert parameters.MIN_DIMENSION_FLOOR == 200
        assert parameters.MIN_DIMENSION_CEILING == 2000
        assert parameters.MATCH_THRESHOLD_FLOOR == 0.0
        assert parameters.MATCH_THRESHOLD_CEILING == 1.0

    def test_the_numeric_normalizers_return_canonical_text(self) -> None:
        assert parameters.normalize_embed_size("800") == "800"
        assert parameters.normalize_embed_size(1200) == "1200"
        assert parameters.normalize_embed_size(" 1000 ") == "1000"
        assert parameters.normalize_embed_size("900") == "800"
        assert parameters.normalize_embed_size("bogus") == "800"
        assert parameters.normalize_embed_size(True) == "800"
        assert parameters.normalize_embed_size(None) == "800"

        assert parameters.normalize_min_dimension("500") == "500"
        assert parameters.normalize_min_dimension(800) == "800"
        assert parameters.normalize_min_dimension("700") == "500"
        assert parameters.normalize_min_dimension("-1") == "500"

        assert parameters.normalize_match_threshold("0.85") == "0.85"
        assert parameters.normalize_match_threshold(0.9) == "0.90"
        assert parameters.normalize_match_threshold("1") == "1.00"
        assert parameters.normalize_match_threshold("0.75") == "0.85"
        assert parameters.normalize_match_threshold("bogus") == "0.85"

    def test_the_explicit_cli_text_helpers_keep_values_between_stops(self) -> None:
        assert parameters.min_dimension_text(750) == "750"
        assert parameters.min_dimension_text(2000) == "2000"
        assert parameters.match_threshold_text(0.9) == "0.90"
        assert parameters.match_threshold_text(1.0) == "1.00"
        assert parameters.match_threshold_text(0.88) == "0.88"
        assert parameters.match_threshold_text(0.01) == "0.01"
        assert parameters.match_threshold_text(0.001) == "0.001"
        assert float(parameters.match_threshold_text(0.123456789)) == 0.123456789
