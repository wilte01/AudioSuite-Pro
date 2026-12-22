"""Tests for ``stem_separator.core.models``.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.7.0: locks the model registry (htdemucs_6s adds guitar and
piano, refused for four-stem models), two-stem names, the output choices and
their validation (WP-6).
"""

from __future__ import annotations

import numpy as np
import pytest

from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    DEFAULT_BIT_DEPTH,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_SAMPLE_RATE,
    MIX_FILENAME,
    MODEL_CHOICES,
    MODEL_SAMPLE_RATE,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
    STEM_NAMES,
    TWO_STEM_NAMES,
    SeparatedTrack,
    StemSeparationParams,
    mix_filename,
    normalise_stems,
    output_suffix,
    selectable_stems,
    split_stem_list,
    stems_for_model,
)


class TestModelRegistry:
    """Each model names its stems; the six-stem model adds guitar and piano."""

    def test_the_model_list_has_three_models(self) -> None:
        assert MODEL_CHOICES == ("htdemucs", "htdemucs_ft", "htdemucs_6s")

    def test_four_stem_models_return_the_four_stems(self) -> None:
        assert stems_for_model("htdemucs") == STEM_NAMES
        assert stems_for_model("htdemucs_ft") == STEM_NAMES

    def test_six_stem_model_adds_guitar_and_piano(self) -> None:
        assert stems_for_model("htdemucs_6s") == SIX_STEM_NAMES
        assert SIX_STEM_NAMES == ("vocals", "drums", "bass", "other", "guitar", "piano")

    def test_unknown_model_raises(self) -> None:
        with pytest.raises(ValueError) as caught:
            stems_for_model("nope")
        assert "nope" in str(caught.value)

    def test_selectable_stems_falls_back_to_the_four_stem_list(self) -> None:
        assert selectable_stems("htdemucs_6s") == SIX_STEM_NAMES
        assert selectable_stems("htdemucs") == STEM_NAMES
        assert selectable_stems("stale-model") == STEM_NAMES

    def test_split_stem_list_normalises_names(self) -> None:
        assert split_stem_list(" Vocals , PIANO ,, ") == ("vocals", "piano")
        assert split_stem_list(" , ") == ()


class TestNormaliseStems:
    """The selection is validated once, in canonical order."""

    def test_none_means_every_stem(self) -> None:
        assert normalise_stems(None) == STEM_NAMES
        assert normalise_stems(()) == STEM_NAMES

    def test_requested_stems_come_back_in_model_order(self) -> None:
        assert normalise_stems(("bass", "vocals")) == ("vocals", "bass")

    def test_duplicates_collapse(self) -> None:
        assert normalise_stems(("drums", "drums")) == ("drums",)

    def test_unknown_name_raises(self) -> None:
        with pytest.raises(ValueError) as caught:
            normalise_stems(("piano",))
        assert "piano" in str(caught.value)

    def test_six_stem_model_accepts_guitar_and_piano(self) -> None:
        selected = normalise_stems(("piano", "guitar"), model="htdemucs_6s")

        assert selected == ("guitar", "piano")

    def test_six_stem_model_defaults_to_all_six(self) -> None:
        assert normalise_stems(None, model="htdemucs_6s") == SIX_STEM_NAMES

    @pytest.mark.parametrize("model", ["htdemucs", "htdemucs_ft"])
    @pytest.mark.parametrize("name", ["guitar", "piano"])
    def test_four_stem_models_refuse_guitar_and_piano(
        self, model: str, name: str
    ) -> None:
        with pytest.raises(ValueError) as caught:
            normalise_stems((name,), model=model)
        assert name in str(caught.value)

    def test_two_stem_mode_selects_vocals_and_instrumental(self) -> None:
        assert normalise_stems(None, two_stem=True) == TWO_STEM_NAMES
        assert normalise_stems(("instrumental",), two_stem=True) == ("instrumental",)

    def test_two_stem_mode_takes_no_model_stem(self) -> None:
        with pytest.raises(ValueError) as caught:
            normalise_stems(("drums",), two_stem=True)
        assert "drums" in str(caught.value)


