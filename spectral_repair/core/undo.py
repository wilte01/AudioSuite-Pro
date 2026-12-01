"""undo.py — the edit stack, and the file's original bytes behind it.

Two undos exist because two different things get lost.

The **edit stack** is in memory: every operation the editor applies is a new
set of spectrograms on top of the previous one, so undo/redo walks those
without touching the file at all.  A repair is only written when the user saves.

The **file undo** is the suite's shared ``batch_undo`` log.  Saving a repair
snapshots the whole file's bytes *before* the write, so one entry in the Undo
Tag Edits window restores the audio and its tags exactly - which the plan
demands as a SHA-256 equality on a real file rather than a tolerance (§3.2).

Changed in 3.0.0: new module — bounded edit history and byte-exact file undo
(F-M2 order #5).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from audio_suite_shared.batch_undo import (
    RevertResult,
    active_batch,
    record_audio_overwrite_snapshot,
    revert_batch_by_id,
)
from spectral_repair.core.ops import RepairReport
from spectral_repair.core.stft import Spectrogram

if TYPE_CHECKING:
    from spectral_repair.core.file_processor import RepairSettings

#: Edits kept in one window's history.  A spectral repair is a deliberate edit,
#: not a keystroke, so fifty steps is a session's worth; an unbounded list would
#: hold fifty multi-megabyte spectrograms and never give the memory back.
MAX_HISTORY = 50

#: The undo batch's tool and operation labels, as the Undo Tag Edits window
#: shows them.
TOOL_NAME = "spectral_repair"
OPERATION = "spectral_edit"


@dataclass(frozen=True)
class EditStep:
    """One state of the document, and what produced it.

    Attributes:
        label: The operation that made this step (``"original"`` for the file
            as opened).
        spectrograms: One analysis per channel, all on the same grid.
        report: What the operation measured, when this step is an edit.
        settings: The repair that produced this step, so a save can measure
            the same band in the audio it writes instead of guessing it from
            whatever the panel holds by then.
    """

    label: str
    spectrograms: tuple[Spectrogram, ...]
    report: RepairReport | None = None
    settings: RepairSettings | None = None

    def relabelled(self, label: str) -> EditStep:
        """Return this step under another label.

        Args:
            label: The new label.

        Returns:
            A copy carrying *label*.
        """
        return replace(self, label=label)


class EditHistory:
    """The bounded undo/redo stack of one opened file."""

    def __init__(self, spectrograms: Sequence[Spectrogram]) -> None:
        """Open a history whose first step is the file as it was loaded.

        Args:
            spectrograms: One analysis per channel.

        Raises:
            ValueError: If no analysable state was supplied.
        """
        if not spectrograms:
            raise ValueError("An edit history needs at least one spectrogram.")
        self._steps: list[EditStep] = [EditStep("original", tuple(spectrograms), None)]
        self._index = 0

    @property
    def current(self) -> EditStep:
        """Return the step the document is showing."""
        return self._steps[self._index]

    @property
    def original(self) -> EditStep:
        """Return the first step the history holds, which the file was opened as."""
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
        """Return the labels of the applied edits, oldest first."""
        return [step.label for step in self._steps[1 : self._index + 1]]

    @property
    def is_modified(self) -> bool:
        """Return whether the document differs from the file as loaded."""
        return self._index > 0

    def push(
        self,
        spectrograms: Sequence[Spectrogram],
        label: str,
        report: RepairReport | None = None,
        settings: RepairSettings | None = None,
    ) -> EditStep:
        """Record *spectrograms* as the new current step.

        The redo trail is dropped, because a new edit from an undone state is a
        different future than the one that trail described.

        Args:
            spectrograms: One analysis per channel, on the same grid.
            label: The operation's name, as the history shows it.
            report: The operation's measured report, if it has one.
            settings: The repair that produced it, kept for the save path's
                measurement of the written audio.

        Returns:
            The step that was appended.

        Raises:
            ValueError: If no spectrogram was supplied.
        """
        if not spectrograms:
            raise ValueError("An edit needs at least one spectrogram.")
        del self._steps[self._index + 1 :]
        step = EditStep(label, tuple(spectrograms), report, settings)
        self._steps.append(step)
        if len(self._steps) > MAX_HISTORY + 1:
            # Drop the oldest edit and the base state with it; the remaining
            # first step becomes the base, so `is_modified` stays truthful.
            del self._steps[0]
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


def digest(path: str | Path) -> str:
    """Return the file's SHA-256 digest, in chunks.

    Args:
        path: The file to hash.

    Returns:
        The hexadecimal digest.
    """
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


@contextmanager
def open_batch(
    *,
    tool: str = TOOL_NAME,
    operation: str = OPERATION,
    db_path: str | Path | None = None,
) -> Iterator[str]:
    """Open the undo batch a save records into.

    Args:
        tool: Tool identifier stored on the batch.
        operation: Operation label stored on the batch.
        db_path: Undo-log database; ``None`` uses the shared default.

    Yields:
        The batch id.
    """
    with active_batch(tool, operation, db_path=db_path) as batch_id:
        yield batch_id


def snapshot(path: str | Path, operation: str = OPERATION) -> None:
    """Store the file's bytes in the active batch, before it is rewritten.

    A no-op when no batch is active, so an unbatched save pays nothing.

    Args:
        path: The file that is about to be replaced.
        operation: Operation label kept on the undo record.
    """
    record_audio_overwrite_snapshot(str(path), operation)


def restore(batch_id: str, db_path: str | Path | None = None) -> RevertResult:
    """Put a batch's snapshotted files back byte for byte.

    Args:
        batch_id: The batch to revert.
        db_path: Undo-log database; ``None`` uses the shared default.

    Returns:
        The shared revert summary.
    """
    return revert_batch_by_id(batch_id, db_path=db_path)


__all__ = [
    "MAX_HISTORY",
    "OPERATION",
    "TOOL_NAME",
    "EditHistory",
    "EditStep",
    "digest",
    "open_batch",
    "restore",
    "snapshot",
]
