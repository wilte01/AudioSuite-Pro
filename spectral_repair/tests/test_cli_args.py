"""Locks for ``utils/cli_args.py``: the launcher handshake the Master Driver speaks.

Changed in 3.0.0: new locks for the launcher argument grammar (F-M2 order #5).
Changed in 4.1.0: locks the shared-spec defaults, the given flags and the
refusal of an out-of-range or off-step attenuation and FFT size (W4-2).
"""

from __future__ import annotations

import pytest

from audio_suite_shared.cli_dataclasses import CLIValidationError
from spectral_repair.core import parameters
from spectral_repair.utils import cli_args

# Changed in 3.6.0: locks the harmonic heal method in the launcher handshake (WP-2).


class TestParse:
    def test_a_bare_path_opens_the_default_repair(self, tmp_path) -> None:
        args = cli_args.parse(["Spectral_Repair.pyw", str(tmp_path)])

        assert args.folder_path == str(tmp_path)
        assert args.operation == "attenuate"
        assert (args.band_low_hz, args.band_high_hz) == (50.0, 60.0)
        assert args.attenuation_db == -12.0

    def test_the_saved_operation_is_read_from_the_handshake(self, tmp_path) -> None:
        args = cli_args.parse(
            [
                "Spectral_Repair.pyw",
                str(tmp_path),
                "--op",
                "heal",
                "--band",
                "900-1100",
                "--db",
                "-18",
                "--start-s",
                "1.5",
                "--end-s",
                "2.5",
                "--method",
                "spectral",
                "--live",
                "--no-start",
            ]
        )

        assert args.operation == "heal"
        assert (args.band_low_hz, args.band_high_hz) == (900.0, 1100.0)
        assert args.attenuation_db == -18.0
        assert args.start_s == 1.5
        assert args.end_s == 2.5
        assert args.method == "spectral"
        assert args.live_mode is True

    def test_the_harmonic_method_is_read_from_the_handshake(self, tmp_path) -> None:
        args = cli_args.parse(
            [
                "Spectral_Repair.pyw",
                str(tmp_path),
                "--op",
                "heal",
                "--method",
                "harmonic",
            ]
        )

        assert args.operation == "heal"
        assert args.method == "harmonic"

    def test_the_driver_display_flags_are_accepted(self, tmp_path) -> None:
        args = cli_args.parse(
            [
                "Spectral_Repair.pyw",
                str(tmp_path),
                "--no-live",
                "--clear-logs",
                "--parallel-run",
            ]
        )

        assert args.live_mode is False
        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_a_malformed_band_is_a_validation_error(self, tmp_path) -> None:
        with pytest.raises(CLIValidationError):
            cli_args.parse(["Spectral_Repair.pyw", str(tmp_path), "--band", "60-50"])

    def test_a_missing_path_is_a_validation_error(self) -> None:
        with pytest.raises(CLIValidationError):
            cli_args.parse(["Spectral_Repair.pyw", "no-such-folder-anywhere"])

    def test_no_arguments_is_an_empty_window(self) -> None:
        args = cli_args.parse(["Spectral_Repair.pyw"])

        assert args.folder_path == ""


class TestSharedDefaultsAndBounds:
    """W4-2: launcher defaults and bounds come from the shared specs."""

    def test_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        args = cli_args.SpectralRepairArgs()

        assert args.operation == parameters.OPERATION.default
        assert args.band_low_hz == parameters.DEFAULT_BAND_LOW_HZ
        assert args.band_high_hz == parameters.DEFAULT_BAND_HIGH_HZ
        assert args.attenuation_db == parameters.ATTENUATION.default
        assert args.start_s == parameters.DEFAULT_START_S
        assert args.end_s == parameters.DEFAULT_END_S
        assert args.method == parameters.METHOD.default
        assert args.n_fft == int(parameters.N_FFT.default)

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"attenuation_db": -61.0}, "Attenuation (dB) must be between"),
            ({"attenuation_db": -12.5}, "Attenuation (dB) must be in steps of 1"),
            ({"n_fft": 300}, "FFT size (samples) must be in steps of 256"),
            ({"n_fft": 32768}, "FFT size (samples) must be between"),
        ],
    )
    def test_out_of_range_or_off_step_values_are_refused(
        self, kwargs: dict[str, float], message: str
    ) -> None:
        args = cli_args.SpectralRepairArgs(**kwargs)

        errors = cli_args.validate_args(args)

        assert any(message in error for error in errors), errors

    def test_a_parse_refuses_an_off_step_fft_size(self, tmp_path) -> None:
        with pytest.raises(CLIValidationError, match="steps of 256"):
            cli_args.parse(["Spectral_Repair.pyw", str(tmp_path), "--n-fft", "300"])

    def test_omitted_options_record_no_given_flags(self, tmp_path) -> None:
        args = cli_args.parse(["Spectral_Repair.pyw", str(tmp_path)])

        assert args.operation_given is False
        assert args.band_given is False
        assert args.attenuation_db_given is False
        assert args.start_s_given is False
        assert args.end_s_given is False
        assert args.method_given is False
        assert args.n_fft_given is False

    def test_given_options_record_each_flag(self, tmp_path) -> None:
        args = cli_args.parse(
            [
                "Spectral_Repair.pyw",
                str(tmp_path),
                "--op",
                "heal",
                "--band",
                "900-1100",
                "--db",
                "-18",
                "--start-s",
                "0.4",
                "--end-s",
                "0.9",
                "--method",
                "harmonic",
                "--n-fft",
                "4096",
            ]
        )

        assert args.operation_given is True
        assert args.band_given is True
        assert args.attenuation_db_given is True
        assert args.start_s_given is True
        assert args.end_s_given is True
        assert args.method_given is True
        assert args.n_fft_given is True

    def test_only_the_given_option_is_marked(self, tmp_path) -> None:
        args = cli_args.parse(
            ["Spectral_Repair.pyw", str(tmp_path), "--method", "spectral"]
        )

        assert args.method_given is True
        assert args.operation_given is False
        assert args.band_given is False
        assert args.attenuation_db_given is False
        assert args.start_s_given is False
        assert args.end_s_given is False
        assert args.n_fft_given is False
