# PLAN_2026-12-11 — Plain words: one glossary for the suite

Status: **Phases 1 to 4 done** (2026-12-11). The machine check and the human
        check are both done, and Terry signed the glossary off on 2026-12-11.
        The installer was then rebuilt and installed into a temp folder, and the
        installed copy carries the page and opens it from Help > Glossary. Terry
        accepted D1 to D12 on 2026-12-11, approved the pointer sentence word for
        word, and chose D4's wider form: a Glossary control in every window that
        has Help, not only in the hub.
Owner: Terry. Reviewer: Buffy.

This plan answers one question and then sets out how to build the answer. The
audience is a person who has good ears and no audio training: they can hear that
a file is quiet, but they do not know what LUFS is.

## Ground rules

1. **No loss.** Nothing here removes a word from a guide, a report or a window.
   Every item adds.
2. Plain British English: short sentences, common words, active voice, one idea
   per sentence.
3. One fact has one home. A definition is written once. Any second copy is a
   defect, because nothing would keep the two in step.
4. The installer still ships only what it needs. If the glossary ships, that is a
   deliberate change with a test, not a side effect.
5. Every guide edit re-renders its `.docx`, and `--check` must stay green.

## Terry's question

> Should every document under `documentation/` carry an appendix of definitions,
> or should one document hold all the definitions?

## The answer

**Neither one alone. Use one master glossary, and add a short pointer to it in
every guide. Then make the glossary easy to open from the app.**

So the definitions live in exactly one file, and every reader can reach that
file from the page they are already reading.

The mix has three parts:

1. **One master glossary**: `documentation/user_guides/reference/Glossary.md`,
   rendered to `Glossary.docx` by the same renderer that builds the other
   guides. One list, A to Z.
2. **One pointer line in each guide**, in the same words everywhere, near the
   top: this sentence says the glossary exists and what it is for.
3. **One way to open it from the suite**: Help > Glossary in the Master Driver,
   and a mention on each window's Quick Help page (Terry decides the second
   one).

### Why not an appendix in every document

- **There are 34 documents, not one.** `documentation/` holds 43 Markdown files:
  33 per-tool guides, the CLI reference, 8 site pages and the guide README.
  34 of the 43 are rendered to Word. An appendix of 40 terms would be written 34
  times: about 1,400 definition paragraphs to keep identical by hand.
- **Nothing would keep the copies identical.** The guide locks compare a
  `.docx` with its own `.md` source (`tests/test_user_guide_hygiene.py`,
  `build_user_guides.py --check`). No lock compares one guide's appendix with
  another guide's appendix. The copies would drift, and the first reader to
  notice would be a beginner who found two answers.
- **Each Word guide would become heavy.** A beginner opening BPM Analyzer's
  guide for the first time would meet 15 to 25 pages of reference at the end.
  The Help button exists to answer "what does this window do".
- **Every wording change would cost 34 rebuilds.** Fixing one comma in one
  definition would re-render and re-commit 34 binary files, and the coverage
  table and note budget would move with them.
- **The suite already treats a second copy of one thing as a bug.** One
  filename rule, one FFmpeg lookup, one error sentence. A glossary copied 34
  times is the same defect in prose.

### Why not one document with no pointers

- **A beginner reading guide 12 has no reason to look for it.** The glossary
  would sit in a folder that user never browses, next to 34 guides they did not
  read.
- **An installed copy has no index page.** The installer ships the guides
  (`documentation/user_guides/individual_programs/*/*.docx`) and nothing else
  from `documentation/`, so a `docs/` page is not on that machine. A document
  reachable only from the repository has no reader in the case that matters.
- **Terry's own examples come from inside the guides.** "BPM" appears in a
  guide's option label; the explanation has to be one step away from that label,
  not one folder away.

### The cost the mix accepts

- One line added to 34 guides, and 34 Word artefacts re-rendered. That is a
  single mechanical change, not 34 different ones, and a test can hold the line
  verbatim.
- One new document to keep current. It is drift-checked from the day it lands,
  because it sits in the reference tree the renderer already builds.

## Evidence

Read from the tree on 2026-12-11; no program was launched.

| Fact | Where |
|---|---|
| 33 per-tool guides, one folder each | `documentation/user_guides/individual_programs/*/*_User_Guide.md` |
| 1 suite-wide rendered reference (CLI commands) | `documentation/user_guides/reference/CLI_Commands_Reference.md` |
| 8 authored site pages | `documentation/docs/**/*.md` |
| 35 Word artefacts in the guide tree | 33 guides + CLI reference + `LOGGING_SYSTEM_GUIDE.docx` |
| The renderer builds 34 of them | `utilities/build_user_guides.py::guide_sources` (per-tool tree + `reference/*.md`) |
| The logging guide has its own generator | `documentation/user_guides/suite_overview/generate_logging_system_guide.py` |
| The installer ships the 33 per-tool guides only | `packaging/build_installer.ps1::$PayloadGuideGlob` |
| `--check` compares zip entries, `word/document.xml` (generation month masked) and `word/media` | `utilities/build_user_guides.py::check_guide` |
| Help opens a guide by filename through one map, from a tool's own folder only | `audio_suite_shared/platform_utils.py::open_help`, `guide_to_program` |
| The renderer has no link syntax: no `[text](target)` | `utilities/build_user_guides.py` (dialect in its docstring) |
| Every guide `.md` is scanned for stale claims | `tests/test_guide_claims.py` |
| The docs index must name every page in `docs/` and every path it quotes must exist | `tests/test_docs_index.py` |
| The CLI reference is parsed and gated | `tests/test_cli_reference_hygiene.py` |
| No glossary exists in the code or the guides today | `git grep -i glossary` matched nothing before this plan was written; the only match now is this file |

Two consequences follow from that table, and both are items below.

- A glossary placed in `reference/` **does not reach an installed copy**. The
  installer stages only `individual_programs/*/*.docx`. Shipping it means
  changing the payload allowlist and its tests.
- `open_help` **cannot open a suite-level page today**. It builds
  `documentation/user_guides/individual_programs/<program>/<file>` from its
  map, and an unknown filename shows "Unknown help guide". A Glossary button
  needs a second, explicit route.

## Phase 1 — the master glossary

