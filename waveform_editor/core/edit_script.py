"""edit_script.py — parse and apply a waveform edit script.

An edit script is a short text grammar the command line, the Master Driver
card and the tests all share.  Every edit resolves against the current buffer,
so a chain such as ``delete:0-1,gain:-3`` measures the second edit on the audio
the first one produced.

Grammar (seconds; ``end`` means the current end of the buffer)::

    crop:START-END
    delete:START-END
    copy:START-END
    paste:AT
    fade-in:START-END[:linear|equal_power]
    fade-out:START-END[:linear|equal_power]
    gain:DB[:START-END]
    normalise:TARGET_DB[:START-END]

Several edits are separated by commas.  ``copy`` fills an in-memory clipboard
for the file being processed; ``paste`` inserts it and fails when nothing has
been copied yet.

Changed in 3.6.0: new module — the Waveform Editor edit-script grammar
(PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
import numpy.typing as npt

from audio_suite_shared.trace_selection import SelectionError, TimeSelection
from audio_suite_shared.waveform_edits import (
    EditError,
    EditReport,
    EditResult,
    FadeCurve,
    FloatBuffer,
    copy_selection,
    crop,
    delete,
    fade_in,
    fade_out,
    gain,
    normalise,
    paste,
)
from audio_suite_shared.waveform_edits import (
    measure_buffer as shared_measure_buffer,
)

#: Every operation an edit script may name.
OPERATIONS: tuple[str, ...] = (
    "crop",
    "delete",
    "copy",
    "paste",
    "fade-in",
    "fade-out",
    "gain",
    "normalise",
)

#: The fade curves the engine understands.
FADE_CURVES: tuple[str, ...] = ("linear", "equal_power")

#: Operations that always need a start-end range.
_SELECTION_OPERATIONS = frozenset({"crop", "delete", "copy", "fade-in", "fade-out"})

#: Fade operations whose third field is the curve name.
_FADE_OPERATIONS = frozenset({"fade-in", "fade-out"})

__all__ = [
    "EditError",
    "FADE_CURVES",
    "OPERATIONS",
    "EditSpec",
    "ScriptResult",
    "apply_edit_script",
    "measure_buffer",
    "parse_edit_spec",
    "parse_edit_text",
]


@dataclass(frozen=True)
class EditSpec:
    """One parsed edit in a script.

    Attributes:
        operation: One of :data:`OPERATIONS`.
        text: The edit as the user wrote it, stripped of surrounding spaces.
        start_s: Selection start in seconds, for range edits.
        end_s: Selection end in seconds; ``None`` means the current end of
            the buffer, for range edits and ``gain``/``normalise`` with a
            selection.
        at_s: Paste position in seconds; ``None`` means the end of the buffer.
        curve: Fade curve, ``"linear"`` or ``"equal_power"``.
        db: Gain in dB or peak-normalisation target in dBFS.
        has_selection: Whether ``gain``/``normalise`` names a range.
    """

    operation: str
    text: str = ""
    start_s: float = 0.0
    end_s: float | None = None
    at_s: float | None = None
    curve: str = "linear"
    db: float = 0.0
    has_selection: bool = False


@dataclass(frozen=True)
class ScriptResult:
    """The buffer an edit script produced and its measurements.

    Attributes:
        audio: The edited ``(channels, samples)`` float64 buffer.
        report: Measurements of *audio*.
        labels: The edits applied, in order.
    """

    audio: FloatBuffer
    report: EditReport
    labels: tuple[str, ...]


def _parse_seconds(token: str, *, field: str) -> float:
    """Return *token* as a non-negative finite number of seconds."""
    text = token.strip()
    try:
        value = float(text)
    except ValueError as exc:
        raise EditError(
            f"The {field} must be a number of seconds or 'end', not {token!r}."
        ) from exc
    if not math.isfinite(value) or value < 0.0:
        raise EditError(
            f"The {field} must be a non-negative number of seconds, not {token!r}."
        )
    return value


def _parse_range(text: str, *, operation: str) -> tuple[float, float | None]:
    """Return ``(start_s, end_s)`` from a ``START-END`` range."""
    parts = text.split("-")
    if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
        raise EditError(
            f"{operation} needs a START-END range in seconds, for example "
            f"{operation}:0-10; got {text!r}."
        )
    start_text, end_text = parts
    if start_text.strip().lower() == "end":
        raise EditError(
            f"The start of {operation} must be a time in seconds, not 'end'."
        )
    start = _parse_seconds(start_text, field="start")
    if end_text.strip().lower() == "end":
        return start, None
    end = _parse_seconds(end_text, field="end")
    if end <= start:
        raise EditError(
            f"The end ({end:g}s) must be later than the start ({start:g}s)."
        )
    return start, end


def _parse_db(token: str, *, operation: str) -> float:
    """Return *token* as a finite dB value for *operation*."""
    try:
        value = float(token.strip())
    except ValueError as exc:
        raise EditError(f"{operation} needs a number in dB, got {token!r}.") from exc
    if not math.isfinite(value):
        raise EditError(f"{operation} needs a finite number in dB, got {token!r}.")
    if operation == "gain" and abs(value) > 1000.0:
        raise EditError(f"A gain of {value:g} dB is too large to apply.")
    if operation == "normalise" and value > 0.0:
        raise EditError(f"The target peak must be 0 dBFS or lower, not {value:g} dBFS.")
    return value


def parse_edit_spec(text: str) -> EditSpec:
    """Parse one edit specification.

    Args:
        text: One edit such as ``crop:0-10`` or ``gain:-3:0-5``.

    Returns:
        The parsed :class:`EditSpec`.

    Raises:
        EditError: If the text is empty, malformed, or names an unknown
            operation or curve.
    """
    stripped = text.strip()
    if not stripped:
        raise EditError("An edit cannot be empty.")
    if ":" not in stripped:
        raise EditError(
            f"Unknown edit {text!r}; write OPERATION:ARGUMENT, for example crop:0-10."
        )
    operation_text, rest = stripped.split(":", 1)
    operation = operation_text.strip().lower()
    rest = rest.strip()
    if operation not in OPERATIONS:
        raise EditError(
            f"Unknown edit operation {operation_text!r}; use one of "
            f"{', '.join(OPERATIONS)}."
        )
    if not rest:
        raise EditError(f"{operation} needs an argument, for example crop:0-10.")

    if operation in _SELECTION_OPERATIONS:
        if operation in _FADE_OPERATIONS:
            parts = rest.split(":")
            if len(parts) > 2:
                raise EditError(
                    f"{operation} takes START-END and an optional curve, not {rest!r}."
                )
            curve = parts[1].strip().lower() if len(parts) == 2 else "linear"
            if curve not in FADE_CURVES:
                raise EditError(
                    f"The fade curve must be 'linear' or 'equal_power', not {curve!r}."
                )
            start, end = _parse_range(parts[0], operation=operation)
            return EditSpec(
                operation=operation,
                text=stripped,
                start_s=start,
                end_s=end,
                curve=curve,
                has_selection=True,
            )
        start, end = _parse_range(rest, operation=operation)
        return EditSpec(
            operation=operation,
            text=stripped,
            start_s=start,
            end_s=end,
            has_selection=True,
        )

    if operation == "paste":
        if ":" in rest:
            raise EditError(
                f"paste takes one position in seconds or 'end', not {rest!r}."
            )
        if rest.lower() == "end":
            return EditSpec(operation="paste", text=stripped, at_s=None)
        return EditSpec(
            operation="paste",
            text=stripped,
            at_s=_parse_seconds(rest, field="paste position"),
        )

    parts = rest.split(":")
    if len(parts) > 2 or not parts[0].strip():
        raise EditError(
            f"{operation} takes a dB value and an optional START-END range, "
            f"not {rest!r}."
        )
    db = _parse_db(parts[0], operation=operation)
    if len(parts) == 1:
        return EditSpec(operation=operation, text=stripped, db=db)
    if not parts[1].strip():
        raise EditError(f"{operation} has an empty START-END range after the colon.")
    start, end = _parse_range(parts[1], operation=operation)
    return EditSpec(
        operation=operation,
        text=stripped,
        start_s=start,
        end_s=end,
        db=db,
        has_selection=True,
    )


def parse_edit_text(text: str) -> list[EditSpec]:
    """Parse a comma-separated edit script.

    Args:
        text: One or more edits separated by commas.

    Returns:
        The parsed edits, in order.

    Raises:
        EditError: If the text is blank, holds an empty entry, or any edit is
            malformed.
    """
    if not isinstance(text, str) or not text.strip():
        raise EditError("Give at least one edit, for example crop:0-10.")
    specs: list[EditSpec] = []
    for raw in text.split(","):
        if not raw.strip():
            raise EditError(
                "An edit list cannot contain an empty edit; remove the extra comma."
            )
        specs.append(parse_edit_spec(raw))
    return specs


def _frame_for(seconds: float, sample_rate: int, total: int) -> int:
    """Return *seconds* rounded to a frame and clamped to the buffer."""
    frame = int(round(seconds * sample_rate))
    return max(0, min(total, frame))


def _selection_for(spec: EditSpec, sample_rate: int, total: int) -> TimeSelection:
    """Resolve *spec*'s range against the current buffer."""
    start = _frame_for(spec.start_s, sample_rate, total)
    end = total if spec.end_s is None else _frame_for(spec.end_s, sample_rate, total)
    if start >= total:
        raise EditError(
            f"The selection starts at {spec.start_s:g}s, at or past the end "
            f"of the audio ({total / sample_rate:.3f}s)."
        )
    if end <= start:
        raise EditError(
            "The selection covers no frames: its end must be later than its start."
        )
    try:
        return TimeSelection(start_frame=start, end_frame=end, total_frames=total)
    except SelectionError as exc:
        raise EditError(str(exc)) from exc


