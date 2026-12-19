"""ops.py — the repairs: attenuate, heal and replace, each one measured.

Every operation returns a *new* spectrogram and a :class:`RepairReport` built
from the coefficients it actually changed, so a caller can show what happened
instead of claiming it.  The report's band figure is measured inside the
selection; its neighbour figure is measured in the ring of cells just outside
it, which is the number that tells a band-local repair apart from a blind gain
change (a gain that touches everything moves the neighbours as much as the
target, and the acceptance tests refuse it for exactly that reason).

The mask figure is not the whole story.  A -18 dB request written into the
mask renders as about -14.7 dB of band energy once the audio is synthesised,
because the band's own spectral leakage stays in the cells beside it, so
:class:`RenderedBand` carries the level in the audio the edit produces and a
report shows both figures rather than letting the mask stand for the
difference a listener hears.

Changed in 3.0.0: new module — attenuate, heal, replace and their measured
reports (F-M2 order #4).  The selection passes the spectrogram's shape as the
pair check_mask declares: numpy 1.26's stubs report shape as tuple[int, ...],
which the 3.11 leg refuses against tuple[int, int].

Changed in 3.6.0: adds the ``harmonic`` heal method (coherent partials
rebuilt from frames beside the selection, other bins left to time
interpolation), region reports for multi-region repairs, and contiguous-run
interpolation so a mask with disjoint regions leaves the gap untouched (WP-2).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from spectral_repair.core.selection import BoolArray, cells, check_mask, neighbours
from spectral_repair.core.stft import ComplexArray, Spectrogram, energy_db

#: The ways :func:`heal` can invent the missing cells: along time, or across
#: frequency.  Declared once so a caller cannot misspell one silently.
HEAL_METHODS: tuple[str, ...] = ("interpolate", "spectral", "harmonic")


class OpsError(ValueError):
    """An operation request that cannot be honoured as written."""


@dataclass(frozen=True, kw_only=True)
class _Measurement:
    """Measured figures shared by a repair and one of its regions.

    Attributes:
        cells_changed: Number of selected cells the operation wrote.
        bins_changed: Number of frequency bins holding at least one of them.
        frames_changed: Number of time frames holding at least one of them.
        band_before_db: Energy inside the selection before the edit, in dB.
        band_after_db: Energy inside the selection after the edit, in dB.
        neighbour_change_db: Energy change in the ring of cells just outside
            the selection, in dB.  A band-local repair leaves this near zero.
        rendered: The same selection measured in the audio the edit renders;
            ``None`` until a caller measures it.
    """

    cells_changed: int
    bins_changed: int
    frames_changed: int
    band_before_db: float
    band_after_db: float
    neighbour_change_db: float
    rendered: RenderedBand | None = None

    @property
    def removed_db(self) -> float:
        """Return how much energy the edit removed from the selection, in dB."""
        return self.band_before_db - self.band_after_db


@dataclass(frozen=True)
class RepairReport(_Measurement):
    """What one repair changed, measured rather than asserted.

    Attributes:
        operation: ``"attenuate"``, ``"heal"`` or ``"replace"``.
        regions: Per-region reports for a multi-region repair; empty for a
            single-region edit.
    """

    operation: str
    regions: tuple[RegionReport, ...] = ()


@dataclass(frozen=True)
class RenderedBand:
    """The selection measured in the audio an edit renders, not in its mask.

    A mask figure says what the operation wrote into the spectrogram.  This
    says what survives synthesis and the file's own PCM quantisation, which is
    what a listener hears, and it is smaller: the band's leakage lives in the
    cells either side of the selection, so a -18 dB mask on a tone renders as
    about -14.7 dB.  Both figures are reported rather than one standing in for
    the other.

    Attributes:
        before_db: The selection's energy in the source audio, in dB.
        after_db: The selection's energy in the rendered audio, in dB.
    """

    before_db: float
    after_db: float

    @property
    def change_db(self) -> float:
        """Return how far the band fell in the rendered audio, in dB."""
        return self.before_db - self.after_db


def with_rendered(report: RepairReport, rendered: RenderedBand) -> RepairReport:
    """Return *report* carrying the audio measurement of the same edit.

    Args:
        report: The mask measurement an operation returned.
        rendered: The selection measured in the audio that edit renders.

    Returns:
        A copy of *report* with :attr:`RepairReport.rendered` set.
    """
    return replace(report, rendered=rendered)


def combine_rendered(bands: Sequence[RenderedBand]) -> RenderedBand:
    """Return the energy-summed audio figure for one or more regions.

    Args:
        bands: One measurement per region; a single item is returned as is.

    Returns:
        The before and after band levels with their energies summed.
    """
    if len(bands) == 1:
        return bands[0]

    def _sum(levels: Sequence[float]) -> float:
        total = sum(10.0 ** (level / 10.0) for level in levels)
        return float(10.0 * math.log10(max(total, 1e-24)))

    return RenderedBand(
        before_db=_sum([band.before_db for band in bands]),
        after_db=_sum([band.after_db for band in bands]),
    )


@dataclass(frozen=True)
class RegionReport(_Measurement):
    """One named region's share of a multi-region repair.

    Attributes:
        label: The region's place and bounds, as the report shows them.
    """

    label: str


def as_region_report(label: str, report: RepairReport) -> RegionReport:
    """Turn one measured :class:`RepairReport` into a named region report.

    Args:
        label: The region's name.
        report: The operation's measurement for that region.

    Returns:
        A :class:`RegionReport` carrying the same measured values.
    """
    return RegionReport(
        label=label,
        cells_changed=report.cells_changed,
        bins_changed=report.bins_changed,
        frames_changed=report.frames_changed,
        band_before_db=report.band_before_db,
        band_after_db=report.band_after_db,
        neighbour_change_db=report.neighbour_change_db,
        rendered=report.rendered,
    )


def _selection(spectrogram: Spectrogram, mask: Any) -> BoolArray:
    """Resolve *mask* against *spectrogram*, or refuse it."""
    bins, frames = spectrogram.data.shape
    return check_mask(mask, (bins, frames))


def _report(
    operation: str, before: ComplexArray, after: ComplexArray, selected: BoolArray
) -> RepairReport:
    """Measure what *operation* did to *selected* and to its surroundings."""
    ring = neighbours(selected)
    cell_count, bin_count, frame_count = cells(selected)
    return RepairReport(
        operation=operation,
        cells_changed=cell_count,
        bins_changed=bin_count,
        frames_changed=frame_count,
        band_before_db=energy_db(before[selected]),
        band_after_db=energy_db(after[selected]),
        neighbour_change_db=(
            energy_db(after[ring]) - energy_db(before[ring]) if ring.any() else 0.0
        ),
    )


def attenuate(
    spectrogram: Spectrogram, mask: Any, db: float
) -> tuple[Spectrogram, RepairReport]:
    """Lower the selected cells' magnitude by *db*, leaving their phase alone.

    Args:
        spectrogram: The analysis to edit.
        mask: The selection, shaped like ``spectrogram.data``.
        db: The gain to apply inside the selection.  It must be zero or
            negative: this is an attenuation, and a boost in a band is a
            different operation with a different risk (clipping).

    Returns:
        A two-tuple ``(edited, report)``; the input is not modified.

    Raises:
        OpsError: If the gain is positive or not finite.
        SelectionError: If the mask does not describe this spectrogram.
    """
    if not math.isfinite(db):
        raise OpsError(f"The attenuation must be a finite number, not {db!r}.")
    if db > 0.0:
        raise OpsError(
            f"attenuate lowers a band and cannot boost it: use 0 dB or less, "
            f"not {db:+.1f} dB."
        )
    selected = _selection(spectrogram, mask)
    factor = 10.0 ** (db / 20.0)
    edited = spectrogram.data.copy()
    edited[selected] *= factor
    return replace(spectrogram, data=edited), _report(
        "attenuate", spectrogram.data, edited, selected
    )


def heal(
    spectrogram: Spectrogram, mask: Any, *, method: str = "interpolate"
) -> tuple[Spectrogram, RepairReport]:
    """Fill the selected cells from the material around them.

    ``interpolate`` reads across time (the nearest unselected frames on each
    side of the hole in each bin); ``spectral`` reads across frequency (the
    nearest unselected bins on each side in each frame).  A bin that is
    selected in every frame falls back to the other direction, because it has
    no unselected frame to read from.

    Args:
        spectrogram: The analysis to edit.
        mask: The selection, shaped like ``spectrogram.data``.
        method: One of :data:`HEAL_METHODS`.

    Returns:
        A two-tuple ``(edited, report)``; the input is not modified.

    Raises:
        OpsError: If the method is unknown.
        SelectionError: If the mask does not describe this spectrogram.
    """
    if method not in HEAL_METHODS:
        raise OpsError(
            f"Unknown heal method {method!r}; use one of {', '.join(HEAL_METHODS)}."
        )
    selected = _selection(spectrogram, mask)
    edited = spectrogram.data.copy()
    if method == "interpolate":
        _interpolate_across_time(edited, selected)
    elif method == "spectral":
        _interpolate_across_frequency(edited, selected)
    else:
        _harmonic_heal(edited, selected)
    return replace(spectrogram, data=edited), _report(
        "heal", spectrogram.data, edited, selected
    )


def replace_from(
    spectrogram: Spectrogram, mask: Any, source: Spectrogram
) -> tuple[Spectrogram, RepairReport]:
    """Copy the selected cells from *source*, leaving everything else intact.

    Args:
        spectrogram: The analysis to edit.
        mask: The selection, shaped like ``spectrogram.data``.
        source: The spectrogram the cells are taken from.  It must sit on the
            same grid — same shape, same sample rate — or the copy would
            describe a different stretch of audio.

    Returns:
        A two-tuple ``(edited, report)``; neither input is modified.

    Raises:
        OpsError: If *source* is not on the same grid.
        SelectionError: If the mask does not describe this spectrogram.
    """
    if source.data.shape != spectrogram.data.shape or (
        source.sample_rate != spectrogram.sample_rate
    ):
        raise OpsError(
            "The source spectrogram is not on the same grid: "
            f"{source.data.shape} at {source.sample_rate} Hz against "
            f"{spectrogram.data.shape} at {spectrogram.sample_rate} Hz."
        )
    selected = _selection(spectrogram, mask)
    edited = spectrogram.data.copy()
    edited[selected] = source.data[selected]
    return replace(spectrogram, data=edited), _report(
        "replace", spectrogram.data, edited, selected
    )


def _runs(flags: BoolArray) -> list[tuple[int, int]]:
    """Return inclusive ``(first, last)`` bounds of each True run in *flags*."""
    indices = np.flatnonzero(flags)
    if indices.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(indices) > 1)
    starts = np.concatenate((indices[:1], indices[breaks + 1]))
    ends = np.concatenate((indices[breaks], indices[-1:]))
    return [(int(start), int(end)) for start, end in zip(starts, ends, strict=True)]


def _interpolate_across_time(data: ComplexArray, mask: BoolArray) -> None:
    """Fill each selected run of frames from the frames either side of it.

    Each contiguous run is filled from its own neighbours, so the unselected
    cells between two disjoint regions are never rewritten.
    """
    frames = data.shape[1]
    for row in range(data.shape[0]):
        for first, last in _runs(mask[row]):
            left = first - 1
            right = last + 1
            if left >= 0 and right < frames:
                start = complex(data[row, left])
                end = complex(data[row, right])
                span = right - left
                for frame in range(first, last + 1):
                    data[row, frame] = start + (end - start) * ((frame - left) / span)
            elif left >= 0:
                data[row, first : last + 1] = data[row, left]
            elif right < frames:
                data[row, first : last + 1] = data[row, right]
            else:
                _fill_row_from_a_neighbour(data, mask, row)


def _fill_row_from_a_neighbour(data: ComplexArray, mask: BoolArray, row: int) -> None:
    """Fill an entirely masked bin from the nearest bin outside the mask."""
    rows = data.shape[0]
    for candidate in (*range(row - 1, -1, -1), *range(row + 1, rows)):
        if not mask[candidate].any():
            for frame in np.flatnonzero(mask[row]):
                data[row, int(frame)] = data[candidate, int(frame)]
            return


def _interpolate_across_frequency(data: ComplexArray, mask: BoolArray) -> None:
    """Fill each selected run of bins from the bins either side of it."""
    rows = data.shape[0]
    for column in range(data.shape[1]):
        for first, last in _runs(mask[:, column]):
            above = first - 1
            below = last + 1
            if above >= 0 and below < rows:
                start = complex(data[above, column])
                end = complex(data[below, column])
                span = below - above
                for row in range(first, last + 1):
                    data[row, column] = start + (end - start) * ((row - above) / span)
            elif above >= 0:
                data[first : last + 1, column] = data[above, column]
            elif below < rows:
                data[first : last + 1, column] = data[below, column]


def _phase_advances(
    data: ComplexArray, mask: BoolArray, row: int, left: int, right: int
) -> list[float]:
    """Return phase advances per frame measured beside one selected run."""
    advances: list[float] = []
    if left - 1 >= 0 and not mask[row, left - 1]:
        delta = complex(data[row, left]) * np.conj(complex(data[row, left - 1]))
        if abs(delta) > 1e-18:
            advances.append(float(np.angle(delta)))
    after = right + 1
    if after < data.shape[1] and not mask[row, after]:
        delta = complex(data[row, after]) * np.conj(complex(data[row, right]))
        if abs(delta) > 1e-18:
            advances.append(float(np.angle(delta)))
    return advances


def _harmonic_heal(data: ComplexArray, mask: BoolArray) -> None:
    """Rebuild coherent partials across each selected run, then interpolate.

    A partial that passes through the selection has a steady phase advance per
    frame, measured from the unselected frames just before and after the run.
    That advance and the boundary magnitudes rebuild the partial's complex
    coefficients across the run.  Other selected cells, including a run whose
    boundary partial is absent or incoherent, keep the time interpolation.
    """
    rows, frames = data.shape
    partial = np.zeros_like(data)
    rebuilt = np.zeros(mask.shape, dtype=np.bool_)
    for row in range(rows):
        for first, last in _runs(mask[row]):
            left = first - 1
            right = last + 1
            if left < 0 or right >= frames:
                continue
            x_left = complex(data[row, left])
            x_right = complex(data[row, right])
            mag_left, mag_right = abs(x_left), abs(x_right)
            if mag_left < 1e-12 or mag_right < 1e-12:
                continue
            advances = _phase_advances(data, mask, row, left, right)
            if not advances:
                continue
            if len(advances) == 2:
                gap = (advances[0] - advances[1] + np.pi) % (2.0 * np.pi) - np.pi
                if abs(float(gap)) > 0.6:
                    continue
            unit = sum(
                complex(float(np.cos(advance)), float(np.sin(advance)))
                for advance in advances
            )
            if abs(unit) < 1e-9:
                continue
            local = float(np.angle(unit))
            phase_left = float(np.angle(x_left))
            cross = float(np.angle(x_right * np.conj(x_left)))
            span = right - left
            cycles = round((local * span - cross) / (2.0 * np.pi))
            step = (cross + 2.0 * np.pi * cycles) / span
            for frame in range(first, last + 1):
                fraction = (frame - left) / span
                magnitude = mag_left + (mag_right - mag_left) * fraction
                phase = phase_left + step * (frame - left)
                partial[row, frame] = magnitude * complex(
                    float(np.cos(phase)), float(np.sin(phase))
                )
                rebuilt[row, frame] = True
    _interpolate_across_time(data, mask)
    data[rebuilt] = partial[rebuilt]


__all__ = [
    "HEAL_METHODS",
    "OpsError",
    "RegionReport",
    "RenderedBand",
    "RepairReport",
    "as_region_report",
    "attenuate",
    "combine_rendered",
    "heal",
    "replace_from",
    "with_rendered",
]
