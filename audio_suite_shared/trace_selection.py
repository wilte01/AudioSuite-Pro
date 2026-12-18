"""trace_selection.py — a time selection in frames, shared by the editors.

The Waveform Editor edits samples, and the Spectral Viewer reads the same
recording as a spectrogram.  Both show the same timeline, so both describe a
time range the same way: a half-open span of frames, ``[start_frame, end_frame)``,
validated against the audio's total length.  Working in whole frames avoids
rounding a boundary twice, once to seconds and once back to samples.

``SelectionError`` and ``validate_time_bounds`` live here, so the spectrogram's
``TimeFreqSelection`` and the waveform's ``TimeSelection`` refuse the same
mistakes with the same exception and the same wording for an end that is not
later than its start.

Changed in 3.6.0: new module — the shared time-selection model and its frame
operations (PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "SelectionError",
    "TimeSelection",
    "validate_time_bounds",
]


class SelectionError(ValueError):
    """A selection that cannot describe a region of the timeline."""


def validate_time_bounds(start_s: float, end_s: float) -> None:
    """Check an ordered time range in seconds.

    Shared with the spectrogram selection, so a region named in seconds and a
    region named in frames refuse the same malformed bounds: non-finite values
    and an end that is not later than the start.

    Args:
        start_s: First time in the range, in seconds.
        end_s: Last time in the range, in seconds.

    Raises:
        SelectionError: If either value is not finite, or the end is not later
            than the start.
    """
    if not (math.isfinite(start_s) and math.isfinite(end_s)):
        raise SelectionError(
            f"The times must be finite numbers, not {start_s} and {end_s}."
        )
    if not end_s > start_s:
        raise SelectionError(
            f"The end ({end_s:.3f}s) must be later than the start ({start_s:.3f}s)."
        )


def _validate_frame_count(name: str, value: int) -> None:
    """Refuse a frame value that is not a plain whole number."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise SelectionError(f"{name} must be a whole number of frames, not {value!r}.")


def _validate_total_frames(total_frames: int) -> None:
    """Refuse an audio length that holds no frame."""
    _validate_frame_count("The total length", total_frames)
    if total_frames <= 0:
        raise SelectionError(
            f"The audio must hold at least one frame, not {total_frames}."
        )


@dataclass(frozen=True)
class TimeSelection:
    """A half-open span of frames, ``[start_frame, end_frame)``.

    Attributes:
        start_frame: First selected frame, included.
        end_frame: First frame after the selection, not included; must be
            later than ``start_frame``.
        total_frames: Length of the audio the selection lies in.
    """

    start_frame: int
    end_frame: int
    total_frames: int

    def __post_init__(self) -> None:
        """Refuse a selection that cannot lie in the audio."""
        self.validate()

    def validate(self) -> TimeSelection:
        """Check the selection against the audio's length and return it.

        Returns:
            This selection, when it is valid.

        Raises:
            SelectionError: If a value is not a whole number, the audio has no
                frames, the start is before frame 0, the end is not later than
                the start, or the end passes the audio's last frame.
        """
        _validate_frame_count("The start", self.start_frame)
        _validate_frame_count("The end", self.end_frame)
        _validate_total_frames(self.total_frames)
        if self.start_frame < 0:
            raise SelectionError(
                f"The selection must not start before frame 0, not {self.start_frame}."
            )
        if not self.end_frame > self.start_frame:
            raise SelectionError(
                f"The end frame ({self.end_frame}) must be later than the "
                f"start frame ({self.start_frame})."
            )
        if self.end_frame > self.total_frames:
            raise SelectionError(
                f"The selection must not end after frame {self.total_frames} "
                f"(the audio's length), not {self.end_frame}."
            )
        return self

    @property
    def length_frames(self) -> int:
        """Return the number of frames the selection covers."""
        return self.end_frame - self.start_frame

    @classmethod
    def clamp(
        cls, start_frame: int, end_frame: int, total_frames: int
    ) -> TimeSelection:
        """Return the selection clamped to the audio's frames.

        A boundary inside the audio is kept; a boundary outside it moves to the
        nearest edge.  A range that is reversed or leaves no frame inside the
        audio is refused rather than guessed at.

        Args:
            start_frame: First requested frame; may be below 0.
            end_frame: Requested end frame; may pass the audio's length.
            total_frames: Length of the audio.

        Returns:
            A valid selection inside ``[0, total_frames]``.

        Raises:
            SelectionError: If the values are not whole numbers, the audio has
                no frames, the range is reversed, or clamping leaves no frame.
        """
        _validate_frame_count("The start", start_frame)
        _validate_frame_count("The end", end_frame)
        _validate_total_frames(total_frames)
        if not end_frame > start_frame:
            raise SelectionError(
                f"The end frame ({end_frame}) must be later than the "
                f"start frame ({start_frame})."
            )
        clamped_start = max(0, min(start_frame, total_frames))
        clamped_end = max(0, min(end_frame, total_frames))
        if clamped_end <= clamped_start:
            raise SelectionError(
                "The selection does not overlap the audio; it starts at frame "
                f"{start_frame} and ends at frame {end_frame}, but the audio "
                f"holds frames 0 to {total_frames}."
            )
        return cls(clamped_start, clamped_end, total_frames)

    def expand(self, frames: int) -> TimeSelection:
        """Return this selection grown by *frames* on each side.

        The result stops at the audio's edges.

        Args:
            frames: Frames to add before the start and after the end; ``0``
                returns an equal selection.

        Returns:
            The wider selection.

        Raises:
            SelectionError: If *frames* is negative or not a whole number.
        """
        _validate_frame_count("The expansion", frames)
        if frames < 0:
            raise SelectionError(
                f"Expanding needs a non-negative number of frames, not {frames}."
            )
        return TimeSelection.clamp(
            self.start_frame - frames,
            self.end_frame + frames,
            self.total_frames,
        )

    def contract(self, frames: int) -> TimeSelection:
        """Return this selection shrunk by *frames* on each side.

        Args:
            frames: Frames to remove from the start and from the end; ``0``
                returns an equal selection.

        Returns:
            The narrower selection.

        Raises:
            SelectionError: If *frames* is negative or not a whole number, or
                if removing it on both sides would leave no frame.
        """
        _validate_frame_count("The contraction", frames)
        if frames < 0:
            raise SelectionError(
                f"Contracting needs a non-negative number of frames, not {frames}."
            )
        start = self.start_frame + frames
        end = self.end_frame - frames
        if end <= start:
            raise SelectionError(
                f"A {self.length_frames}-frame selection cannot be contracted "
                f"by {frames} frames on each side."
            )
        return TimeSelection(start, end, self.total_frames)
