"""Locks for ``audio_suite_shared/run_lock.py``: one run per folder.

The guard exists because a launcher can start the same batch command once per
selected file, and ten processes over one album then tag the same files and
query the same service concurrently (2026-11-29).  These locks pin the
semantics the commands rely on: a second caller over the same folder is told so
rather than admitted, *whatever command it is* - two different tools rewriting
one album's tag block is the same corruption class, so the key is the folder
and not the folder plus a command name - differently spelled paths of one
folder share a lock, different folders never collide, a run that exits leaves
the folder free, and the refusal can name who holds it.

Changed in 3.0.0: new file, added with the guard it locks.
Changed in 3.0.0: keyed on the folder alone.  The first version scoped the
lock to the command, which left ``lyrics`` and ``bpm`` free to rewrite the same
tag block at once; the cross-tool lock below is the regression that pins the
correction.
Changed in 3.0.0: covers ``FolderRunLock``, the object a GUI window claims with,
including the one process rule a window needs and a command line does not - its
own earlier claim is shared, never refused against the window itself.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from audio_suite_shared.run_lock import (
    FolderRunLock,
    describe_holder,
    lock_path_for,
    single_instance,
)


class TestExclusion:
    """The second caller over one folder is refused while the first works."""

    def test_the_first_caller_owns_the_folder(self, tmp_path: Path) -> None:
        with single_instance(tmp_path) as acquired:
            assert acquired is True

    def test_a_second_caller_is_refused(self, tmp_path: Path) -> None:
        with single_instance(tmp_path) as first:
            assert first is True
            with single_instance(tmp_path) as second:
                assert second is False

    def test_a_different_command_is_refused_too(self, tmp_path: Path) -> None:
        """The defect this lock was corrected for: two tools, one tag block.

        ``lyrics`` and ``bpm`` both serialise the whole tag on save, so the
        second's write drops the first's frames.  A command-scoped lock let
        exactly that pair run together.
        """
        with single_instance(tmp_path, command="lyrics") as first:
            assert first is True
            with single_instance(tmp_path, command="bpm") as second:
                assert second is False

    def test_the_folder_is_free_once_the_first_run_ends(self, tmp_path: Path) -> None:
        with single_instance(tmp_path) as first:
            assert first is True
        with single_instance(tmp_path) as again:
            assert again is True

    def test_a_raised_error_still_releases_the_folder(self, tmp_path: Path) -> None:
        with pytest.raises(RuntimeError):
            with single_instance(tmp_path) as acquired:
                assert acquired is True
                raise RuntimeError("worker crashed")
        with single_instance(tmp_path) as again:
            assert again is True

    def test_a_refused_caller_does_not_release_the_holder(self, tmp_path: Path) -> None:
        """Leaving the second block must not unlock the first caller's file."""
        with single_instance(tmp_path) as first:
            assert first is True
            with single_instance(tmp_path) as second:
                assert second is False
            with single_instance(tmp_path) as third:
                assert third is False


class TestHolderDescription:
    """A refusal can say who is working the folder, not only that it is busy."""

    def test_the_holder_is_named_with_its_command_and_pid(self, tmp_path: Path) -> None:
        with single_instance(tmp_path, command="lyrics"):
            described = describe_holder(tmp_path)
            assert described.startswith("lyrics, PID ")
            assert ", started " in described

    def test_the_description_follows_the_holder(self, tmp_path: Path) -> None:
        with single_instance(tmp_path, command="lyrics"):
            first = describe_holder(tmp_path)
        with single_instance(tmp_path, command="bpm"):
            second = describe_holder(tmp_path)
        assert first.startswith("lyrics, PID ")
        assert second.startswith("bpm, PID ")

    def test_a_free_folder_has_no_holder(self, tmp_path: Path) -> None:
        assert describe_holder(tmp_path) == ""

    def test_a_lock_without_a_record_does_not_invent_one(self, tmp_path: Path) -> None:
        """A truncate leaves the locked byte only; the reader must not guess."""
        with single_instance(tmp_path):
            pass
        lock_path_for(tmp_path).write_bytes(b"\x00")
        assert describe_holder(tmp_path) == ""


class TestKeying:
    """The lock follows the folder, not the spelling in a command line."""

    @pytest.mark.parametrize("spelling", [".", "sub/.."])
    def test_one_folder_has_one_lock_however_it_is_spelled(
        self, tmp_path: Path, spelling: str
    ) -> None:
        (tmp_path / "sub").mkdir()
        expected = lock_path_for(tmp_path)
        assert lock_path_for(tmp_path / spelling) == expected

    def test_a_parent_and_its_child_are_different_folders(self, tmp_path: Path) -> None:
        child = tmp_path / "album"
        child.mkdir()
        assert lock_path_for(child) != lock_path_for(tmp_path)

    def test_two_child_folders_do_not_share_a_lock(self, tmp_path: Path) -> None:
        one = tmp_path / "one"
        two = tmp_path / "two"
        one.mkdir()
        two.mkdir()
        assert lock_path_for(one) != lock_path_for(two)
        with single_instance(one):
            with single_instance(two) as other:
                assert other is True

    def test_the_lock_is_not_written_into_the_music_folder(
        self, tmp_path: Path
    ) -> None:
        """A run must leave no guard file in the album it is tagging."""
        album = tmp_path / "album"
        album.mkdir()
        with single_instance(album) as acquired:
            assert acquired is True
            assert list(album.iterdir()) == []


class TestAClaimIsNeverShared:
    """One folder, one holder - in one process exactly as across two.

    A window claims on the Tk thread and releases when its worker ends.  It
    used to be allowed to share a claim its own process already held, because
    a run whose worker never started left one behind; the window now gives
    that claim back when its worker does not start, so sharing is gone.
    Letting one process hold one folder twice would let it rewrite the same
    album twice at once - the collision this lock exists to prevent.
    """

    def test_a_second_claim_in_one_process_is_refused(self, tmp_path: Path) -> None:
        first = FolderRunLock(tmp_path, command="bpm")
        assert first.acquire() is True

        second = FolderRunLock(tmp_path, command="bpm")

        assert second.acquire() is False, "one process held the album twice"
        first.release()

    def test_the_folder_is_free_once_the_claim_is_released(
        self, tmp_path: Path
    ) -> None:
        first = FolderRunLock(tmp_path, command="bpm")
        assert first.acquire() is True
        first.release()

        second = FolderRunLock(tmp_path, command="bpm")
        assert second.acquire() is True, (
            "a released claim still refused its own process"
        )
        second.release()

    def test_a_command_line_run_sees_a_window_claim_held(self, tmp_path: Path) -> None:
        window = FolderRunLock(tmp_path, command="bpm")
        assert window.acquire() is True

        with single_instance(tmp_path, command="audiosuite bpm") as other:
            assert other is False

        window.release()
