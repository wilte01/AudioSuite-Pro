# Changed in 2.7.0: the blind-``except`` boundary is named for the BLE001 triage.
"""
file_processor.py
Per-file conversion worker orchestrated via BaseFileProcessor.process_batch.
Changed in 3.1.0: :func:`_refuse_channel_loss` skips a source whose
target container carries fewer channels than it has (``.mp3``/``.spx``)
before any output is written, reporting ``[SKIPPED]`` rather than folding
5.1 silently (F-S6).

No tkinter imports. All UI interaction via injected callbacks.

Changed in 2.1.2: the output file name uses the format's container extension
(formats.output_extension), so ALAC is written as `song.m4a` instead of
`song.alac` — FFmpeg could not select a muxer for the latter and failed
with "Error initializing the muxer" on every file.
Changed in 2.6.0: a same-format job is converted when the run explicitly asks
for a new WAV bit depth or sample rate; when the output folder is the input
folder the render goes to a temporary file and is swapped in atomically, so
FFmpeg never reads and writes the same path (D142).
Changed in 1.0.1: two same-stem sources with different extensions in one
folder (e.g. song.flac + song.wav) both target song.<ext>; only the first
is converted and the collision is reported as a skip instead of silently
overwriting the first output. Also in 1.0.1: the source delete records its
undo snapshot *before* removing the file, so a snapshot failure aborts the
delete rather than losing the original.
Changed in 2.9.0: its display/log lines use ``->`` instead of a Unicode
arrow, which a cp1252 console prints as a literal ``\u2192``, including the
conversion arrows inside the log line itself.
Changed in 3.6.0: adds explicit bitrate, VBR/CBR mode, resampler choice,
stream copy (with a codec/container compatibility refusal), overwrite rules
(``replace``/``skip``/``rename``) and a mutagen post-pass that restores the
custom tags FFmpeg's MP4 muxer drops (WP-4).
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import subprocess
import threading
import time
from collections.abc import Callable
from queue import Queue
from typing import Any

from audio_suite_shared.audio_formats import (
    FORMAT_MATRIX,
    ensure_target_channel_capacity,
)
from audio_suite_shared.audio_probe import probe_stream
from audio_suite_shared.batch_undo import (
    get_active_batch_id,
    record_audio_overwrite_snapshot,
    record_file_delete_snapshot,
    use_batch,
)
from audio_suite_shared.constants import WORKER_TIMEOUT_SECS
from audio_suite_shared.error_recovery import RecoveryAction, get_recovery_action
from audio_suite_shared.exceptions import (
    AudioExternalToolError,
    AudioFormatError,
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.file_processor_base import BaseFileProcessor
from audio_suite_shared.lossless_gain import apply_track_gain
from audio_suite_shared.secure_subprocess import (
    SubprocessSecurityError,
    run_secure_subprocess,
)
from audio_suite_shared.suite_config import load_value
from audio_suite_shared.thread_safe_slot_var import ThreadSafeSlotVar

from .encoding_options import (
    OVERWRITE_RULES,
    RESAMPLER,
    EncodingOptions,
    copy_codec_allowed,
    is_mp4_output,
    validation_errors,
)
from .ffmpeg_params import WAV_DEPTH_CODECS, get_ffmpeg_params
from .formats import (
    LOSSLESS_FORMATS,
    can_convert,
    detect_format,
    discover_input_files,
    output_extension,
    rerender_requested,
)

logger = logging.getLogger(__name__)


def _claim_output_path(
    output_path: str,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> bool:
    """Reserve *output_path* for this run, atomically.

    Two same-stem sources with different extensions in one folder (e.g.
    ``song.flac`` and ``song.wav``) map to the same output path.  Only the
    first worker to claim it may convert; later workers skip so a completed
    conversion is never overwritten.  ``produced_outputs is None`` disables
    the guard, preserving the single-call API.

    Returns:
        True when the caller owns *output_path*; False when another worker
        already claimed it in this run.
    """
    if produced_outputs is None:
        return True
    with lock:
        if output_path in produced_outputs:
            return False
        produced_outputs.add(output_path)
        return True


def _release_output_path(
    output_path: str | None,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> None:
    """Release a claim from :func:`_claim_output_path` after a failed convert."""
    if produced_outputs is None or output_path is None:
        return
    with lock:
        produced_outputs.discard(output_path)


class MusicFormatConverterProcessor(BaseFileProcessor):
    def __init__(self) -> None:
        super().__init__(operation_type="format_conversion")


def _probe_wav_source(input_path: str) -> tuple[str | None, int]:
    """Return ``(sample_fmt, bits_per_raw_sample)`` for the source audio.

    Uses ffprobe; failure or absent audio stream yields ``(None, 0)``.

    Returns:
        Sample format string and raw bit depth, or ``(None, 0)`` on failure.
    """
    try:
        probe = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=sample_fmt,bits_per_raw_sample",
                "-of",
                "json",
                input_path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, ValueError, SubprocessSecurityError, subprocess.TimeoutExpired):
        return None, 0

    if probe.returncode != 0:
        return None, 0

    try:
        stream = json.loads(probe.stdout)["streams"][0]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None, 0

    sample_fmt = stream.get("sample_fmt") or None
    try:
        bits = int(stream.get("bits_per_raw_sample") or 0)
    except (TypeError, ValueError):
        bits = 0
    return sample_fmt, bits


_MP4_STANDARD_TAGS: frozenset[str] = frozenset(
    {
        "title",
        "artist",
        "album",
        "album_artist",
        "date",
        "genre",
        "track",
        "disc",
        "comment",
        "composer",
        "copyright",
        "lyrics",
        "description",
        "encoder",
        "encoded_by",
        "publisher",
        "grouping",
        "bpm",
        "isrc",
        "compilation",
        "language",
        "lyricist",
        "conductor",
        "major_brand",
        "minor_version",
        "compatible_brands",
    }
)
"""Format tags FFmpeg's MP4 muxer already writes as standard atoms or
container fields.  Anything else from a non-MP4 source is a custom tag and
is restored as an iTunes freeform atom after conversion."""


def _probe_audio_codec(input_path: str) -> str | None:
    """Return the first audio stream's codec name, or None when unreadable."""
    try:
        probe = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_name",
                "-of",
                "json",
                input_path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, ValueError, SubprocessSecurityError, subprocess.TimeoutExpired):
        return None
    if probe.returncode != 0:
        return None
    try:
        stream = json.loads(probe.stdout)["streams"][0]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None
    codec = stream.get("codec_name")
    return codec.lower() if isinstance(codec, str) and codec else None


