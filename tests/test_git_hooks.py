"""Locks: the opt-in pre-push hook installs cleanly and bites before a push.

``utilities/install_git_hooks.py`` owns the hook that runs
``tests/test_numpy_annotations.py`` before a push leaves the machine. Three
properties are worth locking, and none of them is provable by reading the
template:

* it installs the generated hook, idempotently, with LF endings - a CRLF hook is
  a shell script whose first line some hosts cannot execute;
* it never replaces or removes a hook someone else wrote, ``--force`` is the
  deliberate way to do so, and its own earlier copy is replaced on upgrade
  without one;
* the installed hook actually behaves: a push that carries no commit exits
  without touching the interpreter, a missing ``.venv`` fails loudly instead of
  reporting a check that never ran, and on this tree it runs the lock and
  passes.

The last one runs the real lock through the real hook, because a wrong module
path in the template is exactly the drift a string assertion would not catch.
It is skipped where the hook cannot be driven: no POSIX shell to execute it, or
no ``.venv`` for it to find.

Changed in 3.2.0: initial version - the installer, the refusal paths, and the
hook's skip/fail/pass behaviour.

Changed in 4.1.0: covers the addition of the post-commit hook installed
beside pre-push, including its no-sale and missing-interpreter exits.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALLER = REPO_ROOT / "utilities" / "install_git_hooks.py"

#: An all-zero local sha, which is how git reports a ref deletion.
ZERO_SHA = "0" * 40


def _load_installer() -> ModuleType:
    """Import ``utilities/install_git_hooks.py`` by path; it is not a package."""
    spec = spec_from_file_location("install_git_hooks_locked", INSTALLER)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def installer() -> ModuleType:
    """The installer module, imported once for the whole module."""
    return _load_installer()


@pytest.fixture()
def shell() -> str:
    """Return a POSIX shell, or skip where the host has none."""
    found = shutil.which("sh") or shutil.which("bash")
    if found is None:
        pytest.skip("no POSIX shell on PATH to execute the hook")
    return found


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A throwaway git repository with no ``.venv``, the hook's worst case."""
    path = tmp_path / "repo"
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


