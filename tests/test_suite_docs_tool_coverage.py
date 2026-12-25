"""Lock: the suite's documentation names every first-party tool, and counts them right.

The README's table and ``documentation/docs/index.md`` are generated from the tool
manifest, so a new tool appears there by construction. Two artefacts are hand-written
prose over the same population, and both silently drifted: the CLI reference
documented 8 of the 30 tools' commands, and the new-user presentation named 26
of them - a reader could not learn that Tag Editor, Stem Separator or Spectral
Viewer existed at all. The same deck then stated "26 Windows
desktop tools" while the suite shipped 30, and the README's opening line still
said 27.

This lock derives the population from the manifest rather than naming tools
itself, so a tool added later fails here until the prose covers it:

* every first-party tool has its own section heading in
  ``documentation/user_guides/reference/CLI_Commands_Reference.md``;
* the reference's *All Commands* table lists every command the CLI registers,
  sub-commands included;
* every first-party tool heads a card or slide outside the format matrix and task
  chooser in the generated presentation;
* every UTIL card has its own bullet in the Master Driver guide;
* every document that quotes a tool count agrees with the manifest - the total,
  the per-category counts, the Windows-only subset and the deck's window count
  alike.

Each scan asserts it matched something, so a renamed file or a changed heading
style fails instead of passing vacuously.

Changed in 2.1.5: new file - the coverage lock behind the 30-tool documentation
repair (CLI reference and new-user deck), including the tool-count claims the
shipped prose makes.
Changed in 2.1.5: the count-claim walk reads *tracked* documents instead of
walking the directories, so the generated ``documentation/docs/_build/`` tree -
which stages a copy of the root documents beside the site, the historical
``CHANGELOG.md`` among them - is no longer mistaken for shipped prose.

Changed in 2.1.7: the count-claim walk covers ``documentation/`` as one tree.


Changed in 2.8.0: the count scan skips documents a retirement deleted in the worktree.

Changed in 3.2.0: the deck lock gains its negative half.  It could only prove
every live tool is named; it could not notice a *retired* tool still being
advertised, which is how the Mood Analysis Batch Tagger outlived its own
retirement in the format table (REC-5, REC-7).  ``RETIRED_TOOL_NAMES`` is the
record of those retirements and is checked in both directions - none of the
names may appear in the deck, and the same helper must report one when it is
planted, so the new check cannot pass vacuously.

Changed in 3.6.0: adds the tour-card and Master Driver tab locks (D23).  A name
in the format matrix or the task chooser no longer counts as deck coverage:
every first-party tool must head a card or slide outside those two reference
tables, and every UTIL card must have its own bullet in the Master Driver
guide.  Tools the driver excludes from UTIL (``UTILITY_TAB_EXCLUDED_IDS``,
today Undo Tag Edits) may only have a card on the UNDO tab slide, the Master
Driver slide must name all five tabs, the category-count lock subtracts
excluded tools from the UTIL row, and suite-overview.md must carry the UNDO
tab row.

Changed in 3.7.0: the format-matrix lock checks that the Genre Sync and Album
Art Synchronizer rows advertise WMA, the two rows WMA support reached in WP-7.

Changed in 3.8.0: the ReplayGain card lock checks Opus R128 gain tags and the
Auto/ReplayGain/R128 Tag format choice (plan WP-11).
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import chain
from pathlib import Path

import click

from audio_suite_shared.cli_app import cli
from audio_suite_shared.platform_support import windows_only_tools
from audio_suite_shared.tool_plugin import (
    UTILITY_TAB_EXCLUDED_IDS,
    ToolManifest,
    get_registry,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
REFERENCE = REPO_ROOT / "documentation/user_guides/reference/CLI_Commands_Reference.md"
DECK = (
    REPO_ROOT / "documentation/user_guides/suite_overview/"
    "AudioSuite-Pro_New_User_Presentation.pptx"
)

#: The heading level the reference gives one tool.
TOOL_HEADING = re.compile(r"^### (.+)$", re.MULTILINE)

#: One row of the reference's *All Commands* table: ``| `command` | Tool | ...``.
COMMAND_ROW = re.compile(r"^\| `([^`]+)` \|", re.MULTILINE)

#: The same row with its Tool cell: ``| `command` | Tool Name | Category |``.
COMMAND_ROW_WITH_TOOL = re.compile(r"^\| `([^`]+)` \| ([^|]+?) \|", re.MULTILINE)

#: One UTIL card bullet in the Master Driver guide: ``- **Name: **Text``.
UTILITY_BULLET = re.compile(r"^- \*\*(.+?):\s?\*\*", re.MULTILINE)


def _tracked_paths() -> set[str]:
    """Return every tracked path, POSIX-style, relative to the repository root."""
    result = subprocess.run(
        ["git", "ls-files"],  # B603/B607: fixed argv, shell=False
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def _tracked_markdown_under(directory: str) -> list[Path]:
    """Return every *tracked* Markdown document under *directory*.

    Tracked rather than walked: ``utilities/build_docs_site.py`` stages a copy
    of the repository's root documents under ``documentation/docs/_build/`` - the
    historical ``CHANGELOG.md`` among them, whose counts are frozen on purpose.
    Walking the directory re-admitted those generated copies, so the lock went red for
    anyone who had run the documented build step, naming a file they had not
    touched.

    Args:
        directory: A repo-relative directory name, e.g. ``"documentation"``.

    Returns:
        Sorted paths of the tracked ``.md`` files beneath it.
    """
    # A path deleted in the worktree but not yet committed is a retirement in
    # progress; there is no prose left to scan.
    return sorted(
        REPO_ROOT / path
        for path in _tracked_paths()
        if path.endswith(".md")
        and path.startswith(f"{directory}/")
        and (REPO_ROOT / path).is_file()
    )


def _count_documents() -> tuple[Path, ...]:
    """Return every document whose prose must quote the current tool count.

    Historical records are deliberately absent: ``CHANGELOG.md``, ``PLAN_*.md``
    and ``AUDIT_*.md`` state the count as of the release they describe, so a
    tool added later must not rewrite them. ``AGENTS.md`` is absent for a
    different reason - its "14 tools" count is the frozen GUI completion-seam
    population, not the suite's tool list.
    """
    return (
        REPO_ROOT / "README.md",
        REPO_ROOT / "CONTRIBUTING.md",
        REPO_ROOT / "SECURITY.md",
        # One tree covers both the site's pages and the shipped guides: every
        # authored document lives under ``documentation/`` (plan D20).
        *_tracked_markdown_under("documentation"),
    )


#: "30 first-party tools", "26 Windows desktop tools", "each of the 30 tools".
_TOTAL_CLAIM = re.compile(r"(\d+)\s+(?:[\w][\w-]*\s+){0,4}(?:tools|modules)\b", re.I)

#: "no need to open 26 separate windows".
_WINDOW_CLAIM = re.compile(r"(\d+)\s+separate windows", re.I)

#: "the other 29 of 30 tools".
_SUBSET_CLAIM = re.compile(r"(\d+)\s+of\s+(\d+)\s+tools", re.I)

#: A category-count table row: ``| ENRICH | `enrich` | 11 | ...``.
_CATEGORY_CLAIM = re.compile(
    r"^\|\s*(?:REFINE|ENRICH|UTIL)\s*\|\s*`([a-z]+)`\s*\|\s*(\d+)\s*\|", re.MULTILINE
)

#: A sentence promising that the *All Commands* table covers the suite:
#: "Each of the 32 tools appears here".  The corrected wording - "Only tools
#: with a CLI command appear in the table" - is deliberately not a match.
_COVERS_EVERY_TOOL = re.compile(
    r"\b(?:each|every|all)\b[^.]{0,40}\btools?\b[^.]{0,60}\bappear", re.IGNORECASE
)

#: The categories the manifest knows about.
CATEGORIES: tuple[str, ...] = ("enrich", "refinery", "utility")


def _first_party_tools() -> list[ToolManifest]:
    """Return the first-party manifests the user-facing documents must cover."""
    tools = get_registry().first_party
    assert tools, "the tool manifest is empty - the scan would pass vacuously"
    return tools


def _registered_commands() -> set[str]:
    """Return every command the CLI registers, sub-commands as ``parent sub``."""
    found: set[str] = set()
    for name, command in cli.commands.items():
        sub_commands = getattr(command, "commands", None)
        if isinstance(command, click.Group) and sub_commands:
            found.update(f"{name} {sub}" for sub in sub_commands)
        else:
            found.add(name)
    assert found, "the CLI registered no commands - the scan would pass vacuously"
    return found


def _deck_text() -> str:
    """Return every text run in the generated presentation."""
    from pptx import Presentation

    prs = Presentation(str(DECK))
    chunks: list[str] = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                chunks.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    chunks.extend(cell.text for cell in row.cells)
    text = "\n".join(chunks)
    assert len(text) > 2000, f"the deck scan read only {len(text)} characters"
    return text


def _deck_slides() -> list[tuple[str, list[str], list[str], list[str]]]:
    """Return ``(title, paragraphs, headings, cells)`` for every slide.

    ``paragraphs`` holds every non-empty paragraph of every text frame,
    ``headings`` the first paragraph of each non-empty text frame (the slide
    title and every card title), and ``cells`` every table cell.
    """
    from pptx import Presentation

    prs = Presentation(str(DECK))
    slides: list[tuple[str, list[str], list[str], list[str]]] = []
    for slide in prs.slides:
        paragraphs: list[str] = []
        headings: list[str] = []
        cells: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts = [
                    paragraph.text.strip()
                    for paragraph in shape.text_frame.paragraphs
                    if paragraph.text.strip()
                ]
                if texts:
                    headings.append(texts[0])
                paragraphs.extend(texts)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells.extend(cell.text.strip() for cell in row.cells)
        title = headings[0] if headings else ""
        slides.append((title, paragraphs, headings, cells))
    assert slides, "the deck has no slides"
    return slides


@dataclass(frozen=True)
class _CountClaim:
    """One tool-count claim found in a shipped document.

    Attributes:
        source: The file (and slide, for the deck) the claim was found in.
        line: The 1-indexed line or paragraph the claim sits on.
        text: The claim as written, e.g. ``"30 Windows desktop tools"``.
        kind: ``"total"``, ``"windows"``, ``"subset"`` or ``"category"``.
        numbers: The numbers the claim states, in the order it states them.
        category: The manifest category a ``"category"`` claim counts.
    """

    source: str
    line: int
    text: str
    kind: str
    numbers: tuple[int, ...]
    category: str = ""


def _markdown_units() -> Iterator[tuple[str, int, str]]:
    """Yield ``(source, line, text)`` for every line of every counting document."""
    for path in _count_documents():
        source = str(path.relative_to(REPO_ROOT))
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            yield source, number, line


def _deck_units() -> Iterator[tuple[str, int, str]]:
    """Yield ``(source, slide, paragraph)`` for the presentation.

    Paragraph by paragraph, never shape by shape joined together: a footer's
    slide number (``17``) directly above a title (``Model-Based Tools``) is not
    a claim about how many tools exist, and a joined string would look like one.
    """
    from pptx import Presentation

    prs = Presentation(str(DECK))
    for index, slide in enumerate(prs.slides, start=1):
        source = f"{DECK.name} (slide {index})"
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    yield source, index, paragraph.text
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    for cell in row.cells:
                        for paragraph in cell.text_frame.paragraphs:
                            yield source, index, paragraph.text


def _claims_in(source: str, line: int, text: str) -> list[_CountClaim]:
    """Return every tool-count claim written on one line or paragraph."""
    found: list[_CountClaim] = []
    for match in _TOTAL_CLAIM.finditer(text):
        if " of " in match.group(0).lower():
            # "29 of 30 tools" is a subset claim, checked against the
            # Windows-only remainder rather than against the total.
            continue
        found.append(
            _CountClaim(source, line, match.group(0), "total", (int(match.group(1)),))
        )
    for match in _WINDOW_CLAIM.finditer(text):
        found.append(
            _CountClaim(source, line, match.group(0), "windows", (int(match.group(1)),))
        )
    for match in _SUBSET_CLAIM.finditer(text):
        found.append(
            _CountClaim(
                source,
                line,
                match.group(0),
                "subset",
                (int(match.group(1)), int(match.group(2))),
            )
        )
    for match in _CATEGORY_CLAIM.finditer(text):
        found.append(
            _CountClaim(
                source,
                line,
                match.group(0),
                "category",
                (int(match.group(2)),),
                match.group(1),
            )
        )
    return found


def _count_claims() -> list[_CountClaim]:
    """Return every tool-count claim the shipped prose makes."""
    claims: list[_CountClaim] = []
    for source, number, text in chain(_markdown_units(), _deck_units()):
        claims.extend(_claims_in(source, number, text))
    return claims


class TestCliReferenceCoversEveryTool:
    """``CLI_Commands_Reference.md`` documents every tool and every command."""

    def test_every_tool_has_its_own_section(self) -> None:
        headings = set(TOOL_HEADING.findall(REFERENCE.read_text(encoding="utf-8")))

        assert headings, "the reference has no tool sections - the scan matched nothing"
        missing = sorted(
            tool.name for tool in _first_party_tools() if tool.name not in headings
        )
        assert not missing, (
            "these tools have no section in "
            f"{REFERENCE.relative_to(REPO_ROOT)}: {missing}"
        )

    def test_the_all_commands_table_lists_every_command(self) -> None:
        text = REFERENCE.read_text(encoding="utf-8")
        assert "## All Commands" in text, "the reference has no All Commands section"
        table = text.split("## All Commands", 1)[1]
        rows = set(COMMAND_ROW.findall(table))

        assert rows, "the All Commands table parsed to no rows"
        missing = sorted(_registered_commands() - rows)
        assert not missing, (
            f"these CLI commands are missing from the All Commands table: {missing}"
        )

    def test_every_tool_with_a_command_has_a_command_row(self) -> None:
        """A tool's section is not enough: its command must be in the table too."""
        text = REFERENCE.read_text(encoding="utf-8")
        rows = set(COMMAND_ROW.findall(text.split("## All Commands", 1)[1]))
        with_command = [tool for tool in _first_party_tools() if tool.cli_command]

        assert with_command, "no manifest declares a CLI command - scan is vacuous"
        missing = sorted(
            f"{tool.name} ({tool.cli_command})"
            for tool in with_command
            if tool.cli_command not in rows
        )
        assert not missing, (
            "these tools declare a CLI command that the reference does not list: "
            f"{missing}"
        )

    def test_a_claim_that_every_tool_appears_matches_the_table(self) -> None:
        """The prose cannot promise coverage the table does not have.

        "Each of the 32 tools appears here" outlived the ML Denoiser retirement
        with only its number refreshed, while the table names no row for Undo
        Tag Edits and reaches Artwork Extractor only through its two suite
        commands.  Both sides are derived - the manifest's tool names and the
        table's Tool cells - so no count is trusted.
        """
        text = REFERENCE.read_text(encoding="utf-8")
        section = text.split("## All Commands", 1)[1].split("\n## ", 1)[0]
        rows = {tool.strip() for _, tool in COMMAND_ROW_WITH_TOOL.findall(section)}

        assert rows, "the All Commands table parsed to no tool cells"
        # The lock must still recognise the wording it was written for: a
        # pattern edit that stopped matching would leave a test that only ever
        # returns early.
        assert _COVERS_EVERY_TOOL.search("Each of the 32 tools appears here"), (
            "_COVERS_EVERY_TOOL no longer matches the historical wording"
        )
        if not _COVERS_EVERY_TOOL.search(section):
            return

        missing = sorted(
            tool.name for tool in _first_party_tools() if tool.name not in rows
        )
        assert not missing, (
            "the All Commands prose claims every tool appears in the table, "
            f"but these tools have no tool-named row: {missing}"
        )


