# Changed in 3.2.0: the recursive scan handshake (REC-2).
"""Tests for the Restoration tool's launcher argument parsing.

Same fixed positional block as every folder tool, with this tool's two options
after it.  The spellings are the click command's own, so a user reading
``audiosuite declip --help`` sees what the driver emits.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.

Changed in 2.4.1: ``looks_like_driver_argv`` now requires the mode flag plus
an orchestration token, so a bare ``--dry`` is no longer a handshake (WP-4).
Changed in 3.0.0: ``--mode`` and the de-crackle settings are parsed and
validated (F-M4 order #6).
Changed in 3.6.0: ``--stages`` and ``--diagnose`` are parsed and validated
(WP-3).
Changed in 4.1.0: W4-1 locks the shared spec defaults, the ``*_given``
flags and the strict bounds/step checks through ``slider_value_error``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from restoration.core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from restoration.core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from restoration.core.dereverb import DEFAULT_RT60_S
from restoration.core.wow_flutter import DEFAULT_DRIFT_CENTS
from restoration.utils.cli_args import RestorationArgs, looks_like_driver_argv, parse


def _parse(*args: str) -> RestorationArgs:
    """Parse *args* as the argv tail.

    Args:
        *args: Tokens after the program name.

    Returns:
        The parsed arguments.
    """
    with patch.object(sys, "argv", ["Restoration.pyw", *args]):
        return parse()


class TestDefaults:
    """No arguments, no validation."""

    def test_no_arguments_give_the_defaults(self) -> None:
        args = parse([])

        assert args.folder_path == ""
        assert args.threshold == DEFAULT_THRESHOLD
        assert args.run_ms == DEFAULT_MAX_RUN_MS
        assert args.live_mode is False

    def test_a_lone_folder_is_parsed(self, tmp_path: Path) -> None:
        assert _parse(str(tmp_path)).folder_path == str(tmp_path)


class TestHandshakeSlots:
    """The positional block the driver emits."""

    def test_dry_start_end_slots_are_read(self, tmp_path: Path) -> None:
        args = _parse(str(tmp_path), "--dry", "--start", "--end")

        assert (args.live_mode, args.auto_start, args.auto_end) == (False, True, True)

    def test_live_slot_is_read(self, tmp_path: Path) -> None:
        args = _parse(str(tmp_path), "--live", "--no-start", "--no-end")

        assert args.live_mode is True


class TestToolOptions:
    """This tool's own options, after the positional block."""

    def test_the_threshold_is_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path), "--dry", "--no-start", "--no-end", "--threshold", "0.75"
        )

        assert args.threshold == pytest.approx(0.75)

    def test_the_width_limit_is_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path), "--dry", "--no-start", "--no-end", "--max-run-ms", "12"
        )

        assert args.run_ms == 12

    def test_the_display_only_flags_are_accepted(self, tmp_path: Path) -> None:
        args = _parse(str(tmp_path), "--dry", "--no-start", "--no-end", "--clear-logs")

        assert args.clear_logs is True

    def test_a_non_numeric_width_keeps_the_default(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path), "--dry", "--no-start", "--no-end", "--max-run-ms", "wide"
        )

        assert args.run_ms == DEFAULT_MAX_RUN_MS