def _probe_format_tags(input_path: str) -> dict[str, str]:
    """Return the container-level format tags reported by ffprobe."""
    try:
        probe = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "error",
                "-show_entries",
                "format_tags",
                "-of",
                "json",
                input_path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, ValueError, SubprocessSecurityError, subprocess.TimeoutExpired):
        return {}
    if probe.returncode != 0:
        return {}
    try:
        tags = json.loads(probe.stdout).get("format", {}).get("tags", {})
    except (json.JSONDecodeError, AttributeError):
        return {}
    if not isinstance(tags, dict):
        return {}
    return {
        str(key): str(value)
        for key, value in tags.items()
        if isinstance(value, (str, int, float))
    }


def _copy_custom_tags_to_m4a(
    source_path: str, target_path: str, source_format: str
) -> int:
    """Restore custom tags the MP4 muxer dropped onto an MP4-family output.

    FFmpeg's mov muxer keeps standard atoms and cover art but drops freeform
    ``----:`` atoms and unknown tags.  For an MP4-family source the freeform
    atoms are copied verbatim; for any other source, tags that are not
    standard MP4 fields are written as ``----:com.apple.iTunes:<name>``
    freeform atoms.  Best effort: a failure logs a warning and leaves the
    converted file in place.

    Returns:
        Number of custom tags written.
    """
    try:
        from mutagen.mp4 import MP4, MP4FreeForm
    except ImportError:  # pragma: no cover - mutagen is a core dependency
        return 0
    try:
        if source_format in ("m4a", "mp4", "alac"):
            source_tags: dict[str, Any] = MP4(source_path).tags or {}
            custom: dict[str, list[Any]] = {
                key: list(values)
                for key, values in source_tags.items()
                if key.startswith("----:") and values
            }
        else:
            probed_tags = _probe_format_tags(source_path)
            custom = {
                f"----:com.apple.iTunes:{key}": [MP4FreeForm(value.encode("utf-8"))]
                for key, value in probed_tags.items()
                if key.lower() not in _MP4_STANDARD_TAGS
            }
        if not custom:
            return 0
        target = MP4(target_path)
        if target.tags is None:
            target.add_tags()
        target_tags = target.tags
        if target_tags is None:  # pragma: no cover - add_tags creates them
            return 0
        for key, values in custom.items():
            target_tags[key] = values
        target.save()
        return len(custom)
    except Exception as exc:  # noqa: BLE001 - best-effort tag post-pass
        logger.warning("Could not copy custom tags to %s: %s", target_path, exc)
        return 0