#: Tools the suite has retired, in every name the deck used for them.
#: Nothing can derive these - a retired tool has left the manifest, so the list
#: is the record.  Its length is asserted, so an entry cannot be dropped
#: silently, and each name is refused if it is still a live tool's name, so a
#: tool that comes back cannot be locked out of its own deck.
RETIRED_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "Mood Analysis Batch Tagger",  # retired 3.2.0 (REC-5)
        "Mood Batch Tagger",  # the short name the format table used
    }
)


def _retired_names_in(text: str) -> list[str]:
    """Return the retired tool names *text* still advertises.

    Args:
        text: A document's or a deck's text.

    Returns:
        The retired names found, sorted; empty when the text is clean.
    """
    return sorted(name for name in RETIRED_TOOL_NAMES if name in text)


class TestDeckCoversEveryTool:
    """The new-user presentation names every live tool, and no retired one."""

    def test_every_tool_is_named_somewhere_in_the_deck(self) -> None:
        text = _deck_text()

        missing = sorted(
            tool.name for tool in _first_party_tools() if tool.name not in text
        )
        assert not missing, f"these tools are missing from {DECK.name}: {missing}"

    def test_every_tool_heads_a_slide_or_card_outside_reference_tables(self) -> None:
        """A mention in the format matrix or chooser is a reference row, not a card.

        The old name-anywhere lock passed while CUE Sheet Generator, Artwork
        Extractor, Channel Tools, Duplicate Finder, Pitch / Time, Restoration
        (Declip), Audio Joiner, Track Splitter and Waveform Editor had no card
        in the tour, and a card-less Spectral Repair would still pass from the
        Spectral Viewer bullet alone.  The tool name must start a card or slide
        heading outside the two reference tables (D23).
        """
        slides = _deck_slides()
        reference_titles = {
            "Format Support at a Glance",
            "Choosing the Right Tool for a Task",
        }
        found_titles = {title for title, *_ in slides}
        assert reference_titles <= found_titles, (
            "the format matrix or task chooser slide is missing; the scan "
            "would not exclude the right slides"
        )
        headings = {
            heading
            for title, _paragraphs, slide_headings, _cells in slides
            if title not in reference_titles
            for heading in slide_headings
        }
        assert len(headings) > 20, "the heading scan matched too few headings"
        missing = sorted(
            tool.name
            for tool in _first_party_tools()
            if not any(heading.startswith(tool.name) for heading in headings)
        )
        assert not missing, (
            "these tools have no card or slide heading outside the format "
            f"matrix and task chooser: {missing}"
        )

    def test_genre_sync_and_album_art_sync_rows_name_wma(self) -> None:
        """The two WMA-capable artwork/genre rows name it in the built deck."""
        slides = _deck_slides()
        matrix = next(
            cells
            for title, _paragraphs, _headings, cells in slides
            if title == "Format Support at a Glance"
        )
        for tool in ("Genre Sync", "Album Art Synchronizer"):
            index = matrix.index(tool)
            assert "WMA" in matrix[index + 6], (
                f"{tool}'s format-matrix notes omit WMA: {matrix[index + 6]!r}"
            )

    def test_replaygain_card_names_opus_r128_and_tag_format(self) -> None:
        """The built ReplayGain card advertises Opus R128 gains and Tag format."""
        slides = _deck_slides()
        card = next(
            paragraphs
            for _title, paragraphs, headings, _cells in slides
            if "ReplayGain Analyzer" in headings
            and any("Perceived loudness" in paragraph for paragraph in paragraphs)
        )
        text = "\n".join(card)
        assert "Opus R128 gain tags" in text
        assert "Tag format Auto, ReplayGain or R128" in text

    def test_no_retired_tool_is_still_advertised(self) -> None:
        """A retired tool's name must be gone from the deck, not just its row.

        The positive half above only ever looks at live manifests, so the
        format table's ``Mood Batch Tagger`` row survived the tool's retirement
        and was rebuilt into the committed deck (REC-5's review, D-31).  This
        half reads the same deck text against the retirement record, and its
        counter-case plants a retired name so the scan is proven able to fail.
        """
        assert len(RETIRED_TOOL_NAMES) == 2, (
            "the retirement record changed size; add the tool deliberately with "
            "the release that retired it"
        )
        live = {tool.name for tool in _first_party_tools()}
        resurrected = sorted(RETIRED_TOOL_NAMES & live)
        assert not resurrected, (
            f"these names are live tools again, so the deck must be allowed to "
            f"name them: {resurrected}"
        )

        advertised = _retired_names_in(_deck_text())
        assert not advertised, (
            f"{DECK.name} still advertises retired tools: {advertised}; rebuild "
            "the deck after removing them from its generator"
        )

        # The check must bite: a deck text carrying one of the names is reported.
        planted = f"{_deck_text()}\n{next(iter(RETIRED_TOOL_NAMES))}"
        assert _retired_names_in(planted), (
            "planting a retired tool's name in the deck text was not reported, "
            "so this lock would pass on a deck that still advertises it"
        )


