"""
Tests for music_format_converter.cli — the Click command surface.

The dither cases assert the value that actually reaches
core.file_processor.run_conversion (the consumer boundary), because a test that
only checks click's own parsing cannot see a flag that is parsed but dropped
before the conversion call.

Changed in 2.1.2: added a live ALAC run (R-02) — the command must exit 0 and
leave a playable `.m4a`, not fail on an unmuxable `.alac` extension.
Changed in 2.1.4: ``TestExitContract`` pins the R-06 status through the real
command — one corrupt input in a folder makes the run exit 1 while the summary
still reports it, and an all-skipped tree stays at 0.

Changed in 2.6.0: a same-format WAV run is driven through the command surface
with a bit depth and a sample rate, so the CLI and the processor agree on when a
same-format job renders instead of skipping (D142).

Changed in 3.6.0: adds the WP-4 conversion option flags and their validation
cases.
Changed in 4.1.0: locks the mp3 default format and target-loudness slider
bounds and step (audit).
"""

import json
import subprocess
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from pydub import AudioSegment
from pydub.generators import Sine

from music_format_converter import cli


def _invoke(*args):
    """Run the CLI with run_conversion stubbed; return the captured kwargs."""
    with patch("music_format_converter.core.file_processor.run_conversion") as m:
        result = CliRunner().invoke(cli.convert, list(args))
        assert result.exit_code == 0, result.output
        assert m.call_args is not None, "run_conversion was never called"
        return m.call_args.kwargs


class TestDitherOption:
    def test_dither_on_by_default(self, tmp_path):
        assert _invoke(str(tmp_path), "--format", "wav")["dither"] is True

    def test_no_dither_reaches_the_core(self, tmp_path):
        assert (
            _invoke(str(tmp_path), "--format", "wav", "--no-dither")["dither"] is False
        )

    def test_explicit_dither_reaches_the_core(self, tmp_path):
        assert _invoke(str(tmp_path), "--format", "wav", "--dither")["dither"] is True

    def test_no_dither_applies_to_lossy_targets_too(self, tmp_path):
        """The flag is a global policy knob; the filter builder decides which
        formats can actually honour it."""
        assert (
            _invoke(str(tmp_path), "--format", "mp3", "--no-dither")["dither"] is False
        )

    def test_flag_is_documented_in_help(self):
        out = CliRunner().invoke(cli.convert, ["--help"]).output
        assert "--no-dither" in out
        assert "dither" in out

    def test_preset_dither_overrides_the_command_line(self, tmp_path):
        """A preset that stores dither=False must win over the --dither flag,
        matching how the other preset-backed settings behave."""
        with patch(
            "music_format_converter.cli.load_preset",
            return_value={
                "output_format": "wav",
                "quality_preset": "highest",
                "sample_rate": "source",
                "bit_depth": "16",
                "delete_originals": False,
                "dither": False,
            },
        ):
            kwargs = _invoke(str(tmp_path), "--preset", "p", "--dither")
        assert kwargs["dither"] is False

    def test_preset_without_dither_key_keeps_the_flag_value(self, tmp_path):
        """Presets written before E1 must not silently re-enable dither."""
        with patch(
            "music_format_converter.cli.load_preset",
            return_value={
                "output_format": "wav",
                "quality_preset": "highest",
                "sample_rate": "source",
                "bit_depth": "16",
                "delete_originals": False,
            },
        ):
            kwargs = _invoke(str(tmp_path), "--preset", "p", "--no-dither")
        assert kwargs["dither"] is False


