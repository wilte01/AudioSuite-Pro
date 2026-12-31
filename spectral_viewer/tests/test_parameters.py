"""Tests for the Spectral Viewer's shared parameter definition.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-7).
The window, the Master Driver card, the launcher parser and the
``audiosuite spectrogram`` command all read one ``ParameterSpec`` per setting,
so labels, order, bounds, choices and saved keys cannot drift apart.
"""

from __future__ import annotations

import pytest

from spectral_viewer.core import parameters
from spectral_viewer.core.spectrogram import (
    CMAP_CHOICES,
    DEFAULT_CMAP,
    DEFAULT_DB_RANGE,
    DEFAULT_N_FFT,
    MAX_ANALYSIS_SECONDS,
)


class TestCanonicalContract:
    def test_parameter_order_labels_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Export folder (optional):",
            "Time (s):",
            "Time (s):",
            "Max frequency (Hz):",
            "Colour range (dB):",
            "FFT size (samples):",
            "Colour map:",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "folder",
            "text",
            "text",
            "text",
            "slider",
            "slider",
            "choice",
        ]
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "output_dir",
            "start_s",
            "end_s",
            "max_freq",
            "db_range",
            "n_fft",
            "cmap",
        ]

    def test_defaults_come_from_the_core_constants(self) -> None:
        assert parameters.OUTPUT_DIR.default == ""
        assert parameters.START_S.default == "0"
        assert parameters.END_S.default == "0"
        assert parameters.MAX_FREQ.default == "0"
        assert parameters.DB_RANGE.default == DEFAULT_DB_RANGE
        assert parameters.N_FFT.default == DEFAULT_N_FFT
        assert parameters.CMAP.default == DEFAULT_CMAP
        assert parameters.CMAP.display_values() == CMAP_CHOICES
        assert parameters.CMAP.stored_values() == CMAP_CHOICES

    def test_slider_bounds_and_step(self) -> None:
        assert (parameters.DB_RANGE.minimum, parameters.DB_RANGE.maximum) == (
            10.0,
            140.0,
        )
        assert parameters.DB_RANGE.step == 5.0
        assert (parameters.N_FFT.minimum, parameters.N_FFT.maximum) == (
            256.0,
            16384.0,
        )
        assert parameters.N_FFT.step == 256.0
        assert (parameters.MIN_DB_RANGE, parameters.MAX_DB_RANGE) == (10.0, 140.0)
        assert (parameters.MIN_N_FFT, parameters.MAX_N_FFT) == (256, 16384)

    def test_saved_keys_and_surface_maps(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "spectral_output_dir",
            "spectral_start_s",
            "spectral_end_s",
            "spectral_max_freq",
            "spectral_db_range",
            "spectral_n_fft",
            "spectral_cmap",
        ]
        assert parameters.STATE_VARIABLES == {
            "output_dir": "spectral_output_dir",
            "start_s": "spectral_start_s",
            "end_s": "spectral_end_s",
            "max_freq": "spectral_max_freq",
            "db_range": "spectral_db_range",
            "n_fft": "spectral_n_fft",
            "cmap": "spectral_cmap",
        }
        assert parameters.WINDOW_VARIABLES == {
            "output_dir": "output_dir_var",
            "start_s": "start_var",
            "end_s": "end_var",
            "max_freq": "max_freq_var",
            "db_range": "db_range_var",
            "n_fft": "n_fft_var",
            "cmap": "cmap_var",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == tuple(
            parameters.STATE_VARIABLES.values()
        )
        assert parameters.CARD_SETTING_ALIASES == {
            var: var for var in parameters.STATE_VARIABLES.values()
        }
        assert parameters.OUTPUT_DIALOG_TITLE == "Select Spectrogram Export Folder"


class TestNormalizers:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("1.5", "1.5"),
            ("2.50", "2.5"),
            ("4000", "4000"),
            (0, "0"),
            (2.5, "2.5"),
            ("later", "0"),
            ("", "0"),
            ("nan", "0"),
            (None, "0"),
            (True, "0"),
        ],
    )
    def test_time_text_normalizes_to_finite_number_text(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_start_s(raw) == expected
        assert parameters.normalize_end_s(raw) == expected
        assert parameters.normalize_max_freq(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("80", "80"),
            (80, "80"),
            ("60.5", "60"),
            ("85", "85"),
            ("999", "80"),
            ("abc", "80"),
            (None, "80"),
        ],
    )
    def test_db_range_snaps_to_the_shared_step(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_db_range(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("2048", "2048"),
            (4096, "4096"),
            ("1000", "1024"),
            ("64", "2048"),
            ("wide", "2048"),
        ],
    )
    def test_n_fft_snaps_to_the_shared_step(self, raw: object, expected: str) -> None:
        assert parameters.normalize_n_fft(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("magma", "magma"),
            ("viridis", "viridis"),
            ("gray", "gray"),
            ("plasma ", "plasma"),
            ("nope", "magma"),
            (None, "magma"),
        ],
    )
    def test_cmap_falls_back_to_the_shared_default(
        self, raw: object, expected: str
    ) -> None:
        assert parameters.normalize_cmap(raw) == expected

    def test_output_dir_trims_text(self) -> None:
        assert parameters.normalize_output_dir("  D:/out  ") == "D:/out"
        assert parameters.normalize_output_dir(None) == ""


class TestWindowError:
    """The launcher, the window and the card share one validation rule."""

    def test_valid_values_pass(self) -> None:
        assert parameters.window_error(0, 0, 0) == ""
        assert parameters.window_error(1.5, 2.5, 4000) == ""

    def test_non_numbers_are_refused(self) -> None:
        assert parameters.window_error("later", 0, 0) == (
            "Start, end and max frequency must be numbers."
        )

    def test_infinite_values_are_refused(self) -> None:
        assert parameters.window_error("nan", 0, 0) == (
            "Start, end and max frequency must be finite numbers."
        )

    def test_negative_values_are_refused(self) -> None:
        assert parameters.window_error(-1, 0, 0) == "Start must be 0 or greater."
        assert parameters.window_error(0, -1, 0) == "End must be 0 or greater."
        assert (
            parameters.window_error(0, 0, -10) == "Max frequency must be 0 or greater."
        )

    def test_cap_is_shared(self) -> None:
        assert parameters.window_error(MAX_ANALYSIS_SECONDS + 1, 0, 0) == (
            f"Start must be {MAX_ANALYSIS_SECONDS} seconds or less."
        )
        assert parameters.window_error(0, MAX_ANALYSIS_SECONDS + 1, 0) == (
            f"End must be {MAX_ANALYSIS_SECONDS} seconds or less."
        )

    def test_end_must_be_later_than_start(self) -> None:
        assert parameters.window_error(5, 5, 0) == "End must be later than start."
        assert parameters.window_error(5, 4, 0) == "End must be later than start."