class TestMasterDriverGuideCoversUtilityCards:
    """Every UTIL card has its own bullet in the Master Driver guide (D23)."""

    def test_every_util_card_has_a_bullet(self) -> None:
        guide = (
            REPO_ROOT / "documentation/user_guides/individual_programs/master_driver/"
            "Master_Driver_User_Guide.md"
        )
        text = guide.read_text(encoding="utf-8")
        assert "## Utility Tools" in text, "the guide has no Utility Tools section"
        section = text.split("## Utility Tools", 1)[1].split("\n## ", 1)[0]
        labels = set(UTILITY_BULLET.findall(section))
        assert labels, "the Utility Tools section parsed to no card bullets"
        expected = [
            tool.name
            for tool in _first_party_tools()
            if tool.category == "utility" and tool.id not in UTILITY_TAB_EXCLUDED_IDS
        ]
        assert expected, "no UTIL card manifests found - the bullet scan is vacuous"
        missing = sorted(name for name in expected if name not in labels)
        assert not missing, (
            f"these UTIL cards have no bullet in the Master Driver guide: {missing}"
        )
        excluded = [
            tool.name
            for tool in _first_party_tools()
            if tool.id in UTILITY_TAB_EXCLUDED_IDS
        ]
        for name in excluded:
            assert name not in labels, (
                f"{name} sits on the UNDO tab and must not be a UTIL bullet"
            )


