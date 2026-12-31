"""Tests for the ``audiosuite stems`` command.

The worker is patched, so these tests only pin what the command itself does:
the scan pair the driver appends must reach ``run_stem_separation``.

Changed in 3.2.0: initial version, covering the recursive scan pair.

Changed in 3.7.0: covers the six-stem model, ``--two-stem`` and the output
format, bit-depth and sample-rate options, plus the model-aware stem refusal
(WP-6).
Changed in 4.1.0: covers the saved-preference fallback, explicit run-only
overrides and the clear error when no output folder is saved (W4-5).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from audio_suite_shared import suite_config
from stem_separator.cli import stems
from stem_separator.core.models import SIX_STEM_NAMES, STEM_NAMES, TWO_STEM_NAMES
from stem_separator.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make every command invocation read and write a scratch config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _seed_saved(tmp_path: Path) -> None:
    """Save one distinctive value for every shared setting."""
    prefs.save_recursive(True)
    prefs.save_output_dir(str(tmp_path / "saved_out"))
    prefs.save_format("flac")
    prefs.save_bit_depth("24")
    prefs.save_sample_rate("source")
    prefs.save_model("htdemucs_6s")
    prefs.save_device("cpu")
    prefs.save_two_stem(False)
    prefs.save_vocals(True)
    prefs.save_drums(False)
    prefs.save_bass(True)
    prefs.save_other(False)
    prefs.save_guitar(True)
    prefs.save_piano(False)
    prefs.save_mix(True)


class TestRecursiveScanOption:
    """--recursive is offered, and the choice reaches the run."""

    @classmethod
    def _delivered(cls, output: Path, *extra: str) -> dict:
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [str(output.parent), "--output-dir", str(output), "--dry", *extra],
            )
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs

    def test_the_positive_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path / "out", "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, tmp_path: Path) -> None:
        assert self._delivered(tmp_path / "out", "--no-recursive")["recursive"] is False

    def test_the_scope_follows_the_shared_default(self, tmp_path: Path) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        delivered = self._delivered(tmp_path / "out")

        assert delivered["recursive"] is DEFAULT_RECURSIVE_SCAN


class TestOutputOptions:
    """The model, stems and output choices become the run's parameters."""

    @staticmethod
    def _params(tmp_path: Path, *extra: str) -> object:
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [
                    str(tmp_path),
                    "--output-dir",
                    str(tmp_path / "out"),
                    "--dry",
                    *extra,
                ],
            )
        assert result.exit_code == 0, result.output
        return fake_run.call_args.kwargs["params"]

    def test_defaults_keep_wav_16_bit_model_rate_and_all_four(
        self, tmp_path: Path
    ) -> None:
        params = self._params(tmp_path)

        assert params.model == "htdemucs"
        assert params.stems == ()
        assert params.resolved_stems() == STEM_NAMES
        assert params.output_format == "wav"
        assert params.bit_depth == "16"
        assert params.sample_rate == "model"
        assert params.two_stem is False

    def test_six_stem_model_without_stems_exports_all_six(self, tmp_path: Path) -> None:
        params = self._params(tmp_path, "--model", "htdemucs_6s")

        assert params.resolved_stems() == SIX_STEM_NAMES

    def test_six_stem_subset_reaches_the_params(self, tmp_path: Path) -> None:
        params = self._params(
            tmp_path, "--model", "htdemucs_6s", "--stems", "piano,guitar"
        )

        assert params.resolved_stems() == ("guitar", "piano")

    def test_two_stem_and_output_options_reach_the_params(self, tmp_path: Path) -> None:
        params = self._params(
            tmp_path,
            "--two-stem",
            "--format",
            "flac",
            "--bit-depth",
            "24",
            "--sample-rate",
            "source",
        )

        assert params.two_stem is True
        assert params.resolved_stems() == TWO_STEM_NAMES
        assert params.output_format == "flac"
        assert params.bit_depth == "24"
        assert params.sample_rate == "source"

    def test_piano_is_refused_for_a_four_stem_model(self, tmp_path: Path) -> None:
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [
                    str(tmp_path),
                    "--output-dir",
                    str(tmp_path / "out"),
                    "--dry",
                    "--stems",
                    "piano",
                ],
            )

        assert result.exit_code != 0
        assert "piano" in result.output
        fake_run.assert_not_called()


@pytest.mark.parametrize("flag", ["--recursive", "--no-recursive"])
def test_the_pair_is_accepted_by_the_command(tmp_path: Path, flag: str) -> None:
    with patch("stem_separator.core.file_processor.run_stem_separation"):
        result = CliRunner().invoke(
            stems, [str(tmp_path), "--output-dir", str(tmp_path / "out"), "--dry", flag]
        )

    assert result.exit_code == 0, result.output


