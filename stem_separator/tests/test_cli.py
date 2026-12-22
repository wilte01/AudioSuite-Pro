"""Tests for the ``audiosuite stems`` command.

The worker is patched, so these tests only pin what the command itself does:
the scan pair the driver appends must reach ``run_stem_separation``.

Changed in 3.2.0: initial version, covering the recursive scan pair.

Changed in 3.7.0: covers the six-stem model, ``--two-stem`` and the output
format, bit-depth and sample-rate options, plus the model-aware stem refusal
(WP-6).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from stem_separator.cli import stems
from stem_separator.core.models import SIX_STEM_NAMES, STEM_NAMES, TWO_STEM_NAMES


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
