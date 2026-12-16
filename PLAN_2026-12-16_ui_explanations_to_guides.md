# PLAN_2026-12-16 — Guides own the explanations: move UI help text behind section links

Status: **Approved by Terry (2026-12-16).** Phases 1–7 are implemented.
Every inventory finding below was read from the tree and existing tests on
2026-12-16.
Owner: Terry. Reviewer: Buffy.

Terry's goal is two things at once: free desktop space in the windows, and make
the User Guides the one version of the truth. This plan inventories the
explanatory and hint text in the user-facing windows, keeps labels and safety
warnings, replaces the explanations with small links to an exact guide section,
and closes the guide gaps before any UI text is removed.

## Ground rules

1. **No loss.** Every explanation reachable today stays reachable: in the
   guide, or through a link that opens that guide section. No feature, control,
   warning, or recovery route is removed.
2. **One fact has one home.** The guide holds the explanation. UI text that
   repeats or paraphrases it becomes a link. A new second copy is not allowed.
3. **Essential controls and safety stay.** Control labels, short state labels,
   validation requirements, safety warnings, live rule lines, and runtime
   recovery notices stay in the UI. They are listed in the inventory as `K`.
4. **The window must not grow.** A replacement link is one short line, placed
   where the removed text was or at the control it explains. No replacement
   uses a wrapped paragraph.
5. **Simple and robust.** The deep link works from the installed copy without
   requiring Microsoft Word, LibreOffice, or a new runtime dependency.
   `python-docx` is a `dev` dependency only; the installer ships `.docx` files,
   not Markdown or `python-docx`.
6. **Shared implementation first.** One link registry, one link widget, one
   section reader, one guide path resolver. Do not add a second guide map or a
   second renderer.
7. **Guides first, then UI.** In every phase, write and render the guide
   addition before removing the UI block it replaces. Never delete an
   explanation while its destination section is missing.
8. **Guide and release hygiene.** Edit the Markdown source; regenerate `.docx`
   with `python utilities/build_user_guides.py`; `--check` must stay green.
   User-facing changes go in `CHANGELOG.md`; tests, tooling and refactors go in
   `TECHNICAL_CHANGELOG.md`; both under `[Unreleased]`, grouped by the Keep a
   Changelog category. Every changed file carries a release line
   `Changed in <version> (PLAN_2026-12-16 ...)`; see D8.

## Evidence

Read from the tree on 2026-12-16; no window was launched.

| Fact | Where |
|---|---|
| 33 per-tool guides plus the suite reference pages, each one Markdown source and one `.docx` artefact | `documentation/user_guides/individual_programs/*/*_User_Guide.md`, `documentation/user_guides/reference/*.md` |
| The renderer has no link or bookmark syntax; it draws headings as Word styles (`Heading1`, `Heading2`, `Heading3`), paragraphs, lists, tables, callouts, code boxes and figures | `utilities/build_user_guides.py` dialect and `guide_sources()` |
| The Word file is what Help opens; `open_help` hands the `.docx` to the OS (`os.startfile` / `open` / `xdg-open`) with no fragment or anchor argument | `audio_suite_shared/platform_utils.py::open_help` |
| Help > Glossary has one explicit route; every shell window has Glossary beside Help | `platform_utils.GLOSSARY_GUIDE`, `ui_common.UIHelperMixin._open_glossary_standard`, `suite_app._build_ui` |
| The installed payload stages only `.docx` guides, not their Markdown sources | `packaging/build_installer.ps1::$PayloadGuideGlobs`; `packaging/BUILD_INSTALLER.md` |
| `python-docx` is in the `dev` extra only, not in `dependencies` | `pyproject.toml` |
| The shared shell ships 27 tools with a `run_summary` line under the Setup heading and in Quick Help | `suite_app.py::_setup_summary`, `_quick_help`; 27 `run_summary` attributes |
| Quick Help is a Tk page with four shared steps plus the Help/Glossary sentence | `audio_suite_shared/suite_app.py::_quick_help` |
| Shared helper captions exist once and are shown in many tools: the recursive off-caption `(off scans the selected folder only)` and the duration caption `(Lower values = faster processing, less accuracy)` | `audio_suite_shared/ui_common.py` |
| Master Driver Utility cards render 21 run-order sentences and one mode note on two cards | `master_driver/ui/card_order.py::RUN_ORDER_NOTES`; `album_art_normalizer_card.py`, `cd_ripper_card.py` |
| There are no UI tooltips in the application; "tooltip" in the tree refers to the CLI/manifest description | `code_search` across `./` on 2026-12-16 |
| Many guides already quote the UI captions word for word, especially Setup bullets; those items need a link, not a guide edit | e.g. `album_art_normalizer`, `duplicate_finder`, `lyrics_manager`, `replaygain_analyzer`, `restoration`, `audio_refinery`, `audio_fingerprinter` guides |
| The old standalone DSP UIs are embedded in Audio Refinery; `CustomDspPanel` is reachable, while `audio_enhancer._SetupFrame` and the standalone silence-trimmer parallel path are not built by a current launcher | `audio_refinery/ui/setup_tab.py` imports and calls `declick_ui.build_config_panel`, `trim_ui.build_config_panel`, `normalise_ui.build_config_panel`, `enhancer_ui.CustomDspPanel` |
| `undo_gui.py` still names retired tools (Noise Reduction, Pop & Click Remover) in its intro; the Undo Tag Edits guide has the same stale wording | `audio_suite_shared/undo_gui.py:413`; `Undo_Tag_Edits_User_Guide.md > What Can Be Undone` |
| The BPM range hint says the detected BPM "will be constrained" to the range, while the guide says a measured outside-range tempo is tagged as measured and the range only chooses an octave-equivalent reading | `bpm_analyzer/ui/setup_tab.py:154`; `BPM_Analyzer_User_Guide.md > Detection Behaviour` |

## Counting rule and terms

An **item** is one distinct explanatory or hint text block at its source
location. Verbatim copies of the same block (for example a card caption copied
from the window, or the same `run_summary` shown on Setup and in Quick Help)
count once, with both locations named. A compound label counts as one item: the
essential control words stay and the explanatory clause moves. A split label
built from adjacent widgets counts once. Ordinary one-off error strings,
validation dialogs, counters and progress labels are not explanatory items and
stay by default; recurring explanatory notices and status lines are included.

Decisions:

- **K — keep**: the control label, safety warning, validation requirement,
  live state/rule line, or runtime recovery notice stays in the UI. Where it is
  missing from the guide, add the guide coverage too.
- **L — replace with link**: the guide already contains the explanation. Remove
  the UI block and put a compact link in its place.
- **M+L — move and link**: the explanation is not yet in the guide. Add it to
  the named guide section, render the `.docx`, then remove the UI block and put
  a compact link in its place.

There are **174 items** in the inventory: **13 kept**, **130 replaced with an
existing guide section**, and **31 moved and linked**. There are **35 guide
gaps**: 31 moved-and-linked items plus 4 kept notices/assumptions whose guide
coverage is still missing. **161 items** are moved or replaced and therefore
appear in the moved-text ledger (Section 5).

Out of scope: the two dormant legacy panels named above. No current launcher
builds them, so they are not user-facing today. Leave them untouched in this
work (D9).

| Group | Items | K | L | M+L | Gaps |
|---|---:|---:|---:|---:|---:|
| Shared shell and shared helpers | 4 | 0 | 2 | 2 | 2 |
| Tool Setup summaries (`run_summary`) | 27 | 0 | 27 | 0 | 0 |
| Per-tool module UI | 91 | 6 | 77 | 8 | 10 |
| Master Driver shell and cards | 52 | 7 | 24 | 21 | 23 |
| **Total** | **174** | **13** | **130** | **31** | **35** |

## 1. Inventory

Short guide names in the target column refer to the tool's guide and the named
section; a `Gxx` reference points to the gap table in Section 2. `B` = explains
program behaviour; `H` = hints at a parameter or control.

### 1.1 Shared shell and shared helpers

| ID | Source | Text | Type | Decision | Target / gap |
|---|---|---|---|---|---|
| SH-01 | `suite_app.py::_quick_help` | `Quick Help` body: "1. Setup: choose the folder and the settings. Dry Run only writes a report and changes no file. / 2. Press Start. The Processing tab shows each file as it is done. / 3. Stop ends the run after the file being written. Nothing else is started. / 4. Results shows what happened. View Log opens the report, and Undo This Run puts the files back as they were. / The Help button opens the full guide, and Glossary explains the audio words." | B | M+L | Master Driver guide, `Stop, Help and Reports` > Quick Help; **G01** |
| SH-02 | `ui_common.py` shared recursive caption | "(off scans the selected folder only)" | H | L | Each guide, Setup > `Include subfolders` |
| SH-03 | `ui_common.py::_add_analysis_duration` | "(Lower values = faster processing, less accuracy)" | H | L | Each analysis guide, Setup > `Analysis Duration` |
| SH-04 | `audio_suite_shared/undo_gui.py:413` intro paragraph | "Every time you run a tag-editing tool, Audio Suite saves a copy of the tags exactly as they were before that run. Tools that repair audio in place (Noise Reduction, Pop & Click Remover) save the whole file instead, so undoing one of those runs brings back the original audio byte for byte. Choose a run below and restore your files to the way they were before it happened." | B | M+L | Undo Tag Edits guide, `What Can Be Undone`; correct retired names; **G02** |

### 1.2 Tool Setup summaries (`run_summary`)

Each block appears on the tool's Setup tab under the heading and in the shared
Quick Help page. All are `B`, all are `L` to the tool guide's `Overview` (the
guide already explains the same run in full). Setup keeps a single compact
`Guide` link, and Quick Help becomes a section index.

