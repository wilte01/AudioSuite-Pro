"""Tests for the Stem Separator's GUI argument parser.

The parser is what the Master Driver and a launcher invoke, so its defaults
must match the tool's own (``htdemucs``, every stem of the model, auto device,
16-bit WAV at model rate) and an invalid stem or model must fail at launch
rather than in the middle of a run.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.2.0: the driver's ``--recursive`` / ``--no-recursive`` pair
reaches the parsed namespace.

Changed in 3.7.0: covers ``--two-stem``, ``--format``, ``--bit-depth`` and
``--sample-rate``, the unset ``--stems`` default and the model-aware stem
check (piano/guitar accepted for htdemucs_6s, refused for four-stem models)
(WP-6).
Changed in 4.1.0: covers the given-flag record and the explicit
``--no-two-stem`` / ``--no-mix`` switches (W4-5).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from stem_separator.core.models import (
    DEFAULT_MODEL,
    SIX_STEM_NAMES,
    STEM_NAMES,
    TWO_STEM_NAMES,
)
from stem_separator.utils import cli_args
from stem_separator.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep preference reads away from the developer's shared config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield
    suite_config._invalidate_cache()


def _parse(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> object:
    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw", *argv])
    return cli_args.parse()


class TestDefaults:
    """No arguments opens the GUI on its own defaults."""

    def test_no_arguments_is_a_blank_setup(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(monkeypatch, [])

        assert args.folder_path is None
        assert args.live_mode is False
        assert args.output_dir == ""
        assert args.model == DEFAULT_MODEL
        assert args.stems is None
        assert args.two_stem is False
        assert args.output_format == "wav"
        assert args.bit_depth == "16"
        assert args.sample_rate == "model"
        assert args.mix is False
        assert args.device == "auto"
        assert args.auto_start is False
        assert args.auto_end is False
        assert args.recursive is DEFAULT_RECURSIVE_SCAN


class TestToolOptions:
    """A driver launch maps every flag onto the parsed namespace."""

    def test_a_full_driver_launch(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        args = _parse(
            monkeypatch,
            [
                str(tmp_path),
                "--live",
                "--start",
                "--end",
                "--output-dir",
                str(tmp_path / "stems"),
                "--model",
                "htdemucs_ft",
                "--stems",
                "vocals,bass",
                "--format",
                "flac",
                "--bit-depth",
                "24",
                "--sample-rate",
                "source",
                "--mix",
                "--device",
                "cpu",
            ],
        )

        assert args.folder_path == str(tmp_path)
        assert args.live_mode is True
        assert args.auto_start is True
        assert args.auto_end is True
        assert args.output_dir == str(tmp_path / "stems")
        assert args.model == "htdemucs_ft"
        assert args.stems == ("vocals", "bass")
        assert args.output_format == "flac"
        assert args.bit_depth == "24"
        assert args.sample_rate == "source"
        assert args.mix is True
        assert args.device == "cpu"

    def test_the_six_stem_model_and_its_extra_stems_parse(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(
            monkeypatch,
            ["--model", "htdemucs_6s", "--stems", "piano,guitar"],
        )

        assert args.model == "htdemucs_6s"
        assert args.stems == ("piano", "guitar")

    def test_without_stems_the_model_exports_its_own_stems(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(monkeypatch, ["--model", "htdemucs_6s"])

        from stem_separator.core.models import normalise_stems

        assert normalise_stems(args.stems, model=args.model) == SIX_STEM_NAMES
        assert normalise_stems(args.stems, model=DEFAULT_MODEL) == STEM_NAMES

    def test_two_stem_flag_and_names(self, monkeypatch: pytest.MonkeyPatch) -> None:
        args = _parse(monkeypatch, ["--two-stem"])
        from stem_separator.core.models import normalise_stems

        assert args.two_stem is True
        assert normalise_stems(args.stems, two_stem=True) == TWO_STEM_NAMES

    def test_dry_is_the_default_and_live_is_explicit(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        assert _parse(monkeypatch, [str(tmp_path)]).live_mode is False
        assert _parse(monkeypatch, [str(tmp_path), "--dry"]).live_mode is False

    def test_driver_handshake_flags_are_accepted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(monkeypatch, ["--clear-logs", "--parallel-run"])

        assert args.clear_logs is True
        assert args.parallel_run is True

    def test_unknown_arguments_are_ignored(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(monkeypatch, ["--something-new"])

        assert args.folder_path is None


class TestValidation:
    """A value the tool cannot honour fails at launch."""

    def test_piano_is_refused_for_a_four_stem_model(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--stems", "piano"])
        assert "piano" in capsys.readouterr().err

    def test_guitar_is_refused_for_the_finetuned_four_stem_model(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--model", "htdemucs_ft", "--stems", "guitar"])

    def test_two_stem_mode_refuses_a_model_stem(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--two-stem", "--stems", "drums"])

    def test_empty_stem_list_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--stems", ","])

    def test_unknown_stem_fails_for_the_six_stem_model(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--model", "htdemucs_6s", "--stems", "kazoo"])

    def test_unknown_model_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--model", "mdx_extra"])

    @pytest.mark.parametrize(
        "option",
        [
            ["--format", "ogg"],
            ["--bit-depth", "32"],
            ["--sample-rate", "48000"],
        ],
    )
    def test_unknown_output_choice_fails(
        self, monkeypatch: pytest.MonkeyPatch, option: list[str]
    ) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, option)

    def test_missing_folder_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["/definitely/not/here"])


class TestRecursiveHandshake:
    """The scan pair the driver appends reaches the window's variable."""

    @pytest.mark.parametrize("flag", ["--recursive", "--no-recursive"])
    def test_the_pair_sets_the_scope(
        self, monkeypatch: pytest.MonkeyPatch, flag: str
    ) -> None:
        args = _parse(monkeypatch, [flag])

        assert args.recursive is (flag == "--recursive")
        assert args.recursive_given is True