class TestOutputNames:
    """The suffix and mix name follow the chosen container."""

    def test_default_is_wav(self) -> None:
        assert output_suffix() == ".wav"
        assert mix_filename() == MIX_FILENAME == "mix.wav"
        assert output_suffix("flac") == ".flac"
        assert mix_filename("flac") == "mix.flac"

    def test_unknown_format_raises(self) -> None:
        with pytest.raises(ValueError) as caught:
            output_suffix("ogg")
        assert "ogg" in str(caught.value)


class TestStemSeparationParams:
    """A run's parameters describe themselves and reject what cannot work."""

    def test_defaults_are_a_complete_live_run_shape(self) -> None:
        params = StemSeparationParams(output_dir="out")

        assert params.model == DEFAULT_MODEL
        assert params.resolved_stems() == STEM_NAMES
        assert params.two_stem is False
        assert params.output_format == DEFAULT_FORMAT == "wav"
        assert params.bit_depth == DEFAULT_BIT_DEPTH == "16"
        assert params.sample_rate == DEFAULT_SAMPLE_RATE == "model"
        assert OUTPUT_FORMATS == ("wav", "flac")
        assert BIT_DEPTH_CHOICES == ("source", "16", "24")
        assert SAMPLE_RATE_CHOICES == ("model", "source")
        assert params.validate() == []

    def test_missing_output_directory_is_a_problem(self) -> None:
        problems = StemSeparationParams(output_dir="  ").validate()

        assert problems
        assert "output directory" in problems[0].lower()

    def test_unknown_model_is_a_problem(self) -> None:
        problems = StemSeparationParams(output_dir="out", model="nope").validate()

        assert any("model" in problem for problem in problems)

    def test_no_selected_stem_is_a_problem(self) -> None:
        params = StemSeparationParams(output_dir="out", stems=("piano",))

        assert params.validate()

    def test_six_stem_model_resolves_all_six_by_default(self) -> None:
        params = StemSeparationParams(output_dir="out", model="htdemucs_6s")

        assert params.resolved_stems() == SIX_STEM_NAMES
        assert params.validate() == []

    def test_two_stem_params_resolve_to_the_two_names(self) -> None:
        params = StemSeparationParams(
            output_dir="out", model="htdemucs_6s", two_stem=True
        )

        assert params.resolved_stems() == TWO_STEM_NAMES
        assert params.validate() == []

    def test_unknown_output_choices_are_problems(self) -> None:
        params = StemSeparationParams(
            output_dir="out",
            output_format="ogg",
            bit_depth="32",
            sample_rate="48000",
        )

        joined = " ".join(params.validate())
        assert "format" in joined and "ogg" in joined
        assert "bit depth" in joined and "32" in joined
        assert "sample rate" in joined and "48000" in joined


class TestSeparatedTrack:
    """The result knows how long the stems it carries are."""

    def test_duration_comes_from_the_longest_stem(self) -> None:
        track = SeparatedTrack(
            sample_rate=MODEL_SAMPLE_RATE,
            stems={
                "vocals": np.zeros((2, MODEL_SAMPLE_RATE), dtype=np.float32),
                "drums": np.zeros((2, MODEL_SAMPLE_RATE // 2), dtype=np.float32),
            },
        )

        assert track.duration_seconds() == pytest.approx(1.0)
        assert track.instrumental_gain_db == 0.0

    def test_empty_result_has_no_duration(self) -> None:
        assert (
            SeparatedTrack(sample_rate=MODEL_SAMPLE_RATE, stems={}).duration_seconds()
            == 0.0
        )

    def test_mix_filename_is_wav(self) -> None:
        assert MIX_FILENAME.endswith(".wav")