| ID | Module | Text |
|---|---|---|
| RS-01 | `album_art_normalizer` | "Rewrites each file's embedded cover art at the size you choose. Dry Run only writes the report; Live Update changes the images." |
| RS-02 | `album_art_sync` | "Finds album art for each album and embeds it in the files. Dry Run only reports; Live Update writes the art." |
| RS-03 | `album_genre_tagger` | "Reads each album's genres and writes one shared genre in Live Update. Dry Run only shows what it would write." |
| RS-04 | `artwork_extractor` | "Writes each file's embedded cover beside it as a separate image file. Dry Run only reports what it would write." |
| RS-05 | `asx_extractor` | "Reads .asx playlist files and copies the audio they list into one folder. Dry Run only lists what it finds." |
| RS-06 | `audio_fingerprinter` | "Reads an audio fingerprint of each file and looks it up online. Dry Run only reports; Live Update writes the matches it finds into the tags." |
| RS-07 | `audio_joiner` | "Joins the folder's segments, in the order set below, into one file. The source files are left alone." |
| RS-08 | `bpm_analyzer` | "Measures the tempo of each file. Dry Run only writes the report; Live Update writes the BPM tag." |
| RS-09 | `channel_tools` | "Applies one channel change (swap, mono, left or right) to every file in the folder, in place." (Guide Overview is current and broader; link there, do not move this stale summary.) |
| RS-10 | `cue_sheet` | "Writes one CUE sheet that lists the folder's tracks in order. It writes the sheet file only; your audio files are not changed." |
| RS-11 | `duplicate_finder` | "Finds duplicate files by audio fingerprint and shows the groups. Live Update applies the handling you choose below." |
| RS-12 | `file_reorganizer` | "Copies files into folders built from their tags. Dry Run shows the plan; Live Update copies or moves the files." |
| RS-13 | `genre_sync` | "Picks one genre for each album from its artist and album genres, then writes it to every file. Dry Run only reports the choice." |
| RS-14 | `key_detector` | "Reads the musical key of each file from its audio. Dry Run only reports; Live Update writes the key tag." |
| RS-15 | `library_stats` | "Reads the tags of every file and counts what the library holds. It changes no file." |
| RS-16 | `lyrics_manager` | "Looks up lyrics for each file and saves them in the tags in Live Update. Dry Run only reports what it finds." |
| RS-17 | `metadata_scrubber` | "Removes the tags you do not keep from each file. Dry Run reports what it would remove; Live Update writes the change." |
| RS-18 | `mood_analyzer` | "Reads a mood from each file's audio. Dry Run only reports; Live Update writes the mood tag." |
| RS-19 | `music_format_converter` | "Converts each file in the folder to the format you choose. Your original files stay unless you tick Delete originals." |
| RS-20 | `pitch_time` | "Changes the speed or the pitch of each file and writes a new copy beside it. The original files stay as they are." |
| RS-21 | `replaygain_analyzer` | "Measures how loud each file is. Dry Run only reports the result; Live Update writes the loudness tags the player reads." |
| RS-22 | `restoration` | "Repairs clipped peaks and crackle in each file. Dry Run only reports; Live Update rewrites the file in place." (Guide Overview covers all four modes; link there.) |
| RS-23 | `stem_separator` | "Splits each file into separate instrument stems and writes them to the output folder. Your source files are not changed." |
| RS-24 | `tag_editor` | "Scans the folder into a grid you can edit. Dry Run shows what would change; Live Update writes the tags you changed." |
| RS-25 | `tag_field_updater` | "Fills tag fields from the rule you set. Dry Run shows the changes first; Live Update writes them to the files." |
| RS-26 | `tempo_analyzer` | "Reads the tempo of each file in the folder. Dry Run only reports it; Live Update writes the tempo to the file's tags." |
| RS-27 | `track_splitter` | "Finds the silent gaps in each recording and writes one new file per track. Your source files are left as they are." |

### 1.3 Per-tool module UI

