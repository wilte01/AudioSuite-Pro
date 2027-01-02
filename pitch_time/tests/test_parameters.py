"""tests/test_parameters.py — W4-12 shared parameter contract locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-12).
"""

from __future__ import annotations

from pitch_time.core import parameters


def test_the_parameters_are_ordered_and_named_canonically() -> None:
    assert [spec.label for spec in parameters.PARAMETERS] == [
        "Change:",
        "Tempo rate (factor):",
        "Pitch shift (semitones):",
    ]
    assert [spec.kind for spec in parameters.PARAMETERS] == [
        "choice",
        "slider",
        "slider",
    ]
    assert [spec.default for spec in parameters.PARAMETERS] == ["tempo", 1.0, 0.0]
    assert parameters.MODE.display_values() == ("Tempo", "Pitch")
    assert parameters.MODE.stored_values() == ("tempo", "pitch")
    assert (
        parameters.RATE.minimum,
        parameters.RATE.maximum,
        parameters.RATE.step,
    ) == (0.25, 4.0, 0.05)
    assert (
        parameters.SEMITONES.minimum,
        parameters.SEMITONES.maximum,
        parameters.SEMITONES.step,
    ) == (-24.0, 24.0, 0.1)
    assert [spec.saved_key for spec in parameters.PARAMETERS] == [
        "pitch_time_mode",
        "pitch_time_rate",
        "pitch_time_semitones",
    ]
    assert parameters.DEFAULT_RATE_TEXT == "1"
    assert parameters.DEFAULT_SEMITONES_TEXT == "0"


def test_state_window_and_launcher_names_share_one_table() -> None:
    assert parameters.STATE_VARIABLES == {
        "mode": "pitch_time_mode",
        "rate": "pitch_time_rate",
        "semitones": "pitch_time_semitones",
    }
    assert parameters.WINDOW_VARIABLES == {
        "mode": "transform_mode",
        "rate": "rate_var",
        "semitones": "semitones_var",
    }
    assert parameters.LAUNCHER_FIELDS == {
        "rate": "rate",
        "semitones": "semitones",
    }
    assert parameters.EXTERNAL_CARD_SETTINGS == (
        "pitch_time_mode",
        "pitch_time_rate",
        "pitch_time_semitones",
    )
    assert parameters.CARD_SETTING_ALIASES == {
        "pitch_time_mode": "pitch_time_mode",
        "pitch_time_rate": "pitch_time_rate",
        "pitch_time_semitones": "pitch_time_semitones",
    }


def test_normalizers_produce_canonical_saved_text() -> None:
    assert parameters.normalize_mode(" pitch ") == "pitch"
    assert parameters.normalize_mode("bogus") == "tempo"
    assert parameters.normalize_rate("1.250") == "1.25"
    assert parameters.normalize_rate("9") == "1"
    assert parameters.normalize_semitones("-2.0") == "-2"
    assert parameters.normalize_semitones("soon") == "0"
    assert parameters.normalize_value("rate", 1.5) == "1.5"


def test_slider_validation_refuses_range_and_step_errors() -> None:
    assert (
        parameters.slider_value_error(parameters.RATE, 1.23)
        == "Tempo rate (factor) must be in steps of 0.05."
    )
    assert "between 0.25 and 4" in parameters.slider_value_error(parameters.RATE, 9)
    assert "between -24 and 24" in parameters.slider_value_error(
        parameters.SEMITONES, 30
    )
