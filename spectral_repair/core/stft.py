"""stft.py — a short-time Fourier transform that inverts exactly.

The whole tool rests on :func:`synthesise` being the inverse of
:func:`analyse`.  A windowed overlap-add with the wrong normalisation sounds
fine on a tone and destroys real material, so the reconstruction is the
weighted overlap-add form — accumulate each frame multiplied by the analysis
window and divide by the accumulated *squared* window — which is exact for any
window at any hop, instead of relying on a window/hop pair that happens to sum
to one.  ``test_stft.py`` measures the error rather than trusting the claim.

Nothing here is librosa's or scipy's convention by accident: the window, the hop
and the centring are arguments (:data:`DEFAULT_*` supplies the defaults), the
resulting grid is returned with the spectrogram (:attr:`Spectrogram.times`,
:attr:`Spectrogram.frequencies`), and the caller can therefore name a bin or a
frame without re-deriving the arithmetic.

Changed in 3.0.0: new module — explicit STFT/iSTFT with measured round-trip
identity (F-M2 order #4).

Changed in 3.3.1: the bin frequencies state their dtype.  ``np.fft.rfftfreq``
is annotated in numpy's stubs as returning ``dtype[floating[Any]]``, so the
strict check read the float64 array as an unbound floating type and refused
the return; the cast says the dtype the array already has, and nothing about
the check was relaxed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

#: FFT window size in samples.  2048 resolves ~21 Hz bins at 44.1 kHz, which
#: separates a hum harmonic from its neighbours without smearing transients.
DEFAULT_N_FFT = 2048

#: Samples between successive frames (75 % overlap at the default window).
DEFAULT_HOP_LENGTH = 512

#: The analysis window.  Periodic Hann is the tool's default: it leaks little,
#: and its weighted overlap-add normalisation never divides by zero at the
#: default hop.
DEFAULT_WINDOW = "hann"

#: Windows this module knows, so an unknown name is refused with the list.
WINDOWS: tuple[str, ...] = ("hann", "hamming", "rectangular")

FloatArray = npt.NDArray[np.float64]
ComplexArray = npt.NDArray[np.complex128]


class StftError(ValueError):
    """A transform parameter, a signal or a spectrogram that cannot be used."""


def window_values(window: str, n_fft: int) -> FloatArray:
    """Return the periodic window of length *n_fft* named *window*.

    Args:
        window: One of :data:`WINDOWS`.
        n_fft: Window length in samples.

    Returns:
        A float64 array of length ``n_fft``.

    Raises:
        StftError: If the window is unknown or the length is not positive.
    """
    if n_fft < 2:
        raise StftError(f"A window needs at least 2 samples, not {n_fft}.")
    if window == "hann":
        return np.hanning(n_fft + 1)[:-1].astype(np.float64)
    if window == "hamming":
        return np.hamming(n_fft + 1)[:-1].astype(np.float64)
    if window == "rectangular":
        return np.ones(n_fft, dtype=np.float64)
    raise StftError(f"Unknown window {window!r}; use one of {', '.join(WINDOWS)}.")


@dataclass(frozen=True)
class Spectrogram:
    """One analysis, on a grid the caller can address by bin and by frame.

    Attributes:
        data: Complex coefficients, shaped ``(frequency_bins, time_frames)``.
        sample_rate: The signal's sample rate in Hz.
        n_fft: Window length in samples.
        hop_length: Samples between frames.
        window: The analysis window's name.
        pad: Samples of padding added at each end by the centring.
        length: The analysed signal's length in samples, so :func:`synthesise`
            can return exactly the samples it was given.
    """

    data: ComplexArray
    sample_rate: int
    n_fft: int
    hop_length: int
    window: str
    pad: int
    length: int

    @property
    def bins(self) -> int:
        """Return the number of frequency bins."""
        return int(self.data.shape[0])

    @property
    def frames(self) -> int:
        """Return the number of time frames."""
        return int(self.data.shape[1])

    @property
    def frequencies(self) -> npt.NDArray[np.float64]:
        """Return each bin's centre frequency in Hz, ascending."""
        return np.fft.rfftfreq(self.n_fft, d=1.0 / self.sample_rate).astype(
            np.float64, copy=False
        )

    @property
    def times(self) -> npt.NDArray[np.float64]:
        """Return each frame's centre time in seconds, relative to the signal."""
        offsets = np.arange(self.frames, dtype=np.float64) * self.hop_length
        return (offsets - float(self.pad)) / float(self.sample_rate)


def _frames_of(padded: FloatArray, n_fft: int, hop_length: int) -> FloatArray:
    """Cut *padded* into overlapping frames, one row per frame."""
    count = 1 + (padded.size - n_fft) // hop_length
    offsets = hop_length * np.arange(count, dtype=np.int64)
    index = offsets[:, None] + np.arange(n_fft, dtype=np.int64)[None, :]
    return np.asarray(padded[index], dtype=np.float64)