| ID | Item | Files | Done when | Effort |
|---|---|---|---|---|
| 1.1 | **Agree the first term list.** One table in this plan: the term, the plain meaning in one line, and the guides that use it (found with `git grep -il "<term>" -- documentation/user_guides`). Seed with Terry's eight: BPM, LUFS, gain, clipping, normalisation, stem, spectral repair, replay gain. | this plan | The table holds at least 30 terms and Terry has approved it | Small |
| 1.2 | **Create the glossary document** with front matter (`title`, `version: auto`), a two-sentence introduction ("This list explains the audio words used in the guides. Each entry says what the word means and why you may see it."), a "How to use this list" section, and an A to Z table: `Term | What it means`. First slice: the eight seed terms. | `documentation/user_guides/reference/Glossary.md`, new `Glossary.docx` | `python utilities/build_user_guides.py reference` writes the Word file and `--check` reports it current | Small |
| 1.3 | **Add the second slice**, ten terms at a time, each slice its own commit. The renderer needs no change: `reference/*.md` is already discovered. | the same two files | `--check` green after each slice; the table is sorted A to Z | Small each |
| 1.4 | **Add the structural and wording lock**: `tests/test_glossary.py`. It parses the table and fails on: fewer than 30 entries; a duplicate term; a row out of A-to-Z order; an empty definition; a definition longer than two sentences or with a sentence over 25 words; a `(see …)` reference to a term that is not an entry; a word from `BANNED_JARGON` (dither, transient, resample, aliasing, …) that is not itself an entry; a US spelling from `US_SPELLINGS` (`normalization`, `color`, `analog`, `meter`); a semicolon in a definition. Non-vacuity: the parse must find at least 30 rows. | `tests/test_glossary.py` | The test fails on a hand-made bad copy and passes on the tree | Medium |
| 1.5 | **Name the glossary in the two indexes**: a "Reference" bullet in `documentation/docs/index.md` (plain relative link, like the CLI reference), and a row in `documentation/user_guides/README.md`'s table. | those two files | `tests/test_docs_index.py` and `tests/test_docs_build.py` pass; the link resolves in the staged docs tree | Small |

Notes for 1.1 that Terry decides: whether a tool name that is also an audio
concept (Spectral Repair) gets one entry that covers both, and whether
"replay gain" is defined as a value, a tag or a tool.

## Phase 2 — the pointer in every guide

| ID | Item | Files | Done when | Effort |
|---|---|---|---|---|
| 2.1 | **Fix the pointer sentence.** One sentence, agreed by Terry, that names the glossary, says what it is for, and says where to open it. The Word renderer has no link syntax, so the sentence must read as a route ("Help > Glossary"), not as a link. | this plan | The exact sentence is recorded in the decision log | Small |
| 2.2 | **Add the sentence to every guide**, once, as its own paragraph after the introduction and before the first section. 33 per-tool guides and the CLI reference. No guide loses a word: the paragraph is inserted, not swapped. | 34 `*_User_Guide.md` files plus `reference/CLI_Commands_Reference.md` | All 35 sources carry it | Medium |
| 2.3 | **Lock the pointer**: a new case in `tests/test_glossary.py` that every rendered source carries the sentence verbatim, with the count asserted (34 today), so a new guide cannot ship without it. | `tests/test_glossary.py` | Dropping the line from one guide fails the test by name | Small |
| 2.4 | **Re-render and commit.** 35 artefacts, since the glossary joins the set. The renderer rewrites all of them, so the ones whose `document.xml` did not change are reverted, as the 3.2.0 cut did. | `documentation/user_guides/**/*.docx` | `python utilities/build_user_guides.py --check` reports every artefact current; `tests/test_user_guide_hygiene.py` green | Medium |

Note: `tests/test_guide_claims.py` scans every guide `.md`, so the new sentence
and every definition must stay clear of the claim patterns it holds (format
counts, `--flags`, `[STATUS]` tokens, artifact names). That is a reading task,
not a new test.

## Phase 3 — finding it from the app

| ID | Item | Files | Done when | Effort |
|---|---|---|---|---|
| 3.1 | **Ship the glossary** (only if Terry says yes, decision D3). Turn the payload's single guide glob into a list of two patterns — `individual_programs/*/*.docx` and `reference/Glossary.docx` — so the CLI reference still does not ship. | `packaging/build_installer.ps1`, `packaging/BUILD_INSTALLER.md` | A staging run puts `documentation/user_guides/reference/Glossary.docx` in the payload and nothing else new | Small |
| 3.2 | **Extend the packaging locks** for 3.1: the static allowlist case, and `TestFullStaging`'s guide count, which compares the installed guides with the per-tool tree. It becomes "per-tool guides plus the glossary". | `tests/test_packaging.py` | The staging test fails when the glossary is deleted from the payload, and passes on a full stage | Small |
| 3.3 | **Teach `open_help` one suite-level page.** Keep `guide_to_program` exactly as it is, and add one named route for the glossary, so an unknown filename still shows "Unknown help guide". | `audio_suite_shared/platform_utils.py`, `tests/test_guide_resolution.py` | The test drives both routes: a tool guide from its folder, the glossary from `reference/` | Small |
| 3.4 | **Add Help > Glossary** to the Master Driver, in the existing Help menu beside About. | `master_driver/app.py`, `master_driver/tests/test_app.py` | A test calls the menu command and asserts the glossary is what it asks to open | Small |
| 3.5 | **Add one line to Quick Help**: "Glossary: Help > Glossary in the Master Driver." No definitions are repeated there. No test reads the Quick Help page today, so this item adds the first one. | `audio_suite_shared/suite_app.py`, a new case beside the existing shell tests | The new test finds the line once in the page the window builds; no definition text is copied into the window | Small |
| 3.6 | **Review the guides of every window that gained a menu item or a line**, per the AGENTS rule: the Master Driver guide's Help section, and each guide's Quick Help bullet only if its wording changes. | `master_driver/Master_Driver_User_Guide.md` (and any guide whose text moved) | The Markdown and the `.docx` agree, `--check` green | Small |

## Phase 4 — wording check, gate and records

| ID | Item | Files | Done when | Effort |
|---|---|---|---|---|
| 4.1 | **Mechanical wording check**: run `tests/test_glossary.py` (1.4) over the finished list, and record the ten longest definitions in this plan with their word counts, so a reviewer can see where the prose is heaviest. | this plan | The ten longest are recorded and each is one or two sentences | Small |
| 4.2 | **Human wording check**: one reader with no audio experience reads the ten longest definitions and says, in their own words, what each one means. A definition the reader cannot restate is rewritten. Record the result in the decision log, as the guides' own rule asks ("record the outcome even when nothing changes"). | this plan | The result is recorded for every sampled definition | Small |
| 4.3 | **Gate**: compile, `ruff check`, `ruff format --check`, bare `mypy .`, bandit 0 High / 0 Medium, and a bare `pytest`. Then the guide set: `python utilities/build_user_guides.py --check`. | — | All green, with the counts recorded here | Medium |
| 4.4 | **Records**: `CHANGELOG.md` (a user-facing bullet: the suite now explains its audio words in one place), `TECHNICAL_CHANGELOG.md` (the new lock, the payload change, the resolver change), a `Changed in <version>` note in every changed `.py` file, and `python utilities/changed_in_budget.py --record` followed by `--check`. | changelogs and the touched modules | The budget check is `[OK]` and the release-note lock finds the marker in every changed file | Small |

