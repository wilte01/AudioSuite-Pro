# Changed in 2.7.0: the EQ rack, flags and driver emission are locked (F-S1).
"""Tests for audio_refinery.utils.cli_args.

Changed in 2.5.0: album mode is a flag on this surface too, and defaults off
(F-E1).

Changed in 3.2.0: the launch parser reads the shared scope default and names
both spellings; the window applies it only to a Driver launch, so a standalone
run keeps the choice it saved (REC-3).

Changed in 2.5.0: an exact trim range is configured here too, and a range flag
without ``--trim-mode exact`` is refused rather than ignored (F-E3).

Changed in 2.8.0: the broadband engine and its blend are part of this surface,
and the defaults keep the spectral gate (F-S1 sibling).

Changed in 2.9.0: ``--best-audio`` and ``--auto-stage`` are locked, including
the documented precedence and the empty default.

Changed in 3.6.0: locks the explicit broadband engine picker and DPDFNet.
"""

from __future__ import annotations

import pytest

from audio_refinery.utils.cli_args import RefineryArgs, parse
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

# ── WasLaunchedFromDriver ─────────────────────────────────────────────────


class TestDisplayFlags:
    """Tests for clear_logs and parallel_run display-only fields."""

    def test_defaults(self) -> None:
        args = RefineryArgs()
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_clear_logs_true(self) -> None:
        args = parse(["prog", "--clear-logs"])
        assert args.clear_logs is True
        assert args.parallel_run is False

    def test_clear_logs_false(self) -> None:
        args = parse(["prog", "--no-clear-logs"])
        assert args.clear_logs is False

    def test_parallel_run_true(self) -> None:
        args = parse(["prog", "--parallel-run"])
        assert args.parallel_run is True
        assert args.clear_logs is False

    def test_parallel_run_false(self) -> None:
        args = parse(["prog", "--no-parallel-run"])
        assert args.parallel_run is False

    def test_both_flags(self) -> None:
        args = parse(["prog", "--clear-logs", "--parallel-run"])
        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_clear_logs_wins_over_no(self) -> None:
        args = parse(["prog", "--clear-logs", "--no-clear-logs"])
        assert args.clear_logs is False

    def test_parallel_wins_over_no(self) -> None:
        args = parse(["prog", "--parallel-run", "--no-parallel-run"])
        assert args.parallel_run is False


# ── Best Audio (2.9.0) ────────────────────────────────────────────────────


class TestBestAudioArgs:
    """Both flags resolve to one list, and nothing is on by default (A6)."""

    def test_the_default_is_no_automation(self) -> None:
        assert parse([]).auto_stages == ()

    def test_the_bulk_flag_selects_every_declared_stage(self) -> None:
        from audio_refinery.core.models import AUTO_STAGES

        assert parse(["prog", "--best-audio"]).auto_stages == AUTO_STAGES

    def test_an_explicit_list_parses_in_declared_order(self) -> None:
        args = parse(["prog", "--auto-stage", "eq", "--auto-stage", "trim"])

        assert args.auto_stages == ("trim", "eq")

    def test_the_list_wins_over_the_bulk_flag(self) -> None:
        """The narrower, more explicit statement wins (Appendix E)."""
        args = parse(["prog", "--best-audio", "--auto-stage", "trim"])

        assert args.auto_stages == ("trim",)

    def test_no_best_audio_beside_a_list_keeps_the_list(self) -> None:
        args = parse(["prog", "--no-best-audio", "--auto-stage", "trim"])

        assert args.auto_stages == ("trim",)

    def test_no_best_audio_alone_selects_nothing(self) -> None:
        assert parse(["prog", "--no-best-audio"]).auto_stages == ()

    def test_an_unknown_stage_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--auto-stage", "teleport"])


# ── Existing parse behaviour ──────────────────────────────────────────────


