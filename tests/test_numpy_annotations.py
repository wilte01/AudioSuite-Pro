"""Locks: shipped annotations stay readable by the floor leg's numpy stubs.

Four consecutive pushes went red on the same CI job and nobody saw it locally.
``[tool.mypy]`` pins ``python_version = "3.11"``, and the committed lock
resolves **two numpy generations**: 1.26.4 below ``3.12`` and 2.5.4 above it.
The 2.x stubs give ``ndarray`` default type arguments and type ``astype`` as
returning the array, so a development host running 2.5.4 accepts a bare
``np.ndarray`` annotation and a direct ``return x.astype(...)``. The 1.26 stubs
accept neither, so the Type Check job - which runs on the 3.11 floor - reported
22 errors in four modules that had already passed the local gate; ``4462eaa``
fixed them the next day, and the ``v3.0.0`` tag was withheld until it did.

This lock moves that discovery ahead of the push. It parses the files
``[tool.mypy]`` actually checks and refuses:

* a numpy generic used in an annotation without its type arguments -
  ``np.ndarray`` is ``npt.NDArray[np.float64]``, and a scalar type argument
  carries its own parameter (``np.floating`` -> ``np.floating[Any]``);
* a ``return`` of ``astype(...)`` from a function declared to return anything
  but ``Any`` - bind the result to a typed local and return that. This one is a
  pointer rather than a proof: 1.26 does type ``astype`` (measured 2026-12-03 -
  a typed receiver's ``return x.astype(np.uint8)`` is accepted), and what made
  the ``c11a29d`` returns ``Any`` was the bare ``np.ndarray`` the value came
  from, which the rule above already refuses. It stays because it names the
  return line - the statement a fix rewrites - where the bare annotation is
  reported one frame up.

"Annotation" means what mypy reads as a type: parameter and return
annotations, annotated assignments, ``cast()`` targets, and the same written as
a string forward reference.

``c11a29d`` produced 22 errors: 17 are sites this lock refuses, and five it
cannot see. Four are ``Any`` arriving from a numpy callable that 1.26 leaves
untyped (``np.mean`` in ``return np.sqrt(np.mean(frames**2, axis=1))``,
``np.clip`` under an ``astype``, and an ``astype`` in the middle of a longer
chain - ``integers.astype("<i4").view(np.uint8).reshape(-1, 4)``); the fifth is
``.shape``'s ``tuple[int, ...]`` against a ``tuple[int, int]`` parameter
(``check_mask(mask, spectrogram.data.shape)``). None of the five can be decided
from syntax alone - which is why a receiver shape was tried and rejected here:
matched by attribute name, the rule also refused three correct ``stft.py``
returns that the floor's mypy accepts.

A local run does cover them, but it needs the floor's numpy rather than the
development host's 2.5.4, and it needs the whole dependency graph: a 3.11 venv
holding only numpy and mypy reported 420 errors from the click and pytest it
lacked, which buries the 22. Measured 2026-12-03 against ``c11a29d`` and
``HEAD``:

    UV_PROJECT_ENVIRONMENT=$TMP/floor311 uv sync --frozen --python 3.11 \\
        --extra dev --extra analysis --extra cd-ripping --no-install-project
    $TMP/floor311/Scripts/python.exe -m mypy .    # 22 errors, then none

A cold run took 22 s. That is slow enough to stay on demand rather than in this
lock, and the floor's CI leg is still what runs it on every push, so the local
checks are this lock at gate time and the hook before a push
(``utilities/install_git_hooks.py``).

The scan mirrors ``[tool.mypy] exclude``: the ``tests/`` trees and the
documentation generators are outside the type check, so a bare annotation there
is not a gate failure and is not reported here. It reads the files git would
commit - tracked and untracked alike - and asserts it saw the tree, so a broken
walk fails instead of passing over nothing.

Changed in 3.2.0: new lock - the floor-stub mismatch that turned four pushes
red before ``4462eaa``.
"""

from __future__ import annotations

import ast
import subprocess
from collections import Counter
from pathlib import Path
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Directory names ``[tool.mypy] exclude`` keeps out of the type check.
_EXCLUDED_DIRS = frozenset({".venv", "build", "dist", "__pycache__", "tests"})

