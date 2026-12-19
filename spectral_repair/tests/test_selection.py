"""Locks for ``core/selection.py``: the rectangle resolves and the grid ops move it.

A selection is named in seconds and hertz but the repair works in bins and
frames, so both halves are locked here: the resolution against one
spectrogram's own grid, and the movement of a mask whose cells are already
known.  The movement tests address cells directly, which is the only way to
assert "exactly one bin wider" without depending on the window size.

Changed in 3.0.0: new locks for the time/frequency selection and its
bin/frame operations (F-M2 order #4).

Changed in 3.6.0: locks the time-bound delegation to
``audio_suite_shared.trace_selection`` and its finite-value refusal (WP-1).
"""

from __future__ import annotations

import numpy as np
import pytest

from audio_suite_shared.trace_selection import SelectionError as SharedSelectionError
from spectral_repair.core.selection import (
    RegionList,
    SelectionError,
    TimeFreqSelection,
    cells,
    check_mask,
    contract,
    expand,
    neighbours,
)
from spectral_repair.core.stft import analyse

SAMPLE_RATE = 44_100


def _signal(seconds: float = 1.0) -> np.ndarray:
    """Return a short tone so the grid has a known length."""
    times = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return 0.3 * np.sin(2.0 * np.pi * 440.0 * times)


class TestResolvingARegion:
    """A rectangle in seconds and hertz becomes cells on one grid."""

    def test_the_mask_holds_the_cells_whose_centres_are_inside(self) -> None:
        spec = analyse(_signal(), SAMPLE_RATE, n_fft=1024, hop_length=256)
        selection = TimeFreqSelection(0.2, 0.4, 1000.0, 2000.0)
        mask = selection.mask(spec)

        inside_bins = (spec.frequencies >= 1000.0) & (spec.frequencies <= 2000.0)
        inside_frames = (spec.times >= 0.2) & (spec.times <= 0.4)
        assert inside_bins.any() and inside_frames.any()
        assert mask.sum() == int(inside_bins.sum()) * int(inside_frames.sum())
        assert mask.shape == spec.data.shape

    def test_the_same_region_resolves_on_a_different_grid(self) -> None:
        signal = _signal()
        coarse = TimeFreqSelection(0.0, 1.0, 0.0, 4000.0)
        fine_mask = coarse.mask(analyse(signal, SAMPLE_RATE, n_fft=1024))
        coarse_mask = coarse.mask(analyse(signal, SAMPLE_RATE, n_fft=4096))
        assert fine_mask.any() and coarse_mask.any()
        assert fine_mask.sum() != coarse_mask.sum()

    def test_a_region_above_nyquist_selects_nothing(self) -> None:
        spec = analyse(_signal(), SAMPLE_RATE)
        assert not TimeFreqSelection(0.0, 1.0, 30_000.0, 40_000.0).mask(spec).any()

    def test_a_backwards_or_negative_region_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="must be later"):
            TimeFreqSelection(0.4, 0.2, 0.0, 100.0)
        with pytest.raises(SelectionError, match="must not be negative"):
            TimeFreqSelection(0.0, 0.2, -10.0, 100.0)
        with pytest.raises(SelectionError, match="must not be below"):
            TimeFreqSelection(0.0, 0.2, 200.0, 100.0)

    def test_the_time_bounds_use_the_shared_selection_validator(self) -> None:
        assert SelectionError is SharedSelectionError
        with pytest.raises(SharedSelectionError, match="finite"):
            TimeFreqSelection(float("nan"), 0.2, 0.0, 100.0)
        with pytest.raises(SharedSelectionError, match="finite"):
            TimeFreqSelection(0.0, float("inf"), 0.0, 100.0)