| ID | Module / source | Text | Type | Decision | Target / gap |
|---|---|---|---|---|---|
| AN-01 | `album_art_normalizer/ui/setup_tab.py:98` | "Select the folder containing .mp3 or .flac files whose embedded artwork you want to resize to a consistent standard." | H | L | Album Art Normalizer > `GUI Tabs > Setup` |
| AN-02 | `album_art_normalizer/ui/setup_tab.py:121`, `master_driver/ui/cards/album_art_normalizer_card.py:43` | "Artwork that does not match the chosen size will be centre-cropped and resized. folder.jpg (if present) is always normalised to 1000×1000." | B | L | Album Art Normalizer > `Image Processing Rules` / `folder.jpg` |
| AG-01 | `album_genre_tagger/ui/setup_tab.py:120` | "(Minimum percentage of files that must have TITLEGENRE tag)" | H | L | Album Genre Tagger > `GUI Tabs > Setup` |
| AG-02 | `album_genre_tagger/ui/setup_tab.py:132` | Info panel: "This tool extracts TITLEGENRE tags from every supported audio file (MP3, FLAC, OGG, M4A, MP4, Opus, WAV, AIFF, AIF), consolidates them into unique, sorted values, and writes them to ALBUMGENRE and ALBUMDERIVED tags. Tags used: MP3, WAV, AIFF, AIF - ID3 TXXX:TITLEGENRE / ALBUMGENRE / ALBUMDERIVED FLAC, OGG, Opus - Vorbis TITLEGENRE / ALBUMGENRE / ALBUMDERIVED M4A, MP4 - iTunes freeform TITLEGENRE / ALBUMGENRE / ALBUMDERIVED" | B | L | Album Genre Tagger > `Supported Input and Output` |
| AE-01 | `artwork_extractor/app.py:222` | "(.jpg or .png follows the image's own format)" | H | L | Artwork Extractor > `Setup Tab > Sidecar name` |
| AE-02 | `artwork_extractor/app.py:261` | "Each file's embedded cover is written beside it as 'cover.jpg' or 'cover.png', chosen from the image's own bytes rather than the container's claim. An existing sidecar is kept unless 'Replace an existing sidecar' is ticked, because overwriting a curated cover destroys the better copy. A dry run writes the report and no sidecar." | B | L | Artwork Extractor > `What Gets Written` |
| AX-01 | `asx_extractor/ui/setup_tab.py:108` | "find .asx playlists in sub-folders" | H | L | ASX Playlist Extractor > `GUI Tabs > Setup > Include subfolders` |
| AF-01 | `audio_fingerprinter/ui/setup_tab.py:255` | "Get a free application key by registering an application at https://acoustid.org/my-applications (the key shown at acoustid.org/api-key is the per-user key, only for fingerprint submission). Keys are stored encrypted in the suite config; the ACOUSTID_API_KEY environment variable overrides the stored value." | H/B | M+L | Audio Fingerprinter > `Prerequisites` and `GUI Setup > AcoustID API Key`; **G03** |
| AF-02 | `audio_fingerprinter/ui/setup_tab.py:282` | "Write AcoustID tags to matched files (requires Live Update)" | H | L | Audio Fingerprinter > `GUI Setup` |
| AF-03 | `audio_fingerprinter/ui/setup_tab.py:294` | "Also write MusicBrainz identifiers (track / artist / album) on a match — needs the option above and Live Update. The album ID is written only when one release is unambiguous" | H | L | Audio Fingerprinter > `GUI Setup` / `Tags and Key Storage` |
| AF-04 | `audio_fingerprinter/ui/setup_tab.py:311` | "Query MusicBrainz directly — retrieve the recording's ISRCs and release facts, and let MusicBrainz break an AcoustID near-tie the file's own tags could not settle (one request per second)" | H/B | L | Audio Fingerprinter > `AcoustID Matching` / `MusicBrainz Enrichment and ISRCs` |
| AF-05 | `audio_fingerprinter/ui/setup_tab.py:329` | "Also write the retrieved ISRCs — needs MusicBrainz lookup and tag writing above, and Live Update" | H | L | Audio Fingerprinter > `GUI Setup` / `MusicBrainz Enrichment and ISRCs` |
| AF-06 | `audio_fingerprinter/ui/setup_tab.py:345` | "Submit the files' own ISRCs to MusicBrainz — needs the MusicBrainz lookup above; a Dry Run shows the exact XML payload instead of posting it" | H/B | L | Audio Fingerprinter > `Submitting ISRCs to MusicBrainz` |
| AF-07 | `audio_fingerprinter/ui/setup_tab.py:407` | "A submission creates a pending edit in your MusicBrainz account: new edits stay open for review for 7 days and the account's email must be verified. Only ISRCs the files' tags already carry are sent, minus those already registered. The token is stored encrypted; the MUSICBRAINZ_TOKEN environment variable overrides it." | B | L | Audio Fingerprinter > `Submitting ISRCs to MusicBrainz` |
| AF-08 | `audio_fingerprinter/ui/setup_tab.py:424` | "Album Match — cluster each folder's lookups by MusicBrainz release group; tag only when the album is decided (ambiguous albums are left untagged)" | H/B | L | Audio Fingerprinter > `AcoustID Matching` / `GUI Setup` |
| AJ-01 | `audio_joiner/app.py:218` | "A straight join is a stream copy when every segment shares the first file's codec and parameters; otherwise every segment is re-encoded to the first file's rate and channel count, and the report says so. A gap inserts silence at each boundary; a crossfade overlaps them with an equal-power fade." | B | L | Audio Joiner > `Overview` / `Boundary Settings` |
| ANo-01 | `audio_normalizer/ui/setup_tab.py:271` (shown in Audio Refinery Audio Normaliser stage) | "(Files within ± tolerance of target will be skipped)" | H | L | Audio Refinery > `Audio Normaliser` |
| AR-01 | `audio_refinery/ui/plugins_panel.py:209` | "Each plugin renders in its own worker; a failure skips it for the rest of the run." | B | L | Audio Refinery > `Plugins` |
| AR-02 | `audio_refinery/ui/plugins_panel.py:494` | "No parameters known for this plugin yet - Scan plugins… reads the ones a metadata loader reports." | H/B | M+L | Audio Refinery > `Plugins`; **G05** |
| AR-03 | `audio_refinery/ui/results_tab.py:97` | "Album report — every track measured once, before the run. The same table is written to refinery_album.csv." | B | L | Audio Refinery > `Audio Normaliser` / `The Results Tab` |
| AR-04 | `audio_refinery/ui/setup_tab.py:635` | "scan every folder beneath the chosen one (off = this folder only)" | H | L | Audio Refinery > `Include Subfolders` |
| AR-05 | `audio_refinery/ui/setup_tab.py:681` | "Never changes a stage switch, a preset or a delivery target" | B | M+L | Audio Refinery > `Best Audio`; **G06** |
| AR-06 | `audio_refinery/ui/setup_tab.py:516` | "Single-pass pipeline: Declick → Trim → Noise Reduction → EQ → Dynamics → Enhance → Normalise" | B | L | Audio Refinery > `Overview` / `The Setup Tab` |
| AR-07 | `audio_refinery/ui/setup_tab.py:1113` | "Stream copy (frame-accurate, no re-encode)" | H | L | Audio Refinery > `Silence Trimmer / Fader` |
| AR-08 | `audio_refinery/ui/setup_tab.py:1126` | "Exact keeps the range you enter: start plus end, or start plus duration. A stream copy keeps the source's own frames, so the cut lands on a frame boundary and it cannot run beside the other stages." | B/H | L | Audio Refinery > `Silence Trimmer / Fader` |
| AR-09 | `audio_refinery/ui/setup_tab.py:1392` | "Auto measures each file and names the stretch in the run report; untick it to keep the region below." | H | L | Audio Refinery > `Noise Reduction` |
| AR-10 | `audio_refinery/ui/setup_tab.py:1429` | "Allow 16-bit output (narrow a wider source)" | H | L | Audio Refinery > `Noise Reduction` |
| AR-11 | `audio_refinery/ui/setup_tab.py:1445` | "The model is trained on speech, so it attenuates tonal content: lower the amount to blend the source back in. It writes 16-bit audio, so a wider source is refused unless the opt-in above is ticked; the spectral engine keeps the source's bit depth." | B/H | L | Audio Refinery > `Noise Reduction` |
| AR-12 | `audio_refinery/ui/setup_tab.py:1641` | "Bypass (keep the bands, leave the signal unchanged)" | H | L | Audio Refinery > `Parametric EQ` |
| AR-13 | `audio_refinery/ui/setup_tab.py:2129` | "The run log reports the reduction it measured, not the reduction these settings ask for, and an out-of-range value is refused here before any file is touched." | B | L | Audio Refinery > `Dynamics` |
| AR-14 | `audio_refinery/ui/setup_tab.py:2274` | "Playlist loudness targets integrated loudness in LUFS. Peak targets the true peak in dBTP with one static gain, so the file's dynamics stay as they are; a gain that would pass full scale is limited rather than clipped. Peak mode and album loudness cannot be combined." | H/B | L | Audio Refinery > `Audio Normaliser` |
| AR-15 | `audio_refinery/ui/setup_tab.py:2309` | "Lossless rewrites an MP3's global gain and re-encodes nothing; other formats fall back to the loudnorm re-encode." | H/B | L | Audio Refinery > `Audio Normaliser` |
| AR-16 | `audio_refinery/ui/setup_tab.py:2328` | "Album loudness (one gain for the whole folder)" | H | L | Audio Refinery > `Audio Normaliser` |
| AR-17 | `audio_refinery/ui/setup_tab.py:2341` | "Measures the folder as one album and moves every track by that single gain, so the album's relative levels survive. A track that would exceed the true-peak ceiling is limited on its own and named in the run log." | B | L | Audio Refinery > `Audio Normaliser` |
| AR-18 | `audio_refinery/ui/setup_tab.py:1795` | "matplotlib is not installed, so the response curve is unavailable." | Runtime notice | K | Audio Refinery > `Parametric EQ` / `System Requirements`; **G07** |
| AR-19 | `audio_enhancer/ui/setup_tab.py:437` | "Changes apply immediately — press BEGIN ENHANCEMENT in the main window when you are happy with them." | B/H | M+L | Audio Refinery > `Audio Enhancer`; correct button name to BEGIN REFINERY; **G08** |
| BP-01 | `bpm_analyzer/ui/setup_tab.py:154` | "(Detected BPM will be constrained to this range)" | H | L | BPM Analyzer > `Detection Behaviour`; stale/contradicted wording, remove and link (Section 2.2) |
| BP-02 | `bpm_analyzer/ui/setup_tab.py:172` | "(Lower values = faster processing, less accuracy)" | H | L | BPM Analyzer > `Setup > Analysis Duration` |
| CD-01 | `cd_ripper/ui/format_config_panel.py:122` | "Twice (re-read, no internet) · AccurateRip (DB cross-check) · Off (no check)" | H | L | CD Ripper > `Verification Modes` |
| CD-02 | `cd_ripper/ui/metadata_config_panel.py:105` | "Tracks (double-click Title or Artist to edit):" | H | L | CD Ripper > `Setup & Lookup` |
| CD-03 | `cd_ripper/ui/results_tab.py:110` | "Double-click a row to reveal the file in Explorer. Re-rip runs only the flagged tracks — nothing is retried automatically." | B/H | L | CD Ripper > `Results` / `Re-rip` |
| CD-04 | `cd_ripper/ui/setup_tab.py:109` | "ℹ Insert a CD and click Read Disc to read the TOC and look up metadata. • Double-click any track title or artist name to edit it inline. • Use Apply to all tracks to push album/artist/year/genre to every track. • Administrator rights are required for raw CD audio extraction." | B/H | L | CD Ripper > `Setup & Lookup` |
| CD-05 | `cd_ripper/ui/drive_config_panel.py:226` | "Drive appears to populate C2 error flags rather than zero-filling them (weak positive evidence -- not certainty)." | B | L | CD Ripper > `C2 Reliability Diagnostic` |
| CD-06 | `cd_ripper/ui/drive_config_panel.py:231` | "C2 field was all-zero on this test. That's consistent with either a clean read or a drive that doesn't really support C2 -- this result alone can't tell them apart unless a later read differs." | B | L | CD Ripper > `C2 Reliability Diagnostic` / `Troubleshooting` |
| CD-07 | `cd_ripper/ui/drive_config_panel.py:239` | "Audio data differed between the two test reads -- this location wasn't a valid test spot (or there's a real read problem here). Try again on a different track or disc." | B | L | CD Ripper > `C2 Reliability Diagnostic` / `Troubleshooting` |
| CT-01 | `channel_tools/app.py:278` | "Files are rewritten in place through the shared workflow: tags survive, a lossless source keeps its bit depth, a live write can be undone, and an operation that changes nothing writes nothing. Mid/side and width need stereo input; a surround file is folded only by the documented BS.775 operation, never silently." | B | L | Channel Tools > `Overview` / `Supported Audio` / `The Rules` |
| CS-01 | `cue_sheet/app.py:225` | "One FILE block is written per track, numbered from the file's track tag, then its 'NN - Title' name, then its position. An existing sheet at the target path is replaced; a dry run writes the report and leaves the sheet alone." | B | L | CUE Sheet Generator > `Overview` / `Setup` |
| DF-01 | `duplicate_finder/ui/setup_tab.py:194` | "off fingerprints only (the original behaviour). only groups files whose bytes or decoded samples are identical and never runs the fingerprint calculator. also reports both kinds in one run. Hashing decodes every file, so only and also cost more time than a fingerprint scan." | H/B | L | Duplicate Finder > `Exact Matching` |
| DF-02 | `duplicate_finder/ui/setup_tab.py:242` | "Quarantine folder (used only by Move to quarantine):" | H | L | Duplicate Finder > `Setup` > Quarantine |
| DF-03 | `duplicate_finder/ui/setup_tab.py:272` | "A dry run reports every duplicate it found and changes nothing. Move to quarantine records the move for Undo Tag Edits; delete and the ASX-stub replacement send the duplicate to the Recycle Bin, and the stub can be restored by the ASX Playlist Extractor. The kept copy is never modified." | B | L | Duplicate Finder > `Safety and Recovery` |
| DF-04 | `duplicate_finder/ui/setup_tab.py:162,164` | "Lower is stricter: two files are one recording only when their fingerprints agree within this bit-error rate. The default [0.10] was measured on a reference set where the same recording at different bitrates scored 0.0000-0.0002 and the closest distinct recording scored 0.1580." | H/B | L | Duplicate Finder > `Similarity Threshold` |
| FR-01 | `file_reorganizer/app.py:325` | "(Dry Run previews; switch Mode to Live Update to write)" | H | L | File Reorganizer > `Setup` |
| GS-01 | `genre_sync/ui/setup_tab.py:100` | Info panel: "This tool sets the Genre (TCON) field based on custom genre fields. Priority Rules: 1. TITLE GENRE (always used if present) 2. If Album Artist = 'Various Artists', use ARTIST GENRE (fallback: ALBUM GENRE). 3. Otherwise use ALBUM GENRE (fallback: ALBUM ARTIST GENRE). 4. If none exist, leave Genre unchanged." | B/H | L | Genre Sync > `Genre Resolution Rules` |
| KD-01 | `key_detector/ui/setup_tab.py:61` | "(ProcessPoolExecutor bypasses GIL for chroma CQT)" | H | L | Key Detector > `Setup > Parallel Processing` |
| LS-01 | `library_stats/app.py:415` | "Read-only: the scan reads existing tags and writes no audio or tag data. Each scan writes its report beside the scanned folder." | B | L | Library Statistics > `Overview` / `Results Tab` |
| LS-02 | `library_stats/app.py:657` | "matplotlib not installed. Install with: pip install matplotlib" | Runtime notice | K | Library Statistics > `Charts Tab` / `Troubleshooting`; **G10** |
| LM-01 | `lyrics_manager/ui/setup_tab.py:157` | "(Files are matched by their artist and title tags)" | H | L | Lyrics Manager > `Setup > Lyric Source` |
| LM-02 | `lyrics_manager/ui/setup_tab.py:187` | "(Most tracks already contain lyrics; untick to overwrite)" | H | L | Lyrics Manager > `Setup > Skip files that already have lyrics` |
| LM-03 | `lyrics_manager/ui/setup_tab.py:208` | "(Plain text is stored via USLT / LYRICS / ©lyr; M4A/MP4 cannot hold synced LRC text)" | B/H | L | Lyrics Manager > `Overview` / `Setup` |
| MS-01 | `metadata_scrubber/ui/setup_tab.py:324` | "No custom tags found." | Empty-state status | K | Metadata Scrubber > `Tag Discovery` |
| MO-01 | `mood_analyzer/ui/setup_tab.py:18` | Info panel: "Mood is determined from the audio signal itself: tempo, spectral flux, zero-crossing rate and RMS energy estimate arousal; musical mode (major/minor), spectral brightness and low-band energy estimate valence. The valence–arousal point selects the 3 most-fitted mood words (e.g. “Energetic;Bright;Confident”) plus a 0–1 confidence score and a 1–6 energy band. Files that cannot be decoded or are near-silent are skipped; the rest are analysed in full." | B | L | Mood Analyzer > `Mood Model` / `Processing Behaviour` |
| MO-02 | `mood_analyzer/ui/setup_tab.py:78` | "(ProcessPoolExecutor bypasses GIL for CQT / FFT)" | H | M+L | Mood Analyzer > `Setup > Parallel Processing`; **G04** |
| MFC-01 | `music_format_converter/ui/setup_tab.py:176` | "⚠ FFmpeg not found! Please install FFmpeg to use this converter." | Runtime notice | K | Music Format Converter > `Troubleshooting` |
| MFC-02 | `music_format_converter/ui/setup_tab.py:202` | "Output Directory (leave empty for same as input):" | H | L | Music Format Converter > `Setup > Output Directory` |
| MFC-03 | `music_format_converter/ui/setup_tab.py:280` | "(Highest = best quality, larger files)" | H | M+L | Music Format Converter > `Quality Options`; **G09** |
| MFC-04 | `music_format_converter/ui/setup_tab.py:298` | "(source = keep the input's original sample rate)" | H | L | Music Format Converter > `Setup > Sample Rate` |
| MFC-05 | `music_format_converter/ui/setup_tab.py:356` | "⚠ Warning: Original files will be permanently deleted!" | Safety warning | K | Music Format Converter > `Safety and Recovery` |
| MFC-06 | `music_format_converter/ui/setup_tab.py:363` | "Normalize MP3 output to target loudness (lossless, no re-encode)" | H | L | Music Format Converter > `Setup` / `Conversion Behaviour` |
| MFC-07 | `music_format_converter/ui/setup_tab.py:384` | "(MP3 output only)" | H | L | Music Format Converter > `Setup > Normalise MP3 output` |
| MFC-08 | `music_format_converter/ui/setup_tab.py:391` | "Apply TPDF dither when reducing bit depth (WAV/AIFF)" | H | L | Music Format Converter > `Setup > Dither (TPDF)` |
| MFC-09 | `music_format_converter/ui/setup_tab.py:403` | "(recommended: prevents distortion when lowering depth; clear only if you need bit-identical legacy output)" | H | L | Music Format Converter > `Setup > Dither (TPDF)` |
| MFC-10 | `music_format_converter/ui/setup_tab.py:328` | "(WAV output only; auto = preserve the source depth)" | H | L | Music Format Converter > `Setup > Bit Depth` |
| PT-01 | `pitch_time/app.py:207` | "Tempo keeps the pitch and changes the length; Pitch keeps the length and changes the pitch. Each result is written beside its source under a name that carries the setting, so the original file is never replaced. The source's sample rate, channels, bit depth and tags are kept." | B | L | Pitch / Time > `Overview` / `What Is Preserved` |
| POP-01 | `pop_click_remover/ui/setup_tab.py:182` (shown in Audio Refinery Pop & Click Remover stage) | "Dry Run detects clicks without modifying files." | B | L | Audio Refinery > `Dry Run and Output Safety` / `Pop & Click Remover` |
| RG-01 | `replaygain_analyzer/ui/setup_tab.py:148` | "(-23.0 LUFS = broadcast standard, -14.0 LUFS = streaming loudness)" | H | L | ReplayGain Analyzer > `Setup` |
| RG-02 | `replaygain_analyzer/ui/setup_tab.py:157` | "Apply track gain losslessly to MP3 files (MP3Gain-style)" | H | L | ReplayGain Analyzer > `MP3 track gain` |
| REST-01 | `restoration/ui/setup_tab.py:185` | "One run applies one mode. `declip` rebuilds flat-topped peaks lost to a limiter; `decrackle` removes impulse clicks; `wowflutter` corrects pitch drift; `dereverb` removes a room's tail. The settings of the mode not chosen are ignored, so a file that needs several is several runs, each undoable on its own." | B | L | Restoration > `Overview` / `Setup` |
| REST-02 | `restoration/ui/setup_tab.py:208` | "A plateau is only repaired when the samples either side are cleaner than it, and only when the reconstruction can rise above it without exceeding full scale. Everything else is reported as skipped and left byte-identical, so a file with no clipping is never rewritten." | B | L | Restoration > `How Detection Works` / `How the Repair Works` |
| REST-03 | `restoration/ui/setup_tab.py:232` | "A click is a sample that stands 4x above the local median (+12 dB), ends within the width shown, and is louder than the audio either side of it — which is why a drum hit is not a click. The run reports the impulse count and the peak residual it measured before and after, and a repair that does not beat the source is not written." | B/H | L | Restoration > `De-crackle` |
| REST-04 | `restoration/ui/setup_tab.py` | "Wow and flutter are pitch modulation, so the repair time-warps the audio to a steady speed and reports the pitch drift it measured before and after. A file whose drift is below the value shown is left untouched: there is nothing to correct, and resampling it would only cost quality." | B | M+L | Restoration > `Wow and flutter > How it corrects`; **G11** |
| REST-05 | `restoration/ui/setup_tab.py` | "The room's decay, as the time its tail takes to fall 60 dB. The repair subtracts the tail it predicts from that decay and reports the late/early ratio, the tilt and the pre-echo it measured. A file with no decaying tail - a dry recording, or a sustained pad - is left untouched." | B | L | Restoration > `De-reverb` |
| REST-06 | `restoration/ui/setup_tab.py:293-296` | "Defaults: threshold 0.98 of the file's own peak, plateau width 50 ms, click ratio 4.0, click width 2.0 ms, drift 3.0 cents, reverb time 0.6 s." | H | L | Restoration > `Setup` |
| SP-01 | `spectral_repair/ui/results_tab.py:102` | "Open an audio file to begin." | Empty-state status | K | Spectral Repair > `Quick Start` |
| SP-02 | `spectral_repair/ui/setup_tab.py:308` | "Drag on the spectrogram to select a region, or type a band and time window. Apply measures the repair; Save writes it over the file and records one undoable step. Scroll the canvas to zoom." | B/H | L | Spectral Repair > `Making a Selection` / `Quick Start` |
| STEM-01 | `stem_separator/ui/setup_tab.py:127` | "Each track gets its own subfolder: vocals, drums, bass, other." | H | L | Stem Separator > `Setup` / `Output Layout` |
| STEM-02 | `stem_separator/ui/setup_tab.py:150` | "Also write mix.wav (sum of the selected stems)" | H | L | Stem Separator > `Setup` / `Output Layout` |
| TFU-01 | `tag_field_updater/ui/setup_tab.py:164` | "Tag Fields to Update: the custom TXXX fields ALBUMARTISTGENRE, ALBUMGENRE and ARTISTGENRE, plus the standard TIT1 (content group) and TCON (genre). The replacement rules — a bare '/' becomes '; ' while ' / ' is preserved, and only fields that already exist are touched — are in the Help guide." | B/H | L | Tag Field Updater > `Using the GUI > 1. Setup tab` / `Tag Fields Updated` |
| TFU-02 | `tag_field_updater/ui/setup_tab.py:209` | "Tag from filenames (patterns below, one per line, tried in order)" | H | L | Tag Field Updater > `Using the GUI > 1. Setup tab` |
| TFU-03 | `tag_field_updater/ui/setup_tab.py:248` | "Only fill blank tags (never overwrite an existing value)" | H | L | Tag Field Updater > `Using the GUI > 1. Setup tab` |
| TEMPO-01 | `tempo_analyzer/ui/setup_tab.py:122` | "This tool analyzes BPM values and tags files with tempo markings. BPM tags must already exist in your files." | B | L | Tempo Analyzer > `Prerequisite - BPM tags required` |
| TRACK-01 | `track_splitter/app.py:223` | "Silence is measured by FFmpeg at the threshold given, relative to full scale. A gap's silence stays with the track before it (cut at silence end), after it (cut at silence start), or is halved. Each track is cut sample-accurately by re-encoding." | B/H | M+L | Track Splitter > `Boundary Rules`; **G12** |

