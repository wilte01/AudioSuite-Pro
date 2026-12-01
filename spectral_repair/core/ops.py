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
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from spectral_repair.core.selection import BoolArray, cells, check_mask, neighbours
from spectral_repair.core.stft import ComplexArray, Spectrogram, energy_db

#: The ways :func:`heal` can invent the missing cells: along time, or across
#: frequency.  Declared once so a caller cannot misspell one silently.
HEAL_METHODS: tuple[str, ...] = ("interpolate", "spectral")


class OpsError(ValueError):
    """An operation request that cannot be honoured as written."""


@dataclass(frozen=True)
class RepairReport:
    """What one repair changed, measured rather than asserted.

    Attributes:
        operation: ``"attenuate"``, ``"heal"`` or ``"replace"``.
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

    operation: str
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
    else:
        _interpolate_across_frequency(edited, selected)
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


def _interpolate_across_time(data: ComplexArray, mask: BoolArray) -> None:
    """Fill each selected run of frames from the frames either side of it."""
    frames = data.shape[1]
    for row in range(data.shape[0]):
        run = mask[row]
        if not run.any():
            continue
        selected = np.flatnonzero(run)
        left = int(selected[0]) - 1
        right = int(selected[-1]) + 1
        if left >= 0 and right < frames:
            start = complex(data[row, left])
            end = complex(data[row, right])
            span = right - left
            for frame in selected:
                data[row, int(frame)] = start + (end - start) * (
                    (int(frame) - left) / span
                )
        elif left >= 0:
            data[row, selected] = data[row, left]
        elif right < frames:
            data[row, selected] = data[row, right]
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
        run = mask[:, column]
        if not run.any():
            continue
        selected = np.flatnonzero(run)
        above = int(selected[0]) - 1
        below = int(selected[-1]) + 1
        if above >= 0 and below < rows:
            start = complex(data[above, column])
            end = complex(data[below, column])
            span = below - above
            for row in selected:
                data[int(row), column] = start + (end - start) * (
                    (int(row) - above) / span
                )
        elif above >= 0:
            data[selected, column] = data[above, column]
        elif below < rows:
            data[selected, column] = data[below, column]


__all__ = [
    "HEAL_METHODS",
    "OpsError",
    "RenderedBand",
    "RepairReport",
    "attenuate",
    "heal",
    "replace_from",
    "with_rendered",
]
