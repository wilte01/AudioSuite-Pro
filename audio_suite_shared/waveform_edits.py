"""waveform_edits.py — sample-domain edits on one audio buffer, plus undo.

The Waveform Editor changes the samples themselves: it crops, deletes, pastes,
fades, gains and normalises.  Every operation here is pure: it takes a
``(channels, samples)`` floating-point array, never mutates it, and returns a
new buffer with an :class:`EditReport` measured from that buffer.  Buffers stay
in float64 at the source sample rate, so a chain of edits is not rounded at
each step and the file's bit depth is applied once, when the result is saved.

Selections are :class:`~audio_suite_shared.trace_selection.TimeSelection`
values in frames; a selection made for another buffer length is refused, not
rescaled.  Silence is reported as ``-inf`` dBFS, which is the truthful level of
a digital zero.

Undo is :class:`EditHistory`: an in-memory list of buffers bounded to
:data:`MAX_HISTORY` steps, in the same shape as the Spectral Repair editor's
history.  Buffers kept by the history are treated as immutable.

Changed in 3.6.0: new module — the shared waveform edit engine and edit history
(PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

from audio_suite_shared.trace_selection import TimeSelection

FloatBuffer = npt.NDArray[np.float64]
FadeCurve = Literal["linear", "equal_power"]

#: Edits kept in one window's history.  A waveform edit is a deliberate change,
#: not a keystroke, so fifty steps is a session's worth; an unbounded list would
#: hold fifty copies of the whole recording and never give the memory back.
MAX_HISTORY = 50

__all__ = [
    "MAX_HISTORY",
    "EditError",
    "EditHistory",
    "EditReport",
    "EditResult",
    "EditStep",
    "FadeCurve",
    "FloatBuffer",
    "copy_selection",
    "crop",
    "delete",
    "fade_in",
    "fade_out",
    "gain",
    "measure_buffer",
    "normalise",
    "paste",
]


class EditError(ValueError):
    """An edit or a buffer that cannot be used as asked."""


@dataclass(frozen=True)
class EditReport:
    """Measurements of the buffer an edit produced.

    Attributes:
        duration_s: Length in seconds at the buffer's sample rate.
        sample_count: Number of frames (samples per channel).
        channels: Number of channels.
        peak_dbfs: Highest absolute sample value in dBFS; ``-inf`` for silence.
        rms_dbfs: Root-mean-square level in dBFS; ``-inf`` for silence.
    """

    duration_s: float
    sample_count: int
    channels: int
    peak_dbfs: float
    rms_dbfs: float


@dataclass(frozen=True)
class EditResult:
    """A new buffer and the report measured from it.

    Attributes:
        audio: The edited buffer, shaped ``(channels, samples)``.
        report: Measurements of *audio*.
    """

    audio: FloatBuffer
    report: EditReport


@dataclass(frozen=True)
class EditStep:
    """One state of the edited audio, and what produced it.

    Attributes:
        label: The operation that made this step (``"original"`` for the
            buffer as opened).
        audio: The buffer at this step, shaped ``(channels, samples)``.
        report: What the operation measured, when this step is an edit.
    """

    label: str
    audio: FloatBuffer
    report: EditReport | None = None


def _validated_buffer(audio: npt.ArrayLike, *, name: str = "audio") -> FloatBuffer:
    """Return *audio* as a finite float64 ``(channels, samples)`` buffer.

    A float64 input is used without copying: every edit builds its own new
    buffer, so copying here would double the memory traffic.  Callers that
    keep a buffer (the edit history) copy it themselves.

    Args:
        audio: The candidate buffer.
        name: Name the buffer in an error message (``"audio"`` or
            ``"clipboard"``).

    Returns:
        A float64 view or conversion of *audio*, shaped ``(channels, samples)``.

    Raises:
        EditError: If the array is not two-dimensional, is not floating point,
            is empty, or holds a non-finite value.
    """
    array = np.asarray(audio)
    if array.ndim != 2:
        raise EditError(
            f"The {name} must be a (channels, samples) array, not shape {array.shape}."
        )
    channels, samples = array.shape
    if channels < 1 or samples < 1:
        raise EditError(
            f"The {name} must hold at least one channel and one sample, not "
            f"shape {array.shape}."
        )
    if array.dtype.kind != "f":
        raise EditError(
            f"The {name} samples must be floating point, not {array.dtype}."
        )
    buffer: FloatBuffer = np.asarray(array, dtype=np.float64)
    if not bool(np.isfinite(buffer).all()):
        raise EditError(f"The {name} samples must all be finite numbers.")
    return buffer


def _copied_buffer(audio: npt.ArrayLike, *, name: str = "audio") -> FloatBuffer:
    """Return a private float64 copy of *audio* for the edit history."""
    copied: FloatBuffer = np.array(
        _validated_buffer(audio, name=name), dtype=np.float64, copy=True
    )
    return copied


def _validate_sample_rate(sample_rate: int) -> None:
    """Refuse a sample rate that is not a positive whole number."""
    if (
        isinstance(sample_rate, bool)
        or not isinstance(sample_rate, int)
        or sample_rate <= 0
    ):
        raise EditError(
            "The sample rate must be a positive whole number of frames per "
            f"second, not {sample_rate!r}."
        )


def _as_finite_number(value: float, *, name: str) -> float:
    """Return *value* as a float, refusing a non-number or non-finite value."""
    if isinstance(value, bool):
        raise EditError(f"{name} must be a number, not {value!r}.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise EditError(f"{name} must be a number, not {value!r}.") from exc
    if not math.isfinite(number):
        raise EditError(f"{name} must be finite, not {value!r}.")
    return number


def _selection_bounds(audio: FloatBuffer, selection: TimeSelection) -> tuple[int, int]:
    """Return the selection's ``(start, end)`` frames for *audio*.

    Raises:
        EditError: If *selection* is not a :class:`TimeSelection` or was made
            for another buffer length.
    """
    if not isinstance(selection, TimeSelection):
        raise EditError(
            f"A selection must be a TimeSelection, not {type(selection).__name__}."
        )
    total = int(audio.shape[1])
    if selection.total_frames != total:
        raise EditError(
            f"The selection was made for {selection.total_frames} frames but "
            f"the audio has {total}."
        )
    selection.validate()
    return selection.start_frame, selection.end_frame


def measure_buffer(buffer: FloatBuffer, sample_rate: int) -> EditReport:
    """Measure *buffer* into an :class:`EditReport`."""
    absolute: FloatBuffer = np.abs(buffer)
    peak = float(np.max(absolute))
    squares: FloatBuffer = np.multiply(buffer, buffer)
    mean_square = float(np.mean(squares))
    rms = math.sqrt(mean_square)
    peak_db = 20.0 * math.log10(peak) if peak > 0.0 else float("-inf")
    rms_db = 20.0 * math.log10(rms) if rms > 0.0 else float("-inf")
    frames = int(buffer.shape[1])
    return EditReport(
        duration_s=frames / sample_rate,
        sample_count=frames,
        channels=int(buffer.shape[0]),
        peak_dbfs=peak_db,
        rms_dbfs=rms_db,
    )


def _fade_envelope(length: int, curve: FadeCurve, *, fade_in: bool) -> FloatBuffer:
    """Return the gain envelope of a fade over *length* frames.

    The endpoints are exact: a fade-in starts at 0 and ends at 1, and a
    fade-out starts at 1 and ends at 0.  The equal-power curve is a quarter
    sine wave, so its midpoint is ``1/sqrt(2)`` (about -3.01 dB) and the
    fade-out is the exact mirror of the fade-in.
    """
    if curve not in ("linear", "equal_power"):
        raise EditError(
            f"The fade curve must be 'linear' or 'equal_power', not {curve!r}."
        )
    if length < 2:
        raise EditError("A fade needs at least 2 frames.")
    progress: FloatBuffer = np.linspace(0.0, 1.0, length, dtype=np.float64)
    envelope: FloatBuffer
    if fade_in:
        if curve == "linear":
            return progress
        envelope = np.sin(progress * (math.pi / 2.0))
        return envelope
    if curve == "linear":
        envelope = 1.0 - progress
        return envelope
    envelope = np.sin((1.0 - progress) * (math.pi / 2.0))
    return envelope


def crop(
    audio: npt.ArrayLike, selection: TimeSelection, *, sample_rate: int
) -> EditResult:
    """Return only the selected frames.

    Args:
        audio: The ``(channels, samples)`` buffer to crop.
        selection: The frames to keep.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The cropped buffer and its report.

    Raises:
        EditError: If *audio*, *sample_rate* or *selection* is not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    start, end = _selection_bounds(buffer, selection)
    edited: FloatBuffer = np.array(buffer[:, start:end], dtype=np.float64, copy=True)
    return EditResult(edited, measure_buffer(edited, sample_rate))


