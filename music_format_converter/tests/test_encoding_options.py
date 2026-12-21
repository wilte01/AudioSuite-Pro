"""Tests for the shared encoding options (WP-4, 3.6.0).

Covers the dataclass, bitrate parsing, per-codec VBR/CBR/bitrate capability
refusals, the FFmpeg argument fragments, the stream-copy compatibility map and
the command builder's resampler and copy branches. Also includes real-FFmpeg
acceptance tests that decode the output and check rate, depth, duration and
measured bitrate, supported VBR/CBR modes, resampler chains, stream copy,
artwork and tags, and overwrite rules.

Changed in 3.6.0: new tests for the WP-4 shared encoding options, command
fragments and real-FFmpeg acceptance checks. Tests whose subject is not the
resampler ask for ``swr`` so they run on an FFmpeg build without libsoxr
(gyan.dev essentials); the soxr case skips and names the missing capability.
"""

from __future__ import annotations

import functools
import json
import subprocess
from pathlib import Path
from queue import Queue
from unittest.mock import MagicMock

import pytest
from mutagen.flac import FLAC, Picture
from mutagen.id3 import ID3
from mutagen.mp4 import MP4

from music_format_converter.core.encoding_options import (
    ARTWORK_FORMATS,
    COPY_COMPATIBILITY,
    LOSSY_CAPABILITIES,
    OVERWRITE_RULES,
    RATE_MODES,
    RESAMPLER,
    RESAMPLERS,
    SAMPLE_RATE_PRESETS,
    EncodingOptions,
    copy_codec_allowed,
    parse_bitrate,
    rate_control_args,
    rate_error,
    validation_errors,
)
from music_format_converter.core.ffmpeg_params import get_ffmpeg_params
from music_format_converter.core.file_processor import run_conversion
from music_format_converter.core.formats import ALL_OUTPUT_FORMATS, output_extension


@functools.lru_cache(maxsize=1)
def _ffmpeg_can_use_soxr() -> bool:
    """Whether the ``ffmpeg`` on PATH can configure ``resampler=soxr`` (R-20)."""
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=mono",
            "-t",
            "0.05",
            "-af",
            "aresample=resampler=soxr:osr=44100",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )
    return result.returncode == 0


SOXR_MISSING = pytest.mark.skipif(
    not _ffmpeg_can_use_soxr(),
    reason="the ffmpeg on PATH was built without libsoxr, so "
    "aresample=resampler=soxr cannot be configured",
)


class TestParseBitrate:
    @pytest.mark.parametrize(
        "value,expected",
        [
            (None, None),
            ("", None),
            ("   ", None),
            (128, 128),
            ("128", 128),
            (" 192 ", 192),
        ],
    )
    def test_valid_values(self, value, expected):
        assert parse_bitrate(value) == expected

    @pytest.mark.parametrize("value", ["abc", "128k", "1.5", True, False])
    def test_invalid_values_raise(self, value):
        with pytest.raises(ValueError, match="whole number of kbps"):
            parse_bitrate(value)