class TestModeOptions:
    """The mode and its settings, read from the driver's argv."""

    def test_the_default_mode_is_declip(self) -> None:
        assert parse([]).mode == "declip"

    def test_the_mode_is_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path), "--dry", "--no-start", "--no-end", "--mode", "decrackle"
        )

        assert args.mode == "decrackle"

    def test_the_decrackle_settings_are_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--crackle-ratio",
            "5.5",
            "--crackle-max-ms",
            "3.5",
        )

        assert args.crackle_ratio == pytest.approx(5.5)
        assert args.crackle_max_ms == pytest.approx(3.5)

    def test_the_shipped_defaults_are_the_dsp_s(self) -> None:
        args = parse([])

        assert (args.crackle_ratio, args.crackle_max_ms) == (
            DEFAULT_RATIO,
            DEFAULT_MAX_WIDTH_MS,
        )

    def test_an_unknown_mode_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            # Every documented mode ships as of order #8; a misspelling is
            # what the mode check refuses.
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--mode",
                "dereverbing",
            )

        assert exit_info.value.code == 1

    def test_a_ratio_at_one_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--crackle-ratio",
                "1.0",
            )

        assert exit_info.value.code == 1

    def test_a_zero_crackle_width_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--crackle-max-ms",
                "0",
            )

        assert exit_info.value.code == 1

    def test_the_wow_mode_and_threshold_are_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--mode",
            "wowflutter",
            "--wow-drift-cents",
            "4.5",
        )

        assert args.mode == "wowflutter"
        assert args.wow_drift_cents == pytest.approx(4.5)

    def test_the_wow_threshold_defaults_to_the_dsp_s(self) -> None:
        assert parse([]).wow_drift_cents == DEFAULT_DRIFT_CENTS

    def test_the_dereverb_mode_and_time_are_parsed(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--mode",
            "dereverb",
            "--dereverb-rt60",
            "0.9",
        )

        assert args.mode == "dereverb"
        assert args.dereverb_rt60 == pytest.approx(0.9)

    def test_the_reverb_time_defaults_to_the_dsp_s(self) -> None:
        assert parse([]).dereverb_rt60 == DEFAULT_RT60_S

    def test_a_zero_reverb_time_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--dereverb-rt60",
                "0",
            )

        assert exit_info.value.code == 1

    def test_a_zero_wow_threshold_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--wow-drift-cents",
                "0",
            )

        assert exit_info.value.code == 1


class TestValidation:
    """A run that cannot start exits 1 with a message."""

    def test_a_missing_folder_exits(self) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse("D:/definitely/not/here", "--dry", "--no-start", "--no-end")

        assert exit_info.value.code == 1

    @pytest.mark.parametrize("threshold", ["0", "1.5"])
    def test_an_out_of_range_threshold_exits(
        self, tmp_path: Path, threshold: str
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--threshold",
                threshold,
            )

        assert exit_info.value.code == 1

    def test_a_zero_width_limit_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path), "--dry", "--no-start", "--no-end", "--max-run-ms", "0"
            )

        assert exit_info.value.code == 1


class TestChainAndDiagnoseOptions:
    """The ordered chain and diagnosis options (WP-3)."""

    def test_stages_and_diagnose_default_off(self) -> None:
        args = parse([])

        assert args.stages == ""
        assert args.diagnose is False

    def test_stages_is_parsed_in_order(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--stages",
            "decrackle,declip",
        )

        assert args.stages == "decrackle,declip"

    def test_diagnose_flag_is_parsed(self, tmp_path: Path) -> None:
        args = _parse(str(tmp_path), "--dry", "--no-start", "--no-end", "--diagnose")

        assert args.diagnose is True

    def test_an_unknown_stage_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--stages",
                "declip,nope",
            )

        assert exit_info.value.code == 1

    def test_an_empty_stages_value_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--stages",
                ",",
            )

        assert exit_info.value.code == 1


