"""Locks: documentation has one authored format, and no machine-specific paths.

PLAN_docs_consolidation P4.2 and P4.3. Both lock a *class* of regression rather
than a file, which is why they are one module:

1. *Authored-format whitelist* - inside the documentation trees the only
   authored suffix is ``.md``. ``.docx``/``.pptx`` are permitted as generated
   artefacts (their sources are locked by ``test_user_guide_hygiene.py``),
   ``.py`` only because the two suite-level generators live beside the
   artefacts they write, and ``.png`` because a guide figure is captured from a
   live tool window rather than written. A new ``.rst``/``.txt``/``.adoc`` page
   fails here until someone adds it to the approved set **deliberately** - which
   is the point: the RST island this plan removed grew back one page at a time
   because no lock named the authored formats (D1).
2. *Absolute-path scan* - no first-party documentation tool may name a path on
   one developer's machine. Twenty-four retired guide generators wrote to
   ``D:\\Users\\<name>\\...``, so the committed scripts only ran on one host; a
   path like that must not come back through a renderer, a test or a page.

Changed in 2.1.7: ``tests/test_guide_claims.py`` joins ``DOCS_LOCKS``, so the job
that runs the document locks also checks the factual claims a guide makes about
the code — format counts, worker counts, flags, status tokens and artifact
names (functional backlog D18/D19).

Both scans read the working tree and assert a non-empty result set, so a
mis-scoped walk fails loudly instead of passing vacuously (AGENTS.md, "Never
lose a rule to a scripted edit").

A third lock is *about* the first two: ``TestDocsLocksRunOnTheirOwn`` holds the
``docs-locks`` CI job (D22) to every module whose subject is a committed
document, so a stale guide fails in minutes instead of 15-20 minutes into the
suite matrix - and so the job cannot quietly lose a lock.

Changed in 2.1.0: new file - the authored-format whitelist and the
machine-specific path scan (PLAN_docs_consolidation P4.2, P4.3).
Changed in 2.7.0: the docs-locks job also runs ``tests/test_guide_spelling.py``
and ``tests/test_docs_spelling.py``, the guide and Sphinx-page halves of the
British-spelling rule (D-27, D-28).
Changed in 2.1.0: adds ``TestDocsLocksRunOnTheirOwn``, the lock behind the
dedicated CI job (PLAN_docs_consolidation D22).
Changed in 2.1.5: the job also runs ``tests/test_suite_docs_tool_coverage.py``,
and the classification walk recognises its name family. Its subject is a
committed document - the CLI reference and the new-user deck - but the name it
was given misses the ``test_docs*`` / ``test_user_guide*`` / ``test_guide*`` /
``test_api_*`` families, so the walk never saw it, the file was never classified,
and its failures stayed 15-20 minutes into the suite matrix.

Changed in 2.5.0: the ``.png`` category is a live one - BPM Analyzer's three
captured tabs are the first figures in the tree - so the whitelist entry is
proved by a real artefact rather than left as an empty allowance.  Each capture
also writes a ``.json`` sidecar beside its picture, so that suffix is approved
*only* where it sits next to a PNG of the same name - a second category, not a
blanket allowance for data files under ``documentation/``.

Changed in 2.8.0: the tracked sweep skips paths a retirement deleted in the worktree.
Changed in 3.5.1: ``tests/test_guide_links.py`` and
``tests/test_guide_viewer.py`` join ``DOCS_LOCKS`` so the guide-link and
Quick Help locks run in the fast docs job.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.ci_workflow import job as ci_job

REPO_ROOT = Path(__file__).resolve().parent.parent

#: The only authored prose format (PLAN_docs_consolidation D1/D5).
AUTHORED = frozenset({".md"})

#: Generated artefacts: permitted, and each must be reproducible (hygiene lock).
ARTEFACTS = frozenset({".docx", ".pptx"})

#: Suite-level generators live beside the artefact they write.
CODE = frozenset({".py"})

#: Captured screenshots.  Nothing *writes* a PNG by hand: each one is a grab of a
#: live tool window taken by ``utilities/capture_guide_shots.py``, and the
#: hygiene lock holds it to its sidecar and to the guide that shows it.  Listed
#: separately from ``ARTEFACTS`` because a picture is embedded *by* the document
#: rather than rendered from it.
IMAGES = frozenset({".png"})

#: A figure's provenance sidecar: the capture's committed size, display dpi, tab
#: and the PNG's SHA-256, so a swapped or re-captured picture is caught rather
#: than silently trusted.  Approved only beside its own PNG - see
#: ``TestAuthoredFormatWhitelist.test_json_is_only_a_screenshot_sidecar``.
SIDECARS = frozenset({".json"})

APPROVED = AUTHORED | ARTEFACTS | CODE | IMAGES | SIDECARS

#: The documentation tree the whitelist governs. Wider on purpose: every
#: authored document in the repository lives under ``documentation/``, so a new
#: subdirectory there is governed without editing this tuple (plan D20).
DOC_TREES = ("documentation",)

#: Every tracked path with one of these suffixes is scanned for absolute paths.
SCAN_TREES = ("documentation", "utilities")
SCAN_SUFFIXES = frozenset({".py", ".md", ".rst", ".toml", ".yml", ".yaml", ".json"})

#: The document locks CI runs together, before the full suite (D22). Each
#: module's subject is a committed document: a guide artefact and its source,
#: the ``documentation/docs/`` pages, the generated index and README tables,
#: the changelog, the reference and deck's tool coverage, or the Help button's
#: path resolution.
DOCS_LOCKS: tuple[str, ...] = (
    "tests/test_user_guide_hygiene.py",
    "tests/test_docs_formats.py",
    "tests/test_docs_index.py",
    "tests/test_docs_spelling.py",
    "tests/test_guide_claims.py",
    "tests/test_guide_links.py",
    "tests/test_guide_resolution.py",
    "tests/test_guide_spelling.py",
    "tests/test_guide_viewer.py",
    "tests/test_api_reference.py",
    "tests/test_readme.py",
    "tests/test_changelog_format.py",
    "tests/test_suite_docs_tool_coverage.py",
)

#: Document-shaped modules the fast job deliberately leaves to the full suite.
DOCS_LOCKS_DEFERRED: dict[str, str] = {
    "tests/test_docs_build.py": (
        "builds the Sphinx site, whose autodoc imports the documented package; "
        "the test job publishes what its verdict certifies (P3.2)"
    ),
    "tests/test_docstring_coverage.py": (
        "its subject is docstring coverage in the source tree, not a committed document"
    ),
}

#: A Windows drive path that points into a user profile or a system folder.
_ABSOLUTE = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]{1,2}(?:Users|Documents|Desktop|Program Files)",
    re.IGNORECASE,
)


def tracked_paths() -> list[str]:
    """Return every tracked path, POSIX-style, relative to the repository root.

    Returns:
        Sorted forward-slashed paths.

    Raises:
        subprocess.CalledProcessError: If git is unavailable or this is not a
            repository.
    """
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    # A path deleted in the worktree but not yet committed is a retirement in
    # progress, not a document the shipped tree contains.
    return sorted(
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip() and (REPO_ROOT / line.strip()).is_file()
    )


@pytest.fixture(scope="module")
def tracked() -> Iterator[list[str]]:
    """The tracked-file set, read once per module.

    Yields:
        Sorted POSIX paths relative to the repository root.
    """
    yield tracked_paths()


class TestAuthoredFormatWhitelist:
    """The documentation trees contain only approved file types."""

    def test_only_approved_suffixes_are_tracked(self, tracked: list[str]) -> None:
        """Every tracked documentation file has an approved suffix."""
        files = [
            path
            for path in tracked
            if path.split("/", 1)[0] in DOC_TREES and not path.endswith("/")
        ]
        assert len(files) >= 40, (
            f"only {len(files)} documentation files found - the walk is broken, "
            "so this lock would pass vacuously"
        )

        offenders = sorted(
            path for path in files if Path(path).suffix.lower() not in APPROVED
        )
        assert not offenders, (
            "documentation ships in a format outside the approved set "
            f"({', '.join(sorted(APPROVED))}). Authored prose is Markdown; "
            "`.docx`/`.pptx` are generated artefacts and `.py` is a generator. "
            "A new format needs a deliberate entry in tests/test_docs_formats.py "
            "(PLAN_docs_consolidation P4.2):\n  " + "\n  ".join(offenders)
        )

    def test_json_is_only_a_screenshot_sidecar(self, tracked: list[str]) -> None:
        """A ``.json`` under the documentation tree records one figure.

        The suffix is approved because every capture writes a sidecar beside its
        PNG, but the allowance must not become a home for settings or data: a
        sidecar has to sit next to the picture it describes.
        """
        sidecars = [
            path
            for path in tracked
            if path.startswith(tuple(tree + "/" for tree in DOC_TREES))
            and path.lower().endswith(".json")
        ]
        assert sidecars, (
            "no screenshot sidecar is tracked - this check would pass vacuously"
        )
        orphans = sorted(
            path
            for path in sidecars
            if not (REPO_ROOT / path).with_suffix(".png").is_file()
        )
        assert not orphans, (
            "a .json file under documentation/ has no PNG of the same name "
            "beside it; only a captured figure's sidecar is approved there:\n  "
            + "\n  ".join(orphans)
        )

    def test_no_reStructuredText_page_is_tracked(self, tracked: list[str]) -> None:
        """D1 converted the RST island; a new ``.rst`` page is a regression."""
        rst = [path for path in tracked if path.lower().endswith(".rst")]
        assert not rst, (
            "RST pages are tracked again. Every documentation page is Markdown "
            "rendered by MyST (PLAN_docs_consolidation D1/P4.2):\n  "
            + "\n  ".join(sorted(rst))
        )

    def test_the_former_roots_stay_retired(self) -> None:
        """``docs/`` and ``user_guides/`` are inside ``documentation/`` now.

        A half-revert is the likely regression: a new page written to a fresh
        top-level ``docs/`` would compile, render and pass every other lock
        while splitting the tree the review sweep relies on. The two new roots
        are asserted to exist first, so this cannot pass on an empty tree.
        """
        for root in ("documentation/docs", "documentation/user_guides"):
            assert (REPO_ROOT / root).is_dir(), f"missing documentation root: {root}"
        strays = sorted(
            name for name in ("docs", "user_guides") if (REPO_ROOT / name).exists()
        )
        assert not strays, (
            "a documentation root exists at the repository root again: "
            f"{', '.join(strays)}. Every document lives under documentation/ "
            "(plan D20) - move the files rather than reintroducing a second "
            "root."
        )

    def test_docs_holds_no_generated_artefact(self, tracked: list[str]) -> None:
        """The Sphinx tree holds pages and its config, never an artefact."""
        artefacts = [
            path
            for path in tracked
            if path.startswith("documentation/docs/")
            and Path(path).suffix.lower() in ARTEFACTS
        ]
        assert not artefacts, (
            "a generated artefact lives under documentation/docs/; artefacts "
            "belong beside their source under documentation/user_guides/ "
            "(D7):\n  " + "\n  ".join(artefacts)
        )


class TestNoMachineSpecificPaths:
    """Documentation tooling never names a path on one machine."""

    def test_no_absolute_windows_path_in_documentation_tooling(
        self, tracked: list[str]
    ) -> None:
        """No first-party doc file names ``<drive>:\\Users\\...``."""
        files = [
            path
            for path in tracked
            if path.split("/", 1)[0] in SCAN_TREES
            and Path(path).suffix.lower() in SCAN_SUFFIXES
        ]
        assert len(files) >= 10, (
            f"only {len(files)} files scanned - the walk is broken, so this lock "
            "would pass vacuously"
        )

        offenders: list[str] = []
        for path in files:
            absolute = REPO_ROOT / path
            if not absolute.is_file():
                continue
            text = absolute.read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), start=1):
                if _ABSOLUTE.search(line):
                    offenders.append(f"{path}:{number}: {line.strip()[:100]}")

        assert not offenders, (
            "documentation tooling names a machine-specific absolute path. It "
            "must resolve paths from the repository root or the script's own "
            "location (PLAN_docs_consolidation P4.3):\n  " + "\n  ".join(offenders)
        )


def _document_lock_modules() -> set[str]:
    """Return every test module whose subject is a committed document.

    The families are named rather than derived from a list of subjects the
    files do not declare: a module about a document is called
    ``test_docs*``/``test_user_guide*``/``test_guide*``/``test_api_*``,
    ``test_suite_docs*`` (a suite-wide document), or it locks the README or the
    changelog by name.

    Returns:
        POSIX paths relative to the repository root, e.g. ``tests/test_docs_index.py``.
    """
    prefixes = (
        "test_docs",
        "test_user_guide",
        "test_guide",
        "test_api_",
        "test_suite_docs",
    )
    names = {
        path.name
        for path in (REPO_ROOT / "tests").glob("test_*.py")
        if path.name.startswith(prefixes)
    }
    names |= {"test_readme.py", "test_changelog_format.py"}
    return {f"tests/{name}" for name in names}


class TestDocsLocksRunOnTheirOwn:
    """The document locks are a CI job of their own, and it runs all of them.

    Lock (3), PLAN_docs_consolidation D22. The suite still owns correctness -
    these are the same test modules - but a lock that only speaks 15 minutes
    into a three-interpreter matrix is a lock people work around. Two failures
    this catches: a lock dropped from the job's command (so the job is green
    while a guide rots), and a new document lock that nobody added to the job
    (so it keeps running only in the full suite).
    """

    def test_the_job_runs_every_lock(self) -> None:
        """Each listed lock is named in the ``docs-locks`` job's steps."""
        block = ci_job("docs-locks")
        assert len(DOCS_LOCKS) >= 8, (
            f"{len(DOCS_LOCKS)} locks listed - the list shrank, so the job would "
            "silently stop covering a document"
        )
        missing = [path for path in DOCS_LOCKS if path not in block]
        assert not missing, (
            "the docs-locks job in ci.yml does not run these locks, so their "
            "failures are back to surfacing only in the full suite "
            "(PLAN_docs_consolidation D22):\n  " + "\n  ".join(missing)
        )

    def test_every_document_lock_is_classified(self) -> None:
        """The walk and the two lists agree, in both directions.

        A module the walk finds must be listed here or deferred; and a listed
        module must be one the walk can find. The second direction is not
        decorative: a lock whose module name misses every family is invisible
        to the walk, so removing a family from ``_document_lock_modules`` - or
        naming a new lock outside them - would drop it back to "unclassified in
        practice" with every assertion above still green.
        """
        discovered = _document_lock_modules()
        assert len(discovered) >= 10, (
            f"only {len(discovered)} document lock modules found - the walk is "
            "broken, so this lock would pass vacuously"
        )
        stale = sorted(set(DOCS_LOCKS_DEFERRED) - discovered)
        assert not stale, (
            "these modules are deferred from the docs-locks job but no longer "
            "exist; remove them from DOCS_LOCKS_DEFERRED:\n  " + "\n  ".join(stale)
        )
        invisible = sorted((set(DOCS_LOCKS) | set(DOCS_LOCKS_DEFERRED)) - discovered)
        assert not invisible, (
            "these locks are listed for the docs-locks job, but the "
            "classification walk cannot see them: their module names match no "
            "family, so they are unclassified in practice and a new file of the "
            "same shape would go unnoticed. Add the family to "
            "_document_lock_modules:\n  " + "\n  ".join(invisible)
        )
        unclassified = sorted(discovered - set(DOCS_LOCKS) - set(DOCS_LOCKS_DEFERRED))
        assert not unclassified, (
            "document lock modules are not classified for the docs-locks job. "
            "Add each to DOCS_LOCKS (and to the job's command in ci.yml) or to "
            "DOCS_LOCKS_DEFERRED with a reason (PLAN_docs_consolidation D22):\n  "
            + "\n  ".join(unclassified)
        )
