"""Shared Music Format Converter parameter definitions (W2-5).

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-5).
"""

from __future__ import annotations

from music_format_converter.core import encoding_options, formats, parameters


class TestSharedDefinitions:
    """One definition names every row the window and card show."""

    def test_both_surfaces_declare_the_fourteen_rows_in_order(self) -> None:
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "output_dir",
            "output_format",
            "overwrite",
            "copy_stream",
            "quality",
            "rate_mode",
            "bitrate",
            "sample_rate",
            "resampler",
            "bit_depth",
            "delete_originals",
            "normalize_mp3",
            "target_lufs",
            "dither",
        ]
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Output Directory:",
            "Output Format:",
            "If Output Exists:",
            "Stream copy (remux, no re-encode)",
            "Quality Preset:",
            "Rate Mode:",
            "Bitrate (kbps):",
            "Sample Rate:",
            "Resampler:",
            "Bit Depth:",
            "Delete original files after successful conversion",
            "Normalize MP3 output to target loudness",
            "Target Loudness (LUFS):",
            "Apply TPDF dither when reducing bit depth",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "folder",
            "choice",
            "choice",
            "switch",
            "choice",
            "choice",
            "text",
            "choice_slider",
            "choice",
            "choice_slider",
            "switch",
            "switch",
            "slider",
            "switch",
        ]

    def test_choices_and_defaults_come_from_the_tool_lists(self) -> None:
        assert parameters.OUTPUT_FORMAT.display_values() == tuple(
            formats.ALL_OUTPUT_FORMATS
        )
        assert parameters.OUTPUT_FORMAT.default == "mp3"
        assert parameters.OVERWRITE.display_values() == tuple(
            encoding_options.GUI_OVERWRITE_RULES
        )
        assert parameters.OVERWRITE.default == "ask"
        assert parameters.QUALITY.display_values() == tuple(
            encoding_options.QUALITY_PRESETS
        )
        assert parameters.QUALITY.default == "highest"
        assert parameters.RATE_MODE.display_values() == tuple(
            encoding_options.RATE_MODES
        )
        assert parameters.RATE_MODE.default == "auto"
        assert parameters.SAMPLE_RATE.display_values() == tuple(
            encoding_options.SAMPLE_RATE_PRESETS
        )
        assert parameters.SAMPLE_RATE.default == "source"
        assert parameters.RESAMPLER.display_values() == tuple(
            encoding_options.RESAMPLERS
        )
        assert parameters.RESAMPLER.default == encoding_options.RESAMPLER
        assert parameters.BIT_DEPTH.display_values() == tuple(
            encoding_options.BIT_DEPTH_PRESETS
        )
        assert parameters.BIT_DEPTH.default == "auto"

    def test_sliders_and_switches_keep_the_shipped_defaults(self) -> None:
        assert parameters.COPY_STREAM.default is False
        assert parameters.DELETE_ORIGINALS.default is False
        assert parameters.NORMALIZE_MP3.default is False
        assert parameters.DITHER.default is True
        assert (
            parameters.TARGET_LUFS.minimum,
            parameters.TARGET_LUFS.maximum,
            parameters.TARGET_LUFS.step,
            parameters.TARGET_LUFS.default,
        ) == (-40.0, -5.0, 0.5, -16.0)
        assert parameters.SAMPLE_RATE_RANGE_TEXT == "source, 44100 to 192000 Hz"
        assert parameters.BIT_DEPTH_RANGE_TEXT == "auto, 16 to 32-bit float"

    def test_the_saved_keys_are_the_card_state_variables(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "converter_output_dir",
            "converter_output_format",
            "converter_overwrite",
            "converter_copy_stream",
            "converter_quality",
            "converter_rate_mode",
            "converter_bitrate_kbps",
            "converter_sample_rate",
            "converter_resampler",
            "converter_bit_depth",
            "converter_delete_originals",
            "converter_normalize_mp3",
            "converter_target_lufs",
            "converter_dither",
        ]


class TestOverwriteException:
    """GUI Ask is a named parity exception: a batch cannot prompt."""

    def test_the_card_offers_the_three_batch_rules_and_defaults_to_replace(
        self,
    ) -> None:
        assert parameters.CARD_OVERWRITE.label == "If Output Exists:"
        assert parameters.CARD_OVERWRITE.display_values() == (
            "replace",
            "skip",
            "rename",
        )
        assert parameters.CARD_OVERWRITE.default == "replace"
        assert (
            parameters.CARD_OVERWRITE.saved_key
            == parameters.OVERWRITE.saved_key
            == "converter_overwrite"
        )

    def test_the_card_note_explains_why_ask_is_window_only(self) -> None:
        assert "Ask" in parameters.OVERWRITE_CARD_NOTE
        assert "window" in parameters.OVERWRITE_CARD_NOTE
        assert "batch" in parameters.OVERWRITE_CARD_NOTE


class TestSharedCaptions:
    def test_the_delete_warning_and_dialog_title_match_the_window(self) -> None:
        assert (
            parameters.DELETE_WARNING
            == "⚠ Warning: Original files will be permanently deleted!"
        )
        assert parameters.OUTPUT_DIR_DIALOG_TITLE == "Select Output Directory"

    def test_the_bit_depth_reset_caption_names_the_format(self) -> None:
        assert (
            parameters.bit_depth_reset_caption("24", "mp3")
            == "Bit depth 24 reset to auto — MP3 does not store a selectable "
            "bit depth."
        )
        assert (
            parameters.bit_depth_reset_caption("16", "")
            == "Bit depth 16 reset to auto — this format does not store a "
            "selectable bit depth."
        )