### 1.4 Master Driver shell and cards

| ID | Source | Text | Type | Decision | Target / gap |
|---|---|---|---|---|---|
| MD-01 | `master_driver/ui/enrich_tab.py:104` | "applies to every card below" | H | L | Master Driver > `ENRICH` |
| MD-02 | `master_driver/ui/settings_tab.py:70` | "⚠ Changes take effect when each tool is next opened." | B | L | Master Driver > `SETTINGS` |
| MD-03 | `master_driver/ui/card_order.py` | "Runs first: extracts the playlist's tracks into the library so every later step sees them." | B | M+L | Master Driver > `Run Order Notes`; **G15** |
| MD-04 | `master_driver/ui/card_order.py` | "Runs in Convert & Import after ASX extraction, writing ripped tracks before conversion." | B | M+L | Master Driver > `Run Order Notes`; **G16** |
| MD-05 | `master_driver/ui/card_order.py` | "Runs after the CD ripper, writing the folder's sheet from the tracks already present." | B | M+L | Master Driver > `Run Order Notes`; **G17** |
| MD-06 | `master_driver/ui/card_order.py` | "Runs before analysis: it writes the converted files that Library Statistics and the viewer then scan." | B | M+L | Master Driver > `Run Order Notes`; **G18** |
| MD-07 | `master_driver/ui/card_order.py` | "Runs in Tags & Artwork before artwork embedding, resizing the image files the Artwork Extractor then embeds." | B | M+L | Master Driver > `Run Order Notes`; **G19** |
| MD-08 | `master_driver/ui/card_order.py` | "Runs after album art normalisation, embedding the cover the tag steps expect." | B | M+L | Master Driver > `Run Order Notes`; **G20** |
| MD-09 | `master_driver/ui/card_order.py` | "Runs before the field updater, so its edits are the tags the later steps read." | B | M+L | Master Driver > `Run Order Notes`; **G21** |
| MD-10 | `master_driver/ui/card_order.py` | "Runs after Tag Editor and before Undo Tag Edits, updating fields from tags or filenames." | B | M+L | Master Driver > `Run Order Notes`; **G22** |
| MD-11 | `master_driver/ui/card_order.py` | "Runs in Tags & Artwork as an on-demand undo window and has no batch step of its own." | B | M+L | Master Driver > `Run Order Notes`; **G23** |
| MD-12 | `master_driver/ui/card_order.py` | "Runs after conversion so its scan sees the converted files and final tags." | B | M+L | Master Driver > `Run Order Notes`; **G24** |
| MD-13 | `master_driver/ui/card_order.py` | "Runs in Analysis & Inspection after conversion; with an export folder it writes one image per file." | B | M+L | Master Driver > `Run Order Notes`; **G25** |
| MD-14 | `master_driver/ui/card_order.py` | "Runs in Repair & Processing before duplicate scanning, applying the channel rule to the files." | B | M+L | Master Driver > `Run Order Notes`; **G26** |
| MD-15 | `master_driver/ui/card_order.py` | "Runs after the repair steps so it compares the final files and can quarantine copies." | B | M+L | Master Driver > `Run Order Notes`; **G27** |
| MD-16 | `master_driver/ui/card_order.py` | "Runs before restoration, changing speed or pitch on the selected files." | B | M+L | Master Driver > `Run Order Notes`; **G28** |
| MD-17 | `master_driver/ui/card_order.py` | "Runs after Pitch / Time so restoration cleans the audio that step produced." | B | M+L | Master Driver > `Run Order Notes`; **G29** |
| MD-18 | `master_driver/ui/card_order.py` | "Runs after Restoration, applying its saved spectral edit to the folder." | B | M+L | Master Driver > `Run Order Notes`; **G30** |
| MD-19 | `master_driver/ui/card_order.py` | "Runs after the repair steps, writing each track's stems into its own subfolder." | B | M+L | Master Driver > `Run Order Notes`; **G31** |
| MD-20 | `master_driver/ui/card_order.py` | "Runs in Organise & File Handling before the Reorganizer, joining the files it is given." | B | M+L | Master Driver > `Run Order Notes`; **G32** |
| MD-21 | `master_driver/ui/card_order.py` | "Runs after Audio Joiner, moving or copying files into the tag-driven folders the splitter then uses." | B | M+L | Master Driver > `Run Order Notes`; **G33** |
| MD-22 | `master_driver/ui/card_order.py` | "Runs last, splitting the organised recordings into tracks." | B | M+L | Master Driver > `Run Order Notes`; **G34** |
| MD-23 | `master_driver/ui/card_order.py` | "Runs last as a plugin step, after every built-in utility." | B | M+L | Master Driver > `Run Order Notes`; **G35** |
| MD-24 | `master_driver/ui/cards/album_art_normalizer_card.py:33` | "Centre-crops and resizes embedded artwork to a standard resolution." | B | L | Album Art Normalizer > `Overview` |
| MD-25 | `master_driver/ui/cards/cd_ripper_card.py:174` | "Note: Uses its own mode setting, not the Master Driver Mode option" | Safety/state note | K | Master Driver > `UTIL`; **G13** |
| MD-26 | `master_driver/ui/cards/album_genre_card.py:30` | "Consolidates TITLEGENRE tags into ALBUMGENRE & ALBUMDERIVED" | B | L | Album Genre Tagger > `Overview` |
| MD-27 | `master_driver/ui/cards/album_genre_card.py:46` | "(min % of files with TITLEGENRE)" | H | L | Album Genre Tagger > `GUI Tabs > Setup` |
| MD-28 | `master_driver/ui/cards/artwork_card.py:74` | "Writes each file's embedded cover beside it as cover.jpg or cover.png, chosen from the image's own bytes; an existing sidecar is kept unless replacing is ticked." | B | L | Artwork Extractor > `What Gets Written` |
| MD-29 | `master_driver/ui/cards/asx_card.py:23` | "Finds .asx playlists in sub-folders too." | H | L | ASX Playlist Extractor > `GUI Tabs > Setup > Include subfolders` |
| MD-30 | `master_driver/ui/cards/audio_joiner_card.py:32` | "Joins a folder's segments end to end, with an optional silence gap or equal-power crossfade at every boundary." | B | L | Audio Joiner > `Overview` |
| MD-31 | `master_driver/ui/cards/cd_ripper_card.py:45` | "Rips audio CDs with automatic MusicBrainz metadata lookup." | B | L | CD Ripper > `Overview` |
| MD-32 | `master_driver/ui/cards/cue_sheet_card.py:32` | "Writes one album.cue beside the folder's tracks, one FILE block per track, numbered from the track tag or the name." | B | L | CUE Sheet Generator > `Overview` |
| MD-33 | `master_driver/ui/cards/file_reorganizer_card.py:34` | "Moves or copies audio files into a folder hierarchy based on their metadata tags using foobar2000-style pattern language." | B | L | File Reorganizer > `Overview` |
| MD-34 | `master_driver/ui/cards/file_reorganizer_card.py:53` | "Required — a run copies or moves files into this folder. Choose a destination before you start the batch." | Required-field validation | K | File Reorganizer > `Setup` |
| MD-35 | `master_driver/ui/cards/fingerprinter_card.py:37` | "Generates Chromaprint fingerprints with the fpcalc binary and identifies tracks via the AcoustID web service." | B | L | Audio Fingerprinter > `Overview` |
| MD-36 | `master_driver/ui/cards/fingerprinter_card.py:91` | "Write ISRC tags (needs MusicBrainz + tags + Live)" | H | L | Audio Fingerprinter > `GUI Setup` / `MusicBrainz Enrichment and ISRCs` |
| MD-37 | `master_driver/ui/cards/genre_sync_card.py:22` | "Sets Genre (TCON) from custom fields: • TITLEGENRE (priority 1) • ALBUMGENRE / ARTISTGENRE (Various Artists) • ALBUMGENRE / ALBUMARTISTGENRE (single artist)" | B/H | L | Genre Sync > `Genre Resolution Rules` |
| MD-38 | `master_driver/ui/cards/library_stats_card.py:35` | "Scans your music library by reading existing tags and displays the aggregated data in an interactive GUI with charts." | B | L | Library Statistics > `Overview` |
| MD-39 | `master_driver/ui/cards/lyrics_manager_card.py:40` | "Fetches synced and plain lyrics from online sources and embeds them into audio tags (synced with plain-text fallback)." | B | L | Lyrics Manager > `Overview` |
| MD-40 | `master_driver/ui/cards/pitch_time_card.py:38` | "Changes each file's playback speed (pitch kept) or its pitch (length kept), writing the result beside the source." | B | L | Pitch / Time > `Overview` |
| MD-41 | `master_driver/ui/cards/spectral_repair_card.py:56` | "Opens the file's spectrogram. Drag a region, apply a measured repair and save it; `audiosuite spectral` repeats one saved selection across a whole folder." | B/H | L | Spectral Repair > `Overview` / `Making a Selection` |
| MD-42 | `master_driver/ui/cards/spectral_viewer_card.py:55` | "Renders an FFT spectrogram for each audio file. With an export folder a batch writes one image per file; without one the window opens on the folder's first file." | B/H | L | Spectral Viewer > `Overview` / `Master Driver Use` |
| MD-43 | `master_driver/ui/cards/stem_separator_card.py:83` | "Required — each track gets its own subfolder here: vocals, drums, bass, other. At least one stem must be ticked." | Required-field validation | K | Stem Separator > `Setup` |
| MD-44 | `master_driver/ui/cards/tag_editor_card.py:15` | "Opens an editable grid for title, artist, album, album artist, track, year, genre, and comment fields. Writes are undoable through Undo Tag Edits." | B | L | Tag Editor > `Overview` |
| MD-45 | `master_driver/ui/cards/tag_field_updater_card.py:84` | "Recursively scans your music library and normalises custom TXXX genre fields (ALBUMARTISTGENRE, ALBUMGENRE, ARTISTGENRE) by replacing '/' separators with '; '." | B | L | Tag Field Updater > `Overview` / `Tag Fields Updated` |
| MD-46 | `master_driver/ui/cards/tag_field_updater_card.py:126` | "Filename patterns, one per line (tried in order):" | H | L | Tag Field Updater > `Using the GUI > 1. Setup tab` |
| MD-47 | `master_driver/ui/cards/track_splitter_card.py:40` | "Splits each recording into tracks at its silent gaps, naming and (optionally) shelving them with a CUE sheet." | B | L | Track Splitter > `Overview` |
| MD-48 | `master_driver/ui/cards/undo_tag_edits_card.py:45` | "Restore the original tags of your audio files to the way they were before a batch edit ran. Every tag-editing tool in the suite records a snapshot automatically, so you can undo a run any time afterwards." | B | L | Undo Tag Edits > `Overview` |
| MD-49 | `master_driver/ui/cards/plugin_card.py:53` | "Plugin card (generic): this tool ships no UI entry, so the driver renders this one. Installed from {origin}." | B/trust note | K | Master Driver > `Plugins`; **G14** |
| MD-50 | `master_driver/ui/cards/duplicate_finder_card.py:76` | Dynamic disposition hint (the `LABELS` text for the chosen On duplicate action) | Safety/state hint | K | Duplicate Finder > `Handling Duplicates` (guide already covers) |
| MD-51 | `master_driver/ui/cards/channel_tools_card.py:97` | Dynamic rule line restating the chosen channel rule | Live control state | K | Channel Tools > `The rule line` (guide already covers) |
| MD-52 | `master_driver/ui/cards/tag_field_updater_card.py:192` | "A filename parse runs as a dry run until the Mode row is Live Update." | Safety/state hint | K | Tag Field Updater > `Using the GUI > 1. Setup tab` (guide already covers) |