class TestParse:
    """Tests for the existing parse function with new fields."""

    def test_defaults(self) -> None:
        args = parse([])
        assert args.source == ""
        assert args.output == ""
        assert args.auto_start is False
        assert args.auto_end is False
        assert args.dry_run is False
        assert args.stages == "declick,trim,enhance,normalise"
        assert args.clear_logs is False
        assert args.parallel_run is False

    def test_source(self) -> None:
        args = parse(["prog", "--source", "/music"])
        assert args.source == "/music"

    def test_auto_start_end(self) -> None:
        args = parse(["prog", "--auto-start", "--auto-end"])
        assert args.auto_start is True
        assert args.auto_end is True

    def test_dry_run(self) -> None:
        args = parse(["prog", "--dry"])
        assert args.dry_run is True

    def test_stages(self) -> None:
        args = parse(["prog", "--stages", "declick,enhance"])
        assert args.stages == "declick,enhance"

    def test_noise_reduction_defaults(self) -> None:
        args = parse([])
        assert args.reduce_hum is False
        assert args.hum_frequency == 60
        assert args.hum_harmonics == 8
        assert args.hum_quality == 30.0
        assert args.reduce_broadband is False
        assert args.noise_start_ms == 0
        assert args.noise_end_ms == 500
        assert args.gate_threshold_db == 3.0

    def test_noise_reduction_flags_parsed(self) -> None:
        args = parse(
            [
                "prog",
                "--reduce-hum",
                "--hum-frequency",
                "50",
                "--hum-harmonics",
                "4",
                "--hum-quality",
                "45.0",
                "--reduce-broadband",
                "--noise-start",
                "100",
                "--noise-end",
                "900",
                "--gate-threshold",
                "6.0",
            ]
        )
        assert args.reduce_hum is True
        assert args.hum_frequency == 50
        assert args.hum_harmonics == 4
        assert args.hum_quality == 45.0
        assert args.reduce_broadband is True
        assert args.noise_start_ms == 100
        assert args.noise_end_ms == 900
        assert args.gate_threshold_db == 6.0

    def test_all_flags_combined(self) -> None:
        args = parse(
            [
                "prog",
                "--source",
                "/music",
                "--auto-start",
                "--auto-end",
                "--dry",
                "--clear-logs",
                "--parallel-run",
            ]
        )
        assert args.source == "/music"
        assert args.auto_start is True
        assert args.auto_end is True
        assert args.dry_run is True
        assert args.clear_logs is True
        assert args.parallel_run is True


class TestExactTrimArgs:
    """The five exact-trim options, and the combinations that are refused."""

    def test_defaults_are_silence_trimming(self) -> None:
        args = parse(["prog"])
        assert args.trim_mode == "silence"
        assert args.trim_start is None
        assert args.trim_end is None
        assert args.trim_duration is None
        assert args.trim_copy is False
        assert RefineryArgs().trim_mode == "silence"

    def test_an_exact_range_parses(self) -> None:
        args = parse(
            [
                "prog",
                "--trim-mode",
                "exact",
                "--trim-start",
                "250",
                "--trim-end",
                "750",
                "--trim-copy",
            ]
        )
        assert args.trim_mode == "exact"
        assert args.trim_start == 250
        assert args.trim_end == 750
        assert args.trim_copy is True

    def test_a_duration_replaces_the_end(self) -> None:
        args = parse(["prog", "--trim-mode", "exact", "--trim-duration", "750"])
        assert args.trim_duration == 750
        assert args.trim_end is None

    def test_a_range_flag_without_the_mode_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--trim-start", "250"])

    def test_copy_without_the_mode_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--trim-copy"])

    def test_exact_without_a_range_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--trim-mode", "exact"])

    def test_an_end_and_a_duration_together_are_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(
                [
                    "prog",
                    "--trim-mode",
                    "exact",
                    "--trim-end",
                    "750",
                    "--trim-duration",
                    "500",
                ]
            )

    def test_a_negative_start_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--trim-mode", "exact", "--trim-start", "-5"])

    def test_no_trim_copy_turns_the_flag_off(self) -> None:
        args = parse(
            [
                "prog",
                "--trim-mode",
                "exact",
                "--trim-end",
                "750",
                "--trim-copy",
                "--no-trim-copy",
            ]
        )
        assert args.trim_copy is False