## How the wording is checked

Two layers, because a rule a machine can read and a rule a person can read are
different rules.

**Machine** (`tests/test_glossary.py`, item 1.4):

- the table parses, is sorted, and has no duplicate or empty entry;
- a definition is one or two sentences, and no sentence is over 25 words;
- no semicolons: one idea per sentence is easier to hold to when the style
  cannot join two;
- **closure**: every technical word a definition uses is itself an entry, or is
  on the short list of everyday words. This is the "no jargon inside a
  definition" rule made checkable;
- no US spelling from the fixed list, so the list matches the guides' British
  English;
- every `(see …)` reference resolves;
- at least the agreed number of entries, so the check cannot pass on an empty
  table.

**Person** (items 4.1 and 4.2):

- a reader with no audio experience restates ten definitions;
- Terry reads the whole list once, against the four rules: short sentences,
  common words, active voice, one idea per sentence;
- the list is read against the guides that use each term, so an entry explains
  the sense the guide means, not a textbook sense the user never meets.

What the machine cannot check, and a reviewer must: is the explanation
*correct* for this suite's behaviour (for example, does the entry for
"normalisation" describe what the Audio Refinery does), and is it the sense the
term carries in that window.

## How the build checks and tests cover it

| Check | What it proves |
|---|---|
| `python utilities/build_user_guides.py reference` | the glossary has a committed Word copy |
| `python utilities/build_user_guides.py --check` | the Word copy is what the Markdown says (zip entries, `document.xml` with the month masked, `word/media`) |
| `tests/test_user_guide_hygiene.py` | the glossary's `.docx` has a `.md` source beside it, so it cannot become a hand-edited binary |
| `tests/test_glossary.py` (new) | structure, wording limits, closure, British spelling, resolver references, and the pointer line in every guide |
| `tests/test_guide_claims.py` | no definition states a stale count, flag, status token or artifact name |
| `tests/test_docs_index.py` | the two index entries exist and every path they quote resolves |
| `tests/test_docs_build.py` | the docs site builds without a warning and the glossary link resolves in the staged tree |
| `tests/test_packaging.py` | the glossary is in the payload when it should be, and the payload still holds nothing else |
| `tests/test_guide_resolution.py` | the tool route is unchanged and the glossary route opens the right file |
| `master_driver/tests/test_app.py` | Help > Glossary asks to open the glossary |
| `tests/test_release_notes.py`, `utilities/changed_in_budget.py` | the change notes and the note ceiling |

## Decisions only Terry can make

| # | Question | Recommendation | Why |
|---|---|---|---|
| D1 | One master glossary with a pointer in every guide, or an appendix in every guide? | **One master glossary plus the pointer.** | 34 copies of the same 40 terms would drift, and nothing in the gate compares one guide with another. |
| D2 | Where does the master glossary sit? | `documentation/user_guides/reference/Glossary.md`, beside the CLI reference. | The renderer already discovers `reference/*.md`, the freshness lock already covers that tree, and the docs index already has a "Reference" section. Nothing new has to be invented. |
| D3 | Does it ship in the installer? | **Yes.** | A beginner with an installed copy is the reader this plan serves. The cost is one allowlist pattern and two packaging tests (Phase 3). |
| D4 | Which route opens it: Help > Glossary in the Master Driver, a Glossary button on all 27 windows, or both? | **Master Driver menu now, plus one line on Quick Help.** No new button on every window. | One menu item in the shared hub is found once and remembered. A second button on 27 windows is 27 more things to fit on a 1366x768 screen. |
| D5 | A to Z in one table, or grouped by topic? | **A to Z.** | A reader arrives with one word and needs to find it; a topic grouping makes them guess the topic first. |
| D6 | How big is the first list? | Start at 8 seed terms, grow by ten per slice to about 30-40. | Small slices keep each build and review short, and the lock grows with the list. |
| D7 | British spelling only, or redirect entries for US spellings? | **British only**, with a one-line note at the top of the glossary. | The guides are British English throughout; the null spellings can be added later if readers ask. |
| D8 | Does a run report get a pointer line? | **No.** | A report is the record of a run. The guides and the app hold the way in, and adding a line to every report would touch every writer for no new answer. |
| D9 | Which terms are in scope? | The eight Terry named, plus the words the 33 guides already print in labels and reports. Nothing is defined that no guide uses. | A definition nobody needs is a page a beginner has to skip. |
| D10 | One entry for a tool name that is also an audio concept (Spectral Repair)? | **One entry**: the audio idea first, then the sentence "Spectral Repair, the tool, does this to your file." | Two entries would send the reader between them for one word. |
| D11 | Does the glossary carry a version line like the guides? | **Yes**, `version: auto`. | It dates the list and follows the release without a hand edit. |
| D12 | Who is the no-audio reader for item 4.2, and how many definitions do they read before sign-off? | One person who has never worked with audio, ten definitions, plus Terry's full pass. | The machine checks style; only a person can say whether the meaning landed. |

## Phase 1 delivery (2026-12-11)

- **1.1 / 1.2** `documentation/user_guides/reference/Glossary.md` holds the
  front matter (`title`, `version: auto`), the "How to use this list" section,
  the British spelling callout and the A to Z table with the eight seed terms:
  BPM, clipping, gain, LUFS, normalisation, replay gain, spectral repair, stem.
  `python utilities/build_user_guides.py reference` renders `Glossary.docx`
  beside it, and `--check` reports **35 guide artefacts current**. The CLI
  reference's artefact was rebuilt by the same run and left unchanged, because
  its content did not differ; only the glossary is new.
- **1.4** `tests/test_glossary.py` holds the structure and wording locks: the
  table parses, is alphabetical, has no duplicate and keeps every seed term;
  the floor is `MINIMUM_ENTRIES = 8`; a definition is at most two sentences,
  no sentence is over 25 words, and there is no semicolon; a technical word in
  `BANNED_JARGON` is refused unless it has its own entry; a `US_SPELLINGS` word
  is refused; a `(see ...)` reference must resolve. Four counter-cases drive the
  rules on synthetic tables, so each one is proved to fire, and two cases prove
  a defined technical word and a valid reference are allowed.
