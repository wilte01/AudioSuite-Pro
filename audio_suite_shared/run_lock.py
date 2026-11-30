"""run_lock.py — one batch run at a time over one folder.

A launcher that starts a tool once per selected file (MusicBee's external
application is one) hands ten processes the *same* album folder, and ten
processes then read and write the same tags and the same remote service at
once.  On 2026-11-29 ten ``audiosuite lyrics`` runs over one album split their
log records into each other's lines, wrote tags concurrently, and between them
earned enough HTTP 429 answers that six of the album's tracks were left
without lyrics.  The runs were not duplicates of one another by accident: each
one was a legitimate launch that should have waited, or returned.

:func:`single_instance` is the guard: an exclusive cross-process lock keyed on
the folder's resolved path, taken non-blocking, so the second caller is told
"someone else has this folder" instead of joining in.  The lock file lives in
the system temp directory rather than the music folder - a run must not leave
a file behind in the album it is tagging - and its name is a hash of the
resolved, case-folded path, so ``D:\\\\Album``, ``D:\\\\Album\\\\.`` and a differently
cased spelling all name the same lock.

Why the folder alone, and not the folder plus the command's name
----------------------------------------------------------------

The damage the guard exists to prevent is not "the same command ran twice"; it
is two processes writing one album's tags at the same moment.  A tag write
here is not a small edit: mutagen serialises the whole tag block, so a
``lyrics`` run and a ``bpm`` run over one album each write the frame set they
read at the start, and whichever finishes last silently drops the other's
frames - a different command's overlapping write is the *same* corruption
class, not a lesser one.  Keying on the command would therefore guard the
narrow case that was reported and leave every cross-tool collision open.

So one folder has one lock, whoever asks for it, and a command that changes
nothing - a read-only scan - simply does not take it.  That is the only
distinction the guard needs: writing commands share the folder, read-only ones
stay out of the way.  The cost is that a deliberately queued
``audiosuite bpm`` followed by ``audiosuite lyrics`` over one folder does not
overlap: the second reports that the folder is busy rather than risking a tag
block neither run would notice losing.  The refusal names the holder, so the
user can tell whether to wait for it or stop it.

Windows uses ``msvcrt.locking`` and every other platform ``fcntl.flock``, the
same two arms as the config-file lock in :mod:`audio_suite_shared.suite_config`.
Both are advisory: they stop this suite's own runs from overlapping, not
another program from opening the same files.

Changed in 3.0.0: new module - one run per folder, whatever command asks
(MusicBee launches a tool once per selected track).
Changed in 3.0.0: ``FolderRunLock`` is the mechanism's own object, so the GUI
windows can claim a folder on the Tk thread and release it when their worker
ends - the pair a ``with`` block in :func:`single_instance` cannot span - and
the two surfaces therefore contend for the same lock file.
Changed in 3.0.0: a claim is never shared inside one process.  A window used
to share the claim its own process already held, because a run whose worker
never started left one behind; the window now gives a claim back when its
worker does not start, so sharing only ever meant one process could hold one
folder twice - the collision the lock exists to prevent.
Changed in 3.0.0: ``REFUSED_EXIT_CODE`` is how a launcher that refuses the
folder tells the Master Driver it did nothing.  A record file could have
carried the same fact, but the driver would have had to find it, clear it and
trust that no other batch overwrote it, and a refused window the driver
launched left the batch waiting on an idle window that never exited at all.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import os
import tempfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(f"audio_suite.{__name__}")

#: Sub-directory of the system temp directory holding the lock files.  Shared
#: by every tool that guards a folder, so the name is spelled once here.
LOCK_DIRECTORY_NAME = "audiosuite_run_locks"

#: Byte 0 is the locked region; the holder's description starts after it.  Two
#: constants rather than one offset because a lock and a record of who holds it
#: are different things, and only the first may overlap the file's start.
_LOCKED_BYTE = 1
_RECORD_WIDTH = 128

#: Exit status a launcher returns when it found the folder held by another run
#: and did nothing.  Exit 0 already means "ran", so a refusal needs a status
#: of its own: a window the Master Driver launched exits with this code rather
#: than staying open, and the driver reports that step as refused instead of
#: completed (``master_driver.batch_orchestrator.StepStatus.REFUSED``).
#:
#: ``EX_TEMPFAIL`` from ``sysexits.h``: the run failed for a reason that goes
#: away by itself, which is exactly what a held folder is.  A small number such
#: as 1 or 3 would be read as an ordinary failure - 3 is Windows'
#: ``ERROR_PATH_NOT_FOUND``, which a crashed tool can surface - and a batch
#: would call that crash a refusal.  The command line keeps its own documented
#: exit 1 for a refused command; this status belongs to the window, whose exit
#: the driver classifies.
REFUSED_EXIT_CODE = 75


def lock_path_for(folder: str | Path) -> Path:
    """Return the lock file guarding *folder*, creating its directory.

    The name is derived from the resolved path alone, so two spellings of one
    folder (``D:\\\\Album`` and ``D:\\\\Album\\\\.``, either case) share one lock,
    while two folders never do, and every command over that folder contends for
    the same lock.  Resolving also means a symlink or a relative path from a
    different working directory cannot slip past the guard.

    Args:
        folder: The folder a run is about to process.

    Returns:
        The lock file's path in the system temp directory.

    Raises:
        OSError: If the lock directory cannot be created.  The caller decides
            whether that is fatal; :func:`single_instance` treats it as one.
    """
    resolved = Path(folder).expanduser().resolve()
    key = os.path.normcase(str(resolved))
    digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:32]
    directory = Path(tempfile.gettempdir()) / LOCK_DIRECTORY_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{digest}.lock"


def _lock(handle: int) -> None:
    """Take an exclusive, non-blocking lock on *handle*'s first byte.

    Raises:
        OSError: If another process already holds it.
    """
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle, msvcrt.LK_NBLCK, _LOCKED_BYTE)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)  # type: ignore[attr-defined]


def _unlock(handle: int) -> None:
    """Release the lock :func:`_lock` took on *handle*."""
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle, msvcrt.LK_UNLCK, _LOCKED_BYTE)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_UN)  # type: ignore[attr-defined]


def _record_holder(handle: int, command: str) -> None:
    """Write who holds the lock after the locked byte, for a refused caller.

    Best effort on purpose: the record explains a refusal, and a caller that
    cannot write it still holds a valid lock.
    """
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    text = f"{command or 'audiosuite'}\t{os.getpid()}\t{started}"
    record = text.encode("utf-8", "replace")[:_RECORD_WIDTH]
    try:
        os.lseek(handle, _LOCKED_BYTE, os.SEEK_SET)
        os.write(handle, record.ljust(_RECORD_WIDTH, b" "))
    except OSError as exc:  # pragma: no cover - a lock without its label
        logger.debug("Could not record the run-lock holder: %s", exc)


def describe_holder(folder: str | Path) -> str:
    """Return who holds *folder*'s lock, or ``""`` when that cannot be read.

    A refusal that says only "the folder is busy" leaves the user guessing
    whether the other run is their own launch, a scheduled task, or a stuck
    process.  The holder's command, PID and start time are written when the
    lock is taken, so reading the file back answers that.  Every failure path
    returns an empty string: the description is a courtesy, never a reason to
    report a refusal differently.

    Args:
        folder: The folder whose lock to describe.

    Returns:
        ``"<command>, PID <pid>, started <iso time>"``, or ``""``.
    """
    try:
        with lock_path_for(folder).open("rb") as handle:
            handle.seek(_LOCKED_BYTE)
            raw = handle.read(_RECORD_WIDTH).decode("utf-8", "replace").strip()
    except OSError:
        return ""
    parts = [part.strip() for part in raw.split("\t")]
    if not parts or not parts[0] or len(parts) < 2 or not parts[1].isdigit():
        return ""
    described = f"{parts[0]}, PID {parts[1]}"
    if len(parts) > 2 and parts[2]:
        described += f", started {parts[2]}"
    return described


class FolderRunLock:
    """An exclusive claim on one folder, held for the length of one run.

    This is the mechanism behind :func:`single_instance`, and the one a GUI
    window uses where a ``with`` block cannot span its run: a window claims the
    folder on the Tk thread, before its worker starts, and releases it when the
    worker ends - often on a different thread - so a batch run launched from a
    window contends for the same file as a CLI run over the same album.

    ``acquire`` returns ``True`` when this caller owns the folder and ``False``
    when another run does; a lock file that cannot be opened at all also
    returns ``True`` (with a warning), because refusing to work over a missing
    temp file would turn the guard into an outage.  ``release`` is idempotent
    and safe to call from the thread that ended the run.

    A claim is never shared, inside one process or across two.  A window and a
    command line are equally a run over the folder, and letting one process
    hold the same folder twice would let it rewrite one album twice at once -
    the collision this class exists to prevent.  The window that used to need
    the exception releases instead: the shell gives the claim back when the
    thread it was taken for never starts, so the folder is free for its own
    retry and for every other surface (``SuiteApp.release_folder_run``).
    """

    def __init__(self, folder: str | Path, *, command: str = "") -> None:
        """Record the folder to guard and the command claiming it.

        Args:
            folder: The folder the run is about to process.
            command: The caller's name, recorded so a refused run can report
                who holds the folder.  It is a label, not part of the key.
        """
        self.folder = folder
        self.command = command
        self._handle: int | None = None
        self._path: Path | None = None

    @property
    def is_held(self) -> bool:
        """Whether this lock currently answers for the folder."""
        return self._handle is not None

    def acquire(self) -> bool:
        """Take the folder's lock non-blocking.

        Returns:
            ``True`` when this caller owns the folder (including when the lock
            file could not be opened, which is logged), ``False`` when another
            run already holds it.
        """
        try:
            path = lock_path_for(self.folder)
        except OSError as exc:
            logger.warning(
                "Could not open the run lock for %s: %s; continuing unguarded",
                self.folder,
                exc,
            )
            return True
        try:
            handle = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
        except OSError as exc:
            logger.warning(
                "Could not open the run lock for %s: %s; continuing unguarded",
                self.folder,
                exc,
            )
            return True
        try:
            _lock(handle)
        except OSError:
            os.close(handle)
            return False
        self._handle = handle
        self._path = path
        _record_holder(handle, self.command)
        return True

    def release(self) -> None:
        """Release the folder, if this lock still holds it.

        Called from a ``finally`` on whichever thread ended the run, so a
        crashed run does not keep the folder locked.  Releasing twice, or
        releasing a lock that never acquired it, does nothing.
        """
        self._close()

    def _close(self) -> None:
        """Close the lock file once no claim answers for the folder."""
        handle, self._handle = self._handle, None
        if handle is None:
            return
        self._path = None
        try:
            _unlock(handle)
        except OSError:  # pragma: no cover - closing releases it anyway
            pass
        os.close(handle)


@contextlib.contextmanager
def single_instance(folder: str | Path, *, command: str = "") -> Iterator[bool]:
    """Hold the folder's run lock for the duration of the ``with`` block.

    Args:
        folder: The folder a run is about to process.
        command: The caller's name, recorded so a refused run can report who
            holds the folder.  It is a label, not part of the lock's key: every
            command over one folder contends for the same lock (see the module
            docstring).

    Yields:
        ``True`` when this caller owns the folder and should do the work,
        ``False`` when another run - of this command or any other writing one -
        already holds it.  A caller that receives ``False`` must do nothing:
        the other run is processing exactly the same files, and a second pass
        would only duplicate its work, its requests and its tag writes.

    The lock is released when the block exits, including by an exception, so a
    crashed run does not keep the folder locked.  A lock file that cannot be
    opened at all yields ``True`` and logs a warning: refusing to work because
    a temp file is missing would turn the guard into an outage, while the
    duplicate run it fails to prevent is the situation this module exists to
    make rare rather than the only one possible.

    The mechanics live in :class:`FolderRunLock`, which the GUI windows use
    directly: their claim starts on the Tk thread and ends when their worker
    does, so a ``with`` block cannot span it.
    """
    lock = FolderRunLock(folder, command=command)
    acquired = lock.acquire()
    try:
        yield acquired
    finally:
        lock.release()