#: Repository-relative prefixes the same setting excludes.
_EXCLUDED_PREFIXES = (
    "documentation/user_guides/",
    "documentation/docs/_build/",
    "packaging/build/",
)

#: numpy generics that carry **no** default type argument in the 1.26 stubs.
#: Each of these must be subscripted wherever it names a type.
GENERIC_NAMES = frozenset(
    {
        "NDArray",
        "dtype",
        "floating",
        "generic",
        "integer",
        "ndarray",
        "number",
        "signedinteger",
        "unsignedinteger",
    }
)

#: Local names that mean numpy (or its typing module) in an annotation.
_NUMPY_ALIASES = frozenset({"np", "numpy", "npt"})

#: ``(path, symbol)`` pairs allowed to break a rule, each with its reason. An
#: entry must still match an offence, so a stale one fails the lock.
ALLOWLIST: dict[tuple[str, str], str] = {}

#: Floors the scan must clear, so a broken walk cannot pass vacuously.
MIN_FILES = 600
MIN_ANNOTATIONS = 4000
MIN_NUMPY_MODULES = 20


class Offence(NamedTuple):
    """One site the floor's stubs would reject."""

    path: str
    line: int
    rule: str
    detail: str

    @property
    def symbol(self) -> tuple[str, str]:
        """Return the ``(path, symbol)`` key the allowlist is matched on."""
        return self.path, self.detail


def _git(*args: str) -> list[str]:
    """Return the non-blank lines of a git query run inside the repository."""
    result = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line.strip()]


def python_files() -> list[str]:
    """Return every first-party ``.py`` path git would commit.

    Tracked and untracked files are both listed: a module added during the
    change under test is exactly the file this lock most needs to read.
    """
    return sorted(
        {
            *_git("ls-files", "--", "*.py"),
            *_git("ls-files", "--others", "--exclude-standard", "--", "*.py"),
        }
    )


def is_type_checked(path: str) -> bool:
    """Whether ``[tool.mypy]`` would type-check *path*."""
    if path.startswith(_EXCLUDED_PREFIXES):
        return False
    return not any(part in _EXCLUDED_DIRS for part in path.split("/")[:-1])


def checked_modules() -> dict[str, ast.Module]:
    """Parse every type-checked first-party module, keyed by relative path."""
    modules: dict[str, ast.Module] = {}
    for relative in python_files():
        if not is_type_checked(relative):
            continue
        source = (REPO_ROOT / relative).read_text(encoding="utf-8")
        modules[relative] = ast.parse(source, filename=relative)
    return modules


def dotted(node: ast.expr) -> str:
    """Return ``np.ndarray``-style text for a ``Name``/``Attribute`` chain."""
    parts: list[str] = []
    current: ast.expr = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return ""
    parts.append(current.id)
    return ".".join(reversed(parts))


def imported_generics(tree: ast.Module) -> set[str]:
    """Return the generic names bound by ``from numpy import ...`` imports."""
    imported: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.module is None:
            continue
        if node.module not in {"numpy", "numpy.typing"}:
            continue
        for alias in node.names:
            if alias.name in GENERIC_NAMES:
                imported.add(alias.asname or alias.name)
    return imported


def imports_numpy(tree: ast.Module) -> bool:
    """Whether *tree* imports numpy, by name or under an alias."""
    if imported_generics(tree):
        return True
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "numpy":
                    return True
    return False


