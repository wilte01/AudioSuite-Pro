"""Tests for metadata_scrubber.core.parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-1).
Locks the one switch definition, the four shared saved keys, the card aliases
and the custom-tag contract the window and the card share.
"""

from metadata_scrubber.core import parameters
from metadata_scrubber.utils import tag_prefs


class TestMetadataScrubberParameters:
    """The canonical switch contract for both Metadata Scrubber surfaces."""

    def test_the_four_switches_are_in_window_and_card_order(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "preserve_lyrics",
            "preserve_album_artist",
            "preserve_embedded_art",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Preserve Lyrics (USLT/SYLT)",
            "Preserve Album Artist (TPE2)",
            "Preserve Embedded Art (APIC)",
        ]
        assert [spec.kind for spec in specs] == ["switch"] * 4
        assert [spec.default for spec in specs] == [False, True, True, True]
        assert [spec.display_values() for spec in specs] == [(), (), (), ()]
        assert [spec.saved_key for spec in specs] == [
            "metadata_scrubber_recursive",
            "metadata_scrubber_preserve_lyrics",
            "metadata_scrubber_preserve_album_artist",
            "metadata_scrubber_preserve_embedded_art",
        ]

    def test_preserve_switches_exclude_the_scope_row(self) -> None:
        assert [spec.key for spec in parameters.PRESERVE_SWITCHES] == [
            "preserve_lyrics",
            "preserve_album_artist",
            "preserve_embedded_art",
        ]

    def test_the_card_variables_and_aliases_match_the_shared_keys(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "scrubber_recursive",
            "preserve_lyrics": "scrubber_preserve_lyrics",
            "preserve_album_artist": "scrubber_preserve_album_artist",
            "preserve_embedded_art": "scrubber_preserve_embedded_art",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "scrubber_recursive",
            "scrubber_preserve_lyrics",
            "scrubber_preserve_album_artist",
            "scrubber_preserve_embedded_art",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "scrubber_recursive": "metadata_scrubber_recursive",
            "scrubber_preserve_lyrics": "metadata_scrubber_preserve_lyrics",
            "scrubber_preserve_album_artist": "metadata_scrubber_preserve_album_artist",
            "scrubber_preserve_embedded_art": "metadata_scrubber_preserve_embedded_art",
        }

    def test_custom_tags_are_window_only_with_its_saved_key_and_note(self) -> None:
        assert parameters.KEPT_TAGS_KEY == "metadata_scrubber_kept_tags"
        assert tag_prefs.KEPT_TAGS_KEY == parameters.KEPT_TAGS_KEY
        assert parameters.KEPT_TAGS_LABEL == "Select Custom Tags to Preserve:"
        assert parameters.CUSTOM_TAGS_CARD_NOTE == (
            "Note: Custom tags are chosen in the Metadata Scrubber window's "
            "tag checklist."
        )
