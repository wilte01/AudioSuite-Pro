"""Tests for ``audiosuite join``.

Changed in 2.5.0: new module (F-E5).
Changed in 4.1.0: locks saved preferences, run-only flags and slider checks (W4-4).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from audio_suite_shared import suite_config
from audio_suite_shared.cli_app import cli

SAMPLE_RATE = 44_100


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _tone(duration_ms: int, frequency: int) -> AudioSegment:
    times = np.arange(int(SAMPLE_RATE * duration_ms / 1000)) / SAMPLE_RATE
    samples = (0.3 * np.sin(2 * np.pi * frequency * times) * 32767).astype(np.int16)
    return AudioSegment(
        data=samples.tobytes(), sample_width=2, frame_rate=SAMPLE_RATE, channels=1
    )


@pytest.fixture()
def library(tmp_path: Path) -> Path:
    for name, frequency in (("a.wav", 440), ("b.wav", 880)):
        _tone(400, frequency).export(str(tmp_path / name), format="wav")
    return tmp_path


class TestUsage:
    def test_a_gap_and_a_crossfade_together_is_a_usage_error(
        self, library: Path
    ) -> None:
        result = CliRunner().invoke(
            cli, ["join", str(library), "--gap-ms", "500", "--crossfade-ms", "500"]
        )

        assert result.exit_code == 2
        assert "not both" in result.output

    def test_a_folder_with_one_file_cannot_start(self, tmp_path: Path) -> None:
        _tone(400, 440).export(str(tmp_path / "only.wav"), format="wav")

        result = CliRunner().invoke(cli, ["join", str(tmp_path)])

        assert result.exit_code == 1
        assert "at least two" in result.output


@pytest.mark.integration
class TestRun:
    def test_a_dry_run_reports_the_plan_and_writes_nothing(self, library: Path) -> None:
        result = CliRunner().invoke(
            cli, ["join", str(library), "--dry", "--gap-ms", "200"]
        )

        assert result.exit_code == 0, result.output
        assert "Segments: 2" in result.output
        assert "Length: 00:01.000" in result.output
        assert not (library / "a_joined.wav").exists()
        report = library / "audio_joiner_dry_run_log.txt"
        assert report.is_file()
        assert report.read_text(encoding="utf-8").startswith("AUDIO JOINER REPORT")

    def test_a_live_run_writes_the_joined_file(self, library: Path) -> None:
        result = CliRunner().invoke(cli, ["join", str(library), "--live", "--json"])

        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout)["reencoded"] is False
        joined = library / "a_joined.wav"
        assert joined.is_file()
        assert len(AudioSegment.from_file(str(joined))) == pytest.approx(800, abs=3)
        assert (library / "audio_joiner_sync_log.txt").is_file()

    def test_the_json_payload_matches_the_declared_schema(self, library: Path) -> None:
        result = CliRunner().invoke(
            cli, ["join", str(library), "--live", "--gap-ms", "100", "--json"]
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["command"] == "join"
        assert payload["tool"] == "audio_joiner"
        assert payload["dry_run"] is False
        assert payload["segments"] == 2
        assert payload["duration_ms"] == 900
        # A gap changes the boundary, so the streams cannot be copied as they
        # are; the payload says the writer re-encoded.
        assert payload["reencoded"] is True
        assert payload["output"].endswith("a_joined.wav")

    def test_an_order_names_the_segments_in_join_order(self, library: Path) -> None:
        result = CliRunner().invoke(
            cli, ["join", str(library), "--live", "--order", "b.wav,a.wav", "--json"]
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["segments"] == 2
        assert payload["output"].endswith("b_joined.wav")


class TestSavedPreferences:
    """W4-4: an omitted flag uses the saved setting; a given flag wins one run."""

    def test_omitted_flags_use_the_saved_preferences(self, library: Path) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_order("b.wav")
        prefs.save_output(str(library / "picked.wav"))
        prefs.save_gap_ms("100")
        prefs.save_crossfade_ms("0")
        prefs.save_copy(True)

        result = CliRunner().invoke(cli, ["join", str(library), "--dry", "--json"])

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["duration_ms"] == 900
        assert payload["output"].endswith("picked.wav")

    def test_a_saved_order_is_resolved_against_the_folder(self, library: Path) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_order("b.wav")

        result = CliRunner().invoke(cli, ["join", str(library), "--live", "--json"])

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["output"].endswith("b_joined.wav")
        assert prefs.load_order() == "b.wav"

    def test_a_saved_no_copy_is_used_when_the_flag_is_omitted(
        self, library: Path
    ) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_copy(False)

        result = CliRunner().invoke(cli, ["join", str(library), "--dry", "--json"])

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["reencoded"] is True
        assert prefs.load_copy() is False

    def test_explicit_flags_override_for_one_run_and_do_not_save(
        self, library: Path
    ) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_order("b.wav,a.wav")
        prefs.save_output(str(library / "saved.wav"))
        prefs.save_gap_ms("300")
        prefs.save_crossfade_ms("0")
        prefs.save_copy(False)

        result = CliRunner().invoke(
            cli,
            [
                "join",
                str(library),
                "--dry",
                "--json",
                "--order",
                "a.wav,b.wav",
                "--output",
                str(library / "run.wav"),
                "--gap-ms",
                "0",
                "--copy",
            ],
        )

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["duration_ms"] == 800
        assert payload["reencoded"] is False
        assert payload["output"].endswith("run.wav")
        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == str(library / "saved.wav")
        assert prefs.load_gap_ms() == "300"
        assert prefs.load_copy() is False

    def test_saved_gap_and_crossfade_together_are_refused(self, library: Path) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_gap_ms("100")
        prefs.save_crossfade_ms("100")

        result = CliRunner().invoke(cli, ["join", str(library), "--dry"])

        assert result.exit_code == 2
        assert "not both" in result.output

    @pytest.mark.parametrize(
        ("flag", "value"),
        [
            ("--gap-ms", "-100"),
            ("--gap-ms", "10500"),
            ("--gap-ms", "150"),
            ("--crossfade-ms", "150"),
        ],
    )
    def test_a_boundary_outside_the_shared_slider_is_a_usage_error(
        self, library: Path, flag: str, value: str
    ) -> None:
        result = CliRunner().invoke(cli, ["join", str(library), "--dry", flag, value])

        assert result.exit_code == 2
        assert "must be" in result.output