class TestValidationErrors:
    def test_defaults_are_valid_for_each_lossy_format(self):
        for fmt in LOSSY_CAPABILITIES:
            assert validation_errors(EncodingOptions(), fmt) == [], fmt

    def test_invalid_field_values_are_named(self):
        options = EncodingOptions(
            quality="ultra",
            sample_rate="12345",
            bit_depth="64",
            resampler="sox",
            overwrite="merge",
        )
        errors = validation_errors(options, "mp3")
        assert any("Invalid quality preset" in error for error in errors)
        assert any("Invalid sample rate preset" in error for error in errors)
        assert any("Invalid bit depth preset" in error for error in errors)
        assert any("Invalid resampler" in error for error in errors)
        assert any("Invalid overwrite rule" in error for error in errors)

    @pytest.mark.parametrize("fmt", ["mp3", "aac", "m4a", "mp4", "opus"])
    def test_vbr_and_cbr_supported_where_probed(self, fmt):
        for mode in ("vbr", "cbr"):
            options = EncodingOptions(rate_mode=mode)
            assert validation_errors(options, fmt) == [], (fmt, mode)

    @pytest.mark.parametrize("fmt", ["mp3", "aac", "m4a", "mp4", "opus", "wma"])
    def test_cbr_supported_for_every_cbr_codec(self, fmt):
        options = EncodingOptions(rate_mode="cbr")
        assert validation_errors(options, fmt) == []

    @pytest.mark.parametrize(
        "fmt,mode,message",
        [
            ("ogg", "cbr", "OGG does not support CBR"),
            ("spx", "cbr", "SPX does not support CBR"),
            ("wma", "vbr", "WMA does not support VBR"),
            ("flac", "vbr", "VBR is only available for lossy formats"),
            ("wav", "cbr", "CBR is only available for lossy formats"),
            ("mp3", "fast", "Invalid rate mode"),
        ],
    )
    def test_unsupported_rate_modes_are_refused(self, fmt, mode, message):
        errors = validation_errors(EncodingOptions(rate_mode=mode), fmt)
        assert any(message in error for error in errors), errors

    @pytest.mark.parametrize(
        "fmt,bitrate,message",
        [
            ("mp3", 31, "between 32 and 320 kbps"),
            ("mp3", 321, "between 32 and 320 kbps"),
            ("mp3", 0, "positive number of kbps"),
            ("aac", 513, "between 32 and 512 kbps"),
            ("opus", 15, "between 16 and 510 kbps"),
            ("opus", 511, "between 16 and 510 kbps"),
            ("wma", 513, "between 32 and 512 kbps"),
            ("ogg", 128, "OGG does not accept an explicit bitrate"),
            ("spx", 16, "SPX does not accept an explicit bitrate"),
            ("flac", 128, "FLAC does not accept an explicit bitrate"),
            ("alac", 128, "ALAC does not accept an explicit bitrate"),
        ],
    )
    def test_bitrate_refusals(self, fmt, bitrate, message):
        errors = validation_errors(EncodingOptions(bitrate_kbps=bitrate), fmt)
        assert any(message in error for error in errors), errors

    @pytest.mark.parametrize("fmt", ["mp3", "aac", "m4a", "mp4"])
    def test_explicit_bitrate_with_vbr_refused_except_opus(self, fmt):
        errors = validation_errors(
            EncodingOptions(bitrate_kbps=128, rate_mode="vbr"), fmt
        )
        assert any("does not accept a bitrate with VBR" in error for error in errors)

    def test_opus_accepts_explicit_bitrate_with_vbr(self):
        options = EncodingOptions(bitrate_kbps=128, rate_mode="vbr")
        assert validation_errors(options, "opus") == []

    def test_explicit_bitrate_with_cbr_accepted_for_cbr_codecs(self):
        for fmt in ("mp3", "aac", "m4a", "mp4", "opus", "wma"):
            options = EncodingOptions(bitrate_kbps=128, rate_mode="cbr")
            assert validation_errors(options, fmt) == [], fmt

    def test_copy_conflicts_are_refused(self):
        options = EncodingOptions(
            copy=True,
            bitrate_kbps=128,
            rate_mode="cbr",
            sample_rate="48000",
            bit_depth="16",
        )
        errors = validation_errors(options, "wav")
        assert any("Stream copy cannot set a bitrate or rate mode" in e for e in errors)
        assert any("Stream copy cannot change the sample rate" in e for e in errors)
        assert any("Stream copy cannot change the bit depth" in e for e in errors)

    def test_copy_with_plain_options_is_valid(self):
        options = EncodingOptions(copy=True)
        for fmt in ("mp3", "wav", "flac", "wma"):
            assert validation_errors(options, fmt) == [], fmt

    @pytest.mark.parametrize("fmt", ["wav", "aiff", "mp3"])
    def test_copy_refuses_bit_depth_for_any_target(self, fmt):
        errors = validation_errors(EncodingOptions(copy=True, bit_depth="16"), fmt)
        assert any("Stream copy cannot change the bit depth" in e for e in errors)

    def test_copy_rate_mode_with_rate_and_bitrate(self):
        errors = validation_errors(
            EncodingOptions(copy=True, bitrate_kbps=128, rate_mode="cbr"), "mp3"
        )
        assert any("Stream copy cannot set a bitrate or rate mode" in e for e in errors)

    @pytest.mark.parametrize(
        "rate", [rate for rate in SAMPLE_RATE_PRESETS if rate != "source"]
    )
    def test_spx_refuses_an_explicit_sample_rate(self, rate):
        errors = validation_errors(EncodingOptions(sample_rate=rate), "spx")
        assert any("SPX accepts only 8, 16 or 32 kHz" in error for error in errors)

    def test_spx_accepts_the_source_sample_rate(self):
        assert validation_errors(EncodingOptions(sample_rate="source"), "spx") == []

    def test_other_formats_accept_an_explicit_sample_rate(self):
        for fmt in ("mp3", "flac", "wav", "opus"):
            errors = validation_errors(EncodingOptions(sample_rate="48000"), fmt)
            assert errors == [], fmt


class TestRateControlArgs:
    @pytest.mark.parametrize(
        "quality,expected",
        [
            ("highest", ("-q:a", "0")),
            ("high", ("-q:a", "2")),
            ("medium", ("-b:a", "192k")),
            ("low", ("-b:a", "128k")),
        ],
    )
    def test_mp3_auto_presets_unchanged(self, quality, expected):
        assert rate_control_args("mp3", quality) == expected

    @pytest.mark.parametrize(
        "quality,expected",
        [
            ("highest", ("-q:a", "0")),
            ("high", ("-q:a", "2")),
            ("medium", ("-q:a", "4")),
            ("low", ("-q:a", "6")),
        ],
    )
    def test_mp3_vbr_tiers(self, quality, expected):
        assert rate_control_args("mp3", quality, rate_mode="vbr") == expected

    @pytest.mark.parametrize(
        "quality,expected",
        [
            ("highest", ("-b:a", "320k")),
            ("high", ("-b:a", "256k")),
            ("medium", ("-b:a", "192k")),
            ("low", ("-b:a", "128k")),
        ],
    )
    def test_mp3_cbr_tiers(self, quality, expected):
        assert rate_control_args("mp3", quality, rate_mode="cbr") == expected

    @pytest.mark.parametrize("fmt", ["aac", "m4a", "mp4"])
    def test_aac_auto_and_cbr_presets_unchanged(self, fmt):
        assert rate_control_args(fmt, "highest") == ("-b:a", "320k")
        assert rate_control_args(fmt, "low") == ("-b:a", "128k")
        assert rate_control_args(fmt, "high", rate_mode="cbr") == ("-b:a", "256k")

    @pytest.mark.parametrize(
        "quality,expected",
        [
            ("highest", ("-q:a", "2")),
            ("high", ("-q:a", "1.5")),
            ("medium", ("-q:a", "1")),
            ("low", ("-q:a", "0.5")),
        ],
    )
    def test_aac_vbr_tiers(self, quality, expected):
        assert rate_control_args("m4a", quality, rate_mode="vbr") == expected

    def test_ogg_auto_and_vbr_tiers(self):
        assert rate_control_args("ogg", "highest") == ("-q:a", "10")
        assert rate_control_args("ogg", "low", rate_mode="vbr") == ("-q:a", "4")

    def test_opus_presets_and_mode_flags(self):
        assert rate_control_args("opus", "highest") == ("-b:a", "256k")
        assert rate_control_args("opus", "low", rate_mode="vbr") == (
            "-b:a",
            "96k",
            "-vbr",
            "on",
        )
        assert rate_control_args("opus", "high", rate_mode="cbr") == (
            "-b:a",
            "192k",
            "-vbr",
            "off",
        )

    def test_opus_explicit_bitrate(self):
        assert rate_control_args("opus", "highest", 128) == ("-b:a", "128k")
        assert rate_control_args("opus", "highest", 128, "vbr") == (
            "-b:a",
            "128k",
            "-vbr",
            "on",
        )
        assert rate_control_args("opus", "highest", 128, "cbr") == (
            "-b:a",
            "128k",
            "-vbr",
            "off",
        )

    def test_explicit_bitrate_other_codecs(self):
        assert rate_control_args("mp3", "highest", 128) == ("-b:a", "128k")
        assert rate_control_args("mp3", "highest", 128, "cbr") == ("-b:a", "128k")
        assert rate_control_args("m4a", "highest", 192) == ("-b:a", "192k")
        assert rate_control_args("wma", "highest", 192, "cbr") == ("-b:a", "192k")

    def test_wma_and_spx_presets(self):
        assert rate_control_args("wma", "highest") == ("-b:a", "320k")
        assert rate_control_args("spx", "highest") == ("-q:a", "8")
        assert rate_control_args("spx", "low", rate_mode="vbr") == ("-q:a", "8")

    def test_lossless_target_returns_empty_only_for_auto(self):
        assert rate_control_args("flac", "highest") == ()
        with pytest.raises(ValueError, match="does not accept an explicit bitrate"):
            rate_control_args("flac", "highest", 128)

    def test_unsupported_pairs_raise_with_named_message(self):
        with pytest.raises(ValueError, match="OGG does not support CBR"):
            rate_control_args("ogg", "highest", rate_mode="cbr")
        with pytest.raises(ValueError, match="WMA does not support VBR"):
            rate_control_args("wma", "highest", rate_mode="vbr")
        with pytest.raises(ValueError, match="does not accept a bitrate with VBR"):
            rate_control_args("mp3", "highest", 128, "vbr")

    def test_unknown_quality_falls_back_to_medium(self):
        assert rate_control_args("mp3", "ultra") == ("-b:a", "192k")

    def test_rate_error_handles_empty_format(self):
        assert rate_error("", None, "auto") is None
        assert "VBR is only available" in rate_error("", None, "vbr")