- **1.5** The glossary is named in `documentation/docs/index.md` (Reference
  section) and in `documentation/user_guides/README.md`'s table.
- **Records.** The technical changelog carries the change under
  `[Unreleased] > ### Added`. The user-facing `CHANGELOG.md` bullet waits for
  Phase 3, which is the phase that makes the page reachable from a window and
  puts it in the installer; a user-facing claim before that would describe a
  document the user cannot open. The changed-in budget was re-recorded to
  3,325 lines for the new file's note.
- **Checks at the delivered state.** `build_user_guides.py --check`: 35 current.
  Focused tests (glossary, guide hygiene, docs index, guide claims, changelog
  format, docs build): 96 passed. Bare `mypy .`: 633 files clean. `ruff check`
  and `ruff format --check`: clean. Bandit: 0 High / 0 Medium. Bare `pytest`:
  14,456 passed, 2 skipped, 35 deselected, coverage 90.02%.
- **Working-tree finding.** The first bare run failed four scan locks in
  `tests/test_guide_resolution.py`, `tests/test_filename_safety.py` and
  `tests/test_auto_end.py`. The cause was not this change: the gitignored
  installer staging tree `packaging/build/app` held a bundled CPython whose
  `joblib` fixture is big5-encoded, and those three locks walk the tree for
  `.py` files and read each one as UTF-8. Removing the 727 MB staging tree (it
  is generated by `packaging/build_installer.ps1`) returned the tree to the
  state CI runs in, and the four passed. The underlying tooling gap - a
  developer who has built the installer meets it - is recorded here as future
  work, not fixed in this change.

## Phase 2 delivery (2026-12-11)

- **The sentence.** Terry approved it word for word, so `POINTER` in
  `tests/test_glossary.py` is that text and nothing else: "Some words in this
  guide may be new to you. The Glossary explains them. To open it, use Help >
  Glossary in the Master Driver."
- **Where it sits.** It is the first body paragraph of each guide: after the
  front matter and before the first heading, so Word shows it under the version
  line, where a reader starts. All 34 sources (33 per-tool guides and the CLI
  reference) carry it exactly once. The glossary does not point at itself.
- **The lock.** Three cases: the guide set is frozen at 33 + 1; each guide
  carries the sentence exactly once; a blank line after it keeps it its own
  paragraph, so Word cannot run it into the next one. A fourth case pins the
  wording itself, so an edit to `POINTER` is a failing change.
- **Artefacts.** All 34 guide artefacts were re-rendered. `--check` reports
  **35 current**, and the glossary's own artefact came back byte-identical, so
  it was restored rather than committed as churn.
- **Records.** `CHANGELOG.md` and `TECHNICAL_CHANGELOG.md` each gained an
  `[Unreleased] > ### Added` entry. No new `Changed in` line was needed, so the
  changed-in budget stays at 3,325 note lines.
- **Checks.** Focused run: 103 passed. `ruff check` and `ruff format --check`
  clean; bare `mypy .` 633 files clean; bandit 0 High / 0 Medium; bare `pytest`
  14,460 passed, 2 skipped, 35 deselected, coverage 90.02%.
- **Known ordering.** The sentence names Help > Glossary, and the Master Driver
  has no such menu until Phase 3. A release cut from this state would print a
  route that does not exist yet, so Phase 3 should land before any cut.

## Phase 3 delivery (2026-12-11)

- **The route.** `audio_suite_shared/platform_utils.py` gained
  `GLOSSARY_GUIDE = "Glossary.docx"`, and `open_help` now has one explicit
  branch for it that resolves
  `documentation/user_guides/reference/Glossary.docx`. It is deliberately not in
  `guide_to_program`: that map names a folder per tool, and
  `tests/test_guide_resolution.py` locks it to the folders on disk. An unknown
  filename still shows the old "Unknown help guide" warning, and a missing
  glossary warns with the folder it looked in.
- **One opener.** `UIHelperMixin._open_glossary_standard` is the only route. The
  Master Driver's Help menu (beside User Guide), the shared shell's Help row, the
  CD Ripper, Spectral Repair and Spectral Viewer windows, and the Undo Tag Edits
  window all call it. The two spectral windows had one placed button at the
  bottom-right corner, so their Help and Glossary now sit in one row: two placed
  buttons could cover each other.
- **Quick Help.** The short page gained one line, "The Help button opens the full
  guide, and Glossary explains the audio words."
- **Shipping.** `PayloadGuideGlob` became `PayloadGuideGlobs`, a list of two: the
  per-tool tree and `documentation/user_guides/reference/Glossary.docx`. The
  glossary is named on its own line, so the CLI reference still does not ship.
  `Assert-PayloadIsExactlyRequired` now refuses a staging tree with no glossary,
  and `packaging/BUILD_INSTALLER.md` says so.
- **Tests.** New `tests/test_glossary_route.py`: the opener opens the reference
  page, a missing copy warns instead of raising, an unknown name keeps its
  warning, the mixin and the undo window both reach the one opener, and the six
  window modules still name the glossary and their route. Real invocations: the
  shared shell's button on every migrated tool in
  `tests/test_suite_app_contract.py`, the Master Driver's menu entry in its own
  suite, and the CD Ripper's and Spectral Viewer's buttons in theirs. Packaging:
  a static case pins both patterns and the missing-glossary throw, a case keeps
  the CLI reference out, and the full staging run asserts the glossary arrived.
- **Guides.** The Master Driver guide's Help Menu section lists the new entry;
  the guide was re-rendered and `--check` reports 35 current.
- **Records.** `CHANGELOG.md` carries the user-facing bullet, because a user can
  reach the page now; `TECHNICAL_CHANGELOG.md` carries the route, the payload and
  the tests. The changed-in budget was re-recorded to 3,341 lines.
- **Checks.** `build_user_guides.py --check`: 35 current. Focused suites (route,
  glossary, shell contract, packaging, Master Driver, CD Ripper, Spectral Viewer,
  guide hygiene, guide resolution): 442 passed. `ruff check` and
  `ruff format --check` clean; bare `mypy .` 633 files clean; bandit 0 High /
  0 Medium; bare `pytest` 14,497 passed, 2 skipped, 35 deselected, coverage
  90.02%. Both skips are platform guards that predate this work (symlink
  creation, a Unix-only permission check); none was added or relaxed here.
- **The warning stands.** Neither the version nor a release was cut here. At
  the time of this phase Phase 4 was open, and the sentence now named a route
  that exists, which is what the warning asked for. Phase 4 closed later the
  same day (see its delivery section and the sign-off).

