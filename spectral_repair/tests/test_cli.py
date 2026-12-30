"""Locks for ``cli.py``: the saved operation as a repeatable folder command.

The plan's batch requirement is "a saved operation can be repeated across a
folder" (F-M2 §3.1), and its dry-run rule is that the preview never writes the
source (§3.2).  Both are asserted through the real click command, so the flags
the guide documents are the flags that run.

Changed in 3.0.0: new locks for the ``spectral`` command (F-M2 order #5).
Changed in 3.6.0: adds a dry-run lock for the ``harmonic`` heal method (WP-2).
Changed in 4.1.0: locks the shared-spec refusal of an out-of-range or off-step
attenuation and FFT size, the saved-preference fallback and the run-only
explicit overrides (W4-2).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from audio_suite_shared.cli_app import cli

SAMPLE_RATE = 44_100


def _folder(tmp_path: Path) -> Path:
    """Write a two-file folder of tones and return it."""
    folder = tmp_path / "library"
    folder.mkdir()
    t = np.arange(SAMPLE_RATE) / SAMPLE_RATE
    pcm = np.clip(
        np.round(
            (
                0.3 * np.sin(2 * np.pi * 1000.0 * t)
                + 0.2 * np.sin(2 * np.pi * 5000.0 * t)
            )
            * 32767.0
        ),
        -32768,
        32767,
    ).astype(np.int16)
    for name in ("one.wav", "two.wav"):
        AudioSegment(
            data=pcm.tobytes(),
            sample_width=2,
            frame_rate=SAMPLE_RATE,
            channels=1,
        ).export(str(folder / name), format="wav")
    return folder


def _digests(folder: Path) -> dict[str, str]:
    """Return each file's SHA-256 digest."""
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.glob("*.wav"))
    }


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A two-file library."""
    return _folder(tmp_path)


@pytest.fixture(autouse=True)
def isolated_cli_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Keep every CLI preference read away from the developer's config."""
    from audio_suite_shared import suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestPayload:
    def test_a_dry_run_publishes_the_saved_operation(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli,
            [
                "spectral",
                str(folder),
                "--op",
                "attenuate",
                "--band",
                "900-1100",
                "--db",
                "-18",
                "--dry",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["command"] == "spectral"
        assert payload["dry_run"] is True
        assert payload["total"] == 2
        assert payload["processed"] == 2
        assert payload["repaired"] == 2
        assert payload["operation"] == "attenuate"
        assert payload["band_hz"] == [900.0, 1100.0]
        assert payload["attenuation_db"] == -18.0

    def test_a_harmonic_heal_dry_run_publishes_the_method(self, folder: Path) -> None:
        before = _digests(folder)

        result = CliRunner().invoke(
            cli,
            [
                "spectral",
                str(folder),
                "--op",
                "heal",
                "--method",
                "harmonic",
                "--band",
                "900-1100",
                "--start",
                "0.2",
                "--end",
                "0.4",
                "--dry",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["operation"] == "heal"
        assert payload["method"] == "harmonic"
        assert payload["dry_run"] is True
        assert _digests(folder) == before

    def test_the_dry_run_writes_nothing(self, folder: Path) -> None:
        before = _digests(folder)

        CliRunner().invoke(
            cli, ["spectral", str(folder), "--band", "900-1100", "--dry", "--json"]
        )

        assert _digests(folder) == before

    def test_a_live_run_replaces_the_audio(self, folder: Path) -> None:
        before = _digests(folder)

        result = CliRunner().invoke(
            cli,
            ["spectral", str(folder), "--band", "900-1100", "--db", "-18", "--live"],
        )

        assert result.exit_code == 0, result.output
        after = _digests(folder)
        assert all(after[name] != before[name] for name in after)


class TestUsageErrors:
    def test_a_malformed_band_is_a_usage_error(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli, ["spectral", str(folder), "--band", "60-50", "--dry"]
        )

        assert result.exit_code == 2
        assert "band" in result.output.lower()

    def test_a_replacement_without_a_donor_is_a_usage_error(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli, ["spectral", str(folder), "--op", "replace", "--dry"]
        )

        assert result.exit_code == 2
        assert "donor" in result.output.lower()

    def test_an_out_of_range_attenuation_is_a_usage_error(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli, ["spectral", str(folder), "--db", "-61", "--dry"]
        )

        assert result.exit_code == 2
        assert "Invalid value for '--db'" in result.output
        assert "Attenuation (dB) must be between -60.0 and -1.0" in result.output

    def test_an_off_step_attenuation_is_a_usage_error(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli, ["spectral", str(folder), "--db", "-12.5", "--dry"]
        )

        assert result.exit_code == 2
        assert "steps of 1" in result.output

    def test_an_off_step_fft_size_is_a_usage_error(self, folder: Path) -> None:
        result = CliRunner().invoke(
            cli, ["spectral", str(folder), "--n-fft", "300", "--dry"]
        )

        assert result.exit_code == 2
        assert "Invalid value for '--n-fft'" in result.output
        assert "FFT size (samples) must be in steps of 256" in result.output

    def test_an_empty_folder_is_a_document(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()

        result = CliRunner().invoke(cli, ["spectral", str(empty), "--dry", "--json"])

        assert result.exit_code == 1
        payload = json.loads(result.stdout)
        assert payload["processed"] == 0
        assert payload["error"]


class TestSavedPreferencesAndRunOnlyOverrides:
    """W4-2: omitted options use the shared store; explicit flags win once."""

    @staticmethod
    def _save_all() -> None:
        from spectral_repair.utils import config as prefs

        prefs.save_operation("heal")
        prefs.save_band("400-480")
        prefs.save_start("0.2")
        prefs.save_end("0.8")
        prefs.save_attenuation(-18)
        prefs.save_method("harmonic")
        prefs.save_n_fft(4096)

    @staticmethod
    def _show(folder: Path) -> dict[str, object]:
        result = CliRunner().invoke(cli, ["spectral", str(folder), "--dry", "--json"])
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        return payload

    def test_omitted_options_use_the_saved_preferences(self, folder: Path) -> None:
        self._save_all()

        payload = self._show(folder)

        assert payload["operation"] == "heal"
        assert payload["band_hz"] == [400.0, 480.0]
        assert payload["attenuation_db"] == -18.0
        assert payload["method"] == "harmonic"

    def test_omitted_options_forward_the_saved_selection_and_fft(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from spectral_repair import cli as spectral_cli

        self._save_all()
        captured: dict[str, object] = {}

        class _Result:
            processed = 2
            skipped = 0
            errors = 0
            fatal = False
            extra: dict[str, object] = {}
            duration_secs = 0.1

            def to_payload(self, *args: object, **kwargs: object) -> dict[str, object]:
                return {"command": "spectral"}

        def _fake_run(name: str, fn: object, **kwargs: object) -> _Result:
            settings = kwargs["settings"]
            for attr in ("start_s", "end_s", "n_fft"):
                captured[attr] = getattr(settings, attr)
            return _Result()

        monkeypatch.setattr(spectral_cli, "_run_tool", _fake_run)
        result = CliRunner().invoke(cli, ["spectral", str(folder), "--dry", "--json"])

        assert result.exit_code == 0, result.output
        assert captured == {"start_s": 0.2, "end_s": 0.8, "n_fft": 4096}

    def test_explicit_flags_override_for_the_run_without_saving(
        self, folder: Path
    ) -> None:
        from audio_suite_shared import suite_config

        self._save_all()
        suite_config._invalidate_cache()
        before = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))

        result = CliRunner().invoke(
            cli,
            [
                "spectral",
                str(folder),
                "--op",
                "attenuate",
                "--band",
                "900-1100",
                "--db",
                "-6",
                "--start",
                "0.1",
                "--end",
                "0.3",
                "--method",
                "interpolate",
                "--n-fft",
                "1024",
                "--dry",
                "--json",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["operation"] == "attenuate"
        assert payload["band_hz"] == [900.0, 1100.0]
        assert payload["attenuation_db"] == -6.0
        assert payload["method"] == "interpolate"
        suite_config._invalidate_cache()
        after = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
        assert after == before

    def test_a_partial_flag_keeps_the_other_saved_values(self, folder: Path) -> None:
        self._save_all()

        result = CliRunner().invoke(
            cli,
            ["spectral", str(folder), "--db", "-6", "--dry", "--json"],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["operation"] == "heal"
        assert payload["band_hz"] == [400.0, 480.0]
        assert payload["attenuation_db"] == -6.0
        assert payload["method"] == "harmonic"