def _wav_params_for(
    input_path: str, input_format: str, output_format: str, bit_depth: str = "auto"
) -> dict[str, Any]:
    """Build the extra ``get_ffmpeg_params`` kwargs for WAV output.

    Resolution order:
        1. An explicit ``bit_depth`` override ('16'/'24'/'32'/'float')
           wins unconditionally.
        2. Otherwise the shared config override from the ``wav_bit_depth``
           key wins next.  This applies to the default ``'auto'`` too: an
           ``'auto'`` caller still honours a configured depth (the legacy
           behaviour pinned by ``test_wav_params_auto_still_reads_config_override``).
        3. Lossy sources have no meaningful source depth, so they keep the
           historical 16-bit WAV behaviour (no probe).
        4. Lossless sources are probed so the WAV keeps the source depth
           (e.g. 24-bit FLAC -> pcm_s24le). Probe failure falls back to 16-bit.

    Returns:
        Keyword arguments to pass to ``get_ffmpeg_params``.
    """
    if output_format != "wav":
        return {}

    if bit_depth in WAV_DEPTH_CODECS:
        return {"wav_depth": bit_depth}

    override = load_value("wav_bit_depth", "auto")
    if override in WAV_DEPTH_CODECS:
        return {"wav_depth": override}

    if input_format in LOSSLESS_FORMATS:
        sample_fmt, bits = _probe_wav_source(input_path)
        if sample_fmt:
            return {
                "wav_depth": "auto",
                "source_sample_fmt": sample_fmt,
                "source_bits_per_sample": bits,
            }
    return {}


# ── Lossless-gain helper ──────────────────────────────────────────────────────

_NORMALIZE_TOLERANCE_DB: float = 0.5
"""Gain adjustments smaller than this (in dB) are skipped as inaudible."""


def _measure_lufs(file_path: str) -> float | None:
    """Measure integrated loudness (LUFS) of *file_path* via FFmpeg loudnorm.

    Returns:
        The integrated loudness in LUFS, or ``None`` if measurement failed.
    """
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        file_path,
        "-af",
        "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    result = run_secure_subprocess(
        cmd[0],
        cmd[1:],
        capture_output=True,
        timeout=120,
        check=False,
    )
    # The loudnorm JSON block is the last {...} on stderr.
    json_blocks = re.findall(r"\{[^{}]*\}", result.stderr)
    if not json_blocks:
        return None
    try:
        data = json.loads(json_blocks[-1])
        val = float(data.get("input_i", "nan"))
    except (json.JSONDecodeError, ValueError, KeyError):
        return None
    return None if math.isinf(val) or math.isnan(val) else val


def _dry_run_report(
    filename: str,
    output_name: str,
    input_format: str,
    output_format: str,
    input_size: float,
    lossy_formats: list[str],
    delete_original: bool,
    normalize_mp3: bool,
    target_lufs: float,
    slot_vars: list[ThreadSafeSlotVar],
    slot_idx: int,
    lock: threading.Lock,
    on_progress: Callable[..., Any],
    copy: bool = False,
) -> None:
    """Build and report the dry-run preview strings."""
    slot_vars[slot_idx].set(f"Simulating: {filename[:25]}...")
    output_size = (
        input_size * 3.5 if output_format not in lossy_formats else input_size * 0.8
    )
    display = (
        f"[DRY RUN] {filename} -> {output_name} "
        f"(est. {input_size:.1f}MB -> {output_size:.1f}MB)"
    )
    log = (
        f"[DRY RUN] {filename} | "
        f"{input_format.upper()} -> {output_format.upper()} | "
        f"Est. Size: {input_size:.2f}MB -> {output_size:.2f}MB"
    )
    if copy:
        display += " [COPY]"
        log += " | Stream copy (no encode)"
    if delete_original:
        display += " [WOULD DELETE ORIGINAL]"
        log += " | Would delete original"
    if normalize_mp3 and output_format == "mp3":
        display += " [WOULD NORMALIZE MP3]"
        log += f" | Would normalize to {target_lufs:.1f} LUFS"
    with lock:
        on_progress(
            n_converted=1,
            n_skipped=0,
            n_errors=0,
            display_text=display,
            log_text=log + "\n",
        )


