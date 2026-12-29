"""Tests for replaygain_analyzer/cli.py — the ``audiosuite replaygain`` command.

Audit M4 (2026-10-06): the click CLI accepted any float for
``--target-lufs`` while the argparse path (``utils/cli_args.py:58``),
``app.py:280`` and the GUI validate against ``VALID_TARGET_LUFS_VALUES``.
This module locks the click seam: a non-preset target fails fast with exit 2
and the shared message, and a permitted target runs through to the tool's
normal empty-directory outcome with no validation error.

Changed in 2.9.0: this file's first change in the window that opened at
c50e533; the per-file note lock names that window 2.9.0, and the 2.9.1 note
below records what changed.
Changed in 2.9.1: the permitted-target cases assert the empty folder's
reported abort, status 1 rather than a clean zero.
Changed in 3.2.0: ``TestTextOutput`` locks the text output a user actually
reads - each folder's album gain and peak, then one line per file, in filename
order, with its name, loudness, track gain, track peak and status. A run used
to print ``[n/total]`` and ``Folder done: <path>`` and nothing else.
Changed in 3.2.0: covers the shared ``--recursive`` / ``--no-recursive`` pair.
Changed in 3.8.0: covers ``--tag-mode`` defaults, forwarding and the named
R128 refusal on a non-Opus file (plan WP-11).
Changed in 4.1.0: locks the Click defaults and choices to core.parameters
(W3-2).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from replaygain_analyzer.cli import replaygain
from replaygain_analyzer.core import parameters


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def _write_track(folder: Path, name: str) -> None:
    """Write a short silent MP3, so a live run has a taggable file."""
    AudioSegment.silent(duration=250).export(str(folder / name), format="mp3")


class TestTargetLufsValidation:
    """``--target-lufs`` must be validated by the click option (audit M4)."""

    def test_rejects_non_preset_target(self, runner: CliRunner, tmp_path: Path) -> None:
        result = runner.invoke(replaygain, [str(tmp_path), "--target-lufs", "999"])
        assert result.exit_code == 2, result.output
        assert "Target LUFS must be one of" in result.output

    def test_permitted_target_reaches_the_run(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """The preset is permitted, so validation passes and the run reaches
        its empty-directory outcome, which is a reported failure."""
        result = runner.invoke(replaygain, [str(tmp_path), "--target-lufs", "-14"])
        assert result.exit_code == 1, result.output
        assert "Target LUFS must be one of" not in result.output
        assert "No audio files found in the selected directory." in result.output

    def test_default_target_is_permitted(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """Omitting the flag must not trip the validator."""
        result = runner.invoke(replaygain, [str(tmp_path)])
        assert result.exit_code == 1, result.output
        assert "Target LUFS must be one of" not in result.output


class TestTargetLufsDefault:
    """D4 (iteration 9): the click default must match the GUI
    (``app.py:54``, ``-16.0``) and argparse (``utils/cli_args.py:40``)
    defaults, so no entry point silently rewrites another's target."""

    def test_click_target_lufs_default_is_minus_16(self) -> None:
        param = next(p for p in replaygain.params if "--target-lufs" in p.opts)
        assert param.default == -16.0

    def test_click_defaults_and_choices_come_from_the_shared_specs(self) -> None:
        defaults = {param.name: param.default for param in replaygain.params}
        assert defaults["target_lufs"] == float(parameters.TARGET_LUFS.default)
        assert defaults["recursive"] is parameters.RECURSIVE.default
        assert defaults["apply_gain"] is parameters.APPLY_GAIN.default
        assert defaults["tag_mode"] == parameters.TAG_MODE.default
        tag_param = next(
            param for param in replaygain.params if param.name == "tag_mode"
        )
        assert tuple(tag_param.type.choices) == parameters.TAG_MODE.stored_values()


