"""Locks for ``audio_suite_shared/trace_selection.py``.

A time selection is a half-open span of frames inside the audio.  These tests
lock its validation, the clamp that maps a drag to the audio's edges, and the
expand and contract moves, including the refusals that must leave the
selection unchanged.

Changed in 3.6.0: new tests for the shared time-selection model (WP-1).
"""

from __future__ import annotations

import pytest

from audio_suite_shared.trace_selection import (
    SelectionError,
    TimeSelection,
    validate_time_bounds,
)


class TestValidation:
    """A selection that cannot lie in the audio is refused at construction."""

    def test_a_span_inside_the_audio_is_valid(self) -> None:
        selection = TimeSelection(100, 400, 1000)
        assert selection.validate() is selection
        assert selection.length_frames == 300

    def test_the_whole_audio_is_a_valid_selection(self) -> None:
        selection = TimeSelection(0, 1000, 1000)
        assert selection.length_frames == 1000

    def test_the_end_must_be_later_than_the_start(self) -> None:
        with pytest.raises(SelectionError, match="must be later"):
            TimeSelection(400, 100, 1000)
        with pytest.raises(SelectionError, match="must be later"):
            TimeSelection(100, 100, 1000)

    def test_the_selection_must_lie_inside_the_audio(self) -> None:
        with pytest.raises(SelectionError, match="must not start before frame 0"):
            TimeSelection(-1, 100, 1000)
        with pytest.raises(SelectionError, match="must not end after frame 1000"):
            TimeSelection(0, 1001, 1000)

    def test_the_audio_must_hold_at_least_one_frame(self) -> None:
        with pytest.raises(SelectionError, match="at least one frame"):
            TimeSelection(0, 1, 0)
        with pytest.raises(SelectionError, match="at least one frame"):
            TimeSelection(0, 1, -10)

    def test_frames_must_be_whole_numbers_and_not_booleans(self) -> None:
        candidates = (
            (1.5, 10, 100),
            (True, 10, 100),
            (0, 10.0, 100),
            (0, 10, "100"),
        )
        for start, end, total in candidates:
            with pytest.raises(SelectionError, match="whole number of frames"):
                TimeSelection(start, end, total)  # type: ignore[arg-type]

    def test_the_selection_is_immutable(self) -> None:
        selection = TimeSelection(0, 10, 100)
        with pytest.raises(AttributeError):
            selection.start_frame = 5  # type: ignore[misc]


class TestClamp:
    """A dragged range is brought inside the audio, or refused if empty."""

    def test_a_range_inside_the_audio_is_kept(self) -> None:
        assert TimeSelection.clamp(10, 20, 100) == TimeSelection(10, 20, 100)

    def test_edges_outside_the_audio_move_to_its_edges(self) -> None:
        assert TimeSelection.clamp(-50, 20, 100) == TimeSelection(0, 20, 100)
        assert TimeSelection.clamp(90, 500, 100) == TimeSelection(90, 100, 100)
        assert TimeSelection.clamp(-50, 500, 100) == TimeSelection(0, 100, 100)

    def test_a_range_outside_the_audio_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="does not overlap"):
            TimeSelection.clamp(150, 200, 100)
        with pytest.raises(SelectionError, match="does not overlap"):
            TimeSelection.clamp(100, 200, 100)
        with pytest.raises(SelectionError, match="does not overlap"):
            TimeSelection.clamp(-50, 0, 100)

    def test_a_reversed_range_is_refused_rather_than_swapped(self) -> None:
        with pytest.raises(SelectionError, match="must be later"):
            TimeSelection.clamp(50, 20, 100)

    def test_bad_values_are_refused(self) -> None:
        with pytest.raises(SelectionError, match="at least one frame"):
            TimeSelection.clamp(0, 1, 0)
        with pytest.raises(SelectionError, match="whole number of frames"):
            TimeSelection.clamp(0, 1.5, 100)  # type: ignore[arg-type]
        with pytest.raises(SelectionError, match="whole number of frames"):
            TimeSelection.clamp(0, 10, True)  # type: ignore[arg-type]


class TestExpandAndContract:
    """Both moves change the two edges by the same number of frames."""

    def test_expand_grows_both_edges_by_the_amount(self) -> None:
        selection = TimeSelection(100, 200, 1000)
        assert selection.expand(25) == TimeSelection(75, 225, 1000)

    def test_expand_stops_at_the_audio_edges(self) -> None:
        assert TimeSelection(10, 90, 100).expand(50) == TimeSelection(0, 100, 100)
        assert TimeSelection(0, 100, 100).expand(10) == TimeSelection(0, 100, 100)

    def test_contract_shrinks_both_edges_by_the_amount(self) -> None:
        selection = TimeSelection(100, 200, 1000)
        assert selection.contract(25) == TimeSelection(125, 175, 1000)
        assert TimeSelection(100, 200, 1000).contract(49) == TimeSelection(
            149, 151, 1000
        )

    def test_a_zero_amount_keeps_an_equal_selection(self) -> None:
        selection = TimeSelection(100, 200, 1000)
        assert selection.expand(0) == selection
        assert selection.contract(0) == selection

    def test_contract_refuses_to_leave_no_frames(self) -> None:
        with pytest.raises(SelectionError, match="cannot be contracted"):
            TimeSelection(100, 101, 1000).contract(1)
        with pytest.raises(SelectionError, match="cannot be contracted"):
            TimeSelection(100, 200, 1000).contract(50)
        with pytest.raises(SelectionError, match="cannot be contracted"):
            TimeSelection(0, 2, 1000).contract(1)

    def test_negative_or_fractional_amounts_are_refused(self) -> None:
        selection = TimeSelection(100, 200, 1000)
        with pytest.raises(SelectionError, match="non-negative"):
            selection.expand(-1)
        with pytest.raises(SelectionError, match="non-negative"):
            selection.contract(-1)
        with pytest.raises(SelectionError, match="whole number of frames"):
            selection.expand(1.5)  # type: ignore[arg-type]
        with pytest.raises(SelectionError, match="whole number of frames"):
            selection.contract(True)  # type: ignore[arg-type]


class TestSharedTimeBounds:
    """The seconds-based checker refuses the same malformed bounds."""

    def test_ordered_finite_seconds_are_accepted(self) -> None:
        validate_time_bounds(0.0, 1.5)

    def test_a_reversed_or_equal_range_is_refused(self) -> None:
        with pytest.raises(SelectionError, match="must be later"):
            validate_time_bounds(0.4, 0.2)
        with pytest.raises(SelectionError, match="must be later"):
            validate_time_bounds(0.2, 0.2)

    def test_non_finite_seconds_are_refused(self) -> None:
        candidates = (
            (float("nan"), 1.0),
            (0.0, float("nan")),
            (0.0, float("inf")),
            (float("-inf"), 1.0),
        )
        for start, end in candidates:
            with pytest.raises(SelectionError, match="finite"):
                validate_time_bounds(start, end)