def delete(
    audio: npt.ArrayLike, selection: TimeSelection, *, sample_rate: int
) -> EditResult:
    """Return the buffer without the selected frames.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        selection: The frames to remove.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The shortened buffer and its report.

    Raises:
        EditError: If the edit would remove all the audio, or if *audio*,
            *sample_rate* or *selection* is not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    start, end = _selection_bounds(buffer, selection)
    if start == 0 and end == int(buffer.shape[1]):
        raise EditError("Deleting that selection would remove all the audio.")
    edited: FloatBuffer = np.concatenate((buffer[:, :start], buffer[:, end:]), axis=1)
    return EditResult(edited, measure_buffer(edited, sample_rate))


def copy_selection(
    audio: npt.ArrayLike, selection: TimeSelection, *, sample_rate: int
) -> EditResult:
    """Return an independent copy of the selected frames and its report.

    The copy is the in-window clipboard: editing it cannot change *audio*, and
    :func:`paste` inserts it at a frame.

    Args:
        audio: The ``(channels, samples)`` buffer to copy from.
        selection: The frames to copy.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        A new buffer holding the selected frames and its report.

    Raises:
        EditError: If *audio*, *sample_rate* or *selection* is not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    start, end = _selection_bounds(buffer, selection)
    copied: FloatBuffer = np.array(buffer[:, start:end], dtype=np.float64, copy=True)
    return EditResult(copied, measure_buffer(copied, sample_rate))