## Phase 4 delivery (2026-12-11)

### Item 4.1 - the wording check and the ten longest definitions

The eight seed entries were read against D7 (British spelling only, one note at
the top) and D11 (`version: auto`). D7 and D11 hold: every spelling is British,
the single `Spelling.` note is the only note above the table, and the front
matter carries `version: auto`. Two entries failed the plain-English rules and
were rewritten:

| Entry | What failed | The fix |
|---|---|---|
| `gain` | The second sentence only restated the first, and the first used the passive "a sound is made". | "How much the tool turns a sound up or down. A higher gain makes the sound louder and a lower gain makes it quieter." - active voice, one idea per sentence, and the second sentence now says something the first does not. |
| `replay gain` | The second sentence carried two ideas ("play at a similar loudness" and "leaves the sound itself alone"), and its first sentence ran to 24 words. | "...It makes every track play at a similar loudness without changing the sound." - one idea, 18 words, and "without changing the sound" keeps the point the old sentence made. |

The other six passed unchanged: `BPM`, `clipping`, `LUFS`, `normalisation`,
`spectral repair` and `stem`. `spectral repair` keeps the D10 shape, the idea
first and then the tool's sentence. The machine checks in
`tests/test_glossary.py` pass on the rewritten table, and `Glossary.docx` was
re-rendered.

**The ten longest definitions.** The list holds eight entries, so all eight are
recorded and the plan's "ten" cannot be met until the next slice adds terms.
Counts are whole-definition words, the longest sentence, and sentences (floor 25
words a sentence, 2 sentences):

| Entry | Words | Longest sentence | Sentences |
|---|---|---|---|
| stem | 32 | 20 | 2 |
| replay gain | 32 | 19 | 2 |
| spectral repair | 30 | 21 | 2 |
| LUFS (loudness units, full scale) | 27 | 14 | 2 |
| clipping | 26 | 14 | 2 |
| normalisation | 26 | 13 | 2 |
| gain | 24 | 14 | 2 |
| BPM (beats per minute) | 16 | 11 | 2 |

Mean 26.6 words an entry; the heaviest sentence is `spectral repair`'s 21, four
under the limit. `stem` and `replay gain` are joint longest at 32 words and are
the two a reader should sample first.

**Superseded count (2026-12-11, later the same day).** The first ten-term slice
landed: the list now holds eighteen entries and the floor is eighteen. The
table above records the sign-off state it was measured in; after the sense
check below, the slice's longest entry is `cue sheet` (33 words, longest
sentence 22).

### Item 4.2 - the human wording check (done)

D12 asked for one reader with no audio experience, ten definitions, and Terry's
own pass over the list. The list holds eight entries, so the reader read the
whole list:

- **Reader:** Sandra, Terry's wife, who has no audio experience. She read the
  definitions and Terry reported that they look good.
- **Terry's pass:** Terry read all the definitions himself and is satisfied with
  them.

The result is a sign-off, not a list of rewrites: nothing changed after the two
rewrites in item 4.1. Neither reader wrote down a restatement in their own
words, so the plan records Terry's report as it was given and does not invent
one.

### Sign-off (2026-12-11)

- **Definitions:** signed off by Terry after Sandra's read. The eight entries
  stand as shipped in item 4.1's rewrite.
- **The Help controls:** Terry checked the new Help > Glossary controls on
  screen, in the Master Driver and the tool windows, and reported that they
  appear to work fine. That is the visual check the earlier turns could not do.
- **What that check covers:** a source run. The installed copy was checked
  separately, after the sign-off (below).

### Installed-copy check (2026-12-11, after the sign-off)

The installer was rebuilt on version 3.3.1 and installed silently into
`%LOCALAPPDATA%\Temp\aspro-install`. Results:

- the build staged the glossary and `Assert-PayloadIsExactlyRequired` passed
  (`[OK] Payload matches the requirement list`);
- the installed copy carries
  `documentation\user_guides\reference\Glossary.docx`, byte-identical to the
  repository copy (36,589 bytes, SHA-256 `a9056bdb...` at the time, with the
  eight seed terms);
- driven under the installed runtime, the module loads from the install folder
  and `suite_root()` resolves to it;
- the CD Ripper window's Glossary button opens that installed file, and the
  Master Driver's Help menu lists `Glossary` and opens the same file;
- the check patched `os.startfile`, so no document viewer was launched. It is a
  headless drive of the installed copy, not a person looking at the installed
  windows. Terry's on-screen check remains the one for appearance.
- The staging tree `packaging\build` (591 MB) was deleted after the build, as
  the repository rules require.

**Slice 5 (2026-12-11, 20:06).** The list grew by ten: album, artist, attack,
beat, click, crossfade, fade, hiss, hum and transient. Each was counted in the
guide sources first (album 27 guides, artist 16, click 34, fade 5, hum 6,
hiss 3, crossfade 3, attack 4, beat 4, transient 5) and then written to the
sense the guides print: the album and artist tags, the Refinery's Attack
control and the hits it holds down, the beat BPM Analyzer tracks, the clicks
Pop & Click Remover repairs, the Audio Joiner's equal-power crossfade, the
Refinery's fade-in and fade-out, the hiss its noise profile measures, the 50 and
60 Hz mains hum its Hum Removal stage notches out, and the transients Spectral
Viewer shows as vertical smears. The first draft put artist, attack and beat
before `bit depth`; the table lock refused it and they now sit after
`album art`. `MINIMUM_ENTRIES` is 48 and `Glossary.docx` was re-rendered at
39,059 bytes; `--check` reports 35 current.

**Added after slice 8 (2026-12-12, 12:05).** `surround` and `Nyquist` closed
the last two audio words with one printed sense: the channel layout above
stereo that Channel Tools folds into stereo, and the frequency limit at half
the sample rate where the Refinery refuses a band. `MINIMUM_ENTRIES` is 87 and
`Glossary.docx` was re-rendered at 42,219 bytes; `--check` reports 35 current.

**Slice 8 (2026-12-12, 11:38).** A count of the guide prose, with the Glossary's
own terms and code spans removed, listed the words the guides print most often
without an entry. Sixteen rows were added: AIFF, artwork, band, ceiling, dBFS,
format, M4A with MP4, OGG, Opus, pitch, recording, reduction, signal, stage,
stream and trim. M4A and MP4 share one row because the guides name one tag
mechanism for both; OGG and Opus do not, because the guides list them as two
formats with two extensions. Artwork points at `album art`, which already
explains the picture. `MINIMUM_ENTRIES` is 85 and `Glossary.docx` was re-rendered
at 42,089 bytes; `--check` reports 35 current. Each new entry stays inside the
two-sentence, 25-word rule.