class TestSavedPreferences:
    """W4-5: omitted options use the shared store; given ones stay run-only."""

    def test_omitted_options_use_the_saved_preferences(self, tmp_path: Path) -> None:
        _seed_saved(tmp_path)
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(stems, [str(tmp_path), "--dry"])

        assert result.exit_code == 0, result.output
        kwargs = fake_run.call_args.kwargs
        params = kwargs["params"]
        assert params.output_dir == str(tmp_path / "saved_out")
        assert params.model == "htdemucs_6s"
        assert params.resolved_stems() == ("vocals", "bass", "guitar")
        assert params.write_mix is True
        assert params.device == "cpu"
        assert params.output_format == "flac"
        assert params.bit_depth == "24"
        assert params.sample_rate == "source"
        assert params.two_stem is False
        assert kwargs["recursive"] is True

    def test_saved_two_stem_mode_selects_both_two_stem_tracks(
        self, tmp_path: Path
    ) -> None:
        _seed_saved(tmp_path)
        prefs.save_output_dir(str(tmp_path / "saved_out"))
        prefs.save_two_stem(True)
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(stems, [str(tmp_path), "--dry"])

        assert result.exit_code == 0, result.output
        params = fake_run.call_args.kwargs["params"]
        assert params.two_stem is True
        assert params.resolved_stems() == TWO_STEM_NAMES

    def test_explicit_options_override_only_for_the_run(
        self, tmp_path: Path, isolated_preferences: Path
    ) -> None:
        _seed_saved(tmp_path)
        before = isolated_preferences.read_text(encoding="utf-8")
        explicit_out = tmp_path / "run_out"
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [
                    str(tmp_path),
                    "--output-dir",
                    str(explicit_out),
                    "--model",
                    "htdemucs_ft",
                    "--stems",
                    "vocals,bass",
                    "--no-two-stem",
                    "--format",
                    "wav",
                    "--bit-depth",
                    "16",
                    "--sample-rate",
                    "model",
                    "--no-mix",
                    "--device",
                    "auto",
                    "--no-recursive",
                    "--dry",
                ],
            )

        assert result.exit_code == 0, result.output
        kwargs = fake_run.call_args.kwargs
        params = kwargs["params"]
        assert params.output_dir == str(explicit_out)
        assert params.model == "htdemucs_ft"
        assert params.resolved_stems() == ("vocals", "bass")
        assert params.two_stem is False
        assert params.output_format == "wav"
        assert params.bit_depth == "16"
        assert params.sample_rate == "model"
        assert params.write_mix is False
        assert params.device == "auto"
        assert kwargs["recursive"] is False
        assert isolated_preferences.read_text(encoding="utf-8") == before
        assert prefs.load_output_dir() == str(tmp_path / "saved_out")
        assert prefs.load_model() == "htdemucs_6s"
        assert prefs.load_mix() is True

    def test_an_explicit_stem_list_uses_the_saved_model(self, tmp_path: Path) -> None:
        _seed_saved(tmp_path)
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems, [str(tmp_path), "--stems", "piano", "--dry"]
            )

        assert result.exit_code == 0, result.output
        params = fake_run.call_args.kwargs["params"]
        assert params.model == "htdemucs_6s"
        assert params.resolved_stems() == ("piano",)

    def test_explicit_stems_override_saved_two_stem_with_no_two_stem(
        self, tmp_path: Path
    ) -> None:
        _seed_saved(tmp_path)
        prefs.save_two_stem(True)
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(
                stems,
                [str(tmp_path), "--stems", "piano", "--no-two-stem", "--dry"],
            )

        assert result.exit_code == 0, result.output
        params = fake_run.call_args.kwargs["params"]
        assert params.two_stem is False
        assert params.resolved_stems() == ("piano",)

    def test_a_saved_stem_selection_with_no_model_stem_fails(
        self, tmp_path: Path
    ) -> None:
        _seed_saved(tmp_path)
        prefs.save_model("htdemucs")
        for stem in SIX_STEM_NAMES:
            getattr(prefs, f"save_{stem}")(stem in {"guitar", "piano"})
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(stems, [str(tmp_path), "--dry"])

        assert result.exit_code != 0
        assert "saved stem" in result.output
        fake_run.assert_not_called()

    def test_a_blank_output_folder_fails_clearly(self, tmp_path: Path) -> None:
        with patch(
            "stem_separator.core.file_processor.run_stem_separation"
        ) as fake_run:
            result = CliRunner().invoke(stems, [str(tmp_path), "--dry"])

        assert result.exit_code != 0
        assert "output" in result.output.lower()
        fake_run.assert_not_called()

    def test_the_command_never_writes_the_saved_store(
        self, tmp_path: Path, isolated_preferences: Path
    ) -> None:
        with patch("stem_separator.core.file_processor.run_stem_separation"):
            result = CliRunner().invoke(
                stems,
                [
                    str(tmp_path),
                    "--output-dir",
                    str(tmp_path / "out"),
                    "--mix",
                    "--dry",
                ],
            )

        assert result.exit_code == 0, result.output
        assert not isolated_preferences.exists()
