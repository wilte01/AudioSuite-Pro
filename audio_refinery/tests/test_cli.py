"""Tests for audio_refinery/cli.py — the ``audiosuite refine`` command.

Audit M4 (2026-10-06): the click CLI accepted any float for
``--target-lufs`` while the argparse path (``utils/cli_args.py:300``),
``utils/settings.py`` and the GUI validate against
``VALID_TARGET_LUFS_VALUES``.  This module locks the click seam: a
non-preset target fails fast with exit 2 and the shared message, and a
permitted target runs through to the tool's normal empty-directory outcome
with no validation error.

Changed in 1.1.0: added TestEffectFlagsReachConfig for the six
Sprint 1 refine effect flags.

Changed in 2.7.0: TestDryRunReachesTheRun locks ``--dry`` to the run config and
to an unchanged file on disk, after a Master Driver Dry Run rewrote its files
(F-S2 follow-up, plan D-17).

Changed in 2.8.0: TestNeuralEngineFlags locks the two neural flags to the run
config and the missing-model refusal to a non-zero exit with the source
untouched (noise-reduction amalgamation).

Changed in 2.9.0: this file's first change in the window that opened at
c50e533; the per-file note lock names that window 2.9.0, and the 2.9.1 note
below records what changed.
Changed in 2.9.1: the permitted-target cases assert the empty folder's
reported abort, status 1 rather than a clean zero.
Changed in 3.2.0: the scope pair is locked to the shared default and to the
value the run receives (REC-3).

Changed in 3.6.0: locks the explicit broadband engine picker and DPDFNet.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from audio_refinery.cli import refine


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestTargetLufsValidation:
    """``--target-lufs`` must be validated by the click option (audit M4)."""

    def test_rejects_non_preset_target(self, runner: CliRunner, tmp_path: Path) -> None:
        result = runner.invoke(refine, [str(tmp_path), "--target-lufs", "999"])
        assert result.exit_code == 2, result.output
        assert "Target LUFS must be one of" in result.output

    def test_permitted_target_reaches_the_run(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """The preset is permitted, so validation passes and the run reaches
        its empty-directory outcome, which is a reported failure."""
        result = runner.invoke(refine, [str(tmp_path), "--target-lufs", "-16"])
        assert result.exit_code == 1, result.output
        assert "Target LUFS must be one of" not in result.output
        assert "No supported audio files found in the selected directory." in (
            result.output
        )

    def test_default_target_is_permitted(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """Omitting the flag must not trip the validator."""
        result = runner.invoke(refine, [str(tmp_path)])
        assert result.exit_code == 1, result.output
        assert "Target LUFS must be one of" not in result.output


class TestDryRunReachesTheRun:
    """``--dry`` must reach ``StageConfig``, not only the JSON payload.

    A Master Driver Dry Run launches this command, so a config that never
    learns about the flag writes the files the operator asked to preview.
    """

    @staticmethod
    def _config(runner: CliRunner, tmp_path: Path, *extra: str) -> object:
        from audio_refinery.core import file_processor

        with patch.object(file_processor, "run_pipeline") as mock_run:
            result = runner.invoke(refine, [str(tmp_path), *extra])
        assert mock_run.call_count == 1, (
            f"run_pipeline was called {mock_run.call_count} times: {result.output}"
        )
        return mock_run.call_args.kwargs["config"]

    def test_the_dry_flag_reaches_the_run_config(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        config = self._config(runner, tmp_path, "--stages", "dynamics", "--dry")

        assert config.dry_run is True

    def test_a_run_without_the_flag_stays_live(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        config = self._config(runner, tmp_path, "--stages", "dynamics")

        assert config.dry_run is False

    def test_a_dynamics_dry_run_leaves_the_file_byte_identical(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """The reported defect: the log said Dry Run and the file was rewritten."""
        import hashlib

        import numpy as np
        from pydub import AudioSegment

        rate = 44_100
        time_axis = np.linspace(0.0, 2.0, rate * 2, endpoint=False)
        signal = 0.5 * np.sin(2 * np.pi * 220 * time_axis)
        signal[::4000] = 0.99
        pcm = (np.clip(signal, -1.0, 1.0) * 32767).astype("<i2")
        track = tmp_path / "track.wav"
        AudioSegment(pcm.tobytes(), frame_rate=rate, sample_width=2, channels=1).export(
            str(track), format="wav"
        )
        digest = hashlib.sha256(track.read_bytes()).hexdigest()
        mtime = track.stat().st_mtime_ns

        result = runner.invoke(refine, [str(tmp_path), "--stages", "dynamics", "--dry"])

        assert result.exit_code == 0, result.output
        assert hashlib.sha256(track.read_bytes()).hexdigest() == digest
        assert track.stat().st_mtime_ns == mtime


class TestEffectFlagsReachConfig:
    """D13: Sprint 1 effect flags must reach EnhanceParams via the pipeline."""

    @staticmethod
    def _enhance_params(runner: CliRunner, tmp_path: Path, *extra: str) -> object:
        from audio_refinery.core import file_processor

        with patch.object(file_processor, "run_pipeline") as mock_run:
            result = runner.invoke(refine, [str(tmp_path), *extra])
        assert mock_run.call_count == 1, (
            f"run_pipeline was called {mock_run.call_count} times: {result.output}"
        )
        config = mock_run.call_args.kwargs["config"]
        return config.enhance_params

    def test_effect_flags_set_enhance_params(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        params = self._enhance_params(
            runner,
            tmp_path,
            "--reverse",
            "--phaser",
            "--flanger",
            "--chorus",
            "--karaoke",
            "--karaoke-strength",
            "0.25",
        )
        assert params.reverse is True
        assert params.phaser is True
        assert params.flanger is True
        assert params.chorus is True
        assert params.karaoke is True
        assert params.karaoke_strength == pytest.approx(0.25)

    def test_effects_default_off(self, runner: CliRunner, tmp_path: Path) -> None:
        params = self._enhance_params(runner, tmp_path)
        assert params.reverse is False
        assert params.phaser is False
        assert params.flanger is False
        assert params.chorus is False
        assert params.karaoke is False
        assert params.karaoke_strength == pytest.approx(1.0)

    def test_karaoke_strength_out_of_range_rejected(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        result = runner.invoke(refine, [str(tmp_path), "--karaoke-strength", "2.0"])
        assert result.exit_code == 2, result.output


class TestNeuralEngineFlags:
    """The neural engine's click seam (2.8.0).

    ``--broadband-engine``/``--denoise-amount`` must reach the run config, and a
    neural run without its model must refuse once, before any file, with a
    non-zero exit - the opposite of the retired tool's per-file failure loop.
    """

    @staticmethod
    def _source(tmp_path: Path) -> Path:
        import numpy as np
        from pydub import AudioSegment

        rate = 44_100
        time_axis = np.linspace(0.0, 0.2, int(rate * 0.2), endpoint=False)
        pcm = (0.4 * np.sin(2 * np.pi * 220 * time_axis) * 32767).astype("<i2")
        source = tmp_path / "song.wav"
        AudioSegment(
            data=pcm.tobytes(), sample_width=2, frame_rate=rate, channels=1
        ).export(str(source), format="wav", parameters=["-c:a", "pcm_s16le"])
        return source

    def test_the_engine_and_blend_reach_the_run_config(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from audio_refinery.core import file_processor

        self._source(tmp_path)
        monkeypatch.setitem(sys.modules, "pyrnnoise", types.ModuleType("pyrnnoise"))

        with patch.object(file_processor, "run_pipeline") as mock_run:
            result = runner.invoke(
                refine,
                [
                    str(tmp_path),
                    "--stages",
                    "reduce_noise",
                    "--reduce-broadband",
                    "--broadband-engine",
                    "rnnoise",
                    "--denoise-amount",
                    "40",
                ],
            )

        assert mock_run.call_count == 1, result.output
        config = mock_run.call_args.kwargs["config"]
        assert config.reduce_noise is True
        assert config.noise_reduction_params.reduce_broadband is True
        assert config.noise_reduction_params.broadband_engine == "rnnoise"
        assert config.noise_reduction_params.neural_amount == pytest.approx(0.4)

    def test_dpdfnet_and_its_blend_reach_the_run_config(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from audio_refinery.core import file_processor

        self._source(tmp_path)
        monkeypatch.setitem(sys.modules, "dpdfnet", types.ModuleType("dpdfnet"))

        with patch.object(file_processor, "run_pipeline") as mock_run:
            result = runner.invoke(
                refine,
                [
                    str(tmp_path),
                    "--stages",
                    "reduce_noise",
                    "--reduce-broadband",
                    "--broadband-engine",
                    "dpdfnet",
                    "--denoise-amount",
                    "65",
                ],
            )

        assert mock_run.call_count == 1, result.output
        config = mock_run.call_args.kwargs["config"]
        assert config.noise_reduction_params.broadband_engine == "dpdfnet"
        assert config.noise_reduction_params.neural_amount == pytest.approx(0.65)

    def test_a_missing_model_exits_non_zero_and_writes_nothing(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = self._source(tmp_path)
        before = source.read_bytes()
        monkeypatch.setitem(sys.modules, "pyrnnoise", None)

        result = runner.invoke(
            refine,
            [
                str(tmp_path),
                "--stages",
                "reduce_noise",
                "--reduce-broadband",
                "--broadband-engine",
                "rnnoise",
            ],
        )

        assert result.exit_code == 2, result.output
        assert "pyrnnoise" in result.output
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["song.wav"]

    def test_a_missing_dpdfnet_exits_non_zero_and_writes_nothing(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = self._source(tmp_path)
        before = source.read_bytes()
        monkeypatch.setitem(sys.modules, "dpdfnet", None)

        result = runner.invoke(
            refine,
            [
                str(tmp_path),
                "--stages",
                "reduce_noise",
                "--reduce-broadband",
                "--broadband-engine",
                "dpdfnet",
            ],
        )

        assert result.exit_code == 2, result.output
        assert "dpdfnet" in result.output.lower()
        assert source.read_bytes() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["song.wav"]

    def test_the_json_log_names_the_engine_and_its_reduction(
        self,
        runner: CliRunner,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The JSON document names the engine and its measured attenuation."""
        import json

        import numpy as np

        self._source(tmp_path)
        module = types.ModuleType("dpdfnet")
        module.enhance = lambda audio, rate, *, model, attn_limit_db=None: (  # type: ignore[attr-defined]
            np.asarray(audio, dtype=np.float32) * 0.5
        )
        monkeypatch.setitem(sys.modules, "dpdfnet", module)

        result = runner.invoke(
            refine,
            [
                str(tmp_path),
                "--stages",
                "reduce_noise",
                "--reduce-broadband",
                "--broadband-engine",
                "dpdfnet",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        log = "".join(payload["log_entries"])
        assert "broadband=dpdfnet" in log
        assert "Attenuated 6.0 dB" in log


class TestBestAudioFlags:
    """Changed in 2.9.0: the two flags resolve to one list on the run config."""

    @staticmethod
    def _config(runner: CliRunner, tmp_path: Path, *extra: str) -> object:
        from audio_refinery.core import file_processor

        with patch.object(file_processor, "run_pipeline") as mock_run:
            result = runner.invoke(refine, [str(tmp_path), *extra])
        assert mock_run.call_count == 1, (
            f"run_pipeline was called {mock_run.call_count} times: {result.output}"
        )
        return mock_run.call_args.kwargs["config"]

    def test_a_plain_run_selects_nothing(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        config = self._config(runner, tmp_path, "--stages", "trim")

        assert config.auto_stages == ()

    def test_the_bulk_flag_selects_every_stage(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        from audio_refinery.core.models import AUTO_STAGES

        config = self._config(runner, tmp_path, "--stages", "trim", "--best-audio")

        assert config.auto_stages == AUTO_STAGES

    def test_an_explicit_list_wins_over_the_bulk_flag(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        config = self._config(
            runner,
            tmp_path,
            "--stages",
            "trim,eq",
            "--best-audio",
            "--auto-stage",
            "eq",
        )

        assert config.auto_stages == ("eq",)


class TestRecursiveScopeOption:
    """The refine command takes the shared scope pair and forwards it (REC-3)."""

    def test_the_option_reads_the_shared_default(self) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        param = next(
            option
            for option in refine.params
            if getattr(option, "name", None) == "recursive"
        )

        assert param.default is DEFAULT_RECURSIVE_SCAN
        assert param.secondary_opts == ["--no-recursive"], (
            "a single --recursive could never be turned off on a machine whose "
            "default is on"
        )

    def test_both_spellings_reach_the_run(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        param = next(
            option
            for option in refine.params
            if getattr(option, "name", None) == "recursive"
        )

        with patch("audio_refinery.cli._run_tool") as run_tool:
            runner.invoke(
                refine, [str(tmp_path), param.opts[0], "--stages", "normalise"]
            )
        assert run_tool.call_args.kwargs["recursive"] is True

        with patch("audio_refinery.cli._run_tool") as run_tool:
            runner.invoke(
                refine,
                [str(tmp_path), param.secondary_opts[0], "--stages", "normalise"],
            )
        assert run_tool.call_args.kwargs["recursive"] is False
