# AudioSuite-Pro — Master Driver and Standalone Parameter Consistency Audit

**Date:** 2026-12-26
**HEAD audited:** `559c9e5` ("build(release): build the 4.0.0 installer and record it in the
changelogs")
**Scope:** every first-party tool that has both a standalone user interface and a Master
Driver card or embedded tab. This covers 32 tool cards (31 batch cards plus the on-demand
Undo Tag Edits card) and the Audio Refinery tab that embeds the refinery's own Setup tab.
The palette, theme and typography cards are appearance settings, not tool parameters, and
are excluded, as are third-party plugin cards.
**Status:** audit only. No product code, tests, guides, configuration or changelogs were
changed. This file is the only addition to the working tree.

**Contents:** [§0 verdict](#0-verdict-at-a-glance) · [§1 method](#1-method-and-limits) ·
[§2 summary matrix](#2-summary-matrix) · [§3 proposed reference standard](#3-proposed-reference-standard) ·
[§4 ENRICH tab](#4-enrich-tab) · [§5 UTILITIES tab](#5-utilities-tab) ·
[§6 UNDO and REFINE tabs](#6-undo-and-refine-tabs) · [§7 cross-cutting causes](#7-cross-cutting-causes) ·
[§8 follow-up shape](#8-follow-up-shape)

---

## 0. Verdict at a glance

The concern is confirmed. The Channel Tools example is real and is not an isolated case.
Its Master Driver card and its standalone Setup tab disagree on label names, field layout
and option wording:

- the window says **Operation:** and lists user-facing rule names such as
  `Mono, arithmetic mean (0.5 x (L + R))`; the card says **Channel rule:** and lists the raw
  ids `mono_mean`, `mono_minus3db`, ...
- the window labels its width slider **Width (percent)**; the card says
  **Width % (stereo width):**
- the window gives **Dual-mono source:** (`Left`, `Right`) and **Invert target:**
  (`Both sides`, `Left only`, `Right only`) two labelled rows; the card puts both comboboxes
  on one row under **Source / invert side:** and shows the raw values `left`, `right`,
  `both` in a different order.

Across the 33 comparable surfaces, **29 show at least one static difference** in parameter
name, position, input value or presence. Only four surfaces have no static parameter
difference: **Genre Sync**, **Tempo Analyzer**, **ASX Playlist Extractor** and **Undo Tag
Edits** (the last has no parameters on either surface). Separately, both surfaces persist
their settings independently, so a control that matches statically can still open at a
different saved value after use (§2.1); that class is recorded separately and is not
counted in the 29.

### Top findings

| # | Finding | Class | Tools affected (not exhaustive) |
|---|---|---|---|
| 1 | **Cards show raw internal ids where the window shows user-facing choice labels.** The same setting reads as a friendly choice in the window and as a CLI token on the card. | VALUE | Channel Tools, Track Splitter, File Reorganizer, CD Ripper, Album Art Normalizer |
| 2 | **Controls exist on only one surface.** Gaps range from single switches to a whole parameter set. | PRESENCE | Tag Editor (every parameter), Audio Fingerprinter (five controls), Audio Refinery (three stage-mode selectors), CD Ripper (drive, metadata and Discogs panels), Metadata Scrubber (custom-tag list), ReplayGain (lossless MP3 switch), Restoration (managed stage list), Spectral Repair (Regions), Spectral Viewer (export folder, card only), Waveform Editor (card-only fields and window-only edit controls) |
| 3 | **Option lists, defaults or input widgets disagree.** Some are deliberate (the converter's `ask` overwrite rule is GUI-only) but most are drift. | VALUE | Music Format Converter, Audio Fingerprinter, Lyrics Manager, Channel Tools, BPM Analyzer, Key Detector, Mood Analyzer, Track Splitter, Stem Separator, Tag Field Updater, Restoration |
| 4 | **Labels drift in wording, capitalisation or punctuation.** Most tools have at least one parameter whose word differs between the two surfaces; Spectral Viewer has two fields that differ only by a colon. | NAME | 26 of the 33 surfaces |
| 5 | **Field order, grouping or row layout differs.** Often a window's group headings or side-by-side rows are flattened into single card rows, or a card splits a combined row into two. | POSITION | Channel Tools, Artwork Extractor, CD Ripper, Music Format Converter, Library Statistics, Spectral Viewer, Duplicate Finder, Restoration, Spectral Repair, File Reorganizer, Tag Field Updater, Stem Separator, Waveform Editor, Audio Refinery |
| 6 | **The shared shell differs by design and is outside the parameter comparison:** the standalone window has a run-control strip, a `Presets:` row and per-control Guide links; the card has a header toggle, a scope row first and one Guide link. It is recorded here so it is not mistaken for parameter drift. | Shell | All tools |

### What is already consistent

- The scan-scope switch is labelled `Include subfolders` on every card and on every
  standalone surface that has one except Artwork Extractor (see §5.2). Several windows
  build the switch inline (Metadata Scrubber, Channel Tools, Audio Refinery, Album Art
  Sync, Artwork Extractor) and the `BaseSetupFrame`-based tabs share the global-options
  row; the wording is the same.
- Numeric ranges, steps and defaults match on almost every shared slider. The main
  exceptions are Audio Fingerprinter (max length step) and Music Format Converter (overwrite
  default and choice list).
- Recent dependency-order work (3.7.0/3.8.0) has already aligned the **logical order** of
  controls on most cards. Most remaining POSITION differences are layout (group boxes,
  combined rows), not reversed sequence.
- The two surfaces already share the underlying value constants in many places
  (`channel_ops.OPERATIONS`, `ART_EMBED_SIZE_CHOICES`, `MODEL_CHOICES`,
  `SAMPLE_RATE_CHOICES`, `BIT_DEPTH_CHOICES`, ...). What is not shared is how those
  constants are **displayed**.
- The static comparison does not count **saved start-up values**: both surfaces persist
  their own settings independently, so a control that matches statically can still open at
  a different value after use (see §2.1).

**In this report** a label is written as the user sees it. The shared slider and choice
helpers on both surfaces append `:` automatically where the code passes a label without
one; that rule is noted once and not repeated per row. Line numbers are from the tree at
`559c9e5`.

---

## 1. Method and limits

### What was done

- Read the Master Driver card module for each of the 32 tool cards and the standalone
  Setup tab (or inline Setup UI) for the matching tool.
- Read the shared row builders (`master_driver/ui/cards/_card_base.py`,
  `audio_suite_shared/ui_rows.py`, `audio_suite_shared/ui_common.py`) to know what each
  helper displays, including auto-appended colons and slider ranges.
- Compared four things for every control: **NAME** (displayed label), **POSITION** (order
  within the parameter list, grouping and row layout), **VALUE** (option labels, option
  order, range, step, default, widget type and sensitive-input masking), and **PRESENCE**
  (a control on one surface only).
- Traced each control to its bound variable and CLI argument to confirm that two different
  labels really mean the same setting, and that two similar labels do not hide different
  settings.
- Spot-checked the highest-impact findings against the source after the group passes
  (Channel Tools, Audio Fingerprinter, Converter, CD Ripper, Library Statistics, Spectral
  Viewer, Tag Field Updater, Stem Separator, Waveform Editor, Restoration, Track Splitter,
  Audio Joiner and the Audio Refinery embed).
- Read the standalone `Presets:` row, run-control strip and Guide links as shared shell
  rather than tool parameters, and excluded them from the difference lists except where a
  card adds or drops one as a parameter (for example the Audio Refinery `SELECT ALL`).

### What was not done

- No GUI was launched and no screenshots were taken. Every label and value is taken from
  the widget-construction code, not from pixels.
- Dynamic lists (the Metadata Scrubber's per-tag checkboxes, the CD Ripper's per-format
  quality options, the saved preset and template lists) were compared from the code that
  generates them, not from a live populated list.
- Third-party plugin cards were not audited.
- No production or test file was modified, so no test suite was run for this change.

---

## 2. Summary matrix

`Y` means at least one static difference of that class exists. "Clean" means no static
parameter difference; shared-shell differences (presets, guides, titles) are not counted,
and saved start-up values are listed separately in §2.1.

### ENRICH tab

| Tool | Card / standalone | NAME | POSITION | VALUE | PRESENCE | Headline |
|---|---|:---:|:---:|:---:|:---:|---|
| Metadata Scrubber | `scrubber_card.py` / `metadata_scrubber/ui/setup_tab.py` | Y | — | — | Y | Lyrics switch worded differently; custom-tag panel missing on card |
| Audio Fingerprinter | `fingerprinter_card.py` / `audio_fingerprinter/ui/setup_tab.py` | Y | — | Y | Y | Seven labels differ; five controls missing on card; length step 1 vs 5 |
| ReplayGain Analyzer | `replaygain_card.py` / `replaygain_analyzer/ui/setup_tab.py` | Y | — | — | Y | `Target LUFS Level` vs `Reference LUFS`; lossless MP3 switch missing on card |
| Album Genre Tagger | `album_genre_card.py` / `album_genre_tagger/ui/setup_tab.py` | Y | — | — | — | `Minimum Coverage (%)` vs `Min. Coverage %:` |
| Genre Sync | `genre_sync_card.py` / `genre_sync/ui/setup_tab.py` | — | — | — | — | Clean static values (no tool parameters); scope is saved independently (§2.1) |
| Album Art Sync | `art_card.py` / `album_art_sync/ui/main_tabs.py` | Y | Y | — | — | Two labels differ; window groups settings in `Configuration` |
| BPM Analyzer | `bpm_card.py` / `bpm_analyzer/ui/setup_tab.py` | Y | — | Y | — | Range label differs; workers Entry vs 1-8 slider |
| Tempo Analyzer | `tempo_card.py` / `tempo_analyzer/ui/setup_tab.py` | — | — | — | — | Clean static values (one scheme combobox, same options and default); saved scheme/scope prefill differs (§2.1) |
| Key Detector | `key_card.py` / `key_detector/ui/setup_tab.py` | Y | — | Y | — | Duration label differs; duration and workers Entry vs sliders |
| Mood Analyzer | `mood_analyzer_card.py` / `mood_analyzer/ui/setup_tab.py` | Y | — | Y | — | Same drift as Key Detector |
| Lyrics Manager | `lyrics_manager_card.py` / `lyrics_manager/ui/setup_tab.py` | Y | — | Y | — | Plain/unsynced checkbox wording; source combobox vs free-text Entry; workers Entry vs slider |

### UTILITIES tab

| Tool | Card / standalone | NAME | POSITION | VALUE | PRESENCE | Headline |
|---|---|:---:|:---:|:---:|:---:|---|
| Album Art Normalizer | `album_art_normalizer_card.py` / `album_art_normalizer/ui/setup_tab.py` | — | — | Y | — | Slider shows `600×600`... in window, `600`... on card |
| Artwork Extractor | `artwork_card.py` / `artwork_extractor/app.py` | Y | Y | — | — | Scope label and position differ (`Also read sub-folders` last vs `Include subfolders` first) |
| ASX Playlist Extractor | `asx_card.py` / `asx_extractor/ui/setup_tab.py` | — | — | — | — | Clean (only the scope switch) |
| CD Ripper | `cd_ripper_card.py` / `cd_ripper/ui/*` | Y | Y | Y | Y | Format/CUE labels differ; lowercase formats; drive, metadata and Discogs panels missing on card; `Tracks (optional)` card only; saved output folder prefill differs |
| Music Format Converter | `converter_card.py` / `music_format_converter/ui/setup_tab.py` | Y | Y | Y | — | Six labels differ; overwrite list lacks `ask`, default `replace` vs `ask` |
| CUE Sheet Generator | `cue_sheet_card.py` / `cue_sheet/app.py` | Y | — | — | — | `Sheet file:` vs `Sheet file (optional):` |
| Channel Tools | `channel_tools_card.py` / `channel_tools/app.py` | Y | Y | Y | — | Four labels differ; raw ids vs friendly rule labels; source/invert combined row |
| Library Statistics | `library_stats_card.py` / `library_stats/app.py` | Y | Y | — | — | `Mode:` vs `Scan Mode:`; export labels add `(optional)`; Camelot wording; group heading |
| Spectral Viewer | `spectral_viewer_card.py` / `spectral_viewer/ui/controls.py` | Y | Y | — | Y | Time window one row vs two; card adds `Export folder (optional)` |
| Duplicate Finder | `duplicate_finder_card.py` / `duplicate_finder/ui/setup_tab.py` | Y | Y | — | — | Similarity and quarantine labels differ; captions above vs beside controls |
| Restoration (Declip) | `restoration_card.py` / `restoration/ui/setup_tab.py` | Y | Y | Y | Y | Eight labels differ; flat sliders vs grouped sections; stage list vs free-text Entry |
| Spectral Repair | `spectral_repair_card.py` / `spectral_repair/ui/setup_tab.py` | Y | Y | — | Y | Time row split into Start/End; Regions list missing on card |
| Tag-Based File Reorganizer | `file_reorganizer_card.py` / `file_reorganizer/app.py` | Y | Y | Y | — | Four labels differ; Copy/Move radio vs raw combobox; tabbed Text vs stacked Entry |
| Tag Editor | `tag_editor_card.py` / `tag_editor/ui/setup_tab.py` | n/a | n/a | n/a | Y | Card has no parameter controls at all |
| Tag Field Updater | `tag_field_updater_card.py` / `tag_field_updater/ui/setup_tab.py` | Y | Y | Y | Y | Four labels differ; rule template first on card, last in window; pattern defaults differ |
| Track Splitter | `track_splitter_card.py` / `track_splitter/app.py` | Y | — | Y | — | Two labels differ; boundary raw ids vs friendly labels |
| Audio Joiner | `audio_joiner_card.py` / `audio_joiner/app.py` | Y | — | Y | Y | Three labels differ; segment Entry vs ordered Listbox |
| Pitch / Time | `pitch_time_card.py` / `pitch_time/app.py` | Y | — | — | — | Radio option text differs |
| Stem Separator | `stem_separator_card.py` / `stem_separator/ui/setup_tab.py` | Y | Y | Y | — | Three labels differ (plus leading spaces); groups flattened; saved output folder prefill differs |
| Waveform Editor | `waveform_editor_card.py` / `waveform_editor/app.py`, `ui/controls.py` | Y | Y | Y | Y | Card models a batch script while the window is an interactive editor |
| Undo Tag Edits | `undo_tag_edits_card.py` / `audio_suite_shared/undo_gui.py` | — | — | — | — | Clean (no parameters on either surface) |

### REFINE tab

| Tool | Surface | NAME | POSITION | VALUE | PRESENCE | Headline |
|---|---|:---:|:---:|:---:|:---:|---|
| Audio Refinery | `refinery_tab.py` embeds `audio_refinery/ui/setup_tab.py` | — | — | — | Y | Same builder, but three stage-mode selectors are hidden when embedded |

### 2.1 Saved start-up values (not counted in the matrix)

Both surfaces remember settings between sessions, but in two independent stores. The
Master Driver saves every card variable (`CARD_SETTING_NAMES`) in a nested `card_settings`
block (`audio_suite_shared/suite_config.py:512-522`; restored at
`master_driver/app.py:139`), while each standalone window saves its own values under
top-level per-tool keys. On a fresh profile both start from the product defaults shown in
the matrix. After use, the same control can open at a different value on the two surfaces
because each restores its own copy. The windows that restore saved values for tool
settings (the card restores its own copy, or its fixed default where no card variable is
persisted) are:

| Tool | Settings the standalone window restores | Window evidence |
|---|---|---|
| BPM Analyzer | BPM range min/max, analysis duration, parallel mode, workers, scope | `bpm_analyzer/app.py:132-168` |
| Tempo Analyzer | Naming scheme, scope | `tempo_analyzer/app.py:109, 121-125` |
| Key Detector | Parallel mode, workers, scope | `key_detector/app.py:105-125` |
| Mood Analyzer | Parallel mode, workers, scope | `mood_analyzer/app.py:124-144` |
| Lyrics Manager | Lyric source, timeout, skip-existing, plain fallback, scope, parallel mode, workers | `lyrics_manager/app.py:116-133` |
| Metadata Scrubber | Scope; kept custom-tag list | `metadata_scrubber/app.py:117-118, 231` |
| ReplayGain Analyzer | Scope | `replaygain_analyzer/app.py:117-119` |
| Album Genre Tagger | Scope | `album_genre_tagger/app.py:117-119` |
| Audio Fingerprinter | Scope; MBID region | `audio_fingerprinter/app.py:172-176` |
| Album Art Sync | Scope | `album_art_sync/app.py:141-147` |
| Genre Sync | Scope | `genre_sync/app.py:99-102` |
| Channel Tools | Operation, scope | `channel_tools/app.py:110-119` |
| Stem Separator | Output folder, scope | `stem_separator/app.py:93-97, 115-117` |
| Restoration | Scope | `restoration/ui/app.py:165-169` |
| Album Art Normalizer | Scope | `album_art_normalizer/app.py:126-128` |
| CD Ripper | Output directory | `cd_ripper/ui/format_config_panel.py:68`; `cd_ripper/core/cd_ripper_config.py:98-101` |

The other tools initialise their parameters at a fixed product default on both surfaces,
or have no persisted tool setting beyond the source folder (shared shell, not a parameter).
Where the same setting is also a static difference above, that difference remains; this
table records the separate start-up value class.

---

## 3. Proposed reference standard

This section is a recommendation for the follow-up work; nothing here has been applied.

1. **One canonical parameter definition per tool.** Each tool should declare its controls
   once, in order, with: key, display label, widget kind, display choices
   (shown label -> stored id), range/step/default, and visibility conditions. The standalone
   window and the Master Driver card should both render from that list. The pattern already
   exists in `audio_suite_shared/channel_ops.py` (`OperationSpec.label` plus `OPERATIONS`),
   where the window reads the user-facing labels and the underlying ids stay internal.
2. **Adopt the window's user-facing wording as the canonical display** unless a label is
   ambiguous. The windows are what the user guides describe and are generally clearer
   (`Operation:` with rule sentences, `Midpoint (half either side)`, `600×600`,
   `Destination Directory:`). Raw ids (`mono_mean`, `midpoint`, `copy`, `flac`) should never
   be displayed.
3. **Same widget or same bounds on both surfaces.** Where a value is already validated to a
   fixed set or range, both surfaces should offer the same control and show the same
   range/step: workers and analysis duration should not be a free-text Entry on one surface
   and a bounded slider on the other; a provider list should not become a free-text box; a
   masked key field should stay masked.
4. **Same order on both surfaces.** Follow the repo's *Field Order Follows Dependencies*
   rule on both surfaces and keep identical labels, including punctuation (no leading
   spaces, consistent colons). Group headings should either appear on both surfaces or be
   removed from the window; they should not exist only in one place.
5. **Resolve each one-sided control deliberately.** For each PRESENCE gap, decide whether the
   control is a batch parameter (add it to the card, e.g. the fingerprinter's MBID controls
   and the refinery's stage mode selectors) or an interactive-only action (document the
   omission, e.g. the spectral repair region list or the waveform editor's edit buttons).
   A card that launches a tool with no parameters (Tag Editor) is a special case and should
   say so on the card.
6. **Lock parity with a test.** A parity test should build the standalone control list and
   the card into the shared `parent` frame and compare, per tool: displayed labels in order,
   displayed option strings, ranges/steps/defaults and bound variables. Deliberate
   exceptions (for example the converter's GUI-only `ask` overwrite rule) should be listed
   explicitly with a reason, the way the existing allowlists work. The guides must follow
   any wording change.

---

## 4. ENRICH tab

### 4.1 Metadata Scrubber

**Surfaces:** card `master_driver/ui/cards/scrubber_card.py:27-67`; standalone
`metadata_scrubber/ui/setup_tab.py:85-200, 282-302`.

**Identical:** `Include subfolders` (scope first on the card, above the options in the
window); `Preserve Album Artist (TPE2)`; `Preserve Embedded Art (APIC)`; their order and
defaults.

**Differences**

- **NAME** — the lyrics switch is `Preserve Lyrics (USLT/SYLT)` in the window
  (`metadata_scrubber/ui/setup_tab.py:151`) and `Preserve all USLT lyrics (recommended)` on
  the card (`master_driver/ui/cards/scrubber_card.py:31`).
- **PRESENCE** — the window has a `Select Custom Tags to Preserve:` heading and a dynamic
  per-tag checkbox list (`metadata_scrubber/ui/setup_tab.py:186-194, 282-302`). The card
  exposes only the three category switches and has no way to choose individual custom tags.
- **Non-parameter note:** the window title is `Metadata Scrubber & Tagger`
  (`metadata_scrubber/app.py:87`); the card title is `Metadata Scrubber`.

### 4.2 Audio Fingerprinter

**Surfaces:** card `master_driver/ui/cards/fingerprinter_card.py:38-164`; standalone
`audio_fingerprinter/ui/setup_tab.py:180-443`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `fpcalc Binary (auto-detected if empty):` Entry + `Browse` | `fpcalc Path (optional):` Entry only | NAME, PRESENCE |
| 3 | `Look up tracks in the AcoustID database` | `Lookup matches via AcoustID` | NAME |
| 4 | `AcoustID API Key:` masked Entry (`show="*"`) + `Save Key` + `Clear` + status | `AcoustID API Key:` plain Entry, no buttons | VALUE, PRESENCE |
| 5 | `Write AcoustID tags to matched files` | `Write fingerprint tags to files` | NAME |
| 6 | `Also write MusicBrainz identifiers (track / artist / album) on a match` | — (state variable exists at `app_state.py:496`, no widget) | PRESENCE |
| 7 | `MBID Region:` Entry (width 5) | — (state variable exists, no widget) | PRESENCE |
| 8 | `Query MusicBrainz directly` | `Enrich matches from MusicBrainz (ISRCs, release facts)` | NAME |
| 9 | `Also write the retrieved ISRCs` | `Write ISRC tags` | NAME |
| 10 | `Submit the files' own ISRCs to MusicBrainz` | — | PRESENCE |
| 11 | `MusicBrainz Token (OAuth, scope submit_isrc):` masked Entry + `Save Token` + `Clear` + status | — | PRESENCE |
| 12 | `Album Match` | — | PRESENCE |
| 13 | `Min Score:` slider 0.0-1.0, step 0.05, default 0.5 | `Score Threshold:` slider, same range/step/default | NAME |
| 14 | `Max Length (sec):` slider 1-600, step **1**, default 120 | `Max Analysis Length (s):` slider 1-600, step **5**, default 120 | NAME, VALUE |

**Details**

- **NAME** — rows 2, 3, 5, 8, 9, 13 and 14 above; exact strings at
  `audio_fingerprinter/ui/setup_tab.py:184, 223, 315, 348, 354, 424-432, 435-443` and
  `master_driver/ui/cards/fingerprinter_card.py:52, 73, 110, 124, 138, 148-155, 157-164`.
- **VALUE** — `Max Length (sec)` advances by 1 s in the window and by 5 s on the card. The
  API key is masked in the window and shown in clear on the card. Earlier values (fpcalc
  path, switches) default to the same off/empty states.
- **PRESENCE** — the card has no control for writing MusicBrainz identifiers, choosing an
  MBID region, submitting ISRCs, the MusicBrainz token or Album Match. It also has no Browse
  button for fpcalc and no Save/Clear/status controls for the API key.
- **POSITION** — the relative order of the controls that exist on both surfaces is the
  same (fpcalc, lookup, API key, write tags, MusicBrainz option, ISRC option, score, max
  length). The window inserts its extra controls between the write switch and Min Score.
- **Non-parameter note:** titles match (`Audio Fingerprinter`).

### 4.3 ReplayGain Analyzer

**Surfaces:** card `master_driver/ui/cards/replaygain_card.py:35-91`; standalone
`replaygain_analyzer/ui/setup_tab.py:38, 153-210`.

**Identical:** `Include subfolders`; `Tag format:` with the shared `Auto`, `ReplayGain`,
`R128` labels and `Auto` default; LUFS stops `-12, -14, -16, -18, -23`, default `-16.0`.

**Differences**

- **NAME** — the LUFS control is headed `Target LUFS Level:` in the window
  (`replaygain_analyzer/ui/setup_tab.py:157`) and `Reference LUFS:` on the card
  (`master_driver/ui/cards/replaygain_card.py:48`).
- **PRESENCE** — the window has `Apply track gain losslessly to MP3 files`
  (`replaygain_analyzer/ui/setup_tab.py:199`); the card has no equivalent switch.
- **VALUE (internal, not visible):** the window's variable stores the display label
  (`Auto`), while the card stores `auto` and maps it through the shared helpers. The visible
  names and defaults are the same.

### 4.4 Album Genre Tagger

**Surfaces:** card `master_driver/ui/cards/album_genre_card.py:28-50`; standalone
`album_genre_tagger/ui/setup_tab.py:115-130`.

**Identical:** `Include subfolders`; slider range 0-100, step 1, default 50.

**Differences**

- **NAME** — `Minimum Coverage (%):` in the window (`album_genre_tagger/ui/setup_tab.py:119`)
  vs `Min. Coverage %:` on the card (`master_driver/ui/cards/album_genre_card.py:41`).

### 4.5 Genre Sync

**Surfaces:** card `master_driver/ui/cards/genre_sync_card.py:23-32`; standalone
`genre_sync/ui/setup_tab.py:94-110`.

**No static parameter differences.** Both surfaces offer only `Include subfolders` and the
`Guide: Resolution rules` link in the same relationship to the parameter list. The scope
choice is a saved preference on both sides but in separate stores (`genre_sync/app.py:99-102`;
§2.1).

### 4.6 Album Art Sync

**Surfaces:** card `master_driver/ui/cards/art_card.py:30-76`; standalone
`album_art_sync/ui/main_tabs.py:96-185` (window class in `album_art_sync/app.py:109-142`).

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `Embedded Res:` choice slider 600, 800, 1000, 1200; default 800 | `Max Resolution:` same stops/default | NAME |
| 3 | `Min Image Dimension (px):` 200-1000 stops, default 500 | same | identical |
| 4 | `Album Match Threshold:` 0.50-1.00 stops, default 0.85 | same | identical |
| 5 | `Purge Hidden System Art` | `Purge existing artwork first` | NAME |

**Differences**

- **NAME** — row 2 is `Embedded Res:` vs `Max Resolution:` (both helpers append the colon;
  `album_art_sync/ui/main_tabs.py:135` vs `master_driver/ui/cards/art_card.py:37`); row 5
  (`album_art_sync/ui/main_tabs.py:171`) vs `master_driver/ui/cards/art_card.py:64`.
- **POSITION (layout/grouping)** — the window wraps rows 2-5 in a ` Configuration `
  LabelFrame and renders a ` Presets ` frame before it (`main_tabs.py:120-185`); the card
  renders flat rows with no group boxes. The control order is the same.
- **VALUE** — stops, ranges and defaults match (both read the shared constants in
  `audio_suite_shared/constants.py:175-202`).

### 4.7 BPM Analyzer

**Surfaces:** card `master_driver/ui/cards/bpm_card.py:47-88`; standalone
`bpm_analyzer/ui/setup_tab.py:150-192`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `BPM Range (Min - Max):` low 40-300, high 60-400, step 1, defaults 75/175 | `BPM Range:` same values | NAME |
| 3 | `Analysis Duration (s):` 10-300, step 10, default 30 | same | identical |
| 4 | `Parallel Processing` / `Workers:` free-text Entry (width 4) + caption `(ProcessPoolExecutor bypasses GIL for CPU-bound FFT)` | `Parallel Processing` / `Workers:` slider 1-8, step 1, range shown `1 to 8` | VALUE |

**Details**

- **NAME** — `bpm_analyzer/ui/setup_tab.py:152` vs `master_driver/ui/cards/bpm_card.py:52`.
- **VALUE** — workers is unbounded text in the window and a bounded 1-8 slider on the card;
  the window shows the ProcessPoolExecutor caption and the card does not. Defaults
  (`default_max_workers()`, False) match.
- **POSITION** — same parameter order. The standalone adds the shared `Presets:` row and
  Guide links, which the card does not have.
- **Saved value** — §2.1: the window restores the BPM range, duration, parallel mode,
  workers and scope from its own keys (`bpm_analyzer/app.py:132-168`); the card restores
  its own copies separately.

### 4.8 Tempo Analyzer

**Surfaces:** card `master_driver/ui/cards/tempo_card.py:23-38`; standalone
`tempo_analyzer/ui/setup_tab.py:138-223`.

**No static parameter differences.** Both surfaces offer `Include subfolders` followed by
`Tempo Naming Scheme:` with the same seven values in the same order (`Italian`, `English`,
`Descriptive`, `Numeric`, `Simplified`, `Dance`, `Running`) and the same `Italian` default.
The window additionally shows the read-only `Tempo Marking Reference` table, a Guide link
and the shared `Presets:` row; the combobox width differs (20 vs 15). None of these is a
static parameter difference. The saved start-up values are not shared: the window restores
its last scheme and scope from its own keys (`tempo_analyzer/app.py:109, 121-125`) while
the card restores its separate copy (§2.1).

### 4.9 Key Detector

**Surfaces:** card `master_driver/ui/cards/key_card.py:23-38`; standalone
`key_detector/ui/setup_tab.py:47-67` using `AnalysisSetupFrame` in
`audio_suite_shared/ui_common.py:815-832`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `Analysis Duration (seconds):` free-text Entry (width 10) | `Analysis Duration (s):` slider 10-600, step 10, range shown `10 to 600` | NAME, VALUE |
| 3 | `Parallel Processing` / `Workers:` free-text Entry (width 4) | `Parallel Processing` / `Workers:` slider 1-8, step 1 | VALUE |

**Details**

- **NAME** — `audio_suite_shared/ui_common.py:819` vs
  `master_driver/ui/cards/key_card.py:29`.
- **VALUE** — duration and workers are free-text fields in the window and bounded sliders
  on the card. Defaults match (`90`, False, `default_max_workers()`).
- **POSITION** — same order; the standalone adds `Presets:` and per-control Guide links.

### 4.10 Mood Analyzer

**Surfaces:** card `master_driver/ui/cards/mood_analyzer_card.py:23-38`; standalone
`mood_analyzer/ui/setup_tab.py:55-77` using `AnalysisSetupFrame`.

The drift is the same as Key Detector:

- **NAME** — `Analysis Duration (seconds):` (`ui_common.py:819`) vs
  `Analysis Duration (s):` (`mood_analyzer_card.py:29`).
- **VALUE** — duration is a free-text Entry in the window and a 10-600 step-10 slider on
  the card; workers is a free-text Entry in the window and a 1-8 slider on the card. Defaults
  match (`90`, False, `default_max_workers()`).
- **POSITION** — same order; the window adds `Presets:`, the duration Guide link,
  `Guide: Parallel Processing` and `Guide: Mood Model`.

### 4.11 Lyrics Manager

**Surfaces:** card `master_driver/ui/cards/lyrics_manager_card.py:38-121`; standalone
`lyrics_manager/ui/setup_tab.py:140-223`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `Lyric Source:` readonly Combobox, values `lrclib`, `sidecar` (width 25) | `Lyric Source:` free-text Entry (width 16) | VALUE |
| 3 | `Request Timeout (s):` 1-60, step 1, default 10.0 | same | identical |
| 4 | `Skip files that already have lyrics` default True | same | identical |
| 5 | `Store unsynced lyrics when no synced lyrics are available` | `Store plain lyrics when no synced lyrics are available` | NAME |
| 6 | `Parallel Processing` / `Workers:` free-text Entry + caption `(ThreadPoolExecutor for concurrent network lookups)` | slider 1-8, step 1, no caption | VALUE |

**Details**

- **NAME** — `lyrics_manager/ui/setup_tab.py:201` vs
  `master_driver/ui/cards/lyrics_manager_card.py:95`.
- **VALUE** — the source is a bounded provider list in the window and accepts any text on
  the card; workers is free text in the window and a 1-8 slider on the card.
- **POSITION** — same order; the window adds `Presets:` and three per-control Guide links;
  the card has one `Guide: Overview` link.

---

## 5. UTILITIES tab

### 5.1 Album Art Normalizer

**Surfaces:** card `master_driver/ui/cards/album_art_normalizer_card.py:33-47`; standalone
`album_art_normalizer/ui/setup_tab.py:90-126`.

- **VALUE** — the resolution slider shows `600×600`, `800×800`, `1000×1000`, `1200×1200`
  in the window (`album_art_normalizer/core/art_processor.py:47-49`,
  `album_art_normalizer/app.py:118`) and the bare numbers `600`, `800`, `1000`, `1200` on
  the card (`audio_suite_shared/constants.py:184-186`,
  `master_driver/state/app_state.py:538`). The range text `600 to 1200 px`, choice order and
  the default stop (800) are the same.
- **Identical:** `Include subfolders`; `Embedded Image Resolution:` label; choice order and
  range caption. No NAME, POSITION or PRESENCE difference for parameters.

### 5.2 Artwork Extractor

**Surfaces:** card `master_driver/ui/cards/artwork_card.py:39-73`; standalone
`artwork_extractor/app.py:196-258`.

- **NAME** — the scope switch is `Also read sub-folders`
  (`artwork_extractor/app.py:227`) in the window and `Include subfolders`
  (`master_driver/ui/cards/artwork_card.py:39`) on the card.
- **POSITION** — the window order is `Sidecar name:` -> `Replace an existing sidecar` ->
  `Also read sub-folders` (`artwork_extractor/app.py:202, 226-227`). The card order is
  `Include subfolders` -> `Sidecar name:` -> `Replace an existing sidecar`
  (`artwork_card.py:39-69`). The scope switch moves from last to first.
- **Identical:** `Sidecar name:` (default `cover`) and `Replace an existing sidecar`
  (default False) labels, defaults and relative order.

### 5.3 ASX Playlist Extractor

**Surfaces:** card `master_driver/ui/cards/asx_card.py:21-35`; standalone
`asx_extractor/ui/setup_tab.py:60-110`.

**No parameter differences.** Both offer only `Include subfolders`
(`Include subfolders` on the card; the shared global-options row in the window), default
False. Non-parameter notes: the guide-link capitalisation differs (`Guide: Include
subfolders` vs `Guide: Include Subfolders`), the window has the shared `Presets:` row, and
its run-mode labels are tool-specific (`Dry Run (Simulated)`, `Execute Extraction
(Permanent)`) rather than the suite's usual pair.

### 5.4 CD Ripper

**Surfaces:** card `master_driver/ui/cards/cd_ripper_card.py:52-278`; standalone
`cd_ripper/ui/setup_tab.py:120-166`, `drive_config_panel.py:67-165`,
`metadata_config_panel.py:57-224`, `format_config_panel.py:61-331`.

The standalone window is a full ripping workspace; the card models only the batch-relevant
output and verification settings.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `CD Drive:` + `↻ Refresh` / `📀 Read Disc` / `🔍 Test C2 Reliability` / `📏 Detect Read Offset` | — | PRESENCE |
| 2 | `MusicBrainz Match (automatic, first choice):` + `Apply Match` | — | PRESENCE |
| 3 | Album metadata fields `Album:`, `Album Artist:`, `Year:`, `Genre:`, `Barcode/Catalogue #:`, `Apply to all tracks`, + `Disc:` readout | — | PRESENCE |
| 4 | `Discogs Fallback:` + Search Discogs / candidate combo / `Use Discogs Release` + `Discogs token...` | — | PRESENCE |
| 5 | `Tracks:` editable tree | `Tracks (optional):` Entry (width 20) | PRESENCE, NAME |
| 6 | `Output Directory:` (pre-filled from the last saved output folder) | `Output Directory:` (blank on a fresh profile; restores its own saved folder) | VALUE (saved prefill) |
| 7 | `Output Format:` values `FLAC`, `MP3`, `OGG`, `M4A`, `WAV`, `Opus`, default `FLAC` | `Format:` values `flac`, `mp3`, `ogg`, `m4a`, `wav`, `opus`, default `flac` | NAME, VALUE |
| 8 | `Quality:` choice slider from the format's options | same | identical |
| 9 | `Write CUE sheet alongside ripped tracks` | `Generate CUE sheet` | NAME |
| 10 | `Verify Rips:` values `twice`, `accuraterip`, `off`, default `twice` | same | identical |
| 11 | `Test and copy (verify all tracks first)` same row as Verify Rips | same label, own row after Verify Rips | POSITION (layout) |
| 12 | `Read Mode:` values `burst`, `secure`, `paranoid`, default `secure` | same | identical |
| 13 | `Read Attempts (Paranoid only):` Entry (default `4`) same row as Read Mode, disabled unless `paranoid` | same label/default, own row after Read Mode | POSITION (layout) |

**Details**

- **NAME** — `Format:` vs `Output Format:` (`cd_ripper_card.py:100` vs
  `format_config_panel.py:94`); `Generate CUE sheet` vs `Write CUE sheet alongside ripped
  tracks` (`cd_ripper_card.py:156` vs `format_config_panel.py:127`).
- **VALUE** — format option strings are lower-case CLI ids on the card and title-case
  display names in the window (`cd_ripper/core/metadata_resolver.py:49` vs `:37-44`). The
  default display text follows (`flac` vs `FLAC`). Verify and read modes use the same raw
  ids on both surfaces.
- **VALUE (saved prefill)** — the window opens `Output Directory:` with the last saved
  output folder (`cd_ripper/ui/format_config_panel.py:68`;
  `cd_ripper/core/cd_ripper_config.py:98-101`). The card starts blank on a fresh profile
  and otherwise restores its own `cd_ripper_output_dir` from the driver's card settings
  (§2.1). The action-button labels in row 1 carry icon prefixes in the window
  (`↻ Refresh`, `📀 Read Disc`, `🔍 Test C2 Reliability`, `📏 Detect Read Offset`;
  `cd_ripper/ui/drive_config_panel.py:85-116`).
- **POSITION** — `Tracks (optional):` is the card's first setting and has no counterpart in
  the window; the shared output/rip settings follow the same relative order on both, but
  the window puts Test and Copy beside Verify Rips and Read Attempts beside Read Mode, while
  the card gives each its own row. The window labels `Output Directory:` above its entry;
  the card uses a single-row folder builder.
- **PRESENCE** — the card has no control for the CD drive, MusicBrainz matching, album
  metadata, the Discogs fallback or the editable track list. The card adds
  `Tracks (optional):` and an amber note `Note: Uses its own mode setting, not the Master
  Driver Mode option`.
- **Scope:** neither surface has `Include subfolders`.

### 5.5 Music Format Converter

**Surfaces:** card `master_driver/ui/cards/converter_card.py:80-360`; standalone
`music_format_converter/ui/setup_tab.py:222-546`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Output Directory:` | `Output Directory (optional):` | NAME |
| 2 | `Output Format:` same list/order, default `mp3` | same | identical |
| 3 | `If Output Exists:` values `ask`, `replace`, `skip`, `rename`; default `ask` | same label; values `replace`, `skip`, `rename`; default `replace` | VALUE |
| 4 | `Stream copy (remux, no re-encode)` | same | identical |
| 5 | `Quality Preset:` values `highest`, `high`, `medium`, `low` | `Quality:` same values | NAME |
| 6 | `Rate Mode:` (`auto`, `vbr`, `cbr`) and `Bitrate (kbps):` on one row | same labels, separate rows | POSITION (layout) |
| 7 | `Sample Rate:` slider | same | identical |
| 8 | `Resampler:` (`soxr`, `swr`), default `soxr` | same | identical |
| 9 | `Bit Depth:` slider; silent reset to `auto` when unsupported | same slider; adds an amber reset caption | VALUE (feedback) |
| 10 | `Delete original files after successful conversion` + red warning | `Delete original files after conversion` | NAME |
| 11 | `Normalize MP3 output to target loudness` | `Normalize MP3 loudness` | NAME |
| 12 | `Target Loudness (LUFS):` slider -40.0 to -5.0, step 0.5, default -16.0 | `Target LUFS:` same range/step/default | NAME |
| 13 | `Apply TPDF dither when reducing bit depth` | `Apply TPDF dither when reducing bit depth (WAV/AIFF)` | NAME |

**Details**

- **NAME** — rows 1, 5, 10, 11, 12, 13; exact strings at
  `music_format_converter/ui/setup_tab.py:237, 348, 484, 504, 521, 533` and
  `master_driver/ui/cards/converter_card.py:93, 179, 312, 328, 341, 354`.
- **VALUE** — `If Output Exists:` offers `ask` only in the window
  (`music_format_converter/core/encoding_options.py:69-72`); the card defaults to
  `replace`. The docstring calls this deliberate because a driver batch cannot prompt. The
  card also shows a reset caption when a bit depth is not supported and the window resets
  silently.
- **POSITION (layout)** — the relative order of all parameters is the same. The window
  puts Rate Mode and Bitrate on one row and the card on two; the window has a
  `Post-Conversion Options:` heading and a red delete warning; the card has neither.
- **Identical:** `Output Format:`, `Stream copy...`, `Sample Rate:`, `Resampler:`,
  `Bit Depth:` labels; option lists and numeric ranges other than the overwrite rule.
- **Scope:** neither surface has `Include subfolders`.

### 5.6 CUE Sheet Generator

**Surfaces:** card `master_driver/ui/cards/cue_sheet_card.py:33-76`; standalone
`cue_sheet/app.py:193-224, 258-297`.

- **NAME** — `Sheet file (optional):` on the card (`cue_sheet_card.py:42`) vs
  `Sheet file:` in the window (`cue_sheet/app.py:193`).
- **Identical:** `Album title:`, `Album artist:`, order (sheet file -> album title -> album
  artist), all empty defaults, and the `.cue` save-dialog filters.
- **Scope:** absent on both.

### 5.7 Channel Tools

**Surfaces:** card `master_driver/ui/cards/channel_tools_card.py:28-125`; standalone
`channel_tools/app.py:230-345`; shared rules in `audio_suite_shared/channel_ops.py`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `Operation:` readonly Combobox width 52, values = the eight rule labels (`Mono, arithmetic mean (0.5 x (L + R))`, ...) | `Channel rule:` Combobox width 18, values = the eight raw ids (`mono_mean`, `mono_minus3db`, `dual_mono`, `invert_phase`, `ms_encode`, `ms_decode`, `width`, `downmix_bs775`) | NAME, VALUE |
| 3 | `Width (percent):` slider 0-400, step 5, default 100 | `Width % (stereo width):` same range/step/default | NAME |
| 4 | `Dual-mono source:` Combobox values `Left`, `Right`; default `Left` | both comboboxes on one row under `Source / invert side:`; source values `left`, `right`; default `left` | NAME, POSITION, VALUE |
| 5 | `Invert target:` Combobox values `Both sides`, `Left only`, `Right only`; default `Both sides` | same combined row; invert values `left`, `right`, `both` (order differs); default `both` | NAME, POSITION, VALUE |
| — | Live rule caption from `ChannelSettings.rule` | same live caption | identical |

**Details**

- **NAME** — `Operation:` (`channel_tools/app.py:294`) vs `Channel rule:`
  (`channel_tools_card.py:36`); `Width (percent)` (`channel_tools/app.py:314-321`) vs
  `Width % (stereo width):` (`channel_tools_card.py:56`); `Dual-mono source:` and
  `Invert target:` (`channel_tools/app.py:324-325`) vs `Source / invert side:`
  (`channel_tools_card.py:68`).
- **POSITION** — the window gives source and invert two separate labelled rows; the card
  puts both comboboxes side by side under one caption. The underlying order (operation ->
  width -> source -> invert) is the same.
- **VALUE** — operations are displayed as user-facing rule labels in the window
  (`channel_tools/app.py:67-70, 307`; labels from `channel_ops.py:106-144`) and as raw ids
  on the card (`channel_tools_card.py:42`; `channel_ops.py:149`). Source values are
  `Left`/`Right` vs `left`/`right`; invert values are `Both sides`/`Left only`/`Right only`
  vs `left`/`right`/`both`. The invert list order also differs (window: both, left, right;
  card: left, right, both).
- **Identical:** scope label; width range/step/default; semantic sets of all three choices;
  the rule caption wording produced by the shared `ChannelSettings.rule`.
- **Saved value** — §2.1: the window restores the last operation and scope from its own
  keys (`channel_tools/app.py:110-119`); the card restores its own
  `channel_tools_operation` / `channel_tools_recursive` from card settings.

### 5.8 Library Statistics Dashboard

**Surfaces:** card `master_driver/ui/cards/library_stats_card.py:45-130`; standalone
`library_stats/app.py:340-520` (run-controls strip from
`audio_suite_shared/ui_driver_controls.py:118-145`).

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Mode:` in the shared control strip, values `Incremental Scan`, `Full Scan`, `Direct Scan`, default `Incremental Scan` | `Scan Mode:` first parameter row, same values/default | NAME, POSITION |
| 2 | `Export CSV:` | `Export CSV (optional):` | NAME |
| 3 | `Export JSON:` | `Export JSON (optional):` | NAME |
| 4 | `Export M3U:` | `Export M3U (optional):` | NAME |
| 5 | `Export HTML:` | `Export HTML (optional):` | NAME |
| 6 | `Export Rekordbox XML:` | `Export Rekordbox XML (optional):` | NAME |
| 7 | `Camelot column` | `Camelot column in the CSV export` | NAME |

**Details**

- **NAME** — scan mode (`ui_driver_controls.py:131` vs `library_stats_card.py:49`);
  five export labels (`library_stats/app.py:437, 444, 451, 458, 465` vs
  `library_stats_card.py:68, 77, 86, 95, 105`); Camelot
  (`library_stats/app.py:509` vs `library_stats_card.py:118`).
- **POSITION (layout)** — the window's scan mode sits inside the run-controls strip, while
  the card makes it the first parameter row; its order relative to the exports is the same.
  The window groups the export files and Camelot tick inside ` Export (optional) `
  (`library_stats/app.py:421-431`); the card has no group heading and puts optionality in
  each label.
- **VALUE** — identical lists, defaults (empty paths, Camelot False) and save-dialog
  titles.

### 5.9 Spectral Viewer

**Surfaces:** card `master_driver/ui/cards/spectral_viewer_card.py:56-150`; standalone
`spectral_viewer/ui/controls.py:220-282` and `spectral_viewer/app.py:150-185`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | — | `Export folder (optional):` Entry + `Browse` | PRESENCE |
| 2 | `Time window (s)` with inline `start` / `end` Entries on one row (defaults 0/0) | `Time window start (s):` and `Time window end (s):` separate rows (defaults 0/0) | NAME, POSITION |
| 3 | `Max frequency (Hz)` Entry (default 0) | `Max frequency (Hz):` | NAME (colon) |
| 4 | `Colour range (dB):` slider 10-140, step 5, default 80 | same | identical |
| 5 | `FFT size (samples):` slider 256-16384, step 256, default 2048 | same | identical |
| 6 | `Colour map` Combobox `magma`, `inferno`, `viridis`, `plasma`, `gray`, default `magma` | `Colour map:` same values/default | NAME (colon) |

**Details**

- **NAME** — time window (`controls.py:224-240` vs `spectral_viewer_card.py:99-100`); the
  `Max frequency (Hz)` and `Colour map` captions gain colons on the card
  (`spectral_viewer_card.py:101, 140`).
- **POSITION** — the window combines start and end on one row; the card splits them. The
  card puts `Export folder (optional):` before the time window; the window has no export
  folder field (it exports through a per-render save dialog and only accepts
  `--output-dir` from the launcher). The remaining order matches.
- **VALUE** — identical ranges, steps, choice lists and defaults. The card adds a
  validation caption from `window_error`.
- **PRESENCE** — `Export folder (optional):` exists only on the card. Neither surface has
  `Include subfolders`.

### 5.10 Duplicate Finder

**Surfaces:** card `master_driver/ui/cards/duplicate_finder_card.py:47-152`; standalone
`duplicate_finder/ui/setup_tab.py:130-280`.

- **NAME** — `Similarity threshold:` (`duplicate_finder/ui/setup_tab.py:180`) vs
  `Similarity (0.02–0.40):` (`master_driver/ui/cards/duplicate_finder_card.py:70`);
  `Quarantine folder:` (`setup_tab.py:229`) vs `Quarantine folder (blank: default):`
  (`duplicate_finder_card.py:107`).
- **POSITION (layout)** — the window puts each caption above its control inside the
  `Comparison` group and shows the disposition hint below the `On duplicate:` combo
  (`setup_tab.py:154-256`); the card uses single rows with the caption to the left and has
  no group heading (`duplicate_finder_card.py:47-112`). The logical order is the same:
  exact matching -> similarity -> on duplicate -> hint -> quarantine folder.
- **VALUE** — `EXACT_MODES` (`off`, `only`, `also`), `DISPOSITIONS` (`quarantine`,
  `delete`, `asx-stub`), similarity 0.02-0.40 step 0.01 default 0.10, disposition hint
  text and the empty quarantine default all match. Minor: the window's browse button reads
  `Browse...`, the card's `Browse`.
- **Scope:** absent on both.

### 5.11 Restoration (Declip)

**Surfaces:** card `master_driver/ui/cards/restoration_card.py:40-160`; standalone
`restoration/ui/setup_tab.py:180-430`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` | `Include subfolders` | identical |
| 2 | `Stages:` managed Listbox + `Add Stage`, `Remove`, `Up`, `Down`, `Diagnose` + hint + `Chain presets:` | `Stages (optional):` single free-text Entry + hint `e.g. declip,decrackle` | NAME, VALUE, PRESENCE |
| 3 | `Mode:` values `declip`, `decrackle`, `wowflutter`, `dereverb`, default `declip` | `Repair mode:` same list/default | NAME |
| 4 | `Clipping threshold:` 0.50-1.00 step 0.01 default 0.98 | `Clipping Threshold:` same | NAME |
| 5 | `Max plateau width (ms):` 1-100 step 1 default 50 | `Max Plateau Width (ms):` same | NAME |
| 6 | `Click ratio over median:` 2.0-10.0 step 0.1 default 4.0 | `Click Ratio over Median (> 1):` same | NAME |
| 7 | `Max click width (ms):` 1.0-20.0 step 0.5 default 2.0 | `Max Click Width (ms):` same | NAME |
| 8 | `Minimum drift (cents):` 0.5-20.0 step 0.5 default 3.0 | `Min Pitch Drift (cents):` same | NAME |
| 9 | `Reverb time (s):` 0.2-2.0 step 0.1 default 0.6 | `Reverb Time (s):` same | NAME |

**Details**

- **NAME** — rows 3-9: `restoration/ui/setup_tab.py:230, 252-255, 264-268, 278-279, 290-291`
  vs `master_driver/ui/cards/restoration_card.py:78, 97, 106, 117, 126, 137, 148`. The
  stages caption differs too (`Stages:` vs `Stages (optional):`).
- **POSITION (layout/grouping)** — the window splits the settings into `Repair mode`,
  `Declip settings`, `De-crackle settings`, `Wow/flutter settings` and `De-reverb settings`
  groups and renders the stages as a managed list with side buttons and a chain-preset row
  (`setup_tab.py:221-430`); the card lists every slider flat in one body. The control
  sequence is otherwise the same.
- **VALUE** — the stages input model differs: an ordered list with reorder/remove/diagnose
  and saved chain presets in the window, versus a comma-separated text entry on the card.
  Both default to empty. All six slider ranges/steps/defaults and the mode list match.
- **PRESENCE** — standalone only: group headings, `Diagnose`, `Up`/`Down`, the caption
  `Select a stage to edit its settings; stages run in order.`, and the `Chain presets:`
  save/load/delete controls. No card parameter is absent from the window.

### 5.12 Spectral Repair

**Surfaces:** card `master_driver/ui/cards/spectral_repair_card.py:55-126`; standalone
`spectral_repair/ui/setup_tab.py:214-346`.

- **NAME** — the time range is `Time (s):` with inline `start` / `end` in the window
  (`spectral_repair/ui/setup_tab.py:245-276`) and `Start (s):` / `End (s, 0 = to end):` on
  the card (`spectral_repair_card.py:84-85`). Only the card caption carries the
  `0 = to end` rule.
- **POSITION** — the window has a `Regions` Listbox with `Add Region` / `Remove Region`
  between `Heal method:` and `FFT size (samples):` (`setup_tab.py:305-336`); the card has
  no Regions row, so FFT size directly follows Heal method. Start and end are one combined
  row in the window and two full rows on the card. The window groups its fields under
  `Selection and operation`; the card has no heading.
- **PRESENCE** — the `Regions` listbox, `Add Region` and `Remove Region` exist only in the
  window. No card parameter is absent from the window.
- **Identical:** `Operation:`, `Band (Hz):`, `Attenuation (dB):`, `Heal method:` and
  `FFT size (samples):` labels; `EDITOR_OPERATIONS`, `EDITOR_METHODS`, attenuation -60 to -1
  step 1 default -12, FFT 256 to 16384 step 256 default 2048, band default `50-60`,
  start/end default 0.
- **Scope:** absent on both.

### 5.13 Tag-Based File Reorganizer

**Surfaces:** card `master_driver/ui/cards/file_reorganizer_card.py:33-125`; standalone
`file_reorganizer/app.py:210-421, 531-541`.

- **NAME** — `Destination Directory:` (`file_reorganizer/app.py:293`) vs
  `Output Directory:` (`file_reorganizer_card.py:45`); the browse dialog titles differ
  (`Select Destination Directory` vs `Select File Reorganizer Output Directory`). The
  standalone frame title ` Action ` with options `Copy`/`Move` (`app.py:299, 307`) vs the
  card's `Action:` combobox. The tabs `  Specific Artists  ` / `  Various Artists  `
  (`app.py:344-345`) vs `Specific Artist Pattern:` / `Various Artists Pattern:`
  (`file_reorganizer_card.py:84, 105`).
- **VALUE** — the action is a `Copy` / `Move` radio pair in the window and a combobox
  showing raw `copy` / `move` on the card; both default to `copy`. The pattern editors are
  multi-line `Text` fields (height 10, width 90) in the window and single-line `Entry`
  fields on the card, so a multi-line pattern cannot be entered on the card. Both prefill
  from the same constants in `file_reorganizer/core/defaults.py`.
- **POSITION (layout)** — the top-level order is the same on both: destination -> action ->
  specific pattern -> various pattern. The window shows the two patterns in a tabbed
  notebook (one at a time) and puts the shared `Presets:` row above the destination; the
  card stacks the patterns as two rows and inserts a required-field caption between the
  destination and Action (`file_reorganizer_card.py:50-59`).

### 5.14 Tag Editor

**Surfaces:** card `master_driver/ui/cards/tag_editor_card.py:18-27`; standalone
`tag_editor/ui/setup_tab.py:289-555`.

- **PRESENCE (complete gap)** — the card is a `SimpleCardSpec` with no parameter rows; its
  only body item is `Guide: Overview`. The standalone window exposes:
  - `Single Field Edit` group: `Apply single field edit`, `Field:`, `Clear field`,
    `Value:`;
  - `Bulk Operations` group: `Apply bulk operation`, `Operation:`, `Field:`, `Swap With:`,
    `Case:`, `Copy fields`, `Apply template`;
  - `Spreadsheet:` / `Import CSV` / `Export CSV...` and `Metadata:` / `Lookup`;
  - the `Library Grid` Treeview.
- **NAME / POSITION / VALUE** — there is no shared parameter to compare; the card has
  none. The title is the only common element.

### 5.15 Tag Field Updater

**Surfaces:** card `master_driver/ui/cards/tag_field_updater_card.py:88-235`; standalone
`tag_field_updater/ui/setup_tab.py:198-376`.

**Order**

- Window: `Action group:` (in `Tag from Filenames`) -> `Tag from filenames` -> pattern box ->
  `Only fill blank tags` -> `Rule Templates` / `Template:` last.
- Card: `Rule template:` -> `Saved group:` -> `Tag from filenames (patterns below)` ->
  required caption -> `Filename patterns:` box -> `Only fill blank tags` -> dry-run note.

**Parameter pairs**

| Meaning | Standalone window | Master Driver card | Class |
|---|---|---|---|
| Saved group | `Action group:` readonly combo + `Load` / `Save as...` (inside `Tag from Filenames`); `Load` applies the group | `Saved group:` readonly combo; selecting applies the group | NAME, VALUE, PRESENCE |
| Rule template | `Template:` readonly combo + `Edit...` (in `Rule Templates`, last) + note `Rule templates start in Dry Run; Live Update writes.` | `Rule template:` readonly combo (first); selecting turns filename mode off | NAME, POSITION, VALUE, PRESENCE |
| Filename source | `Tag from filenames` Checkbutton + `Guide: Filename patterns` | `Tag from filenames (patterns below)` Checkbutton | NAME |
| Pattern box | unlabelled Text (height 5, width 70, word wrap, scrollbar), prefilled with `"\n".join(DEFAULT_PATTERNS)` | `Filename patterns:` label + Text (height 3, width 44, no wrap), prefilled with `DEFAULT_PATTERNS[0]` | NAME, VALUE |
| Blank fill | `Only fill blank tags` Checkbutton + guide link, default True | `Only fill blank tags` Checkbutton, default True | identical |
| Required hint | — | required caption `Required when Tag from filenames is ticked — at least one filename pattern:` | PRESENCE |
| Dry-run note | — | `A filename parse runs as a dry run until the Mode row is Live Update.` | PRESENCE, VALUE |

**Details**

- **NAME** — Saved group (`Saved group:` vs `Action group:`); Rule template
  (`Rule template:` vs `Template:`); filename switch (`Tag from filenames (patterns below)`
  vs `Tag from filenames`); the card adds a `Filename patterns:` label; the two guidance
  notes are worded differently.
- **POSITION** — the card order is Rule template -> Saved group -> Tag from filenames ->
  required caption -> Filename patterns -> Only fill blank tags. The window order is Action
  group -> Tag from filenames -> patterns -> Only fill blank tags -> Rule Templates
  (`Template:` + `Edit...`). The rule-template selector is first on the card and last in
  the window.
- **VALUE** — the card starts with only `DEFAULT_PATTERNS[0]`; the window starts with all
  defaults joined by newlines. The window's text box is taller, wraps, scrolls and is wider
  than the card's fixed 3x44 unwrapped box. The window loads a group with the `Load`
  button and offers `Save as...` and `Edit...`; the card loads on `<<ComboboxSelected>>`
  and has no save or edit buttons.
- **PRESENCE** — the card has the required caption, `Filename patterns:` label and dry-run
  note; the window has the `Load`, `Save as...`, `Edit...` buttons, the two LabelFrame
  titles and the three Guide links. Option lists and defaults (`""`, False, True) match.

### 5.16 Track Splitter

**Surfaces:** card `master_driver/ui/cards/track_splitter_card.py:40-154`; standalone
`track_splitter/app.py:192-341`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Tracks go to:` Entry (width 42) + `Browse` (dialog has no title) | `Output folder (optional):` Entry + `Browse`, dialog titled `Select Track Splitter Output Folder` | NAME, VALUE |
| 2 | `Minimum silence (ms):` slider 50-5000 step 10 default 700 | `Minimum silence (ms):` same | identical |
| 3 | `Silence threshold (dBFS):` slider -120 to -1 step 1 default -45 | `Silence threshold (dBFS):` same | identical |
| 4 | `Minimum track (ms):` slider 500-60000 step 100 default 5000 | `Minimum track (ms):` same | identical |
| 5 | `Boundary:` Combobox with friendly labels `Midpoint (half either side)`, `Cut at silence start`, `Cut at silence end` | `Boundary:` Combobox with raw ids `midpoint`, `start`, `end` | VALUE |
| 6 | `Naming pattern:` Entry | `Naming pattern:` Entry + inline validation caption | PRESENCE (caption) |
| 7 | `Write a CUE sheet describing the source's track starts` | `Write a CUE sheet beside the tracks` | NAME |

**Details**

- **NAME** — two labels differ: output (`Tracks go to:` at `track_splitter/app.py:231` vs
  `Output folder (optional):` at `track_splitter_card.py:55`) and the CUE checkbox
  (`Write a CUE sheet describing the source's track starts` at `app.py:194` vs
  `Write a CUE sheet beside the tracks` at `track_splitter_card.py:139`). The three slider
  labels are identical because both sides render them through `slider_row`, which adds
  the colon.
- **VALUE** — the boundary list shows raw ids on the card (`track_splitter_card.py:109`,
  `track_splitter/core/models.py:24`) and friendly labels in the window
  (`track_splitter/app.py:54-58, 305`). Both default to the midpoint meaning. Numeric
  ranges, steps and defaults match. The card's folder dialog is titled; the window's is
  untitled. The naming entry expands on the card and has fixed width 30 in the window.
- **POSITION** — the same order on both: output -> minimum silence -> silence threshold ->
  minimum track -> boundary -> naming pattern -> CUE sheet.
- **PRESENCE** — the card has the inline naming-pattern error caption; the window has the
  start button and `Guide: Boundary Rules` (shared-shell/action elements).

### 5.17 Audio Joiner

**Surfaces:** card `master_driver/ui/cards/audio_joiner_card.py:34-113`; standalone
`audio_joiner/app.py:160-310, 318-381`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | unlabelled Listbox (height 7, width 58) + `Move up`, `Move down`, `Reload`; `Segments: N` label | `Segments (comma names):` Entry (width 22) | NAME, VALUE, PRESENCE |
| 2 | `Join into:` Entry + `Browse` (dialog sets only `initialdir`) | `Output file (optional):` Entry + `Browse` (dialog adds `.wav` extension and `WAV files` / `All files` filters) | NAME, VALUE |
| 3 | `Gap (ms):` slider 0-10000 step 100 default 0 | `Gap (ms):` same | identical |
| 4 | `Crossfade (ms):` slider 0-10000 step 100 default 0 | `Crossfade (ms):` same | identical |
| 5 | `Stream-copy when every segment already matches the first file` default True | `Stream-copy when every segment already matches` default True | NAME |

**Details**

- **NAME** — three labels differ: `Join into:` (`audio_joiner/app.py:261`) vs
  `Output file (optional):` (`audio_joiner_card.py:68`); the stream-copy switch drops
  `the first file` on the card (`audio_joiner_card.py:98` vs `app.py:299`); the card
  labels the segment input `Segments (comma names):` while the window's list is unlabelled
  (it has a separate `Segments: N` planned-length label). The gap and crossfade labels are
  identical: both sides use `slider_row`, which adds the colon.
- **VALUE** — segments are an ordered Listbox with reorder buttons in the window and a
  comma-separated Entry on the card. The output save dialog differs as above. Gap and
  crossfade ranges, steps (0-10000, step 100) and defaults match; stream-copy defaults to
  True on both.
- **POSITION** — the same top-level order: segments -> output -> gap -> crossfade ->
  stream-copy.
- **PRESENCE** — the Listbox, `Move up`/`Move down`/`Reload`, the `Segments: N` label and
  the `Guide: Join behaviour` link exist only in the window; the card's labelled Entry has
  no window counterpart.

### 5.18 Pitch / Time

**Surfaces:** card `master_driver/ui/cards/pitch_time_card.py:41-93`; standalone
`pitch_time/app.py:199-290`.

- **NAME** — the radio options are `Tempo` / `Pitch` in the window
  (`pitch_time/app.py:226`, `pitch_time/core/models.py:33`) and `Tempo (rate)` /
  `Pitch (semitones)` on the card (`pitch_time_card.py:61`). The slider captions are
  identical (`Tempo rate (factor):`, `Pitch shift (semitones):`): both sides use
  `slider_row`, which adds the colon.
- **VALUE** — no difference: ranges 0.25-4.0 step 0.05 and -24 to 24 step 0.1, defaults
  1.0 and 0.0, and mode ids `tempo`/`pitch` all match.
- **POSITION** — same order: Change -> Tempo rate -> Pitch shift.
- **PRESENCE** — the standalone `Setting: ...` live-description caption
  (`pitch_time/app.py:199-204, 290-301`) has no card equivalent (not an input). The guide
  link wording/target differs (`Guide: How it works` -> `pitch_time.overview_behaviour` vs
  `Guide: Overview` -> `pitch_time.overview`).
- **Scope:** absent on both.

### 5.19 Stem Separator

**Surfaces:** card `master_driver/ui/cards/stem_separator_card.py:67-265`; standalone
`stem_separator/ui/setup_tab.py:85-316`.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Include subfolders` + `Guide: Include Subfolders` | `Include subfolders` | identical (guide link window only) |
| 2 | `Stem output folder` Entry + `Browse` | `Output Folder:` Entry + `Browse` | NAME |
| 3 | `Format:` combobox `wav`, `flac`; default `wav` | `  Format:` same values/default | NAME (leading spaces) |
| 4 | `Bit depth:` combobox `source`, `16`, `24`; default `16` | `  Bit depth:` same | NAME (leading spaces) |
| 5 | `Sample rate:` combobox `model`, `source`; default `model` | `  Sample rate:` same | NAME (leading spaces) |
| 6 | `Demucs model:` combobox `htdemucs`, `htdemucs_ft`, `htdemucs_6s`; default `htdemucs` | `  Model:` same values/default | NAME |
| 7 | `Device:` combobox + `Re-check` + status | `  Device:` same + `Re-check` + status | NAME (leading spaces) |
| 8 | `Two stems: vocals and instrumental` | same | identical |
| 9 | `Stems` group with `Vocals` ... `Piano` checkboxes in one horizontal row | `  Stems:` label with the same six checkboxes in a 3-column grid | NAME (leading spaces), POSITION (layout) |
| 10 | `Also write the mix` | `Also write the mix (sum of the selected stems)` | NAME |

**Details**

- **NAME** — `Stem output folder` (`stem_separator/ui/setup_tab.py:169`) vs
  `Output Folder:` (`stem_separator_card.py:91`); `Demucs model:`
  (`setup_tab.py:207`) vs `  Model:` (`stem_separator_card.py:74, 147`);
  `Also write the mix` (`setup_tab.py:298`) vs
  `Also write the mix (sum of the selected stems)` (`stem_separator_card.py:246`). The
  card's `_row` helper prefixes two spaces and appends a colon to every row label
  (`stem_separator_card.py:67-75`).
- **POSITION (layout/grouping)** — the window groups fields under `Output`,
  `Model and device` and `Stems` (`setup_tab.py:166, 202, 262`); the card has no group
  headings and lays the six stem checkboxes out in a 3-column grid
  (`stem_separator_card.py:227-236`) instead of one row. The control order is the same on
  both surfaces.
- **VALUE** — all option lists, defaults and stems match through shared constants. One
  start-up value differs: the standalone window restores the last-used output folder from
  its own config key (`stem_separator/app.py:93-97, 115-117`); the card starts blank on a
  fresh profile (`master_driver/state/app_state.py:348`, comment: the driver must not
  guess a destination) and otherwise restores its own `stem_separator_output_dir` from the
  driver's card settings (§2.1).
- **PRESENCE** — the standalone window has `Guide: Include Subfolders`,
  `Guide: Output layout` and `Guide: Mix file`; the card has no guide link. The card shows
  a persistent required caption (`Required — each track gets its own subfolder here:
  vocals, drums, bass, other. At least one stem must be ticked.`, `stem_separator_card.py:116-127`);
  the window shows message boxes at Start (`stem_separator/app.py:267-278`). The card
  caption names only four stems although guitar and piano are also valid.

### 5.20 Waveform Editor

**Surfaces:** card `master_driver/ui/cards/waveform_editor_card.py:34-127`; standalone
`waveform_editor/ui/controls.py:179-531` and `waveform_editor/app.py:145-214, 1060-1099`.

The standalone window is an interactive waveform editor; the card models a batch script.
The two surfaces do not describe the same control set.

| # | Standalone window | Master Driver card | Class |
|---|---|---|---|
| 1 | `Edit script` Entry + `Apply script` button | `Edits (comma-separated):` Entry | NAME, POSITION |
| 2 | `Audio file` path + `Open`; `Selection (seconds)` `start` / `end` | — | PRESENCE |
| 3 | `Edit` group: `Fade curve`, buttons `Crop`, `Delete`, `Copy`, `Paste`, `Fade in`, `Fade out`; `Gain (dB)`; `Peak target (dBFS)` | — | PRESENCE |
| 4 | — | `Rewrite source files in place` Checkbutton | PRESENCE |
| 5 | — | `Output folder (optional):` Entry + `Browse` | PRESENCE |
| 6 | — | `Output format:` Combobox `auto`, `wav`, `flac` | PRESENCE, VALUE |
| 7 | `Playback and A/B`: `Level match original and edited`; `Save`: `Save As...`, `Save over original`, `Undo save`, `Dry run` | — | PRESENCE |

**Details**

- **NAME** — `Edit script` (`waveform_editor/ui/controls.py:258`) vs
  `Edits (comma-separated):` (`waveform_editor_card.py:47`).
- **POSITION** — the card puts its edit field first, then the in-place switch, output
  folder and output format (`waveform_editor_card.py:47-105`). The window places
  `Edit script` after the Audio file, Selection and Edit groups and before View/Playback/
  Save (`controls.py:388-495`). The card's in-place choice precedes the output destination,
  while the window's `Save As...` precedes `Save over original`.
- **VALUE** — `Output format:` is `auto`, `wav` or `flac` on the card; the standalone
  window has no format control (`auto` is only a launch argument/default) and its Save As
  dialog accepts `.wav`/`.flac` only. Edit-script grammar is shared (`options_error` /
  `parse_edit_text`), so accepted edits match. Defaults agree (`""`, empty output,
  `auto`, False).
- **PRESENCE** — the card adds three visible inputs the window has no widgets for:
  `Rewrite source files in place`, `Output folder (optional):` and `Output format:` (all
  three exist only as launcher arguments in the window; `--in-place` only changes the
  status sentence). The window has selection start/end, `Fade curve`, `Gain (dB)`,
  `Peak target (dBFS)` and the discrete edit buttons, none of which the card exposes; the
  card replaces them with the single free-text edit script. Both share the
  `Guide: Overview` link and the edit-script defaults.
- **Scope:** absent on both.

---

## 6. UNDO and REFINE tabs

### 6.1 Undo Tag Edits (UNDO tab)

**Surfaces:** card `master_driver/ui/cards/undo_tag_edits_card.py:40-66`, rendered by
`master_driver/ui/undo_tab.py:30-42`; standalone `audio_suite_shared/undo_gui.py:203-561`
(launched by `Undo_Tag_Edits.pyw`).

**No tool parameters on either surface**, so there are no NAME, POSITION or VALUE
differences to report. The card has a title, `Guide: Overview` and an `Open Undo` button;
the window has the title, `Guide: What can be undone`, a `Recent runs:` list, a `What this
will do:` preview, action buttons (`Undo Selected Run`, `Refresh`, `Glossary`, `Help`,
`Quick Help`) and a status label. The guide-link wording and target differ
(`undo_tag_edits.overview` vs `undo_tag_edits.what_can_be_undone`), which is a
non-parameter difference.

### 6.2 Audio Refinery (embedded REFINE tab vs standalone window)

**Surfaces:** Master Driver embed `master_driver/ui/refinery_tab.py:100-270` calling
`audio_refinery/ui/setup_tab.build(embedded=True)`; standalone
`audio_refinery/ui/setup_tab.py:436-870` (`embedded=False`) and
`audio_refinery/app.py:173-201`.

Both surfaces call the **same** `setup_tab.build()` implementation, so every stage
parameter label, option, range and default is identical by construction. The differences
below come from the embed wrapper:

- **PRESENCE (stage parameter controls hidden in the driver):**
  1. `Pop & Click Remover` -> `Execution Mode:` (`Dry Run` / `Live Update`) exists
     standalone (`pop_click_remover/ui/setup_tab.py:160-179`) and is omitted when embedded
     (`audio_refinery/ui/setup_tab.py:956-959`, `run_mode = None`).
  2. `Silence Trimmer / Fader` -> `Execution Mode:` (`Dry Run` / `Live Update`) exists
     standalone (`silence_trimmer/ui/setup_tab.py:168-185`) and is omitted when embedded
     (`audio_refinery/ui/setup_tab.py:1014-1019`).
  3. `Audio Normaliser` -> `Select Mode:` (`Dry Run`, `Normalize`, `Lossless Normalize`)
     exists standalone (`audio_normalizer/ui/setup_tab.py:167-181`) and is omitted when
     embedded (`audio_refinery/ui/setup_tab.py:2193`).
- **PRESENCE (shared/global):** the standalone window has the `Audio Refinery` title,
  `Guide: Stage order` and the `Presets:` row (label, combo, `Save`, `Delete`); the driver
  passes no preset arguments and hides the title. The driver adds a `SELECT ALL` checkbox
  in the run-control strip (`refinery_tab.py:184-245`) and forces every stage enable
  checkbox to the SELECT ALL default (unchecked) at startup
  (`refinery_tab.py:250-270`), overriding the persisted stage selections the standalone
  window would show.
- **NAME (action, not a parameter):** start button `BEGIN REFINERY`
  (`audio_refinery/ui/setup_tab.py:858`) vs `LAUNCH REFINERY` (`refinery_tab.py:179`).
- **POSITION:** no parameter order change; both follow the fixed stage order and put
  `Output folder (blank = in-place):` after `Include subfolders` and before `Best Audio`.
  The driver wraps that row in an extra padded frame (`refinery_tab.py:100-111`); the label
  is unchanged.
- **VALUE:** all stage labels, options, ranges and defaults match through the shared
  builder. The three omitted stage mode selectors are the only value-bearing controls not
  present in the driver.

---

## 7. Cross-cutting causes

1. **Two hand-written presentations of one parameter set.** Most tools define the option
   values once (good) but write the label, widget and order separately in the standalone
   window and in the card (the source of every NAME and POSITION finding). Where a shared
   helper exists for one side (for example `ui_common.slider_row` or the card's
   `add_slider_row`), it appends colons and uses its own geometry, so even identical intent
   can produce different displayed text.
2. **Cards are batch summaries, windows are interactive workspaces.** Several card authors
   deliberately reduced a rich window control to a single field for batch use
   (`Stages (optional):`, `Segments (comma names):`, the Tag Editor card). The reductions
   were not documented as deliberate exceptions, and in several cases they make a valid
   window input impossible on the card (multi-line pattern templates, the stage list,
   region list).
3. **Raw ids leak to cards.** Because card state often stores the CLI token (`mono_mean`,
   `midpoint`, `copy`, `flac`), binding the state variable directly to a Combobox exposes
   the token. The windows solved this with a label -> id map; the cards did not always do
   the same.
4. **Different validators and defaults.** Some mismatches are functional, not cosmetic:
   the fingerprinter's max-length step, the converter's overwrite list/default, the
   stem separator's output-folder default, the tag field updater's initial pattern set,
   and the missing fingerprinter/refinery controls. These are the highest-value fixes.
5. **The suite's shared shell is intentionally asymmetric.** The standalone windows share
   `BaseSetupFrame` (run controls, presets, scope, guide links) while cards share
   `build_card_shell` (header toggle, scope row, one guide link). These can stay different,
   but they should be documented so the parity lock does not treat them as drift.
6. **Independent persistence of one setting.** The Master Driver stores card variables in
   a nested `card_settings` block while each window stores top-level per-tool keys
   (`audio_suite_shared/suite_config.py:512-522`; `master_driver/app.py:139`). Both
   surfaces remember values, but not the same copy, so the same control can open at
   different values on the two surfaces after use (§2.1). A canonical parameter definition
   should also settle the one saved store for the setting.

---

## 8. Follow-up shape

A remediation plan would need, at minimum:

1. **Decide the canonical wording per tool** (the standalone labels in most cases, with
   the specific exceptions listed in the tables above).
2. **Move each tool's parameter presentation into one shared definition** and render both
   surfaces from it, starting with the five tools whose raw ids are shown on cards
   (Channel Tools, Track Splitter, File Reorganizer, CD Ripper, Album Art Normalizer),
   the converter's overwrite rule, and the fingerprinter's missing controls and step.
3. **Close or document every PRESENCE gap**, with Tag Editor, Audio Fingerprinter, CD
   Ripper, Audio Refinery (three stage modes), Restoration and Waveform Editor first.
4. **Align widget kinds and bounds** for workers, analysis duration, lyric source and the
   tag pattern editors.
5. **Add a parity lock** that builds both surfaces and compares displayed labels, order,
   option strings, ranges/steps/defaults and bound variables, with documented exceptions
   for deliberate shell differences (presets, run controls, guide links).
6. **Update the user guides** wherever the canonical label or option text changes.

No product, test, guide or configuration change was made by this audit.