def _refuse_channel_loss(input_path: str, output_format: str) -> None:
    """Refuse a target that cannot carry the source's channel count.

    The limit is a format-matrix property, so a 5.1 source aimed at MP3 fails
    here with a reason instead of reaching libmp3lame, which would either
    refuse deep inside FFmpeg or downmix in silence.

    Args:
        input_path: The source file.
        output_format: The target format name (``mp3``, ``flac``).

    Raises:
        AudioFormatError: The target's ``max_channels`` is below the source's.
    """
    ext = output_format if output_format.startswith(".") else f".{output_format}"
    capability = FORMAT_MATRIX.get(ext.lower())
    if capability is None or capability.max_channels is None:
        # An unconstrained target costs no probe: most conversions never reach
        # a container that declares a channel limit.
        return
    stream = probe_stream(input_path)
    ensure_target_channel_capacity(stream.channels, output_format, path=input_path)


def _emit_skip(
    filename: str,
    reason: str,
    lock: threading.Lock,
    on_progress: Callable[..., Any],
) -> None:
    """Report one file as skipped with *reason*."""
    display = f"[SKIPPED] {filename} - {reason}"
    with lock:
        on_progress(
            n_converted=0,
            n_skipped=1,
            n_errors=0,
            display_text=display,
            log_text=display + "\n",
        )


