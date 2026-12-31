"""Tests for the Stem Separator's one shared parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-5).
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.gpu_utils import DEVICE_CHOICES
from stem_separator.core import parameters
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
)

EXPECTED_SAVED_KEYS = (
    "stem_recursive",
    "stem_separator_output_dir",
    "stem_separator_format",
    "stem_separator_bit_depth",
    "stem_separator_sample_rate",
    "stem_separator_model",
    "stem_separator_device",
    "stem_separator_two_stem",
    "stem_separator_vocals",
    "stem_separator_drums",
    "stem_separator_bass",
    "stem_separator_other",
    "stem_separator_guitar",
    "stem_separator_piano",
    "stem_separator_mix",
)


def test_the_shared_definition_matches_the_canonical_contract() -> None:
    specs = parameters.PARAMETERS
    assert [spec.label for spec in specs] == [
        "Include subfolders",
        "Stem output folder:",
        "Format:",
        "Bit depth:",
        "Sample rate:",
        "Demucs model:",
        "Device:",
        "Two stems: vocals and instrumental",
        "Vocals",
        "Drums",
        "Bass",
        "Other",
        "Guitar",
        "Piano",
        "Also write the mix",
    ]
    assert [spec.kind for spec in specs] == [
        "switch",
        "folder",
        "choice",
        "choice",
        "choice",
        "choice",
        "choice",
        "switch",
        "switch",
        "switch",
        "switch",
        "switch",
        "switch",
        "switch",
        "switch",
    ]
    assert [spec.default for spec in specs] == [
        DEFAULT_RECURSIVE_SCAN,
        "",
        "wav",
        "16",
        "model",
        "htdemucs",
        "auto",
        False,
        True,
        True,
        True,
        True,
        True,
        True,
        False,
    ]
    assert [spec.saved_key for spec in specs] == list(EXPECTED_SAVED_KEYS)


def test_choice_lists_match_the_tool_and_shared_device_list() -> None:
    assert parameters.FORMAT.display_values() == OUTPUT_FORMATS
    assert parameters.BIT_DEPTH.display_values() == BIT_DEPTH_CHOICES
    assert parameters.SAMPLE_RATE.display_values() == SAMPLE_RATE_CHOICES
    assert parameters.MODEL.display_values() == MODEL_CHOICES
    assert parameters.DEVICE.display_values() == DEVICE_CHOICES


def test_required_hint_is_built_from_the_six_stem_list() -> None:
    assert parameters.REQUIRED_HINT == (
        "Required \u2014 each track gets its own subfolder here: "
        "vocals, drums, bass, other, guitar and piano. "
        "At least one stem must be ticked."
    )
    assert parameters.SIX_STEM_LIST in parameters.REQUIRED_HINT
    assert all(name in parameters.REQUIRED_HINT for name in SIX_STEM_NAMES)


def test_maps_cover_every_parameter_and_its_saved_key() -> None:
    specs = parameters.PARAMETERS
    assert list(parameters.STATE_VARIABLES) == [spec.key for spec in specs]
    assert list(parameters.WINDOW_VARIABLES) == [spec.key for spec in specs]
    assert set(parameters.STATE_VARIABLES.values()) == set(
        parameters.EXTERNAL_CARD_SETTINGS
    )
    for spec in specs:
        state_var = parameters.STATE_VARIABLES[spec.key]
        assert parameters.CARD_SETTING_ALIASES[state_var] == spec.saved_key
    assert parameters.GROUP_TITLES == ("Output", "Model and device", "Stems")


def test_normalizers_keep_stored_values_valid() -> None:
    assert parameters.normalize_output_dir("  D:/stems  ") == "D:/stems"
    assert parameters.normalize_output_dir(None) == ""
    assert parameters.normalize_format("flac") == "flac"
    assert parameters.normalize_format("ogg") == "wav"
    assert parameters.normalize_bit_depth("24") == "24"
    assert parameters.normalize_bit_depth("32") == "16"
    assert parameters.normalize_sample_rate("source") == "source"
    assert parameters.normalize_sample_rate("48000") == "model"
    assert parameters.normalize_model("htdemucs_6s") == "htdemucs_6s"
    assert parameters.normalize_model("mdx") == "htdemucs"
    assert parameters.normalize_device("cpu") == "cpu"
    assert parameters.normalize_device("tpu") == "auto"
    assert parameters.normalize_recursive(True) is True
    assert parameters.normalize_recursive("yes") is False
    assert parameters.normalize_two_stem(True) is True
    assert parameters.normalize_mix(1) is False