class TestDeckTabsMatchTheDriver:
    """The deck follows the Master Driver's five tabs, with UNDO on its own."""

    def test_the_master_driver_slide_lists_all_five_tabs(self) -> None:
        slides = _deck_slides()
        master = next(
            (
                slide
                for slide in slides
                if slide[0] == "Master Driver - The Control Centre"
            ),
            None,
        )
        assert master is not None, "the Master Driver slide is missing from the deck"
        paragraphs = master[1]
        tab_lines = [line for line in paragraphs if "tabs:" in line]
        assert len(tab_lines) == 1, (
            f"expected one paragraph listing the tabs, found {tab_lines}"
        )
        tab_line = tab_lines[0]
        for label in ("REFINE", "ENRICH", "UTIL", "UNDO", "SETTINGS"):
            assert label in tab_line, (
                f"the Master Driver tab list omits {label}: {tab_line!r}"
            )
        assert "Four tabs" not in tab_line, (
            "the deck still says the Master Driver has four tabs"
        )
        auto_lines = [line for line in paragraphs if "Auto-Start and Auto-End" in line]
        assert auto_lines, "the Master Driver slide lost its Auto-Start/Auto-End line"
        assert "on each tab" not in auto_lines[0].lower(), (
            "the deck claims Auto-Start and Auto-End sit on each tab; the UNDO "
            "tab has no batch controls"
        )
        assert "UNDO" in auto_lines[0], (
            "the Auto-Start/Auto-End line should name the UNDO tab as the exception"
        )

    def test_undo_card_sits_on_the_undo_tab_slide_only(self) -> None:
        """Undo Tag Edits is a utility tool, but its card is not a UTIL card."""
        excluded = [
            tool for tool in _first_party_tools() if tool.id in UTILITY_TAB_EXCLUDED_IDS
        ]
        assert excluded, (
            "UTILITY_TAB_EXCLUDED_IDS excludes no tool - the UNDO-tab lock would "
            "pass vacuously"
        )
        slides = _deck_slides()
        undo_slides = [slide for slide in slides if "UNDO Tab" in slide[0]]
        assert len(undo_slides) == 1, (
            f"expected one UNDO tab slide, found {[slide[0] for slide in undo_slides]}"
        )
        undo_text = "\n".join(undo_slides[0][1])
        for tool in excluded:
            assert tool.name in undo_text, (
                f"the UNDO tab slide does not name {tool.name}"
            )
        carded = 0
        for title, _paragraphs, headings, _cells in slides:
            for tool in excluded:
                if tool.name in headings:
                    carded += 1
                    assert "UNDO Tab" in title, (
                        f"{tool.name} has a card on slide {title!r}; it must sit "
                        "on the UNDO tab slide, not UTIL"
                    )
        assert carded, (
            "no card titled with an excluded utility was found - the card scan "
            "matched nothing"
        )


