"""Tests for the user-guide tree's generator and backup hygiene.

Plan iteration 7, item A2: every individual-program user guide must be
reproducible from a committed generator script, and no backup or superseded
artifact may remain tracked. These locks convert that into an enforced
invariant so the tree cannot silently rot again:

1. *Source lock* - every tracked ``.docx``/``.pptx`` under
   ``documentation/user_guides/``
   is either rendered from a Markdown source beside it, or written by a
   committed generator, or one of three named files awaiting retirement. A
   hand-edited guide with no source is undetectable after the fact, which is
   how the Tempo Analyzer guide drifted out of date for years; a new binary
   fails this lock until someone gives it a source deliberately.
2. *Backup lock* - no ``*.bak``/``*.bak*`` file is tracked anywhere under
   the documentation tree. These are dead weight that can never be regenerated or
   reviewed, and they silently mask the fact that a guide is stale.
3. *Logging-guide lock* - no ``*_Logging_Guide.docx`` is tracked. The
   per-tool logging guides were superseded by the in-app log files and the
   per-tool "Log Files" section of each user guide; a central logging guide
   may be reintroduced later, but it is not a per-tool artifact.
4. *Generator lock* - no ``generate_logging_guide.py`` remains, matching (3).
5. *Changelog lock* - ``CHANGELOG.md``'s ``[Unreleased]`` section is never blank.
   The file declares Keep-a-Changelog and SemVer compliance, so an empty
   ``[Unreleased]`` is a silent lie: a release-sized iteration lands with
   nothing recorded. An explicit "nothing yet" line satisfies the lock; a bare
   heading does not.
6. *Guide-version lock* - any guide showing a version must render it from
   ``audio_suite_shared.project_version.declared_version()`` (plan D15), not a
   literal, so a release bump never leaves a stale label behind.

The tracked-file set is read through ``git ls-files`` so the locks assert on
what is actually *committed*, not on what merely exists in a working tree -
an untracked stray file cannot fail CI, and a tracked one must.

Changed in 1.0.1: adds lock (6), which pins every guide's version subtitle to
``declared_version()`` (plan D15).
Changed in 2.1.0: adds ``TestSuiteOverviewGenerators`` (lock 7), which extends
the generator principle to the suite-level artefacts outside
``individual_programs/`` - the logging guide and the new-user presentation. The
six ``.docx`` with no generator at all are dispositioned per file in
PLAN_docs_consolidation (§6); the byte-level freshness check for every artefact
lands with P4.1.
Changed in 2.1.0: lock (1) now covers **every** tracked ``.docx``/``.pptx`` in
the guide tree, not just ``individual_programs/``, so a new binary can no
longer appear outside the rendered tree (PLAN_docs_consolidation P4.1). The
three files still awaiting retirement are listed with a reason, and the list
length is asserted, so it cannot quietly grow. Designed artefacts (the
presentation) and derived ones (the logging guide, whose sample log lines are
rendered from the live formatter) stay generator-backed; a ``.pptx`` layout is
code, not prose, and a Markdown source for it would be a lossy duplicate.

Changed in 2.1.4: the source scan also covers ``user_guides/reference/*.md``,
so the CLI reference's Word copy is freshness-checked exactly like a tool guide.

Changed in 2.1.7: the guide tree is ``documentation/user_guides/``.

Changed in 2.3.1: the freshness lock no longer treats a guide's generation
month as drift. ``version: auto`` stamps the *rendering* month into the
subtitle, so from 2026-11-01 every guide rendered in October reported as stale
on a tree with no unrendered edit in it; the comparison now masks that month
and keeps the version number.

Changed in 2.5.0: adds lock (8), ``TestGuideScreenshots`` - a captured PNG must
sit in its guide's ``images/`` folder, match the SHA-256 its sidecar records, and
be shown by that guide, with two counter-cases proving a tampered or
unreferenced figure is reported. The walk is the working tree, not
``git ls-files``: a capture writes figures before anyone commits them, and a
probe frame left behind is dead weight the lock should catch. A third case reads
the BPM Setup figure itself: the start button is a run of the palette accent
almost the figure's full width, which the picture lacks when the grab stops
short of the window's bottom edge.

Changed in 2.5.0: the registry parser returns the filename->folder mapping, so
the manifest lock reads the same parse as the on-disk check.

Changed in 2.8.0: the version-label scan skips a retired guide.

Changed in 3.6.0: adds a lock that every individual-program guide shows at
least one captured figure (plan D20).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
GUIDE_ROOT = REPO_ROOT / "documentation" / "user_guides" / "individual_programs"

#: The one renderer every guide artefact comes from.
RENDERER = REPO_ROOT / "utilities" / "build_user_guides.py"


def _load_renderer() -> Any:
    """Load the shared guide renderer as a module.

    The renderer is a script under ``utilities/`` (not an importable package),
    so it is loaded by path. It is registered in ``sys.modules`` first because
    ``@dataclass`` resolves annotations through that mapping.

    Returns:
        The loaded module, typed ``Any``: a script has no static surface here.

    Raises:
        AssertionError: If the renderer is missing or cannot be loaded, which
            would make the source/artefact locks pass vacuously.
    """
    assert RENDERER.is_file(), f"shared guide renderer missing: {RENDERER}"
    spec = importlib.util.spec_from_file_location("guide_renderer", RENDERER)
    assert spec is not None and spec.loader is not None, f"cannot load {RENDERER}"
    module = importlib.util.module_from_spec(spec)
    sys.modules["guide_renderer"] = module
    spec.loader.exec_module(module)
    return module


def _markdown_sources() -> list[Path]:
    """Return every Markdown guide source under ``user_guides/``.

    Two trees are sources: one folder per tool under ``individual_programs/``
    and the suite-wide reference pages under ``reference/`` (the CLI reference),
    which the shared renderer builds into a Word document the same way. Listing
    them here rather than asking the renderer keeps the freshness lock able to
    catch a renderer that has stopped discovering a tree.

    Returns:
        Source paths, sorted.
    """
    user_guides = REPO_ROOT / "documentation" / "user_guides"
    return sorted(
        [
            *user_guides.glob("individual_programs/*/*_User_Guide.md"),
            *user_guides.glob("reference/*.md"),
        ]
    )


def tracked_paths() -> list[str]:
    """Return every tracked path in the repository, POSIX-style.

    Returns:
        Sorted, forward-slashed paths relative to the repo root.

    Raises:
        subprocess.CalledProcessError: if git is unavailable or the tree is
            not a git repository.
    """
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    )
    return sorted(result.stdout.splitlines())


@pytest.fixture(scope="module")
def tracked() -> list[str]:
    """Tracked repository paths, shared across the module."""
    return tracked_paths()


def _under(tracked: list[str], directory: Path) -> list[str]:
    """Filter tracked paths to those inside ``directory``."""
    prefix = directory.relative_to(REPO_ROOT).as_posix() + "/"
    return [path for path in tracked if path.startswith(prefix)]


class TestGeneratorHygiene:
    """Every committed user guide must be reproducible."""

    #: Artefacts written by a committed generator rather than a Markdown source.
    GENERATOR_BACKED: frozenset[str] = frozenset(
        {
            "documentation/user_guides/suite_overview/LOGGING_SYSTEM_GUIDE.docx",
            "documentation/user_guides/suite_overview/AudioSuite-Pro_New_User_Presentation.pptx",
        }
    )

    #: Artefacts that still have no source at all, per PLAN §6 (D9).
    #: Empty since the three orphans were retired into ``docs/`` (P4.1 close-out).
    PENDING_RETIREMENT: dict[str, str] = {}

    def test_guide_root_exists(self) -> None:
        """The individual-program guide tree is the subject of these locks."""
        assert GUIDE_ROOT.is_dir(), f"missing guide root: {GUIDE_ROOT}"

    def test_every_artefact_is_reproducible(self, tracked: list[str]) -> None:
        """Every tracked ``.docx``/``.pptx`` has a source or a generator.

        This is the whole-tree form of the old ``individual_programs`` lock:
        a binary that nothing can rebuild is exactly what accumulated outside
        the rendered tree before (PLAN_docs_consolidation P4.1). Three states
        are accepted, and nothing else:

        * **Markdown-backed** - a ``.md`` source beside the artefact. Its
          freshness is asserted by :meth:`test_artefacts_match_their_sources`.
        * **Generator-backed** - a committed script that names the artefact in
          its own text (see :class:`TestSuiteOverviewGenerators`). Freshness is
          not compared, because regenerating a designed deck or a guide whose
          sample lines come from the live formatter would rewrite a tracked
          binary during the test run.
        * **Pending retirement** - a binary with no source yet, each entry
          naming the plan's disposition. The list is empty today: the three
          orphan guides were retired into `docs/` and deleted. It stays
          length-asserted so re-opening that state means editing the plan and
          this test together, deliberately.

        The allowed sets are data, but the counts are asserted: adding a
        pending file, or silently dropping one, fails here.
        """
        artefacts = [
            path
            for path in tracked
            if path.startswith("documentation/user_guides/")
            and Path(path).suffix in {".docx", ".pptx"}
            # ``git ls-files`` still lists a file deleted but not yet committed;
            # a deletion cannot carry a Markdown source, so the lock judges the
            # binaries that exist (the same fix PLAN D15b made tree-wide).
            and (REPO_ROOT / path).is_file()
        ]
        assert len(artefacts) >= 30, (
            f"only {len(artefacts)} artefacts found - the scan is broken, so "
            "this lock would pass vacuously"
        )

        assert len(self.PENDING_RETIREMENT) == 0, (
            "a binary was parked for retirement again; retire it into docs/ "
            "and delete it, or record why in the plan's §6 deliberately"
        )
        assert len(self.GENERATOR_BACKED) == 2, (
            "the generator-backed list changed size; a new designed artefact "
            "needs its own generator and a deliberate entry here"
        )

        offenders: list[str] = []
        for artefact in artefacts:
            if artefact in self.PENDING_RETIREMENT:
                if not (REPO_ROOT / artefact).is_file():
                    offenders.append(
                        f"{artefact}: listed for retirement but no longer on disk; "
                        "drop the entry with the file"
                    )
                continue
            if artefact in self.GENERATOR_BACKED:
                continue  # TestSuiteOverviewGenerators owns the generator checks
            source = Path(artefact).with_suffix(".md").as_posix()
            if not (REPO_ROOT / source).is_file():
                offenders.append(
                    f"{artefact}: no Markdown source, no generator and no "
                    "retirement entry - add the source (then run "
                    "`python utilities/build_user_guides.py`) or classify it"
                )

        unknown = sorted(
            (set(self.PENDING_RETIREMENT) | self.GENERATOR_BACKED) - set(artefacts)
        )
        offenders.extend(
            f"{path}: classified but not a tracked artefact" for path in unknown
        )

        assert not offenders, (
            "unreproducible documentation binaries:\n  " + "\n  ".join(offenders)
        )

    def test_sources_parse_through_the_renderer(self) -> None:
        """Every source parses with a title, so the renderer can rebuild it."""
        sources = _markdown_sources()
        assert sources, "no guide sources found - locks would pass vacuously"
        renderer = _load_renderer()
        for source in sources:
            guide = renderer.parse_guide(source.read_text(encoding="utf-8"), source)
            assert guide.title, f"{source}: parsed with an empty title"

    def test_artefacts_match_their_sources(self) -> None:
        """Each committed artefact is what the renderer produces from its source.

        The walk is tree-wide, not ``individual_programs/``-wide: the whole-tree
        lock accepts a Markdown source anywhere under ``user_guides/``, so the
        freshness check has to follow the same subject or a suite-level source
        would be accepted without ever being compared to its artefact.
        """
        sources = _markdown_sources()
        assert sources, "no guide sources found - locks would pass vacuously"
        renderer = _load_renderer()
        problems: list[str] = []
        for source in sources:
            problems.extend(renderer.check_guide(source))
        assert not problems, (
            "committed user-guide artefacts are stale; run "
            "`python utilities/build_user_guides.py`:\n  " + "\n  ".join(problems)
        )

    def test_a_month_boundary_is_not_guide_drift(self, tmp_path: Path) -> None:
        """A current artefact stays current when the calendar moves on.

        The subtitle carries the *generation* month, so a verbatim comparison
        reported seven guides stale on 2026-11-01 without a single edited
        source. Rendering a committed guide under a future month must still
        find it current, and a real source edit must still be reported - the
        mask removes the clock, not the check.
        """
        from datetime import date
        from unittest import mock

        renderer = _load_renderer()
        source = GUIDE_ROOT / "lyrics_manager" / "Lyrics_Manager_User_Guide.md"
        assert source.is_file(), f"no guide to check at {source}"

        with mock.patch("datetime.date") as fake_date:
            fake_date.today.return_value = date(2027, 1, 1)
            assert renderer.check_guide(source) == []

        # Counter-case: an edited source is still drift with the month masked.
        copied = tmp_path / source.name
        shutil.copy2(source, copied)
        shutil.copy2(source.with_suffix(".docx"), copied.with_suffix(".docx"))
        # The guide's figures travel with it: a source that references
        # ``images/x.png`` cannot be rendered from the Markdown alone, and this
        # copy is rendered for real.
        images = source.parent / "images"
        if images.is_dir():
            shutil.copytree(images, copied.parent / "images")
        copied.write_text(
            copied.read_text(encoding="utf-8") + "\n## Amended section\n",
            encoding="utf-8",
        )
        with mock.patch.object(renderer, "REPO_ROOT", tmp_path):
            problems = renderer.check_guide(copied)
        assert any("word/document.xml differs" in problem for problem in problems), (
            f"an edited source must still report drift; got {problems}"
        )

    def test_the_month_mask_keeps_the_version_number(self) -> None:
        """Only the month is masked, so a stale version label still fails."""
        renderer = _load_renderer()
        november = renderer.stable_document_xml(
            b"<w:t>Version 2.3.0 \xe2\x80\x94 November 2026</w:t>"
        )
        january = renderer.stable_document_xml(
            b"<w:t>Version 2.3.0 \xe2\x80\x94 January 2027</w:t>"
        )
        bumped = renderer.stable_document_xml(
            b"<w:t>Version 2.4.0 \xe2\x80\x94 November 2026</w:t>"
        )
        assert november == january, "the generation month must not be compared"
        assert november != bumped, "the version number must still be compared"


class TestNoBackupArtifacts:
    """Backup copies of guides are never a deliverable."""

    def test_no_backup_files_tracked(self, tracked: list[str]) -> None:
        """No ``.bak`` file is tracked under the user-guide tree."""
        offenders = [
            path
            for path in _under(tracked, REPO_ROOT / "documentation" / "user_guides")
            if ".bak" in Path(path).name
        ]
        assert not offenders, (
            "tracked backup files under documentation/user_guides/ - regenerate "
            "the guide from its generator instead of keeping a .bak copy:\n  "
            + "\n  ".join(offenders)
        )


class TestNoPerToolLoggingGuides:
    """Per-tool logging guides were superseded by each user guide."""

    def test_no_logging_guide_tracked(self, tracked: list[str]) -> None:
        """No ``*_Logging_Guide.docx`` is tracked."""
        offenders = [p for p in tracked if p.endswith("_Logging_Guide.docx")]
        assert not offenders, (
            "per-tool logging guides are tracked again - the log behaviour is "
            "documented in each user guide's 'Log Files' section:\n  "
            + "\n  ".join(offenders)
        )

    def test_no_logging_guide_generator_tracked(self, tracked: list[str]) -> None:
        """No ``generate_logging_guide.py`` remains."""
        offenders = [p for p in tracked if p.endswith("generate_logging_guide.py")]
        assert not offenders, (
            "per-tool logging-guide generators are tracked again:\n  "
            + "\n  ".join(offenders)
        )


def _guide_registry() -> dict[str, str]:
    """Return ``{guide filename: program folder}`` from ``platform_utils``.

    The dict is function-local inside ``open_help``, so it is read with
    ``ast`` rather than imported: there is no module-level name to import.
    Both the on-disk check below and the manifest lock in
    ``tests/test_guide_resolution.py`` read this one parse.

    Returns:
        Every registered guide filename mapped to the folder holding it.
    """
    import ast

    source_path = REPO_ROOT / "audio_suite_shared" / "platform_utils.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if "guide_to_program" not in targets:
            continue
        if not isinstance(node.value, ast.Dict):
            break
        pairs = {
            str(key.value): str(value.value)
            for key, value in zip(node.value.keys, node.value.values)
            if isinstance(key, ast.Constant)
            and isinstance(key.value, str)
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        }
        assert pairs, "guide_to_program parsed as an empty dict"
        return pairs

    raise AssertionError("guide_to_program dict not found in platform_utils.py")


def _registered_guide_filenames() -> list[str]:
    """Extract the ``guide_to_program`` keys from ``platform_utils``.

    Returns:
        Every guide filename registered for the Help button.
    """
    return list(_guide_registry())


class TestGuideRegistration:
    """Registered help guides must still exist on disk.

    ``open_help`` is never invoked here: a registered name shells out to the
    OS opener, and an unregistered one raises a modal ``messagebox``. Either
    would hang a headless run, so this lock stays purely static.
    """

    def test_registered_guides_exist(self) -> None:
        """Every ``guide_to_program`` entry resolves to a file on disk."""
        registered = _registered_guide_filenames()
        assert registered, "no guide filenames parsed from guide_to_program"

        directories = [d for d in sorted(GUIDE_ROOT.iterdir()) if d.is_dir()]
        assert directories, "no guide directories found"

        missing = [
            name
            for name in registered
            if not any((directory / name).is_file() for directory in directories)
        ]
        assert not missing, (
            "guide_to_program references guides that do not exist:\n  "
            + "\n  ".join(missing)
        )

    def test_no_logging_guide_is_registered(self) -> None:
        """A removed logging guide must not linger in the Help registry."""
        offenders = [n for n in _registered_guide_filenames() if "Logging" in n]
        assert not offenders, (
            "platform_utils.guide_to_program still registers removed logging "
            "guides:\n  " + "\n  ".join(offenders)
        )


# ---------------------------------------------------------------------------
# CHANGELOG hygiene
# ---------------------------------------------------------------------------

CHANGELOG = REPO_ROOT / "CHANGELOG.md"

#: Heading that opens the not-yet-versioned section.
UNRELEASED_MARKER = "## [Unreleased]"

#: A maintainer may legitimately declare an empty section - but only in words.
#: Any of these phrases counts as that declaration.
_EXPLICIT_EMPTY_PHRASES: tuple[str, ...] = (
    "nothing yet",
    "nothing to record",
    "no changes yet",
    "_nothing recorded_",
)


def _changelog_text() -> str:
    """Return the changelog's full text.

    Returns:
        The decoded contents of ``CHANGELOG.md``.
    """
    return CHANGELOG.read_text(encoding="utf-8")


def _unreleased_section() -> str:
    """Extract the body of the ``[Unreleased]`` section.

    The extraction is bounded by the next version heading, so a malformed
    changelog cannot make this return the whole file.

    Returns:
        The section's text with surrounding blank lines removed.

    Raises:
        AssertionError: if the ``[Unreleased]`` heading is absent, or if no
            later version heading bounds it (which would mean the parse
            matched nothing rather than finding an empty section).
    """
    text = _changelog_text()
    assert UNRELEASED_MARKER in text, (
        f"{CHANGELOG.name} has no {UNRELEASED_MARKER!r} heading"
    )
    remainder = text.split(UNRELEASED_MARKER, 1)[1]
    section: list[str] = []
    for line in remainder.splitlines():
        if line.startswith("## "):
            break
        section.append(line)
    else:
        raise AssertionError(
            f"{CHANGELOG.name}: {UNRELEASED_MARKER!r} is not followed by a version "
            "heading - the section boundary could not be found, so this check "
            "would pass vacuously"
        )
    return "\n".join(section).strip()


class TestChangelogHygiene:
    """``CHANGELOG.md`` must not carry a blank ``[Unreleased]`` section."""

    def test_unreleased_section_is_populated_or_explicitly_empty(self) -> None:
        """Record the release-sized changes, or say in words that there are none.

        Non-vacuity comes from ``_unreleased_section``, which fails when the
        heading or its boundary is missing - so this test can never pass by
        matching nothing.
        """
        section = _unreleased_section()
        if any(phrase in section.lower() for phrase in _EXPLICIT_EMPTY_PHRASES):
            return
        assert section, (
            f"{CHANGELOG.name}: the {UNRELEASED_MARKER!r} section is empty. "
            "Record the user-visible changes under Keep-a-Changelog headings "
            "('### Added' / '### Changed' / '### Fixed'), or state explicitly "
            "that there is nothing to record (e.g. 'Nothing yet.')."
        )

    def test_version_headings_are_well_formed(self) -> None:
        """Every section heading names a version and, if released, a date."""
        headings = [
            line
            for line in _changelog_text().splitlines()
            if line.startswith("## ") and not line.startswith("### ")
        ]
        assert len(headings) >= 2, (
            f"{CHANGELOG.name}: expected an [Unreleased] heading plus at least "
            f"one released version, found {headings}"
        )
        released = [h for h in headings if h != UNRELEASED_MARKER]
        assert released, f"{CHANGELOG.name}: no released version section found"
        for heading in released:
            assert heading.startswith("## ["), (
                f"{CHANGELOG.name}: version heading is not bracketed: {heading!r}"
            )
            assert " - " in heading, (
                f"{CHANGELOG.name}: released version heading has no date: {heading!r}"
            )

    def test_keep_a_changelog_and_semver_are_declared(self) -> None:
        """The compliance the lock relies on is stated in the file itself."""
        text = _changelog_text()
        assert "keepachangelog.com" in text.lower(), (
            f"{CHANGELOG.name} must cite Keep a Changelog for the format the "
            "hygiene lock enforces"
        )
        assert "semver.org" in text.lower(), (
            f"{CHANGELOG.name} must cite SemVer for the versioning the lock enforces"
        )


#: Every guide version subtitle opens with this literal (D15 shape).
_VERSION_PREFIX = "Version "


class TestGuideVersionLabels:
    """Any guide that displays a version must source it dynamically (plan D15)."""

    def test_version_labels_track_the_declared_version(
        self, tracked: list[str]
    ) -> None:
        """A version subtitle reads ``Version <declared_version()> — <Month Year>``.

        The subtitle is discovered by scanning each tracked guide's paragraphs,
        so a guide that hardcodes a version fails here instead of silently
        drifting. The generation month varies, so only the version is locked.
        """
        from docx import Document

        from audio_suite_shared.project_version import declared_version

        expected = f"Version {declared_version()} \u2014 "
        # A guide deleted in the worktree but not yet committed has no package
        # to open; the retirement is the point.
        guides = [
            path
            for path in _under(tracked, GUIDE_ROOT)
            if path.endswith("_User_Guide.docx") and (REPO_ROOT / path).is_file()
        ]
        assert guides, "no committed user guides found - the lock would pass vacuously"

        labelled = 0
        offenders: list[str] = []
        for guide in guides:
            document = Document(str(REPO_ROOT / guide))
            for paragraph in document.paragraphs:
                text = paragraph.text.strip()
                if not text.startswith(_VERSION_PREFIX):
                    continue
                labelled += 1
                if not text.startswith(expected):
                    offenders.append(f"{guide}: {text!r}")
                break

        assert labelled, (
            "no guide carries a version subtitle - the lock would pass vacuously"
        )
        assert not offenders, (
            "guide version subtitles must be sourced dynamically "
            f"({expected!r}); found hardcoded/stale labels:\n  "
            + "\n  ".join(offenders)
        )


class TestSuiteOverviewGenerators:
    """Suite-level artefacts stay reproducible from a committed generator.

    Lock (7), PLAN_docs_consolidation P1.8. Locks (1)-(4) only cover
    ``individual_programs/``, which is how six hand-made ``.docx`` accumulated
    outside it. This lock covers the suite-level artefacts that *do* have a
    generator, so one cannot lose its script in a refactor. The remaining
    orphans are dispositioned per file in the plan (§6) rather than exempted
    here.

    The generators are read as text, never imported: their module bodies write
    the artefact on import, so importing one would rewrite a committed file
    during a test run. Byte-level freshness (regenerate, then compare zip
    entries) is P4.1, not this lock.
    """

    #: (generator path, artefact filename) pairs this lock holds to.
    BACKED_ARTEFACTS: tuple[tuple[str, str], ...] = (
        (
            "documentation/user_guides/suite_overview/generate_logging_system_guide.py",
            "LOGGING_SYSTEM_GUIDE.docx",
        ),
        (
            "documentation/user_guides/suite_overview/generate_presentation.py",
            "AudioSuite-Pro_New_User_Presentation.pptx",
        ),
    )

    def test_each_suite_artefact_has_its_generator(self, tracked: list[str]) -> None:
        """Every listed artefact ships with the script that writes it."""
        assert len(self.BACKED_ARTEFACTS) >= 2, (
            "the checked set is empty - this lock would pass vacuously"
        )
        offenders: list[str] = []
        for generator, artefact in self.BACKED_ARTEFACTS:
            generator_path = REPO_ROOT / generator
            if generator not in tracked:
                offenders.append(f"{generator}: generator is not tracked")
                continue
            if not generator_path.is_file():
                offenders.append(f"{generator}: generator is missing on disk")
                continue
            source = generator_path.read_text(encoding="utf-8")
            if artefact not in source:
                offenders.append(
                    f"{generator}: never names {artefact!r} - it cannot be the "
                    "generator for that artefact"
                )
            if not (GUIDE_ROOT.parent / "suite_overview" / artefact).is_file():
                offenders.append(f"{artefact}: artefact is missing on disk")
        assert not offenders, (
            "suite-level generator hygiene problems:\n  " + "\n  ".join(offenders)
        )


#: Folder inside a tool's guide folder that holds its captured screenshots.
SCREENSHOT_DIRNAME = "images"


def _screenshot_problems(shots: list[str], root: Path) -> list[str]:
    """Return one line per screenshot or reference that does not hold up.

    Three directions are checked, because each has its own failure mode: a
    committed PNG that no guide shows is dead weight nothing refreshes, a
    reference to a PNG that is not there renders as a broken figure, and a PNG
    whose bytes no longer match its sidecar is a picture edited or re-saved by
    hand months after the window it shows changed.

    Args:
        shots: PNG paths relative to *root*, POSIX style.
        root: The tree they are read from - the repository, or a copy of it.

    Returns:
        Human-readable problems; empty when every screenshot holds up.
    """
    renderer = _load_renderer()
    problems: list[str] = []
    for shot in shots:
        png = root / shot
        guide_folder = png.parent.parent
        if png.parent.name != SCREENSHOT_DIRNAME:
            problems.append(
                f"{shot}: a screenshot lives in <guide folder>/{SCREENSHOT_DIRNAME}/"
            )
            continue
        sidecar = png.with_suffix(".json")
        if not sidecar.is_file():
            problems.append(
                f"{shot}: no {sidecar.name} beside it; capture it with "
                "`python utilities/capture_guide_shots.py`"
            )
            continue
        try:
            recorded: dict[str, Any] = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{shot}: {sidecar.name} is unreadable ({exc})")
            continue
        digest = hashlib.sha256(png.read_bytes()).hexdigest()
        if recorded.get("png_sha256") != digest:
            problems.append(
                f"{shot}: {sidecar.name} records a different hash, so the PNG is "
                "no longer the frame the capture produced"
            )
        if recorded.get("tool") != guide_folder.name:
            problems.append(
                f"{shot}: {sidecar.name} says tool {recorded.get('tool')!r}, "
                f"but it sits under {guide_folder.name!r}"
            )
        guides = sorted(guide_folder.glob("*_User_Guide.md"))
        if len(guides) != 1:
            problems.append(
                f"{shot}: {guide_folder.name} holds {len(guides)} guide sources; "
                "a screenshot needs exactly one guide to be shown in"
            )
            continue
        reference = f"{SCREENSHOT_DIRNAME}/{png.name}"
        references = renderer.image_references(guides[0].read_text(encoding="utf-8"))
        if reference not in references:
            problems.append(
                f"{shot}: {guides[0].name} never shows it (no ![...]({reference}))"
            )
    return problems


class TestGuideScreenshots:
    """Guide figures are captured, referenced, and untouched since capture.

    A figure is a committed PNG embedded by the renderer, so no compiler and no
    freshness check reads its content: without this lock it can be a file no
    guide shows, a reference to a file that is gone, or a picture edited by hand
    after the window changed.  The checks mirror the artefact lock one level
    down - the binary has a source (the capture run) and the document that shows
    it must agree with what is on disk.
    """

    def test_the_bpm_setup_figure_shows_its_start_button(self) -> None:
        """The Setup tab's start button is in the committed figure, not cropped.

        The button is packed against the bottom of the tab, so a grab that stops
        short of the window's bottom edge loses it entirely.  A DPI-unaware
        capture on a 125% display copied the window's top 80%, reported the
        button mapped at the right place, and shipped a figure with an empty
        band where the button is.  The lock therefore reads the committed PNG
        rather than Tk's geometry: the button is a full-width coloured block in
        a band that is otherwise window background, so the lower third is
        measured for colour rather than for one palette's accent (the palette
        is module state another test can have changed).
        """
        png = GUIDE_ROOT / "bpm_analyzer" / SCREENSHOT_DIRNAME / "setup.png"
        assert png.is_file(), f"no BPM setup figure at {png}"
        image = Image.open(png).convert("RGB")
        width, height = image.size
        pixels = list(image.get_flattened_data())
        top = round(height * 0.7)
        chromatic = sum(
            1
            for row in range(top, height)
            for pixel in pixels[row * width : (row + 1) * width]
            if max(pixel) - min(pixel) > 40
        )
        share = chromatic / ((height - top) * width)
        assert share > 0.10, (
            f"only {share:.1%} of the BPM setup figure's lower third is coloured, "
            "so the picture stops above the full-width start button"
        )

    def test_every_program_guide_shows_a_figure(self) -> None:
        """A guide without a figure would drop the D20 screen-shot rule."""
        guides = sorted(GUIDE_ROOT.glob("*/*_User_Guide.md"))
        assert len(guides) >= 30, f"only {len(guides)} guides found - walk is broken"
        missing = [
            guide.relative_to(REPO_ROOT).as_posix()
            for guide in guides
            if not any(
                line.startswith("![") and f"({SCREENSHOT_DIRNAME}/" in line
                for line in guide.read_text(encoding="utf-8").splitlines()
            )
        ]

        assert not missing, "program guides with no figure:\n  " + "\n  ".join(missing)

    def test_every_screenshot_is_referenced_and_matches_its_sidecar(self) -> None:
        """Each PNG in the guide tree is shown by its guide and holds up.

        The walk is the working tree, not ``git ls-files``. A capture run writes
        its PNGs beside the guide before anyone commits them, so a tracked-only
        scan sees nothing on the branch that produced them - and a probe frame
        left behind (``_probe_bottom.png`` was, during this pilot) is exactly the
        dead weight this lock exists to catch. In CI every committed file is on
        disk, so the committed set is covered by the same walk.
        """
        shots = [
            path.relative_to(REPO_ROOT).as_posix()
            for path in sorted(GUIDE_ROOT.glob(f"*/{SCREENSHOT_DIRNAME}/*.png"))
        ]
        assert len(shots) >= 3, (
            f"only {len(shots)} screenshots tracked - the walk is broken, so "
            "this lock would pass vacuously"
        )
        problems = _screenshot_problems(shots, REPO_ROOT)
        assert not problems, "guide screenshot problems:\n  " + "\n  ".join(problems)

    def test_a_tampered_screenshot_is_reported(self, tmp_path: Path) -> None:
        """The hash check fails on an edited PNG, not only passes on a good one."""
        source = GUIDE_ROOT / "bpm_analyzer"
        assert source.is_dir(), f"no guide folder to copy at {source}"
        copied = tmp_path / "bpm_analyzer"
        shutil.copytree(source, copied)
        png = copied / SCREENSHOT_DIRNAME / "setup.png"
        assert png.is_file(), f"no screenshot to tamper with at {png}"
        original = png.read_bytes()
        png.write_bytes(original[:-1] + bytes([original[-1] ^ 0xFF]))

        problems = _screenshot_problems(
            [f"bpm_analyzer/{SCREENSHOT_DIRNAME}/setup.png"], tmp_path
        )

        assert any("different hash" in problem for problem in problems), problems

    def test_an_unreferenced_screenshot_is_reported(self, tmp_path: Path) -> None:
        """A captured file that no guide shows is dead weight, and must fail."""
        source = GUIDE_ROOT / "bpm_analyzer"
        copied = tmp_path / "bpm_analyzer"
        shutil.copytree(source, copied)
        guide = next(copied.glob("*_User_Guide.md"))
        text = guide.read_text(encoding="utf-8")
        assert f"{SCREENSHOT_DIRNAME}/setup.png" in text, (
            "the guide no longer shows the setup figure, so this proof cannot fail"
        )
        guide.write_text(
            "\n".join(
                line
                for line in text.splitlines()
                if f"{SCREENSHOT_DIRNAME}/setup.png" not in line
            )
            + "\n",
            encoding="utf-8",
        )

        problems = _screenshot_problems(
            [f"bpm_analyzer/{SCREENSHOT_DIRNAME}/setup.png"], tmp_path
        )

        assert any("never shows it" in problem for problem in problems), problems
