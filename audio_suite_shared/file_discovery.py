"""
file_discovery.py - part of BaseFileProcessor, split out in 2.4.3.

WP-9 #2 moved this group of methods off :class:`BaseFileProcessor` into
``FileDiscoveryMixin``. Method bodies are unchanged, and ``file_processor_base``
still re-exports every public name, so existing importers are
unaffected.

Changed in 2.4.3: split out of ``audio_suite_shared.file_processor_base``
(PLAN_2026-11-03_2.4.3_structure.md WP-9).
Changed in 3.2.0: ``find_audio_files`` is the suite's one directory scan
(REC-1). Flat mode is the same ``os.scandir`` of base names it has always been;
recursive mode walks the tree and returns paths **relative to the scanned
root**, so every per-file worker's ``os.path.join(dir_path, name)`` keeps
working unchanged. The root's failure is re-raised as the operating system's
own error (the walker's contract) and translated into the typed errors by
``FileDiscoveryMixin`` (the processor's contract); a nested unreadable
directory is logged and skipped.
"""

from __future__ import annotations

import logging
import os

from .audio_formats import SUPPORTED_EXTENSIONS
from .constants import DEFAULT_RECURSIVE_SCAN
from .exceptions import AudioDirectoryError, AudioPermissionError

logger = logging.getLogger(f"audio_suite.{__name__}")


def find_audio_files(
    dir_path: str,
    extensions: tuple[str, ...] | None = None,
    *,
    recursive: bool | None = None,
) -> list[str]:
    """List the audio files under *dir_path*.

    Args:
        dir_path: Directory to scan.
        extensions: Extensions to accept, including the leading dot. ``None``
            uses :data:`SUPPORTED_EXTENSIONS`.
        recursive: Whether to walk sub-folders. ``None`` follows
            :data:`DEFAULT_RECURSIVE_SCAN`, so a caller with no opinion
            inherits the product default instead of pinning a literal.

    Returns:
        Flat mode: file names only, in the directory's own listing order -
        the 3.1.0 contract, unchanged. Recursive mode: paths relative to
        *dir_path* (``"Album/01 - Track.flac"``), files in name order inside
        each directory and directories in name order, so a walk is
        reproducible.

    Raises:
        PermissionError: The scanned **root** could not be read.
        OSError: The scanned **root** failed for any other reason.
    """
    if extensions is None:
        extensions = SUPPORTED_EXTENSIONS
    if recursive is None:
        recursive = DEFAULT_RECURSIVE_SCAN
    if not recursive:
        return [
            entry.name
            for entry in os.scandir(dir_path)
            if entry.is_file() and entry.name.lower().endswith(extensions)
        ]
    return _walk_relative(dir_path, extensions)


def _walk_relative(dir_path: str, extensions: tuple[str, ...]) -> list[str]:
    """Walk *dir_path*, returning matching paths relative to it.

    Explicit recursion (rather than ``os.walk``) so an unreadable directory is
    attributed precisely: the root re-raises, any nested directory is logged
    and skipped. An entry whose type cannot be read is treated as a file,
    which is what the converter's own scan did before it was folded in here.
    """
    root = os.path.abspath(dir_path)
    files: list[str] = []
    # (path relative to dir_path, absolute directory path)
    pending: list[tuple[str, str]] = [("", dir_path)]

    while pending:
        rel_dir, current = pending.pop(0)
        try:
            with os.scandir(current) as entries:
                children = sorted(entries, key=lambda entry: entry.name)
        except OSError as exc:
            if os.path.abspath(current) == root:
                raise
            logger.warning(
                "Skipping unreadable directory %s during scan: %s", current, exc
            )
            continue

        subdirs: list[tuple[str, str]] = []
        for entry in children:
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
            except OSError:
                is_dir = False
            if is_dir:
                subdirs.append(
                    (
                        os.path.join(rel_dir, entry.name) if rel_dir else entry.name,
                        entry.path,
                    )
                )
            elif entry.name.lower().endswith(extensions):
                files.append(
                    os.path.join(rel_dir, entry.name) if rel_dir else entry.name
                )
        pending.extend(sorted(subdirs))

    return files


class FileDiscoveryMixin:
    """Discovery half of ``BaseFileProcessor``: one directory, one file list."""

    def discover_audio_files(
        self,
        dir_path: str,
        extensions: tuple[str, ...] | None = None,
        *,
        recursive: bool | None = None,
    ) -> list[str]:
        """
        Discover audio files in directory with consistent filtering logic.

        Recursive discovery returns paths relative to *dir_path*, which every
        per-file worker already joins onto the scanned folder.

        Raises AudioPermissionError or AudioDirectoryError on failure —
        never swallows OS errors silently.
        """
        try:
            return find_audio_files(dir_path, extensions, recursive=recursive)
        except PermissionError as exc:
            raise AudioPermissionError(
                f"Permission denied accessing directory: {dir_path}",
                path=dir_path,
                original=exc,
            ) from exc
        except OSError as exc:
            raise AudioDirectoryError(
                f"Could not read directory: {dir_path}",
                context={"path": dir_path},
                original=exc,
            ) from exc