def _resolve(expr: ast.expr) -> ast.expr:
    """Return *expr*, parsing a string forward reference into a real type."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        try:
            return ast.parse(expr.value, mode="eval").body
        except SyntaxError:
            return expr
    return expr


def annotations(tree: ast.Module) -> list[tuple[int, ast.expr]]:
    """Return ``(line, expression)`` for every type mypy reads in *tree*.

    Parameters (positional, keyword-only, ``*args``, ``**kwargs``), return
    annotations, annotated assignments and ``cast()`` targets are all included,
    and a string forward reference is parsed so its contents are checked too.
    """
    raw: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            arguments = node.args
            every = [
                *arguments.posonlyargs,
                *arguments.args,
                *arguments.kwonlyargs,
                *([arguments.vararg] if arguments.vararg else []),
                *([arguments.kwarg] if arguments.kwarg else []),
            ]
            raw.extend(arg.annotation for arg in every if arg.annotation is not None)
            if node.returns is not None:
                raw.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            raw.append(node.annotation)
        elif isinstance(node, ast.Call):
            if dotted(node.func).rpartition(".")[2] == "cast" and node.args:
                raw.append(node.args[0])
    return [(expr.lineno, _resolve(expr)) for expr in raw]


def bare_generics(tree: ast.Module, path: str) -> list[Offence]:
    """Return numpy generics used in an annotation with no type arguments."""
    imported = imported_generics(tree)
    found: list[Offence] = []
    for line, annotation in annotations(tree):
        parents: dict[int, ast.AST] = {}
        for parent in ast.walk(annotation):
            for child in ast.iter_child_nodes(parent):
                parents[id(child)] = parent
        for node in ast.walk(annotation):
            text = ""
            if isinstance(node, ast.Attribute):
                text = dotted(node)
                head, _, tail = text.rpartition(".")
                if head not in _NUMPY_ALIASES or tail not in GENERIC_NAMES:
                    continue
                if head == "npt" and tail != "NDArray":
                    continue
            elif isinstance(node, ast.Name):
                if node.id not in imported:
                    continue
                text = node.id
            else:
                continue
            parent = parents.get(id(node))
            if isinstance(parent, ast.Subscript) and parent.value is node:
                continue
            found.append(Offence(path, line, "bare-generic", text))
    return found


def _declares_non_any_return(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Whether *node* declares a return type other than ``Any`` or ``None``."""
    returns = node.returns
    if returns is None:
        return False
    if isinstance(returns, ast.Name) and returns.id == "Any":
        return False
    return not (isinstance(returns, ast.Constant) and returns.value is None)


def own_returns(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.Return]:
    """Return *node*'s own ``return`` statements, not a nested function's."""
    found: list[ast.Return] = []
    stack: list[ast.AST] = list(node.body)
    while stack:
        current = stack.pop()
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(current, ast.Return):
            found.append(current)
        stack.extend(ast.iter_child_nodes(current))
    return found


def astype_returns(tree: ast.Module, path: str) -> list[Offence]:
    """Return direct ``return x.astype(...)`` sites in typed functions.

    A pointer, not a proof: this names the statement a fix rewrites when the
    receiver is ``Any`` because of an upstream bare annotation - the shape
    ``c11a29d`` had - and the module docstring records why 1.26 typing
    ``astype`` itself is what makes a receiver-shaped rule unsound.
    """
    found: list[Offence] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not _declares_non_any_return(node):
            continue
        for statement in own_returns(node):
            value = statement.value
            if not isinstance(value, ast.Call):
                continue
            if dotted(value.func).rpartition(".")[2] != "astype":
                continue
            found.append(Offence(path, statement.lineno, "astype-return", node.name))
    return found


def scan(modules: dict[str, ast.Module]) -> list[Offence]:
    """Return every offence in *modules*, in a stable order."""
    found: list[Offence] = []
    for path, tree in modules.items():
        found.extend(bare_generics(tree, path))
        found.extend(astype_returns(tree, path))
    return sorted(found)


def allowlisted(found: list[Offence]) -> list[Offence]:
    """Drop every offence an allowlist entry excuses."""
    return [item for item in found if item.symbol not in ALLOWLIST]


def render(found: list[Offence]) -> str:
    """Render *found* as one readable line per site, with the fix."""
    lines = []
    for item in found:
        fix = (
            "name the dtype, e.g. ``npt.NDArray[np.float64]``"
            if item.rule == "bare-generic"
            else "bind it to a typed local and return that"
        )
        lines.append(f"{item.path}:{item.line}: [{item.rule}] {item.detail} - {fix}")
    return "\n  ".join(lines)


