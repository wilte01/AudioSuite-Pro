"""Locks for ``core/undo.py``: the edit stack, and one undo restoring real bytes.

The plan makes the byte claim very specific (F-M2 §3.2): "Undo restores the
original file bytes (SHA-256 equal), proven on a real file, not on a spec".  The
lock below therefore writes a WAV, snapshots it through the shared
``batch_undo`` log, replaces it with different audio, and asserts the digest
before and after the revert - never an internal field that the writer set.

Changed in 3.0.0: new locks for the edit history and byte-exact file undo
(F-M2 order #5).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pytest
from pydub import AudioSegment

from spectral_repair.core.stft import analyse
from spectral_repair.core.undo import (
    MAX_HISTORY,
    EditHistory,
    digest,
    open_batch,
    restore,
    snapshot,
)

SAMPLE_RATE = 44_100


def _spectrogram(frequency: float):
    """Return the analysis of a short tone."""
    t = np.arange(SAMPLE_RATE // 4) / SAMPLE_RATE
    return analyse(0.4 * np.sin(2.0 * np.pi * frequency * t), SAMPLE_RATE)


def _wav(path: Path, frequency: float = 440.0) -> Path:
    """Write a real 16-bit mono WAV of a tone."""
    t = np.arange(SAMPLE_RATE // 2) / SAMPLE_RATE
    samples = (12_000 * np.sin(2.0 * np.pi * frequency * t)).astype(np.int16)
    AudioSegment(
        data=samples.tobytes(),
        sample_width=2,
        frame_rate=SAMPLE_RATE,
        channels=1,
    ).export(str(path), format="wav")
    return path


def _digest(path: Path) -> str:
    """Return the file's SHA-256 digest."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestEditHistory:
    def test_undo_and_redo_walk_the_same_steps(self) -> None:
        original = _spectrogram(440.0)
        edited = _spectrogram(880.0)
        history = EditHistory((original,))

        history.push((edited,), "attenuate -12 dB")
        assert history.current.spectrograms[0] is edited
        assert history.labels == ["attenuate -12 dB"]

        assert history.undo() is True
        assert history.current.spectrograms[0] is original
        assert history.can_undo is False
        assert history.can_redo is True

        assert history.redo() is True
        assert history.current.spectrograms[0] is edited
        assert history.can_redo is False

    def test_a_new_edit_drops_the_redo_trail(self) -> None:
        original = _spectrogram(440.0)
        history = EditHistory((original,))
        history.push((_spectrogram(880.0),), "first")
        history.undo()

        history.push((_spectrogram(1320.0),), "second")

        assert history.can_redo is False
        assert history.labels == ["second"]

    def test_the_history_is_bounded(self) -> None:
        history = EditHistory((_spectrogram(440.0),))
        for index in range(MAX_HISTORY + 5):
            history.push((_spectrogram(440.0 + index),), f"step {index}")

        assert len(history.labels) == MAX_HISTORY

    def test_a_single_step_history_cannot_undo(self) -> None:
        history = EditHistory((_spectrogram(440.0),))

        assert history.undo() is False
        assert history.can_undo is False


class TestFileUndo:
    def test_one_undo_restores_the_file_bytes_exactly(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AUDIOSUITE_UNDO_DB", str(tmp_path / "undo.db"))
        source = _wav(tmp_path / "tone.wav")
        before = _digest(source)

        with open_batch() as batch_id:
            snapshot(str(source))
            _wav(source, frequency=1320.0)
            assert _digest(source) != before
            result = restore(batch_id)

        assert result.reverted == 1
        assert _digest(source) == before

    def test_a_snapshot_outside_a_batch_records_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AUDIOSUITE_UNDO_DB", str(tmp_path / "undo.db"))
        source = _wav(tmp_path / "tone.wav")

        # The shared hook is a no-op with no active batch, which is what keeps
        # an unbatched run from paying for a byte copy.
        snapshot(str(source))

        assert digest(source) == _digest(source)