def paste(
    audio: npt.ArrayLike,
    clipboard: npt.ArrayLike,
    at_frame: int,
    *,
    sample_rate: int,
) -> EditResult:
    """Insert *clipboard* into *audio* at *at_frame*.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        clipboard: The frames to insert, shaped ``(channels, samples)``.
        at_frame: Frame before which the clipboard goes; the audio's length
            appends it.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The longer buffer and its report.

    Raises:
        EditError: If the clipboard's channel count differs, the position lies
            outside ``0..samples``, or any argument is not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    clip = _validated_buffer(clipboard, name="clipboard")
    if clip.shape[0] != buffer.shape[0]:
        raise EditError(
            f"The clipboard has {clip.shape[0]} channel(s) but the audio has "
            f"{buffer.shape[0]}."
        )
    if isinstance(at_frame, bool) or not isinstance(at_frame, int):
        raise EditError(
            f"The paste position must be a whole number of frames, not {at_frame!r}."
        )
    total = int(buffer.shape[1])
    if at_frame < 0 or at_frame > total:
        raise EditError(
            "The paste position must be between frame 0 and frame "
            f"{total}, not {at_frame}."
        )
    edited: FloatBuffer = np.concatenate(
        (buffer[:, :at_frame], clip, buffer[:, at_frame:]), axis=1
    )
    return EditResult(edited, measure_buffer(edited, sample_rate))


def _apply_fade(
    audio: npt.ArrayLike,
    selection: TimeSelection,
    curve: FadeCurve,
    *,
    fade_in: bool,
    sample_rate: int,
) -> EditResult:
    """Apply a fade envelope to *selection* and measure the result."""
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    start, end = _selection_bounds(buffer, selection)
    envelope = _fade_envelope(end - start, curve, fade_in=fade_in)
    edited: FloatBuffer = buffer.copy()
    edited[:, start:end] = edited[:, start:end] * envelope
    return EditResult(edited, measure_buffer(edited, sample_rate))


def fade_in(
    audio: npt.ArrayLike,
    selection: TimeSelection,
    curve: FadeCurve = "linear",
    *,
    sample_rate: int,
) -> EditResult:
    """Fade the selected frames in from silence.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        selection: The frames the fade covers.
        curve: ``"linear"`` or ``"equal_power"``.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The edited buffer and its report.

    Raises:
        EditError: If the selection is shorter than 2 frames, the curve is
            unknown, or any argument is not usable.
    """
    return _apply_fade(audio, selection, curve, fade_in=True, sample_rate=sample_rate)


def fade_out(
    audio: npt.ArrayLike,
    selection: TimeSelection,
    curve: FadeCurve = "linear",
    *,
    sample_rate: int,
) -> EditResult:
    """Fade the selected frames out to silence.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        selection: The frames the fade covers.
        curve: ``"linear"`` or ``"equal_power"``.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The edited buffer and its report.

    Raises:
        EditError: If the selection is shorter than 2 frames, the curve is
            unknown, or any argument is not usable.
    """
    return _apply_fade(audio, selection, curve, fade_in=False, sample_rate=sample_rate)


def gain(
    audio: npt.ArrayLike,
    gain_db: float,
    selection: TimeSelection | None = None,
    *,
    sample_rate: int,
) -> EditResult:
    """Apply a gain in decibels to the whole buffer or to a selection.

    The buffer is floating point, so no clipping or limiting is applied here;
    a level above 0 dBFS is kept and the save path decides how it is written.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        gain_db: Gain in decibels; positive is louder and negative is quieter.
        selection: Frames to change, or ``None`` for the whole buffer.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The gained buffer and its report.

    Raises:
        EditError: If the gain is not finite or too large to apply, if it would
            overflow a sample, or if *audio*, *sample_rate* or *selection* is
            not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    gain_value = _as_finite_number(gain_db, name="The gain")
    if abs(gain_value) > 1000.0:
        raise EditError(f"A gain of {gain_value} dB is too large to apply.")
    factor = 10.0 ** (gain_value / 20.0)
    if not math.isfinite(factor):
        raise EditError(f"A gain of {gain_value} dB is too large to apply.")
    bounds = None if selection is None else _selection_bounds(buffer, selection)
    with np.errstate(over="ignore", invalid="ignore"):
        if bounds is None:
            edited: FloatBuffer = buffer * factor
        else:
            start, end = bounds
            edited = buffer.copy()
            edited[:, start:end] = edited[:, start:end] * factor
    if not bool(np.isfinite(edited).all()):
        raise EditError(f"A gain of {gain_value} dB would overflow the audio samples.")
    return EditResult(edited, measure_buffer(edited, sample_rate))


