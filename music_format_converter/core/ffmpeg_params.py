"""
ffmpeg_params.py
Build the FFmpeg command list for a given format/quality combination.

Pure function — no tkinter, no file I/O, no subprocess execution.
The caller is responsible for running the returned command.

Bit-depth reduction and sample-rate conversion both go through FFmpeg's
``aresample`` filter (plan E1, decision D1): TPDF dither on every depth
reduction, and the SoX resampler whenever a rate conversion is requested.

Changed in 2.1.2: ALAC keeps its ``-codec:a alac`` argument; the container is
chosen by the `.m4a` extension the processor now writes
(formats.output_extension), not by a `-f` flag.
Changed in 1.1.0: added the Ogg Speex (.spx) libspeex codec branch.
Changed in 3.4.0: ``QUALITY_PRESETS`` is declared here so the validator, the
window and the Master Driver card offer one list.
Changed in 3.6.0: the preset lists, rate control, resampler choice and stream
copy come from ``encoding_options`` (WP-4).  Attached artwork is kept only for
the formats whose muxer accepts it (``encoding_options.ARTWORK_FORMATS``) with
``-c:v copy -map 0:v? -map -0:V?``; other targets map the audio stream only
(``-vn -map 0:a``), so a cover-art source still converts there.
"""

from .encoding_options import (
    ARTWORK_FORMATS,
    rate_control_args,
    rate_error,
    sample_rate_error,
)
from .encoding_options import (
    BIT_DEPTH_PRESETS as BIT_DEPTH_PRESETS,
)
from .encoding_options import (
    QUALITY_PRESETS as QUALITY_PRESETS,
)
from .encoding_options import (
    RESAMPLER as RESAMPLER,
)
from .encoding_options import (
    RESAMPLERS as RESAMPLERS,
)
from .encoding_options import (
    SAMPLE_RATE_PRESETS as SAMPLE_RATE_PRESETS,
)

# Explicit WAV output-depth overrides. The 'auto' mode (default) derives the
# PCM codec from the probed source properties instead (see _wav_codec).
WAV_DEPTH_CODECS: dict[str, str] = {
    "16": "pcm_s16le",
    "24": "pcm_s24le",
    "32": "pcm_s32le",
    "float": "pcm_f32le",
}

# ── Dither / resampler policy (plan E1, decision D1 option A) ────────────────

DITHER_METHOD: str = "triangular"
"""FFmpeg ``dither_method`` value. ``triangular`` is TPDF — the standard
dither for bit-depth reduction, and the one whose measured output shows a flat
noise floor rather than the correlated quantisation spurs of no dither. The
noise-shaped alternative on this build is ``triangular_hp``; it is one word
away but was not chosen, because D1 specifies TPDF and because its
high-pass-shaped floor makes the artefact signature harder to assert."""

DITHER_TARGET_FORMATS: frozenset[str] = frozenset({"wav", "aiff", "aif"})
"""Output formats whose integer PCM depth this tool selects itself — WAV via
``--bit-depth`` and AIFF via the quality preset. Those are the only targets
where a bit-depth reduction is possible, and therefore the only ones that need
dither. Float targets (``pcm_f32le``/``pcm_f64le``) and same-depth targets were
measured bit-identical with and without the filter."""


def _aresample_filter(
    output_format: str,
    sample_rate: str,
    dither: bool,
    stream_copied: bool,
    resampler: str = RESAMPLER,
) -> str | None:
    """Return the ``aresample`` filter string, or None when none is needed.

    Args:
        output_format: Target format, tested against DITHER_TARGET_FORMATS.
        sample_rate: Target rate; anything other than ``'source'`` (or empty)
            requests a conversion, which selects the quality resampler.
        dither: When False the dither term is omitted, leaving the resampler
            (and, with no rate conversion, no filter at all). This is the
            documented ``--no-dither`` opt-out, which restores the exact
            pre-E1 command line.
        stream_copied: True when the codec is a stream copy. A copied stream
            cannot be filtered, so no filter is emitted.
        resampler: FFmpeg resampler engine (``soxr`` or ``swr``).

    Returns:
        The filter string to pass to ``-af``, or None.
    """
    if stream_copied:
        return None

    parts: list[str] = []
    if sample_rate and sample_rate != "source":
        parts.append(f"resampler={resampler}")
    if dither and output_format in DITHER_TARGET_FORMATS:
        parts.append(f"dither_method={DITHER_METHOD}")
    return "aresample=" + ":".join(parts) if parts else None


