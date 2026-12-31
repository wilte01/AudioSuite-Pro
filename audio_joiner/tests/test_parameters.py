"""Tests for the Audio Joiner's shared parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-4).
"""

from __future__ import annotations

from audio_joiner.core import parameters
from audio_joiner.core.models import DEFAULT_CROSSFADE_MS, DEFAULT_GAP_MS


class TestParameters:
    """The canonical contract both surfaces and the command share."""

    def test_the_labels_match_the_canonical_contract(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Segments:",
            "Output file (optional):",
            "Gap (ms):",
            "Crossfade (ms):",
            "Stream-copy when every segment already matches the first file",
        ]

    def test_the_kinds_match_the_canonical_contract(self) -> None:
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "ordered_list",
            "folder",
            "slider",
            "slider",
            "switch",
        ]

    def test_the_defaults_match_the_tool_defaults(self) -> None:
        assert [spec.default for spec in parameters.PARAMETERS] == [
            "",
            "",
            DEFAULT_GAP_MS,
            DEFAULT_CROSSFADE_MS,
            True,
        ]

    def test_the_saved_keys_are_the_cards_shared_keys(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "audio_joiner_order",
            "audio_joiner_output",
            "audio_joiner_gap_ms",
            "audio_joiner_crossfade_ms",
            "audio_joiner_copy",
        ]

    def test_the_mappings_name_every_surface_variable(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "order": "audio_joiner_order",
            "output": "audio_joiner_output",
            "gap_ms": "audio_joiner_gap_ms",
            "crossfade_ms": "audio_joiner_crossfade_ms",
            "copy": "audio_joiner_copy",
        }
        assert parameters.WINDOW_VARIABLES == {
            "order": "order",
            "output": "output_path",
            "gap_ms": "gap_ms",
            "crossfade_ms": "crossfade_ms",
            "copy": "copy_compatible",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "audio_joiner_order",
            "audio_joiner_output",
            "audio_joiner_gap_ms",
            "audio_joiner_crossfade_ms",
            "audio_joiner_copy",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "audio_joiner_order": "audio_joiner_order",
            "audio_joiner_output": "audio_joiner_output",
            "audio_joiner_gap_ms": "audio_joiner_gap_ms",
            "audio_joiner_crossfade_ms": "audio_joiner_crossfade_ms",
            "audio_joiner_copy": "audio_joiner_copy",
        }

    def test_the_sliders_share_one_range_and_step(self) -> None:
        for spec in (parameters.GAP, parameters.CROSSFADE):
            assert (spec.minimum, spec.maximum, spec.step) == (0, 10000, 100)

    def test_the_shared_browse_dialog_constants(self) -> None:
        assert parameters.OUTPUT_DIALOG_TITLE == "Select Joined Output File"
        assert parameters.OUTPUT_DIALOG_EXTENSION == ".wav"
        assert list(parameters.OUTPUT_DIALOG_FILETYPES) == [
            ("WAV files", "*.wav"),
            ("All files", "*.*"),
        ]


class TestNormalizers:
    """Saved and entered values become canonical text or typed values."""

    def test_order_and_output_are_stripped_text(self) -> None:
        assert parameters.normalize_order(" b.wav,a.wav ") == "b.wav,a.wav"
        assert parameters.normalize_order(None) == ""
        assert parameters.normalize_order(12) == ""
        assert parameters.normalize_output(" out.wav ") == "out.wav"
        assert parameters.normalize_output(["x"]) == ""

    def test_a_slider_value_is_kept_on_the_shared_step(self) -> None:
        assert parameters.normalize_gap_ms("500") == "500"
        assert parameters.normalize_gap_ms("500.0") == "500"
        assert parameters.normalize_crossfade_ms("1000") == "1000"

    def test_an_unusable_slider_value_falls_back_to_the_default(self) -> None:
        assert parameters.normalize_gap_ms("soon") == "0"
        assert parameters.normalize_gap_ms("60000") == "0"
        assert parameters.normalize_gap_ms("") == "0"
        assert parameters.normalize_crossfade_ms("-100") == "0"

    def test_copy_is_a_real_boolean(self) -> None:
        assert parameters.normalize_copy(True) is True
        assert parameters.normalize_copy(False) is False
        assert parameters.normalize_copy("no") is True
        assert parameters.normalize_copy(0) is True
        assert parameters.normalize_copy(None) is True

    def test_the_shared_checks_are_re_exported(self) -> None:
        assert parameters.slider_value_error(parameters.GAP, 150) != ""
        assert parameters.slider_value_error(parameters.GAP, 500) == ""
        assert parameters.canonical_slider_text(parameters.GAP, "500") == "500"
        assert set(parameters.SLIDER_NORMALIZERS) == {"gap_ms", "crossfade_ms"}
