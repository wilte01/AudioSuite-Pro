"""Tests for the Waveform Editor shared parameter definition.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-6).
The window, the Master Driver card, the launcher parser and the CLI command
read one definition, so labels, order, defaults, choices and saved keys cannot
drift apart.
"""

from __future__ import annotations

from waveform_editor.core import parameters


class TestParameters:
    def test_the_definition_matches_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            "Edit script:",
            "Rewrite source files in place",
            "Output folder (optional):",
            "Output format:",
        ]
        assert [spec.kind for spec in specs] == [
            "text",
            "switch",
            "folder",
            "choice",
        ]
        assert [spec.default for spec in specs] == ["", False, "", "auto"]
        assert specs[3].display_values() == ("auto", "wav", "flac")
        assert [spec.saved_key for spec in specs] == [
            "waveform_edits",
            "waveform_in_place",
            "waveform_output_dir",
            "waveform_format",
        ]
        assert parameters.STATE_VARIABLES == {
            "edits": "waveform_edits",
            "in_place": "waveform_in_place",
            "output_dir": "waveform_output_dir",
            "format": "waveform_format",
        }
        assert parameters.WINDOW_VARIABLES == {
            "edits": "script_var",
            "in_place": "in_place_var",
            "output_dir": "output_dir_var",
            "format": "output_format_var",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "waveform_edits",
            "waveform_in_place",
            "waveform_output_dir",
            "waveform_format",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "waveform_edits": "waveform_edits",
            "waveform_in_place": "waveform_in_place",
            "waveform_output_dir": "waveform_output_dir",
            "waveform_format": "waveform_format",
        }
        assert parameters.OUTPUT_DIALOG_TITLE == "Select Waveform Output Folder"
        assert "window" in parameters.INTERACTIVE_NOTE
        assert "Save" in parameters.INTERACTIVE_NOTE
        assert "gain" in parameters.INTERACTIVE_NOTE
        assert "peak target" in parameters.INTERACTIVE_NOTE
        assert "fade curve" in parameters.INTERACTIVE_NOTE

    def test_normalizers_return_canonical_values(self) -> None:
        assert parameters.normalize_edits(" crop:0-1 , gain:-3 ") == (
            "crop:0-1 , gain:-3"
        )
        assert parameters.normalize_edits(None) == ""
        assert parameters.normalize_in_place(True) is True
        assert parameters.normalize_in_place("yes") is False
        assert parameters.normalize_output_dir(" D:/out ") == "D:/out"
        assert parameters.normalize_output_dir(12) == ""
        assert parameters.normalize_format("flac") == "flac"
        assert parameters.normalize_format("mp3") == "auto"
        assert parameters.normalize_format(None) == "auto"
