"""Locks for ``cli.py``: the saved operation as a repeatable folder command.

The plan's batch requirement is "a saved operation can be repeated across a
folder" (F-M2 §3.1), and its dry-run rule is that the preview never writes the
source (§3.2).  Both are asserted through the real click command, so the flags
the guide documents are the flags that run.

Changed in 3.0.0: new locks for the ``spectral`` command (F-M2 order #5).
Changed in 3.6.0: adds a dry-run lock for the ``harmonic`` heal method (WP-2).
"""

from __future__ import annotations

import hashlib
import json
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

    def test_an_empty_folder_is_a_document(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()

        result = CliRunner().invoke(cli, ["spectral", str(empty), "--dry", "--json"])

        assert result.exit_code == 1
        payload = json.loads(result.stdout)
        assert payload["processed"] == 0
        assert payload["error"]