def test_the_scan_sees_the_type_checked_tree() -> None:
    """A broken walk must fail rather than pass over nothing."""
    modules = checked_modules()
    assert len(modules) >= MIN_FILES, (
        f"scanned {len(modules)} type-checked modules, expected at least "
        f"{MIN_FILES} - the walk or the mypy exclusion has drifted"
    )
    seen = sum(len(annotations(tree)) for tree in modules.values())
    assert seen >= MIN_ANNOTATIONS, (
        f"found {seen} annotations, expected at least {MIN_ANNOTATIONS} - the "
        "collector is not reaching the modules it claims to read"
    )
    with_numpy = sum(1 for tree in modules.values() if imports_numpy(tree))
    assert with_numpy >= MIN_NUMPY_MODULES, (
        f"only {with_numpy} module(s) reference numpy, expected at least "
        f"{MIN_NUMPY_MODULES} - the scan is not reading the audio packages"
    )


def test_no_bare_numpy_generic_in_an_annotation() -> None:
    """Every numpy generic in an annotation carries its type arguments."""
    found = [item for item in scan(checked_modules()) if item.rule == "bare-generic"]
    left = allowlisted(found)
    assert not left, (
        "numpy generics without type arguments: the 3.11 leg's numpy 1.26 stubs\n"
        "reject these while the development host's 2.x stubs accept them (the\n"
        "CI Type Check that 4462eaa fixed):\n  " + render(left)
    )


def test_no_direct_astype_return() -> None:
    """No typed function returns ``astype(...)`` straight through."""
    found = [item for item in scan(checked_modules()) if item.rule == "astype-return"]
    left = allowlisted(found)
    assert not left, (
        "typed functions returning astype(...) directly: numpy 1.26 types that\n"
        "call as Any, so mypy reports no-any-return on the floor leg:\n  "
        + render(left)
    )


def test_allowlist_entries_are_load_bearing() -> None:
    """Every allowance must still excuse a real offence."""
    matched = {item.symbol for item in scan(checked_modules())}
    stale = sorted(set(ALLOWLIST) - matched)
    assert not stale, (
        "allowlist entries that no longer excuse anything - a dead allowance "
        "pre-approves the next copy:\n  " + "\n  ".join(map(str, stale))
    )


def test_the_rules_reject_what_the_floor_rejects() -> None:
    """Each rule fires on the shape it was added for."""
    source = """
from typing import Any, cast

import numpy as np
import numpy.typing as npt


def bare(mono: np.ndarray) -> np.ndarray:
    return mono


def single(mono: npt.NDArray[np.floating]) -> None:
    return None


def forward(mono: npt.NDArray[np.float64]) -> "np.ndarray":
    return mono


def cast_bare(mono: npt.NDArray[np.float64]) -> None:
    cast(np.ndarray, mono)


def astype(samples: npt.NDArray[np.float64]) -> npt.NDArray[np.uint8]:
    return samples.astype(np.uint8)


def untyped(samples: Any) -> Any:
    return samples.astype(np.uint8)


def fine(samples: npt.NDArray[np.float64]) -> npt.NDArray[np.uint8]:
    levels: npt.NDArray[np.uint8] = samples.astype(np.uint8)
    return levels
"""
    found = scan({"probe.py": ast.parse(source)})
    details = Counter(item.detail for item in found if item.rule == "bare-generic")
    assert details == {"np.ndarray": 4, "np.floating": 1}, (
        f"bare-generic rule missed a shape it was written for: {dict(details)}"
    )
    astypes = [item.detail for item in found if item.rule == "astype-return"]
    assert astypes == ["astype"], (
        f"astype-return should fire once, on the typed function, not {astypes}"
    )


def test_a_clean_module_raises_nothing() -> None:
    """A module written the way the fix commit wrote it is accepted."""
    source = """
from typing import Any

import numpy as np
import numpy.typing as npt


def envelope(mono: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    envelope_array: npt.NDArray[np.float64] = np.sqrt(np.mean(mono**2))
    return envelope_array


def levels(db: npt.NDArray[np.floating[Any]]) -> npt.NDArray[np.uint8]:
    scaled: npt.NDArray[np.uint8] = db.astype(np.uint8)
    return scaled
"""
    assert scan({"clean.py": ast.parse(source)}) == []