class TestToolCountClaims:
    """Every document that quotes a tool count agrees with the manifest.

    A count is the first claim to drift: the deck said 26 while the suite
    shipped 30, and the README's opening line said 27. Each claim is compared
    with the value the manifest implies for *that* kind of claim - the total,
    the Windows-only remainder, or the category's own size - so a new tool
    fails here until the prose matches the tree.
    """

    def test_generated_build_output_is_not_treated_as_shipped_prose(self) -> None:
        """A staged copy under the build tree is not a document to police.

        ``utilities/build_docs_site.py`` writes the site *and* stages copies of
        the root documents beside it, so the historical ``CHANGELOG.md`` - whose
        "26 separate windows" is correct for the release it describes - landed
        under the documentation tree and was read as a live claim. Ageing the deck
        and the changelog then looked like a regression in a file the author never
        edited. The walk follows tracked documents; this proves it by planting
        an untracked one where the build actually puts them.
        """
        probe = REPO_ROOT / "documentation" / "docs" / "_build" / "_lock_probe.md"
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text(
            "A suite of 999 Windows desktop tools and 999 tools.\n", encoding="utf-8"
        )
        try:
            scanned = {str(path.relative_to(REPO_ROOT)) for path in _count_documents()}
            assert scanned, "the document walk matched nothing - the scan is vacuous"
            assert str(probe.relative_to(REPO_ROOT)) not in scanned, (
                f"{probe.relative_to(REPO_ROOT)} is untracked build output, but the "
                "count-claim walk read it; the walk must follow tracked documents, "
                "not whatever is on disk"
            )
        finally:
            probe.unlink(missing_ok=True)

    def test_every_count_claim_matches_the_manifest(self) -> None:
        claims = _count_claims()

        assert len(claims) >= 5, (
            f"found only {len(claims)} tool-count claims - the scan is vacuous"
        )

        registry = get_registry()
        total = len(_first_party_tools())
        portable = total - len(windows_only_tools())
        expected = {
            "total": (total,),
            "windows": (total,),
            "subset": (portable, total),
        }
        problems: list[str] = []
        for claim in claims:
            if claim.kind == "category":
                # First-party only: the shipped documents describe the
                # distribution, not the user's enabled plugins. The count is
                # the tab's card count, so tools the Master Driver shows on
                # another tab (Undo Tag Edits sits on UNDO, not UTIL) are left
                # out (D23).
                want = (
                    len(
                        [
                            tool
                            for tool in registry.by_category(claim.category)
                            if not tool.plugin
                            and tool.id not in UTILITY_TAB_EXCLUDED_IDS
                        ]
                    ),
                )
            else:
                want = expected[claim.kind]
            if claim.numbers != want:
                problems.append(
                    f"{claim.source}, line {claim.line}: {claim.text!r} states "
                    f"{claim.numbers} but the manifest gives {want}"
                )

        assert not problems, (
            "stale tool counts in the shipped documentation:\n" + "\n".join(problems)
        )

    def test_the_suite_overview_shows_the_undo_tab(self) -> None:
        """The suite overview's tab table matches the Master Driver's tabs (D23)."""
        overview = REPO_ROOT / "documentation/docs/user/suite-overview.md"
        rows = {
            line.split("|")[1].strip(): line
            for line in overview.read_text(encoding="utf-8").splitlines()
            if line.startswith("| ") and line.count("|") >= 3
        }
        assert "UNDO" in rows, "suite-overview.md has no UNDO tab row"
        assert "UTIL" in rows, "suite-overview.md has no UTIL tab row"
        excluded = [
            tool for tool in _first_party_tools() if tool.id in UTILITY_TAB_EXCLUDED_IDS
        ]
        assert excluded, "no tool is excluded from UTIL - the row check is vacuous"
        for tool in excluded:
            assert tool.name in rows["UNDO"], (
                f"the suite-overview UNDO row does not name {tool.name}"
            )
        expected = len(
            [tool for tool in _first_party_tools() if tool.category == "utility"]
        ) - len(excluded)
        util_cells = [cell.strip() for cell in rows["UTIL"].split("|")]
        assert str(expected) in util_cells, (
            f"the UTIL row {rows['UTIL']!r} does not state the {expected} cards "
            "the tab shows"
        )

    def test_category_counts_are_actually_checked(self) -> None:
        """A per-category count is a claim too; the scan must see the rows.

        Not every category has to be quoted as a number - REFINE names its one
        tool instead - so this pins that the rows which do exist are read and
        name a category the manifest knows.
        """
        quoted = {
            claim.category for claim in _count_claims() if claim.kind == "category"
        }

        assert quoted, "the category count table was not scanned"
        assert quoted <= set(CATEGORIES), (
            f"the docs quote counts for unknown categories: "
            f"{sorted(quoted - set(CATEGORIES))}"
        )

    def test_the_scan_reads_the_readme_and_the_deck(self) -> None:
        """Pin the two documents whose counts drifted, so a path fix cannot hide it."""
        sources = {claim.source for claim in _count_claims()}

        assert "README.md" in sources, "the README scan matched nothing"
        assert any(DECK.name in source for source in sources), (
            "the deck scan matched nothing"
        )