**Slice 7 (2026-12-12, 10:05).** The list grew by ten: album artist, container,
duplicate, duration, kHz, lyrics, octave, ratio, release and rip. Each was
counted in the guide sources first (duration 15 guides, album artist 12,
container 11, kHz 7, release 7, rip 7, duplicate 6, lyrics 5, octave 5, ratio 3)
and then written to the sense the guides print: the album artist the File
Reorganizer and Album Art Synchronizer select, the container Audio Joiner
compares and the artwork tools read, the duplicate the Duplicate Finder groups
by sound, the duration a scan reports, the 22.05 kHz analysis rate BPM Analyzer
uses, the lyrics Lyrics Manager embeds or reads from a `.lrc` sidecar, the
octave readings BPM Analyzer's range chooses between, the Refinery's compressor
Ratio and Release controls, and the rip the CD Ripper makes. `MINIMUM_ENTRIES`
is 68 and `Glossary.docx` was re-rendered at 41,098 bytes; `--check` reports 35
current. The new entries run from 21 to 33 words; `duplicate` and `rip` are
longest and their longest sentences are 19 words, under the limit.

**Slice 6 (2026-12-12, 09:00).** The list grew by ten: dynamics, FLAC, level,
loudness, MP3, playlist, sample, sidecar, title and WAV. Each was counted in the
guide sources first (title 34 guides, FLAC 30, WAV 30, sample 29, MP3 28,
level 25, loudness 9, playlist 7, sidecar 4, dynamics 3) and then written to the
sense the guides print: the Refinery's Dynamics stage, the .flac, .mp3 and .wav
extensions the tag, artwork and duplicate tools scan, the measured level a Dry
Run reports and the level a gain control changes, the loudness the normaliser
targets, the samples a sample rate counts, the `.lrc` sidecar the lyrics fetch
reads, the ASX playlist the Duplicate Finder writes and the Playlist loudness
target, the title tag the grids show, and the WAV and FLAC files that hold the
sound without loss. `MINIMUM_ENTRIES` is 58 and `Glossary.docx` was re-rendered
at 40,530 bytes; `--check` reports 35 current. The new entries run from 20 to 37
words; `sidecar` is longest and its longest sentence is 21 words, four under
the limit.

**Rebuilt after slice 4 (2026-12-11, 19:26).** The installer was built again and
installed silently into `%LOCALAPPDATA%\Temp\aspro-install4`. Its
`Glossary.docx` is 38,498 bytes, SHA-256 `3b2bb0bced30e38a...`, byte-identical
to the repository copy, and its A-to-Z table reads back with 38 entries, from
`album art` to `waveform`. Under the installed runtime, the CD Ripper's Glossary
button and the Master Driver's Help > Glossary both open that installed file,
and the file the button opens carries all ten slice-4 words. The Start Menu
shortcut points at the new folder's `runtime\pythonw.exe`; started that way the
Master Driver logged `=== master_driver started ===` with no `CRITICAL` line.
Started by the machine's Python 3.15.2, the same copy showed the Start Menu
notice and exited 1 without importing numpy, so the new check ships with this
build. The other four routes were then driven the same way on 2026-12-11: the
shared shell's Glossary button (checked on BPM Analyzer), and the Glossary
buttons in the Spectral Repair, Spectral Viewer and Undo Tag Edits windows, each
opened the installed page, and that file reads back with 38 entries. The shell
sweep then covered all 28 shipped `SuiteApp` windows - the 22 in the contract's
`MIGRATED` table plus the six single-tab windows that do not appear there
(Artwork Extractor, Audio Joiner, CUE Sheet Generator, Channel Tools, Pitch /
Time, Track Splitter). Each was built headlessly on the installed code and its
Glossary button pressed; all 28 opened the installed page, none warned, and no
window differed. `packaging\build` was deleted after the build, and the older temp
install was removed.

**Rebuilt after slice 3 (2026-12-11, later).** The installer was built again
and installed silently into `%LOCALAPPDATA%\Temp\aspro-install2`. The installed
`documentation\user_guides\reference\Glossary.docx` is 37,881 bytes, SHA-256
`2f9e014f69e569ab...`, byte-identical to the repository copy. Read back from the
installed docx, its A-to-Z table holds all 28 entries, from `album art` to
`track`. Driven under the installed runtime, the CD Ripper's Glossary button
opens that installed file, and the file the button opens carries the ten new
words. The build's `Assert-PayloadIsExactlyRequired` passed, and
`packaging\build` was deleted again after the build.

**Launch check (2026-12-11, 15:37).** Started the way the Start Menu starts it
(`runtime\pythonw.exe Master_Driver.pyw`), the Master Driver logged
`=== master_driver started ===` and loaded its plugin and settings files, with
no `CRITICAL` line. Double-clicking `Master_Driver.pyw` in Explorer does not use
the bundled runtime: Windows ran it with the machine's Python 3.15, which has no
numpy, and the log showed `ModuleNotFoundError: No module named 'numpy'`. The
installer is not at fault; the file association picks the interpreter. The
Start Menu group is the correct route, and `packaging\BUILD_INSTALLER.md` now
records this trap under troubleshooting.

**Follow-up defect (2026-12-11): the wrong launch was silent.** The traceback
above reached a log, not the reader. `venv_bootstrap.refuse_installed_launch`
now runs inside `ensure_venv_interpreter`, which every launcher calls first: in
a folder that carries `runtime`, an interpreter outside it gets a short notice
that names the Start Menu group and says not to open the `.pyw` files, then the
launch exits 1. The change is one shared module plus its tests, so no launcher
file changed. The notice was checked against a mocked dialog only; nobody has
clicked the real one yet.

Checked against the installed copy, with the machine's Python 3.15.2 running
`Master_Driver.pyw` from `%LOCALAPPDATA%\Temp\aspro-install3`: the launch stopped
with exit code 1, the notice function was called with the title
`AudioSuite-Pro`, and numpy was never imported. Started by
`runtime\pythonw.exe`, the same copy logged `=== master_driver started ===` with
no `CRITICAL` line, so the check does not block the correct launch. The Tk
dialog itself was replaced by a recorder in that run; it has not been seen on
screen.

The gate run for this change failed two tests. One was expected: a changed code
file needs a `Changed in 3.3.1` note, so both files got one. The other was a
lock that depended on the current directory: `tests/test_auto_end.py` scanned
`Path(".")`, and a test that left the process in a temporary folder made it
read that folder's fixtures, including a non-UTF-8 file. Its walk now starts at
the repository root and reads each file through its coding declaration. That
fix was made in this change, not deferred. The `Changed in 3.3.1` note budget
then failed by three lines, as designed: the new notes are wanted, and
`python utilities/changed_in_budget.py --record` raised the baseline to 3,344.