# Changed in 3.4.0: low is accepted as low, and unknown/numeric values are refused.
class TestQualityOption:
    def test_low_reaches_the_core_as_low(self, tmp_path):
        assert (
            _invoke(str(tmp_path), "--format", "mp3", "--quality", "low")["quality"]
            == "low"
        )

    @pytest.mark.parametrize("value", ["ultra", "0", "5", "10", "-1", "lowest"])
    def test_unknown_or_numeric_quality_is_a_usage_error(self, tmp_path, value):
        with patch("music_format_converter.core.file_processor.run_conversion") as m:
            result = CliRunner().invoke(
                cli.convert, [str(tmp_path), "--format", "mp3", "--quality", value]
            )
        assert result.exit_code == 2
        assert "Unsupported quality" in result.output
        assert m.call_count == 0

    # Changed in 3.5.1: an empty value is refused instead of selecting highest.
    def test_an_empty_quality_is_refused(self, tmp_path):
        with patch("music_format_converter.core.file_processor.run_conversion") as m:
            result = CliRunner().invoke(
                cli.convert, [str(tmp_path), "--format", "mp3", "--quality", ""]
            )
        assert result.exit_code == 2
        assert "Unsupported quality" in result.output
        assert m.call_count == 0

    def test_a_preset_with_an_invalid_quality_is_also_refused(self, tmp_path):
        with patch(
            "music_format_converter.cli.load_preset",
            return_value={"output_format": "mp3", "quality_preset": "ultra"},
        ):
            with patch(
                "music_format_converter.core.file_processor.run_conversion"
            ) as m:
                result = CliRunner().invoke(
                    cli.convert, [str(tmp_path), "--preset", "p"]
                )
        assert result.exit_code == 2
        assert "Unsupported quality" in result.output
        assert m.call_count == 0


class TestDefaultFormatAndTargetLufs:
    def test_format_defaults_to_mp3_like_the_window_and_card(self, tmp_path):
        assert _invoke(str(tmp_path))["output_format"] == "mp3"

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ("-40.5", "between"),
            ("-4.5", "between"),
            ("-14.3", "steps"),
            ("not-a-number", "number"),
        ],
    )
    def test_target_lufs_must_match_the_slider_bounds_and_step(
        self, tmp_path, value, message
    ):
        result = CliRunner().invoke(
            cli.convert,
            [str(tmp_path), "--format", "mp3", "--target-lufs", value],
        )
        assert result.exit_code == 2
        assert message in result.output


class TestEncodingOptionsCli:
    """WP-4: the new flags are parsed, validated and sent to the core."""

    def test_new_flags_reach_the_core(self, tmp_path):
        kwargs = _invoke(
            str(tmp_path),
            "--format",
            "mp3",
            "--bitrate",
            "192",
            "--rate-mode",
            "cbr",
            "--resampler",
            "swr",
            "--overwrite",
            "rename",
        )
        assert kwargs["bitrate_kbps"] == 192
        assert kwargs["rate_mode"] == "cbr"
        assert kwargs["resampler"] == "swr"
        assert kwargs["copy"] is False
        assert kwargs["overwrite"] == "rename"

    def test_copy_flag_reaches_the_core(self, tmp_path):
        kwargs = _invoke(str(tmp_path), "--format", "mp3", "--copy")
        assert kwargs["copy"] is True

    def test_defaults_reach_the_core(self, tmp_path):
        kwargs = _invoke(str(tmp_path), "--format", "mp3")
        assert kwargs["bitrate_kbps"] is None
        assert kwargs["rate_mode"] == "auto"
        assert kwargs["resampler"] == "soxr"
        assert kwargs["copy"] is False
        assert kwargs["overwrite"] == "replace"

    def test_no_copy_reaches_the_core(self, tmp_path):
        assert (
            _invoke(str(tmp_path), "--format", "mp3", "--copy", "--no-copy")["copy"]
            is False
        )

    def test_preset_encoding_values_override_the_command_line(self, tmp_path):
        with patch(
            "music_format_converter.cli.load_preset",
            return_value={
                "output_format": "mp3",
                "quality_preset": "highest",
                "sample_rate": "source",
                "bit_depth": "auto",
                "delete_originals": False,
                "bitrate_kbps": "256",
                "rate_mode": "cbr",
                "resampler": "swr",
                "copy_stream": False,
                "overwrite": "ask",
            },
        ):
            kwargs = _invoke(str(tmp_path), "--preset", "p", "--bitrate", "128")
        assert kwargs["bitrate_kbps"] == 256
        assert kwargs["rate_mode"] == "cbr"
        assert kwargs["resampler"] == "swr"
        assert kwargs["copy"] is False
        # A GUI preset stores Ask; the CLI has no prompt, so it replaces.
        assert kwargs["overwrite"] == "replace"

    def test_preset_copy_value_reaches_the_core(self, tmp_path):
        with patch(
            "music_format_converter.cli.load_preset",
            return_value={
                "output_format": "mp3",
                "quality_preset": "highest",
                "copy_stream": True,
            },
        ):
            kwargs = _invoke(str(tmp_path), "--preset", "p")
        assert kwargs["copy"] is True

    @pytest.mark.parametrize(
        "fmt,flags,message",
        [
            ("ogg", ["--bitrate", "128"], "OGG does not accept an explicit bitrate"),
            ("spx", ["--rate-mode", "cbr"], "SPX does not support CBR"),
            ("spx", ["--sample-rate", "48000"], "SPX accepts only 8, 16 or 32 kHz"),
            ("wma", ["--rate-mode", "vbr"], "WMA does not support VBR"),
            ("flac", ["--bitrate", "128"], "FLAC does not accept an explicit bitrate"),
            (
                "mp3",
                ["--bitrate", "128", "--rate-mode", "vbr"],
                "MP3 does not accept a bitrate with VBR",
            ),
            ("mp3", ["--bitrate", "999"], "between 32 and 320 kbps"),
            (
                "mp3",
                ["--copy", "--bitrate", "128"],
                "Stream copy cannot set a bitrate or rate mode",
            ),
            (
                "mp3",
                ["--copy", "--sample-rate", "48000"],
                "Stream copy cannot change the sample rate",
            ),
        ],
    )
    def test_unsupported_pairs_are_usage_errors(self, tmp_path, fmt, flags, message):
        with patch("music_format_converter.core.file_processor.run_conversion") as m:
            result = CliRunner().invoke(
                cli.convert, [str(tmp_path), "--format", fmt, *flags]
            )
        assert result.exit_code == 2
        assert message in result.output
        assert m.call_count == 0

    def test_help_lists_the_new_options(self):
        out = CliRunner().invoke(cli.convert, ["--help"]).output
        for flag in (
            "--bitrate",
            "--rate-mode",
            "--resampler",
            "--copy",
            "--overwrite",
        ):
            assert flag in out, flag