class TestGivenFlags:
    """W4-5: the window applies only what the launcher actually gave."""

    def test_no_arguments_records_no_given_option(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(monkeypatch, [])

        for attr in (
            "output_dir_given",
            "model_given",
            "stems_given",
            "two_stem_given",
            "output_format_given",
            "bit_depth_given",
            "sample_rate_given",
            "mix_given",
            "device_given",
            "recursive_given",
            "live_mode_given",
        ):
            assert getattr(args, attr) is False, attr

    def test_a_full_launch_records_every_given_option(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        args = _parse(
            monkeypatch,
            [
                str(tmp_path),
                "--live",
                "--output-dir",
                str(tmp_path / "stems"),
                "--model",
                "htdemucs_ft",
                "--stems",
                "vocals,instrumental",
                "--two-stem",
                "--format",
                "flac",
                "--bit-depth",
                "24",
                "--sample-rate",
                "source",
                "--mix",
                "--device",
                "cpu",
                "--recursive",
            ],
        )

        for attr in (
            "output_dir_given",
            "model_given",
            "stems_given",
            "two_stem_given",
            "output_format_given",
            "bit_depth_given",
            "sample_rate_given",
            "mix_given",
            "device_given",
            "recursive_given",
            "live_mode_given",
        ):
            assert getattr(args, attr) is True, attr

    def test_the_negative_switches_are_explicit_and_given(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        args = _parse(
            monkeypatch,
            ["--no-two-stem", "--no-mix", "--no-recursive", "--dry"],
        )

        assert args.two_stem is False
        assert args.two_stem_given is True
        assert args.mix is False
        assert args.mix_given is True
        assert args.recursive is False
        assert args.recursive_given is True
        assert args.live_mode is False
        assert args.live_mode_given is True

    def test_explicit_stems_follow_the_saved_six_stem_model(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        prefs.save_model("htdemucs_6s")

        args = _parse(monkeypatch, ["--stems", "piano"])

        assert args.stems == ("piano",)
        assert args.model_given is False

    def test_saved_two_stem_mode_rejects_model_stems_without_no_two_stem(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        prefs.save_two_stem(True)

        with pytest.raises(SystemExit):
            _parse(monkeypatch, ["--stems", "bass"])

    def test_no_two_stem_lets_explicit_stems_win_over_saved_two_stem(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        prefs.save_two_stem(True)
        prefs.save_model("htdemucs_6s")

        args = _parse(monkeypatch, ["--no-two-stem", "--stems", "piano"])

        assert args.two_stem is False
        assert args.two_stem_given is True
        assert args.stems == ("piano",)
