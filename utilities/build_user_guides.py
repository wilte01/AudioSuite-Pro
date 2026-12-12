#!/usr/bin/env python3
"""
build_user_guides.py

Renders every user guide and every reference page from its Markdown source.

Source of truth:  ``documentation/user_guides/individual_programs/<tool>/
                  <Guide>_User_Guide.md``
                  ``documentation/user_guides/reference/<Page>.md``
Artefact:         the ``.docx`` beside each source

Both trees go through this one renderer, so the suite-wide reference pages are
regenerated and drift-checked exactly like a tool's user guide (the CLI
reference rides the same path so its Word copy cannot silently rot).

Why this exists
---------------
Each guide used to be produced by its own copy of a python-docx script, so the
prose lived in Python: editing one sentence was a code edit policed by ruff,
mypy and bandit, 24 of the 33 generators wrote to a hard-coded absolute path
belonging to one developer's profile, and the 31 scripts shared no renderer at
all (PLAN_docs_consolidation F4). This module is the single renderer; the guides
are Markdown, which is also what the documentation index and the docs site read.

The dialect is deliberately small - only what the guides actually use:

* YAML-ish front matter with ``title``, and either ``subtitle`` or
  ``version: auto`` (renders ``Version <declared> - <Month YYYY>`` from
  ``audio_suite_shared.project_version.declared_version()``, so a release bump
  never leaves a stale label behind);
* ``##`` / ``###`` / ``####`` headings (rendered as heading levels 1 / 2 / 3,
  with the title as level 0);
* paragraphs, with ``**bold**`` spans;
* ``- `` bullets and ``1. `` numbered steps;
* ``| a | b |`` tables, the first row a bold header;
* ``> `` callouts (a shaded single-cell box);
* ``` ```text ``` fenced code boxes (Consolas, shaded);
* ``![caption](images/shot.png)`` on a line of its own - a screenshot captured
  by ``utilities/capture_guide_shots.py``, rendered at 6 in wide with the
  caption centred beneath it.  The reference is relative to the guide source,
  so a figure cannot point at a file on one machine.

Usage:
    python utilities/build_user_guides.py             # rebuild every guide
    python utilities/build_user_guides.py --check      # verify artefacts are current
    python utilities/build_user_guides.py bpm_analyzer # one tool
    python utilities/build_user_guides.py reference    # the CLI reference

``--check`` renders into a temporary directory and compares **zip-entry data**
with the committed artefact. It never compares file hashes: python-docx rebuilds
the zip container on every save, so the local-header timestamps always differ
(AGENTS.md, "User-Guide Regeneration Diffs"). A difference outside
``word/document.xml`` is reported as drift to investigate, not as a content
failure - that is what the release cut's zip-entry triage already does.

Conventions (AGENTS.md "Utility Script Markers"): ASCII-only [START] / [OK] /
[INFO] / [ERROR] / [DONE] markers on stdout/stderr.

Changed in 2.1.0: new file - the one Markdown-to-docx renderer for every per-tool
user guide (PLAN_docs_consolidation P2.1).
Changed in 2.1.4: renders ``user_guides/reference/*.md`` too, so the CLI
commands reference has a committed ``.docx`` that the same script builds and
``--check`` drift-checks instead of a hand-maintained binary.
Changed in 2.1.7: every document now lives under ``documentation/`` (``docs/``
for the site, ``user_guides/`` for the shipped Word guides), so both roots are
derived from one ``DOCUMENTATION_ROOT``.
Changed in 2.3.1: the freshness check masks the generation month in a
``version: auto`` subtitle. The month is ambient - it comes from the clock, not
from the Markdown source - so comparing it verbatim reported every guide as
stale from the first day of the next month (seven on 2026-11-01), and
``--check`` failed on a tree with no unrendered edit in it.
Changed in 2.4.4: guides may carry figures.  ``![caption](images/x.png)`` embeds
``images/x.png`` from the guide's own folder and renders the caption beneath it,
so a guide can show the window it describes.  ``--check`` now compares the
embedded ``word/media/`` entries too: an image entry is outside
``word/document.xml``, so a screenshot edited or re-captured without re-rendering
the guide used to be reported only as unexplained container drift.
Changed in 2.5.0: BPM Analyzer's guide is the first to carry figures, which
exercises that image block end to end - three PNGs and 177 KB of
``word/media`` entries - and keeps ``--check`` byte-exact on them.
Changed in 3.3.1: every guide but the glossary itself now closes with a
``## Words in this guide`` section.  ``guide_words`` picks up to
``MAX_GUIDE_WORDS`` glossary entries the guide's own Markdown prints, keeping
out ``EVERYDAY_WORDS`` and preferring a word the guide uses more often, so a
reader meets the meaning where they meet the word (PLAN_2026-12-11, follow-up
5).  A word counts only when the guide prints it ``MIN_GUIDE_WORD_PRINTS``
times or more and outside a code span or file name, and ``BORROWED_WORDS``
leaves another tool's features to the guide that owns them.  The section is
added at render time, so no guide source changed.
"""