class TestCopyCompatibility:
    @pytest.mark.parametrize(
        "codec,fmt,expected",
        [
            ("mp3", "mp3", True),
            ("mp3", "m4a", False),
            ("mp3", "ogg", False),
            ("MP3", "mp3", True),
            ("aac", "aac", True),
            ("aac", "m4a", True),
            ("aac", "mp4", True),
            ("aac", "ogg", False),
            ("alac", "m4a", True),
            ("alac", "mp4", True),
            ("alac", "alac", True),
            ("alac", "aac", False),
            ("flac", "flac", True),
            ("flac", "ogg", False),
            ("vorbis", "ogg", True),
            ("opus", "opus", True),
            ("opus", "ogg", False),
            ("wmav2", "wma", True),
            ("wmapro", "wma", True),
            ("wavpack", "wv", True),
            ("speex", "spx", True),
            ("pcm_s16le", "wav", True),
            ("pcm_f32le", "wav", True),
            ("pcm_s24be", "aiff", True),
            ("pcm_s24be", "aif", True),
            ("pcm_s16le", "aiff", False),
            ("nonesuch", "mp3", False),
        ],
    )
    def test_matrix(self, codec, fmt, expected):
        assert copy_codec_allowed(fmt, codec) is expected

    def test_every_target_in_the_map_is_a_known_suite_extension(self):
        from music_format_converter.core.formats import ALL_FORMATS

        targets = {fmt for values in COPY_COMPATIBILITY.values() for fmt in values}
        assert targets <= set(ALL_FORMATS)