## 2. Gap list

### 2.1 Text to add to a guide before it leaves the UI

Every row below is a real gap: the UI wording is not in the relevant guide
today. `M+L` means the guide gains it first, then the UI block is replaced by a
link. `K` means the notice/note stays in the UI, and the guide still gains the
explanation so the guide is complete.

| Gap | Item | UI text to cover | Guide and section to gain it | Action |
|---|---|---|---|---|
| G01 | SH-01 | Shared Quick Help four steps and "The Help button opens the full guide, and Glossary explains the audio words." | Master Driver guide: add `### Quick Help` under `Stop, Help and Reports` | M+L |
| G02 | SH-04 | Undo intro paragraph; replace retired names with current in-place audio writers | Undo Tag Edits guide: `What Can Be Undone` | M+L |
| G03 | AF-01 | AcoustID free application key registration URL; the per-user key at `/api-key` is not an application key; encrypted storage and env override | Audio Fingerprinter guide: `Prerequisites` and `GUI Setup > AcoustID API Key` | M+L |
| G04 | MO-02 | ProcessPoolExecutor bypasses the GIL for CQT/FFT analysis | Mood Analyzer guide: `Setup > Parallel Processing` | M+L |
| G05 | AR-02 | Empty parameter state; Scan plugins reads parameters from a metadata loader | Audio Refinery guide: `Plugins` | M+L |
| G06 | AR-05 | Best Audio/Preview never changes a stage switch, a saved preset, or a delivery target | Audio Refinery guide: `Best Audio` | M+L |
| G07 | AR-18 | Response curve unavailable when matplotlib is not installed | Audio Refinery guide: `Parametric EQ` and `System Requirements` | K (notice stays) |
| G08 | AR-19 | Changes apply immediately; close the editor and press BEGIN REFINERY when happy (correct the stale BEGIN ENHANCEMENT wording) | Audio Refinery guide: `Audio Enhancer` | M+L |
| G09 | MFC-03 | Higher quality presets give better quality and larger files | Music Format Converter guide: `Quality Options` | M+L |
| G10 | LS-02 | If matplotlib is missing, install it with `pip install matplotlib` | Library Statistics guide: `Charts Tab` and `Troubleshooting` | K (notice stays) |
| G11 | REST-04 | A below-threshold drift file is left untouched because there is nothing to correct, and resampling would only cost quality | Restoration guide: `Wow and flutter > How it corrects` | M+L |
| G12 | TRACK-01 | Each track is cut sample-accurately by re-encoding (not stream-copied) | Track Splitter guide: `Boundary Rules` | M+L |
| G13 | MD-25 | Only the CD Ripper card uses its own mode setting, not the Master Driver Mode option | Master Driver guide: `UTIL` | K (warning stays) |
| G14 | MD-49 | A plugin with no UI entry is rendered as a generic card, with its installed origin shown | Master Driver guide: `Plugins` | K (provenance note stays) |