from __future__ import annotations

import re
import sys
import tempfile
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.table import _Cell
from docx.text.paragraph import Paragraph

REPO_ROOT = Path(__file__).resolve().parents[1]
#: Every document the suite ships lives under ``documentation/``; this module is
#: the only writer of the Word artefacts inside it.
DOCUMENTATION_ROOT = REPO_ROOT / "documentation"
GUIDE_ROOT = DOCUMENTATION_ROOT / "user_guides" / "individual_programs"
#: Suite-wide reference pages (the CLI reference) rendered the same way, so a
#: committed Word copy has a regeneration path and is drift-checked.
REFERENCE_ROOT = DOCUMENTATION_ROOT / "user_guides" / "reference"

#: Colour fills, matching the helpers the retired generators used.
CALL_OUT_FILL = "FFF4CE"
CODE_FILL = "F2F2F2"
HEADER_FILL = "D9E2F3"

#: Rendered width of a guide figure.  A portrait page has 6.5 in of text width
#: between its 1 in margins; 6.0 in leaves the picture inset from both edges.
FIGURE_WIDTH_INCHES = 6.0

_HEADING = re.compile(r"^(#{2,4}) (.+)$")
_BULLET = re.compile(r"^- (.+)$")
_NUMBERED = re.compile(r"^\d+\. (.+)$")
_TABLE_ROW = re.compile(r"^\|(.*)\|$")
_BOLD_SPAN = re.compile(r"\*\*(.+?)\*\*")
#: ``![caption](images/setup.png)`` on a line of its own.  The alt text becomes
#: the Word caption, so one authored line carries both the picture and the text
#: a reader sees under it (and a screen reader announces).
_IMAGE = re.compile(r"^!\[(?P<alt>[^\]]*)\]\((?P<path>[^()]+)\)$")

#: The ambient part of a ``version: auto`` subtitle.  A guide rendered in one
#: month is not stale because the calendar moved, so the freshness comparison
#: masks the month the document was generated in.
_VERSION_MONTH = re.compile(r"(Version \S+ \u2014 )[A-Z][a-z]+ \d{4}")


@dataclass
class Guide:
    """A parsed guide: its front matter and its blocks, in order.

    Attributes:
        title: The document title (heading level 0).
        subtitle: A literal subtitle line, or an empty string.
        version: ``auto`` to render the dynamic version line, or an empty string.
        blocks: ``(kind, payload)`` pairs; kind is one of ``h``, ``p``, ``ul``,
            ``ol``, ``table``, ``callout``, ``code``, ``image``.  An ``image``
            payload is ``(caption, reference)``, the reference relative to the
            guide source's own folder.
        slug: The folder the guide source sits in, such as ``master_driver``;
            this is what :data:`BORROWED_WORDS` is keyed by.
    """

    title: str
    subtitle: str = ""
    version: str = ""
    blocks: list[tuple[str, Any]] = field(default_factory=list)
    slug: str = ""


def _split_bold(text: str) -> list[tuple[str, bool]]:
    """Split *text* into ``(segment, is_bold)`` runs.

    Args:
        text: A line of prose that may contain ``**bold**`` spans.

    Returns:
        The runs in order; at least one entry unless *text* is empty.
    """
    runs: list[tuple[str, bool]] = []
    position = 0
    for match in _BOLD_SPAN.finditer(text):
        if match.start() > position:
            runs.append((text[position : match.start()], False))
        runs.append((match.group(1), True))
        position = match.end()
    if position < len(text):
        runs.append((text[position:], False))
    return runs