class TestFfmpegParamsWiring:
    def test_resampler_choice_in_aresample_chain(self):
        for engine in RESAMPLERS:
            cmd = get_ffmpeg_params(
                "/in/t.flac",
                "/out/t.wav",
                "wav",
                sample_rate="48000",
                resampler=engine,
                dither=False,
            )
            assert cmd[cmd.index("-af") + 1] == f"aresample=resampler={engine}"

    def test_default_resampler_is_soxr(self):
        cmd = get_ffmpeg_params(
            "/in/t.flac", "/out/t.wav", "wav", sample_rate="48000", dither=False
        )
        assert "aresample=resampler=soxr" in cmd

    def test_invalid_resampler_raises(self):
        with pytest.raises(ValueError, match="Invalid resampler"):
            get_ffmpeg_params(
                "/in/t.flac", "/out/t.wav", "wav", sample_rate="48000", resampler="sox"
            )

    def test_spx_refuses_an_explicit_sample_rate(self):
        with pytest.raises(ValueError, match="SPX accepts only 8, 16 or 32 kHz"):
            get_ffmpeg_params("/in/t.flac", "/out/t.spx", "spx", sample_rate="48000")
        source = get_ffmpeg_params("/in/t.flac", "/out/t.spx", "spx")
        assert "-ar" not in source

    def test_copy_command_has_no_encoder_and_no_filter(self):
        cmd = get_ffmpeg_params(
            "/in/t.mp3", "/out/t.mp3", "mp3", copy=True, sample_rate="source"
        )
        assert "-codec:a" in cmd
        assert cmd[cmd.index("-codec:a") + 1] == "copy"
        for encoder in ("libmp3lame", "aac", "libvorbis", "libopus", "wmav2", "flac"):
            assert encoder not in cmd
        assert "-af" not in cmd
        assert "-ar" not in cmd
        assert "-c:v" in cmd
        assert "0:v?" in cmd
        assert "-0:V?" in cmd

    def test_copy_refuses_rate_or_bitrate_arguments(self):
        with pytest.raises(ValueError, match="Stream copy cannot set a bitrate"):
            get_ffmpeg_params(
                "/in/t.mp3", "/out/t.mp3", "mp3", copy=True, bitrate_kbps=128
            )
        with pytest.raises(ValueError, match="Stream copy cannot set a bitrate"):
            get_ffmpeg_params(
                "/in/t.mp3", "/out/t.mp3", "mp3", copy=True, rate_mode="cbr"
            )
        with pytest.raises(
            ValueError, match="Stream copy cannot change the sample rate"
        ):
            get_ffmpeg_params(
                "/in/t.mp3", "/out/t.mp3", "mp3", copy=True, sample_rate="48000"
            )
        with pytest.raises(ValueError, match="Stream copy cannot change the bit depth"):
            get_ffmpeg_params(
                "/in/t.mp3", "/out/t.mp3", "mp3", copy=True, wav_depth="16"
            )

    def test_lossless_target_refuses_bitrate_and_mode(self):
        with pytest.raises(
            ValueError, match="FLAC does not accept an explicit bitrate"
        ):
            get_ffmpeg_params("/in/t.wav", "/out/t.flac", "flac", bitrate_kbps=128)
        with pytest.raises(ValueError, match="only available for lossy formats"):
            get_ffmpeg_params("/in/t.wav", "/out/t.flac", "flac", rate_mode="vbr")

    def test_explicit_bitrate_reaches_codec_arguments(self):
        mp3 = get_ffmpeg_params(
            "/in/t.flac", "/out/t.mp3", "mp3", bitrate_kbps=128, rate_mode="cbr"
        )
        assert mp3[mp3.index("-b:a") + 1] == "128k"
        assert "libmp3lame" in mp3
        opus = get_ffmpeg_params(
            "/in/t.flac", "/out/t.opus", "opus", bitrate_kbps=96, rate_mode="cbr"
        )
        assert opus[opus.index("-b:a") + 1] == "96k"
        assert opus[opus.index("-vbr") + 1] == "off"

    def test_artwork_mapping_flags_for_supported_targets(self):
        for fmt in sorted(ARTWORK_FORMATS):
            cmd = get_ffmpeg_params("/in/t.flac", f"/out/t.{fmt}", fmt)
            assert "-vn" not in cmd, fmt
            assert cmd[cmd.index("-c:v") + 1] == "copy", fmt
            maps = [cmd[i + 1] for i, token in enumerate(cmd) if token == "-map"]
            assert maps == ["0:a", "0:v?", "-0:V?"], fmt
            assert "-map_metadata" in cmd, fmt

    def test_audio_only_mapping_for_targets_without_artwork(self):
        targets = ("wav", "aiff", "aif", "ogg", "opus", "spx", "aac", "wv")
        for fmt in targets:
            assert fmt not in ARTWORK_FORMATS, fmt
            cmd = get_ffmpeg_params("/in/t.flac", f"/out/t.{fmt}", fmt)
            assert "-vn" in cmd, fmt
            assert "-c:v" not in cmd, fmt
            maps = [cmd[i + 1] for i, token in enumerate(cmd) if token == "-map"]
            assert maps == ["0:a"], fmt
            assert "-map_metadata" in cmd, fmt

    def test_ffmpeg_params_still_reexports_preset_lists(self):
        from music_format_converter.core import ffmpeg_params

        assert ffmpeg_params.RESAMPLER == RESAMPLER

        assert ffmpeg_params.QUALITY_PRESETS == ("highest", "high", "medium", "low")
        assert tuple(ffmpeg_params.SAMPLE_RATE_PRESETS) == (
            "source",
            "44100",
            "48000",
            "88200",
            "96000",
            "176400",
            "192000",
        )
        assert tuple(ffmpeg_params.BIT_DEPTH_PRESETS) == (
            "auto",
            "16",
            "24",
            "32",
            "float",
        )

    def test_overwrite_rules_constant_order(self):
        assert RATE_MODES == ("auto", "vbr", "cbr")
        assert OVERWRITE_RULES == ("replace", "skip", "rename")


LOSSY = ["mp3", "aac", "m4a", "ogg", "opus", "mp4", "wma", "spx"]
STANDARD_TAGS = {
    "title": "Test Song",
    "artist": "Test Artist",
    "album": "Test Album",
    "genre": "Electronic",
    "date": "2024",
}


# ── Helpers ───────────────────────────────────────────────────────────────────


def _ffmpeg(*args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc


def _ffprobe(path: Path, *args: str) -> dict:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-of", "json", *args, str(path)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _audio_and_format(path: Path) -> tuple[dict, dict]:
    info = _ffprobe(
        path,
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_name,sample_rate,channels,sample_fmt,bits_per_sample",
        "-show_entries",
        "format=duration,bit_rate",
    )
    assert info["streams"], f"no audio stream in {path}"
    return info["streams"][0], info["format"]


def _duration(path: Path) -> float:
    _stream, fmt = _audio_and_format(path)
    return float(fmt["duration"])


def _measured_kbps(path: Path) -> float:
    duration = _duration(path)
    return path.stat().st_size * 8 / duration / 1000


def _packet_md5(path: Path) -> str:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a",
            "-c",
            "copy",
            "-f",
            "hash",
            "-hash",
            "md5",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    for token in proc.stdout.split():
        if token.startswith("MD5="):
            return token.split("=", 1)[1]
    raise AssertionError(f"no MD5 in {proc.stdout!r}")


def _make_tone(path: Path, duration: float = 1.5, sample_rate: int = 44100) -> Path:
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=1000:duration={duration}:sample_rate={sample_rate}",
        "-ac",
        "2",
        "-c:a",
        "flac",
        "-y",
        str(path),
    )
    return path


def _make_wav(path: Path, duration: float = 1.5, sample_rate: int = 44100) -> Path:
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=1000:duration={duration}:sample_rate={sample_rate}",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        "-y",
        str(path),
    )
    return path


def _make_mp3(path: Path, duration: float = 1.5) -> Path:
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=1000:duration={duration}:sample_rate=44100",
        "-ac",
        "2",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "128k",
        "-y",
        str(path),
    )
    return path