class TestAlbumMode:
    """The flag the Master Driver emits, and the default that keeps runs unchanged."""

    def test_album_mode_defaults_off(self) -> None:
        assert parse(["prog"]).album_mode is False
        assert RefineryArgs().album_mode is False

    def test_album_mode_flag_reaches_the_args(self) -> None:
        assert parse(["prog", "--album-mode"]).album_mode is True

    def test_no_album_mode_turns_it_off_again(self) -> None:
        assert parse(["prog", "--album-mode", "--no-album-mode"]).album_mode is False


class TestEqBands:
    """--eq-band is repeatable, keeps order, and validates through the engine."""

    def test_no_bands_by_default(self) -> None:
        assert parse(["prog"]).eq_bands == ()

    def test_each_band_is_kept_in_the_order_given(self) -> None:
        args = parse(
            [
                "prog",
                "--eq-band",
                "peaking,1000,3,1",
                "--eq-band",
                "highpass,40",
            ]
        )
        assert args.eq_bands == ("peaking,1000,3,1", "highpass,40")

    def test_an_unknown_band_kind_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", "--eq-band", "teleport,1000,3,1"])

    def test_a_ninth_band_is_refused(self) -> None:
        argv = ["prog"]
        for _ in range(9):
            argv.extend(["--eq-band", "peaking,1000,1,1"])
        with pytest.raises(SystemExit):
            parse(argv)


# Changed in 2.7.0: the dynamics flags and the stage they imply (F-S2).
class TestDynamicsFlags:
    """A dynamics flag both configures the stage and selects it."""

    def test_defaults_leave_the_stage_off(self) -> None:
        args = parse(["prog"])

        assert args.dynamics is False
        assert args.comp_threshold == pytest.approx(-18.0)
        assert args.comp_ratio == pytest.approx(4.0)
        assert args.limiter_ceiling == pytest.approx(-1.0)

    def test_a_single_flag_implies_the_stage(self) -> None:
        args = parse(["prog", "--comp-threshold", "-24"])

        assert args.dynamics is True
        assert args.comp_threshold == pytest.approx(-24.0)

    def test_the_limiter_flags_round_trip(self) -> None:
        args = parse(
            [
                "prog",
                "--limiter-ceiling",
                "-2.5",
                "--limiter-lookahead",
                "3",
                "--limiter-release",
                "250",
            ]
        )

        assert args.dynamics is True
        assert args.limiter_ceiling == pytest.approx(-2.5)
        assert args.limiter_lookahead == pytest.approx(3.0)
        assert args.limiter_release == pytest.approx(250.0)

    @pytest.mark.parametrize(
        "argv",
        [
            ["--comp-ratio", "0.5"],
            ["--comp-threshold", "3"],
            ["--comp-attack", "0"],
            ["--limiter-ceiling", "2"],
            ["--limiter-lookahead", "-1"],
        ],
    )
    def test_an_unrenderable_value_is_refused(self, argv: list[str]) -> None:
        with pytest.raises(SystemExit):
            parse(["prog", *argv])


class TestHumModeArgs:
    """Hum detection is the default and --hum-frequency is the override (2.8.0)."""

    def test_the_default_measures_the_file(self) -> None:
        args = parse([])

        assert args.hum_auto is True
        assert args.hum_frequency == 60

    def test_an_explicit_frequency_is_the_override(self) -> None:
        args = parse(["prog", "--hum-frequency", "50"])

        assert args.hum_auto is False
        assert args.hum_frequency == 50

    def test_the_auto_switch_is_explicit(self) -> None:
        off = parse(["prog", "--no-hum-auto"])
        on = parse(["prog", "--hum-auto", "--hum-frequency", "50"])

        assert off.hum_auto is False
        assert on.hum_auto is True
        assert on.hum_frequency == 50


