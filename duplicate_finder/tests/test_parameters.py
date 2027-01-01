"""Tests for the Duplicate Finder's shared parameter definition.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-8).
The window, the Master Driver card, the launcher parser and the
``audiosuite duplicates`` command all read one ``ParameterSpec`` per setting,
so labels, order, bounds, choices and saved keys cannot drift apart.
"""

from __future__ import annotations

import pytest

from duplicate_finder.core import parameters
from duplicate_finder.core.disposition import (
    DEFAULT_DISPOSITION,
    DISPOSITIONS,
    LABELS,
    normalize,
)
from duplicate_finder.core.models import (
    DEFAULT_EXACT_MODE,
    DEFAULT_THRESHOLD,
    EXACT_MODES,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
)


class TestCanonicalContract:
    def test_parameter_order_labels_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Exact matching:",
            "Similarity threshold:",
            "On duplicate:",
            "Quarantine folder:",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "choice",
            "slider",
            "choice",
            "folder",
        ]
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "exact_mode",
            "threshold",
            "disposition",
            "quarantine_dir",
        ]

    def test_defaults_come_from_the_core_constants(self) -> None:
        assert parameters.EXACT_MODE.default == DEFAULT_EXACT_MODE
        assert parameters.THRESHOLD.default == DEFAULT_THRESHOLD
        assert parameters.DISPOSITION.default == DEFAULT_DISPOSITION
        assert parameters.QUARANTINE_DIR.default == ""
        assert parameters.EXACT_MODE.display_values() == EXACT_MODES
        assert parameters.EXACT_MODE.stored_values() == EXACT_MODES
        assert parameters.DISPOSITION.display_values() == DISPOSITIONS
        assert parameters.DISPOSITION.stored_values() == DISPOSITIONS

    def test_slider_bounds_and_step(self) -> None:
        assert (parameters.THRESHOLD.minimum, parameters.THRESHOLD.maximum) == (
            THRESHOLD_MIN,
            THRESHOLD_MAX,
        )
        assert parameters.THRESHOLD.step == 0.01

    def test_saved_keys_and_surface_maps(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "duplicate_exact_mode",
            "duplicate_threshold",
            "duplicate_disposition",
            "duplicate_quarantine_dir",
        ]
        assert parameters.STATE_VARIABLES == {
            "exact_mode": "duplicate_exact_mode",
            "threshold": "duplicate_threshold",
            "disposition": "duplicate_disposition",
            "quarantine_dir": "duplicate_quarantine_dir",
        }
        assert parameters.WINDOW_VARIABLES == {
            "exact_mode": "exact_mode",
            "threshold": "threshold",
            "disposition": "disposition",
            "quarantine_dir": "quarantine_dir",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == tuple(
            parameters.STATE_VARIABLES.values()
        )
        assert parameters.CARD_SETTING_ALIASES == {
            var: var for var in parameters.STATE_VARIABLES.values()
        }
        assert parameters.QUARANTINE_DIALOG_TITLE == "Select Quarantine Folder"
        assert parameters.QUARANTINE_HINT == (
            "Leave blank to use a duplicate_quarantine folder inside the "
            "scanned folder."
        )
        assert parameters.LABELS is LABELS


class TestNormalizers:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("off", "off"),
            ("only", "only"),
            ("also", "also"),
            (" ALSO ", "also"),
            ("sometimes", "off"),
            ("", "off"),
            (None, "off"),
            (7, "off"),
        ],
    )
    def test_exact_mode_falls_back_to_the_spec_default(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_exact_mode(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("0.1", "0.1"),
            (0.25, "0.25"),
            ("0.055", "0.06"),
            ("0.41", "0.1"),
            ("0.0", "0.1"),
            ("later", "0.1"),
            (None, "0.1"),
        ],
    )
    def test_threshold_snaps_to_the_shared_step(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_threshold(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("quarantine", "quarantine"),
            ("delete", "delete"),
            ("asx-stub", "asx-stub"),
            ("stub", "asx-stub"),
            (" Move ", "quarantine"),
            ("bogus", "quarantine"),
            ("", "quarantine"),
            (None, "quarantine"),
        ],
    )
    def test_disposition_uses_canonical_values(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_disposition(raw) == expected

    def test_quarantine_dir_trims_text(self) -> None:
        assert parameters.normalize_quarantine_dir("  D:/q  ") == "D:/q"
        assert parameters.normalize_quarantine_dir(None) == ""

    def test_normalize_alias_matches_core(self) -> None:
        assert parameters.normalize_disposition("stub") == normalize("stub")


class TestOptionValidation:
    """The launcher, the command and the saved store share one rule."""

    def test_valid_values_pass(self) -> None:
        assert parameters.options_error(0.1, "quarantine", "off") == ""
        assert parameters.option_errors(0.02, "delete", "only") == []
        assert parameters.option_errors(0.4, "asx-stub", "also") == []

    def test_out_of_band_threshold_is_refused(self) -> None:
        assert parameters.options_error(0.01, "quarantine", "off") == (
            "Similarity threshold must be between 0.02 and 0.4."
        )
        assert parameters.options_error(0.41, "quarantine", "off") == (
            "Similarity threshold must be between 0.02 and 0.4."
        )

    def test_off_step_threshold_is_refused_not_rounded(self) -> None:
        assert parameters.options_error(0.105, "quarantine", "off") == (
            "Similarity threshold must be in steps of 0.01."
        )
        assert parameters.options_error(0.025, "quarantine", "off") == (
            "Similarity threshold must be in steps of 0.01."
        )

    def test_unknown_disposition_is_refused(self) -> None:
        assert parameters.options_error(0.1, "bogus", "off") == (
            "On duplicate must be one of quarantine, delete, asx-stub, not 'bogus'."
        )

    def test_unknown_exact_mode_is_refused(self) -> None:
        assert parameters.options_error(0.1, "quarantine", "sometimes") == (
            "Exact matching must be one of off, only, also, not 'sometimes'."
        )

    def test_every_problem_is_reported_in_order(self) -> None:
        assert parameters.option_errors(0.99, "bogus", "sometimes") == [
            "Similarity threshold must be between 0.02 and 0.4.",
            "On duplicate must be one of quarantine, delete, asx-stub, not 'bogus'.",
            "Exact matching must be one of off, only, also, not 'sometimes'.",
        ]