def _next_free_output_name(
    output_dir: str,
    base_name: str,
    extension: str,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> tuple[str, str]:
    """Pick the next free output name and optionally claim it atomically.

    With *produced_outputs* set, the chosen path is added to the set under
    *lock* before returning, so two workers cannot pick the same ``_1`` name.

    Returns:
        ``(output_name, output_path)`` for the first free name (``base.ext``,
        then ``base_1.ext``, ``base_2.ext``, ...).
    """
    counter = 0
    while True:
        output_name = (
            f"{base_name}.{extension}"
            if counter == 0
            else f"{base_name}_{counter}.{extension}"
        )
        output_path = os.path.join(output_dir, output_name)
        if produced_outputs is None:
            if not os.path.exists(output_path):
                return output_name, output_path
        else:
            with lock:
                if output_path not in produced_outputs and not os.path.exists(
                    output_path
                ):
                    produced_outputs.add(output_path)
                    return output_name, output_path
        counter += 1


def _convert_and_verify(
    input_path: str,
    output_path: str,
    output_format: str,
    quality: str,
    sample_rate: str,
    dither: bool,
    bit_depth: str,
    input_format: str,
    base_name: str,
    processor: MusicFormatConverterProcessor | None,
    slot_vars: list[ThreadSafeSlotVar],
    slot_idx: int,
    bitrate_kbps: int | None = None,
    rate_mode: str = "auto",
    resampler: str = RESAMPLER,
    copy: bool = False,
) -> float:
    """Run ffmpeg conversion and return the output file size in MB."""
    output_subdir = os.path.dirname(output_path)
    if output_subdir:
        os.makedirs(output_subdir, exist_ok=True)

    verb = "Copying" if copy else "Converting"
    slot_vars[slot_idx].set(f"{verb}: {base_name[:25]}...")
    wav_kwargs = (
        {}
        if copy
        else _wav_params_for(input_path, input_format, output_format, bit_depth)
    )
    cmd = get_ffmpeg_params(
        input_path,
        output_path,
        output_format,
        quality,
        sample_rate=sample_rate,
        dither=dither,
        resampler=resampler,
        bitrate_kbps=bitrate_kbps,
        rate_mode=rate_mode,
        copy=copy,
        **wav_kwargs,
    )

    def _run_ffmpeg() -> subprocess.CompletedProcess[str]:
        return run_secure_subprocess(
            cmd[0],
            cmd[1:],
            capture_output=True,
            timeout=WORKER_TIMEOUT_SECS,
            check=False,
        )

    if processor:
        result = processor.run_with_retry(
            _run_ffmpeg,
            max_retries=3,
            label=f"convert_{base_name}",
        )
    else:
        result = _run_ffmpeg()

    if result.returncode != 0 or not os.path.exists(output_path):
        error_lines = [
            line
            for line in result.stderr.split("\n")
            if any(kw in line.lower() for kw in ("error", "invalid", "failed"))
        ]
        err_msg = error_lines[0] if error_lines else result.stderr[-200:]
        raise AudioExternalToolError(f"Conversion failed: {err_msg}", tool="ffmpeg")

    if is_mp4_output(output_format):
        _copy_custom_tags_to_m4a(input_path, output_path, input_format)

    return os.path.getsize(output_path) / (1024 * 1024)


def _apply_post_gain(
    output_path: str,
    normalize_mp3: bool,
    output_format: str,
    target_lufs: float,
) -> str:
    """Apply MP3 loudness normalisation and return the gain status string."""
    if not (normalize_mp3 and output_format == "mp3"):
        return ""
    try:
        measured = _measure_lufs(output_path)
        if measured is None:
            return " [GAIN FAILED: measurement unavailable]"
        gain_needed = target_lufs - measured
        if abs(gain_needed) <= _NORMALIZE_TOLERANCE_DB:
            return f" [ALREADY AT {measured:.1f} LUFS]"
        apply_track_gain(output_path, gain_needed)
        return f" [GAIN APPLIED: {gain_needed:+.2f} dB]"
    except (AudioFormatError, OSError, SubprocessSecurityError) as exc:
        mapped = map_to_audio_error(exc)
        logger.warning(
            "Lossless-gain failed after conversion: %s", mapped, exc_info=True
        )
        return f" [GAIN FAILED: {user_message_for(mapped)[:30]}]"


def _delete_original(
    input_path: str,
    output_path: str,
    delete_original: bool,
) -> tuple[bool, str]:
    """Delete the source file after successful conversion.

    The undo snapshot is recorded *before* the source is removed: if the
    snapshot cannot be persisted the file is still on disk (the delete is
    reported as failed) rather than gone with no way to undo it.

    Returns ``(deleted, status_string)``.
    """
    if not (delete_original and os.path.exists(output_path)):
        return False, ""
    try:
        with open(input_path, "rb") as fh:
            original_bytes = fh.read()
        # Snapshot first: a snapshot failure must abort the delete, not
        # follow it, so the source stays recoverable.
        record_file_delete_snapshot(input_path, original_bytes)
        os.remove(input_path)
        return True, " [ORIGINAL DELETED]"
    except Exception as exc:  # noqa: BLE001 - delete failure is reported
        mapped = map_to_audio_error(exc)
        logger.warning("Delete failed during conversion: %s", mapped, exc_info=True)
        return False, f" [DELETE FAILED: {user_message_for(mapped)[:30]}]"


def process_single_file(
    filename: str,
    input_dir: str,
    output_dir: str,
    output_format: str,
    quality: str,
    delete_original: bool,
    is_dry_run: bool,
    lossy_formats: list[str],
    slot_vars: list[ThreadSafeSlotVar],
    slot_queue: Queue[Any],
    lock: threading.Lock,
    on_progress: Callable[..., Any],
    processor: MusicFormatConverterProcessor | None = None,
    sample_rate: str = "source",
    bit_depth: str = "auto",
    normalize_mp3: bool = False,
    target_lufs: float = -16.0,
    dither: bool = True,
    produced_outputs: set[str] | None = None,
    bitrate_kbps: int | None = None,
    rate_mode: str = "auto",
    resampler: str = RESAMPLER,
    copy: bool = False,
    overwrite: str = "replace",
) -> None:
    """Acquire a slot, convert one audio file, release the slot.

    When *produced_outputs* is supplied (a live batch), the computed output
    path is claimed before conversion: a second source resolving to the same
    path is skipped rather than overwriting the first output.
    """
    slot_idx = slot_queue.get()
    input_path = os.path.join(input_dir, filename)
    claimed_output: str | None = None
    temp_output: str | None = None
    in_place = False

    try:
        input_format = detect_format(filename)
        if not input_format:
            raise AudioFormatError("Unsupported or unknown format")

        slot_vars[slot_idx].set(f"Checking: {filename[:25]}...")

        if overwrite not in OVERWRITE_RULES:
            raise ValueError(
                f"Invalid overwrite rule '{overwrite}'. "
                f"Choose one of: {', '.join(OVERWRITE_RULES)}."
            )

        re_render = rerender_requested(output_format, sample_rate, bit_depth)
        ok, reason = can_convert(
            input_format, output_format, allow_same_format=re_render or copy
        )
        if not ok:
            if input_format == output_format:
                reason += " - choose a bit depth or sample rate to re-encode"
            _emit_skip(filename, reason, lock, on_progress)
            return

        try:
            _refuse_channel_loss(input_path, output_format)
        except AudioFormatError as exc:
            # A refusal, not a failure: the file itself is fine, the target
            # cannot hold it.  Reported as a skip so the batch completes.
            _emit_skip(filename, exc.message, lock, on_progress)
            return

        if copy:
            source_codec = _probe_audio_codec(input_path)
            if not source_codec:
                _emit_skip(
                    filename,
                    "could not read the source codec for stream copy",
                    lock,
                    on_progress,
                )
                return
            if not copy_codec_allowed(output_format, source_codec):
                _emit_skip(
                    filename,
                    f"source codec {source_codec} cannot be copied into "
                    f"{output_format.upper()}; disable Stream Copy to re-encode",
                    lock,
                    on_progress,
                )
                return

        base_name = os.path.splitext(filename)[0]
        # The extension is the format's *container* extension, not its name:
        # FFmpeg picks the muxer from the extension, so ALAC must be written
        # as `.m4a` (formats.OUTPUT_EXTENSIONS).
        extension = output_extension(output_format)
        output_name = f"{base_name}.{extension}"
        output_path = os.path.join(output_dir, output_name)

        if overwrite == "skip" and os.path.exists(output_path):
            _emit_skip(
                filename,
                f"output {output_name} exists (overwrite rule: skip)",
                lock,
                on_progress,
            )
            return

        if overwrite == "rename":
            output_name, output_path = _next_free_output_name(
                output_dir,
                base_name,
                extension,
                None if is_dry_run else produced_outputs,
                lock,
            )
            if not is_dry_run:
                claimed_output = output_path

        # The output directory defaults to the input directory, so a
        # same-format render (or remux) would otherwise resolve to the source
        # path.  FFmpeg refuses to read and write one path, so the render
        # lands in a sibling temporary file and is swapped in atomically below.
        in_place = (re_render or copy) and os.path.abspath(
            output_path
        ) == os.path.abspath(input_path)
        target_path = output_path
        if in_place:
            stem, ext = os.path.splitext(output_path)
            temp_output = f"{stem}.tmp-{os.getpid()}-{threading.get_ident()}{ext}"
            target_path = temp_output
        input_size = os.path.getsize(input_path) / (1024 * 1024)

        if is_dry_run:
            _dry_run_report(
                filename,
                output_name,
                input_format,
                output_format,
                input_size,
                lossy_formats,
                delete_original,
                normalize_mp3,
                target_lufs,
                slot_vars,
                slot_idx,
                lock,
                on_progress,
                copy=copy,
            )
            return

        if overwrite != "rename":
            if not _claim_output_path(output_path, produced_outputs, lock):
                _emit_skip(
                    filename,
                    f"output {output_name} already produced from another "
                    "source in this run",
                    lock,
                    on_progress,
                )
                return
            claimed_output = output_path

        output_size = _convert_and_verify(
            input_path,
            target_path,
            output_format,
            quality,
            sample_rate,
            dither,
            bit_depth,
            input_format,
            base_name,
            processor,
            slot_vars,
            slot_idx,
            bitrate_kbps=bitrate_kbps,
            rate_mode=rate_mode,
            resampler=resampler,
            copy=copy,
        )

        gain_status = _apply_post_gain(
            target_path,
            normalize_mp3,
            output_format,
            target_lufs,
        )

        if in_place:
            # Snapshot the pre-run bytes while the source is still untouched,
            # then replace it atomically.  The temporary file is a complete
            # render, so a failed replace leaves the source intact.
            record_audio_overwrite_snapshot(input_path, "format_conversion")
            os.replace(target_path, input_path)
            temp_output = None

        deleted, delete_status = _delete_original(
            input_path,
            output_path,
            delete_original and not in_place,
        )
        in_place_status = " [IN-PLACE]" if in_place else ""

        status = "COPIED" if copy else "CONVERTED"
        display = (
            f"[{status}] {filename} -> {output_name} "
            f"({input_size:.1f}MB -> {output_size:.1f}MB)"
            f"{gain_status}{delete_status}{in_place_status}"
        )
        log = (
            f"[{status}] {filename} | "
            f"{input_format.upper()} -> {output_format.upper()} | "
            f"Size: {input_size:.2f}MB -> {output_size:.2f}MB"
        )
        if copy:
            log = (
                f"[{status}] {filename} | "
                f"{input_format.upper()} -> {output_format.upper()} | "
                "Stream copy (no encode) | "
                f"Size: {input_size:.2f}MB -> {output_size:.2f}MB"
            )
        if gain_status:
            log += f" | {gain_status.strip()}"
        if deleted:
            log += " | Original deleted"
        if in_place:
            log += " | Rewritten in place"

        with lock:
            on_progress(
                n_converted=1,
                n_skipped=0,
                n_errors=0,
                display_text=display,
                log_text=log + "\n",
            )

    except subprocess.TimeoutExpired:
        _release_output_path(claimed_output, produced_outputs, lock)
        display = f"[ERROR] {filename}: Conversion timeout"
        with lock:
            on_progress(
                n_converted=0,
                n_skipped=0,
                n_errors=1,
                display_text=display,
                log_text=display + "\n",
            )

    except (
        OSError,
        ValueError,
        SubprocessSecurityError,
        subprocess.CalledProcessError,
        AudioFormatError,
        AudioExternalToolError,
    ) as exc:
        _release_output_path(claimed_output, produced_outputs, lock)
        mapped = map_to_audio_error(exc)
        logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
        action = get_recovery_action(exc, "format_conversion")

        if action == RecoveryAction.SKIP:
            display = f"[SKIP] {filename}: {user_message_for(mapped)}"
            with lock:
                on_progress(
                    n_converted=0,
                    n_skipped=1,
                    n_errors=0,
                    display_text=display,
                    log_text=f"[SKIP] {filename}: {user_message_for(mapped)}\n",
                )
        else:
            display = f"[ERROR] {filename}: {user_message_for(mapped)}"
            with lock:
                on_progress(
                    n_converted=0,
                    n_skipped=0,
                    n_errors=1,
                    display_text=display,
                    log_text=f"[ERROR] {filename}: {user_message_for(mapped)}\n",
                )

    finally:
        if temp_output and os.path.exists(temp_output):
            try:
                os.remove(temp_output)
            except OSError:
                logger.warning("Could not remove temporary output %s", temp_output)
        slot_vars[slot_idx].set("IDLE")
        slot_queue.put(slot_idx)


@handle_audio_errors(reraise=False, context="format_converter_run_conversion")
def run_conversion(
    input_dir: str,
    output_dir: str,
    output_format: str,
    quality: str,
    delete_originals: bool,
    is_dry_run: bool,
    lossy_formats: list[str],
    slot_vars: list[ThreadSafeSlotVar],
    slot_queue: Queue[Any],
    on_progress: Callable[..., Any],
    on_complete: Callable[..., Any],
    on_error: Callable[..., Any],
    sample_rate: str = "source",
    bit_depth: str = "auto",
    normalize_mp3: bool = False,
    target_lufs: float = -16.0,
    dither: bool = True,
    bitrate_kbps: int | None = None,
    rate_mode: str = "auto",
    resampler: str = RESAMPLER,
    copy: bool = False,
    overwrite: str = "replace",
) -> None:
    """Scan directory recursively, convert every audio file it finds.

    Mixed source formats are supported: each file is validated against its
    own detected format, and per-format counts are reported to the caller.
    """
    options = EncodingOptions(
        quality=quality,
        bitrate_kbps=bitrate_kbps,
        rate_mode=rate_mode,
        resampler=resampler,
        copy=copy,
        overwrite=overwrite,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        dither=dither,
    )
    option_errors = validation_errors(options, output_format)
    if option_errors:
        on_error(option_errors[0])
        return
    processor = MusicFormatConverterProcessor()

    # Recursive discovery keeps each file's relative path so the output
    # tree mirrors the input instead of flattening every track together.
    try:
        files = discover_input_files(input_dir, recursive=True)
    except OSError as exc:
        mapped = map_to_audio_error(exc)
        logger.error("Directory scan failed: %s", mapped, exc_info=True)
        on_error(user_message_for(mapped))
        return

    if not files:
        on_error("No supported audio files found in the selected directory.")
        return

    format_counts: dict[str, int] = {}
    for rel_path in files:
        fmt = detect_format(rel_path)
        if fmt:
            format_counts[fmt] = format_counts.get(fmt, 0) + 1

    # Create output directory if needed
    if output_dir != input_dir and not is_dry_run:
        os.makedirs(output_dir, exist_ok=True)

    lock = threading.Lock()
    produced_outputs: set[str] = set()
    processed = [0]
    converted = [0]
    skipped = [0]
    errors = [0]
    log_entries: list[str] = []

    def _on_progress(
        n_converted: int,
        n_skipped: int,
        n_errors: int,
        display_text: str,
        log_text: str,
    ) -> None:
        processed[0] += 1
        converted[0] += n_converted
        skipped[0] += n_skipped
        errors[0] += n_errors
        log_entries.append(log_text)
        on_progress(
            processed=processed[0],
            total=len(files),
            converted=converted[0],
            skipped=skipped[0],
            errors=errors[0],
            display_text=display_text,
        )

    start = time.time()

    undo_batch: str | None = get_active_batch_id()

    def _process_with_undo(
        fname: str,
        in_dir: str,
        out_dir: str,
        out_fmt: str,
        qual: str,
        del_orig: bool,
        dry: bool,
        lossy: list[str],
        s_vars: list[ThreadSafeSlotVar],
        s_queue: Queue[Any],
        lck: threading.Lock,
        prog: Callable[..., Any],
        s_rate: str,
        b_depth: str,
        norm_mp3: bool,
        tgt_lufs: float,
        proc: MusicFormatConverterProcessor | None = None,
        dith: bool = True,
        b_kbps: int | None = None,
        r_mode: str = "auto",
        rsmp: str = RESAMPLER,
        c_stream: bool = False,
        ow: str = "replace",
    ) -> None:
        with use_batch(undo_batch):
            process_single_file(
                fname,
                in_dir,
                out_dir,
                out_fmt,
                qual,
                del_orig,
                dry,
                lossy,
                s_vars,
                s_queue,
                lck,
                prog,
                proc,
                sample_rate=s_rate,
                bit_depth=b_depth,
                normalize_mp3=norm_mp3,
                target_lufs=tgt_lufs,
                dither=dith,
                produced_outputs=produced_outputs,
                bitrate_kbps=b_kbps,
                rate_mode=r_mode,
                resampler=rsmp,
                copy=c_stream,
                overwrite=ow,
            )

    def _worker(name: str) -> object:
        _process_with_undo(
            name,
            input_dir,
            output_dir,
            output_format,
            quality,
            delete_originals,
            is_dry_run,
            lossy_formats,
            slot_vars,
            slot_queue,
            lock,
            _on_progress,
            sample_rate,
            bit_depth,
            normalize_mp3,
            target_lufs,
            processor,
            dither,
            bitrate_kbps,
            rate_mode,
            resampler,
            copy,
            overwrite,
        )
        return None

    processor.process_batch(files, _worker)

    on_complete(
        total=len(files),
        processed=converted[0] + skipped[0] + errors[0],
        converted=converted[0],
        skipped=skipped[0],
        errors=errors[0],
        duration_secs=time.time() - start,
        log_entries=log_entries,
        output_dir=output_dir,
        format_counts=format_counts,
    )
