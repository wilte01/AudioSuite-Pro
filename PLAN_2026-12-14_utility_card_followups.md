# PLAN_2026-12-14 — Utility card follow-ups

Status: **Done — released in 3.5.0.** Written on 2026-12-14 from the card
review that shipped in 3.4.0. All twelve items were built in `9a0c8d9`; the
release cut is recorded in the decision log.
Owner: Terry. Reviewer: Buffy.

## Why this plan exists

The 3.3.1 cycle made each utility card carry the settings of its own window
(commit `596a6a5`). The next change fixed four cards that still launched a batch
the window would refuse (commit `82c2e66`). Each gap was found by reading one
card at a time. The list below is what the same reading found and did not fix,
plus the gap that let the class of defect come back.

## Ground rules

1. Shared implementation first. A card imports the tool's own set. A second copy
   is a defect.
2. A card and its window send the same settings. A batch refuses what the window
   refuses.
3. Every item lands with a test that fails on the tree before the change.
4. The gate runs before "done". A changed `.py` file carries a
   `Changed in <version>` note. The guides and both changelogs follow any
   user-facing change.

## Items, highest value first

### 1. Save card settings between sessions

**Problem.** `audio_suite_shared/suite_config.py` saves only the last folder,
the palette, the theme mode and the font sizes. It saves no card setting. Every
card starts at its default each launch, while each tool window keeps its own
settings.

**Why it matters.** A user who runs the same batch each week types the same
values each week. This is the largest daily cost of the whole card set.

**Done when.** Every card variable the batch reads is saved and restored, with
one test that sets values, saves, builds a fresh state and reads them back. The
config file stays one file, and a missing key still falls back to the default.

**Size.** Medium.

### 2. Make "required" one shared control, and say which field is missing

**Problem.** Three builders return an empty list for a missing value, and three
cards hand-write a red line. The line stays red after the field is filled. The
"Settings Required" dialog names only the module, so the user must open each
card and look.

**Why it matters.** The dialog is the last thing a user sees before a blocked
run. It should name the exact field, as the card does.

**Done when.** One shared helper draws the required caption and clears or hides
it when the field is filled. A builder reports its reason with the empty list,
and `master_driver/tool_launcher.py` prints one line per blocked step, naming
the tool and the field.

**Size.** Medium.

### 3. Add a sweep test: every tool option is on its card, or declared not offered

**Problem.** Each parity test covers one tool. Nothing checks that a new option
in a tool's parser reaches its card.

**Why it matters.** This wave found the gaps one at a time. A sweep stops the
next gap before a user finds it, and the per-tool tests show the pattern.

**Done when.** One test walks every utility tool's parser options, maps each to
a card control or to a declared "not offered" entry with a reason, and fails on
an unlisted option. The declared list is asserted non-empty per tool, so a tool
cannot pass by declaring nothing.

**Size.** Medium to large.

### 4. Fix the two cards that update a dependent control only on the widget event

**Problem.** The Converter's Bit Depth greying and the CD Ripper's quality list
follow `<<ComboboxSelected>>` only. A pre-filled format leaves the wrong state.
The Converter also changes a chosen bit depth to "auto" with no message.

**Why it matters.** This is the defect just fixed on the Duplicate Finder card.
The same trap remains in two more cards, and a pre-fill route exists for both.

**Done when.** Both controls move to a write trace on the format variable, and a
test sets the variable with no event and asserts the new state. The CD Ripper
row also stops rebuilding its widgets on every change. The Converter says when
it changes a depth the format cannot carry.

**Size.** Small to medium.

### 5. Remove the private copies of tool sets from the cards

**Problem.** These are copies, not imports: the Track Splitter boundary list
(`track_splitter/core/models.py`), the CD Ripper format list, the Converter
quality list, the Tempo scheme names and the Spectral Viewer FFT and dB bounds.

**Why it matters.** The project rule says one implementation. Each copy will
drift. The Converter quality list already exists three times inside its own tool.

**Done when.** Each card imports the tool's set, the tool exports the one it
lacks, and a test asserts the card offers exactly that set.