def analyse(
    samples: Any,
    sample_rate: int,
    *,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
    window: str = DEFAULT_WINDOW,
    center: bool = True,
) -> Spectrogram:
    """Transform one mono signal into a spectrogram.

    Args:
        samples: The signal, as any array-like of numbers.  A ``(1, n)`` array
            is accepted as mono; any other multi-channel shape is refused
            because a repair decision about one channel cannot be applied to
            another.
        sample_rate: The signal's sample rate in Hz.
        n_fft: Window length in samples.
        hop_length: Samples between frames.
        window: One of :data:`WINDOWS`.
        center: Pad by ``n_fft // 2`` at each end so frame 0 is centred on
            sample 0.  Reflection padding is used where the signal is long
            enough to reflect; a signal shorter than the pad is zero-padded.

    Returns:
        A :class:`Spectrogram` whose grid is described by its own properties.

    Raises:
        StftError: If the sample rate, the window, the hop or the signal's
            shape cannot describe a transform.
    """
    if sample_rate <= 0:
        raise StftError(f"The sample rate must be positive, not {sample_rate}.")
    if n_fft < 2:
        raise StftError(f"The FFT size must be at least 2 samples, not {n_fft}.")
    if hop_length < 1:
        raise StftError(f"The hop length must be positive, not {hop_length}.")
    if hop_length > n_fft:
        raise StftError(
            f"The hop length ({hop_length}) cannot exceed the window ({n_fft})."
        )
    win = window_values(window, n_fft)

    signal = np.asarray(samples, dtype=np.float64)
    if signal.ndim == 2 and signal.shape[0] == 1:
        signal = signal[0]
    if signal.ndim != 1:
        raise StftError(
            f"analyse expects one mono channel, got an array shaped {signal.shape}."
        )
    length = int(signal.size)

    pad = n_fft // 2 if center else 0
    if pad and signal.size > pad:
        signal = np.pad(signal, (pad, pad), mode="reflect")
    elif pad:
        signal = np.pad(signal, (pad, pad), mode="constant")
    if signal.size < n_fft:
        signal = np.pad(signal, (0, n_fft - signal.size), mode="constant")

    frames = _frames_of(signal, n_fft, hop_length)
    data = np.fft.rfft(frames * win[None, :], axis=1).T.astype(np.complex128)
    return Spectrogram(
        data=data,
        sample_rate=int(sample_rate),
        n_fft=n_fft,
        hop_length=hop_length,
        window=window,
        pad=pad,
        length=length,
    )


def synthesise(
    spectrogram: Spectrogram,
    *,
    length: int | None = None,
    window: str | None = None,
) -> FloatArray:
    """Invert a spectrogram back to a mono signal.

    The frames are multiplied by the analysis window, summed back onto the
    sample grid and divided by the accumulated squared window, so the result is
    the analysed signal (or, after an edit, the signal that edit describes) and
    not a windowed approximation of it.

    Args:
        spectrogram: A spectrogram from :func:`analyse`, possibly with edited
            coefficients.
        length: Sample count to return.  ``None`` uses the analysed signal's
            own length; a shorter count trims, a longer one zero-pads.
        window: Window name to synthesise with.  ``None`` uses the name the
            analysis recorded, which is what makes the round trip exact.

    Returns:
        A float64 array of *length* samples.

    Raises:
        StftError: If the requested length is negative or the window unknown.
    """
    target = spectrogram.length if length is None else length
    if target < 0:
        raise StftError(f"The length must not be negative, not {target}.")
    win = window_values(
        spectrogram.window if window is None else window, spectrogram.n_fft
    )
    frames = (
        np.fft.irfft(spectrogram.data.T, n=spectrogram.n_fft, axis=1) * win[None, :]
    )
    total = (spectrogram.frames - 1) * spectrogram.hop_length + spectrogram.n_fft
    mixed = np.zeros(total, dtype=np.float64)
    weight = np.zeros(total, dtype=np.float64)
    squared = win * win
    for index in range(spectrogram.frames):
        start = index * spectrogram.hop_length
        mixed[start : start + spectrogram.n_fft] += frames[index]
        weight[start : start + spectrogram.n_fft] += squared
    rebuilt = np.divide(mixed, weight, out=np.zeros_like(mixed), where=weight > 1e-12)
    if spectrogram.pad:
        rebuilt = rebuilt[spectrogram.pad :]

    # The reflection padding reconstructs samples past the analysed length;
    # they are padding, not signal, so the result is clamped to the length that
    # was analysed before a longer request is padded with silence.
    signal = rebuilt[: spectrogram.length].copy()
    if signal.size > target:
        return signal[:target]
    return np.concatenate([signal, np.zeros(target - signal.size, dtype=np.float64)])


def magnitude(spectrogram: Spectrogram) -> FloatArray:
    """Return the spectrogram's magnitudes in linear amplitude."""
    return np.abs(spectrogram.data).astype(np.float64)


def energy_db(values: Any) -> float:
    """Return the energy of *values* in dB, floored instead of undefined.

    Args:
        values: Any array-like of complex or real samples.

    Returns:
        ``10 * log10(sum(|values|**2))``, floored at -240 dB for silence so a
        report can be printed and compared without handling ``-inf``.
    """
    array = np.asarray(values)
    if array.size == 0:
        return -240.0
    energy = float(np.sum(np.abs(array) ** 2))
    return 10.0 * math.log10(max(energy, 1e-24))


__all__ = [
    "ComplexArray",
    "DEFAULT_HOP_LENGTH",
    "DEFAULT_N_FFT",
    "DEFAULT_WINDOW",
    "FloatArray",
    "Spectrogram",
    "StftError",
    "WINDOWS",
    "analyse",
    "energy_db",
    "magnitude",
    "synthesise",
    "window_values",
]
