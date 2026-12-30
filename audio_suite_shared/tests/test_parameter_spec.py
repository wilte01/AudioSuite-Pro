"""Contract tests for the shared parameter definition dataclasses.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md P0-2).
Changed in 4.1.0: adds the ``choice_slider`` kind (W2-4).
"""

from __future__ import annotations

import dataclasses

import pytest

from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    canonical_slider_text,
    slider_normalizer,
    slider_value_error,
)


def _choice_spec(**overrides: object) -> ParameterSpec:
    """Return one valid choice parameter with optional overrides."""
    fields: dict[str, object] = {
        "key": "operation",
        "label": "Operation:",
        "kind": "choice",
        "default": "mono_mean",
        "choices": (
            Choice(label="Mono mean", stored="mono_mean"),
            Choice(label="Stereo width", stored="width"),
        ),
        "saved_key": "demo_operation",
    }
    fields.update(overrides)
    return ParameterSpec(**fields)  # type: ignore[arg-type]


class TestFrozenRecords:
    """Both records are immutable values."""

    def test_parameter_spec_is_frozen(self) -> None:
        spec = _choice_spec()
        with pytest.raises(dataclasses.FrozenInstanceError):
            spec.label = "Other:"  # type: ignore[misc]

    def test_choice_is_frozen(self) -> None:
        choice = Choice(label="Left", stored="left")
        with pytest.raises(dataclasses.FrozenInstanceError):
            choice.stored = "right"  # type: ignore[misc]


class TestValidation:
    """A spec that cannot describe a control is refused at construction."""

    @pytest.mark.parametrize("kind", ["", "dropdown", "unknown"])
    def test_unknown_kind_is_refused(self, kind: str) -> None:
        with pytest.raises(ValueError, match="kind"):
            _choice_spec(kind=kind)

    def test_empty_key_is_refused(self) -> None:
        with pytest.raises(ValueError, match="key"):
            _choice_spec(key="")

    def test_empty_label_is_refused(self) -> None:
        with pytest.raises(ValueError, match="label"):
            _choice_spec(label="")

    def test_empty_choice_text_or_id_is_refused(self) -> None:
        with pytest.raises(ValueError, match="label"):
            Choice(label="", stored="left")
        with pytest.raises(ValueError, match="stored"):
            Choice(label="Left", stored="")

    def test_a_choice_parameter_needs_choices(self) -> None:
        with pytest.raises(ValueError, match="choices"):
            _choice_spec(choices=())

    def test_a_choice_slider_needs_choices(self) -> None:
        with pytest.raises(ValueError, match="choices"):
            _choice_spec(kind="choice_slider", choices=())

    def test_duplicate_labels_are_refused(self) -> None:
        with pytest.raises(ValueError, match="duplicate"):
            _choice_spec(
                choices=(
                    Choice(label="Left", stored="left"),
                    Choice(label="Left", stored="right"),
                )
            )

    def test_duplicate_stored_ids_are_refused(self) -> None:
        with pytest.raises(ValueError, match="duplicate"):
            _choice_spec(
                choices=(
                    Choice(label="Left", stored="left"),
                    Choice(label="Other left", stored="left"),
                )
            )

    def test_a_slider_needs_both_bounds(self) -> None:
        with pytest.raises(ValueError, match="bounds"):
            _choice_spec(kind="slider", choices=(), minimum=None, maximum=400.0)
        with pytest.raises(ValueError, match="bounds"):
            _choice_spec(kind="slider", choices=(), minimum=0.0, maximum=None)

    def test_a_slider_needs_ordered_bounds(self) -> None:
        with pytest.raises(ValueError, match="bounds"):
            _choice_spec(kind="slider", choices=(), minimum=400.0, maximum=0.0)

    def test_a_slider_step_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match="step"):
            _choice_spec(
                kind="slider", choices=(), minimum=0.0, maximum=400.0, step=0.0
            )

    def test_a_choice_default_must_be_one_of_its_choices(self) -> None:
        with pytest.raises(ValueError, match="default"):
            _choice_spec(default="bogus")
        with pytest.raises(ValueError, match="default"):
            _choice_spec(kind="choice_slider", default="bogus")

    def test_a_slider_default_must_be_inside_its_bounds(self) -> None:
        with pytest.raises(ValueError, match="bounds"):
            _choice_spec(
                kind="slider", choices=(), default=401.0, minimum=0.0, maximum=400.0
            )
        with pytest.raises(ValueError, match="numeric"):
            _choice_spec(
                kind="slider", choices=(), default="wide", minimum=0.0, maximum=400.0
            )

    def test_a_slider_default_must_be_on_its_step(self) -> None:
        with pytest.raises(ValueError, match="step"):
            _choice_spec(
                kind="slider",
                choices=(),
                default=122.0,
                minimum=0.0,
                maximum=600.0,
                step=5.0,
            )
        valid = _choice_spec(
            kind="slider",
            choices=(),
            default=120.0,
            minimum=0.0,
            maximum=600.0,
            step=5.0,
        )
        assert valid.default == 120.0