**Size.** Small.

### 6. Make `add_folder_row` return its caption

**Problem.** The Duplicate Finder card finds the row's caption by searching the
row's child labels.

**Why it matters.** A change to the shared row breaks the card with no error.

**Done when.** `master_driver/ui/cards/_card_base.py` returns the caption with
the entry and the Browse button, and both callers use the return value.

**Size.** Small.

### 7. Show the step number and a ready or blocked mark on each card

**Problem.** The tab's order is the run order, but no card says so. A card that
will block the batch looks the same as one that will run.

**Why it matters.** A user can read the batch before the launch instead of
meeting a dialog after it.

**Done when.** Each card header shows its step number and a mark that follows
the builder's own answer. A test turns a required field on and off and reads the
mark.

**Size.** Small.

### 8. Show the batch order and explain it, or let the user reorder

**Problem.** Steps depend on each other: a converter writes files that Library
Statistics then scans, and a tag update changes the names the Reorganizer
patterns see.

**Why it matters.** A user who expects one order and gets another gets the wrong
result without an error.

**Done when.** Either each card carries one sentence on its place in the run, or
the Utilities tab can move a step and the batch follows. The chosen form needs a
test, and the run report names the order used.

**Size.** Large for reordering.

### 9. Run the Spectral Viewer's export path in a batch

**Problem.** The card says a batch opens the window on the folder's first file.
The window then needs a click for each image.

**Why it matters.** This is the last card that stops a batch with a window. The
tool already has an export path that writes a whole folder.

**Done when.** A batch with an export folder calls the tool's export path and
writes one image per file, and a batch with no folder keeps the window. A test
drives the args and reads the written files.

**Size.** Medium.

### 10. Check typed card numbers before the launch

**Problem.** The Spectral Viewer time and frequency fields and the Track
Splitter naming field accept any text. The tool refuses a bad value later, in a
window.

**Why it matters.** The batch should report the step as unconfigured, as it now
does for a blank folder.

**Done when.** The card checks each typed value against the tool's own bound and
the builder returns the reason for a bad one. A test covers the low and high
edges.

**Size.** Small.

### 11. Check the new red captions in the dark theme

**Problem.** `COLOR_ERROR` on `BG_WHITE` was chosen for the light look. The suite
has a dark palette and a contrast test.

**Why it matters.** A required line that is hard to read fails at its one job.

**Done when.** `tests/test_theme_contrast.py` covers the required captions under
both palettes, and the colours change if either pair fails.

**Size.** Small.

### 12. Use the shared wrapping caption for the new required lines

**Problem.** The File Reorganizer and Tag Field Updater lines use a fixed
`wraplength=460`. `add_wrapping_caption` wraps at the card's real width, and an
open card spans both columns.

**Why it matters.** A fixed width wraps early in the wide layout.

**Done when.** Both lines use the shared helper, and a test reads the wrap width
after a resize.

**Size.** Small.

## Decision log

| ID | Date | Decision | Evidence |
|---|---|---|---|
| 3.5.0 cut | 2026-12-15 | The twelve items ship as 3.5.0 with the user-experience fixes. `utilities/release.py 3.5.0` bumped `pyproject.toml`, re-locked `uv.lock`, promoted both changelogs, regenerated the nine version-labelled guides and passed the gate: 14,738 passed, 2 skipped, 35 deselected, coverage 90.25%. | `pyproject.toml`, `uv.lock`, `CHANGELOG.md`, `TECHNICAL_CHANGELOG.md`, guide `.docx` files |
| Glossary lock | 2026-12-15 | The cut exposed the count lock again: it read only `[Unreleased]` and the newest release, and 3.5.0 carries no glossary bullet. It now checks the newest count statement in the changelog; `TestChangelogCount` covers the cut's shape, and the note budget is re-recorded at 3663 lines across 39 versions. | `tests/test_glossary.py`, `tests/data/changed_in_baseline.json` |

## Not in this plan

Adding a new utility tool, a new card design, or a change to the batch runner
itself. Each needs its own plan and its own approval.
