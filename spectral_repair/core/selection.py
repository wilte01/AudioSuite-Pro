"""selection.py — a time/frequency rectangle and its grid operations.

A selection is expressed in the units a user reads on the plot (seconds and
hertz) and resolved against one spectrogram's grid, so two analyses with
different window sizes describe the same region of the recording.  The
operations that move a selection — expand, contract, the ring of neighbouring
cells — work in *bins and frames*, because that is the resolution the repair
itself changes.

Changed in 3.0.0: new module — time/frequency selection masks and their
bin/frame operations (F-M2 order #4).

Changed in 3.6.0: the time-bound checks and ``SelectionError`` come from
``audio_suite_shared.trace_selection``, so this selection and the Waveform
Editor's frame selection refuse the same malformed bounds the same way
(PLAN_2026-12-17_feature_roadmap.md WP-1).  Adds :class:`RegionList` so the
editor can keep an ordered set of regions with one active region (WP-2).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from audio_suite_shared.trace_selection import (
    SelectionError as SelectionError,
)
from audio_suite_shared.trace_selection import validate_time_bounds
from spectral_repair.core.stft import Spectrogram

BoolArray = npt.NDArray[np.bool_]


@dataclass(frozen=True)
class TimeFreqSelection:
    """A rectangular region of a spectrogram, in seconds and hertz.

    Attributes:
        start_s: First time in the region, in seconds.
        end_s: Last time in the region, in seconds; must be later than
            ``start_s``.
        low_hz: Lowest frequency in the region, in hertz.
        high_hz: Highest frequency in the region, in hertz; must not be lower
            than ``low_hz``.
    """

    start_s: float
    end_s: float
    low_hz: float
    high_hz: float

    def __post_init__(self) -> None:
        """Refuse a region no grid could satisfy."""
        validate_time_bounds(self.start_s, self.end_s)
        if self.low_hz < 0.0:
            raise SelectionError(
                f"The lowest frequency must not be negative, not {self.low_hz:.1f} Hz."
            )
        if self.high_hz < self.low_hz:
            raise SelectionError(
                f"The highest frequency ({self.high_hz:.1f} Hz) must not be below "
                f"the lowest ({self.low_hz:.1f} Hz)."
            )

    def mask(self, spectrogram: Spectrogram) -> BoolArray:
        """Return the cells this region covers on *spectrogram*'s grid.

        A cell belongs to the region when its centre time and its centre
        frequency fall inside it, so the same region selects different cell
        counts on two window sizes and the region is what was named.

        Args:
            spectrogram: The analysis the region is resolved against.

        Returns:
            A boolean array shaped like ``spectrogram.data``.  A region that
            covers no cell — above Nyquist, or between two frames — is all
            ``False``.
        """
        times = spectrogram.times
        frequencies = spectrogram.frequencies
        inside_time = (times >= self.start_s) & (times <= self.end_s)
        inside_frequency = (frequencies >= self.low_hz) & (frequencies <= self.high_hz)
        mask = np.zeros(spectrogram.data.shape, dtype=np.bool_)
        mask[np.ix_(inside_frequency, inside_time)] = True
        return mask

    def describe(self) -> str:
        """Return the region in the units the panel shows."""
        return (
            f"{self.low_hz:g}-{self.high_hz:g} Hz, "
            f"{self.start_s:.3f}-{self.end_s:.3f} s"
        )


class RegionList:
    """An ordered list of regions with one active region.

    The editor keeps every region the user adds, lets one be active, and can
    hand the active region or every region to a repair.  The list owns the
    index bookkeeping so removing the active region always leaves a valid
    active choice or none.
    """

    def __init__(self) -> None:
        """Start with no regions and no active region."""
        self._regions: list[TimeFreqSelection] = []
        self._active: int | None = None

    def __len__(self) -> int:
        """Return the number of regions."""
        return len(self._regions)

    def __iter__(self) -> Iterator[TimeFreqSelection]:
        """Iterate over the regions in order."""
        return iter(self._regions)

    def __getitem__(self, index: int) -> TimeFreqSelection:
        """Return the region at *index*."""
        return self._regions[index]

    @property
    def regions(self) -> tuple[TimeFreqSelection, ...]:
        """Return the regions in the order they were added."""
        return tuple(self._regions)

    @property
    def active_index(self) -> int | None:
        """Return the active region's index, or ``None`` when empty."""
        return self._active

    @property
    def active(self) -> TimeFreqSelection | None:
        """Return the active region, or ``None`` when empty."""
        if self._active is None:
            return None
        return self._regions[self._active]

    def add(self, region: TimeFreqSelection) -> int:
        """Append *region* and make it active.

        Args:
            region: The region to add.

        Returns:
            The new region's index.
        """
        self._regions.append(region)
        self._active = len(self._regions) - 1
        return self._active

    def select(self, index: int) -> TimeFreqSelection:
        """Make the region at *index* active.

        Args:
            index: Zero-based region index.

        Returns:
            The active region.

        Raises:
            IndexError: If *index* names no region.
        """
        if not 0 <= index < len(self._regions):
            raise IndexError(
                f"There is no region {index}; the list has "
                f"{len(self._regions)} region(s)."
            )
        self._active = index
        return self._regions[index]

    def remove(self, index: int | None = None) -> TimeFreqSelection:
        """Remove the region at *index* or the active region.

        Args:
            index: Zero-based region index; ``None`` removes the active one.

        Returns:
            The removed region.

        Raises:
            IndexError: If there is no region to remove.
        """
        if index is None:
            if self._active is None:
                raise IndexError("There is no active region to remove.")
            index = self._active
        if not 0 <= index < len(self._regions):
            raise IndexError(
                f"There is no region {index}; the list has "
                f"{len(self._regions)} region(s)."
            )
        removed = self._regions.pop(index)
        if not self._regions:
            self._active = None
        elif self._active is not None:
            if index < self._active:
                self._active -= 1
            elif self._active >= len(self._regions):
                self._active = len(self._regions) - 1
        return removed

    def clear(self) -> None:
        """Remove every region."""
        self._regions.clear()
        self._active = None