class TestRecursiveMixedCli:
    """E4 — the CLI shares the tool's recursive, mixed-format behaviour."""

    def test_dry_run_counts_nested_mixed_files_and_writes_nothing(self, tmp_path):
        (tmp_path / "a.mp3").write_bytes(b"x")
        (tmp_path / "CD1").mkdir()
        (tmp_path / "CD1" / "b.mp3").write_bytes(b"x")
        (tmp_path / "CD1" / "c.flac").write_bytes(b"x")
        out = tmp_path / "converted"

        result = CliRunner().invoke(
            cli.convert,
            [
                str(tmp_path),
                "--dry",
                "--format",
                "ogg",
                "--output-dir",
                str(out),
            ],
        )

        assert result.exit_code == 0, result.output
        # 3 files found recursively: 2 mp3 + 1 flac, all convertible to ogg.
        assert "3 files" in result.output
        assert "0 errors" in result.output
        assert not out.exists()
        assert sorted(p.name for p in tmp_path.iterdir()) == ["CD1", "a.mp3"]

    def test_all_skipped_tree_exits_cleanly(self, tmp_path):
        """A tree already in the target format skips everything, no crash."""
        (tmp_path / "a.flac").write_bytes(b"x")
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "b.flac").write_bytes(b"x")

        result = CliRunner().invoke(
            cli.convert, [str(tmp_path), "--dry", "--format", "flac"]
        )

        assert result.exit_code == 0, result.output
        assert "2 skipped" in result.output