class TestDisplayMapping:
    """Display labels and stored ids convert in both directions."""

    def test_display_values_keep_their_declared_order(self) -> None:
        spec = _choice_spec()
        assert spec.display_values() == ("Mono mean", "Stereo width")
        assert spec.stored_values() == ("mono_mean", "width")

    def test_display_text_maps_to_the_stored_id(self) -> None:
        spec = _choice_spec()
        assert spec.to_stored("Stereo width") == "width"
        assert spec.to_stored("Unknown") is None

    def test_stored_id_maps_to_the_display_text(self) -> None:
        spec = _choice_spec()
        assert spec.to_display("width") == "Stereo width"
        assert spec.to_display("unknown") is None

    def test_the_label_is_kept_exactly(self) -> None:
        assert _choice_spec(label="Width (percent):").label == "Width (percent):"
        assert _choice_spec(label="Include subfolders").label == "Include subfolders"

    def test_the_default_display_text_is_the_default_id_s_label(self) -> None:
        spec = _choice_spec(default="width")
        assert spec.default_display() == "Stereo width"

    def test_an_unknown_stored_id_shows_the_default_label(self) -> None:
        spec = _choice_spec(default="width")
        assert spec.display_for_stored("bogus") == "Stereo width"

    def test_a_choice_slider_maps_its_labels_and_stored_ids(self) -> None:
        spec = _choice_spec(kind="choice_slider")
        assert spec.display_values() == ("Mono mean", "Stereo width")
        assert spec.stored_values() == ("mono_mean", "width")
        assert spec.to_stored("Stereo width") == "width"
        assert spec.to_display("width") == "Stereo width"
        assert spec.display_for_stored("mono_mean") == "Mono mean"


def _slider_spec(**overrides: object) -> ParameterSpec:
    """Return one valid slider parameter with optional overrides."""
    fields: dict[str, object] = {
        "key": "min_silence",
        "label": "Minimum silence (ms):",
        "kind": "slider",
        "default": 700,
        "minimum": 100.0,
        "maximum": 5000.0,
        "step": 50.0,
        "saved_key": "demo_min_silence",
    }
    fields.update(overrides)
    return ParameterSpec(**fields)  # type: ignore[arg-type]


class TestSliderHelpers:
    def test_canonical_text_snaps_to_step_and_keeps_integers_plain(self) -> None:
        spec = _slider_spec()
        assert canonical_slider_text(spec, "900.0") == "900"
        assert canonical_slider_text(spec, "924") == "900"
        assert canonical_slider_text(spec, "926") == "950"

    @pytest.mark.parametrize("value", [None, True, "bad", "nan", "inf", "99"])
    def test_bad_or_outside_values_fall_back_to_default_text(self, value) -> None:
        assert canonical_slider_text(_slider_spec(), value) == "700"

    def test_non_slider_spec_is_refused(self) -> None:
        with pytest.raises(ValueError):
            canonical_slider_text(_choice_spec(), "1")
        with pytest.raises(ValueError):
            slider_value_error(_choice_spec(), 1)

    def test_slider_value_error_reports_the_failed_rule(self) -> None:
        spec = _slider_spec()
        assert slider_value_error(spec, 900) == ""
        assert "number" in slider_value_error(spec, "x")
        assert "between" in slider_value_error(spec, 99)
        assert "steps" in slider_value_error(spec, 925)

    def test_slider_normalizer_uses_the_canonical_rule(self) -> None:
        normalize = slider_normalizer(_slider_spec())
        assert normalize("924") == "900"
        assert normalize("926") == "950"
        assert normalize("bad") == "700"
