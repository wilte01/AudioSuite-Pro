"""Locks for ``audio_suite_shared.file_discovery`` (3.2.0 REC-1).

The discovery half of ``BaseFileProcessor`` gained the suite's one recursive
scan: flat mode is the same ``os.scandir`` of base names it has always been,
and recursive mode returns paths relative to the scanned root, so every
per-file worker's ``os.path.join(dir_path, name)`` keeps working unchanged.

Three things are locked, because each one silently changes a shipped batch if
it drifts:

1. **Flat mode is the 3.1.0 list.**  The pre-3.2.0 method body is frozen in
   this file (the plan's D-1 pattern) and compared entry for entry, so
   "default Off changes nothing" is measured rather than asserted.
2. **Recursive mode returns root-relative paths.**  Every returned name joins
   onto the scanned root to an existing file, the order is reproducible, and a
   nested scan never leaks an absolute path into a worker.
3. **Error attribution.**  An unreadable *root* raises the existing typed
   errors; an unreadable *nested* directory is logged and skipped and the
   sibling files still come back - with a non-empty result asserted, so an
   empty scan cannot pass vacuously.

Changed in 3.2.0: initial version (PLAN_2026-11-11_3.2.0_recursive_scanning.md
REC-1).
Changed in 3.2.0: covers ``discover_by_folder``, the folder-grouped scan the
ENRICH batch tools use for their album-level work.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from audio_suite_shared import file_discovery
from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS
from audio_suite_shared.exceptions import AudioDirectoryError, AudioPermissionError
from audio_suite_shared.file_discovery import (
    FileDiscoveryMixin,
    discover_by_folder,
    find_audio_files,
)


def _legacy_flat_scan(
    dir_path: str, extensions: tuple[str, ...] = SUPPORTED_EXTENSIONS
) -> list[str]:
    """The 3.1.0 ``discover_audio_files`` body, frozen for comparison."""
    return [
        entry.name
        for entry in os.scandir(dir_path)
        if entry.is_file() and entry.name.lower().endswith(extensions)
    ]


@pytest.fixture()
def flat_tree(tmp_path: Path) -> Path:
    """A folder with two audio files, one non-audio file and one sub-folder."""
    (tmp_path / "b.mp3").write_bytes(b"x")
    (tmp_path / "a.wav").write_bytes(b"x")
    (tmp_path / "cover.jpg").write_bytes(b"x")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.flac").write_bytes(b"x")
    return tmp_path


class TestFlatModeIsUnchanged:
    """Default discovery is byte-for-byte the 3.1.0 behaviour."""

    def test_the_list_is_the_3_1_0_list(self, flat_tree: Path) -> None:
        assert find_audio_files(str(flat_tree), recursive=False) == _legacy_flat_scan(
            str(flat_tree)
        )

    def test_the_default_path_is_the_flat_list(self, flat_tree: Path) -> None:
        """No ``recursive`` argument at all is still the 3.1.0 list."""
        assert find_audio_files(str(flat_tree)) == _legacy_flat_scan(str(flat_tree))

    def test_subdirectories_are_ignored(self, flat_tree: Path) -> None:
        assert sorted(find_audio_files(str(flat_tree), recursive=False)) == [
            "a.wav",
            "b.mp3",
        ]

    def test_a_custom_extension_filter_is_respected(self, flat_tree: Path) -> None:
        assert find_audio_files(str(flat_tree), (".wav",), recursive=False) == ["a.wav"]

    def test_the_default_is_read_from_the_constant(
        self, flat_tree: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """``recursive=None`` follows ``DEFAULT_RECURSIVE_SCAN``, not a literal."""
        monkeypatch.setattr(file_discovery, "DEFAULT_RECURSIVE_SCAN", True)
        names = [os.path.normpath(name) for name in find_audio_files(str(flat_tree))]
        assert os.path.join("sub", "c.flac") in names

        monkeypatch.setattr(file_discovery, "DEFAULT_RECURSIVE_SCAN", False)
        assert find_audio_files(str(flat_tree)) == _legacy_flat_scan(str(flat_tree))


class TestRecursiveMode:
    """Recursive mode returns root-relative names, reproducibly."""

    def test_every_path_joins_onto_the_root(self, flat_tree: Path) -> None:
        names = find_audio_files(str(flat_tree), recursive=True)
        assert names, "an empty scan must not pass"
        for name in names:
            assert not os.path.isabs(name)
            assert (flat_tree / name).is_file()

    def test_the_walk_is_reproducible(self, tmp_path: Path) -> None:
        for name in ("z.mp3", "a.mp3", "m.mp3"):
            (tmp_path / name).write_bytes(b"x")
        for directory in ("beta", "alpha"):
            (tmp_path / directory).mkdir()
            (tmp_path / directory / "t.mp3").write_bytes(b"x")

        first = find_audio_files(str(tmp_path), recursive=True)
        second = find_audio_files(str(tmp_path), recursive=True)

        assert first == second
        assert first == [
            "a.mp3",
            "m.mp3",
            "z.mp3",
            os.path.join("alpha", "t.mp3"),
            os.path.join("beta", "t.mp3"),
        ]

    def test_nested_depth_keeps_the_relative_parents(self, tmp_path: Path) -> None:
        deep = tmp_path / "A" / "B"
        deep.mkdir(parents=True)
        (deep / "x.wav").write_bytes(b"x")

        names = find_audio_files(str(tmp_path), recursive=True)

        assert [os.path.normpath(name) for name in names] == [
            os.path.join("A", "B", "x.wav")
        ]


class TestErrorAttribution:
    """The root's failure surfaces; a nested failure is logged and skipped.

    The walker re-raises the operating system's own error, exactly as the
    converter's ``_discover_recursive`` did before it was folded in; the mixin
    is the layer that translates it into the suite's typed errors (below), so
    a module-level caller keeps the exception it already caught.
    """

    def test_an_unreadable_root_raises_the_permission_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _denied(path: str) -> None:
            raise PermissionError("denied")

        monkeypatch.setattr(file_discovery.os, "scandir", _denied)
        with pytest.raises(PermissionError):
            find_audio_files(str(tmp_path), recursive=True)

    def test_an_unreadable_root_raises_the_directory_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _broken(path: str) -> None:
            raise OSError("broke")

        monkeypatch.setattr(file_discovery.os, "scandir", _broken)
        with pytest.raises(OSError):
            find_audio_files(str(tmp_path), recursive=True)

    def test_a_nested_unreadable_directory_is_logged_and_skipped(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        good = tmp_path / "good"
        good.mkdir()
        (good / "track.mp3").write_bytes(b"x")
        (tmp_path / "locked").mkdir()

        real_scandir = os.scandir

        def _scandir(path, *args, **kwargs):
            if os.path.normpath(str(path)) == os.path.normpath(
                str(tmp_path / "locked")
            ):
                raise PermissionError("denied")
            return real_scandir(path, *args, **kwargs)

        monkeypatch.setattr(file_discovery.os, "scandir", _scandir)
        with caplog.at_level(logging.WARNING):
            names = find_audio_files(str(tmp_path), recursive=True)

        assert names, "an empty scan must not pass"
        assert [os.path.normpath(name) for name in names] == [
            os.path.join("good", "track.mp3")
        ]
        assert any("locked" in record.getMessage() for record in caplog.records)


class TestMixinDelegates:
    """``FileDiscoveryMixin`` is a thin forwarder over the one implementation."""

    def test_the_flat_list_is_the_legacy_list(self, flat_tree: Path) -> None:
        assert FileDiscoveryMixin().discover_audio_files(
            str(flat_tree)
        ) == _legacy_flat_scan(str(flat_tree))

    def test_the_mixin_returns_relative_paths(self, flat_tree: Path) -> None:
        names = FileDiscoveryMixin().discover_audio_files(
            str(flat_tree), recursive=True
        )
        assert os.path.join("sub", "c.flac") in [os.path.normpath(n) for n in names]

    def test_the_mixin_translates_a_root_permission_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _denied(path: str) -> None:
            raise PermissionError("denied")

        monkeypatch.setattr(file_discovery.os, "scandir", _denied)
        with pytest.raises(AudioPermissionError):
            FileDiscoveryMixin().discover_audio_files(str(tmp_path), recursive=True)

    def test_the_mixin_translates_a_root_read_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _broken(path: str) -> None:
            raise OSError("broke")

        monkeypatch.setattr(file_discovery.os, "scandir", _broken)
        with pytest.raises(AudioDirectoryError):
            FileDiscoveryMixin().discover_audio_files(str(tmp_path), recursive=True)


class TestDiscoverByFolder:
    """The folder-grouped scan the ENRICH batch tools build their work from."""

    def test_flat_mode_returns_the_root_alone(self, flat_tree: Path) -> None:
        groups = discover_by_folder(str(flat_tree))

        assert [folder for folder, _files in groups] == [str(flat_tree)]
        assert sorted(groups[0][1]) == ["a.wav", "b.mp3"]

    def test_recursive_mode_keeps_each_folder_separate(self, flat_tree: Path) -> None:
        groups = discover_by_folder(str(flat_tree), recursive=True)
        by_name = {os.path.basename(folder): files for folder, files in groups}

        assert set(by_name) == {flat_tree.name, "sub"}
        assert by_name["sub"] == ["c.flac"]
        assert sorted(by_name[flat_tree.name]) == ["a.wav", "b.mp3"], (
            "the sub-folder's file must not leak into the root's group"
        )

    def test_a_folder_without_audio_is_left_out(self, tmp_path: Path) -> None:
        (tmp_path / "empty").mkdir()
        (tmp_path / "album").mkdir()
        (tmp_path / "album" / "track.flac").write_bytes(b"x")

        groups = discover_by_folder(str(tmp_path), recursive=True)

        assert [os.path.basename(folder) for folder, _files in groups] == ["album"]

    def test_the_default_is_read_from_the_constant(
        self, flat_tree: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(file_discovery, "DEFAULT_RECURSIVE_SCAN", True)

        groups = discover_by_folder(str(flat_tree))

        assert {os.path.basename(folder) for folder, _files in groups} == {
            flat_tree.name,
            "sub",
        }
