"""Shared Album Art Normalizer parameter definitions (W2-4).

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-4).
"""

from __future__ import annotations

from album_art_normalizer.core import art_processor, parameters
from audio_suite_shared.constants import (
    ART_EMBED_SIZE_CHOICES,
    ART_RESOLUTION_LABELS,
    DEFAULT_RECURSIVE_SCAN,
)


class TestSharedDefinitions:
    """One definition names the scope switch and the resolution slider."""

    def test_both_parameters_are_declared_in_row_order(self) -> None:
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "recursive",
            "resolution",
        ]
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Include subfolders",
            "Embedded Image Resolution:",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "switch",
            "choice_slider",
        ]

    def test_the_scope_defaults_to_the_shared_scan_constant(self) -> None:
        assert parameters.RECURSIVE.default is DEFAULT_RECURSIVE_SCAN
        assert parameters.RECURSIVE.saved_key == "art_normalizer_recursive"

    def test_the_resolution_stops_show_labels_and_store_numbers(self) -> None:
        resolution = parameters.RESOLUTION
        assert resolution.default == "800"
        assert resolution.default_display() == "800×800"
        assert resolution.display_values() == (
            "600×600",
            "800×800",
            "1000×1000",
            "1200×1200",
        )
        assert resolution.stored_values() == ("600", "800", "1000", "1200")
        assert resolution.saved_key == "art_normalizer_size"
        assert parameters.RESOLUTION_RANGE_TEXT == "600 to 1200 px"

    def test_the_stops_derive_from_the_shared_artwork_constants(self) -> None:
        assert parameters.RESOLUTION_LABELS == ART_RESOLUTION_LABELS
        assert parameters.RESOLUTION_STOPS == tuple(
            str(size) for size in ART_EMBED_SIZE_CHOICES
        )
        assert art_processor.RESOLUTION_LABELS == ART_RESOLUTION_LABELS
        assert art_processor.ALLOWED_EMBEDDED_SIZES == tuple(
            (size, size) for size in ART_EMBED_SIZE_CHOICES
        )

    def test_only_the_shared_keys_are_declared_as_card_settings(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "art_normalizer_recursive",
            "resolution": "art_normalizer_size",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "art_normalizer_recursive",
            "art_normalizer_size",
        )


class TestResolutionMapping:
    """The stored pixel size and the displayed label convert both ways."""

    def test_a_stored_size_shows_its_label(self) -> None:
        assert parameters.resolution_label("600") == "600×600"
        assert parameters.resolution_label("1200") == "1200×1200"

    def test_a_label_maps_to_its_stored_size(self) -> None:
        assert parameters.resolution_stored("600×600") == "600"
        assert parameters.resolution_stored("1000×1000") == "1000"

    def test_a_stored_size_is_accepted_as_its_own_stop(self) -> None:
        assert parameters.resolution_stored("800") == "800"
        assert parameters.resolution_label("800×800") == "800×800"

    def test_unknown_values_fall_back_or_return_none(self) -> None:
        assert parameters.resolution_label("999") == "800×800"
        assert parameters.resolution_label("") == "800×800"
        assert parameters.resolution_stored("999") is None
        assert parameters.resolution_stored("") is None
