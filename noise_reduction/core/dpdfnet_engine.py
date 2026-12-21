"""
core/dpdfnet_engine.py
Adapter around DPDFNet (``dpdfnet``), kept behind a lazy import.

``dpdfnet`` is part of the optional ``ml`` extra, so nothing here imports it at
module import time.  A machine without the extra can open the Refinery, set up
a DPDFNet stage and read this module's error message; only a run (or a
measurement) needs the package, and that is when the import is attempted.

The package was measured for WP-5 (PLAN_2026-12-17_feature_roadmap.md):
``dpdfnet.enhance(audio, sample_rate, model=...)`` takes and returns float32
arrays, resamples between the source rate and the model's native rate, and runs
on CPU through ONNX Runtime.  Its public function downmixes a stereo array to
mono, so this adapter calls it once per channel: the written file keeps its
channel count, source rate and length, and a 48 kHz model keeps the top octave
a 16 kHz model would discard.  The model returns float samples, so the output
keeps the source's bit depth through the same packer the spectral gate uses.

The model is trained on speech enhancement, not music: it attenuates tonal
content, so ``amount`` blends its output with the dry signal and the stage
reports the level it measured.  The call also passes the package's own
recommended 12 dB per-bin attenuation limit: with no limit the speech model
removed real music almost completely (-89.8 dB at amount 1.0), while the limit
keeps non-speech material present and does not hurt speech.  It is a separate
engine from RNNoise and keeps RNNoise's 16-bit refusal out of this path.

Changed in 3.6.0: initial version (WP-5); passes ``attn_limit_db=12``.
"""

from __future__ import annotations

import logging

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import (
    clip_to_range,
    log_clip_event,
    measure_rms_db,
    numpy_to_segment,
    segment_to_numpy,
)
from audio_suite_shared.exceptions import AudioMissingDependencyError

from .models import (
    DEFAULT_AMOUNT,
    MIN_AMOUNT,
    MIN_CHANGE_DB,
    SILENCE_FLOOR_DBFS,
    DenoiseResult,
)

logger = logging.getLogger(__name__)

#: The extra a user has to install to run a denoise.
ML_EXTRA_HINT = "uv sync --extra ml"

#: The high-resolution 48 kHz model: it keeps the full band at 44.1/48 kHz input
#: instead of the 16 kHz models' 8 kHz ceiling.  Measured at 10.5 MB.
DPDFNET_MODEL = "dpdfnet2_48khz_hr"

#: Most attenuation DPDFNet may apply in one frequency bin, in dB.  The package's
#: examples pass 12 dB; omitting it lets the speech model silence real music.
DPDFNET_ATTN_LIMIT_DB = 12.0


def missing_dependency_reason() -> str | None:
    """Return why DPDFNet cannot be used, or None when it is importable.

    The import is attempted, not guessed from metadata: a broken wheel fails
    here with the real reason instead of at the first file.
    """
    try:
        import dpdfnet  # noqa: F401
    except ImportError as exc:
        return (
            f"DPDFNet is not installed ({exc}). The Refinery's DPDFNet stage "
            f"installs it on first use; a headless run needs the 'ml' extra: "
            f"{ML_EXTRA_HINT}."
        )
    # BLE001 boundary: a broken install is reported as a reason
    except Exception as exc:  # noqa: BLE001  # pragma: no cover
        return f"DPDFNet is installed but failed to import: {exc}"
    return None


def require_dpdfnet() -> None:
    """Raise :class:`AudioMissingDependencyError` when DPDFNet is unavailable."""
    reason = missing_dependency_reason()
    if reason:
        raise AudioMissingDependencyError(reason, dependency="dpdfnet")