def _run(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the installer with *args* inside *cwd*."""
    return subprocess.run(
        [sys.executable, str(INSTALLER), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _hook_path(repo: Path, name: str = "pre-push") -> Path:
    """Return where the installer writes hook *name* in *repo*."""
    reported = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()
    return repo / reported / name


def _hook_file(path: Path, content: str) -> Path:
    """Write *content* to an arbitrary hook path, parents included."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return path


def _write_hook(repo: Path, content: str) -> Path:
    """Write *content* to *repo*'s hook path."""
    return _hook_file(_hook_path(repo), content)


class TestInstall:
    """The installer writes the generated hook and nothing unexpected."""

    def test_it_writes_the_hook_with_lf_endings(
        self, installer: ModuleType, repo: Path
    ) -> None:
        """Both installed files are the templates, byte for byte, with LF only."""
        result = _run(repo)
        assert result.returncode == 0, result.stderr
        for name, template in installer.HOOKS:
            target = _hook_path(repo, name)
            assert target.is_file(), f"no hook at {target}: {result.stdout}"
            raw = target.read_bytes()
            assert b"\r\n" not in raw, "the hook was written with CRLF line endings"
            assert raw.decode("utf-8") == template
            assert installer.GENERATED_MARKER in template
            if os.name == "posix":
                assert target.stat().st_mode & stat.S_IXUSR, (
                    "the hook is not executable, so git would ignore it"
                )
        assert "utilities/rebuild_sale_pdfs.py --only all" in installer.POST_COMMIT

    def test_it_is_idempotent(self, installer: ModuleType, repo: Path) -> None:
        """A second install reports the existing hook and changes nothing."""
        assert _run(repo).returncode == 0
        target = _hook_path(repo)
        before = target.read_bytes()
        second = _run(repo)
        assert second.returncode == 0, second.stderr
        assert "already installed" in second.stdout
        assert target.read_bytes() == before

    def test_its_own_stale_hook_is_upgraded_without_force(
        self, installer: ModuleType, repo: Path
    ) -> None:
        """An earlier generated hook is this script's copy, so an upgrade wins."""
        stale = f"#!/bin/sh\n{installer.GENERATED_MARKER} - older template.\nexit 0\n"
        target = _write_hook(repo, stale)
        result = _run(repo)
        assert result.returncode == 0, result.stderr
        assert "updated" in result.stdout
        assert target.read_text(encoding="utf-8") == installer.PRE_PUSH

    def test_a_foreign_hook_is_never_replaced_by_default(self, repo: Path) -> None:
        """Someone else's hook survives, and ``--force`` is the stated way out."""
        mine = "#!/bin/sh\necho mine\n"
        target = _write_hook(repo, mine)
        refused = _run(repo)
        assert refused.returncode == 1, refused.stdout
        assert "--force" in refused.stderr
        assert target.read_text(encoding="utf-8") == mine

        forced = _run(repo, "--force")
        assert forced.returncode == 0, forced.stderr
        assert target.read_text(encoding="utf-8") != mine


class TestUninstall:
    """Removal is limited to the hook this script generated."""

    def test_it_removes_the_generated_hook(self, repo: Path) -> None:
        """Install then uninstall leaves no hook behind."""
        assert _run(repo).returncode == 0
        target = _hook_path(repo)
        assert target.is_file()
        removed = _run(repo, "--uninstall")
        assert removed.returncode == 0, removed.stderr
        assert not target.exists()

    def test_a_foreign_hook_is_kept(self, repo: Path) -> None:
        """A hook the script did not write is not removed without ``--force``."""
        mine = "#!/bin/sh\necho mine\n"
        target = _write_hook(repo, mine)
        refused = _run(repo, "--uninstall")
        assert refused.returncode == 1, refused.stdout
        assert target.is_file()
        assert target.read_text(encoding="utf-8") == mine


class TestTheHookItself:
    """The installed hook's behaviour, driven through a shell and through pytest."""

    def test_a_push_carrying_no_commit_exits_early(
        self, installer: ModuleType, repo: Path, shell: str
    ) -> None:
        """A deletion-only push skips the lock even with no ``.venv`` present."""
        hook = _write_hook(repo, installer.PRE_PUSH)
        result = subprocess.run(
            [shell, str(hook)],
            cwd=repo,
            input=f"(delete) {ZERO_SHA} refs/heads/gone {ZERO_SHA}\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "no interpreter" not in result.stderr

    def test_a_missing_interpreter_fails_instead_of_passing(
        self, installer: ModuleType, repo: Path, shell: str
    ) -> None:
        """No ``.venv`` refuses the push, naming the fix, and never reports a pass."""
        hook = _write_hook(repo, installer.PRE_PUSH)
        result = subprocess.run(
            [shell, str(hook)],
            cwd=repo,
            input=f"refs/heads/main {'a' * 40} refs/heads/main {ZERO_SHA}\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode != 0, result.stdout
        assert "uv sync" in result.stderr
        assert "no interpreter" in result.stderr

    def test_post_commit_exits_without_sale_and_fails_without_interpreter(
        self, installer: ModuleType, repo: Path, shell: str, tmp_path: Path
    ) -> None:
        """A checkout without sale/ does nothing; one with sale/ needs .venv."""
        hook = _hook_file(tmp_path / "post-commit", installer.POST_COMMIT)
        quiet = subprocess.run(
            [shell, str(hook)],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert quiet.returncode == 0, quiet.stdout + quiet.stderr
        assert "no interpreter" not in quiet.stderr
        (repo / "sale").mkdir()
        loud = subprocess.run(
            [shell, str(hook)],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert loud.returncode != 0, loud.stdout
        assert "no interpreter" in loud.stderr

    def test_it_runs_the_numpy_lock_on_this_tree(
        self, installer: ModuleType, shell: str, tmp_path: Path
    ) -> None:
        """A green tree pushes: the hook runs the lock and returns its pass."""
        interpreter = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
        if not interpreter.is_file():
            pytest.skip("no .venv interpreter for the hook to run")
        # The hook resolves the repository from the working directory, not from
        # its own location, so it can live outside `.git`: writing it there
        # would destroy a hook the user had installed.
        hook = _hook_file(tmp_path / "pre-push", installer.PRE_PUSH)
        result = subprocess.run(
            [shell, str(hook)],
            cwd=REPO_ROOT,
            input=f"refs/heads/main {'a' * 40} refs/heads/main {ZERO_SHA}\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, (
            "the hook failed on a green tree:\n" + result.stdout + result.stderr
        )
        assert "passed" in result.stdout, result.stdout
