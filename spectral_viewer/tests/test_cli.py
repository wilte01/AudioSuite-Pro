"""Tests for ``audiosuite spectrogram``.

The command's contract has three parts worth pinning: a dry run writes nothing
(so a Master Driver Dry Run cannot litter a music folder), a live run writes one
readable PNG per audio file, and one undecodable file is reported without
abandoning the rest of the folder.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1).

Changed in 4.1.0: W4-7 reads saved window/card values for omitted options,
lets explicit flags override them without saving, and refuses off-step slider
values.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.cli_app import cli
from spectral_viewer.tests.audio_fixtures import write_tone_wav
from spectral_viewer.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Keep CLI saved-preference reads and writes off the real config file."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config_file = config_dir / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture()
def music_dir(tmp_path: Path) -> Path:
    """A folder with two short tones and one non-audio file."""
    write_tone_wav(tmp_path / "first.wav", seconds=0.4)
    write_tone_wav(tmp_path / "second.wav", frequency=880.0, seconds=0.4)
    (tmp_path / "notes.txt").write_text("not audio", encoding="utf-8")
    return tmp_path


def _invoke(runner: CliRunner, *args: str):
    return runner.invoke(cli, ["spectrogram", *args])


class TestDryRun:
    def test_dry_writes_nothing_and_lists_paths(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir), "--dry")

        assert result.exit_code == 0, result.output
        assert "[DRY] would write" in result.output
        assert str(music_dir / "first_spectrogram.png") in result.output
        assert str(music_dir / "second_spectrogram.png") in result.output
        assert list(music_dir.glob("*.png")) == []

    def test_dry_json_reports_planned_images(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir), "--dry", "--json")

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["tool"] == "spectral_viewer"
        assert payload["processed"] == 2
        assert payload["written"] == 0
        assert payload["dry_run"] is True
        assert [image["status"] for image in payload["images"]] == [
            "planned",
            "planned",
        ]


class TestLiveRun:
    def test_writes_one_png_per_file(self, runner: CliRunner, music_dir: Path) -> None:
        result = _invoke(runner, str(music_dir))

        assert result.exit_code == 0, result.output
        assert "[OK]" in result.output
        images = sorted(music_dir.glob("*_spectrogram.png"))
        assert [image.name for image in images] == [
            "first_spectrogram.png",
            "second_spectrogram.png",
        ]
        for image in images:
            assert image.stat().st_size > 5000, image
            assert image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    def test_output_dir_receives_the_images(
        self, runner: CliRunner, music_dir: Path, tmp_path: Path
    ) -> None:
        target = tmp_path / "images"

        result = _invoke(runner, str(music_dir), "--output-dir", str(target))

        assert result.exit_code == 0, result.output
        assert len(list(target.glob("*_spectrogram.png"))) == 2
        assert list(music_dir.glob("*.png")) == []

    def test_single_file_path(self, runner: CliRunner, music_dir: Path) -> None:
        source = music_dir / "first.wav"

        result = _invoke(runner, str(source))

        assert result.exit_code == 0, result.output
        assert (music_dir / "first_spectrogram.png").exists()
        assert not (music_dir / "second_spectrogram.png").exists()

    def test_window_and_range_options_reach_the_image(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(
            runner,
            str(music_dir / "first.wav"),
            "--start",
            "0.1",
            "--end",
            "0.3",
            "--n-fft",
            "1024",
            "--max-freq",
            "4000",
            "--db-range",
            "60",
            "--cmap",
            "gray",
        )

        assert result.exit_code == 0, result.output
        assert (music_dir / "first_spectrogram.png").exists()

    def test_json_summary_counts_written_images(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir), "--json")

        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["written"] == 2
        assert payload["errors"] == 0
        assert payload["duration_secs"] >= 0.0


class TestSavedPreferences:
    """Changed in 4.1.0: omitted options use the saved values (W4-7)."""

    def test_omitted_options_use_the_saved_window_values(
        self,
        runner: CliRunner,
        music_dir: Path,
        tmp_path: Path,
        isolated_preferences: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from spectral_viewer import cli as cli_module

        target = tmp_path / "saved-images"
        prefs.save_output_dir(str(target))
        prefs.save_start_s("0.1")
        prefs.save_end_s("0.3")
        prefs.save_max_freq("4000")
        prefs.save_db_range("60")
        prefs.save_n_fft("1024")
        prefs.save_cmap("gray")
        spy = MagicMock(wraps=cli_module.render_folder)
        monkeypatch.setattr(cli_module, "render_folder", spy)

        result = _invoke(runner, str(music_dir / "first.wav"))

        assert result.exit_code == 0, result.output
        assert (target / "first_spectrogram.png").exists()
        assert list(music_dir.glob("*.png")) == []
        args, kwargs = spy.call_args
        assert args[0] == str(music_dir / "first.wav")
        assert args[1] == str(target)
        assert kwargs["dry_run"] is False
        assert kwargs["start"] == pytest.approx(0.1)
        assert kwargs["end"] == pytest.approx(0.3)
        assert kwargs["n_fft"] == 1024
        assert kwargs["max_freq"] == pytest.approx(4000.0)
        assert kwargs["dynamic_range_db"] == pytest.approx(60.0)
        assert kwargs["cmap"] == "gray"

    def test_an_explicit_flag_overrides_a_saved_value_without_saving(
        self,
        runner: CliRunner,
        music_dir: Path,
        tmp_path: Path,
        isolated_preferences: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from spectral_viewer import cli as cli_module

        saved = tmp_path / "saved-images"
        prefs.save_output_dir(str(saved))
        prefs.save_cmap("magma")
        prefs.save_db_range("80")
        prefs.save_start_s("0.1")
        prefs.save_end_s("0.9")
        prefs.save_max_freq("5000")
        prefs.save_n_fft("1024")
        before = isolated_preferences.read_text(encoding="utf-8")
        target = tmp_path / "run-images"
        spy = MagicMock(wraps=cli_module.render_folder)
        monkeypatch.setattr(cli_module, "render_folder", spy)

        result = _invoke(
            runner,
            str(music_dir / "first.wav"),
            "--output-dir",
            str(target),
            "--cmap",
            "viridis",
            "--db-range",
            "60",
        )

        assert result.exit_code == 0, result.output
        assert (target / "first_spectrogram.png").exists()
        assert list(saved.glob("*.png")) == []
        assert isolated_preferences.read_text(encoding="utf-8") == before
        assert prefs.load_cmap() == "magma"
        assert prefs.load_db_range() == "80"
        _, kwargs = spy.call_args
        assert kwargs["dry_run"] is False
        assert kwargs["start"] == pytest.approx(0.1)
        assert kwargs["end"] == pytest.approx(0.9)
        assert kwargs["n_fft"] == 1024
        assert kwargs["max_freq"] == pytest.approx(5000.0)
        assert kwargs["dynamic_range_db"] == pytest.approx(60.0)
        assert kwargs["cmap"] == "viridis"
        assert spy.call_args.args[1] == str(target)

    def test_an_off_step_colour_range_is_refused(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir / "first.wav"), "--db-range", "62")

        assert result.exit_code != 0
        assert "Colour range (dB) must be in steps of 5." in result.output
        assert list(music_dir.glob("*.png")) == []

    def test_an_off_step_fft_size_is_refused(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir / "first.wav"), "--n-fft", "1000")

        assert result.exit_code != 0
        assert "FFT size (samples) must be in steps of 256." in result.output
        assert list(music_dir.glob("*.png")) == []

    def test_a_negative_start_is_refused(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir / "first.wav"), "--start", "-1")

        assert result.exit_code != 0
        assert "Start must be 0 or greater." in result.output
        assert "--start" in result.output

    def test_a_negative_end_is_refused_with_the_shared_message(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        result = _invoke(runner, str(music_dir / "first.wav"), "--end", "-1")

        assert result.exit_code != 0
        assert "End must be 0 or greater." in result.output
        assert "--end" in result.output

    @pytest.mark.parametrize(
        ("args", "message", "hint"),
        [
            (("--end", "601"), "End must be 600 seconds or less.", "--end"),
            (("--start", "2", "--end", "1"), "End must be later than start.", "--end"),
            (
                ("--max-freq", "-1"),
                "Max frequency must be 0 or greater.",
                "--max-freq",
            ),
        ],
    )
    def test_window_errors_name_the_option_to_fix(
        self,
        runner: CliRunner,
        music_dir: Path,
        args: tuple[str, ...],
        message: str,
        hint: str,
    ) -> None:
        result = _invoke(runner, str(music_dir / "first.wav"), *args)

        assert result.exit_code != 0
        assert message in result.output
        assert hint in result.output

    def test_a_saved_invalid_window_names_the_end_option(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        prefs.save_end_s("-1")

        result = _invoke(runner, str(music_dir / "first.wav"))

        assert result.exit_code != 0
        assert "End must be 0 or greater." in result.output
        assert "--end" in result.output


class TestFailures:
    def test_empty_directory_is_a_clear_error(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()

        result = _invoke(runner, str(empty))

        assert result.exit_code == 1
        assert "No supported audio files" in result.output

    def test_one_undecodable_file_does_not_stop_the_batch(
        self, runner: CliRunner, music_dir: Path
    ) -> None:
        # A .mp3 with bytes that are not an MP3: the decoder rejects it, the
        # rest of the folder must still render.
        (music_dir / "broken.mp3").write_bytes(b"not an mp3 at all")

        result = _invoke(runner, str(music_dir), "--json")

        assert result.exit_code == 1, result.output
        payload = json.loads(result.stdout)
        assert payload["errors"] == 1
        assert payload["written"] == 2
        assert "broken.mp3" in payload["error_messages"][0]["source"]
        assert (music_dir / "first_spectrogram.png").exists()

    def test_missing_path_is_rejected_by_click(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        result = _invoke(runner, str(tmp_path / "nope"))

        assert result.exit_code != 0
        assert "does not exist" in result.output.lower()