### 2.2 Master Driver run-order notes (21 gaps, G15–G35)

All 21 sentences in `RUN_ORDER_NOTES` are absent from the Master Driver guide
as a set. Add one table under `## Utility Tools` as `### Run Order Notes`, with
a row per card id and sentence, then replace the per-card sentence with a
single compact link on the tab header to that section. The step numbers stay
on each card.

| Gap | Card id | Sentence to add to `### Run Order Notes` |
|---|---|---|
| G15 | `asx_extractor` | "Runs first: extracts the playlist's tracks into the library so every later step sees them." |
| G16 | `cd_ripper` | "Runs in Convert & Import after ASX extraction, writing ripped tracks before conversion." |
| G17 | `cue_sheet` | "Runs after the CD ripper, writing the folder's sheet from the tracks already present." |
| G18 | `converter` | "Runs before analysis: it writes the converted files that Library Statistics and the viewer then scan." |
| G19 | `album_art_normalizer` | "Runs in Tags & Artwork before artwork embedding, resizing the image files the Artwork Extractor then embeds." |
| G20 | `artwork` | "Runs after album art normalisation, embedding the cover the tag steps expect." |
| G21 | `tag_editor` | "Runs before the field updater, so its edits are the tags the later steps read." |
| G22 | `tag_field_updater` | "Runs after Tag Editor and before Undo Tag Edits, updating fields from tags or filenames." |
| G23 | `undo_tag_edits` | "Runs in Tags & Artwork as an on-demand undo window and has no batch step of its own." |
| G24 | `library_stats` | "Runs after conversion so its scan sees the converted files and final tags." |
| G25 | `spectral_viewer` | "Runs in Analysis & Inspection after conversion; with an export folder it writes one image per file." |
| G26 | `channel_tools` | "Runs in Repair & Processing before duplicate scanning, applying the channel rule to the files." |
| G27 | `duplicate_finder` | "Runs after the repair steps so it compares the final files and can quarantine copies." |
| G28 | `pitch_time` | "Runs before restoration, changing speed or pitch on the selected files." |
| G29 | `restoration` | "Runs after Pitch / Time so restoration cleans the audio that step produced." |
| G30 | `spectral_repair` | "Runs after Restoration, applying its saved spectral edit to the folder." |
| G31 | `stem_separator` | "Runs after the repair steps, writing each track's stems into its own subfolder." |
| G32 | `audio_joiner` | "Runs in Organise & File Handling before the Reorganizer, joining the files it is given." |
| G33 | `file_reorganizer` | "Runs after Audio Joiner, moving or copying files into the tag-driven folders the splitter then uses." |
| G34 | `track_splitter` | "Runs last, splitting the organised recordings into tracks." |
| G35 | `example_tool` | "Runs last as a plugin step, after every built-in utility." |

### 2.3 Stale or contradicted text found during the inventory

These are not missing-content gaps, but must not be moved verbatim:

- **BP-01 (BPM range hint):** the UI says "Detected BPM will be constrained to
  this range", while the guide says an outside-range tempo is tagged as measured
  and the range chooses an octave-equivalent reading. Remove the wrong hint and
  link to `BPM Analyzer > Detection Behaviour`; no guide addition is needed.
- **SH-04 / G02 (Undo intro):** UI and Undo Tag Edits guide both still name
  retired Noise Reduction and Pop & Click Remover. Replace both with current
  in-place audio writers. Recommended wording: "Tools that rewrite audio in
  place (for example Audio Refinery, Channel Tools, Restoration and Spectral
  Repair) save the whole file instead..." Verify the examples against undo
  snapshot call sites before final wording; see D5.
- **RS-09 / RS-22 (summaries):** the Channel Tools summary lists only the old
  operations and the Restoration summary lists only declip/decrackle. Do not
  move either summary; link to the current guide Overview.
- **AR-19 / G08:** the Custom DSP editor says "press BEGIN ENHANCEMENT" but the
  embedded stage is started with BEGIN REFINERY. Move the instruction with the
  correct button name.
- **Master Driver `art_card` label:** the card says "Purge existing artwork
  first" while the tool window and guide say "Purge Hidden System Art". Align
  the control label to the guide wording; see D7.

## 3. Link design

### 3.1 Chosen design: one section registry, a small Guide link, and an in-app section reader

The app opens the exact guide section in a small read-only in-app reader. The
existing Help button still opens the full `.docx`; Glossary still opens the
glossary. The section reader reads the shipped `.docx` directly with Python's
standard library (`zipfile` + `xml.etree.ElementTree`), so it works in an
installed copy with no Word and without adding `python-docx` to the runtime.

Why this and not a Word deep link:

- **`.docx` anchors are possible but not dependable through the OS hand-off.**
  Word supports bookmarks and internal hyperlinks, and the OOXML could carry
  them. But the renderer has no link/bookmark syntax today, and `open_help`
  uses the OS file association (`os.startfile` / `open` / `xdg-open`), which
  receives a file path with no fragment or anchor. Driving Word or LibreOffice
  through COM/AppleScript/UNO is platform-specific, slow, and fails when the
  reader has no Word. Rejected.
- **The installed copy has `.docx`, not Markdown.** Shipping a generated JSON
  copy of every section would create a second artefact to keep in step and
  would change the payload. Reading the `.docx` already shipped keeps one
  source and one artefact.
- **The `.docx` already carries structure.** Headings are emitted with Word's
  `Heading1`/`Heading2`/`Heading3` styles and tables/lists are discrete OOXML
  elements, so a target can be located by heading text and optional anchor
  prefix without parsing Word layout.

### 3.2 Target model

Add `audio_suite_shared/guide_links.py`:

- `GuideTarget(guide: str, guide_file: str, heading: str, anchor: str = "", label: str = "")`.
- `GUIDE_TARGETS: dict[str, GuideTarget]` with a stable key per link. UI code
  names the key, never a path or heading string. Example entries:

