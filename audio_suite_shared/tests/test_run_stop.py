"""test_run_stop.py — the one "stop after this file" signal.

A batch window stops without killing the process (2026-12-10, phase 2 of
PLAN_2026-12-10_user_experience.md).  The rule is *stop after the current
file*: the file already being written finishes, the files not started are
skipped, and the report is still written.

Changed in 3.3.1: the Stop button's lock.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from audio_suite_shared import run_stop
from audio_suite_shared.file_processor_base import BaseFileProcessor


@pytest.fixture(autouse=True)
def _fresh_signal() -> Iterator[None]:
    """Every test starts with no stop request."""
    run_stop.clear_stop()
    yield
    run_stop.clear_stop()


class TestTheSignal:
    """One process-wide flag, set by the Stop button."""

    def test_a_run_starts_unstoppped(self) -> None:
        assert run_stop.stop_requested() is False

    def test_a_request_is_visible_to_the_worker(self) -> None:
        run_stop.request_stop()

        assert run_stop.stop_requested() is True

    def test_clearing_lets_the_next_run_start(self) -> None:
        run_stop.request_stop()
        run_stop.clear_stop()

        assert run_stop.stop_requested() is False


class TestTheSharedLoopsHonourIt:
    """A stopped run finishes the current file and skips the rest."""

    def test_no_worker_starts_after_the_request(self) -> None:
        processor = BaseFileProcessor(max_workers=1)
        run_stop.request_stop()
        seen: list[str] = []

        results = processor.process_batch(["a.mp3", "b.mp3"], seen.append)

        assert seen == []
        assert results == [None, None]

    def test_a_run_without_a_request_processes_every_file(self) -> None:
        processor = BaseFileProcessor(max_workers=1)
        seen: list[str] = []

        processor.process_batch(["a.mp3", "b.mp3"], seen.append)

        assert seen == ["a.mp3", "b.mp3"]
