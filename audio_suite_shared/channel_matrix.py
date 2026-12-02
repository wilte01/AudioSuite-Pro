"""channel_matrix.py — the suite's one documented surround fold-down.

A 5.1 file is a mix, and folding it to stereo is a mixing decision.  The suite
therefore never folds one on its own: this module carries the one matrix it is
willing to publish, names the standard it comes from, and states the headroom
it applies.  Every surface that offers a fold asks this module, so two tools
cannot disagree about the coefficients.

The published rule is ITU-R BS.775, for the 5.x family only::

    L = FL + 0.707 * FC + 0.707 * SL
    R = FR + 0.707 * FC + 0.707 * SR

The centre and the surrounds enter at ``1/sqrt(2)`` (-3.01 dB), and the LFE
channel is left out: BS.775 folds the five full-band channels, and the
low-frequency effects channel is not part of the stereo mix.  ``include_lfe``
adds it at the same -3.01 dB as an explicit, documented choice rather than a
default.

The headroom rule is the worst case, not the measured peak: the loudest an
output channel can be is the sum of its coefficients' magnitudes, so the whole
fold is attenuated by that sum (1 + 2 * 0.707 = 2.414, i.e. -7.66 dB for 5.1)
and no source within full scale can clip the result.  The applied attenuation
is reported with the rule, because a downmix that quietly loses 7.66 dB is a
different deliverable from one that does not.

No upmix is offered.  A stereo-to-surround pass that filled the centre and the
surrounds would either invent content or decorrelate it, which is a product
decision this phase does not take; a caller that needs stereo in a 5.1
container writes the pair through the channel-preserving path instead.

Changed in 3.1.0: new module (F-M3 phase 1, PLAN_2026-11-03_3.1.0 feature wave
4 optional, section 2.2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from .audio_conversion import clip_to_range
from .audio_formats import channel_map
from .exceptions import AudioConfigValueError

#: One 2-D float array, ``(channels, frames)``.
ChannelArray = npt.NDArray[np.float64]

#: The coefficient the centre and the surrounds enter at: -3.01 dB.
FOLD_COEFFICIENT = 1.0 / math.sqrt(2.0)

#: The coefficient the LFE enters at when a caller asks for it explicitly.
LFE_COEFFICIENT = FOLD_COEFFICIENT

#: The sentence a matrix description carries about the LFE's default absence.
#: Short on purpose: it is repeated on every per-file line and in the report's
#: header, and the module docstring and the user guide carry the full reason.
LFE_EXCLUSION = "LFE excluded (BS.775 folds the five full-band channels)"

#: The standard the coefficients come from, named wherever they are reported.
STANDARD = "ITU-R BS.775"

#: The layouts this suite publishes a fold for.  The four share one coefficient
#: table: positions 5/6 are 0.707 whether they are back (BL/BR) or side (SL/SR)
#: surrounds, and position 4 is the LFE, which is excluded by default.
DOWNMIX_LAYOUTS: tuple[str, ...] = ("5.0", "5.0(side)", "5.1", "5.1(side)")

#: The coefficient pair (left, right) each channel role enters at.  This is the
#: whole matrix: a role that is not here has no published coefficient, and a
#: layout carrying one is refused rather than folded with an invented value.
_ROLE_COEFFICIENTS: dict[str, tuple[float, float]] = {
    "FL": (1.0, 0.0),
    "FR": (0.0, 1.0),
    "FC": (FOLD_COEFFICIENT, FOLD_COEFFICIENT),
    "BL": (FOLD_COEFFICIENT, 0.0),
    "SL": (FOLD_COEFFICIENT, 0.0),
    "BR": (0.0, FOLD_COEFFICIENT),
    "SR": (0.0, FOLD_COEFFICIENT),
    "LFE": (0.0, 0.0),
}


def _coefficient(channel: str, side: str, include_lfe: bool) -> float:
    """Return one channel's coefficient for one output side.

    Args:
        channel: The source channel's role label (``FL``, ``FC``, ``BL``...).
        side: ``"left"`` or ``"right"``, the output channel being built.
        include_lfe: Whether the LFE channel joins the fold.

    Returns:
        The coefficient the channel contributes to *side*.
    """
    if channel == "LFE":
        return LFE_COEFFICIENT if include_lfe else 0.0
    left, right = _ROLE_COEFFICIENTS[channel]
    return left if side == "left" else right


def _term(channel: str, coefficient: float) -> str:
    """Return one ``FL``/``0.707 FC`` term of a matrix row."""
    if coefficient == 1.0:
        return channel
    return f"{coefficient:.3f} {channel}"


@dataclass(frozen=True)
class DownmixMatrix:
    """One published fold-down, with the headroom rule it implies.

    Attributes:
        source_layout: The layout name the matrix was built for (``5.1``);
            the matrix always produces stereo.
        channels: The source channel order, one label per input channel.
        coefficients: Two rows (left, right), one coefficient per input
            channel, in :attr:`channels` order.
    """

    source_layout: str
    channels: tuple[str, ...]
    coefficients: tuple[tuple[float, ...], ...]

    @property
    def worst_case_gain(self) -> float:
        """Return the largest possible sum of magnitudes for one output."""
        return max(sum(abs(value) for value in row) for row in self.coefficients)

    @property
    def gain_db(self) -> float:
        """Return the attenuating gain the headroom rule applies, in dB."""
        return -20.0 * math.log10(self.worst_case_gain)

    def describe(self) -> str:
        """Return the sentence a run report carries for this fold.

        The source channel count is deliberately not in the sentence: the 5.0
        and 5.1 matrices carry the same coefficients and the same headroom
        (only the surround labels differ), so one description covers both and a
        Dry Run (which has no file) states exactly what a live run will do.

        Returns:
            The standard, the two row equations, the LFE policy and the
            attenuation applied.
        """
        rows: list[str] = []
        for side, row in zip(("L", "R"), self.coefficients):
            terms = [
                _term(name, value) for name, value in zip(self.channels, row) if value
            ]
            rows.append(f"{side} = {' + '.join(terms)}")
        included = 0.0
        if "LFE" in self.channels:
            included = self.coefficients[0][self.channels.index("LFE")]
        lfe = f"LFE included at {included:.3f}" if included else LFE_EXCLUSION
        return (
            f"surround to stereo per {STANDARD}: {'; '.join(rows)}; {lfe}; "
            f"{self.gain_db:.2f} dB headroom so the worst case cannot clip"
        )


@dataclass(frozen=True)
class MatrixResult:
    """The audio a matrix produced, and the rule that produced it.

    Attributes:
        audio: The folded ``(channels, frames)`` float64 array.
        gain_db: The attenuation the headroom rule applied.
        clipped: True when the result left full scale after the headroom rule
            and was clamped.  A source within full scale cannot set it.
    """

    audio: ChannelArray
    gain_db: float
    clipped: bool = False


def downmix_matrix(layout: str, *, include_lfe: bool = False) -> DownmixMatrix:
    """Build the published fold for *layout*.

    Args:
        layout: A layout name from :data:`DOWNMIX_LAYOUTS`.
        include_lfe: Add the LFE channel at -3.01 dB instead of leaving it out.
            This is an explicit choice, not a variant of BS.775.

    Returns:
        The matrix, with one coefficient row per output channel.

    Raises:
        AudioConfigValueError: The layout is unknown, or has no published
            matrix here.
    """
    name = (layout or "").strip().lower()
    channels = channel_map(name)
    if channels is None or name not in DOWNMIX_LAYOUTS:
        known = ", ".join(DOWNMIX_LAYOUTS)
        raise AudioConfigValueError(
            f"No documented downmix for the layout {layout!r}; {STANDARD} is "
            f"published here for {known}.",
            context={"layout": layout, "documented": list(DOWNMIX_LAYOUTS)},
        )
    unknown = [channel for channel in channels if channel not in _ROLE_COEFFICIENTS]
    if unknown:
        raise AudioConfigValueError(
            f"The '{name}' layout carries {', '.join(unknown)}, which has no "
            f"documented {STANDARD} coefficient; refusing to invent one.",
            context={"layout": name, "channels": list(channels)},
        )
    rows = tuple(
        tuple(_coefficient(channel, side, include_lfe) for channel in channels)
        for side in ("left", "right")
    )
    return DownmixMatrix(source_layout=name, channels=channels, coefficients=rows)


def apply_matrix(
    audio: npt.NDArray[np.floating[Any]], matrix: DownmixMatrix
) -> MatrixResult:
    """Fold *audio* through *matrix*, applying the headroom rule.

    The samples are weighted by the matrix and then attenuated by the matrix's
    worst-case gain, so a source within ``[-1, 1]`` cannot clip the result.

    Args:
        audio: The decoded samples, channel-major and normalised.
        matrix: The fold to apply.

    Returns:
        The folded array, the attenuation applied and whether it clamped.

    Raises:
        AudioConfigValueError: The array is not 2-D, holds no frames, or its
            channel count disagrees with the matrix.
    """
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim != 2:
        raise AudioConfigValueError(
            "A downmix expects a (channels, frames) array, got "
            f"{samples.ndim} dimension(s).",
            context={"dimensions": samples.ndim},
        )
    if samples.shape[0] != len(matrix.channels):
        raise AudioConfigValueError(
            f"The '{matrix.source_layout}' matrix reads {len(matrix.channels)} "
            f"channels and the audio carries {samples.shape[0]}; refusing to "
            "fold a stream the matrix does not describe.",
            context={
                "layout": matrix.source_layout,
                "channels": int(samples.shape[0]),
                "matrix_channels": len(matrix.channels),
            },
        )
    if samples.shape[1] == 0:
        raise AudioConfigValueError(
            "A downmix needs at least one frame of audio; the file decoded empty.",
            context={"frames": 0},
        )

    weights = np.asarray(matrix.coefficients, dtype=np.float64)
    mixed: ChannelArray = weights @ samples
    attenuation = 10.0 ** (matrix.gain_db / 20.0)
    scaled: ChannelArray = mixed * attenuation
    peak = float(np.max(np.abs(scaled))) if scaled.size else 0.0
    if peak <= 1.0:
        return MatrixResult(audio=scaled, gain_db=matrix.gain_db)
    clamped: ChannelArray = np.asarray(clip_to_range(scaled), dtype=np.float64)
    return MatrixResult(audio=clamped, gain_db=matrix.gain_db, clipped=True)


def downmix_to_stereo(
    audio: npt.NDArray[np.floating[Any]],
    layout: str,
    *,
    include_lfe: bool = False,
) -> MatrixResult:
    """Fold a 5.0/5.1 array to stereo with the published matrix.

    Args:
        audio: The decoded samples, channel-major and normalised.
        layout: The source layout name.
        include_lfe: Add the LFE channel at -3.01 dB instead of leaving it out.

    Returns:
        The folded array and the rule that produced it.

    Raises:
        AudioConfigValueError: The layout has no published matrix, or the audio
            does not match it.
    """
    return apply_matrix(audio, downmix_matrix(layout, include_lfe=include_lfe))