def _wav_codec(
    depth: str,
    source_sample_fmt: str | None = None,
    source_bits_per_sample: int = 0,
) -> str:
    """Resolve the WAV PCM codec for a depth request.

    depth is one of '16', '24', '32', 'float' (explicit override) or 'auto'.
    In 'auto' mode the codec is derived from the source's decoded sample
    format and raw bit depth (e.g. 24-bit FLAC decodes to s32 with
    bits_per_raw_sample=24, which maps to pcm_s24le). Unknown/unprobed
    inputs fall back to pcm_s16le (the historical converter behaviour).

    Returns:
        An FFmpeg PCM codec string.
    """
    if depth in WAV_DEPTH_CODECS:
        return WAV_DEPTH_CODECS[depth]

    if depth == "auto":
        fmt = (source_sample_fmt or "").lower()
        if fmt in ("dbl", "dblp"):
            return "pcm_f64le"
        if fmt in ("flt", "fltp"):
            return "pcm_f32le"
        if fmt in ("s64", "s64p"):
            return "pcm_s64le"
        if fmt in ("s32", "s32p"):
            return "pcm_s32le" if source_bits_per_sample == 32 else "pcm_s24le"
        if source_bits_per_sample >= 25:
            return "pcm_s32le"
        if 17 <= source_bits_per_sample <= 24:
            return "pcm_s24le"

    return "pcm_s16le"