class TestGridMovement:
    """Expand, contract and the neighbouring ring are counted in cells."""

    def _block(self) -> np.ndarray:
        """Return an 8×8 mask holding rows 2-4 and columns 2-5."""
        mask = np.zeros((8, 8), dtype=np.bool_)
        mask[2:5, 2:6] = True
        return mask

    def test_expand_grows_by_exactly_one_bin_and_frame(self) -> None:
        grown = expand(self._block(), bins=1, frames=1)
        assert grown[1:6, 1:7].all()
        assert grown.sum() == 5 * 6
        assert not grown[0].any() and not grown[:, 0].any()

    def test_contract_shrinks_by_exactly_one_bin_and_frame(self) -> None:
        shrunk = contract(self._block(), bins=1, frames=1)
        assert shrunk[3:4, 3:5].all()
        assert shrunk.sum() == 2
        assert not shrunk[2, :].any()

    def test_expanding_then_contracting_is_the_identity(self) -> None:
        original = self._block()
        assert (contract(expand(original), bins=1, frames=1) == original).all()

    def test_contract_anchors_a_selection_that_touches_the_array_border(self) -> None:
        """A band from the bottom of the plot narrows on its inner side only."""
        mask = np.zeros((8, 8), dtype=np.bool_)
        mask[:, 0:3] = True
        shrunk = contract(mask, bins=0, frames=1)
        assert shrunk[:, 0:2].all()
        assert not shrunk[:, 2].any()
        assert shrunk.sum() == 16

    def test_a_selection_thinner_than_the_amount_contracts_to_nothing(self) -> None:
        mask = np.zeros((8, 8), dtype=np.bool_)
        mask[3, 3] = True
        assert not contract(mask, bins=0, frames=1).any()

    def test_the_neighbours_are_the_ring_and_not_the_selection(self) -> None:
        ring = neighbours(self._block(), bins=1, frames=1)
        assert not ring[2:5, 2:6].any()
        assert ring[1:6, 1:7].sum() == 5 * 6 - 12
        assert not ring[0].any()

    def test_a_negative_amount_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="non-negative"):
            expand(self._block(), bins=-1)
        with pytest.raises(SelectionError, match="non-negative"):
            contract(self._block(), frames=-1)

    def test_cells_counts_what_the_mask_covers(self) -> None:
        assert cells(self._block()) == (12, 3, 4)


class TestMaskValidation:
    """A mask that cannot describe the spectrogram is refused, not guessed at."""

    def test_a_wrong_shape_is_refused_by_both_shapes(self) -> None:
        with pytest.raises(SelectionError, match=r"\(2, 2\).*\(3, 3\)"):
            check_mask(np.zeros((2, 2), dtype=bool), (3, 3))

    def test_an_empty_selection_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="covers no cells"):
            check_mask(np.zeros((3, 3), dtype=bool), (3, 3))

    def test_a_numeric_mask_is_read_as_boolean(self) -> None:
        checked = check_mask(np.array([[0, 1], [0, 0]]), (2, 2))
        assert checked.dtype == np.bool_
        assert checked.sum() == 1


class TestRegionList:
    """An ordered region list keeps one valid active region."""

    def test_add_keeps_order_and_makes_the_new_region_active(self) -> None:
        regions = RegionList()
        first = TimeFreqSelection(0.1, 0.2, 100.0, 200.0)
        second = TimeFreqSelection(0.3, 0.4, 300.0, 400.0)

        assert regions.add(first) == 0
        assert regions.add(second) == 1
        assert regions.regions == (first, second)
        assert regions.active is second
        assert regions.select(0) is first
        assert regions.active_index == 0
        assert list(regions) == [first, second]
        assert regions[1] is second

    def test_removing_the_active_region_keeps_a_valid_active_choice(self) -> None:
        regions = RegionList()
        first = TimeFreqSelection(0.1, 0.2, 100.0, 200.0)
        second = TimeFreqSelection(0.3, 0.4, 300.0, 400.0)
        third = TimeFreqSelection(0.5, 0.6, 500.0, 600.0)
        for region in (first, second, third):
            regions.add(region)
        regions.select(1)

        assert regions.remove() is second
        assert regions.regions == (first, third)
        assert regions.active is third
        assert regions.remove() is third
        assert regions.active is first
        assert regions.remove() is first
        assert regions.active is None
        with pytest.raises(IndexError, match="no active region"):
            regions.remove()

    def test_removing_an_earlier_region_shifts_the_active_index(self) -> None:
        regions = RegionList()
        first = TimeFreqSelection(0.1, 0.2, 100.0, 200.0)
        second = TimeFreqSelection(0.3, 0.4, 300.0, 400.0)
        regions.add(first)
        regions.add(second)

        assert regions.remove(0) is first
        assert regions.active_index == 0
        assert regions.active is second

    def test_selecting_a_missing_region_is_refused(self) -> None:
        regions = RegionList()
        with pytest.raises(IndexError, match="no region"):
            regions.select(0)

    def test_a_region_describes_its_bounds(self) -> None:
        region = TimeFreqSelection(0.1, 0.45, 100.0, 200.0)
        assert region.describe() == "100-200 Hz, 0.100-0.450 s"