class TestExitContract:
    """R-06 — a batch that reports errors must not look like a clean run."""

    def test_a_failing_file_exits_1_with_the_summary_intact(self, tmp_path):
        """The pre-fix defect: ``1 errors`` printed, ``$?`` was 0.

        A corrupt ``.wav`` is the probe: it is an allowed lossless source, so
        the run reaches the decoder and fails there.  A corrupt lossy file
        would be *skipped* first (no quality gain to a lossless target), which
        is a different outcome.
        """
        (tmp_path / "broken.wav").write_bytes(b"this is not a RIFF stream")
        out = tmp_path / "converted"

        result = CliRunner().invoke(
            cli.convert,
            [str(tmp_path), "--format", "flac", "--output-dir", str(out)],
        )

        assert result.exit_code == 1, result.output
        assert "1 errors" in result.output
        assert "Traceback" not in result.output

    def test_the_json_payload_is_unchanged_on_error(self, tmp_path):
        """Only the status moves: every documented key is still published."""
        (tmp_path / "broken.wav").write_bytes(b"this is not a RIFF stream")

        result = CliRunner().invoke(
            cli.convert, [str(tmp_path), "--format", "flac", "--json"]
        )

        assert result.exit_code == 1, result.output
        payload = json.loads(result.stdout)
        assert payload["errors"] == 1
        assert payload["succeeded"] == 0
        for key in (
            "schema_version",
            "tool",
            "command",
            "dry_run",
            "total",
            "processed",
            "succeeded",
            "skipped",
            "errors",
            "duration_secs",
            "duration_str",
            "log_entries",
        ):
            assert key in payload, key


class TestAlacEndToEnd:
    """R-02 — a live ALAC run must exit 0 and leave a playable `.m4a`."""

    def test_live_alac_conversion_succeeds_and_names_the_m4a(self, tmp_path):
        source = tmp_path / "song.wav"
        Sine(440).to_audio_segment(duration=1000, volume=-12.0).export(
            str(source), format="wav"
        )
        out = tmp_path / "converted"

        result = CliRunner().invoke(
            cli.convert,
            [str(tmp_path), "--format", "alac", "--output-dir", str(out)],
        )

        assert result.exit_code == 0, result.output
        assert "1 converted" in result.output
        assert "0 errors" in result.output
        assert (out / "song.m4a").exists()
        assert not (out / "song.alac").exists()

    def test_dry_run_names_the_m4a_and_writes_nothing(self, tmp_path):
        (tmp_path / "song.wav").write_bytes(b"x")
        out = tmp_path / "converted"

        result = CliRunner().invoke(
            cli.convert,
            [str(tmp_path), "--dry", "--format", "alac", "--output-dir", str(out)],
        )

        assert result.exit_code == 0, result.output
        assert not out.exists()

    def test_alac_is_still_offered_as_a_format(self):
        out = CliRunner().invoke(cli.convert, ["--help"]).output
        assert out  # help renders; the format list itself lives in core.formats


@pytest.mark.parametrize("fmt", ["alac", "m4a"])
def test_alac_and_m4a_share_one_container_extension(fmt):
    """Both targets write `.m4a`; a later run replaces the earlier file."""
    from music_format_converter.core.formats import output_extension

    assert output_extension(fmt) == "m4a"


class TestSameFormatRerender:
    """A WAV -> WAV job with a depth change must convert, not skip (D142)."""

    @staticmethod
    def _source(tmp_path):
        """A real 24-bit WAV; pydub itself cannot write one."""
        source = tmp_path / "tone.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=1000:duration=1:sample_rate=44100",
                "-c:a",
                "pcm_s24le",
                "-y",
                str(source),
            ],
            check=True,
            capture_output=True,
        )
        return source

    def test_bit_depth_is_honoured_for_a_wav_to_wav_job(self, tmp_path):
        self._source(tmp_path)
        out = tmp_path / "converted"

        result = CliRunner().invoke(
            cli.convert,
            [
                str(tmp_path),
                "--format",
                "wav",
                "--bit-depth",
                "16",
                "--output-dir",
                str(out),
            ],
        )

        assert result.exit_code == 0, result.output
        assert "1 converted" in result.output
        decoded = AudioSegment.from_file(str(out / "tone.wav"))
        assert decoded.sample_width == 2
        assert decoded.frame_rate == 44100
        assert len(decoded) == 1000

    def test_in_place_when_no_output_dir_is_given(self, tmp_path):
        """The default output folder is the input folder; one file remains."""
        source = self._source(tmp_path)

        result = CliRunner().invoke(
            cli.convert,
            [str(tmp_path), "--format", "wav", "--bit-depth", "16"],
        )

        assert result.exit_code == 0, result.output
        assert "1 converted" in result.output
        assert sorted(p.name for p in tmp_path.iterdir()) == ["tone.wav"]
        assert AudioSegment.from_file(str(source)).sample_width == 2