def _enhance_channel(
    channel: npt.NDArray[np.float32], sample_rate: int
) -> npt.NDArray[np.float32]:
    """Run one mono float channel through DPDFNet, returning a 1-D float array."""
    import dpdfnet

    wet = dpdfnet.enhance(
        np.ascontiguousarray(channel, dtype=np.float32),
        sample_rate,
        model=DPDFNET_MODEL,
        attn_limit_db=DPDFNET_ATTN_LIMIT_DB,
    )
    return np.asarray(wet, dtype=np.float32).reshape(-1)


def denoise_samples(
    chunk: npt.NDArray[np.float32],
    sample_rate: int,
    amount: float = DEFAULT_AMOUNT,
) -> npt.NDArray[np.float32]:
    """Denoise a float32 ``(channels, samples)`` chunk, returning the same shape.

    The package downmixes stereo input, so each channel is enhanced on its own
    and the channels are stacked back in the source's order.  The output's
    length is forced to the input's length, as RNNoise's adapter does: a model
    resampler must not change how long the file lasts.

    Args:
        chunk: ``(channels, samples)`` float32 audio in ``[-1, 1]``.
        sample_rate: The chunk's rate; DPDFNet resamples internally to its model
            rate and back.
        amount: Blend of the model's output with the dry signal, 0-1.

    Returns:
        The processed chunk, same dtype and shape as *chunk*.

    Raises:
        ValueError: The array is not two-dimensional or *amount* is out of range.
    """
    if chunk.ndim != 2:
        raise ValueError(f"expected a (channels, samples) array, got {chunk.shape}")
    if not (MIN_AMOUNT < amount <= 1.0):
        raise ValueError(f"amount must be above 0 and at most 1; got {amount}")
    if chunk.size == 0:
        return np.asarray(chunk, dtype=np.float32).copy()

    dry = np.asarray(chunk, dtype=np.float32)
    samples = int(dry.shape[1])
    processed = np.empty_like(dry, dtype=np.float32)
    for channel in range(dry.shape[0]):
        wet = _enhance_channel(dry[channel], sample_rate)
        if wet.shape[0] > samples:
            wet = wet[:samples]
        elif wet.shape[0] < samples:
            wet = np.concatenate([wet, dry[channel, wet.shape[0] :]])
        blended = amount * wet + (1.0 - amount) * dry[channel]
        processed[channel] = blended
    return np.asarray(clip_to_range(processed), dtype=np.float32)


def denoise_segment(
    audio: AudioSegment, amount: float = DEFAULT_AMOUNT
) -> DenoiseResult:
    """Denoise one decoded segment, keeping its rate, channels, length and depth.

    Args:
        audio: The source segment; it is not modified.
        amount: Blend of the model's output with the source, 0-1.

    Returns:
        A :class:`DenoiseResult` whose audio keeps the source's rate, channel
        count, length and bit depth.  A level reduction smaller than
        ``MIN_CHANGE_DB`` (or any level increase) is reported with
        ``was_modified=False``.

    Raises:
        AudioMissingDependencyError: DPDFNet is not installed.
        ValueError: *amount* is out of range.
    """
    if not (MIN_AMOUNT < amount <= 1.0):
        raise ValueError(f"amount must be above 0 and at most 1; got {amount}")
    require_dpdfnet()

    samples, sample_rate = segment_to_numpy(audio)
    if samples.size == 0:
        return DenoiseResult(
            audio=audio,
            rms_before_db=SILENCE_FLOOR_DBFS,
            rms_after_db=SILENCE_FLOOR_DBFS,
            was_modified=False,
        )

    before = measure_rms_db(samples)
    processed = denoise_samples(samples, sample_rate, amount)
    after = measure_rms_db(processed)
    clipped = clip_to_range(processed)
    log_clip_event(clipped, "noise_reduction", logger)
    denoised = numpy_to_segment(
        clipped,
        sample_rate,
        sample_width=audio.sample_width,
        num_channels=audio.channels,
    )
    return DenoiseResult(
        audio=denoised,
        rms_before_db=before,
        rms_after_db=after,
        was_modified=(before - after) >= MIN_CHANGE_DB,
    )
