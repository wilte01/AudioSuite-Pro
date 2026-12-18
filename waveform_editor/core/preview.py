"""preview.py — temporary WAV previews and level matching for A/B audition.

The window never plays its in-memory buffer directly: ``audio_playback`` plays
files.  This module turns the current buffer into a temporary PCM WAV, slices
it at the playhead when asked, and keeps both sides of an A/B pair at the
quieter RMS level so a gain edit does not make the louder side sound better.
The original audio file is never touched.

Changed in 3.6.0: new module — temporary previews and level matching for the
Waveform Editor window (PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import math
import shutil
import tempfile
from pathlib import Path

import numpy as np

from audio_suite_shared.waveform_edits import EditError, EditReport, FloatBuffer
from waveform_editor.core.audio_io import write_audio

#: Preview files are 16-bit PCM WAV so every PLAYBACK backend reads them.
PREVIEW_SUBTYPE = "PCM_16"

__all__ = [
    "PREVIEW_SUBTYPE",
    "cleanup_previews",
    "make_preview_folder",
    "match_gains",
    "preview_samples",
    "write_preview",
]


def match_gains(
    original_report: EditReport, edited_report: EditReport
) -> tuple[float, float]:
    """Return gains that put both versions at the quieter RMS level.

    The louder side is attenuated and the quieter side is left alone, so the
    comparison never boosts a signal.  A silent side has no finite RMS level,
    so matching is skipped and both gains are zero.

    Args:
        original_report: Measurements of the original buffer.
        edited_report: Measurements of the edited buffer.

    Returns:
        ``(gain_original_db, gain_edited_db)``, both ``<= 0``.
    """
    if not (
        math.isfinite(original_report.rms_dbfs)
        and math.isfinite(edited_report.rms_dbfs)
    ):
        return 0.0, 0.0
    difference = original_report.rms_dbfs - edited_report.rms_dbfs
    if difference > 0.0:
        return -difference, 0.0
    if difference < 0.0:
        return 0.0, difference
    return 0.0, 0.0


def preview_samples(
    audio: FloatBuffer, *, start_frame: int = 0, gain_db: float = 0.0
) -> FloatBuffer:
    """Return a copy of *audio* from *start_frame* at *gain_db*.

    Args:
        audio: The ``(channels, samples)`` buffer to preview.
        start_frame: First frame to play; clamped to the buffer's frames.
        gain_db: Attenuation to apply; positive values are refused.

    Returns:
        The preview buffer, shaped ``(channels, samples)``.

    Raises:
        EditError: If *audio*, *start_frame* or *gain_db* is not usable.
    """
    buffer = np.asarray(audio, dtype=np.float64)
    if buffer.ndim != 2 or buffer.shape[0] < 1 or buffer.shape[1] < 1:
        raise EditError(
            f"The audio must be a (channels, samples) array, not shape {buffer.shape}."
        )
    if isinstance(start_frame, bool) or not isinstance(start_frame, int):
        raise EditError(
            f"The preview start must be a whole frame count, not {start_frame!r}."
        )
    if not math.isfinite(gain_db) or gain_db > 0.0:
        raise EditError(
            "The preview gain must be a finite value no higher than 0 dB, "
            f"not {gain_db!r}."
        )
    start = max(0, min(start_frame, int(buffer.shape[1]) - 1))
    preview: FloatBuffer = np.array(buffer[:, start:], dtype=np.float64, copy=True)
    if gain_db != 0.0:
        preview *= 10.0 ** (gain_db / 20.0)
    return preview


def make_preview_folder() -> Path:
    """Create and return a fresh folder in the system temp folder."""
    return Path(tempfile.mkdtemp(prefix="waveform_editor_"))


def write_preview(
    folder: str | Path,
    name: str,
    audio: FloatBuffer,
    sample_rate: int,
    *,
    start_frame: int = 0,
    gain_db: float = 0.0,
) -> Path:
    """Write a preview WAV into *folder* and return its path.

    Args:
        folder: Preview folder, usually from :func:`make_preview_folder`.
        name: File name such as ``preview_0001.wav``.
        audio: The ``(channels, samples)`` buffer to preview.
        sample_rate: Sample rate in frames per second.
        start_frame: First frame to play; clamped to the buffer's frames.
        gain_db: Attenuation to apply; must be zero or negative.

    Returns:
        The path of the written preview file.

    Raises:
        EditError: If the audio or gain is unusable or the write fails.
    """
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = preview_samples(audio, start_frame=start_frame, gain_db=gain_db)
    write_audio(path, samples, sample_rate, fmt="WAV", subtype=PREVIEW_SUBTYPE)
    return path


def cleanup_previews(folder: str | Path | None) -> None:
    """Remove a preview folder and its files; a missing folder is ignored.

    Args:
        folder: The folder to remove, or ``None``.
    """
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