def normalise(
    audio: npt.ArrayLike,
    target_dbfs: float = -1.0,
    selection: TimeSelection | None = None,
    *,
    sample_rate: int,
) -> EditResult:
    """Peak-normalise the whole buffer or a selection to *target_dbfs*.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        target_dbfs: Peak level to reach; a finite value no higher than 0 dBFS.
        selection: Frames to normalise, or ``None`` for the whole buffer.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        The normalised buffer and its report.

    Raises:
        EditError: If the target is above 0 dBFS or not finite, the affected
            audio is silent or its peak too small to normalise, or *audio*,
            *sample_rate* or *selection* is not usable.
    """
    _validate_sample_rate(sample_rate)
    buffer = _validated_buffer(audio)
    target = _as_finite_number(target_dbfs, name="The target peak")
    if target > 0.0:
        raise EditError(f"The target peak must be 0 dBFS or lower, not {target} dBFS.")
    if selection is None:
        start, end = 0, int(buffer.shape[1])
        where = "audio"
    else:
        start, end = _selection_bounds(buffer, selection)
        where = "selection"
    region: FloatBuffer = buffer[:, start:end]
    region_absolute: FloatBuffer = np.abs(region)
    peak = float(np.max(region_absolute))
    if peak <= 0.0:
        raise EditError(f"The {where} is silent, so its peak cannot be normalised.")
    target_linear = 10.0 ** (target / 20.0)
    if target_linear <= 0.0:
        raise EditError(f"The target peak of {target} dBFS is too low to apply.")
    try:
        factor = target_linear / peak
    except OverflowError:
        factor = math.inf
    if not math.isfinite(factor):
        raise EditError(
            "The peak is too small to normalise to that level without overflowing."
        )
    edited: FloatBuffer = buffer.copy()
    scaled: FloatBuffer = region * factor
    edited[:, start:end] = scaled
    return EditResult(edited, measure_buffer(edited, sample_rate))