def get_ffmpeg_params(
    input_path: str,
    output_path: str,
    output_format: str,
    quality: str = "highest",
    wav_depth: str = "auto",
    source_sample_fmt: str | None = None,
    source_bits_per_sample: int = 0,
    sample_rate: str = "source",
    dither: bool = True,
    resampler: str = RESAMPLER,
    bitrate_kbps: int | None = None,
    rate_mode: str = "auto",
    copy: bool = False,
) -> list[str]:
    """
    Return the FFmpeg command list for converting input_path to
    output_path in the given format at the given quality level.

    Args:
        input_path:           Absolute path to the source audio file.
        output_path:          Absolute path for the converted output file.
        output_format:        Target format string (e.g. 'mp3', 'flac').
        quality:              One of 'highest', 'high', 'medium', 'low'.
        wav_depth:            WAV-only: '16', '24', '32', 'float' override,
                              or 'auto' to preserve the source depth.
        source_sample_fmt:    WAV-only, auto mode: source sample format as
                              reported by ffprobe (e.g. 's32', 'flt').
        source_bits_per_sample: WAV-only, auto mode: source raw bits per
                              sample as reported by ffprobe.
        sample_rate:          Target sample rate: 'source' to keep the
                              original rate, or a numeric string (e.g.
                              '44100', '48000', '96000'); SPX accepts only 'source'.
        dither:               Apply TPDF dither when the target depth is
                              lower than the source. Default True (decision
                              D1 option A); False omits the dither filter.
        resampler:            FFmpeg resampler engine (``soxr`` or ``swr``).
        bitrate_kbps:         Explicit bitrate in kbps for a lossy target, or
                              None for the quality preset.
        rate_mode:            ``auto``, ``vbr`` or ``cbr``; unsupported pairs
                              raise ValueError with a named message.
        copy:                 Remux the audio bitstream as-is (``-c:a copy``)
                              with no encoder and no filter.

    Returns:
        List of strings ready to pass to ``run_secure_subprocess`` (the
        suite's validated subprocess wrapper).
    """
    # Base command — suppress banner, only show errors, overwrite output
    cmd: list[str] = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        input_path,
        "-y",
    ]

    if resampler not in RESAMPLERS:
        raise ValueError(
            f"Invalid resampler '{resampler}'. Choose one of: {', '.join(RESAMPLERS)}."
        )
    if copy:
        if bitrate_kbps is not None or rate_mode != "auto":
            raise ValueError("Stream copy cannot set a bitrate or rate mode.")
        if sample_rate and sample_rate != "source":
            raise ValueError("Stream copy cannot change the sample rate.")
        if wav_depth and wav_depth != "auto":
            raise ValueError("Stream copy cannot change the bit depth.")
    elif bitrate_kbps is not None or rate_mode != "auto":
        problem = rate_error(output_format, bitrate_kbps, rate_mode)
        if problem:
            raise ValueError(problem)

    rate_problem = sample_rate_error(output_format, sample_rate)
    if rate_problem:
        raise ValueError(rate_problem)

    stream_copied = False

    # ── Per-format codec / bitrate settings ───────────────────────────────────

    if copy:
        cmd.extend(["-codec:a", "copy"])
        stream_copied = True

    elif output_format == "mp3":
        cmd.extend(["-codec:a", "libmp3lame"])
        cmd.extend(rate_control_args("mp3", quality, bitrate_kbps, rate_mode))
        cmd.extend(["-id3v2_version", "3"])  # broad compat

    elif output_format == "aac":
        cmd.extend(["-codec:a", "aac"])
        cmd.extend(rate_control_args("aac", quality, bitrate_kbps, rate_mode))
        cmd.extend(["-strict", "experimental"])

    elif output_format in ("m4a", "mp4"):
        cmd.extend(["-codec:a", "aac"])
        cmd.extend(rate_control_args(output_format, quality, bitrate_kbps, rate_mode))
        cmd.extend(["-strict", "experimental"])

    elif output_format == "ogg":
        cmd.extend(["-codec:a", "libvorbis"])
        cmd.extend(rate_control_args("ogg", quality, bitrate_kbps, rate_mode))

    elif output_format == "opus":
        cmd.extend(["-codec:a", "libopus"])
        cmd.extend(rate_control_args("opus", quality, bitrate_kbps, rate_mode))

    elif output_format == "flac":
        cmd.extend(["-codec:a", "flac", "-compression_level", "8"])

    elif output_format == "wav":
        cmd.extend(
            [
                "-codec:a",
                _wav_codec(wav_depth, source_sample_fmt, source_bits_per_sample),
            ]
        )

    elif output_format in ("aiff", "aif"):
        # AIFF is big-endian PCM: pcm_s24be at the best-preset tiers,
        # pcm_s16be otherwise.
        codec = "pcm_s24be" if quality in ("highest", "high") else "pcm_s16be"
        cmd.extend(["-codec:a", codec])

    elif output_format == "alac":
        # ALAC is a codec, not a muxer: the container is chosen by the output
        # file's `.m4a` extension (formats.OUTPUT_EXTENSIONS). Do NOT add
        # `-f alac` here — there is no such muxer, and forcing one would
        # break the MP4 container the extension selects.
        cmd.extend(["-codec:a", "alac"])

    elif output_format == "wma":
        cmd.extend(["-codec:a", "wmav2"])
        cmd.extend(rate_control_args("wma", quality, bitrate_kbps, rate_mode))

    elif output_format == "wv":
        # WavPack is lossless; there is no bitrate/quality tier to set.
        cmd.extend(["-codec:a", "wavpack"])

    elif output_format == "spx":
        # Ogg Speex is a speech codec; quality 8 (~15 kbps) is its top tier.
        cmd.extend(["-codec:a", "libspeex"])
        cmd.extend(rate_control_args("spx", quality, bitrate_kbps, rate_mode))

    else:
        # Passthrough for any unknown/unhandled format. Note: "ape"/"mpc"/
        # "dsf" are deliberately NOT routed here — they are rejected upstream
        # by formats.can_convert()/available_output_formats() before this
        # function is ever called, because FFmpeg has no encoder/muxer for them.
        cmd.extend(["-codec:a", "copy"])
        stream_copied = True

    # ── Dither + resampler quality (plan E1 / decision D1) ───────────────────
    aresample = _aresample_filter(
        output_format, sample_rate, dither, stream_copied, resampler
    )
    if aresample:
        cmd.extend(["-af", aresample])

    # ── Sample rate override ─────────────────────────────────────────────────
    if sample_rate and sample_rate != "source":
        cmd.extend(["-ar", sample_rate])

    # Keep the audio and any embedded attached picture only where the target
    # muxer accepts it; other targets map the audio stream only so a source
    # with cover art still converts.  Real video and subtitles are always
    # dropped, and the tags travel across (WP-4).
    if output_format in ARTWORK_FORMATS:
        cmd.extend(["-c:v", "copy", "-map", "0:a", "-map", "0:v?", "-map", "-0:V?"])
    else:
        cmd.extend(["-vn", "-map", "0:a"])
    cmd.extend(["-map_metadata", "0", "-map_metadata:s:a", "0:s:a"])

    cmd.append(output_path)
    return cmd
