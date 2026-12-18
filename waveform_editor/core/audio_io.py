"""audio_io.py — decode and write the Waveform Editor's audio files.

WAV and FLAC files are read with soundfile at the file's own sample rate and
bit depth.  Every other supported container goes through the shared analysis
loader, including its FFmpeg fallback, and is written as FLAC or WAV copies
when the command asks for one.  In-place writes keep the source's container,
sample rate and bit depth.

Changed in 3.6.0: new module — WAV/FLAC and shared-loader audio I/O for the
Waveform Editor (PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import soundfile as sf

from audio_suite_shared.analysis_loader import librosa_load_with_fallback
from audio_suite_shared.waveform_edits import EditError, FloatBuffer

#: Formats that are read and written directly with soundfile.
SOUNDFILE_SUFFIXES = (".wav", ".flac")

#: WAV subtypes the tool preserves when it writes a WAV.
WAV_SUBTYPES: tuple[str, ...] = (
    "PCM_U8",
    "PCM_16",
    "PCM_24",
    "PCM_32",
    "FLOAT",
    "DOUBLE",
)

#: FLAC subtypes the tool preserves when it writes a FLAC.
FLAC_SUBTYPES: tuple[str, ...] = ("PCM_16", "PCM_24")

__all__ = [
    "FLAC_SUBTYPES",
    "SOUNDFILE_SUFFIXES",
    "WAV_SUBTYPES",
    "LoadedAudio",
    "load_audio",
    "resolve_subtype",
    "write_audio",
]


@dataclass(frozen=True)
class LoadedAudio:
    """One decoded file, in float64 at its own sample rate.

    Attributes:
        audio: The ``(channels, samples)`` float64 buffer.
        sample_rate: The file's sample rate in frames per second.
        subtype: The soundfile subtype the source carried, or ``None``.
        container: The soundfile container name (``"WAV"``, ``"FLAC"``), or
            empty when the shared loader decoded the file.
    """

    audio: FloatBuffer
    sample_rate: int
    subtype: str | None = None
    container: str = ""


def _load_soundfile(source: Path) -> LoadedAudio:
    """Read a WAV or FLAC file with soundfile at its own depth and rate."""
    data, sample_rate = sf.read(str(source), dtype="float64", always_2d=True)
    info = sf.info(str(source))
    if data.shape[0] == 0:
        raise EditError(f"{source.name!r} contains no audio frames.")
    audio: FloatBuffer = np.ascontiguousarray(data.T, dtype=np.float64)
    return LoadedAudio(
        audio=audio,
        sample_rate=int(sample_rate),
        subtype=info.subtype or None,
        container=info.format or "",
    )


def _load_librosa(source: Path) -> LoadedAudio:
    """Decode any supported container through the shared analysis loader."""
    samples, sample_rate = librosa_load_with_fallback(str(source), mono=False, sr=None)
    array = np.asarray(samples, dtype=np.float64)
    if array.ndim == 1:
        array = array[np.newaxis, :]
    if array.ndim != 2 or array.shape[1] == 0:
        raise EditError(f"{source.name!r} contains no audio frames.")
    audio: FloatBuffer = np.ascontiguousarray(array, dtype=np.float64)
    return LoadedAudio(audio=audio, sample_rate=int(sample_rate))


def _load_shared(source: Path) -> LoadedAudio:
    """Decode *source* through the shared loader, naming any failure."""
    try:
        return _load_librosa(source)
    except EditError:
        raise
    except Exception as exc:  # noqa: BLE001 - report every decoder failure
        detail = str(exc)
        if detail.startswith("Could not decode"):
            raise EditError(detail) from exc
        raise EditError(f"Could not decode '{source.name}': {detail}") from exc


def load_audio(path: str | os.PathLike[str]) -> LoadedAudio:
    """Decode *path* into a float64 buffer.

    Args:
        path: Audio file to decode.

    Returns:
        The decoded buffer, sample rate and source format details.

    Raises:
        OSError: If the path does not exist.
        EditError: If no decoder can read the file or it holds no frames.
    """
    source = Path(path)
    if not source.is_file():
        raise OSError(f"File does not exist: {source}")
    if source.suffix.lower() in SOUNDFILE_SUFFIXES:
        try:
            return _load_soundfile(source)
        except EditError:
            raise
        except Exception:  # noqa: BLE001 - try the shared FFmpeg fallback
            return _load_shared(source)
    return _load_shared(source)


def resolve_subtype(fmt: str, source_subtype: str | None) -> str:
    """Return the output subtype for *fmt*, keeping the source when valid.

    Args:
        fmt: ``"WAV"`` or ``"FLAC"``.
        source_subtype: The source file's soundfile subtype, or ``None``.

    Returns:
        A subtype soundfile accepts for *fmt*; ``PCM_16`` is the fallback.

    Raises:
        EditError: If *fmt* is neither WAV nor FLAC.
    """
    format_name = fmt.strip().upper()
    if format_name == "WAV":
        if source_subtype in WAV_SUBTYPES:
            return str(source_subtype)
        return "PCM_16"
    if format_name == "FLAC":
        if source_subtype in FLAC_SUBTYPES:
            return str(source_subtype)
        return "PCM_16"
    raise EditError(f"Unsupported output format {fmt!r}; use wav or flac.")


def write_audio(
    path: str | os.PathLike[str],
    audio: npt.NDArray[np.float64],
    sample_rate: int,
    *,
    fmt: str,
    subtype: str | None = None,
) -> None:
    """Write *audio* to *path* as WAV or FLAC.

    Integer PCM subtypes clip to full scale so a gain above 0 dBFS cannot
    wrap; floating-point WAV subtypes keep their values.  The output's bit
    depth keeps *subtype* when the format supports it, otherwise ``PCM_16``.

    Args:
        path: Destination file.
        audio: ``(channels, samples)`` float64 buffer.
        sample_rate: Sample rate in frames per second.
        fmt: ``"WAV"`` or ``"FLAC"``.
        subtype: Source subtype to preserve when supported.

    Raises:
        EditError: If the format is unknown, the buffer is unusable, or
            soundfile cannot write the file.
    """
    format_name = fmt.strip().upper()
    chosen = resolve_subtype(format_name, subtype)
    buffer = np.asarray(audio, dtype=np.float64)
    if buffer.ndim != 2 or buffer.shape[0] < 1 or buffer.shape[1] < 1:
        raise EditError(
            f"The audio must be a (channels, samples) array, not shape {buffer.shape}."
        )
    if not bool(np.isfinite(buffer).all()):
        raise EditError("The audio samples must all be finite numbers.")
    data = np.ascontiguousarray(buffer.T)
    if chosen.startswith("PCM"):
        data = np.clip(data, -1.0, 1.0)
    try:
        sf.write(
            str(path),
            data,
            int(sample_rate),
            format=format_name,
            subtype=chosen,
        )
    except Exception as exc:  # noqa: BLE001 - wrap the writer failure
        raise EditError(f"Could not write '{Path(path).name}': {exc}") from exc
