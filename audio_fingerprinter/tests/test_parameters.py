"""Tests for audio_fingerprinter.core.parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-6).
"""

from __future__ import annotations

from audio_fingerprinter.core import parameters


class TestFingerprinterParameters:
    def test_parameter_order_labels_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Include subfolders",
            "fpcalc Binary (auto-detected if empty):",
            "Look up tracks in the AcoustID database",
            "AcoustID API Key:",
            "Write AcoustID tags to matched files",
            "Also write MusicBrainz identifiers (track / artist / album) on a match",
            "MBID Region:",
            "Query MusicBrainz directly",
            "Also write the retrieved ISRCs",
            "Submit the files' own ISRCs to MusicBrainz",
            "MusicBrainz Token (OAuth, scope submit_isrc):",
            "Album Match",
            "Min Score:",
            "Max Length (sec):",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "switch",
            "folder",
            "switch",
            "text",
            "switch",
            "switch",
            "text",
            "switch",
            "switch",
            "switch",
            "text",
            "switch",
            "slider",
            "slider",
        ]

    def test_saved_keys_name_the_real_store_and_card_variables(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "fingerprinter_recursive",
            "fingerprinter_fpcalc",
            "fingerprinter_lookup",
            "acoustid_api_key",
            "fingerprinter_write_tags",
            "fingerprinter_write_mbids",
            "mbid_region",
            "fingerprinter_musicbrainz",
            "fingerprinter_write_isrc",
            "fingerprinter_submit_isrc",
            "musicbrainz_token",
            "fingerprinter_album_mode",
            "fingerprinter_threshold",
            "fingerprinter_max_length",
        ]
        assert parameters.STATE_VARIABLES == {
            "recursive": "fingerprinter_recursive",
            "fpcalc": "fingerprinter_fpcalc",
            "lookup": "fingerprinter_lookup",
            "api_key": "fingerprinter_api_key",
            "write_tags": "fingerprinter_write_tags",
            "write_mbids": "fingerprinter_write_mbids",
            "mbid_region": "fingerprinter_mbid_region",
            "musicbrainz": "fingerprinter_musicbrainz",
            "write_isrc": "fingerprinter_write_isrc",
            "submit_isrc": "fingerprinter_submit_isrc",
            "mb_token": "fingerprinter_mb_token",
            "album_mode": "fingerprinter_album_mode",
            "threshold": "fingerprinter_threshold",
            "max_length": "fingerprinter_max_length",
        }

    def test_defaults_match_the_window_and_card(self) -> None:
        assert [spec.default for spec in parameters.PARAMETERS] == [
            False,
            "",
            True,
            "",
            False,
            False,
            "",
            False,
            False,
            False,
            "",
            False,
            0.5,
            120,
        ]

    def test_sliders_hold_the_parser_bounds_and_steps(self) -> None:
        threshold = parameters.PARAMETERS[-2]
        max_length = parameters.PARAMETERS[-1]
        assert (
            threshold.minimum,
            threshold.maximum,
            threshold.step,
        ) == (0.0, 1.0, 0.05)
        assert (
            max_length.minimum,
            max_length.maximum,
            max_length.step,
        ) == (1.0, 600.0, 1.0)

    def test_all_non_credential_settings_are_shared_preferences(self) -> None:
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "fingerprinter_recursive",
            "fingerprinter_fpcalc",
            "fingerprinter_lookup",
            "fingerprinter_write_tags",
            "fingerprinter_write_mbids",
            "fingerprinter_mbid_region",
            "fingerprinter_musicbrainz",
            "fingerprinter_write_isrc",
            "fingerprinter_submit_isrc",
            "fingerprinter_album_mode",
            "fingerprinter_threshold",
            "fingerprinter_max_length",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "fingerprinter_mbid_region": "mbid_region"
        }

    def test_browse_dialog_constants(self) -> None:
        assert parameters.FPCALC_DIALOG_TITLE == "Select fpcalc Executable"
        assert parameters.FPCALC_FILETYPES == (
            ("Executable", "*.exe"),
            ("All files", "*.*"),
        )


class TestDependencyRules:
    def test_write_mbids_needs_write_tags(self) -> None:
        assert parameters.write_mbids_allowed(False) is False
        assert parameters.write_mbids_allowed(True) is True

    def test_write_isrc_needs_tags_and_musicbrainz(self) -> None:
        assert parameters.write_isrc_allowed(False, False) is False
        assert parameters.write_isrc_allowed(True, False) is False
        assert parameters.write_isrc_allowed(False, True) is False
        assert parameters.write_isrc_allowed(True, True) is True

    def test_submit_isrc_needs_musicbrainz(self) -> None:
        assert parameters.submit_isrc_allowed(False) is False
        assert parameters.submit_isrc_allowed(True) is True