| Key | Guide | Guide `.docx` | Heading | Anchor |
|---|---|---|---|---|
| `bpm.setup.range` | `bpm_analyzer` | `BPM_Analyzer_User_Guide.docx` | `Setup` | `BPM Range` |
| `mood.setup.parallel` | `mood_analyzer` | `Mood_Analyzer_User_Guide.docx` | `Setup` | `Parallel Processing` |
| `master.run_order` | `master_driver` | `Master_Driver_User_Guide.docx` | `Run Order Notes` | — |
| `overview` per tool | tool's guide | existing `guide_name` | `Overview` | — |

- `guide_file` resolves through the existing `guide_to_program` map and
  `platform_utils` path rules, not a second table. Add one shared helper
  `resolve_guide_path(guide_file)` and reuse it in `open_help` and the reader.
- Headings match the exact `##`/`###`/`####` heading text in the Markdown
  source; anchors match the first explanatory bullet/paragraph in that section
  by its visible leading text (for example `BPM Range:`), so the reader opens
  at the heading and highlights the target line. If a section is short, the
  heading match alone still lands on the exact section.

### 3.3 In-app section reader

Add `audio_suite_shared/guide_viewer.py` (shared Tk window, stdlib OOXML only):

- Locate the `.docx` with the shared resolver; open its `word/document.xml`;
  find the heading paragraph whose style is a heading and whose normalized text
  equals the target heading. Capture the paragraphs, list items and tables
  until the next heading of the same or higher level.
- If an anchor is named, find the paragraph/bullet inside that section whose
  visible text starts with the anchor (normalised case/whitespace), scroll to
  it and select it. If not found, open at the section heading with a small
  note (the test suite forbids shipping a missing anchor).
- Render as read-only selectable text with simple structure (heading bold,
  bullets, tables as text rows, callouts shaded or marked). Images are not
  drawn; a note says "Figure in full guide" where one is skipped. This keeps
  the reader small and standard-library only.
- Window title: `<Tool> — <Section>`. Buttons: `Open full guide` (calls the
  existing `open_help` route), `Glossary` (existing glossary opener), `Close`.
  Escape closes. It is resizable and scrolls; no desktop growth.
- Fallback: if the `.docx` or section is missing, show a short message naming
  the guide and offering `Open full guide`, never an empty window or crash.
  All shipped targets are locked by tests.

### 3.4 Link control and placement

Add one shared `GuideLink` widget in `audio_suite_shared/ui_common.py` (or
`guide_viewer.py` if it must stay Tk-light):

- A flat one-line button labelled `Guide` (or `Guide: <short section>` where
  two links could otherwise be ambiguous), accent-coloured, with keyboard
  focus and a hand cursor. No wrapped paragraphs, no icon font, no tooltip
  dependency.
- Put it where the removed block was, or on the row of the control it explains.
  Replace a multi-line caption with one link on the same row or directly under
  the control; replace the Setup `run_summary` with one link under the Setup
  heading that opens `Overview`; for shared captions the setup frame supplies
  the per-tool target key so the link always reaches that tool's guide.
- One link per group is enough where a group has several related hints (for
  example the AcoustID/MusicBrainz options can share a single `Guide: GUI Setup`
  link only if each removed hint's destination is in that same section;
  otherwise each row keeps its own small link). The reader title and target
  anchor make the exact landing point clear.
- Quick Help becomes a small section index for the current tool: links to
  `Overview`, `Setup`, `Dry Run and Live Update`, `Results`, `Troubleshooting`
  (only sections that exist; resolved from the guide source at test time), plus
  `Full guide` and `Glossary`. It no longer repeats the four steps or the
  run summary; the shared steps live in the Master Driver guide `Quick Help`
  section (G01).
- Master Driver: card descriptions each get one small `Guide` link to the
  tool's `Overview`; the tab header gets one `Guide: Run order` link to the
  Master Driver guide's `Run Order Notes`; the two mode notes and plugin
  generic note stay on their cards because they are safety/provenance notes.
- `Help` remains the full-guide opener. `Glossary` remains unchanged.

### 3.5 What this means for `.docx`

No `.docx` hyperlinks or bookmarks are required for the app link. Guide prose
remains authored in Markdown and rendered normally. If Word-internal
bookmarks are wanted later, the renderer can add deterministic `w:bookmarkStart`
names to headings, but that is a separate optional enhancement, not a
dependency of this plan. The test suite checks each target against both the
Markdown heading/anchor and the rendered `.docx` heading/anchor, so a guide
edit that renames a heading fails until the target registry and `.docx` are
updated together.

## 4. Safety net

### 4.1 Order of work

For every item marked `M+L`:

1. Add the missing paragraph/bullet to the Markdown guide in the named section.
2. Run `python utilities/build_user_guides.py <guide>` and `--check`; the
   `.docx` is now current.
3. Update the moved-text ledger row and run the guide-link tests.
4. Only then remove the UI text and add its `GuideLink`.

For every item marked `L` (already in the guide), add the ledger row and test
it against the existing guide section before removing the UI block. No text is
deleted without a passing destination test in the same change.

### 4.2 Tests and artefacts

- **`tests/data/guide_text_moves.tsv`** (new test data, one row per non-kept
  inventory item, 161 rows): `id`, `source`, `removed_text`, `guide`,
  `guide_file`, `heading`, `anchor`, `required_phrase`. Long text is stored
  verbatim with newlines normalised. `kept` items are not ledger rows; they are
  covered by the keep-list test below.
- **`tests/test_guide_links.py`** (new, root tests):
  1. Every `GUIDE_TARGETS` key resolves to an existing registered guide and
     `.docx`; every target heading exists in the Markdown source and in the
     rendered `.docx` heading paragraphs; every anchor exists in that section.
  2. Every `GuideLink` target key used by UI code (scanned from the source
     modules) is in `GUIDE_TARGETS`, and no UI module constructs a guide path
     or heading inline. No unused target silently points at a removed heading.
  3. Every ledger row's `required_phrase` is present, normalized, in the
     named section of the Markdown and in the rendered `.docx` text; every
     ledger row's `removed_text` is absent, normalized, from its UI source
     after the phase that owns it. This catches both "guide text missing" and
     "old UI copy left behind".
  4. **Keep-list lock:** essential control labels, safety warnings and kept
     notices named in the inventory still exist in their source modules or
     rendered UI strings: for example `Delete original files`, `⚠ Warning:
     Original files will be permanently deleted!`, `Required —`, `Dry Run`,
     `Live Update`, `No custom tags found.`, the FFmpeg notice, the matplotlib
     notices, `Guide` and `Glossary` routes.
  5. **No new prose creep:** an AST/text guard over the touched UI modules
     refuses a new static explanatory label/caption above a small allowlisted
     size unless it is in the keep-list or is a link target; the allowlist is
     built from this plan's kept rows. This is intentionally conservative so
     future work does not add a second explanation beside a guide section.