### Item 4.3 - the gate

Run on this change, on 2026-12-11:

- `python -m compileall -q -f .` - clean;
- `ruff check .` and `ruff format --check .` - clean, 1,210 files formatted;
- bare `mypy .` - no issues in 633 source files;
- bandit - 0 High, 0 Medium, 0 Low, 0 skipped;
- `utilities/build_user_guides.py --check` - 35 guide artefacts current;
- bare `pytest` - 14,497 passed, 2 skipped, 35 deselected, coverage 90.02%.

Both skips are platform guards that predate this work (symlink creation, a
Unix-only permission check); none was added or relaxed.

### Item 4.4 - the records

`TECHNICAL_CHANGELOG.md` records the two rewrites and the sign-off.
`CHANGELOG.md`'s user-facing bullet needs no change: it describes the page, and
the page still does what the bullet says. No `.py` file changed, so the
changed-in budget is unchanged at 3,341 note lines and `--check` is `[OK]`.

## Decision log

| Date | Item | Decision | Evidence |
|---|---|---|---|
| 2026-12-11 | Scope | Plan only. This session read the tree and wrote this file. No code, guide or document was changed, and nothing was committed. | `git status` shows this file as the only new path. |
| 2026-12-11 | Answer | One master glossary, a pointer in every guide, one route in the app (D1). | 34 rendered documents, no cross-guide lock, the renderer's small dialect, and an installer that ships one guide tree. |
| 2026-12-11 | Numbers | 43 Markdown files under `documentation/`, 34 rendered sources, 35 Word artefacts, 33 shipped guides. | `find` counts and `build_user_guides.py::guide_sources`; the 3.3.1 plan recorded "34 artefacts current". |
| 2026-12-11 | Constraint | The Word renderer has no hyperlink syntax, so the pointer is prose naming a route, not a link. | `utilities/build_user_guides.py` dialect list. |
| 2026-12-11 | Constraint | `open_help` resolves tool guides only, so a suite-level page needs its own route. | `platform_utils.open_help`, `guide_to_program`. |
| 2026-12-11 | D1-D12 | Terry accepted every recommendation in this plan, including D2 (the file sits in `reference/`), D3 (it ships), D6 (eight seed terms first), D7 (British only) and D10 (one entry for Spectral Repair). | Terry's message of 2026-12-11. |
| 2026-12-11 | Phase 1 | Built as written. The count floor starts at eight (`MINIMUM_ENTRIES`), and each slice raises it with the terms it adds. | `tests/test_glossary.py`, `documentation/user_guides/reference/Glossary.md`. |
| 2026-12-11 | Phase 1 records | The technical changelog carries Phase 1. The user-facing bullet moves to Phase 3, because until then nothing in the product opens the page. | `TECHNICAL_CHANGELOG.md`, `[Unreleased] > ### Added`. |
| 2026-12-11 | Phase 2 wording | The pointer is Terry's sentence, verbatim: no editing pass on it. | Terry's message of 2026-12-11. |
| 2026-12-11 | Phase 2 seed entries | "clipping" keeps "the loudest parts are cut off flat" and "LUFS" keeps "how loud a piece of music sounds to a person"; the number detail waits for a later slice. | Terry's answer of 2026-12-11. |
| 2026-12-11 | Phase 2 placement | First body paragraph of every guide, after the front matter, because that is where a reader starts and it needs no per-guide judgement. | `documentation/user_guides/**/*.md`, `tests/test_glossary.py::TestThePointer`. |
| 2026-12-11 | Phase 2 records | The user-facing bullet now exists, because guides users read carry the sentence; the route it names arrives in Phase 3. | `CHANGELOG.md`, `[Unreleased] > ### Added`. |
| 2026-12-11 | D4 | Terry chose the wider form: a Glossary control in **every** window that has Help, not only the hub, because a reader of a per-tool guide is often in that tool's window. Where a window has Help but no Quick Help, the control sits beside Help. | `suite_app.py`, `master_driver/app.py`, `cd_ripper/app.py`, `spectral_repair/app.py`, `spectral_viewer/app.py`, `undo_gui.py`. |
| 2026-12-11 | Phase 3 route | The glossary is not added to `guide_to_program`. One explicit branch in `open_help` keeps that map's meaning (one tool, one folder) and keeps the unknown-name warning for everything else. | `platform_utils.open_help`, `tests/test_guide_resolution.py`. |
| 2026-12-11 | Phase 3 payload | The guide glob became a two-line list rather than a wider tree pattern, so the CLI reference and the suite-overview documents stay out of the installed copy. | `build_installer.ps1`, `tests/test_packaging.py`. |
| 2026-12-11 | Phase 4.1 | Two of the eight entries failed the plain-English rules and were rewritten; six stand. The list holds eight entries, so the "ten longest" sample is recorded as all eight, and the sample cannot reach ten until a slice adds terms. | `Glossary.md`, `Glossary.docx`. |
| 2026-12-11 | Phase 4.2 | Opened: no reader was named yet, so no restatement result was recorded. | this plan, item 4.2. |
| 2026-12-11 | Slice 3 | Ten more terms, each written to the sense its guide prints and checked against it: bit depth (the 16/24 slider), channels (mono and stereo), codec (the quality menu), disc ID (from the TOC), EQ (the Refinery's Parametric EQ stage), fingerprint (matching across formats), genre (the album value), lossy (the refused conversions), silence (the detection settings) and track (the track number). `MINIMUM_ENTRIES` 18 to 28. The first `codec` wording counted formats, which `tests/test_guide_claims.py` reads as a product claim, so it no longer gives a number. | `Glossary.md`, `Glossary.docx`, `tests/test_glossary.py`. |
| 2026-12-11 | Slice 2 sense check | All ten entries were read against the guides that print the word, and all ten were reworded to the sense the reader meets there rather than a textbook one: `key` is now `key (in music)` because two guides also use "key" for an API key, `dry run` names Live Update, `album art` covers the separate `folder.jpg` picture, `metadata` covers the file-level details as well as the tags, and the rest gained the concrete number or file name their guide shows. | `Glossary.md`, `Glossary.docx`, `TECHNICAL_CHANGELOG.md`. |
| 2026-12-11 | Slice 2 | Ten terms added, all already printed by the guides: album art, bitrate, cue sheet, dry run, key, lossless, metadata, sample rate, tag, tempo. `MINIMUM_ENTRIES` 8 to 18. This is a new-feature slice on the signed-off list, so it is recorded here rather than reopened as a Phase 4 defect. | `Glossary.md`, `Glossary.docx`, `tests/test_glossary.py`. |
| 2026-12-11 | Phase 4.2 / D12 closed | Sandra, Terry's wife, with no audio experience, read the definitions; Terry made his own pass and is satisfied. Terry also checked the new Help > Glossary controls on screen and reports they work. Item 4.2 and D12 are closed; the installer rebuild stays outside this plan. | Terry's message of 2026-12-11. |
| 2026-12-11 | Phase 3 tests | The shell, the Master Driver, the CD Ripper and the Spectral Viewer are driven for real; Spectral Repair and Undo Tag Edits are held by the wiring lock, because neither suite builds its window. Recorded so the gap is visible rather than implied. | `tests/test_glossary_route.py::TestTheWiring`. |
| 2026-12-11 | Slice 4 | Ten more terms, each written to the sense its guide prints and checked against it: compressor and limiter (the Refinery's Dynamics chain), dB (gate threshold, true-peak ceiling), dither (the converter's depth cut), frequency (50/60 Hz hum, EQ centre), noise (the profile and its floor), peak (true peak), spectrogram (Spectral Viewer), threshold (Dynamics) and waveform (the flat top Restoration reads). One entry answers for a unit or a pair, so `dB (decibels)`, `frequency (Hz)` and `peak (true peak)` each cover both words a definition may use. `MINIMUM_ENTRIES` 28 to 38. List now 38. | `Glossary.md`, `Glossary.docx`, `tests/test_glossary.py`. |
| 2026-12-12 | Slices 5 to 8 and the merged changelog | The decision log table stopped at Slice 4 while four more slices followed; they are recorded under their own headings above, and the glossary now holds 87 entries. The user changelog carries one entry for the whole list instead of eight. | this plan, "Slice 5" to "Added after slice 8"; `CHANGELOG.md` |
| 2026-12-12 | Review checklist | The 79-entry checklist now lives in this plan, not only in `%TEMP%`, so a temp-folder cleanup cannot lose it. | this plan, "Review checklist for the 79 entries". |

## Review checklist for the 79 entries

This is the reading task behind open question 3. It covers the 79 entries
added after the 2026-12-11 review, which no person has read yet. The rules and
the product-text lock pass; only a reader can say whether a definition is
plain.

- **Who reads it:** Terry or Sandra. Sandra is the better test, because she
  has no audio experience.
- **What to read:** `documentation/user_guides/reference/Glossary.docx`. Read
  the first page first, so the purpose of the list is clear.
- **How long:** about 25 minutes, at three words a minute.

### Steps

1. Open the Word file and read the first page.
2. Read one definition at a time, in the order of the list below.
3. Ask one question: would a person new to audio understand this in one read?
4. Say the meaning back in your own words. If you cannot, mark the word.
5. If a definition names a tool or a window, check that the tool really does it.
6. Mark the word `[x]` when it is clear, and `[?]` when it is unclear or
   untrue.
7. For each `[?]`, write the word and what confused you at the end of the list.
8. Leave `Glossary.md` and the Word file as they are. A rewrite is a separate
   change, recorded below.

### The 79 words

```
[ ] AIFF
[ ] album
[ ] album art
[ ] album artist
[ ] artist
[ ] artwork
[ ] attack
[ ] band
[ ] beat
[ ] bit depth
[ ] bitrate
[ ] ceiling
[ ] channels (mono and stereo)
[ ] click
[ ] codec
[ ] compressor
[ ] container
[ ] crossfade
[ ] cue sheet
[ ] dB (decibels)
[ ] dBFS (decibels full scale)
[ ] disc ID
[ ] dither
[ ] dry run
[ ] duplicate
[ ] duration
[ ] dynamics
[ ] EQ (parametric EQ)
[ ] fade
[ ] fingerprint
[ ] FLAC
[ ] format
[ ] frequency (Hz)
[ ] genre
[ ] hiss
[ ] hum
[ ] key (in music)
[ ] kHz (kilohertz)
[ ] level
[ ] limiter
[ ] lossless
[ ] lossy
[ ] loudness
[ ] lyrics
[ ] M4A (MP4)
[ ] metadata
[ ] MP3
[ ] noise
[ ] Nyquist
[ ] octave
[ ] OGG
[ ] Opus
[ ] peak (true peak)
[ ] pitch
[ ] playlist
[ ] ratio
[ ] recording
[ ] reduction
[ ] release
[ ] release group
[ ] rip (ripping)
[ ] sample
[ ] sample rate
[ ] sidecar
[ ] signal
[ ] silence
[ ] spectrogram
[ ] stage
[ ] stream
[ ] surround
[ ] tag
[ ] tempo
[ ] threshold
[ ] title
[ ] track
[ ] transient
[ ] trim
[ ] WAV
[ ] waveform
```

Words that need work (word, then what confused the reader):

1.
2.
3.
4.
5.

### Recording the answer

Record the result in the decision log above, even when nothing changes:

- Nothing to rewrite: `| 2026-12-12 | Phase 4.2 / the 79 entries | Terry and
  Sandra read all 79 entries added after the 2026-12-11 review and restated
  each one. No definition needed a rewrite. | Glossary.docx |`
- Words to rewrite, named: `| 2026-12-12 | Phase 4.2 / the 79 entries | Terry
  and Sandra read all 79 entries; 4 were unclear and are rewritten (gain,
  ratio, stage, trim). The other 75 stand. | Glossary.docx |`

A rewrite edits `Glossary.md` inside the two-sentence, 25-word rule, re-renders
`Glossary.docx`, and keeps `build_user_guides.py --check` and
`tests/test_glossary.py` green. Then close open question 3 below.

## Open questions for Terry

1. D1 to D12 above, in that order of weight: D1, D2 and D3 decide the shape; the
   rest decide the finish.
2. The pointer sentence (item 2.1) is Terry's words, not the plan's. The plan
   can draft it, but a beginner-facing sentence should not be invented by a
   reviewer.
3. The 79 entries added after the 2026-12-11 review have had no person read
   them. The rules and the product-text lock pass, but only a reader can say
   whether a definition is plain. The checklist and the 79 words to tick are in
   this plan under "Review checklist for the 79 entries", and the text is
   `Glossary.docx`.
4. Whether the two "not built yet" guides in the tree (the logging guide and the
   presentation, both generator-backed) also gain a pointer. The recommendation
   is no: neither is a user guide, and the presentation is a walkthrough.