class EditHistory:
    """The bounded undo/redo stack of one opened buffer."""

    def __init__(self, audio: npt.ArrayLike, report: EditReport | None = None) -> None:
        """Open a history whose first step is the buffer as it was loaded.

        Args:
            audio: The initial ``(channels, samples)`` buffer.
            report: Measurements of the initial buffer, when known.

        Raises:
            EditError: If *audio* is not a valid buffer.
        """
        self._steps: list[EditStep] = [
            EditStep("original", _copied_buffer(audio), report)
        ]
        self._index = 0
        self._base_dropped = False

    @property
    def current(self) -> EditStep:
        """Return the step the window is showing."""
        return self._steps[self._index]

    @property
    def original(self) -> EditStep:
        """Return the oldest step the history still holds.

        This is the buffer as opened until older steps are dropped at the
        :data:`MAX_HISTORY` bound.
        """
        return self._steps[0]

    @property
    def can_undo(self) -> bool:
        """Return whether an earlier step exists."""
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        """Return whether a step was undone and can be re-applied."""
        return self._index < len(self._steps) - 1

    @property
    def labels(self) -> list[str]:
        """Return the labels of the applied edits above the oldest step.

        The labels are ordered oldest first.
        """
        return [step.label for step in self._steps[1 : self._index + 1]]

    @property
    def is_modified(self) -> bool:
        """Return whether the document differs from the buffer as loaded."""
        return self._index > 0 or self._base_dropped

    def push(
        self,
        audio: npt.ArrayLike,
        label: str,
        report: EditReport | None = None,
    ) -> EditStep:
        """Record *audio* as the new current step.

        The redo trail is dropped, because a new edit from an undone state is a
        different future than the one that trail described.

        Args:
            audio: The edited ``(channels, samples)`` buffer.
            label: The operation's name, as the history shows it.
            report: The operation's measured report, if it has one.

        Returns:
            The step that was appended.

        Raises:
            EditError: If *audio* is not a valid buffer or changes the channel
                count, or if *label* is blank.
        """
        buffer = _copied_buffer(audio)
        channels = int(self._steps[0].audio.shape[0])
        if int(buffer.shape[0]) != channels:
            raise EditError(
                "An edit cannot change the channel count from "
                f"{channels} to {buffer.shape[0]}."
            )
        if not isinstance(label, str) or not label.strip():
            raise EditError("An edit step needs a label.")
        del self._steps[self._index + 1 :]
        step = EditStep(label, buffer, report)
        self._steps.append(step)
        if len(self._steps) > MAX_HISTORY + 1:
            # Drop the oldest step; the remaining first step becomes the base.
            # `_base_dropped` keeps `is_modified` true because the loaded
            # buffer is no longer in the history.
            del self._steps[0]
            self._base_dropped = True
        self._index = len(self._steps) - 1
        return step

    def undo(self) -> bool:
        """Step back one edit.

        Returns:
            True when the document moved, False at the oldest step.
        """
        if not self.can_undo:
            return False
        self._index -= 1
        return True

    def redo(self) -> bool:
        """Step forward one undone edit.

        Returns:
            True when the document moved, False at the newest step.
        """
        if not self.can_redo:
            return False
        self._index += 1
        return True