- **`tests/test_guide_viewer.py`** (new, root tests):
  - pure extraction tests on a temporary minimal `.docx` with headings, lists,
    table cells and an anchor; assert only the requested section is returned,
    anchor selection works, and the module imports no `python-docx`;
  - missing guide, missing heading and missing anchor produce the fallback
    message and never raise;
  - Tk contract tests (skipped only by the suite's existing display guard)
    prove the `Guide` link opens the reader with the expected title, `Open full
    guide` calls the existing `open_help` path, and `Glossary` calls the existing
    glossary opener;
  - Quick Help tests prove the page lists only existing section links and no
    longer includes the moved run summary or four-step prose.
- **Existing gates that stay on:** `tests/test_guide_resolution.py`,
  `tests/test_user_guide_hygiene.py`, `tests/test_glossary_route.py`,
  `tests/test_suite_app_contract.py`, `tests/test_docs_index.py`,
  `tests/test_changelog_format.py`, and `utilities/build_user_guides.py --check`.
- **Moved-text list:** the complete list is the union of all non-`K` rows in
  the inventory (161 rows); the gap table's 31 `M+L` rows are the subset that
  needs new guide prose, and the 4 `K` gap rows need guide prose while their
  notice stays. The ledger is the machine-checkable copy of that list.

## 5. Phases

Each phase is a small review unit. Run focused tests and guide `--check` at the
end of every phase; run the full AGENTS.md gate in Phase 7.

### Phase 1 — Foundation and shared shell

- **Build:** `guide_links.py`, `guide_viewer.py`, `GuideLink` widget and
  resolver helper; add `tests/data/guide_text_moves.tsv` skeleton and
  `tests/test_guide_links.py` / `tests/test_guide_viewer.py`.
- **Shared shell:** move Quick Help body to Master Driver guide `Quick Help`
  (G01); replace Quick Help with section index; replace the 27 `run_summary`
  lines and `_setup_summary` with a `Guide` link to each guide's `Overview`;
  replace the shared recursive and duration helper captions and pass per-tool
  target keys; replace the Undo intro and correct the Undo guide's retired
  names (G02).
- **Guide changes:** Master Driver guide `Quick Help`; Undo Tag Edits guide
  `What Can Be Undone`; all `.docx` re-rendered/checked.
- **Done means:** Quick Help has no duplicated prose, Setup has no run-summary
  paragraph, the shared captions are gone, Undo guide is current, every target
  resolves, and no other module's local hints have been touched yet.
- **Checks:** `tests/test_guide_links.py`, `tests/test_guide_viewer.py`,
  `tests/test_guide_resolution.py`, `tests/test_glossary_route.py`,
  `tests/test_suite_app_contract.py`, `python utilities/build_user_guides.py
  --check`, `ruff check`, `ruff format --check`, focused shell tests.

### Phase 2 — Enrich and tagging tools

- **Tools:** `album_art_normalizer`, `album_art_sync`, `album_genre_tagger`,
  `artwork_extractor`, `audio_fingerprinter`, `genre_sync`, `lyrics_manager`,
  `metadata_scrubber`, `replaygain_analyzer`, `tag_editor`,
  `tag_field_updater`.
- **Gaps:** G03 (Audio Fingerprinter API key registration/per-user key).
- **Done means:** every non-kept item in this group's inventory rows is gone
  or replaced by its guide link; the AcoustID paragraph is in the guide before
  its UI copy is removed; no change to behavior or labels; ledger rows updated.
- **Checks:** those modules' focused tests, guide `--check`, `test_guide_links`,
  `ruff check`, `ruff format --check`, `mypy` on changed packages if needed.

### Phase 3 — Audio Refinery and embedded DSP stages

- **Tools:** `audio_refinery` (AR-01 to AR-19), `audio_normalizer` tolerance
  caption (ANo-01), `pop_click_remover` dry-run caption (POP-01), the reachable
  `CustomDspPanel` dialog (AR-19).
- **Gaps:** G05, G06, G07, G08. Guide changes in Audio Refinery: `Plugins`,
  `Best Audio`, `Parametric EQ` / `System Requirements`, `Audio Enhancer`
  (with BEGIN REFINERY wording).
- **Done means:** the Refinery Setup and Results tabs carry links and short
  labels only, the long explanations are in `Audio_Refinery_User_Guide.md` and
  its `.docx`; dormant legacy panels are untouched and recorded as out of
  scope; no stage behavior changes.
- **Checks:** `audio_refinery/tests`, `audio_enhancer/tests`,
  `audio_normalizer/tests`, `pop_click_remover/tests` focused cases,
  `tests/test_guide_links.py`, guide `--check`, `ruff`, formatting.

### Phase 4 — Analysis and inspection

- **Tools:** `bpm_analyzer` (BP-01 correction and BP-02 link), `key_detector`,
  `mood_analyzer` (MO-01, MO-02/G04), `tempo_analyzer`, `cd_ripper`,
  `library_stats` (LS-01, LS-02/G10), `spectral_viewer`, `spectral_repair`.
- **Gaps:** G04, G10. Guide changes in Mood Analyzer `Setup > Parallel
  Processing` and Library Statistics `Charts Tab` / `Troubleshooting`. BPM guide
  already has the correct behaviour; remove the contradicted UI hint.
- **Done means:** BPM no longer says the range constrains the value; Mood and
  Library Stats guides cover the moved/noticed text first; C2 and CD info lines
  link to the guide section instead of repeating paragraphs; charts and spectral
  windows keep their behavior and empty-state/status strings where kept.
- **Checks:** `bpm_analyzer/tests`, `key_detector/tests`,
  `mood_analyzer/tests`, `tempo_analyzer/tests`, `cd_ripper/tests`,
  `library_stats/tests`, `spectral_viewer/tests`, `spectral_repair/tests`,
  `test_guide_links.py`, guide `--check`, `ruff`, formatting.

### Phase 5 — Repair, conversion, channel and file-handling utilities

- **Tools:** `restoration` (G11), `track_splitter` (G12), `channel_tools`,
  `duplicate_finder`, `music_format_converter` (G09), `cue_sheet`,
  `audio_joiner`, `pitch_time`, `stem_separator`.
- **Guide changes:** Restoration `Wow and flutter > How it corrects`, Track
  Splitter `Boundary Rules`, Music Format Converter `Quality Options`; then
  re-render those `.docx` files.
- **Done means:** each listed tool's non-kept rows are links; safety warnings
  (delete originals, required captions), channel rule line, duplicate safety
  hint and filename dry-run hint stay; `Quality Options` gains the quality/size
  trade-off before MFC-03 is removed.
- **Checks:** each touched module's focused tests, `test_guide_links.py`,
  guide `--check`, `ruff`, formatting.

### Phase 6 — Master Driver shell and cards

- **Items:** MD-01 to MD-52. Gaps G13, G14, G15–G35 (G01 already Phase 1).
- **Guide changes:** Master Driver guide: `UTIL` CD Ripper own-mode note, `Plugins`
  generic-card note, new `### Run Order Notes` table under `Utility Tools`;
  card descriptions link to tool guides.
- **Done means:** cards show titles, step number, controls and at most one
  small Guide link; the 21 run-order sentences are in the guide table and the
  Utility tab has one `Guide: Run order` link; required/safety/dynamic state
  hints stay; the Master Driver guide and `.docx` are current.
- **Checks:** `master_driver/tests`, `tests/test_ui_cards` / relevant card
  tests, `test_guide_links.py`, guide `--check`, `ruff`, formatting.

### Phase 7 — Lock, changelog and final gate

- **Lock:** complete the 161-row ledger and keep-list; enable the prose-creep
  guard; remove temporary scanners; verify every changed file has the release
  line (`Changed in 3.5.1 ...` unless D8 changes it).
- **Changelogs:** `CHANGELOG.md > [Unreleased]` user-facing entries (tools now
  link to exact guide sections; windows show shorter hints; guide additions and
  corrected BPM/Undo wording). `TECHNICAL_CHANGELOG.md > [Unreleased]` for the
  link registry, `.docx` section reader, tests and ledger (no user-observable
  mechanism in the user file). Every bullet placed under the right Keep a
  Changelog category.
- **Done means:** no moved block remains in the named UI source without a link;
  all guide targets anchor in both `.md` and `.docx`; all kept safety and
  recovery strings are still present; every changed file carries its release
  line; guides are current; full AGENTS.md gate is green; a manual UI/window
  check confirms windows are not taller and the reader is usable (to be done
  during implementation, not in this plan-only turn).
- **Checks:** bare `pytest` (full suite), `ruff check .`, `ruff format --check .`,
  bare `mypy .`, bandit, `python utilities/build_user_guides.py --check`, and
  the packaging staging check from `packaging/BUILD_INSTALLER.md`.

## 6. Decisions Terry needs to make

| ID | Decision | Recommendation and effect |
|---|---|---|
| D1 | Approve the link design: an in-app, text-only section reader reads the shipped `.docx` with the standard library, while Help still opens the full guide. | **Yes.** Works offline and without Word or a new runtime dependency. If Terry wants Word-internal deep links instead, that needs a different OOXML/bookmark plus Word automation design and is not robust across readers. |
| D2 | Approve the link control and placement: one flat `Guide` button (or `Guide: <short section>`) where the removed text sat; one `Guide` link under the Setup heading replacing `run_summary`; Quick Help becomes a compact section index. | **Yes.** This is what frees the vertical space without losing a route. If Terry prefers `?` or a different label, choose it before Phase 1. |
| D3 | Approve the keep list: keep labels, required-field captions, safety warnings, live rule lines, duplicate disposition hint, filename dry-run assurance, and runtime missing-FFmpeg/matplotlib notices; still add the missing guide coverage for the four `K` gap rows. | **Yes.** Removing these would create uncertainty or hide recovery information. |
| D4 | Approve moving Master Driver run-order notes to one guide table plus one `Guide: Run order` link on the Utility tab, and moving card descriptions to each tool guide behind per-card `Guide` links. | **Yes.** Frees a line from every card. If Terry wants run-order links on each card instead, that is a small alternative; one tab link is simpler and tidier. |
| D5 | Approve the corrected Undo Tag Edits wording naming current in-place audio writers, and the removal of retired Noise Reduction / Pop & Click Remover names from both UI and guide. | **Yes.** Confirm the example tool names (Audio Refinery, Channel Tools, Restoration, Spectral Repair) against the current undo snapshot sites before wording. |
| D6 | Approve deleting the misleading BPM "constrained to this range" hint and linking to the guide's correct outside-range explanation. | **Yes.** No behavior change; it removes a statement the guide already contradicts. |
| D7 | Approve aligning the Master Driver Album Art Sync card label "Purge existing artwork first" with the window/guide wording "Purge Hidden System Art". | **Yes.** The current card label implies more deletion than the tool does. If Terry prefers not to touch that label in this plan, leave it unchanged and record it as a follow-up. |
| D8 | Approve the release-line version and changelog placement: use `Changed in 3.5.1` (the current `[Unreleased]` target) on every changed file, user changes in `CHANGELOG.md > [Unreleased]`, technical work in `TECHNICAL_CHANGELOG.md > [Unreleased]`. | **Confirm version before Phase 1.** If the next release is not 3.5.1, tell me the version to stamp. |
| D9 | Approve leaving the dormant legacy panels (`audio_enhancer._SetupFrame`, the standalone silence-trimmer parallel caption path) out of scope. | **Yes.** No current launcher builds them; removing or reviving them is separate cleanup, not part of the user-facing text move. |

## 7. What is needed from Terry before implementation starts

1. Accept this plan and the chosen link design (D1), including a text-only
   section reader in the app with the full-guide button still available.
2. Answer D2–D9. The blocking choices are D1 (link design), D2 (link label and
   Quick Help index), D4 (run-order notes/card descriptions), D5 (Undo wording)
   and D8 (release line version). D7 and D9 can be confirmed in the same reply.
3. Confirm that the plan-only turn made no source, guide or changelog changes;
   the only new project file is this plan.
4. Once approved, implementation starts with Phase 1: foundation, shared shell,
   Quick Help and the Undo correction. Phase 1 must be green before any tool
   module's local hints are removed.

## Decision Log

| Date | Decision | Notes |
|---|---|---|
| 2026-12-16 | Plan drafted; no implementation changes. | 174 items inventoried; 35 gaps (31 M+L, 4 K+guide); 13 kept; link design proposed as in-app `.docx` section reader. |
| 2026-12-16 | Follow-up defects fixed: Audio Refinery Quick Help was empty, and several *Include subfolders* switches lacked a labelled Guide link, including the Master Driver ENRICH tab global switch. | Added Audio Refinery Quick Help headings, a shared `Guide: Include Subfolders` label, missing scope targets for Metadata Scrubber, Album Art Sync, ASX Playlist Extractor, Channel Tools, Key Detector, Mood Analyzer and the Master Driver ENRICH tab, plus tests and guide Setup coverage for Album Art Sync. |
| 2026-12-16 | Phase 7 lock complete: 161-row ledger, 13-entry keep-list lock and prose-creep guard enabled. | Added AX-01 and FR-01 rows, the File Reorganizer Setup target and Guide link, and guard tests over the touched UI modules; no temporary scanners remain. |
