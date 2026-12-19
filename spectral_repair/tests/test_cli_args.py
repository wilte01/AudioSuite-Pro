"""Locks for ``utils/cli_args.py``: the launcher handshake the Master Driver speaks.

Changed in 3.0.0: new locks for the launcher argument grammar (F-M2 order #5).
"""

from __future__ import annotations

import pytest

from audio_suite_shared.cli_dataclasses import CLIValidationError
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