class TestProfileWindowArgs:
    """The profile window is measured per file unless a region is named (2.8.0)."""

    def test_the_default_measures_the_file(self) -> None:
        args = parse([])

        assert args.profile_auto is True
        assert args.noise_start_ms == 0
        assert args.noise_end_ms == 500

    def test_a_named_region_is_the_override(self) -> None:
        args = parse(["prog", "--noise-start", "100", "--noise-end", "900"])

        assert args.profile_auto is False
        assert args.noise_start_ms == 100
        assert args.noise_end_ms == 900

    def test_the_auto_switch_is_explicit(self) -> None:
        off = parse(["prog", "--no-profile-auto"])
        on = parse(["prog", "--profile-auto", "--noise-start", "100"])

        assert off.profile_auto is False
        assert on.profile_auto is True
        assert on.noise_start_ms == 100


class TestNoiseEngineArgs:
    """The broadband engine and its blend reach a GUI launch (2.8.0)."""

    def test_the_defaults_keep_the_spectral_engine(self) -> None:
        args = parse([])

        assert args.broadband_engine == "spectral"
        assert args.denoise_amount == 100.0

    def test_the_flags_parse(self) -> None:
        args = parse(
            [
                "prog",
                "--broadband-engine",
                "rnnoise",
                "--denoise-amount",
                "40",
            ]
        )

        assert args.broadband_engine == "rnnoise"
        assert args.denoise_amount == 40.0

    def test_dpdfnet_parses_as_an_engine(self) -> None:
        args = parse(["prog", "--broadband-engine", "dpdfnet"])

        assert args.broadband_engine == "dpdfnet"

    def test_the_old_neural_name_is_not_a_launch_choice(self) -> None:
        """The legacy name is mapped in stored settings, not accepted as a CLI input."""
        with pytest.raises(SystemExit):
            parse(["prog", "--broadband-engine", "neural"])

    def test_the_16_bit_opt_in_is_a_flag(self) -> None:
        """The downmix is off unless the launch asks for it."""
        assert parse([]).allow_16bit_output is False

        args = parse(["prog", "--broadband-engine", "rnnoise", "--allow-16bit-output"])

        assert args.allow_16bit_output is True


class TestRecursiveScope:
    """The launcher reads the shared default and names either spelling (REC-3)."""

    def test_a_launch_without_the_flag_reads_the_shared_default(self) -> None:
        assert parse([]).recursive is DEFAULT_RECURSIVE_SCAN

    def test_recursive_turns_the_scope_on(self) -> None:
        assert parse(["--recursive"]).recursive is True

    def test_no_recursive_turns_it_off(self) -> None:
        assert parse(["--no-recursive"]).recursive is False


class TestExplicitOptions:
    """A bare launch names no option and must keep the restored settings."""

    def test_a_bare_launch_names_nothing(self) -> None:
        assert parse(["prog"]).explicit == frozenset()

    def test_named_flags_are_recorded_with_equals_syntax(self) -> None:
        args = parse(
            [
                "prog",
                "--stages",
                "reduce_noise",
                "--broadband-engine=dpdfnet",
                "--reduce-broadband",
                "--denoise-amount",
                "55",
                "--no-best-audio",
            ]
        )

        assert args.explicit == frozenset(
            {
                "stages",
                "broadband_engine",
                "reduce_broadband",
                "denoise_amount",
                "best_audio",
            }
        )

    def test_named_source_does_not_mark_other_defaults_explicit(self) -> None:
        args = parse(["prog", "--source", "in"])

        assert args.explicit == frozenset({"source"})
        assert args.reduce_hum is False
        assert args.broadband_engine == "spectral"

    def test_an_abbreviated_option_is_not_applied(self) -> None:
        """The parser and ``explicit`` must agree on which options were named."""
        args = parse(["prog", "--broadband-eng", "dpdfnet"])

        assert args.broadband_engine == "spectral"
        assert args.explicit == frozenset()