def check_mask(mask: npt.ArrayLike, shape: tuple[int, int]) -> BoolArray:
    """Return *mask* as a boolean array of *shape*, or refuse it.

    Args:
        mask: The candidate selection.
        shape: The ``(bins, frames)`` shape it must describe.

    Returns:
        The mask, copied and converted to booleans.

    Raises:
        SelectionError: If the shape differs or nothing is selected.
    """
    array = np.asarray(mask)
    if array.shape != shape:
        raise SelectionError(
            f"The selection is shaped {array.shape} but the spectrogram is {shape}."
        )
    selected = array.astype(np.bool_)
    if not selected.any():
        raise SelectionError("The selection covers no cells.")
    return selected


def _shifted_or(target: BoolArray, source: BoolArray, down: int, right: int) -> None:
    """OR *source* into *target*, moved *down* rows and *right* columns."""
    rows, columns = source.shape
    if abs(down) >= rows or abs(right) >= columns:
        return
    target_rows = slice(max(down, 0), rows + min(down, 0))
    source_rows = slice(max(-down, 0), rows + min(-down, 0))
    target_columns = slice(max(right, 0), columns + min(right, 0))
    source_columns = slice(max(-right, 0), columns + min(-right, 0))
    target[target_rows, target_columns] |= source[source_rows, source_columns]


def _dilate(mask: BoolArray, bins: int, frames: int) -> BoolArray:
    """Grow *mask* by *bins* rows and *frames* columns in every direction."""
    grown = np.zeros_like(mask)
    for down in range(-bins, bins + 1):
        for right in range(-frames, frames + 1):
            _shifted_or(grown, mask, down, right)
    return grown


def expand(mask: npt.ArrayLike, *, bins: int = 1, frames: int = 1) -> BoolArray:
    """Return *mask* grown by *bins* frequency bins and *frames* time frames.

    Args:
        mask: The selection to grow.
        bins: Rows to add on each side; ``0`` leaves the frequency edges alone.
        frames: Columns to add on each side.

    Returns:
        A new mask, the same shape as *mask*.

    Raises:
        SelectionError: If either amount is negative.
    """
    if bins < 0 or frames < 0:
        raise SelectionError(
            f"Expanding needs non-negative amounts, not {bins} bins and "
            f"{frames} frames."
        )
    return _dilate(np.asarray(mask, dtype=np.bool_), bins, frames)


def contract(mask: npt.ArrayLike, *, bins: int = 1, frames: int = 1) -> BoolArray:
    """Return *mask* shrunk by *bins* frequency bins and *frames* time frames.

    Every edge the selection owns loses the requested amount, so a band eight
    bins wide with ``bins=1`` is six bins wide.  The array's own edge is not an
    edge the selection can lose: a band that reaches 0 Hz contracts from its
    inner side only, which is what a user means by narrowing a band that runs
    from the bottom of the plot.

    Args:
        mask: The selection to shrink.
        bins: Rows to remove on each side.
        frames: Columns to remove on each side.

    Returns:
        A new mask, the same shape as *mask*; empty when the selection is
        thinner than the amounts asked for.

    Raises:
        SelectionError: If either amount is negative.
    """
    if bins < 0 or frames < 0:
        raise SelectionError(
            f"Contracting needs non-negative amounts, not {bins} bins and "
            f"{frames} frames."
        )
    selected = np.asarray(mask, dtype=np.bool_)
    return ~_dilate(~selected, bins, frames)


def neighbours(mask: npt.ArrayLike, *, bins: int = 1, frames: int = 1) -> BoolArray:
    """Return the ring of cells just outside *mask*.

    This is the region a repair must leave alone: measuring the change there is
    how a band-local edit is told apart from a blind gain change.

    Args:
        mask: The selection whose surroundings are wanted.
        bins: Ring thickness in frequency bins.
        frames: Ring thickness in time frames.

    Returns:
        A mask of the same shape, ``True`` outside *mask* within the ring.
    """
    selected = np.asarray(mask, dtype=np.bool_)
    return _dilate(selected, bins, frames) & ~selected


def cells(mask: npt.ArrayLike) -> tuple[int, int, int]:
    """Return ``(cells, bins, frames)`` that *mask* covers.

    Args:
        mask: A selection mask.

    Returns:
        The number of selected cells, the number of frequency bins with at
        least one selected cell, and the number of time frames with at least
        one selected cell.
    """
    selected = np.asarray(mask, dtype=np.bool_)
    return (
        int(np.count_nonzero(selected)),
        int(np.count_nonzero(selected.any(axis=1))),
        int(np.count_nonzero(selected.any(axis=0))),
    )


__all__ = [
    "BoolArray",
    "RegionList",
    "SelectionError",
    "TimeFreqSelection",
    "cells",
    "check_mask",
    "contract",
    "expand",
    "neighbours",
]