def _convert(
    in_dir: Path,
    out_dir: Path,
    fmt: str,
    *,
    quality: str = "highest",
    is_dry_run: bool = False,
    **options,
) -> tuple[list[dict], list[dict], list[str]]:
    progress: list[dict] = []
    complete: list[dict] = []
    errors: list[str] = []
    slot_queue: Queue[int] = Queue()
    for index in range(2):
        slot_queue.put(index)
    run_conversion(
        input_dir=str(in_dir),
        output_dir=str(out_dir),
        output_format=fmt,
        quality=quality,
        delete_originals=False,
        is_dry_run=is_dry_run,
        lossy_formats=LOSSY,
        slot_vars=[MagicMock(), MagicMock()],
        slot_queue=slot_queue,
        on_progress=lambda **kw: progress.append(kw),
        on_complete=lambda **kw: complete.append(kw),
        on_error=lambda message: errors.append(message),
        **options,
    )
    return progress, complete, errors


@pytest.fixture(scope="module")
def tone_flac(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("wp4_tone")
    return _make_tone(directory / "tone.flac")


@pytest.fixture
def rich_flac(tmp_path: Path) -> tuple[Path, Path, bytes]:
    """A FLAC source carrying a JPEG cover, standard tags and a custom tag."""
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    flac_path = _make_tone(in_dir / "song.flac", duration=1.0)
    jpeg = tmp_path / "cover.jpg"
    _ffmpeg(
        "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", "-y", str(jpeg)
    )
    cover_bytes = jpeg.read_bytes()
    audio = FLAC(flac_path)
    for key, value in STANDARD_TAGS.items():
        audio[key] = value
    audio["custom_tag"] = "custom value"
    picture = Picture()
    picture.type = 3
    picture.mime = "image/jpeg"
    picture.data = cover_bytes
    audio.add_picture(picture)
    audio.save()
    return in_dir, flac_path, cover_bytes


def _read_flac(path: Path) -> tuple[dict, str | None, bytes | None]:
    audio = FLAC(path)
    tags = FLAC(path).tags or {}
    lowered = {key.lower(): values for key, values in tags.items()}
    standard = {key: (lowered.get(key) or [None])[0] for key in STANDARD_TAGS}
    custom_values = lowered.get("custom_tag") or []
    custom = custom_values[0] if custom_values else None
    cover = audio.pictures[0].data if audio.pictures else None
    return standard, custom, cover


def _read_mp3(path: Path) -> tuple[dict, str | None, bytes | None]:
    tags = ID3(path)

    def text(frame_id: str) -> str | None:
        frames = tags.getall(frame_id)
        return str(frames[0].text[0]) if frames else None

    standard = {
        "title": text("TIT2"),
        "artist": text("TPE1"),
        "album": text("TALB"),
        "genre": text("TCON"),
        "date": text("TDRC"),
    }
    custom_frames = [
        frame
        for frame in tags.getall("TXXX")
        if str(frame.desc).lower() == "custom_tag"
    ]
    custom = str(custom_frames[0].text[0]) if custom_frames else None
    pictures = tags.getall("APIC")
    cover = bytes(pictures[0].data) if pictures else None
    return standard, custom, cover


def _read_m4a(path: Path) -> tuple[dict, str | None, bytes | None]:
    tags = MP4(path).tags or {}

    def atom(key: str) -> str | None:
        values = tags.get(key)
        return str(values[0]) if values else None

    standard = {
        "title": atom("\xa9nam"),
        "artist": atom("\xa9ART"),
        "album": atom("\xa9alb"),
        "genre": atom("\xa9gen"),
        "date": atom("\xa9day"),
    }
    custom = None
    for key, values in tags.items():
        if (
            key.startswith("----:")
            and key.rsplit(":", 1)[-1].lower() == "custom_tag"
            and values
        ):
            value = values[0]
            custom = (
                bytes(value).decode("utf-8") if isinstance(value, bytes) else str(value)
            )
            break
    cover_values = tags.get("covr")
    cover = bytes(cover_values[0]) if cover_values else None
    return standard, custom, cover


# ── Decoded rate, depth, duration and measured bitrate ──────────────────────


class TestMeasuredOutput:
    def test_mp3_preset_medium_measured_bitrate_duration_and_format(
        self, tone_flac: Path, tmp_path: Path
    ):
        out = tmp_path / "out"
        progress, complete, errors = _convert(
            tone_flac.parent, out, "mp3", quality="medium"
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.mp3"
        stream, _fmt = _audio_and_format(produced)
        assert stream["codec_name"] == "mp3"
        assert int(stream["sample_rate"]) == 44100
        assert int(stream["channels"]) == 2
        assert _duration(produced) == pytest.approx(1.5, abs=0.15)
        assert _measured_kbps(produced) == pytest.approx(192, rel=0.15)
        assert any("[CONVERTED]" in item["display_text"] for item in progress)

    def test_explicit_bitrate_mp3_128_measured(self, tone_flac: Path, tmp_path: Path):
        out = tmp_path / "out"
        _progress, complete, errors = _convert(
            tone_flac.parent,
            out,
            "mp3",
            bitrate_kbps=128,
            overwrite="replace",
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.mp3"
        assert _duration(produced) == pytest.approx(1.5, abs=0.15)
        assert _measured_kbps(produced) == pytest.approx(128, rel=0.15)

    def test_explicit_bitrate_m4a_192_measured(self, tone_flac: Path, tmp_path: Path):
        out = tmp_path / "out"
        _progress, complete, errors = _convert(
            tone_flac.parent, out, "m4a", bitrate_kbps=192
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.m4a"
        stream, _fmt = _audio_and_format(produced)
        assert stream["codec_name"] == "aac"
        assert _duration(produced) == pytest.approx(1.5, abs=0.2)
        assert _measured_kbps(produced) == pytest.approx(192, rel=0.18)

    def test_explicit_bitrate_opus_cbr_96_measured(
        self, tone_flac: Path, tmp_path: Path
    ):
        out = tmp_path / "out"
        _progress, complete, errors = _convert(
            tone_flac.parent,
            out,
            "opus",
            bitrate_kbps=96,
            rate_mode="cbr",
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.opus"
        stream, _fmt = _audio_and_format(produced)
        assert stream["codec_name"] == "opus"
        assert _duration(produced) == pytest.approx(1.5, abs=0.2)
        assert _measured_kbps(produced) == pytest.approx(96, rel=0.2)

    def test_wav_rate_depth_and_duration_decoded(self, tone_flac: Path, tmp_path: Path):
        out = tmp_path / "out"
        _progress, complete, errors = _convert(
            tone_flac.parent,
            out,
            "wav",
            sample_rate="48000",
            bit_depth="16",
            resampler="swr",
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.wav"
        stream, _fmt = _audio_and_format(produced)
        assert int(stream["sample_rate"]) == 48000
        assert stream["sample_fmt"] == "s16"
        assert int(stream["bits_per_sample"]) == 16
        assert _duration(produced) == pytest.approx(1.5, abs=0.05)


# ── VBR/CBR only where supported ────────────────────────────────────────────


class TestRateModes:
    @pytest.mark.parametrize(
        "fmt,quality,mode,codec",
        [
            ("mp3", "high", "vbr", "mp3"),
            ("mp3", "medium", "cbr", "mp3"),
            ("m4a", "high", "vbr", "aac"),
            ("m4a", "medium", "cbr", "aac"),
            ("opus", "medium", "vbr", "opus"),
            ("opus", "medium", "cbr", "opus"),
            ("wma", "medium", "cbr", "wmav2"),
        ],
    )
    def test_supported_mode_renders_valid_audio(
        self,
        tone_flac: Path,
        tmp_path: Path,
        fmt: str,
        quality: str,
        mode: str,
        codec: str,
    ):
        out = tmp_path / f"out_{fmt}_{mode}"
        _progress, complete, errors = _convert(
            tone_flac.parent, out, fmt, quality=quality, rate_mode=mode
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / f"tone.{fmt}"
        stream, _fmt = _audio_and_format(produced)
        assert stream["codec_name"] == codec
        assert _duration(produced) == pytest.approx(1.5, abs=0.25)

    def test_mp3_vbr_and_cbr_build_different_arguments(self):
        vbr = get_ffmpeg_params(
            "/in/t.flac", "/out/t.mp3", "mp3", quality="high", rate_mode="vbr"
        )
        cbr = get_ffmpeg_params(
            "/in/t.flac", "/out/t.mp3", "mp3", quality="high", rate_mode="cbr"
        )
        assert vbr[vbr.index("-q:a") + 1] == "2"
        assert cbr[cbr.index("-b:a") + 1] == "256k"

    def test_opus_cbr_disables_vbr(self):
        cmd = get_ffmpeg_params(
            "/in/t.flac", "/out/t.opus", "opus", quality="medium", rate_mode="cbr"
        )
        assert cmd[cmd.index("-vbr") + 1] == "off"


# ── Resampler selection ─────────────────────────────────────────────────────


class TestResamplerSelection:
    @pytest.mark.parametrize(
        "engine", [pytest.param("soxr", marks=SOXR_MISSING), "swr"]
    )
    def test_selected_resampler_runs_and_changes_the_rate(
        self, tone_flac: Path, tmp_path: Path, engine: str
    ):
        cmd = get_ffmpeg_params(
            "/in/t.flac",
            "/out/t.wav",
            "wav",
            sample_rate="48000",
            resampler=engine,
        )
        assert any(f"aresample=resampler={engine}" in arg for arg in cmd)
        out = tmp_path / f"out_{engine}"
        _progress, complete, errors = _convert(
            tone_flac.parent,
            out,
            "wav",
            sample_rate="48000",
            resampler=engine,
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "tone.wav"
        stream, _fmt = _audio_and_format(produced)
        assert int(stream["sample_rate"]) == 48000
        assert _duration(produced) == pytest.approx(1.5, abs=0.05)


# ── SPX sample rate ─────────────────────────────────────────────────────────


class TestSpxSampleRate:
    def test_explicit_rate_is_refused_before_the_run(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        _make_tone(in_dir / "tone.flac")
        out = tmp_path / "out"

        _progress, complete, errors = _convert(in_dir, out, "spx", sample_rate="48000")

        assert errors == [
            "SPX accepts only 8, 16 or 32 kHz; choose source as the sample "
            "rate instead."
        ]
        assert complete == []
        assert not out.exists()


# ── Stream copy ─────────────────────────────────────────────────────────────


class TestStreamCopy:
    def test_copy_keeps_packet_md5_and_reports_copy(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        source = _make_mp3(in_dir / "song.mp3")
        out = tmp_path / "out"
        before = _packet_md5(source)

        progress, complete, errors = _convert(in_dir, out, "mp3", copy=True)
        assert errors == []
        assert complete[0]["converted"] == 1
        assert complete[0]["skipped"] == 0
        produced = out / "song.mp3"
        assert _packet_md5(produced) == before
        joined_display = " ".join(item["display_text"] for item in progress)
        joined_logs = " ".join(complete[0]["log_entries"])
        assert "[COPIED]" in joined_display
        assert "Stream copy (no encode)" in joined_logs
        assert "[CONVERTED]" not in joined_display

        cmd = get_ffmpeg_params(str(source), str(produced), "mp3", copy=True)
        assert cmd[cmd.index("-codec:a") + 1] == "copy"
        assert "libmp3lame" not in cmd
        assert "-af" not in cmd

    def test_copy_same_format_in_place_uses_temp_swap(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        source = _make_mp3(in_dir / "song.mp3")
        before = _packet_md5(source)

        _progress, complete, errors = _convert(
            in_dir, in_dir, "mp3", copy=True, overwrite="replace"
        )

        assert errors == []
        assert complete[0]["converted"] == 1
        assert sorted(p.name for p in in_dir.iterdir()) == ["song.mp3"]
        assert _packet_md5(source) == before

    def test_copy_flac_keeps_packet_md5(self, tone_flac: Path, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        source = in_dir / "tone.flac"
        source.write_bytes(tone_flac.read_bytes())
        before = _packet_md5(source)
        out = tmp_path / "out"

        _progress, complete, errors = _convert(in_dir, out, "flac", copy=True)

        assert errors == []
        assert complete[0]["converted"] == 1
        assert _packet_md5(out / "tone.flac") == before

    def test_copy_incompatible_codec_is_skipped_with_reason(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        _make_mp3(in_dir / "song.mp3")
        out = tmp_path / "out"

        progress, complete, errors = _convert(in_dir, out, "m4a", copy=True)

        assert errors == []
        assert complete[0]["converted"] == 0
        assert complete[0]["skipped"] == 1
        assert not (out / "song.m4a").exists()
        display = " ".join(item["display_text"] for item in progress)
        assert "[SKIPPED]" in display
        assert "source codec mp3 cannot be copied into M4A" in display

    def test_copy_refuses_bit_depth_change_in_core(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        _make_wav(in_dir / "track.wav")
        out = tmp_path / "out"

        for dry in (False, True):
            _progress, complete, errors = _convert(
                in_dir, out, "wav", copy=True, bit_depth="16", is_dry_run=dry
            )
            assert errors == ["Stream copy cannot change the bit depth."]
            assert complete == []
            assert not out.exists()


# ── Artwork and tags ────────────────────────────────────────────────────────


class TestArtworkAndTags:
    def test_flac_to_mp3_keeps_cover_standard_and_custom_tags(
        self, rich_flac: tuple[Path, Path, bytes], tmp_path: Path
    ):
        in_dir, _source, cover = rich_flac
        out = tmp_path / "out"
        _progress, complete, errors = _convert(in_dir, out, "mp3")
        assert errors == []
        assert complete[0]["converted"] == 1
        standard, custom, got_cover = _read_mp3(out / "song.mp3")
        assert standard == STANDARD_TAGS
        assert custom == "custom value"
        assert got_cover == cover

    def test_flac_to_m4a_keeps_cover_standard_and_custom_tags(
        self, rich_flac: tuple[Path, Path, bytes], tmp_path: Path
    ):
        in_dir, _source, cover = rich_flac
        out = tmp_path / "out"
        _progress, complete, errors = _convert(in_dir, out, "m4a")
        assert errors == []
        assert complete[0]["converted"] == 1
        standard, custom, got_cover = _read_m4a(out / "song.m4a")
        assert standard == STANDARD_TAGS
        assert custom == "custom value"
        assert got_cover == cover

    def test_flac_copy_to_flac_keeps_cover_standard_and_custom_tags(
        self, rich_flac: tuple[Path, Path, bytes], tmp_path: Path
    ):
        in_dir, _source, cover = rich_flac
        out = tmp_path / "out"
        _progress, complete, errors = _convert(in_dir, out, "flac", copy=True)
        assert errors == []
        assert complete[0]["converted"] == 1
        standard, custom, got_cover = _read_flac(out / "song.flac")
        assert standard == STANDARD_TAGS
        assert custom == "custom value"
        assert got_cover == cover

    def test_mp3_reencode_keeps_cover_standard_and_custom_tags(
        self, rich_flac: tuple[Path, Path, bytes], tmp_path: Path
    ):
        in_dir, _source, cover = rich_flac
        mp3_out = tmp_path / "mp3"
        _progress, complete, errors = _convert(in_dir, mp3_out, "mp3")
        assert errors == []
        assert complete[0]["converted"] == 1

        rerender_out = tmp_path / "mp3_rerender"
        _progress, complete, errors = _convert(
            mp3_out, rerender_out, "mp3", sample_rate="48000", resampler="swr"
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        standard, custom, got_cover = _read_mp3(rerender_out / "song.mp3")
        assert standard == STANDARD_TAGS
        assert custom == "custom value"
        assert got_cover == cover

    def test_m4a_copy_keeps_cover_standard_and_custom_tags(
        self, rich_flac: tuple[Path, Path, bytes], tmp_path: Path
    ):
        in_dir, _source, cover = rich_flac
        m4a_out = tmp_path / "m4a"
        _progress, complete, errors = _convert(in_dir, m4a_out, "m4a")
        assert errors == []
        assert complete[0]["converted"] == 1
        standard, custom, cover = _read_m4a(m4a_out / "song.m4a")
        assert standard == STANDARD_TAGS
        assert custom == "custom value"

        copy_out = tmp_path / "m4a_copy"
        _progress, complete, errors = _convert(m4a_out, copy_out, "m4a", copy=True)
        assert errors == []
        assert complete[0]["converted"] == 1
        standard2, custom2, got_cover = _read_m4a(copy_out / "song.m4a")
        assert standard2 == STANDARD_TAGS
        assert custom2 == "custom value"
        assert got_cover == cover

        encoded_out = tmp_path / "m4a_reencoded"
        _progress, complete, errors = _convert(
            m4a_out, encoded_out, "m4a", sample_rate="48000", resampler="swr"
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        standard3, custom3, got_cover3 = _read_m4a(encoded_out / "song.m4a")
        assert standard3 == STANDARD_TAGS
        assert custom3 == "custom value"
        assert got_cover3 == cover

    @pytest.mark.parametrize("fmt", ALL_OUTPUT_FORMATS)
    def test_cover_art_source_converts_to_every_output_format(
        self,
        rich_flac: tuple[Path, Path, bytes],
        tmp_path: Path,
        fmt: str,
    ):
        in_dir, _source, _cover = rich_flac
        out = tmp_path / f"out_{fmt}"
        # Speex accepts only 8/16/32 kHz; the source rate lets FFmpeg choose one.
        rate = "source" if fmt == "spx" else "48000"
        _progress, complete, errors = _convert(
            in_dir,
            out,
            fmt,
            sample_rate=rate,
            resampler="swr",
            overwrite="replace",
        )
        assert errors == [], fmt
        assert complete[0]["converted"] == 1, fmt
        produced = out / f"song.{output_extension(fmt)}"
        assert produced.is_file(), fmt
        info = _ffprobe(produced, "-show_entries", "stream=codec_type,codec_name")
        types = [stream["codec_type"] for stream in info["streams"]]
        assert "audio" in types, (fmt, types)
        assert _duration(produced) == pytest.approx(1.0, abs=0.25), fmt
        if fmt in ARTWORK_FORMATS:
            assert "video" in types, (fmt, types)
        else:
            assert types == ["audio"], (fmt, types)

    def test_real_video_and_subtitle_streams_are_dropped(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        srt = tmp_path / "subs.srt"
        srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
        source = in_dir / "clip.mp4"
        _ffmpeg(
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=64x64:rate=10",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1:sample_rate=44100",
            "-i",
            str(srt),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-map",
            "2:s",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-c:s",
            "mov_text",
            "-shortest",
            "-y",
            str(source),
        )
        out = tmp_path / "out"
        _progress, complete, errors = _convert(in_dir, out, "mp3", quality="low")
        assert errors == []
        assert complete[0]["converted"] == 1
        produced = out / "clip.mp3"
        info = _ffprobe(produced, "-show_entries", "stream=codec_type")
        assert [stream["codec_type"] for stream in info["streams"]] == ["audio"]
        assert _duration(produced) == pytest.approx(1.0, abs=0.2)


# ── Overwrite rules ─────────────────────────────────────────────────────────


class TestOverwriteRules:
    @staticmethod
    def _source_dir(tmp_path: Path) -> Path:
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        _make_wav(in_dir / "track.wav")
        return in_dir

    def test_replace_overwrites_the_existing_output(self, tmp_path: Path):
        in_dir = self._source_dir(tmp_path)
        out = tmp_path / "out"
        out.mkdir()
        existing = out / "track.flac"
        existing.write_bytes(b"OLD")
        _progress, complete, errors = _convert(in_dir, out, "flac", overwrite="replace")
        assert errors == []
        assert complete[0]["converted"] == 1
        assert complete[0]["skipped"] == 0
        assert existing.read_bytes() != b"OLD"
        _stream, fmt = _audio_and_format(existing)
        assert float(fmt["duration"]) == pytest.approx(1.5, abs=0.1)

    def test_skip_leaves_the_existing_output_untouched(self, tmp_path: Path):
        in_dir = self._source_dir(tmp_path)
        out = tmp_path / "out"
        out.mkdir()
        existing = out / "track.flac"
        existing.write_bytes(b"OLD")
        progress, complete, errors = _convert(in_dir, out, "flac", overwrite="skip")
        assert errors == []
        assert complete[0]["converted"] == 0
        assert complete[0]["skipped"] == 1
        assert existing.read_bytes() == b"OLD"
        display = " ".join(item["display_text"] for item in progress)
        assert "output track.flac exists (overwrite rule: skip)" in display

    def test_rename_picks_the_next_free_name_and_reports_it(self, tmp_path: Path):
        in_dir = self._source_dir(tmp_path)
        out = tmp_path / "out"
        out.mkdir()
        existing = out / "track.flac"
        existing.write_bytes(b"OLD")
        progress, complete, errors = _convert(in_dir, out, "flac", overwrite="rename")
        assert errors == []
        assert complete[0]["converted"] == 1
        assert existing.read_bytes() == b"OLD"
        first = out / "track_1.flac"
        assert first.is_file()
        display = " ".join(item["display_text"] for item in progress)
        assert "track_1.flac" in display
        _stream, fmt = _audio_and_format(first)
        assert float(fmt["duration"]) == pytest.approx(1.5, abs=0.1)

        _progress, complete, errors = _convert(in_dir, out, "flac", overwrite="rename")
        assert errors == []
        assert complete[0]["converted"] == 1
        assert existing.read_bytes() == b"OLD"
        assert first.is_file()
        assert (out / "track_2.flac").is_file()

    def test_rename_gives_two_same_stem_sources_two_names(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        _make_wav(in_dir / "track.wav")
        _make_tone(in_dir / "track.flac")
        out = tmp_path / "out"
        _progress, complete, errors = _convert(in_dir, out, "mp3", overwrite="rename")
        assert errors == []
        assert complete[0]["converted"] == 2
        assert complete[0]["skipped"] == 0
        assert (out / "track.mp3").is_file()
        assert (out / "track_1.mp3").is_file()

    def test_dry_run_previews_rename_and_skip_without_writing(self, tmp_path: Path):
        in_dir = self._source_dir(tmp_path)
        out = tmp_path / "out"
        out.mkdir()
        existing = out / "track.flac"
        existing.write_bytes(b"OLD")

        progress, complete, errors = _convert(
            in_dir, out, "flac", overwrite="rename", is_dry_run=True
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        display = " ".join(item["display_text"] for item in progress)
        assert "[DRY RUN]" in display
        assert "track_1.flac" in display
        assert sorted(p.name for p in out.iterdir()) == ["track.flac"]
        assert existing.read_bytes() == b"OLD"

        progress, complete, errors = _convert(
            in_dir, out, "flac", overwrite="skip", is_dry_run=True
        )
        assert errors == []
        assert complete[0]["skipped"] == 1
        display = " ".join(item["display_text"] for item in progress)
        assert "overwrite rule: skip" in display
        assert sorted(p.name for p in out.iterdir()) == ["track.flac"]
        assert existing.read_bytes() == b"OLD"

    def test_rename_in_place_same_format_keeps_the_original(self, tmp_path: Path):
        in_dir = tmp_path / "in"
        in_dir.mkdir()
        source = _make_tone(in_dir / "track.flac")
        before = _packet_md5(source)
        _progress, complete, errors = _convert(
            in_dir,
            in_dir,
            "flac",
            sample_rate="48000",
            resampler="swr",
            overwrite="rename",
        )
        assert errors == []
        assert complete[0]["converted"] == 1
        assert sorted(p.name for p in in_dir.iterdir()) == [
            "track.flac",
            "track_1.flac",
        ]
        assert _packet_md5(source) == before
        stream, _fmt = _audio_and_format(in_dir / "track_1.flac")
        assert int(stream["sample_rate"]) == 48000