class TestGivenFlagsAndSharedBounds:
    """W4-1: the window learns which flags came from argv, and bounds are strict."""

    def test_the_shared_specs_supply_every_default(self) -> None:
        from restoration.core import parameters

        args = RestorationArgs()
        assert args.recursive is bool(parameters.RECURSIVE.default)
        assert args.mode == parameters.MODE.default
        assert args.threshold == parameters.THRESHOLD.default
        assert args.run_ms == parameters.MAX_RUN.default
        assert args.crackle_ratio == parameters.CRACKLE_RATIO.default
        assert args.crackle_max_ms == parameters.CRACKLE_MAX_MS.default
        assert args.wow_drift_cents == parameters.WOW_DRIFT.default
        assert args.dereverb_rt60 == parameters.DEREVERB_RT60.default
        assert args.stages == parameters.STAGES.default
        for flag in (
            "live_mode_given",
            "threshold_given",
            "run_ms_given",
            "mode_given",
            "crackle_ratio_given",
            "crackle_max_ms_given",
            "wow_drift_cents_given",
            "dereverb_rt60_given",
            "stages_given",
            "recursive_given",
            "diagnose_given",
        ):
            assert getattr(args, flag) is False, flag

    def test_each_explicit_option_sets_its_given_flag(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--live",
            "--no-start",
            "--no-end",
            "--mode",
            "decrackle",
            "--threshold",
            "0.9",
            "--max-run-ms",
            "12",
            "--crackle-ratio",
            "5.0",
            "--crackle-max-ms",
            "3.0",
            "--wow-drift-cents",
            "4.0",
            "--dereverb-rt60",
            "0.8",
            "--stages",
            "decrackle,declip",
            "--recursive",
            "--diagnose",
        )
        assert args.live_mode_given is True
        assert args.mode_given is True
        assert args.threshold_given is True
        assert args.run_ms_given is True
        assert args.crackle_ratio_given is True
        assert args.crackle_max_ms_given is True
        assert args.wow_drift_cents_given is True
        assert args.dereverb_rt60_given is True
        assert args.stages_given is True
        assert args.recursive_given is True
        assert args.diagnose_given is True

    def test_a_lone_folder_and_a_non_numeric_value_leave_given_off(
        self, tmp_path: Path
    ) -> None:
        folder_only = _parse(str(tmp_path))
        assert folder_only.live_mode_given is False
        assert folder_only.threshold_given is False

        ignored = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--max-run-ms",
            "wide",
        )
        assert ignored.run_ms == DEFAULT_MAX_RUN_MS
        assert ignored.run_ms_given is False

    @pytest.mark.parametrize(
        ("option", "value"),
        [
            ("--threshold", "0.49"),
            ("--threshold", "0.995"),
            ("--max-run-ms", "0.5"),
            ("--max-run-ms", "12.5"),
            ("--max-run-ms", "101"),
            ("--crackle-ratio", "2.05"),
            ("--crackle-ratio", "10.5"),
            ("--crackle-max-ms", "1.2"),
            ("--crackle-max-ms", "20.5"),
            ("--wow-drift-cents", "0.7"),
            ("--wow-drift-cents", "20.5"),
            ("--dereverb-rt60", "0.25"),
            ("--dereverb-rt60", "2.1"),
        ],
    )
    def test_an_off_bound_or_off_step_value_exits(
        self, tmp_path: Path, option: str, value: str
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                option,
                value,
            )
        assert exit_info.value.code == 1

    def test_the_upper_bounds_are_accepted(self, tmp_path: Path) -> None:
        args = _parse(
            str(tmp_path),
            "--dry",
            "--no-start",
            "--no-end",
            "--threshold",
            "1.0",
            "--max-run-ms",
            "100",
            "--crackle-ratio",
            "10.0",
            "--crackle-max-ms",
            "20.0",
            "--wow-drift-cents",
            "20.0",
            "--dereverb-rt60",
            "2.0",
        )
        assert args.threshold == pytest.approx(1.0)
        assert args.run_ms == 100
        assert args.crackle_ratio == pytest.approx(10.0)
        assert args.crackle_max_ms == pytest.approx(20.0)
        assert args.wow_drift_cents == pytest.approx(20.0)
        assert args.dereverb_rt60 == pytest.approx(2.0)

    def test_an_explicit_empty_stages_value_exits(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exit_info:
            _parse(
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--stages",
                "",
            )
        assert exit_info.value.code == 1


class TestLooksLikeDriverArgv:
    """The window's guard against treating any argv as a handshake."""

    def test_a_driver_mode_slot_is_recognised(self) -> None:
        assert looks_like_driver_argv(["app.pyw", "D:/music", "--dry", "--no-end"])
        assert looks_like_driver_argv(["app.pyw", "D:/music", "--live", "--start"])

    def test_a_mode_alone_is_not_a_handshake(self) -> None:
        """A person may type ``--dry``; the driver also emits the pairs."""
        assert not looks_like_driver_argv(["app.pyw", "D:/music", "--dry"])

    def test_any_other_argv_is_not_a_handshake(self) -> None:
        assert not looks_like_driver_argv(["app.pyw"])
        assert not looks_like_driver_argv(["pytest", "-q"])


class TestRecursiveHandshake:
    """The driver's scope pair reaches the record the window mirrors (REC-2)."""

    def test_it_defaults_to_the_shared_constant(self) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert RestorationArgs().recursive is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_token_turns_it_on(self, tmp_path: Path) -> None:
        args = parse(
            ["prog", str(tmp_path), "--live", "--start", "--end", "--recursive"]
        )
        assert args.recursive is True

    def test_the_negative_token_turns_it_off(self, tmp_path: Path) -> None:
        args = parse(
            ["prog", str(tmp_path), "--live", "--start", "--end", "--no-recursive"]
        )
        assert args.recursive is False
