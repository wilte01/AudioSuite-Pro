"""Tests for spectral_repair.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-2).
Locks the canonical labels, controls, choices, bounds, defaults, saved keys,
variable maps and normalisers used by both Spectral Repair surfaces.
"""

from __future__ import annotations

from spectral_repair.core import parameters
from spectral_repair.core.file_processor import OPERATIONS, RepairSettings
from spectral_repair.core.ops import HEAL_METHODS


class TestSpectralRepairParameters:
    """The canonical parameter contract for both Spectral Repair surfaces."""

    def test_the_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "operation",
            "band",
            "start_s",
            "end_s",
            "attenuation_db",
            "method",
            "n_fft",
        ]
        assert [spec.label for spec in specs] == [
            "Operation:",
            "Band (Hz):",
            "Time (s):",
            "Time (s):",
            "Attenuation (dB):",
            "Heal method:",
            "FFT size (samples):",
        ]
        assert [spec.kind for spec in specs] == [
            "choice",
            "text",
            "text",
            "text",
            "slider",
            "choice",
            "slider",
        ]
        assert [spec.display_values() for spec in specs] == [
            ("attenuate", "heal"),
            (),
            (),
            (),
            (),
            ("interpolate", "spectral", "harmonic"),
            (),
        ]
        defaults = RepairSettings()
        assert [spec.default for spec in specs] == [
            defaults.operation,
            defaults.band_text,
            f"{defaults.start_s:g}",
            f"{defaults.end_s:g}",
            defaults.attenuation_db,
            defaults.method,
            defaults.n_fft,
        ]

    def test_the_sliders_declare_the_shared_bounds_and_steps(self) -> None:
        assert parameters.ATTENUATION.minimum == -60.0
        assert parameters.ATTENUATION.maximum == -1.0
        assert parameters.ATTENUATION.step == 1.0
        assert parameters.N_FFT.minimum == 256
        assert parameters.N_FFT.maximum == 16384
        assert parameters.N_FFT.step == 256

    def test_the_choices_come_from_the_engine_lists(self) -> None:
        assert parameters.BATCH_OPERATIONS == OPERATIONS
        assert parameters.EDITOR_OPERATIONS == tuple(
            name for name in OPERATIONS if name != "replace"
        )
        assert parameters.EDITOR_OPERATIONS == ("attenuate", "heal")
        assert parameters.EDITOR_METHODS == HEAL_METHODS
        assert parameters.EDITOR_METHODS == ("interpolate", "spectral", "harmonic")

    def test_the_variable_maps_match_the_card_and_window_attributes(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "operation": "spectral_repair_op",
            "band": "spectral_repair_band",
            "start_s": "spectral_repair_start",
            "end_s": "spectral_repair_end",
            "attenuation_db": "spectral_repair_db",
            "method": "spectral_repair_method",
            "n_fft": "spectral_repair_n_fft",
        }
        assert parameters.WINDOW_VARIABLES == {
            "operation": "op_var",
            "band": "band_var",
            "start_s": "start_var",
            "end_s": "end_var",
            "attenuation_db": "db_var",
            "method": "method_var",
            "n_fft": "n_fft_var",
        }

    def test_every_parameter_declares_its_shared_saved_key(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "spectral_repair_op",
            "spectral_repair_band",
            "spectral_repair_start",
            "spectral_repair_end",
            "spectral_repair_db",
            "spectral_repair_method",
            "spectral_repair_n_fft",
        ]
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "spectral_repair_op",
            "spectral_repair_band",
            "spectral_repair_start",
            "spectral_repair_end",
            "spectral_repair_db",
            "spectral_repair_method",
            "spectral_repair_n_fft",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            name: name for name in parameters.EXTERNAL_CARD_SETTINGS
        }

    def test_the_time_rule_and_regions_note_name_the_shared_contract(self) -> None:
        assert parameters.TIME_RANGE_HINT == "0 = to end"
        assert "Regions" in parameters.REGIONS_CARD_NOTE
        assert "window" in parameters.REGIONS_CARD_NOTE
        assert "every file" in parameters.REGIONS_CARD_NOTE

    def test_the_choice_and_band_normalisers_keep_valid_ids(self) -> None:
        assert parameters.normalize_operation("heal") == "heal"
        assert parameters.normalize_operation("replace") == "attenuate"
        assert parameters.normalize_operation("junk") == "attenuate"
        assert parameters.normalize_operation(None) == "attenuate"
        assert parameters.normalize_method("harmonic") == "harmonic"
        assert parameters.normalize_method("junk") == "interpolate"
        assert parameters.normalize_band("1200-2600") == "1200-2600"
        assert parameters.normalize_band(" 900 - 1100 ") == "900-1100"
        assert parameters.normalize_band("60-50") == "50-60"
        assert parameters.normalize_band(42) == "50-60"

    def test_the_time_and_slider_normalisers_keep_canonical_text(self) -> None:
        assert parameters.normalize_start("1.250") == "1.25"
        assert parameters.normalize_start("-1") == "0"
        assert parameters.normalize_start("later") == "0"
        assert parameters.normalize_end("2.5") == "2.5"
        assert parameters.normalize_end(None) == "0"
        assert parameters.normalize_attenuation("-12") == "-12"
        assert parameters.normalize_attenuation("-18.0") == "-18"
        assert parameters.normalize_attenuation("-99") == "-12"
        assert parameters.normalize_attenuation("loud") == "-12"
        assert parameters.normalize_n_fft("4096") == "4096"
        assert parameters.normalize_n_fft("99999") == "2048"
        assert parameters.normalize_n_fft("junk") == "2048"
        assert set(parameters.SLIDER_NORMALIZERS) == {"attenuation_db", "n_fft"}
