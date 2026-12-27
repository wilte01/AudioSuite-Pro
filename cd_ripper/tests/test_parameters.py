"""CD Ripper's one parameter definition and caption rules.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-3).
"""

from __future__ import annotations

from cd_ripper.core import parameters
from cd_ripper.core.metadata_resolver import FORMAT_OPTIONS


class TestParameterDefinitions:
    """The shared definitions match the canonical W2-3 contract."""

    def test_labels_order_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Output Directory:",
            "Output Format:",
            "Write CUE sheet alongside ripped tracks",
            "Verify Rips:",
            "Test and copy (verify all tracks first)",
            "Read Mode:",
            "Read Attempts (Paranoid only):",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "folder",
            "choice",
            "switch",
            "choice",
            "switch",
            "choice",
            "text",
        ]

    def test_saved_keys_and_state_variables_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "cd_ripper_output_dir",
            "cd_ripper_format",
            "cd_ripper_cue",
            "cd_ripper_verify",
            "cd_ripper_test_and_copy",
            "cd_ripper_read_mode",
            "cd_ripper_read_attempts",
        ]
        assert parameters.STATE_VARIABLES == {
            "output_dir": "cd_ripper_output_dir",
            "format": "cd_ripper_format",
            "quality": "cd_ripper_quality",
            "cue": "cd_ripper_cue",
            "verify": "cd_ripper_verify",
            "test_and_copy": "cd_ripper_test_and_copy",
            "read_mode": "cd_ripper_read_mode",
            "read_attempts": "cd_ripper_read_attempts",
            "tracks": "cd_ripper_tracks",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "cd_ripper_output_dir",
            "cd_ripper_format",
            "cd_ripper_quality",
            "cd_ripper_cue",
            "cd_ripper_verify",
            "cd_ripper_test_and_copy",
            "cd_ripper_read_mode",
            "cd_ripper_read_attempts",
            "cd_ripper_tracks",
        )

    def test_format_choices_show_title_case_and_store_cli_ids(self) -> None:
        spec = parameters.OUTPUT_FORMAT
        assert spec.display_values() == tuple(FORMAT_OPTIONS)
        assert spec.display_values() == ("FLAC", "MP3", "OGG", "M4A", "WAV", "Opus")
        assert spec.stored_values() == ("flac", "mp3", "ogg", "m4a", "wav", "opus")
        assert spec.default == "flac"
        assert spec.default_display() == "FLAC"
        assert spec.to_stored("Opus") == "opus"
        assert spec.display_for_stored("opus") == "Opus"
        assert spec.display_for_stored("unknown") == "FLAC"

    def test_verify_and_read_mode_choices_keep_their_ids(self) -> None:
        assert parameters.VERIFY.display_values() == ("twice", "accuraterip", "off")
        assert parameters.VERIFY.stored_values() == ("twice", "accuraterip", "off")
        assert parameters.VERIFY.default == "twice"
        assert parameters.READ_MODE.display_values() == ("burst", "secure", "paranoid")
        assert parameters.READ_MODE.default == "secure"
        assert parameters.TEST_AND_COPY.label == (
            "Test and copy (verify all tracks first)"
        )
        assert parameters.READ_ATTEMPTS.default == "4"

    def test_quality_rows_follow_the_format_and_share_one_caption(self) -> None:
        assert parameters.QUALITY_LABEL == "Quality"
        assert parameters.QUALITY_KEY == "cd_ripper_quality"
        flac = parameters.quality_choices("FLAC")
        assert flac == parameters.quality_choices("flac")
        assert len(flac) == 3
        assert parameters.quality_range_text(flac) == "3 quality options"
        assert parameters.quality_choices("wav") == ("Default",)
        assert parameters.quality_range_text(("Default",)) == "1 quality option"

    def test_tracks_filter_and_notes_are_shared_strings(self) -> None:
        assert parameters.TRACKS.label == "Tracks:"
        assert parameters.TRACKS.saved_key == "cd_ripper_tracks"
        assert parameters.TRACKS_LABEL == "Tracks:"
        assert "comma-separated" in parameters.TRACKS_HINT
        assert parameters.INTERACTIVE_NOTE.startswith("Note: ")
        assert "CD Ripper window" in parameters.INTERACTIVE_NOTE
        assert parameters.OUTPUT_DIR_DIALOG_TITLE == (
            "Select CD Ripper Output Directory"
        )
