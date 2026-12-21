"""
formats.py
Audio format classification, conversion validity rules, and input
directory scanning.

Pure module — no tkinter, no subprocess, no FFmpeg.
All business rules for which conversions are allowed live here.

Changed in 2.1.2: added OUTPUT_EXTENSIONS/output_extension so an output file
is named for its container, not its codec: ALAC is written as `.m4a`, which
is the extension FFmpeg needs to pick the MP4 muxer.
Changed in 1.1.0: classified the new formats (spx lossy; wv/ape/mpc/dsf lossless) and
added the unsupported-output set.
Changed in 2.4.1: every list here is a projection of the shared
``audio_suite_shared.audio_formats.FORMAT_MATRIX`` (WP-1 of
PLAN_2026-11-03_2.4.1_stop_the_drift.md), so the converter cannot offer a
container the rest of the suite disagrees about. The converter speaks codec
names as well as container names, and ``CODEC_TO_EXTENSION`` is what maps the
two ("alac" is a codec stored in an M4A container).

Changed in 2.6.0: a same-format job may now be requested explicitly - a WAV
bit-depth change or a sample-rate conversion is a real render even though the
container name is unchanged - and WAV stays a reachable target from WAV input
so those options can be used (D142). ``can_convert`` still refuses a
same-format no-op by default.
Changed in 3.2.0: ``discover_input_files`` delegates to
``audio_suite_shared.file_discovery.find_audio_files``, so the suite has one
recursive scan instead of this module keeping its own walker (REC-1).
Changed in 3.6.0: ``rerender_requested`` is public so the app's overwrite
prompt and the processor agree on which same-format jobs re-render (WP-4).
"""

import logging
import os
from dataclasses import dataclass, field
from typing import Optional

from audio_suite_shared.audio_formats import (
    CODEC_TO_EXTENSION,
    FORMAT_MATRIX,
    LOSSLESS_CODECS,
)
from audio_suite_shared.exceptions import map_to_audio_error
from audio_suite_shared.file_discovery import find_audio_files

logger = logging.getLogger(__name__)

# ── Format lists ──────────────────────────────────────────────────────────────

#: Converter format name -> the matrix extension that backs it. Every suite
#: extension is a name in its own right; CODEC_TO_EXTENSION adds the codecs
#: that are written into someone else's container (ALAC into M4A).
_NAME_TO_EXTENSION: dict[str, str] = {ext.lstrip("."): ext for ext in FORMAT_MATRIX}
_NAME_TO_EXTENSION.update(CODEC_TO_EXTENSION)

#: Extensions the folder scan accepts, derived from the same name table
#: ``detect_format`` uses - including ``alac``, which is a codec name and not a
#: container row, so discovery and detection cannot disagree about a file.
_DISCOVERABLE_EXTENSIONS: tuple[str, ...] = tuple(
    f".{name}" for name in _NAME_TO_EXTENSION
)


def _is_lossless_name(name: str, ext: str) -> bool:
    """True when *name* is lossless, by codec fact or container row."""
    return name in LOSSLESS_CODECS or FORMAT_MATRIX[ext].lossless


LOSSY_FORMATS: list[str] = [
    name for name, ext in _NAME_TO_EXTENSION.items() if not _is_lossless_name(name, ext)
]
LOSSLESS_FORMATS: list[str] = [
    name for name, ext in _NAME_TO_EXTENSION.items() if _is_lossless_name(name, ext)
]
ALL_FORMATS: list[str] = LOSSY_FORMATS + LOSSLESS_FORMATS

# Formats that can be detected/read as input but cannot be correctly
# *produced* as output by this tool: the matrix rows with no encoder (Monkey's
# Audio, Musepack, DSD Store). A target in this set would fall through to
# stream-copy (or a silently mislabelled encode) and mislabel the source codec.
# Excluded from every output-format list below; left in the LOSSY/LOSSLESS
# lists so their files are still detected as input.
UNSUPPORTED_OUTPUT_FORMATS: list[str] = [
    name for name, ext in _NAME_TO_EXTENSION.items() if not FORMAT_MATRIX[ext].writable
]

# All formats minus those that cannot be produced as output (see above).
# Used as the "no input scanned yet / no files detected" fallback.
ALL_OUTPUT_FORMATS: list[str] = [
    f for f in ALL_FORMATS if f not in UNSUPPORTED_OUTPUT_FORMATS
]

# Format name -> file extension actually written for it, for the names whose
# container is not their own. FFmpeg selects its muxer from the output file's
# extension, so a format whose name is not a muxer-able extension must be
# mapped: ALAC is a codec, and its container is M4A (the `ipod`/mov muxer).
# Naming the output `song.alac` made FFmpeg fail with "Unable to choose an
# output format" for every file.
OUTPUT_EXTENSIONS: dict[str, str] = {
    name: FORMAT_MATRIX[ext].output_extension.lstrip(".")
    for name, ext in _NAME_TO_EXTENSION.items()
    if FORMAT_MATRIX[ext].output_extension.lstrip(".") != name
}