def parse_guide(text: str, source: Path) -> Guide:
    """Parse a guide's Markdown into a :class:`Guide`.

    Args:
        text: The whole Markdown document.
        source: The file it came from, used in error messages.

    Returns:
        The parsed guide.

    Raises:
        ValueError: If the front matter is missing or has no ``title``.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{source}: missing front matter (must start with ---)")
    meta: dict[str, str] = {}
    index = 1
    while index < len(lines) and lines[index].strip() != "---":
        key, _, value = lines[index].partition(":")
        meta[key.strip()] = value.strip()
        index += 1
    if index >= len(lines):
        raise ValueError(f"{source}: front matter is not closed with ---")
    if not meta.get("title"):
        raise ValueError(f"{source}: front matter needs a title")

    guide = Guide(
        title=meta["title"],
        subtitle=meta.get("subtitle", ""),
        version=meta.get("version", ""),
        slug=source.parent.name,
    )

    body = lines[index + 1 :]
    position = 0
    while position < len(body):
        line = body[position]
        stripped = line.strip()

        if not stripped:
            position += 1
            continue

        heading = _HEADING.match(stripped)
        if heading:
            guide.blocks.append(("h", (len(heading.group(1)) - 1, heading.group(2))))
            position += 1
            continue

        if stripped.startswith("```"):
            code: list[str] = []
            position += 1
            while position < len(body) and not body[position].strip().startswith("```"):
                code.append(body[position])
                position += 1
            position += 1  # closing fence
            guide.blocks.append(("code", "\n".join(code)))
            continue

        if stripped.startswith(">"):
            note: list[str] = []
            while position < len(body) and body[position].strip().startswith(">"):
                note.append(body[position].strip()[1:].strip())
                position += 1
            guide.blocks.append(("callout", note))
            continue

        if _TABLE_ROW.match(stripped):
            rows: list[list[str]] = []
            while position < len(body) and _TABLE_ROW.match(body[position].strip()):
                row_text = body[position].strip().strip("|")
                cells = [cell.strip() for cell in row_text.split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                    rows.append(cells)
                position += 1
            guide.blocks.append(("table", rows))
            continue

        bullet = _BULLET.match(stripped)
        if bullet:
            items: list[str] = []
            while position < len(body):
                match = _BULLET.match(body[position].strip())
                if not match:
                    break
                items.append(match.group(1))
                position += 1
            guide.blocks.append(("ul", items))
            continue

        numbered = _NUMBERED.match(stripped)
        if numbered:
            steps: list[str] = []
            while position < len(body):
                match = _NUMBERED.match(body[position].strip())
                if not match:
                    break
                steps.append(match.group(1))
                position += 1
            guide.blocks.append(("ol", steps))
            continue

        image = _IMAGE.match(stripped)
        if image:
            guide.blocks.append(("image", (image.group("alt"), image.group("path"))))
            position += 1
            continue

        paragraph: list[str] = []
        while position < len(body):
            raw_line = body[position].rstrip()
            candidate = raw_line.strip()
            if not candidate:
                break
            # A leading backslash escapes a paragraph whose own text begins
            # with a structural marker ("- End of User Guide -").
            escaped = False
            if not paragraph and candidate.startswith("\\"):
                candidate = candidate[1:]
                raw_line = candidate
                escaped = True
            if (
                not paragraph
                and not escaped
                and (
                    _HEADING.match(candidate)
                    or candidate.startswith(("```", ">"))
                    or _TABLE_ROW.match(candidate)
                    or _BULLET.match(candidate)
                    or _NUMBERED.match(candidate)
                    or _IMAGE.match(candidate)
                )
            ):
                break
            if raw_line.endswith("\\"):
                # A trailing backslash is a hard break: the word processor shows
                # these as separate lines inside one paragraph (command blocks),
                # and the original indentation is part of the text.
                paragraph.append(raw_line[:-1])
                paragraph.append("\n")
            elif paragraph and paragraph[-1] == "\n":
                paragraph.append(raw_line)
            else:
                paragraph.append(raw_line + " ")
            position += 1
        if not paragraph and position < len(body):
            # Defensive: an unhandled shape must advance, never spin.
            position += 1
            continue
        guide.blocks.append(("p", "".join(paragraph).rstrip()))

    return guide


def _shade(cell: _Cell, fill: str) -> None:
    """Apply a solid background fill to a table cell.

    Args:
        cell: The python-docx cell to fill.
        fill: A six-digit hex colour.
    """
    cell_pr = cell._tc.get_or_add_tcPr()
    element = cell_pr.makeelement(qn("w:shd"), {})
    element.set(qn("w:val"), "clear")
    element.set(qn("w:color"), "auto")
    element.set(qn("w:fill"), fill)
    cell_pr.append(element)


def _add_runs(paragraph: Paragraph, text: str) -> None:
    """Append *text* to *paragraph*, honouring ``**bold**`` spans.

    Args:
        paragraph: The python-docx paragraph to fill.
        text: The text, possibly containing bold spans.
    """
    for segment, bold in _split_bold(text):
        if not segment:
            continue
        run = paragraph.add_run(segment)
        if bold:
            run.bold = True


def _render_box(
    doc: DocxDocument, lines: list[str], fill: str, title_bold: bool
) -> None:
    """Render a callout or code box: a shaded single-cell table.

    Args:
        doc: The python-docx document.
        lines: The box's lines.
        fill: The cell fill colour.
        title_bold: Whether the first line is a bold title (callout) rather than
            monospaced code.
    """
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    _shade(cell, fill)
    paragraph = cell.paragraphs[0]
    if title_bold and len(lines) > 1:
        run = paragraph.add_run(f"{lines[0]}\n")
        run.bold = True
        _add_runs(paragraph, " ".join(line for line in lines[1:] if line))
    elif title_bold:
        _add_runs(paragraph, lines[0] if lines else "")
    else:
        for index, line in enumerate(lines):
            if index:
                paragraph.add_run("\n")
            run = paragraph.add_run(line)
            run.font.name = "Consolas"
            run.font.size = Pt(9)
    doc.add_paragraph()


def _resolve_image(base_dir: Path | None, reference: str) -> Path:
    """Resolve a figure reference against the guide source's own folder.

    Args:
        base_dir: The folder the guide's Markdown lives in, or ``None`` when
            the caller did not supply one.
        reference: The ``![...](path)`` target, as authored.

    Returns:
        The image file.

    Raises:
        ValueError: If there is no base folder, the reference is absolute or
            climbs out of it, or the file is not there.
    """
    if base_dir is None:
        raise ValueError(
            f"figure {reference!r} needs the guide's own folder to resolve it"
        )
    relative = Path(reference.strip())
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(
            f"figure {reference!r} must be relative to the guide source, with "
            "no drive and no '..'"
        )
    path = (base_dir / relative).resolve()
    if not path.is_file():
        raise ValueError(
            f"figure {reference!r} is missing; capture it with "
            "`python utilities/capture_guide_shots.py` first"
        )
    return path


def image_references(text: str) -> list[str]:
    """Return every figure reference in a guide's Markdown, in document order.

    Exposed rather than re-derived so the lock that keeps committed screenshots
    and the guides that show them in agreement reads the same syntax the
    renderer accepts.

    Args:
        text: The whole Markdown document.

    Returns:
        The ``![...](path)`` targets, as authored.
    """
    references: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        match = _IMAGE.match(line.strip())
        if match:
            references.append(match.group("path"))
    return references


def _render_figure(
    doc: DocxDocument, payload: tuple[str, str], base_dir: Path | None
) -> None:
    """Render one guide figure: the picture, centred, its caption beneath it.

    Args:
        doc: The python-docx document.
        payload: ``(caption, reference)`` as parsed from the Markdown.
        base_dir: Folder of the guide source; the reference is relative to it.
    """
    caption, reference = payload
    path = _resolve_image(base_dir, reference)
    holder = doc.add_paragraph()
    holder.alignment = WD_ALIGN_PARAGRAPH.CENTER
    holder.add_run().add_picture(str(path), width=Inches(FIGURE_WIDTH_INCHES))
    if not caption:
        return
    text = doc.add_paragraph()
    text.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = text.add_run(caption)
    run.italic = True
    run.font.size = Pt(9)


#: The one page a guide's closing section draws its words from.  It is a
#: reference page beside this module's other inputs, so the list has one source.
GLOSSARY_SOURCE = REFERENCE_ROOT / "Glossary.md"

#: Glossary words nearly every guide prints in its ordinary sense (the album
#: tag, a track, the output format).  Listing them in every guide would repeat
#: most of the A to Z page and bury the words the guide is about, so the
#: closing section leaves them out; the guide's opening pointer still sends a
#: reader to the full list.  A test names the choice, so a silent widening is a
#: test change, not an edit.
EVERYDAY_WORDS: frozenset[str] = frozenset(
    {
        "album",
        "artist",
        "band",
        "beat",
        "bitrate",
        "click",
        "duration",
        "fade",
        "format",
        "key",
        "level",
        "recording",
        "release",
        "sample",
        "signal",
        "silence",
        "stage",
        "stream",
        "title",
        "track",
    }
)

#: How often a guide must print a word before the closing section lists it.  A
#: word printed once is a passing mention - a name in a comparison, an example
#: in a diagnostic note - not the guide's own vocabulary, and listing it sent a
#: reader to look up a word their tool does not use.
MIN_GUIDE_WORD_PRINTS = 2

#: Glossary words a guide only borrows: it names another tool's feature, or it
#: prints the word in another sense, so its reader never meets the meaning the
#: glossary gives.  A test checks each entry is still printed by its guide, so a
#: rewrite that drops the word fails rather than leaving a stale exclusion.
BORROWED_WORDS: dict[str, frozenset[str]] = {
    # The Master Driver page names the Refinery's stages because REFINE embeds
    # that window; the Audio Refinery guide is where a reader meets them.
    "master_driver": frozenset({"dynamics", "eq"}),
    # The playlist extractor calls a file name's stem a stem, which is not the
    # audio stem the Stem Separator's guide explains.
    "asx_extractor": frozenset({"stem"}),
    # Key Detector uses "gain" as a verb: a file cannot gain a key.
    "key_detector": frozenset({"gain"}),
    # Undo Tag Edits prints BPM and tempo only inside the tool names "BPM
    # Analyzer" and "Tempo Analyzer"; it restores tags and never measures speed.
    "undo_tag_edits": frozenset({"bpm", "tempo"}),
}

#: How many glossary words one guide's closing section lists at most.  A guide
#: that prints more keeps the words it prints most often, so the list stays a
#: reading aid rather than a second copy of the glossary.
MAX_GUIDE_WORDS = 12

_GLOSSARY_ROW = re.compile(r"^\|(.+)\|$")
_GLOSSARY_RULE = re.compile(r"^[\s:|-]+$")

#: A code span, such as ``$eq(a, b)``.  A reader meets the span as an example
#: of a filename pattern, not as the word EQ, so it does not count.
_INLINE_CODE = re.compile(r"`[^`]*`")
#: A path or a file name, such as ``C:\\Music\\hum.wav`` or
#: ``duplicate_cache.db``.  Counting these matched ``hum`` and ``db`` once each
#: and sent the reader after a glossary word their guide never uses.
_FILE_NAME = re.compile(
    r"(?:\b[A-Za-z]:\\[^\s\"']*|~/[\w./-]+|\b[\w-]+\.(?:mp3|wav|flac|ogg|opus|m4a"
    r"|aif+|txt|csv|json|db|log|pyw?|exe|dll)\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GlossaryEntry:
    """One row of the glossary: the word a reader meets and its definition.

    Attributes:
        term: The Word cell, such as ``dB (decibels)``.
        definition: The What it means cell, copied verbatim.
        key: The term without its bracketed expansion, lower-cased; this is
            what matching and alphabetical order use.
    """

    term: str
    definition: str
    key: str


def glossary_key(term: str) -> str:
    """Return a term's sort and matching key.

    Args:
        term: The first cell of a glossary row.

    Returns:
        The lower-cased term without its bracketed expansion.
    """
    return re.sub(r"\s*\(.*\)\s*$", "", term).strip().lower()


def glossary_entries(path: Path | None = None) -> list[GlossaryEntry]:
    """Parse the glossary's A to Z tables into entries, in document order.

    Args:
        path: The glossary Markdown, or ``None`` for the committed page.

    Returns:
        Every entry, header and rule rows excluded.
    """
    source = path or GLOSSARY_SOURCE
    entries: list[GlossaryEntry] = []
    for line in source.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"):
        match = _GLOSSARY_ROW.match(line.strip())
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if len(cells) < 2 or _GLOSSARY_RULE.match(cells[0]):
            continue
        if cells[0].lower() == "word":
            continue
        entries.append(GlossaryEntry(cells[0], cells[1], glossary_key(cells[0])))
    return entries


def _visible_text(text: str) -> str:
    """Return *text* without the code spans and file names it prints.

    Args:
        text: A block of guide Markdown, already rendered to its words.

    Returns:
        The same text with each code span and file name replaced by a space.
    """
    return _FILE_NAME.sub(" ", _INLINE_CODE.sub(" ", text))


def _guide_text(guide: Guide) -> str:
    """Return every word a guide prints, as one block of text.

    Args:
        guide: The parsed guide.

    Returns:
        The title and every block's text, so a term is matched wherever the
        guide prints it (prose, a bullet, a table or a code box).  Code spans
        and file names are blanked first: they show a shape, not a word.
    """
    parts: list[str] = [guide.title]
    for kind, payload in guide.blocks:
        if kind == "h":
            parts.append(str(payload[1]))
        elif kind in {"p", "code"}:
            parts.append(str(payload))
        elif kind in {"ul", "ol"}:
            parts.extend(str(item) for item in payload)
        elif kind == "callout":
            parts.extend(str(line) for line in payload)
        elif kind == "table":
            parts.extend(" ".join(str(cell) for cell in row) for row in payload)
    return _visible_text("\n".join(parts))


def guide_words(
    guide: Guide, entries: Sequence[GlossaryEntry] | None = None
) -> list[GlossaryEntry]:
    """Return the glossary words a guide prints, for its closing section.

    Args:
        guide: The parsed guide.
        entries: The glossary to draw from, or ``None`` for the committed page.

    Returns:
        At most :data:`MAX_GUIDE_WORDS` entries, never an everyday word and
        never one :data:`BORROWED_WORDS` gives to another guide, in
        alphabetical order.  A word the guide prints only once is a passing
        mention and is left out; a word it prints more often wins a place over
        one printed less often when the cap bites.
    """
    text = _guide_text(guide)
    borrowed = BORROWED_WORDS.get(guide.slug, frozenset())
    scored: list[tuple[int, GlossaryEntry]] = []
    for entry in entries if entries is not None else glossary_entries():
        if entry.key in EVERYDAY_WORDS or entry.key in borrowed:
            continue
        pattern = rf"\b{re.escape(entry.key)}\b"
        count = len(re.findall(pattern, text, re.IGNORECASE))
        if count >= MIN_GUIDE_WORD_PRINTS:
            scored.append((count, entry))
    scored.sort(key=lambda pair: (-pair[0], pair[1].key))
    kept = [entry for _count, entry in scored[:MAX_GUIDE_WORDS]]
    return sorted(kept, key=lambda entry: entry.key)


def render_guide_words(doc: DocxDocument, words: list[GlossaryEntry]) -> None:
    """Append the closing section that names the glossary words in a guide.

    Args:
        doc: The python-docx document.
        words: The entries to list, already chosen and sorted.
    """
    doc.add_heading("Words in this guide", level=1)
    doc.add_paragraph(
        "The Glossary explains these words in full. Its A to Z page opens from "
        "Help > Glossary in the Master Driver."
    )
    for entry in words:
        paragraph = doc.add_paragraph(style="List Bullet")
        run = paragraph.add_run(entry.term)
        run.bold = True
        paragraph.add_run(f" \u2014 {entry.definition}")


def render_guide(
    guide: Guide, base_dir: Path | None = None, closing_words: bool = True
) -> DocxDocument:
    """Build the python-docx document for *guide*.

    Args:
        guide: The parsed guide.
        base_dir: Folder of the guide's Markdown source, used to resolve a figure
            reference.  A guide without figures renders without it.
        closing_words: Whether to append the ``Words in this guide`` section.
            The glossary's own page passes ``False``, because it already is the
            full list.

    Returns:
        The document, ready to save.

    Raises:
        ValueError: If a figure reference cannot be resolved.
    """
    doc = Document()

    title = doc.add_heading(guide.title, level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if guide.version == "auto":
        from datetime import date

        from audio_suite_shared.project_version import declared_version

        line = f"Version {declared_version()} \u2014 {date.today().strftime('%B %Y')}"
        paragraph = doc.add_paragraph(line)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif guide.subtitle:
        paragraph = doc.add_paragraph(guide.subtitle)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for kind, payload in guide.blocks:
        if kind == "h":
            level, text = payload
            doc.add_heading(text, level=level)
        elif kind == "p":
            _add_runs(doc.add_paragraph(), str(payload))
        elif kind == "ul":
            for item in payload:
                _add_runs(doc.add_paragraph(style="List Bullet"), str(item))
        elif kind == "ol":
            for item in payload:
                _add_runs(doc.add_paragraph(style="List Number"), str(item))
        elif kind == "table":
            rows: list[list[str]] = payload
            if not rows:
                continue
            table = doc.add_table(rows=1, cols=len(rows[0]))
            table.style = "Table Grid"
            for column, header in enumerate(rows[0]):
                cell = table.cell(0, column)
                _shade(cell, HEADER_FILL)
                run = cell.paragraphs[0].add_run(header)
                run.bold = True
            for row in rows[1:]:
                cells = table.add_row().cells
                for column, value in enumerate(row[: len(cells)]):
                    cells[column].paragraphs[0].add_run(value)
            doc.add_paragraph()
        elif kind == "callout":
            _render_box(doc, [str(line) for line in payload], CALL_OUT_FILL, True)
        elif kind == "code":
            _render_box(doc, str(payload).split("\n"), CODE_FILL, False)
        elif kind == "image":
            _render_figure(doc, payload, base_dir)
    if closing_words and (words := guide_words(guide)):
        render_guide_words(doc, words)
    return doc


def guide_sources() -> list[Path]:
    """Return every committed guide and reference Markdown source.

    Two trees are rendered: one folder per tool under
    ``individual_programs/``, and the suite-wide pages under ``reference/``.

    Returns:
        Source paths, sorted.
    """
    return sorted([*GUIDE_ROOT.glob("*/*_User_Guide.md"), *REFERENCE_ROOT.glob("*.md")])


def target_for(source: Path) -> Path:
    """Return the artefact path for a guide source.

    Args:
        source: The ``.md`` source path.

    Returns:
        The ``.docx`` path beside it (the path the Help button opens).
    """
    return source.with_suffix(".docx")


def entry_data(path: Path) -> dict[str, bytes]:
    """Return a docx container's entries mapped to their bytes.

    Args:
        path: The ``.docx`` file.

    Returns:
        Entry name to raw bytes.
    """
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def stable_document_xml(data: bytes | None) -> bytes | None:
    """Return ``word/document.xml`` with the version subtitle's month masked.

    ``version: auto`` renders ``Version <declared> - <Month YYYY>`` from the
    *generation* date, so the month is ambient rather than derived from the
    Markdown source.  Comparing it verbatim made every such guide report as
    stale on the first day of the following month, which is drift the author
    never caused and cannot fix without re-rendering.  The version number
    itself is kept, so a real bump still fails the check.

    Args:
        data: The ``word/document.xml`` entry, or ``None`` when absent.

    Returns:
        The same bytes with ``Version <v> - <Month YYYY>`` reduced to
        ``Version <v> - <month>``, or ``None`` for ``None``.
    """
    if data is None:
        return None
    return _VERSION_MONTH.sub(r"\1<month>", data.decode("utf-8")).encode("utf-8")


def check_guide(source: Path) -> list[str]:
    """Verify that a guide's committed artefact matches its source.

    Args:
        source: The Markdown source.

    Returns:
        Human-readable problems; empty when the artefact is current.
    """
    target = target_for(source)
    if not target.is_file():
        return [f"{target.relative_to(REPO_ROOT)}: missing artefact"]
    guide = parse_guide(source.read_text(encoding="utf-8"), source)
    with tempfile.TemporaryDirectory() as scratch:
        fresh = Path(scratch) / target.name
        render_guide(
            guide, source.parent, closing_words=source.name != GLOSSARY_SOURCE.name
        ).save(str(fresh))
        before = entry_data(target)
        after = entry_data(fresh)
    problems: list[str] = []
    if set(before) != set(after):
        problems.append(
            f"{target.relative_to(REPO_ROOT)}: container entries differ "
            f"(+{sorted(set(after) - set(before))} -{sorted(set(before) - set(after))})"
        )
    if stable_document_xml(before.get("word/document.xml")) != stable_document_xml(
        after.get("word/document.xml")
    ):
        problems.append(
            f"{target.relative_to(REPO_ROOT)}: word/document.xml differs from "
            f"{source.name}; run `python utilities/build_user_guides.py`"
        )
    # An embedded figure lives in ``word/media/``, not in ``word/document.xml``,
    # so a re-captured screenshot that the guide was not re-rendered against is
    # invisible to the document comparison above.  Compare the bytes the same
    # way: a figure is part of the artefact, not an incidental attachment.
    before_media = {n: b for n, b in before.items() if n.startswith("word/media/")}
    after_media = {n: b for n, b in after.items() if n.startswith("word/media/")}
    for name in sorted(set(before_media) & set(after_media)):
        if before_media[name] != after_media[name]:
            problems.append(
                f"{target.relative_to(REPO_ROOT)}: embedded image {name} no "
                f"longer matches the screenshot {source.name} shows; re-run "
                "`python utilities/build_user_guides.py`"
            )
    return problems


def _describe(source: Path) -> str:
    """Name a guide source for a problem line, relative when it is in the repo.

    Args:
        source: The Markdown source.

    Returns:
        The repository-relative path, or the path itself when the source sits
        outside it (a test's temporary tree).
    """
    try:
        return str(source.relative_to(REPO_ROOT))
    except ValueError:
        return str(source)


def rebuild(source: Path) -> None:
    """Rebuild one artefact from its source, in place.

    Args:
        source: The Markdown source.
    """
    guide = parse_guide(source.read_text(encoding="utf-8"), source)
    render_guide(
        guide, source.parent, closing_words=source.name != GLOSSARY_SOURCE.name
    ).save(str(target_for(source)))


def main(argv: list[str]) -> int:
    """Rebuild or check every guide.

    Args:
        argv: Command-line arguments after the program name.

    Returns:
        Process exit code: 0 on success, 1 on a problem.
    """
    check = "--check" in argv
    wanted = [a for a in argv if not a.startswith("--")]

    sources = guide_sources()
    if wanted:
        sources = [s for s in sources if s.parent.name in wanted]
    if not sources:
        print("[ERROR] no guide sources found under documentation/user_guides/")
        return 1

    print(f"[START] {'Checking' if check else 'Rebuilding'} {len(sources)} user guides")
    problems: list[str] = []
    for source in sources:
        try:
            if check:
                problems.extend(check_guide(source))
            else:
                rebuild(source)
                print(f"[OK] {target_for(source).name}")
        except (ValueError, KeyError, OSError) as exc:
            problems.append(f"{_describe(source)}: {exc}")

    if problems:
        # Both modes fail the same way: a rebuild that could not render one
        # guide used to print nothing but [DONE] and exit 0, so a guide with a
        # figure the capture never produced looked current until the docs index
        # refused it.  The exit status is what CI and the gate read.
        heading = (
            "[ERROR] guide artefacts are stale:"
            if check
            else "[ERROR] some guides could not be rebuilt:"
        )
        print(heading, file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    if check:
        print(f"[OK] {len(sources)} guide artefacts are current")
    print("[DONE]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