class TestTextOutput:
    """``--text`` must name each track and print its ReplayGain values.

    A text run printed only the ``[n/total]`` tick and ``Folder done: <path>``,
    so a finished album referenced no track name and no gain or peak.  The
    folder block is now the file's only line - one line per file, carrying
    every value it received - and these assertions are on the text a user
    reads, not on the callback payload.
    """

    @staticmethod
    def _invoke(runner: CliRunner, folder: Path):
        """Run the command in text mode with measurement stubbed.

        Only the measurement is stubbed: the tag write, the folder block and
        the command's own output are the real ones, so these assertions cover
        the artefact the user sees.  ``-18.0 LUFS`` at a ``-16`` target is
        ``+2.00 dB`` for both the track and the single-file album, and
        ``-0.5 dBFS`` is the linear peak ``0.944061``.
        """
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 10.0),
            ),
            patch(
                "replaygain_analyzer.core.file_processor.measure_album_loudness",
                return_value=-18.0,
            ),
        ):
            return runner.invoke(
                replaygain,
                [
                    str(folder),
                    "--live",
                    "--target-lufs",
                    "-16.0",
                    "--no-apply-gain",
                    "--text",
                ],
            )

    def test_prints_one_line_per_file_with_every_value(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _write_track(tmp_path, "01 - First Track.mp3")
        result = self._invoke(runner, tmp_path)
        assert result.exit_code == 0, result.stderr
        assert f"Folder: {tmp_path}".replace("\\", "/") in result.stderr.replace(
            "\\", "/"
        )
        assert "Album gain: +2.00 dB | Album peak: 0.944061" in result.stderr
        assert (
            "[TAGGED] 01 - First Track.mp3 | LUFS -18.00"
            " | Track gain: +2.00 dB | Track peak: 0.944061"
        ) in result.stderr
        assert "Folder done" not in result.stderr
        # One line per file: the name is not repeated by a measure line.
        assert result.stderr.count("01 - First Track.mp3") == 1

    def test_a_measurement_failure_keeps_the_file_name(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """A file that cannot be measured is named as it fails.

        It never reaches a folder block, so this line is the only place its
        name can appear; the processor composed it and the CLI used to drop it.
        """
        _write_track(tmp_path, "01 - First Track.mp3")
        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            return_value=(None, 0.0, None),
        ):
            result = runner.invoke(
                replaygain,
                [str(tmp_path), "--live", "--target-lufs", "-16.0", "--text"],
            )
        assert result.exit_code == 1, result.stderr
        assert "[ERROR] 01 - First Track.mp3" in result.stderr
        assert "Album gain" not in result.stderr

    @staticmethod
    def _folder_payload(tag_results: list[Any]) -> Any:
        """Return a run_analysis stand-in that publishes one folder."""

        def _fake_run(**kwargs: Any) -> None:
            kwargs["on_folder_complete"](
                folder_path="album",
                files_data=[],
                album_gain_str="+2.00 dB",
                album_peak_str="0.944061",
                tag_results=tag_results,
                log_header="",
            )
            kwargs["on_complete"](
                total=0,
                processed=0,
                skipped=0,
                errors=0,
                duration_secs=0.0,
                log_entries=[],
            )

        return _fake_run

    def test_an_empty_folder_payload_prints_no_file_lines(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """A folder with no results still reports its album, naming no file."""
        with patch(
            "replaygain_analyzer.core.file_processor.run_analysis",
            self._folder_payload([]),
        ):
            result = runner.invoke(replaygain, [str(tmp_path), "--text"])
        assert result.exit_code == 0, result.stderr
        assert "Album gain: +2.00 dB | Album peak: 0.944061" in result.stderr
        assert "Track gain" not in result.stderr

    def test_prints_the_files_in_filename_order(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        """The block is sorted by name, not by measurement-completion order.

        The measure workers finish in whatever order they finish, so the
        processor hands this block its files out of order: it is deliberately
        reversed here, and the printed lines must still run 01, 02, 10.
        """
        payload = [
            ({"name": name, "lufs": -18.0}, "TAGGED", "+2.00 dB", "0.5")
            for name in (
                "10 - Tenth.mp3",
                "02 - Second.mp3",
                "01 - First.mp3",
            )
        ]
        with patch(
            "replaygain_analyzer.core.file_processor.run_analysis",
            self._folder_payload(payload),
        ):
            result = runner.invoke(replaygain, [str(tmp_path), "--text"])
        assert result.exit_code == 0, result.stderr
        first = result.stderr.index("01 - First.mp3")
        second = result.stderr.index("02 - Second.mp3")
        tenth = result.stderr.index("10 - Tenth.mp3")
        assert first < second < tenth, result.stderr


class TestRecursiveFlag:
    """``--recursive`` reaches the run, and off is the default (REC-2)."""

    @staticmethod
    def _invoke(tmp_path, *flags):
        runner = CliRunner()
        tool_result = MagicMock(
            processed=0,
            errors=0,
            duration_secs=0.0,
            extra={},
            fatal=False,
        )
        with (
            patch("replaygain_analyzer.cli._run_tool", return_value=tool_result) as run,
            patch("replaygain_analyzer.cli.active_batch"),
        ):
            result = runner.invoke(replaygain, [str(tmp_path), *flags])
        return result, run

    def test_scans_the_selected_folder_by_default(self, tmp_path):
        result, run = self._invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert run.call_args.kwargs["recursive"] is False

    def test_recursive_flag_reaches_the_run(self, tmp_path):
        result, run = self._invoke(tmp_path, "--recursive")

        assert result.exit_code == 0, result.output
        assert run.call_args.kwargs["recursive"] is True

    def test_no_recursive_flag_reaches_the_run(self, tmp_path):
        result, run = self._invoke(tmp_path, "--recursive", "--no-recursive")

        assert result.exit_code == 0, result.output
        assert run.call_args.kwargs["recursive"] is False


class TestTagModeOption:
    """``--tag-mode`` chooses the Opus/R128 comment set (plan WP-11)."""

    @staticmethod
    def _invoke(tmp_path, *flags):
        runner = CliRunner()
        tool_result = MagicMock(
            processed=0,
            errors=0,
            duration_secs=0.0,
            extra={},
            fatal=False,
        )
        with (
            patch("replaygain_analyzer.cli._run_tool", return_value=tool_result) as run,
            patch("replaygain_analyzer.cli.active_batch"),
        ):
            result = runner.invoke(replaygain, [str(tmp_path), *flags])
        return result, run

    def test_option_is_a_three_choice_with_auto_default(self) -> None:
        param = next(p for p in replaygain.params if "--tag-mode" in p.opts)
        assert param.default == "auto"
        assert set(param.type.choices) == {"auto", "replaygain", "r128"}

    def test_default_mode_is_auto(self, tmp_path):
        result, run = self._invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert run.call_args.kwargs["tag_mode"] == "auto"

    @pytest.mark.parametrize("mode", ["auto", "replaygain", "r128"])
    def test_mode_reaches_the_run(self, tmp_path, mode):
        result, run = self._invoke(tmp_path, "--tag-mode", mode)

        assert result.exit_code == 0, result.output
        assert run.call_args.kwargs["tag_mode"] == mode

    def test_invalid_mode_is_a_usage_error(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(replaygain, [str(tmp_path), "--tag-mode", "bogus"])

        assert result.exit_code == 2, result.output
        assert "Invalid value" in result.output

    def test_r128_refuses_mp3_with_a_named_message(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _write_track(tmp_path, "01 - Track.mp3")
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 10.0),
            ),
            patch(
                "replaygain_analyzer.core.file_processor.measure_album_loudness",
                return_value=-18.0,
            ),
        ):
            result = runner.invoke(
                replaygain,
                [str(tmp_path), "--live", "--tag-mode", "r128", "--text"],
            )
        assert result.exit_code == 1, result.stderr
        assert (
            "R128 tag mode applies to Opus files only: 01 - Track.mp3" in result.stderr
        )