#: Output formats whose file carries a bit depth the user can choose.  Every
#: other format either fixes its own depth (a lossy codec) or stores the
#: source's, so the choice has nothing to act on; the Setup tab and the Master
#: Driver card both read this one tuple, so the two windows cannot disagree.
# Changed in 3.4.0: names the formats whose depth a user chooses.
BIT_DEPTH_FORMATS: tuple[str, ...] = ("wav",)


def supports_bit_depth(fmt: str) -> bool:
    """Return whether *fmt* writes a bit depth the user can choose.

    Args:
        fmt: Output format name, case-insensitive.

    Returns:
        True for a format whose output carries a selectable bit depth.
    """
    return fmt.lower() in BIT_DEPTH_FORMATS


def output_extension(fmt: str) -> str:
    """Return the file extension (no dot) written for output format *fmt*.

    Unmapped formats keep their own name, so this is the identity for every
    format except :data:`OUTPUT_EXTENSIONS`' keys.

    Args:
        fmt: Output format name, case-insensitive.

    Returns:
        The extension to append to the output file name.
    """
    lowered = fmt.lower()
    return OUTPUT_EXTENSIONS.get(lowered, lowered)


# ── Per-format descriptive metadata ──────────────────────────────────────────


def format_info(fmt: str) -> str:
    """
    Return a human-readable description line for a given output format,
    including quality type, notable metadata notes, and any conversion
    restriction reminder.
    """
    if fmt in LOSSLESS_FORMATS:
        base = (
            f"📊 {fmt.upper()} is a lossless format - preserves original audio quality"
        )
    else:
        base = f"📊 {fmt.upper()} is a lossy format - compressed with high quality"

    notes = {
        "aac": (
            "\n⚠ Raw AAC has limited metadata support. Use M4A for full "
            "tag preservation."
        ),
        "m4a": "\n✓ M4A fully supports metadata tags (artist, title, album, etc.)",
        "alac": (
            "\nℹ ALAC is stored in an M4A container; the output file uses the "
            ".m4a extension."
        ),
        "wma": (
            "\n⚠ WMA is written to an ASF container; this suite converts and "
            "tags it, and other tools read it as .wma only."
        ),
        "mp3": "\n✓ MP3 fully supports ID3 tags for metadata",
        "flac": "\n✓ FLAC fully supports Vorbis comments for metadata",
    }
    base += notes.get(fmt, "")

    if fmt in LOSSLESS_FORMATS:
        base += (
            "\n⚠ Only lossless and uncompressed sources can be converted to this format"
        )

    return base


# ── Conversion rules ──────────────────────────────────────────────────────────


def is_lossy(fmt: str) -> bool:
    """Return True if fmt is a lossy format."""
    return fmt.lower() in LOSSY_FORMATS


def detect_format(filename: str) -> Optional[str]:
    """
    Return the lowercase extension (without dot) if it is a known format,
    otherwise None.
    """
    ext = os.path.splitext(filename)[1].lower().replace(".", "")
    return ext if ext in ALL_FORMATS else None


def rerender_requested(output_format: str, sample_rate: str, bit_depth: str) -> bool:
    """Return True when the run explicitly asks to rewrite the audio.

    A same-format job is only worth doing when it changes something: an
    explicit WAV bit depth, or a sample-rate conversion.  Without one the file
    is skipped, so a no-op re-encode is never attempted.

    Args:
        output_format: Target format name.
        sample_rate: ``'source'`` or a numeric rate.
        bit_depth: ``'auto'`` or a WAV depth preset.

    Returns:
        True when a same-format job should be rendered anyway.
    """
    if sample_rate and sample_rate != "source":
        return True
    return output_format == "wav" and bit_depth in ("16", "24", "32", "float")


def can_convert(
    input_fmt: str, output_fmt: str, *, allow_same_format: bool = False
) -> tuple[bool, str]:
    """
    Check whether converting input_fmt → output_fmt is allowed.

    Rules:
        - Converting a format to itself is prohibited by default (nothing to
          do; also avoids FFmpeg's "Output same as Input" failure when the
          output directory defaults to the input directory).
          ``allow_same_format=True`` admits it for a run that explicitly
          re-renders the audio (a WAV bit-depth change or a sample-rate
          conversion), which is a real conversion even when the container
          name is unchanged.
        - lossy → lossless is prohibited (no quality can be recovered).
        - Output formats with no available encoder (see
          UNSUPPORTED_OUTPUT_FORMATS) are prohibited as a target,
          regardless of input format.

    Args:
        input_fmt: Source format name.
        output_fmt: Target format name.
        allow_same_format: Permit a same-format render when the caller has a
            depth or rate change to apply.

    Returns:
        (True,  "OK")             if allowed.
        (False, reason_string)    if not allowed.
    """
    if input_fmt.lower() == output_fmt.lower() and not allow_same_format:
        return False, "Input and output formats are the same"
    if output_fmt in UNSUPPORTED_OUTPUT_FORMATS:
        return False, f"{output_fmt.upper()} is not a supported output format"
    if is_lossy(input_fmt) and not is_lossy(output_fmt):
        return False, "Cannot convert lossy to lossless (no quality improvement)"
    return True, "OK"