def measure_buffer(audio: npt.ArrayLike, sample_rate: int) -> EditReport:
    """Measure a ``(channels, samples)`` buffer into an :class:`EditReport`.

    Args:
        audio: The buffer to measure.
        sample_rate: Sample rate of *audio*, in frames per second.

    Returns:
        Duration, sample count, channel count, peak and RMS in dBFS.

    Raises:
        EditError: If *audio* is not a usable ``(channels, samples)`` buffer.
    """
    array = np.asarray(audio, dtype=np.float64)
    if array.ndim != 2 or array.shape[0] < 1 or array.shape[1] < 1:
        raise EditError(
            f"The audio must be a (channels, samples) array, not shape {array.shape}."
        )
    if not bool(np.isfinite(array).all()):
        raise EditError("The audio samples must all be finite numbers.")
    buffer: FloatBuffer = np.ascontiguousarray(array, dtype=np.float64)
    return shared_measure_buffer(buffer, sample_rate)


def apply_edit_script(
    audio: npt.ArrayLike,
    sample_rate: int,
    specs: Sequence[EditSpec],
) -> ScriptResult:
    """Apply every edit in *specs* to *audio* in order.

    Args:
        audio: The ``(channels, samples)`` buffer to edit.
        sample_rate: Sample rate of *audio*, in frames per second.
        specs: Parsed edits, applied in order.

    Returns:
        The edited buffer, its measurements and the edit labels.

    Raises:
        EditError: If the script is empty, an edit is unusable for the
            current buffer, or a paste has no earlier copy.
    """
    if not specs:
        raise EditError("Give at least one edit, for example crop:0-10.")
    current: FloatBuffer = np.array(audio, dtype=np.float64)
    if current.ndim != 2 or current.shape[0] < 1 or current.shape[1] < 1:
        raise EditError(
            f"The audio must be a (channels, samples) array, not shape {current.shape}."
        )
    if not bool(np.isfinite(current).all()):
        raise EditError("The audio samples must all be finite numbers.")

    clipboard: FloatBuffer | None = None
    labels: list[str] = []
    for spec in specs:
        total = int(current.shape[1])
        result: EditResult
        if spec.operation in ("crop", "delete", "copy", "fade-in", "fade-out"):
            selection: TimeSelection | None = _selection_for(spec, sample_rate, total)
        elif spec.has_selection:
            selection = _selection_for(spec, sample_rate, total)
        else:
            selection = None

        if spec.operation == "crop":
            assert selection is not None
            result = crop(current, selection, sample_rate=sample_rate)
            current = result.audio
        elif spec.operation == "delete":
            assert selection is not None
            result = delete(current, selection, sample_rate=sample_rate)
            current = result.audio
        elif spec.operation == "copy":
            assert selection is not None
            result = copy_selection(current, selection, sample_rate=sample_rate)
            clipboard = result.audio
        elif spec.operation == "paste":
            if clipboard is None:
                raise EditError("paste needs an earlier copy edit in the same file.")
            at = (
                total
                if spec.at_s is None
                else _frame_for(spec.at_s, sample_rate, total)
            )
            result = paste(current, clipboard, at, sample_rate=sample_rate)
            current = result.audio
        elif spec.operation == "fade-in":
            assert selection is not None
            curve = cast(FadeCurve, spec.curve)
            result = fade_in(current, selection, curve, sample_rate=sample_rate)
            current = result.audio
        elif spec.operation == "fade-out":
            assert selection is not None
            curve = cast(FadeCurve, spec.curve)
            result = fade_out(current, selection, curve, sample_rate=sample_rate)
            current = result.audio
        elif spec.operation == "gain":
            result = gain(current, spec.db, selection, sample_rate=sample_rate)
            current = result.audio
        else:
            result = normalise(current, spec.db, selection, sample_rate=sample_rate)
            current = result.audio
        labels.append(spec.text or spec.operation)

    return ScriptResult(
        audio=current,
        report=measure_buffer(current, sample_rate),
        labels=tuple(labels),
    )
