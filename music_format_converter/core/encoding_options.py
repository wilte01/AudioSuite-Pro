"""One encoding option set for every Music Format Converter front end.

Changed in 3.6.0: new module (WP-4 of PLAN_2026-12-17_feature_roadmap.md).
Holds the quality, sample-rate and bit-depth lists that used to live in
``ffmpeg_params``, plus the explicit bitrate, VBR/CBR rate mode, resampler,
stream-copy and overwrite vocabulary.  The CLI, the GUI, the Master Driver
card and ``ffmpeg_params`` all read this one module, so the choices and the
refusal messages cannot drift apart.

Pure module: no tkinter, no file I/O, no subprocess.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Quality presets the converter accepts, in display order.  One list for the
#: validator, the window, the parser and the Master Driver card.
QUALITY_PRESETS: tuple[str, ...] = ("highest", "high", "medium", "low")

# ── Sample-rate presets ──────────────────────────────────────────────────────

SAMPLE_RATE_PRESETS: list[str] = [
    "source",
    "44100",
    "48000",
    "88200",
    "96000",
    "176400",
    "192000",
]

# ── Bit-depth presets (WAV/AIFF output) ─────────────────────────────────────

BIT_DEPTH_PRESETS: list[str] = ["auto", "16", "24", "32", "float"]

# ── Resampler engines ────────────────────────────────────────────────────────

RESAMPLER: str = "soxr"
"""Default FFmpeg ``resampler`` engine (the long-standing behaviour)."""

RESAMPLERS: tuple[str, ...] = ("soxr", "swr")
"""FFmpeg resampler engines this build offers.  FFmpeg 8.0.1's ``aresample``
filter rejects ``resampler=sox`` ("Undefined constant or missing '(' in
'sox'"); only SoXR and the built-in swr are accepted, so those two are the
offered set (WP-4 drift note in the Decision Log)."""

# ── Bitrate control (lossy targets) ──────────────────────────────────────────

RATE_MODES: tuple[str, ...] = ("auto", "vbr", "cbr")

OVERWRITE_RULES: tuple[str, ...] = ("replace", "skip", "rename")

GUI_OVERWRITE_RULES: tuple[str, ...] = ("ask", "replace", "skip", "rename")
"""Overwrite choices the GUI offers.  ``ask`` prompts before a live run when
an output file already exists; the CLI and the Master Driver use
:data:`OVERWRITE_RULES` only."""

_AAC_FORMATS: frozenset[str] = frozenset({"aac", "m4a", "mp4"})
_MP4_FORMATS: frozenset[str] = frozenset({"m4a", "mp4", "alac"})


@dataclass(frozen=True)
class CodecCapability:
    """Which bitrate controls one lossy output format supports.

    Attributes:
        rate_modes: Rate modes the codec honours (subset of ``vbr``/``cbr``).
        explicit_bitrate: True when ``--bitrate`` is honoured by the codec.
        min_bitrate_kbps: Lowest explicit bitrate accepted, in kbps.
        max_bitrate_kbps: Highest explicit bitrate accepted, in kbps.
    """

    rate_modes: frozenset[str]
    explicit_bitrate: bool
    min_bitrate_kbps: int = 0
    max_bitrate_kbps: int = 0


#: Measured against FFmpeg 8.0.1 (WP-4).  Codecs not listed here (lossless
#: targets and unknown names) accept neither an explicit bitrate nor a rate
#: mode.  libvorbis ignores ``-b:a`` and libspeex offers no working CBR tier,
#: so both refuse an explicit bitrate and CBR instead of ignoring the request.
LOSSY_CAPABILITIES: dict[str, CodecCapability] = {
    "mp3": CodecCapability(frozenset({"vbr", "cbr"}), True, 32, 320),
    "aac": CodecCapability(frozenset({"vbr", "cbr"}), True, 32, 512),
    "m4a": CodecCapability(frozenset({"vbr", "cbr"}), True, 32, 512),
    "mp4": CodecCapability(frozenset({"vbr", "cbr"}), True, 32, 512),
    "ogg": CodecCapability(frozenset({"vbr"}), False),
    "opus": CodecCapability(frozenset({"vbr", "cbr"}), True, 16, 510),
    "wma": CodecCapability(frozenset({"cbr"}), True, 32, 512),
    "spx": CodecCapability(frozenset({"vbr"}), False),
}

#: Output formats whose FFmpeg muxer keeps an attached-picture stream with
#: ``-c:v copy -map 0:v?``.  Probed on FFmpeg 8.0.1: MP3, M4A, MP4, ALAC,
#: FLAC and WMA keep the picture; WAV, AIFF/AIF, OGG, Opus, SPX, AAC and WavPack
#: either fail on a video stream or silently drop it, so those targets map the
#: audio stream only (``-vn -map 0:a``) and the audio still converts.
ARTWORK_FORMATS: frozenset[str] = frozenset(
    {"mp3", "m4a", "mp4", "alac", "flac", "wma"}
)

#: Source codec name (ffprobe ``codec_name``) -> target formats that can hold
#: that compressed bitstream unchanged.  A copy with any other pair is refused
#: with a named message instead of letting FFmpeg fail mid-run.
COPY_COMPATIBILITY: dict[str, frozenset[str]] = {
    "mp3": frozenset({"mp3"}),
    "aac": frozenset({"aac", "m4a", "mp4"}),
    "alac": frozenset({"m4a", "mp4"}),
    "flac": frozenset({"flac"}),
    "vorbis": frozenset({"ogg"}),
    "opus": frozenset({"opus"}),
    "wmav2": frozenset({"wma"}),
    "wmapro": frozenset({"wma"}),
    "wavpack": frozenset({"wv"}),
    "speex": frozenset({"spx"}),
    "pcm_s16le": frozenset({"wav"}),
    "pcm_s24le": frozenset({"wav"}),
    "pcm_s32le": frozenset({"wav"}),
    "pcm_s64le": frozenset({"wav"}),
    "pcm_f32le": frozenset({"wav"}),
    "pcm_f64le": frozenset({"wav"}),
    "pcm_u8": frozenset({"wav"}),
    "pcm_s16be": frozenset({"aiff"}),
    "pcm_s24be": frozenset({"aiff"}),
    "pcm_s32be": frozenset({"aiff"}),
}

# Auto-preset command-line fragments.  These keep the shipped command lines
# for each tier byte-for-byte (MP3 highest/high stay VBR V0/V2, medium/low stay
# CBR; AAC stays CBR; OGG stays Vorbis ``-q:a``; Opus keeps codec default VBR;
# WMA stays CBR; SPX stays quality 8).
_MP3_AUTO: dict[str, tuple[str, ...]] = {
    "highest": ("-q:a", "0"),
    "high": ("-q:a", "2"),
    "medium": ("-b:a", "192k"),
    "low": ("-b:a", "128k"),
}
_MP3_VBR: dict[str, str] = {
    "highest": "0",
    "high": "2",
    "medium": "4",
    "low": "6",
}
_MP3_CBR: dict[str, str] = {
    "highest": "320k",
    "high": "256k",
    "medium": "192k",
    "low": "128k",
}
_AAC_VBR: dict[str, str] = {
    "highest": "2",
    "high": "1.5",
    "medium": "1",
    "low": "0.5",
}
_AAC_CBR: dict[str, str] = {
    "highest": "320k",
    "high": "256k",
    "medium": "192k",
    "low": "128k",
}
_OGG_VBR: dict[str, str] = {
    "highest": "10",
    "high": "8",
    "medium": "6",
    "low": "4",
}
_OPUS_BITRATE: dict[str, str] = {
    "highest": "256k",
    "high": "192k",
    "medium": "128k",
    "low": "96k",
}
_WMA_CBR: dict[str, str] = {
    "highest": "320k",
    "high": "256k",
    "medium": "192k",
    "low": "128k",
}


@dataclass(frozen=True)
class EncodingOptions:
    """Every choice that shapes one conversion run.

    One dataclass is built by the CLI, the GUI and the Master Driver and
    passed to the converter core, so all three front ends validate and forward
    the same option set.

    Attributes:
        quality: One of :data:`QUALITY_PRESETS`.
        bitrate_kbps: Explicit bitrate in kbps, or None to use the preset.
        rate_mode: ``auto``, ``vbr`` or ``cbr`` (honoured only where the
            codec supports it; see :data:`LOSSY_CAPABILITIES`).
        resampler: One of :data:`RESAMPLERS`.
        copy: True to remux without re-encoding when the source codec fits
            the target container.
        overwrite: ``replace``, ``skip`` or ``rename``.
        sample_rate: ``source`` or a numeric rate from
            :data:`SAMPLE_RATE_PRESETS`.
        bit_depth: ``auto`` or a WAV depth from :data:`BIT_DEPTH_PRESETS`.
        dither: Apply TPDF dither on a depth reduction.
    """

    quality: str = "highest"
    bitrate_kbps: int | None = None
    rate_mode: str = "auto"
    resampler: str = RESAMPLER
    copy: bool = False
    overwrite: str = "replace"
    sample_rate: str = "source"
    bit_depth: str = "auto"
    dither: bool = True


def parse_bitrate(value: object) -> int | None:
    """Parse an explicit bitrate field into kbps, or None when blank.

    Args:
        value: A number, a numeric string, or None/empty text.

    Returns:
        The bitrate in kbps, or None when no bitrate was given.

    Raises:
        ValueError: The value is not a whole number.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Bitrate must be a whole number of kbps, got '{value}'.")
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(
            f"Bitrate must be a whole number of kbps, got '{text}'."
        ) from exc


def rate_error(
    output_format: str,
    bitrate_kbps: int | None,
    rate_mode: str,
) -> str | None:
    """Return the refusal message for a bitrate request, or None if valid.

    Args:
        output_format: Target format name (lowercase, no dot).
        bitrate_kbps: Explicit bitrate in kbps, or None.
        rate_mode: Requested rate mode.

    Returns:
        A named error message, or None when the combination is supported.
    """
    fmt = output_format.lower().strip().lstrip(".")
    mode = rate_mode.lower().strip() if rate_mode else "auto"
    if mode not in RATE_MODES:
        return (
            f"Invalid rate mode '{rate_mode}'. Choose one of: {', '.join(RATE_MODES)}."
        )
    capability = LOSSY_CAPABILITIES.get(fmt)
    if capability is None:
        if bitrate_kbps is not None:
            return (
                f"{fmt.upper() or 'This target'} does not accept an explicit "
                "bitrate; use a quality preset."
            )
        if mode != "auto":
            return f"{mode.upper()} is only available for lossy formats."
        return None
    if mode != "auto" and mode not in capability.rate_modes:
        return f"{fmt.upper()} does not support {mode.upper()}; choose auto instead."
    if bitrate_kbps is not None:
        if not capability.explicit_bitrate:
            return (
                f"{fmt.upper()} does not accept an explicit bitrate; "
                "use a quality preset."
            )
        if mode == "vbr" and fmt != "opus":
            return (
                f"{fmt.upper()} does not accept a bitrate with VBR; choose CBR or auto."
            )
        if bitrate_kbps <= 0:
            return "Bitrate must be a positive number of kbps."
        if not (
            capability.min_bitrate_kbps <= bitrate_kbps <= capability.max_bitrate_kbps
        ):
            return (
                f"Bitrate must be between {capability.min_bitrate_kbps} and "
                f"{capability.max_bitrate_kbps} kbps for {fmt.upper()}."
            )
    return None


def sample_rate_error(output_format: str, sample_rate: str) -> str | None:
    """Return the refusal message for a sample-rate request, or None if valid.

    libspeex accepts only 8, 16 or 32 kHz, while every converter sample-rate
    preset is 44.1 kHz or higher.  An SPX target therefore keeps ``source``
    and lets FFmpeg choose a rate the encoder supports.

    Args:
        output_format: Target format name (lowercase, no dot).
        sample_rate: ``source`` or a numeric rate preset.

    Returns:
        A named error message, or None when the combination is supported.
    """
    fmt = output_format.lower().strip().lstrip(".")
    if fmt == "spx" and sample_rate not in ("", "source"):
        return (
            "SPX accepts only 8, 16 or 32 kHz; choose source as the sample "
            "rate instead."
        )
    return None


def validation_errors(
    options: EncodingOptions,
    output_format: str,
) -> list[str]:
    """Return every named error for *options* aimed at *output_format*.

    Args:
        options: The option set to check.
        output_format: Target format name; empty skips target-specific checks.

    Returns:
        A list of messages; empty when the options are valid.
    """
    errors: list[str] = []
    if options.quality not in QUALITY_PRESETS:
        errors.append(f"Invalid quality preset '{options.quality}'.")
    if options.sample_rate not in SAMPLE_RATE_PRESETS:
        errors.append(f"Invalid sample rate preset '{options.sample_rate}'.")
    if options.bit_depth not in BIT_DEPTH_PRESETS:
        errors.append(f"Invalid bit depth preset '{options.bit_depth}'.")
    if options.resampler not in RESAMPLERS:
        errors.append(
            f"Invalid resampler '{options.resampler}'. "
            f"Choose one of: {', '.join(RESAMPLERS)}."
        )
    if options.overwrite not in OVERWRITE_RULES:
        errors.append(
            f"Invalid overwrite rule '{options.overwrite}'. "
            f"Choose one of: {', '.join(OVERWRITE_RULES)}."
        )
    fmt = output_format.lower().strip().lstrip(".")
    if options.copy:
        if options.bitrate_kbps is not None or options.rate_mode != "auto":
            errors.append("Stream copy cannot set a bitrate or rate mode.")
        if options.rate_mode not in RATE_MODES:
            errors.append(
                f"Invalid rate mode '{options.rate_mode}'. "
                f"Choose one of: {', '.join(RATE_MODES)}."
            )
        if options.sample_rate not in ("", "source"):
            errors.append("Stream copy cannot change the sample rate.")
        if options.bit_depth not in ("", "auto"):
            errors.append("Stream copy cannot change the bit depth.")
    elif fmt:
        message = rate_error(fmt, options.bitrate_kbps, options.rate_mode)
        if message:
            errors.append(message)
        rate_problem = sample_rate_error(fmt, options.sample_rate)
        if rate_problem:
            errors.append(rate_problem)
    elif options.rate_mode not in RATE_MODES:
        errors.append(
            f"Invalid rate mode '{options.rate_mode}'. "
            f"Choose one of: {', '.join(RATE_MODES)}."
        )
    return errors


def rate_control_args(
    output_format: str,
    quality: str,
    bitrate_kbps: int | None = None,
    rate_mode: str = "auto",
) -> tuple[str, ...]:
    """Return the FFmpeg bitrate/quality arguments for one lossy target.

    Args:
        output_format: Target format name.
        quality: Quality preset tier.
        bitrate_kbps: Explicit bitrate in kbps, or None for the preset.
        rate_mode: ``auto``, ``vbr`` or ``cbr``.

    Returns:
        The argument fragment; empty for a lossless target.

    Raises:
        ValueError: The format/bitrate/rate-mode combination is unsupported.
    """
    fmt = output_format.lower().strip().lstrip(".")
    message = rate_error(fmt, bitrate_kbps, rate_mode)
    if message:
        raise ValueError(message)
    if fmt not in LOSSY_CAPABILITIES:
        return ()
    tier = quality if quality in QUALITY_PRESETS else "medium"
    mode = rate_mode or "auto"
    if bitrate_kbps is not None:
        args = ["-b:a", f"{bitrate_kbps}k"]
        if fmt == "opus" and mode == "vbr":
            args += ["-vbr", "on"]
        elif fmt == "opus" and mode == "cbr":
            args += ["-vbr", "off"]
        return tuple(args)
    if mode == "vbr":
        if fmt == "mp3":
            return ("-q:a", _MP3_VBR[tier])
        if fmt in _AAC_FORMATS:
            return ("-q:a", _AAC_VBR[tier])
        if fmt == "ogg":
            return ("-q:a", _OGG_VBR[tier])
        if fmt == "opus":
            return ("-b:a", _OPUS_BITRATE[tier], "-vbr", "on")
        if fmt == "spx":
            return ("-q:a", "8")
    if mode == "cbr":
        if fmt == "mp3":
            return ("-b:a", _MP3_CBR[tier])
        if fmt in _AAC_FORMATS:
            return ("-b:a", _AAC_CBR[tier])
        if fmt == "opus":
            return ("-b:a", _OPUS_BITRATE[tier], "-vbr", "off")
        if fmt == "wma":
            return ("-b:a", _WMA_CBR[tier])
    if fmt == "mp3":
        return _MP3_AUTO[tier]
    if fmt in _AAC_FORMATS:
        return ("-b:a", _AAC_CBR[tier])
    if fmt == "ogg":
        return ("-q:a", _OGG_VBR[tier])
    if fmt == "opus":
        return ("-b:a", _OPUS_BITRATE[tier])
    if fmt == "wma":
        return ("-b:a", _WMA_CBR[tier])
    return ("-q:a", "8")


def copy_codec_allowed(output_format: str, source_codec: str) -> bool:
    """Return True when *source_codec* can be stream-copied into *output_format*.

    Args:
        output_format: Target format name (``m4a``, ``aiff``, ...).
        source_codec: Codec name reported by FFmpeg for the source stream.

    Returns:
        True when the target container holds that codec unchanged.
    """
    fmt = output_format.lower().strip().lstrip(".")
    if fmt == "aif":
        fmt = "aiff"
    if fmt == "alac":
        # ALAC is written into an M4A container (formats.OUTPUT_EXTENSIONS).
        fmt = "m4a"
    codec = source_codec.lower().strip()
    return fmt in COPY_COMPATIBILITY.get(codec, frozenset())


def is_mp4_output(output_format: str) -> bool:
    """Return True when *output_format* writes MP4-style atoms."""
    return output_format.lower().strip().lstrip(".") in _MP4_FORMATS
