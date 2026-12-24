"""Locks for the one glossary of audio words (PLAN_2026-12-11_definitions.md).

A beginner meets words such as LUFS and clipping in a guide's option label and
has nowhere to look. One master list answers that, and it only stays useful if
the list keeps its own rules: alphabetical, one thought per sentence, no
technical word that has no entry of its own, British spelling, and no reference
to a term the list does not hold.

The checks live here rather than in the guide-hygiene module because they judge
the prose, not the rendering. Each rule is a function that returns problems, so
a counter-case table can prove the rule fires: a lock that only ever reads the
one committed list could pass on an empty or mangled table.

The table is parsed from the Markdown source, which is the single source of
truth; `Glossary.docx` is its rendered copy and is drift-checked by
`utilities/build_user_guides.py --check`.

Changed in 3.4.0: new file - the glossary's structure and wording locks, frozen
at the eight seed terms of Phase 1 and raised by ten with each ten-term slice
that followed: to eighteen, twenty-eight, thirty-eight, forty-eight,
fifty-eight and now eighty-seven. Later slices raise ``MINIMUM_ENTRIES`` in the
change that adds the terms.
Phase 2 added ``POINTER``, the sentence every guide opens with, and the lock
that keeps it there.
Changed in 3.8.0: raises ``MINIMUM_ENTRIES`` to 88 for the Tag Editor's
``quick read`` entry.

Changed in 3.4.0: three locks that keep the list true to the product it
describes. ``UI_REFERENCES`` holds the product text an entry names (a stage, a
control, a button) and fails when the product renames it, because a glossary
that sends a reader to a control that no longer exists is worse than no entry.
The coverage check fails when an entry is printed by no guide, so the list
cannot keep dead weight. The changelog check ties the number in the user-facing
"87 definitions" bullet to the table itself, so the two cannot drift.

The table now sits under one ``## A`` to ``## W`` heading per letter, so Word's
navigation pane can jump to a letter; the letter lock keeps every heading
paired with the rows it holds.

Changed in 3.4.0: the changelog count lock reads ``[Unreleased]`` and the newest
release after it.  The 3.4.0 cut promoted the bullet, and the lock then failed
on the release commit itself because it looked in ``[Unreleased]`` alone.

Changed in 3.5.0: a release with no glossary change does not restate the count,
so the lock checks the newest bullet that states it: ``[Unreleased]`` first, then
the released sections in document order.  The 3.5.0 cut left ``[Unreleased]``
with the placeholder and the count bullet in 3.4.0, and the lock failed on the
release commit itself again.

Changed in 3.6.0: the guide count moves to 34 with the Waveform Editor guide
(WP-1).
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
REFERENCE = REPO_ROOT / "documentation" / "user_guides" / "reference"
GLOSSARY = REFERENCE / "Glossary.md"
CHANGELOG = REPO_ROOT / "CHANGELOG.md"

#: Directory names that hold no shipped source: virtualenvs, VCS data, caches,
#: the installer's staging tree (a stale copy of the product), and the tests.
_NOT_SHIPPED = frozenset(
    {".git", ".venv", "__pycache__", "build", "dist", "node_modules", "tests"}
)

#: The floor: the eight terms Terry named, plus six slices of ten. Slice 1 was
#: album art, bitrate, cue sheet, dry run, key, lossless, metadata, sample rate,
#: tag and tempo; slice 2 was bit depth, channels, codec, disc ID, EQ,
#: fingerprint, genre, lossy, silence and track; slice 3 was compressor, dB,
#: dither, frequency, limiter, noise, peak, spectrogram, threshold and waveform;
#: slice 4 was album, artist, attack, beat, click, crossfade, fade, hiss, hum
#: and transient; slice 5 was dynamics, FLAC, level, loudness, MP3, playlist,
#: sample, sidecar, title and WAV; slice 6 was album artist, container,
#: duplicate, duration, kHz, lyrics, octave, ratio, release and rip. The plan
#: grows the list by ten per slice, and each slice raises this number in the same
#: change, so the floor can never lag behind a list that lost entries.
MINIMUM_ENTRIES = 88

#: The eight seed terms, as Phase 1 ships them. A slice may add entries; it may
#: not drop one of these.
#:
#: After slice 7 a proofread fixed four entries and added `release group`, the
#: MusicBrainz grouping the Audio Fingerprinter's Album Match clusters by. A
#: count of the guide prose then added the sixteen words the guides print most
#: often without an entry - AIFF, artwork, band, ceiling, dBFS, format, M4A
#: with MP4, OGG, Opus, pitch, recording, reduction, signal, stage, stream and
#: trim - so the floor was 85. A final count added `surround` and `Nyquist`, the
#: last two audio words with one printed sense, so the floor was 87.
#: Changed in 3.8.0: the Tag Editor's quick read adds one workflow word, so the
#: floor is 88.
SEED_TERMS: tuple[str, ...] = (
    "BPM",
    "clipping",
    "gain",
    "LUFS",
    "normalisation",
    "replay gain",
    "spectral repair",
    "stem",
)

#: The one sentence every guide opens with, approved by Terry word for word on
#: 2026-12-11. It is locked verbatim: a rewrite would change what a beginner is
#: told and where they are told to look.
POINTER = (
    "Some words in this guide may be new to you. The Glossary explains them. "
    "To open it, use Help > Glossary in the Master Driver."
)

#: The guides that carry the pointer: one per tool, plus the CLI reference. The
#: glossary is not a guide, so it does not point at itself.
GUIDE_ROOT = REPO_ROOT / "documentation" / "user_guides" / "individual_programs"
TOOL_GUIDES = 34
REFERENCE_GUIDES = 1

#: One definition: at most this many sentences, and no sentence longer than this
#: many words. A definition that needs more is a definition that needs a second
#: entry.
MAX_SENTENCES = 2
MAX_WORDS = 25

#: Technical words a definition may use only when the word has its own entry.
#: The list is deliberately short and concrete: it holds the words a textbook
#: definition reaches for and a beginner does not know.
BANNED_JARGON: tuple[str, ...] = (
    "amplitude",
    "analogue",
    "bitrate",
    "codec",
    "compressor",
    "db",
    "decibel",
    "dither",
    "encoder",
    "frequency",
    "harmonic",
    "limiter",
    "lossless",
    "lossy",
    "metadata",
    "peak",
    "phase",
    "resample",
    "sample rate",
    "spectrum",
    "tag",
    "transient",
    "waveform",
)

#: American spellings the list must not use, because the guides are British
#: English throughout. The British form is the entry ("normalisation").
US_SPELLINGS: tuple[str, ...] = (
    "analog",
    "artifact",
    "behavior",
    "center",
    "color",
    "favorite",
    "gray",
    "meter",
    "normalization",
    "normalize",
)

#: Entry key -> the product text its definition names. The literal must appear
#: in a shipped source, so a renamed stage or control fails here instead of
#: sending a reader to a name the product no longer prints. Each entry's own
#: definition must still name one of its literals, so the map cannot outlive the
#: wording it was written for. ``Pitch & Time`` is not mapped: the string exists
#: only in the changelog and this list, so there is no product source to hold it
#: to.
UI_REFERENCES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("click", ("Pop & Click Remover",)),
    ("compressor", ("Dynamics",)),
    ("dynamics", ("Dynamics",)),
    ("hiss", ("Noise Reduction",)),
    ("hum", ("Hum Removal",)),
    ("noise", ("Noise Reduction",)),
    ("playlist", ("Playlist loudness",)),
    ("stream", ("Stream copy",)),
    ("surround", ("Surround downmix",)),
    ("threshold", ("Dynamics",)),
    ("trim", ("Silence Trimmer",)),
)

#: Guide words deliberately left out of the list, each with its reason. A word a
#: guide prints often is not automatically an entry: these are UI words, or a
#: word the guides use so widely that one sense would be wrong for another use.
#: The coverage test requires each one to be printed and to have no entry, so an
#: exception that stops being needed fails rather than pre-approving the next
#: omission.
NOT_AUDIO_WORDS: tuple[tuple[str, str], ...] = (
    (
        "frame",
        "the spectrogram's time step and the converter's length unit, so it has "
        "four senses rather than one",
    ),
    (
        "offset",
        "a position adjustment in the tag and naming screens, not an audio unit",
    ),
    (
        "preset",
        "a saved set of settings in any tool's window, not an audio word",
    ),
)

#: ``(see other word)`` - a cross-reference a reader can follow.
_SEE = re.compile(r"\(see ([^)]+)\)", re.IGNORECASE)
#: A letter heading: ``## A`` holds the entries keyed on that letter.
_LETTER_HEADING = re.compile(r"^## ([A-Z])$")
#: A table row, captured without its outer pipes.
_ROW = re.compile(r"^\|(.+)\|$")
#: The row of dashes under a table header.
_RULE_ROW = re.compile(r"^[\s:|-]+$")


def _key(term: str) -> str:
    """Return a term's sort and lookup key.

    The bracket after a term is its expansion ("BPM (beats per minute)"), so it
    is not part of the key. Sorting also ignores case.

    Args:
        term: The first cell of a table row.

    Returns:
        The lower-cased term without its bracketed expansion.
    """
    return re.sub(r"\s*\(.*\)\s*$", "", term).strip().lower()


def _sentences(definition: str) -> list[str]:
    """Split a definition into sentences.

    Args:
        definition: The second cell of a table row.

    Returns:
        The sentences, in order, with empty pieces dropped.
    """
    parts = re.split(r"(?<=[.!?])\s+", definition.strip())
    return [part for part in parts if part.strip()]


def glossary_rows(text: str) -> list[tuple[str, str]]:
    """Parse the A-to-Z table out of the glossary's Markdown.

    Args:
        text: The whole Markdown document.

    Returns:
        ``(term, definition)`` pairs in document order, header row excluded.
    """
    rows: list[tuple[str, str]] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        match = _ROW.match(stripped)
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if len(cells) < 2 or _RULE_ROW.match(cells[0]):
            continue
        if cells[0].lower() == "word":
            continue
        rows.append((cells[0], cells[1]))
    return rows


def definition_problems(
    term: str, definition: str, defined_keys: set[str]
) -> list[str]:
    """Return every rule one definition breaks.

    Args:
        term: The entry's word, used to name the problem.
        definition: The entry's text.
        defined_keys: Keys of every term the list holds, so a definition may use
            one of them and a ``(see ...)`` may point at one.

    Returns:
        Human-readable problems, each prefixed with the term; empty when the
        entry obeys every rule.
    """
    problems: list[str] = []
    if not definition.strip():
        problems.append("empty definition")
        return problems
    if ";" in definition:
        problems.append("semicolon: one sentence, one idea")
    sentences = _sentences(definition)
    if len(sentences) > MAX_SENTENCES:
        problems.append(f"{len(sentences)} sentences, at most {MAX_SENTENCES}")
    for sentence in sentences:
        words = sentence.split()
        if len(words) > MAX_WORDS:
            problems.append(f"sentence of {len(words)} words: {sentence!r}")
    lowered = definition.lower()
    for word in BANNED_JARGON:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, lowered) and word not in defined_keys:
            problems.append(f"undefined technical word {word!r}")
    for word in US_SPELLINGS:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, lowered):
            problems.append(f"American spelling {word!r}")
    for reference in _SEE.findall(definition):
        if _key(reference) not in defined_keys:
            problems.append(f"reference to a term with no entry: {reference!r}")
    return [f"{term}: {problem}" for problem in problems]


@lru_cache(maxsize=1)
def shipped_sources() -> dict[str, str]:
    """Return the first-party text the product-text lock reads.

    Every shipped ``.py``/``.pyw`` module and every guide source is included.
    Virtualenvs, VCS data, caches, the installer's staging tree and the tests
    are left out: a literal that survives only in a test or a stale copy proves
    nothing about what the product prints.

    Returns:
        The decoded text, keyed by the repository-relative path.
    """
    sources: dict[str, str] = {}
    for pattern in ("*.py", "*.pyw", "*.md"):
        for path in REPO_ROOT.rglob(pattern):
            relative = path.relative_to(REPO_ROOT)
            if _NOT_SHIPPED & set(relative.parts):
                continue
            if path.suffix == ".md" and "user_guides" not in relative.parts:
                continue
            try:
                sources[relative.as_posix()] = path.read_text(
                    encoding="utf-8", errors="ignore"
                )
            except OSError:
                continue
    return sources


def ui_reference_problems(
    text: str,
    sources: dict[str, str],
    references: tuple[tuple[str, tuple[str, ...]], ...] = UI_REFERENCES,
) -> list[str]:
    """Return every product-text problem the entries carry.

    Args:
        text: The glossary's Markdown, so each mapped key can be resolved.
        sources: The shipped text, keyed by path (``shipped_sources()``).
        references: The ``(entry key, literals)`` pairs to check.

    Returns:
        One problem per mapped key that has no entry, per literal no shipped
        source holds, and per entry whose definition no longer names its
        product text; empty when every mapping is live.
    """
    problems: list[str] = []
    definitions = {_key(term): definition for term, definition in glossary_rows(text)}
    for key, literals in references:
        definition = definitions.get(key)
        if definition is None:
            problems.append(f"{key}: product text mapped for a term with no entry")
            continue
        for literal in literals:
            if not any(literal in source for source in sources.values()):
                problems.append(
                    f"{key}: product text {literal!r} is in no shipped source"
                )
        lowered = definition.lower()
        if not any(literal.lower() in lowered for literal in literals):
            problems.append(f"{key}: the entry no longer names its product text")
    return problems


def coverage_problems(rows: list[tuple[str, str]], guide_text: str) -> list[str]:
    """Return every entry no guide prints.

    A word is printed when the guide prose holds its key as a whole word. A
    spaced key is also tried without its space, because the guides print
    ``ReplayGain`` as one word.

    Args:
        rows: The parsed ``(term, definition)`` pairs.
        guide_text: The guide sources, joined.

    Returns:
        One problem per entry no guide prints; empty when the list has no dead
        weight.
    """
    lowered = guide_text.lower()
    problems: list[str] = []
    for term, _definition in rows:
        key = _key(term)
        forms = {key, key.replace(" ", "")}
        if not any(
            re.search(r"\b" + re.escape(form) + r"\b", lowered) for form in forms
        ):
            problems.append(f"{term}: no guide prints this word")
    return problems


def letter_row_counts(text: str) -> dict[str, int]:
    """Return how many entries each ``## A`` heading holds.

    Args:
        text: The glossary's Markdown.

    Returns:
        Counts keyed by letter. A letter heading with no rows is reported as
        ``0``, so the letter lock can reject it.
    """
    counts: dict[str, int] = {}
    letter: str | None = None
    for line in text.replace("\r\n", "\n").split("\n"):
        heading = _LETTER_HEADING.match(line)
        if heading:
            letter = heading.group(1)
            counts.setdefault(letter, 0)
            continue
        if line.startswith("#"):
            letter = None
            continue
        if letter is None or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or _RULE_ROW.match(cells[0]) or cells[0].lower() == "word":
            continue
        counts[letter] += 1
    return counts


def structure_problems(rows: list[tuple[str, str]]) -> list[str]:
    """Return every whole-table problem.

    Args:
        rows: The parsed ``(term, definition)`` pairs.

    Returns:
        Human-readable problems; empty when the table is whole.
    """
    problems: list[str] = []
    if len(rows) < MINIMUM_ENTRIES:
        problems.append(
            f"the table holds {len(rows)} entries; the floor is {MINIMUM_ENTRIES}"
        )
    keys = [_key(term) for term, _ in rows]
    if len(set(keys)) != len(keys):
        problems.append("a term appears twice")
    if keys != sorted(keys):
        problems.append("the table is not in alphabetical order")
    for term in SEED_TERMS:
        if _key(term) not in keys:
            problems.append(f"seed term {term!r} has no entry")
    return problems


def _text() -> str:
    """Return the glossary's Markdown.

    Returns:
        The decoded source.
    """
    return GLOSSARY.read_text(encoding="utf-8")


def tool_guides() -> list[Path]:
    """Return every per-tool guide source.

    Returns:
        The ``*_User_Guide.md`` paths, sorted.
    """
    return sorted(GUIDE_ROOT.glob("*/*_User_Guide.md"))


def reference_guides() -> list[Path]:
    """Return the suite-wide reference sources that are guides.

    The glossary lives in the same folder but is the page the pointer names, so
    it is not one of the guides that carries the pointer.

    Returns:
        The ``reference/*.md`` paths other than the glossary, sorted.
    """
    return [
        path for path in sorted(REFERENCE.glob("*.md")) if path.name != GLOSSARY.name
    ]


def guide_sources() -> list[Path]:
    """Return every source that must carry the pointer sentence.

    Returns:
        Per-tool guides then reference guides.
    """
    return [*tool_guides(), *reference_guides()]


class TestGlossaryDocument:
    """The list exists, is a rendered guide source, and says how to read it."""

    def test_the_source_is_where_the_plan_says(self) -> None:
        assert GLOSSARY.is_file(), f"missing glossary source: {GLOSSARY}"

    def test_it_carries_the_front_matter_the_renderer_needs(self) -> None:
        text = _text()
        assert text.startswith("---"), "front matter must open the file"
        assert "title: Glossary" in text
        assert "version: auto" in text, "the list must follow the release"

    def test_it_states_the_british_spelling_rule(self) -> None:
        assert "British English" in _text()

    def test_it_explains_how_to_use_the_list(self) -> None:
        assert "## How to use this list" in _text()

    def test_every_used_letter_has_its_own_heading(self) -> None:
        """Word's navigation pane jumps by heading, so a letter needs one."""
        rows = glossary_rows(_text())
        counts = letter_row_counts(_text())
        used = sorted({_key(term)[0].upper() for term, _ in rows})

        assert counts, "no letter heading parsed - the check would pass vacuously"
        assert sorted(counts) == used, (
            "each letter with an entry needs one '## <letter>' heading:\n  "
            + "\n  ".join(
                f"missing {letter}" for letter in used if letter not in counts
            )
            + "\n  "
            + "\n  ".join(
                f"no entry starts with {letter}"
                for letter in sorted(counts)
                if letter not in used
            )
        )

    def test_no_letter_heading_is_empty(self) -> None:
        """A letter heading over no rows is a jump target to nowhere."""
        empty = sorted(
            letter for letter, count in letter_row_counts(_text()).items() if not count
        )
        assert not empty, f"letter headings with no entries: {empty}"


class TestGlossaryTable:
    """The table itself: whole, alphabetical, complete, and plain to read."""

    def test_the_table_parses_and_is_not_empty(self) -> None:
        rows = glossary_rows(_text())
        assert rows, "no entries parsed - the checks below would pass vacuously"

    def test_the_table_is_whole(self) -> None:
        problems = structure_problems(glossary_rows(_text()))
        assert not problems, "glossary structure:\n  " + "\n  ".join(problems)

    def test_every_definition_obeys_the_wording_rules(self) -> None:
        rows = glossary_rows(_text())
        defined = {_key(term) for term, _ in rows}
        problems = [
            problem
            for term, definition in rows
            for problem in definition_problems(term, definition, defined)
        ]
        assert not problems, "glossary wording:\n  " + "\n  ".join(problems)


class TestThePointer:
    """Every guide names the glossary, in the one approved sentence."""

    def test_the_guide_set_is_the_expected_size(self) -> None:
        """A dropped or renamed guide must not shrink the set silently."""
        assert len(tool_guides()) == TOOL_GUIDES
        assert len(reference_guides()) == REFERENCE_GUIDES

    def test_every_guide_carries_the_approved_sentence_once(self) -> None:
        sources = guide_sources()
        assert len(sources) == TOOL_GUIDES + REFERENCE_GUIDES
        offenders = [
            path.relative_to(REPO_ROOT).as_posix()
            for path in sources
            if path.read_text(encoding="utf-8").count(POINTER) != 1
        ]
        assert not offenders, (
            "guides must carry the approved pointer exactly once:\n  "
            + "\n  ".join(offenders)
        )

    def test_the_pointer_is_its_own_paragraph(self) -> None:
        """Glued to the next paragraph, Word would run the two together."""
        offenders = [
            path.name
            for path in guide_sources()
            if f"{POINTER}\n\n"
            not in path.read_text(encoding="utf-8").replace("\r\n", "\n")
        ]
        assert not offenders, (
            "the pointer needs a blank line after it:\n  " + "\n  ".join(offenders)
        )

    def test_the_sentence_is_the_one_terry_approved(self) -> None:
        """The wording is the decision: a change here is a change to the product."""
        assert POINTER == (
            "Some words in this guide may be new to you. The Glossary explains "
            "them. To open it, use Help > Glossary in the Master Driver."
        )


class TestProductText:
    """An entry that names a stage or control stays true to what ships."""

    def test_the_mapping_is_not_empty_and_names_real_entries(self) -> None:
        """A map of invented keys would pass every literal check vacuously."""
        defined = {_key(term) for term, _ in glossary_rows(_text())}
        assert len(UI_REFERENCES) >= 8, f"only {len(UI_REFERENCES)} entries mapped"
        missing = sorted(key for key, _ in UI_REFERENCES if key not in defined)
        assert not missing, f"mapped keys with no entry: {missing}"

    def test_every_mapped_product_text_is_in_a_shipped_source(self) -> None:
        """A renamed stage must fail here, not reach a reader."""
        problems = ui_reference_problems(_text(), shipped_sources())
        assert not problems, "glossary product text:\n  " + "\n  ".join(problems)

    def test_the_scan_reads_the_product(self) -> None:
        """A collapsed or wrongly filtered sweep must fail, not pass clean."""
        sources = shipped_sources()
        assert len(sources) > 100, f"source scan collapsed: {len(sources)} files"
        assert any(path.endswith(".pyw") for path in sources), "no launcher read"
        assert any(path.startswith("documentation/") for path in sources)
        assert not any("tests/" in path for path in sources)

    def test_it_reports_every_broken_mapping(self) -> None:
        """The proof it can fail, on a map that names three defects."""
        text = (
            "| Word | What it means |\n"
            "| --- | --- |\n"
            "| click | The Pops stage repairs it. |\n"
            "| zorb | A made-up word. |\n"
        )
        references = (
            ("click", ("Pop & Click Remover",)),
            ("hum", ("Hum Removal",)),
            ("zorb", ("Zorb Control",)),
        )
        problems = ui_reference_problems(
            text, {"audio_suite_shared/x.py": "Pop & Click Remover"}, references
        )
        joined = "\n".join(problems)
        assert "term with no entry" in joined
        assert "in no shipped source" in joined
        assert "no longer names its product text" in joined


class TestCoverage:
    """The list defines nothing no guide prints, and its exceptions stay live."""

    def test_every_entry_is_printed_by_a_guide(self) -> None:
        rows = glossary_rows(_text())
        assert rows, "no entries parsed - the check would pass vacuously"
        guide_text = "\n".join(
            path.read_text(encoding="utf-8") for path in guide_sources()
        )
        problems = coverage_problems(rows, guide_text)
        assert not problems, "entries no guide prints:\n  " + "\n  ".join(problems)

    def test_every_left_out_word_is_printed_and_not_an_entry(self) -> None:
        """An exception that is no longer needed must fail, not linger."""
        rows = glossary_rows(_text())
        defined = {_key(term) for term, _ in rows}
        guide_text = "\n".join(
            path.read_text(encoding="utf-8") for path in guide_sources()
        ).lower()
        problems: list[str] = []
        for word, reason in NOT_AUDIO_WORDS:
            if not reason.strip():
                problems.append(f"{word}: the exception carries no reason")
            if word in defined:
                problems.append(f"{word}: the word is now an entry, drop the exception")
            if not re.search(r"\b" + re.escape(word) + r"\b", guide_text):
                problems.append(f"{word}: no guide prints it, so nothing is excused")
        assert len(NOT_AUDIO_WORDS) >= 3
        assert not problems, "left-out words:\n  " + "\n  ".join(problems)

    def test_it_reports_an_entry_no_guide_prints(self) -> None:
        """The proof it can fail, on a word no guide holds."""
        rows = [("gain", "How much a sound is turned up."), ("zorb", "Invented.")]
        problems = coverage_problems(rows, "Set the gain here.")
        assert problems == ["zorb: no guide prints this word"]
        assert coverage_problems(rows[:1], "Set the gain here.") == []


class TestChangelogCount:
    """The number a reader is told matches the list they can open."""

    def test_the_current_bullet_names_the_real_count(self) -> None:
        """Changed in 3.4.0: the count survives the cut that promotes it.

        Changed in 3.5.0: the newest statement of the count wins - in
        ``[Unreleased]`` while a cycle is open, or in a released section when a
        release does not restate it.
        """
        text = CHANGELOG.read_text(encoding="utf-8")
        assert "## [Unreleased]" in text, "CHANGELOG.md has no [Unreleased] section"
        # [Unreleased] comes first, then the released sections newest first, so
        # the first match is the newest count any reader is told.
        body = text.split("## [Unreleased]", 1)[1]
        match = re.search(r"holds\s+(\d+)\s+definitions", body)
        assert match is not None, (
            "the changelog must say how many definitions the Glossary holds, "
            "as 'holds <n> definitions', in [Unreleased] or a released section"
        )
        rows = glossary_rows(_text())
        assert int(match.group(1)) == len(rows), (
            f"the changelog says {match.group(1)} definitions; the table holds "
            f"{len(rows)}"
        )


class TestTheRulesCanFail:
    """A lock that only reads one good table cannot prove it would reject a bad one."""

    def test_structure_reports_order_duplicates_and_a_dropped_seed_term(self) -> None:
        rows = [
            ("stem", "One part of a song, saved as its own file."),
            ("gain", "How much louder a sound is made."),
            ("gain", "How much quieter a sound is made."),
        ]
        problems = structure_problems(rows)
        assert any("alphabetical order" in problem for problem in problems)
        assert any("appears twice" in problem for problem in problems)
        assert any("floor" in problem for problem in problems)
        assert any("seed term 'BPM' has no entry" in problem for problem in problems)

    def test_wording_reports_every_rule(self) -> None:
        long_sentence = " ".join(["very"] * 30)
        definition = (
            "A dither adds normalization to the frequency band; it is short. "
            f"{long_sentence}. See also (see sample rate)."
        )
        problems = definition_problems("gain", definition, defined_keys={"gain"})
        joined = "\n".join(problems)
        assert "semicolon" in joined
        assert "at most 2" in joined
        assert "30 words" in joined
        assert "undefined technical word 'dither'" in joined
        assert "undefined technical word 'frequency'" in joined
        assert "American spelling 'normalization'" in joined
        assert "reference to a term with no entry" in joined

    def test_a_defined_technical_word_is_allowed(self) -> None:
        assert (
            definition_problems(
                "clipping",
                "A peak that is cut off, which is what clipping does to a file.",
                defined_keys={"clipping", "peak"},
            )
            == []
        )

    def test_a_see_reference_to_a_known_term_is_allowed(self) -> None:
        assert (
            definition_problems(
                "normalisation",
                "Changing the loudness of a file (see gain).",
                defined_keys={"normalisation", "gain"},
            )
            == []
        )
