"""Tests for replaygain_analyzer.core.parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-2).
Locks the one parameter definition, the shared saved keys, the card aliases and
the window/card state variable maps used by both ReplayGain surfaces.
"""

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from replaygain_analyzer.core import parameters


class TestReplayGainParameters:
    """The canonical parameter contract for both ReplayGain surfaces."""

    def test_the_four_parameters_are_in_window_and_card_order(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "recursive",
            "target_lufs",
            "tag_mode",
            "apply_lossless_gain",
        ]
        assert [spec.label for spec in specs] == [
            "Include subfolders",
            "Target LUFS Level:",
            "Tag format:",
            "Apply track gain losslessly to MP3 files",
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "choice_slider",
            "choice",
            "switch",
        ]
        assert [spec.default for spec in specs] == [
            DEFAULT_RECURSIVE_SCAN,
            "-16.0",
            "auto",
            False,
        ]
        assert [spec.display_values() for spec in specs] == [
            (),
            ("-12.0", "-14.0", "-16.0", "-18.0", "-23.0"),
            ("Auto", "ReplayGain", "R128"),
            (),
        ]
        assert [spec.saved_key for spec in specs] == [
            "replaygain_recursive",
            "replaygain_target_lufs",
            "replaygain_tag_mode",
            "replaygain_apply_gain",
        ]

    def test_choice_stored_values_and_the_lufs_span(self) -> None:
        assert parameters.TARGET_LUFS.stored_values() == (
            "-12.0",
            "-14.0",
            "-16.0",
            "-18.0",
            "-23.0",
        )
        assert parameters.TAG_MODE.stored_values() == ("auto", "replaygain", "r128")
        assert parameters.TARGET_LUFS.default_display() == "-16.0"
        assert parameters.TAG_MODE.default_display() == "Auto"
        assert parameters.TARGET_LUFS_RANGE_TEXT == "-23 to -12"

    def test_the_card_variables_and_aliases_match_the_shared_keys(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "recursive": "rg_recursive",
            "target_lufs": "rg_lufs",
            "tag_mode": "rg_tag_mode",
            "apply_lossless_gain": "rg_apply_gain",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "target_lufs": "target_lufs",
            "tag_mode": "tag_mode",
            "apply_lossless_gain": "apply_lossless_gain_var",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "rg_recursive",
            "rg_lufs",
            "rg_tag_mode",
            "rg_apply_gain",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "rg_recursive": "replaygain_recursive",
            "rg_lufs": "replaygain_target_lufs",
            "rg_tag_mode": "replaygain_tag_mode",
            "rg_apply_gain": "replaygain_apply_gain",
        }

    def test_value_normalizers_return_canonical_stored_values(self) -> None:
        assert parameters.normalize_target_lufs("-16.0") == "-16.0"
        assert parameters.normalize_target_lufs(-23) == "-23.0"
        assert parameters.normalize_target_lufs("-14") == "-14.0"
        assert parameters.normalize_target_lufs("bogus") == "-16.0"
        assert parameters.normalize_target_lufs(0.0) == "-16.0"
        assert parameters.normalize_target_lufs(None) == "-16.0"

        assert parameters.normalize_tag_mode("auto") == "auto"
        assert parameters.normalize_tag_mode("ReplayGain") == "replaygain"
        assert parameters.normalize_tag_mode("R128") == "r128"
        assert parameters.normalize_tag_mode("bogus") == "auto"
        assert parameters.normalize_tag_mode(None) == "auto"
