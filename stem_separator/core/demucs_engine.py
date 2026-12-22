"""
core/demucs_engine.py
Adapter around Demucs, kept behind a lazy import.

Demucs (and torch) are an optional dependency — the ``ml`` extra — so nothing
here imports them at module import time.  A machine without the extra can open
the GUI, validate a run and read this module's error message; only a *live*
separation needs the model, and that is the moment the import is attempted.

Two measured behaviours shape the code (PLAN_feature_expansion.md D116):

* ``demucs.api.Separator.separate_tensor(wav, sr)`` takes a ``(channels,
  samples)`` torch tensor and returns ``(origin, {stem: tensor})``.  It is the
  cheap seam for a decoded file, so the audio is decoded once here rather than
  letting ``separate_audio_file`` decode it again.
* Demucs operates at 44.1 kHz stereo.  Inputs are resampled to that rate first,
  so the stems and their durations are predictable and a mono source is
  duplicated to two channels rather than rejected.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 2.1.0: the missing-dependency message no longer tells a GUI user to
    run ``uv sync --extra ml``; the tool installs Demucs on first use and the
    hint remains only for a headless run.

Changed in 3.7.0: separates with the six-stem model, builds the two-stem
    instrumental with a measured peak-scaling gain (re-checked after any
    resample), writes 16/24-bit PCM WAV and FLAC (float WAV when the source
    is float) through ``soundfile``, and resamples stems to the source rate
    (WP-6).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping, Sequence
from math import gcd
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import soundfile as sf
from pydub import AudioSegment
from scipy.signal import resample_poly

from audio_suite_shared.audio_probe import StreamInfo
from audio_suite_shared.exceptions import AudioMissingDependencyError
from audio_suite_shared.gpu_utils import CUDA, DeviceInfo, resolve_device

from .models import (
    DEFAULT_BIT_DEPTH,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    MODEL_CHOICES,
    MODEL_SAMPLE_RATE,
    OUTPUT_FORMATS,
    SeparatedTrack,
    normalise_stems,
    stems_for_model,
)

logger = logging.getLogger(__name__)

#: The extra a user has to install to run a separation.
ML_EXTRA_HINT = "uv sync --extra ml"

#: Loaded separators, keyed by ``(model, device)``.  Loading a model takes
#: ~0.6 s from the HuggingFace cache and downloads ~80 MB on first use, so a
#: batch of tracks must not pay that per file.  Guarded because the pool has
#: several workers.
_SEPARATORS: dict[tuple[str, str], Any] = {}
_SEPARATOR_LOCK = threading.Lock()


def missing_dependency_reason() -> str | None:
    """Return why Demucs cannot be used, or None when it is importable.

    The import is attempted, not guessed from metadata: a half-installed torch
    (a missing CUDA DLL, for instance) fails here with the real reason instead
    of at the first track.
    """
    try:
        import demucs.api  # noqa: F401
    except ImportError as exc:
        return (
            f"Demucs is not installed ({exc}). The Stem Separator installs it "
            f"on first live use; a headless run needs the 'ml' extra: "
            f"{ML_EXTRA_HINT}."
        )
    # Changed in 2.4.1: BLE001 triage (WP-7 of
    # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
    # BLE001 boundary: a broken install is reported as a reason
    except Exception as exc:  # noqa: BLE001  # pragma: no cover
        return f"Demucs is installed but failed to import: {exc}"
    return None


def require_demucs() -> None:
    """Raise :class:`AudioMissingDependencyError` when Demucs is unavailable."""
    reason = missing_dependency_reason()
    if reason:
        raise AudioMissingDependencyError(reason, dependency="demucs")


def _separator(model: str, device: str) -> Any:
    """Return the cached ``demucs.api.Separator`` for *model* and *device*."""
    key = (model, device)
    with _SEPARATOR_LOCK:
        separator = _SEPARATORS.get(key)
        if separator is None:
            from demucs.api import Separator

            logger.info("Loading Demucs model %s on %s", model, device)
            separator = Separator(model=model, device=device)
            _SEPARATORS[key] = separator
        return separator


def clear_separator_cache() -> None:
    """Forget every loaded model (used by tests and by a device change)."""
    with _SEPARATOR_LOCK:
        _SEPARATORS.clear()


def device_for(device: str) -> DeviceInfo:
    """Resolve a run's device string to a :class:`DeviceInfo`.

    Raises:
        ValueError: The device string is unknown, or CUDA was requested and is
            not usable.
    """
    return resolve_device(device)


def _load_audio(path: str) -> npt.NDArray[np.float32]:
    """Decode *path* to a ``(2, samples)`` float32 array at the model's rate.

    The source is resampled to :data:`MODEL_SAMPLE_RATE` and forced to stereo,
    because that is the shape Demucs' model accepts.  Samples are normalised by
    the decoded sample width, so a 24-bit source is not scaled 256× too far.
    """
    segment = (
        AudioSegment.from_file(path)
        .set_channels(2)
        .set_frame_rate(MODEL_SAMPLE_RATE)
        .set_sample_width(2)
    )
    raw = np.asarray(segment.get_array_of_samples(), dtype=np.float32)
    interleaved: npt.NDArray[np.float32] = raw.reshape(-1, 2)
    samples: npt.NDArray[np.float32] = interleaved.T / 32768.0
    return samples


#: soundfile subtype for each resolved output bit depth.
_SUBTYPES: dict[str, str] = {"16": "PCM_16", "24": "PCM_24", "float": "FLOAT"}

#: Floating-point codecs ffprobe reports; FLAC cannot hold them.
_FLOAT_CODECS: frozenset[str] = frozenset(
    {"pcm_f32le", "pcm_f32be", "pcm_f64le", "pcm_f64be"}
)


def output_subtype(bit_depth: str, output_format: str = DEFAULT_FORMAT) -> str:
    """Return the soundfile subtype for a resolved *bit_depth* and format.

    Args:
        bit_depth: ``"16"``, ``"24"`` or ``"float"`` (a float source).
        output_format: ``"wav"`` or ``"flac"``.

    Returns:
        The subtype name; a float depth becomes ``PCM_24`` for FLAC, which has
        no floating-point encoding.

    Raises:
        ValueError: The format or depth is unknown.
    """
    if output_format not in OUTPUT_FORMATS:
        raise ValueError(
            f"unknown output format {output_format!r}; choose from "
            f"{list(OUTPUT_FORMATS)}"
        )
    subtype = _SUBTYPES.get(bit_depth)
    if subtype is None:
        raise ValueError(
            f"unknown bit depth {bit_depth!r}; choose from {list(_SUBTYPES)}"
        )
    if output_format == "flac" and subtype == "FLOAT":
        return "PCM_24"
    return subtype


def source_bit_depth(stream: StreamInfo, output_format: str = DEFAULT_FORMAT) -> str:
    """Return the resolved depth for ``--bit-depth source`` on *stream*.

    A floating-point WAV source stays float for WAV and becomes 24-bit PCM for
    FLAC; 24- or 32-bit integer PCM becomes 24-bit; anything else, including a
    lossy source whose decoder depth is not the file's, becomes 16-bit.
    """
    if stream.codec in _FLOAT_CODECS:
        return "float" if output_format == "wav" else "24"
    if stream.bit_depth is not None and stream.bit_depth >= 24:
        return "24"
    return "16"


def resample_audio(
    audio: npt.NDArray[np.float32] | Any,
    *,
    source_rate: int,
    target_rate: int,
) -> npt.NDArray[np.float32]:
    """Resample a ``(channels, samples)`` float array to *target_rate*.

    Returns the input array unchanged when the rates match.  Uses SciPy's
    polyphase resampler over the rational ratio, so a 44.1 kHz stem written at
    the source's 48 kHz keeps its duration.

    Raises:
        ValueError: Either rate is not a positive number.
    """
    array = np.asarray(audio, dtype=np.float32)
    if source_rate == target_rate:
        return array
    if source_rate <= 0 or target_rate <= 0:
        raise ValueError(
            f"sample rates must be positive; got {source_rate} and {target_rate}"
        )
    factor = gcd(int(source_rate), int(target_rate))
    up = int(target_rate) // factor
    down = int(source_rate) // factor
    resampled = resample_poly(array, up, down, axis=-1)
    return np.ascontiguousarray(resampled, dtype=np.float32)


def scale_to_peak(
    audio: npt.NDArray[np.float32] | Any,
) -> tuple[npt.NDArray[np.float32], float]:
    """Return *audio* scaled so its peak is at most 1.0, and the gain in dB.

    The reduction is ``0.0`` when the peak already fits (or the array is
    empty); otherwise it is the negative dB value that was applied.
    """
    array = np.asarray(audio, dtype=np.float32)
    peak = float(np.max(np.abs(array))) if array.size else 0.0
    if peak > 1.0:
        scaled = (array / peak).astype(np.float32, copy=False)
        return scaled, float(20.0 * np.log10(1.0 / peak))
    return array, 0.0


def build_two_stem(
    arrays: Mapping[str, Any], model_stems: Sequence[str]
) -> tuple[npt.NDArray[np.float32], float]:
    """Return the non-vocal sum for two-stem mode and its peak-scaling gain.

    The sum is the unclipped float sum of every model stem except ``vocals``.
    When its peak exceeds 0 dBFS it is scaled by that peak so nothing clips,
    and the reduction is returned in dB (``0.0`` when the sum already fits).

    Raises:
        ValueError: No non-vocal stem is named, or the shapes disagree.
    """
    non_vocal = [name for name in model_stems if name != "vocals"]
    if not non_vocal:
        raise ValueError("two-stem mode needs at least one non-vocal stem")
    missing = [name for name in model_stems if name not in arrays]
    if missing:
        raise ValueError(f"no audio for stem(s) {missing}")
    first = np.asarray(arrays[non_vocal[0]], dtype=np.float32)
    total = np.zeros(first.shape, dtype=np.float32)
    for name in model_stems:
        array = np.asarray(arrays[name], dtype=np.float32)
        if array.shape != total.shape:
            raise ValueError(
                f"stem {name!r} has shape {array.shape}, expected {total.shape}"
            )
        if name != "vocals":
            np.add(total, array, out=total)
    return scale_to_peak(total)


def separate(
    path: str,
    *,
    model: str = DEFAULT_MODEL,
    device: str = "auto",
    stems: Sequence[str] | None = None,
    two_stem: bool = False,
) -> SeparatedTrack:
    """Separate *path* into its stems with Demucs.

    Args:
        path: Source audio file.
        model: Demucs model name, one of ``MODEL_CHOICES``.
        device: ``"auto"``, ``"cpu"`` or ``"cuda"``.
        stems: Stems to keep; ``None`` keeps every stem of the model (or both
            two-stem names when ``two_stem`` is set).
        two_stem: Build ``vocals`` and ``instrumental`` (the float sum of every
            non-vocal model stem, peak-scaled when it would clip).

    Returns:
        A :class:`SeparatedTrack` whose arrays are float32 in -1..1, with the
        instrumental's peak-scaling gain in dB when it was scaled.

    Raises:
        AudioMissingDependencyError: Demucs (or torch) is not installed.
        ValueError: The model or stem selection is invalid.
    """
    require_demucs()
    if model not in MODEL_CHOICES:
        raise ValueError(f"unknown model {model!r}; choose from {list(MODEL_CHOICES)}")
    selected = normalise_stems(
        tuple(stems) if stems else None, model=model, two_stem=two_stem
    )
    model_stems = stems_for_model(model)
    info = device_for(device)

    import torch

    separator = _separator(model, info.device)
    samples = _load_audio(path)
    tensor = torch.from_numpy(samples)
    _origin, separated = separator.separate_tensor(tensor, MODEL_SAMPLE_RATE)

    def _array(stem: str) -> Any:
        if stem not in separated:
            raise ValueError(
                f"model {model!r} returned no {stem!r} stem (got {sorted(separated)})"
            )
        value = separated[stem]
        array = value.detach().cpu().numpy() if hasattr(value, "detach") else value
        return np.ascontiguousarray(array, dtype=np.float32)

    kept: dict[str, Any] = {}
    gain_db = 0.0
    if two_stem:
        # The instrumental needs every non-vocal stem, and the vocal output
        # needs the vocal stem, even when only one of the two is kept.
        arrays = {name: _array(name) for name in model_stems}
        instrumental, gain_db = build_two_stem(arrays, model_stems)
        for stem in selected:
            kept[stem] = arrays[stem] if stem == "vocals" else instrumental
    else:
        for stem in selected:
            kept[stem] = _array(stem)
    return SeparatedTrack(
        sample_rate=MODEL_SAMPLE_RATE,
        stems=kept,
        instrumental_gain_db=gain_db,
    )


def mix_stems(
    stems: Mapping[str, Any], names: Sequence[str] | None = None
) -> npt.NDArray[np.float32]:
    """Return the sample-wise sum of *names*, clipped to -1..1.

    Args:
        stems: Stem name to a ``(channels, samples)`` float array.
        names: Stems to include; ``None`` includes every stem present.

    Returns:
        The summed mix, same shape as the inputs.

    Raises:
        ValueError: No stem was selected, or the shapes disagree.
    """
    chosen = list(names) if names is not None else list(stems)
    if not chosen:
        raise ValueError("a mix needs at least one stem")
    missing = [name for name in chosen if name not in stems]
    if missing:
        raise ValueError(f"no audio for stem(s) {missing}")
    first = np.asarray(stems[chosen[0]], dtype=np.float32)
    total = np.zeros_like(first)
    for name in chosen:
        array = np.asarray(stems[name], dtype=np.float32)
        if array.shape != total.shape:
            raise ValueError(
                f"stem {name!r} has shape {array.shape}, expected {total.shape}"
            )
        np.add(total, array, out=total)
    clipped: npt.NDArray[np.float32] = np.clip(total, -1.0, 1.0).astype(
        np.float32, copy=False
    )
    return clipped


def write_stem(
    audio: npt.NDArray[np.float32] | Any,
    sample_rate: int,
    path: Path,
    *,
    output_format: str = DEFAULT_FORMAT,
    bit_depth: str = DEFAULT_BIT_DEPTH,
) -> None:
    """Write one stem array to *path* through ``soundfile``.

    Args:
        audio: ``(channels, samples)`` or ``(samples,)`` float array in -1..1.
        sample_rate: Sample rate of *audio*.
        path: Destination file; its parent directory is created.
        output_format: ``"wav"`` or ``"flac"``.
        bit_depth: Resolved depth: ``"16"``, ``"24"`` or ``"float"``.  Float
            writes 32-bit float WAV, and 24-bit PCM when the container is
            FLAC.  Integer PCM clips to full scale so a hot sample cannot wrap.

    Raises:
        ValueError: The format or bit depth is unknown.
        OSError: The destination cannot be created or written.
    """
    subtype = output_subtype(bit_depth, output_format)
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 1:
        array = np.stack([array, array], axis=0)
    if subtype.startswith("PCM"):
        array = np.clip(array, -1.0, 1.0)
    data = np.ascontiguousarray(array.T)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(
        str(path),
        data,
        int(sample_rate),
        format=output_format.upper(),
        subtype=subtype,
    )


def describe_device(info: DeviceInfo) -> str:
    """Return the short device caption for progress and completion lines."""
    if info.device == CUDA:
        return f"CUDA ({info.name})"
    return "CPU"