def available_output_formats(input_fmt: str) -> list[str]:
    """
    Return the list of valid output formats for a given input format,
    excluding lossy→lossless violations and any format with no available
    encoder (UNSUPPORTED_OUTPUT_FORMATS).

    The input format itself is excluded except for WAV, which stays reachable
    so ``--bit-depth`` and ``--sample-rate`` can re-render a WAV folder.
    """
    if is_lossy(input_fmt):
        candidates = [f for f in LOSSY_FORMATS if f != input_fmt]
    else:
        candidates = [f for f in ALL_FORMATS if f != input_fmt or f == "wav"]
    return [f for f in candidates if f not in UNSUPPORTED_OUTPUT_FORMATS]


def available_output_formats_for(inputs: list[str]) -> list[str]:
    """
    Return every output format reachable from *at least one* of the given
    input formats, preserving ALL_FORMATS order and without duplicates.

    A mixed-format tree offers the union of its members' valid targets:
    a FLAC + MP3 tree can still target FLAC (the MP3 files are skipped as
    lossy→lossless), so no target is lost by allowing mixed input.
    """
    seen: set[str] = set()
    for input_fmt in inputs:
        seen.update(available_output_formats(input_fmt))
    return [f for f in ALL_OUTPUT_FORMATS if f in seen]


# ── Directory scan ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ScanResult:
    """Outcome of scanning an input directory for audio files."""

    ok: bool
    input_format: Optional[str] = None  # set only when a single format was found
    file_count: int = 0
    mixed_formats: list[str] = field(default_factory=list)
    output_formats: list[str] = field(default_factory=list)
    error_message: Optional[str] = None
    # Per-source-format file counts, keyed by lowercase format extension.
    format_counts: dict[str, int] = field(default_factory=dict)

    # Convenience label for the detected-format indicator in the UI
    @property
    def status_text(self) -> str:
        if not self.ok:
            return f"⚠ {self.error_message or 'Unknown error'}"
        if not self.file_count:
            return "⚠ No audio files found in directory"
        if self.format_counts:
            breakdown = ", ".join(
                f"{fmt.upper()}: {count}"
                for fmt, count in sorted(self.format_counts.items(), key=_by_count_name)
            )
            return f"✓ Detected: {self.file_count} file(s) — {breakdown}"
        if self.input_format:
            return f"✓ Detected: {self.file_count} {self.input_format.upper()} file(s)"
        return f"✓ Detected: {self.file_count} file(s)"


def _by_count_name(item: tuple[str, int]) -> tuple[int, str]:
    """Sort breakdown entries by descending count, then format name."""
    fmt, count = item
    return (-count, fmt)


def discover_input_files(input_dir: str, recursive: bool = True) -> list[str]:
    """
    Return every supported audio file under *input_dir* as a list of paths
    relative to *input_dir*.

    Entries are sorted by name within each directory and subdirectories are
    traversed in sorted order, so repeated scans of an unchanged tree
    always yield the same list.

    With ``recursive=False`` only the top level is inspected (the legacy
    flat behaviour).  With ``recursive=True`` the whole tree is walked and
    returned entries keep their relative subdirectory, so a caller can
    mirror that structure when writing output.

    Unreadable *nested* directories are logged and skipped so one bad
    subtree never aborts a scan; an unreadable *root* re-raises so callers
    can report the failure.
    """
    if not input_dir or not os.path.isdir(input_dir):
        return []
    files = find_audio_files(input_dir, _DISCOVERABLE_EXTENSIONS, recursive=recursive)
    # Flat discovery has always come back name-sorted; the recursive walk's own
    # order (files first, then sub-folders, each name-sorted) is kept.
    return sorted(files) if not recursive else files


def scan_input_directory(input_dir: str, recursive: bool = True) -> ScanResult:
    """
    Scan input_dir for audio files and determine valid output formats.

    Subdirectories are included by default.  Mixed source formats are
    supported: each file is converted against its own detected format and
    the counts are reported per format.

    Returns a ScanResult describing what was found and what output
    formats are available.  Never raises.
    """
    if not input_dir or not os.path.isdir(input_dir):
        return ScanResult(ok=True, output_formats=ALL_OUTPUT_FORMATS)

    counts: dict[str, int] = {}
    try:
        for rel_path in discover_input_files(input_dir, recursive=recursive):
            fmt = detect_format(rel_path)
            if fmt:
                counts[fmt] = counts.get(fmt, 0) + 1
    except Exception as exc:
        mapped = map_to_audio_error(exc)
        logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
        return ScanResult(
            ok=False, error_message=str(exc), output_formats=ALL_OUTPUT_FORMATS
        )

    if not counts:
        return ScanResult(ok=True, output_formats=ALL_OUTPUT_FORMATS)

    total = sum(counts.values())
    detected = sorted(counts)
    return ScanResult(
        ok=True,
        input_format=detected[0] if len(detected) == 1 else None,
        file_count=total,
        mixed_formats=detected if len(detected) > 1 else [],
        output_formats=available_output_formats_for(detected),
        format_counts=counts,
    )
