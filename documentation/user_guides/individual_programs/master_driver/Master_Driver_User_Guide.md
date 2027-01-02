---
title: Audio Suite Master Driver - User Guide
subtitle: Based on the current Master Driver implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## What the Master Driver Does

The Master Driver is the central desktop application for running Audio Suite tools from one window. It groups the audio-processing Refinery, metadata Enrich tools, and Utility tools behind a shared folder, mode, selection, progress, and settings interface. Tools are discovered from the shared tool registry, so the cards shown by the application reflect the registered suite tools.

## Start the Application

From the AudioSuite-Pro folder, double-click Master_Driver.pyw. The launcher sets the suite folder as the working directory, runs a pre-flight check that compiles first-party Python files, configures logging, applies the theme, and then opens the Master Driver window. A pre-flight failure blocks startup so a broken import or syntax error is reported before the UI begins.

The window title is Audio Suite Master Driver. The application remembers the last directory and saved appearance settings through the shared suite configuration. Closing the window saves the current application state.

## Basic Workflow

Use this sequence for a normal batch operation:

1. Choose the REFINE, ENRICH, or UTIL tab.
1. Select the folder or source and output paths required by that tab.
1. Leave Dry Run selected while checking a new operation.
1. Expand tool cards and set their tool-specific options.
1. Select the tools or Refinery stages to run.
1. Review Auto Start, Auto End, Clear Logs, and Parallel settings.
1. Launch the process and monitor the progress area and log output.
1. Repeat with Live Update only after the dry-run result is acceptable.
1. To restore files from an earlier saved run, open the UNDO tab and click Open Undo after the batch finishes.

## The Main Window

![The Master Driver window with the REFINE tab open: the shared run controls, the Best Audio row and the Refinery stage panels, with the SETTINGS tab below the four work tabs](images/window.png)

### REFINE

REFINE embeds the Audio Refinery setup. Choose a source folder and, if needed, an output folder. A blank output folder means process in place. Select one or more stages: declick, trim, reduce noise, parametric EQ, dynamics, enhance, and normalise. SELECT ALL changes all seven stage selections together, as in the standalone window; clearing it also clears Best Audio and every stage Auto box, and the REFINE tab starts with every stage and Best Audio unchecked. The **Best Audio** row above the stages measures each file and lets the ticked stages choose their own parameters, exactly as in the standalone window; **Preview decisions** reports what it would decide without starting a run. It measures in the background and names the file it is on, then opens the report in its own window, so the stage cards keep their height. The Noise Reduction card's **Analyse noise** button, under Settings, measures the folder's first file in the background and reports the hum, the noise floor and the profile region a run would choose, in the card itself. It stays usable while the noise stage's Auto box is ticked, because it only measures and reports. The embedded controls also provide Dry Run, Auto Start, Auto End, and Clear Logs. The Refinery does not use the shared Parallel option. Reset Progress clears the completion record for the selected source so files are eligible for another run. At least one stage and a valid source directory are required. The REFINE tab shows the same three stage-mode selectors as the standalone Setup tab: Execution Mode for Pop & Click Remover and Silence Trimmer / Fader, and Select Mode for Audio Normaliser, each shown greyed with its default and choices; the run itself follows the shared Mode control and the normalise Strategy selector. In the enhancement stage, selecting Custom opens the Custom DSP editor the stage itself carries, so the stage stays compact and every control is reachable. Every numeric stage control is a slider: its current value sits above the track and the range the stage accepts sits to its right, which includes the Dynamics panel's eight controls and the Parametric EQ band's frequency, gain and Q.

### ENRICH

ENRICH displays the registered tag and metadata tools as cards in a scrollable list, arranged under five captions in the order they support each other:

- **Tag Cleanup** — Metadata Scrubber.
- **Identification** — Audio Fingerprinter.
- **Loudness & Genre** — ReplayGain Analyzer, Album Genre Tagger, Genre Sync.
- **Analysis** — BPM Analyzer, Tempo Analyzer, Key Detector, Mood Analyzer.
- **Artwork & Lyrics** — Album Art Sync, Lyrics Manager.

Check a card to include it, expand Settings when a card has options, and click LAUNCH ENRICH PROCESS. The order on screen is the order a sequential batch runs its steps in, and the captions never change that order: Tempo Analyzer runs after BPM Analyzer because it reads the BPM tag, and the artwork tools run last so a later tag rewrite cannot disturb the artwork. The shared directory bar supplies the folder to process. Tools that open their own window are launched separately from the batch subprocesses.

Above the cards, **Include subfolders** is one switch for the whole tab: ticking it ticks every ENRICH card's own Include subfolders option, and clearing it clears them all, in the same way SELECT ALL works. It changes only the ENRICH cards - a utility's or the Refinery's scope keeps its own setting - and it starts off. Each card also puts its own **Include subfolders** option first, above any description or Guide link and its tool-specific settings, so the scope is always in the same place. Numeric settings are sliders rather than typed fields: a range such as the BPM range has two sliders whose ends cannot cross, and a bounded value such as the analysis duration, a threshold or a worker count is dragged between its limits. Text that a slider cannot express - a filename pattern, a provider name, an API key or a path - stays a typed field.

### UTIL

UTIL displays the registered utility cards (all except Undo Tag Edits, which sits on the UNDO tab) and the LAUNCH UTILITY PROCESS button. Most utilities use the shared directory bar. Standalone utilities such as CD Ripper, Library Statistics Dashboard and Tag-Based File Reorganizer open their own window or workflow. The cards follow the same layout as ENRICH: where a card offers the shared scope switch, **Include subfolders** is its first option; its numeric settings are sliders; and any folder the card writes to has a **Browse** button, including CD Ripper's output directory, Track Splitter's output folder, the Tag-Based File Reorganizer's destination directory, Spectral Viewer's export folder and Duplicate Finder's quarantine folder. A card that depends on a choice also says what the choice does: it prints the rule or the hint under the choice, and it greys a control that a run would not use. Only the CD Ripper card uses its own mode setting, not the Master Driver Mode option.

Five audio-processing utilities are no longer shipped as separate tools: Pop & Click Remover, Silence Trimmer, Noise Reduction, Audio Enhancer, and Audio Normalizer were retired, so neither their windows nor their launchers nor their own commands exist any more. REFINE runs their work as the declick, trim, reduce noise, enhance, and normalise stages; it also carries the Parametric EQ and Dynamics stages those tools never had. REFINE's Dry Run reports what each enabled stage would change. The stages carry the controls those tools had - including the normalise stage's true-peak ceiling, loudness-range target and lossless mode - so nothing needs a second window to be reached.

### UNDO

UNDO holds the Undo Tag Edits card and a Guide: Undo Tag Edits link. The card opens by default and shows a Guide: Overview link and the Open Undo button. Open Undo starts the Undo Tag Edits window, where you choose a saved run and restore the files it changed. Undo Tag Edits is not part of a batch run, so this tab has no folder bar, Mode, SELECT ALL, Auto Start, Auto End, Clear Logs or Parallel controls, and its card has no checkbox. Opening Undo does not start or change a batch.

### SETTINGS

SETTINGS contains the Colour Palette, Theme Mode, and Typography controls. Use Save to persist the choices. The interface reports that saved changes take effect when each tool is next opened. The Windows Accent palette can refresh while the application is running when Windows accent information is available.

## Help Menu

The Help menu opens the documents and notices that ship with the installation:

- **User Guide: **Opens this guide.
- **Glossary: **Opens the list of the audio words the guides use, in plain English. Every window carries the same entry beside Help.
- **Quick Help: **Opens a short index of this guide's sections.
- **What's New: **Shows the changes recorded for the installed version.
- **Full Changelog: **Shows every released version's changes, and reports when the installation carries no changelog to read.
- **Licences: **Opens a read-only window listing the licence texts this copy ships, so you can read them without browsing the install folder.
- **About: **Shows the version of the copy you run, for example Version 3.4.0. Select Copy to put that line on the clipboard, so you can paste it into a message. A short Copied. under the buttons says the copy worked.

Licences shows the suite's own GPL-3.0 licence and its third-party notices, plus the GNU LGPL 2.1 text, Chromaprint's notice and the provenance record for the two bundled binaries that the LGPL text covers, fpcalc.exe and discid.dll. The list is what the copy actually carries: an installed build reads its licenses folder, and a source checkout reads the same files from the packaging folder, so the entry works before an installer exists. A text that is present but cannot be opened is reported rather than silently skipped, and a build that carries no texts says so instead of opening an empty window. The window itself is read-only. Open in default app hands the selected file to your usual viewer if you want to keep or print it, and the command line can print the same texts with audiosuite licences.

## Shared Run Controls

These controls appear on REFINE, ENRICH and UTIL. The UNDO tab has none of them.

- **Folder: **The shared directory used by ENRICH and directory-based UTIL tools. Use Browse Folder or enter a path, then confirm that it exists.
- **SELECT ALL: **Selects or clears the available cards in the current batch-oriented area. In REFINE it controls the seven Refinery stages.
- **Mode: **Dry Run previews the operation without committing changes. Live Update permits the selected tool to write tags or files.
- **Auto Start / Auto End: **Passes the corresponding start and end processing options to supported tools.
- **Clear Logs: **Deletes the `.txt` log files in the scanned folder when the batch finishes. In the standalone Audio Refinery window, Clear Logs is live and deletes only the previous `refinery_log.txt` in the output folder before a confirmed run starts; other files there are untouched.
- **Parallel: **Allows independent Enrich or Utility subprocesses to run concurrently. Dependency-aware scheduling still preserves required ordering.
- **Progress area: **During a batch run, the driver can show per-step status, an overall summary, estimated remaining time, and a progress bar.
- **Step notes: **A step can finish with something the run still owes you - CD Ripper tracks that did not rip, files a tag writer skipped or could not update, conversions skipped or failed. The driver prints that on the step's own line, and keeps the report on screen while it carries a note instead of hiding it when the batch ends. A note never means the step failed: the work it did was done.
- **Batch verdict: **When a finished batch recorded caveats, the report closes with one line naming every tool that reported one, in run order - for example, Batch verdict: 2 of 12 steps completed with caveats - BPM Analyzer: 2 of 12 tracks measured outside the 75-175 BPM range. Failed steps are counted at the start of that line. A long list of caveats is shortened with a count of how many were left out; each full note stays on its own step line.

## Enrich Tools

- **Metadata Scrubber: **Removes metadata while offering preservation choices for lyrics, Album Artist, and embedded artwork. The card shows the window's four switches in the same order and with the same labels: **Include subfolders**, **Preserve Lyrics (USLT/SYLT)**, **Preserve Album Artist (TPE2)** and **Preserve Embedded Art (APIC)**. Every switch is saved once and shared with the window, so either surface opens on what the other last saved. The custom-tag checklist belongs to the window only, because the batch handshake has no kept-tag option; a card note says custom tags are chosen in the Metadata Scrubber window's tag checklist, and the batch still uses the checklist's saved selection.
- **Audio Fingerprinter: **Generates fingerprints and identifies tracks through AcoustID. The card follows the window's rows and labels: its own **Include subfolders** switch, **fpcalc Binary (auto-detected if empty):** with Browse, **Look up tracks in the AcoustID database**, masked **AcoustID API Key:** with Save Key, Clear and a status line, **Write AcoustID tags to matched files**, **Also write MusicBrainz identifiers (track / artist / album) on a match**, **MBID Region:**, **Query MusicBrainz directly**, **Also write the retrieved ISRCs**, **Submit the files' own ISRCs to MusicBrainz**, masked **MusicBrainz Token (OAuth, scope submit_isrc):** with Save Token, Clear and a status line, **Album Match**, and **Min Score:** and **Max Length (sec):** sliders. Switches whose prerequisite is off are greyed out, and turning a prerequisite off clears them. Every non-credential setting on the card (scope, fpcalc path, switches, region, threshold and Max Length) is saved once and shared with the window, so either surface opens on what the other last saved; an old saved value of 121 from the earlier 5-second card slider opens as the 120-second default. The credentials stay in their encrypted stores, and an old plaintext card key is moved into the encrypted store on first open.
- **ReplayGain Analyzer: **Measures and writes loudness tags. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Target LUFS Level:**, **Tag format:** and **Apply track gain losslessly to MP3 files**. Tag format Auto writes R128 for Opus and ReplayGain elsewhere, ReplayGain keeps the older Opus comments, and R128 tags Opus files only. Every setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **Album Genre Tagger: **Builds album-level genre metadata with a minimum coverage percentage. The card shows the window's two controls in the same order and with the same labels: **Include subfolders** and **Minimum Coverage (%):**. Both settings are saved once and shared with the window, so either surface opens on what the other last saved.
- **Genre Sync: **Copies genre information from the configured custom-field hierarchy. The card shows the window's control with the same label: **Include subfolders**. The setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **BPM Analyzer: **Detects BPM within a configured range and analysis duration, with optional worker parallelism. The card shows the window's six controls in the same order and with the same labels: **Include subfolders**, **BPM Range (Min - Max):** (two sliders, minimum 40-300 and maximum 60-400 BPM), **Analysis Duration (s):** (10-300 seconds in 10-second steps), **Parallel Processing** and **Workers:** (a 1-8 slider). The range opens at 75-175, the duration at 30 seconds and the workers at the machine default. Every setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **Tempo Analyzer: **Derives tempo markings from BPM tags using the selected naming scheme. The card shows the window's two controls in the same order and with the same labels: **Include subfolders** and **Tempo Naming Scheme:** (a read-only combobox listing Italian, English, Descriptive, Numeric, Simplified, Dance and Running). Both settings are saved once and shared with the window, so either surface opens on what the other last saved; the scheme opens at Italian and the scope opens off.
- **Key Detector: **Detects musical key for each file, with analysis duration and optional worker parallelism. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Analysis Duration (s):** (10-600 seconds in 10-second steps), **Parallel Processing** and **Workers:** (a 1-8 slider). The duration opens at 90 seconds and the workers at the machine default. Every setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **Mood Analyzer: **Performs signal-based mood tagging with configurable duration and worker parallelism. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Analysis Duration (s):** (10-600 seconds in 10-second steps), **Parallel Processing** and **Workers:** (a 1-8 slider). The duration opens at 90 seconds and the workers at the machine default. Every setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **Album Art Sync: **Embeds and synchronises artwork. The card shows the window's five controls in the same order and with the same labels: **Include subfolders**, **Embedded Res:**, **Min Image Dimension (px):**, **Album Match Threshold:** and **Purge Hidden System Art**. Embedded Res: runs from 600 to 1200 px and opens at 800, and every setting is saved once and shared with the window, so either surface opens on what the other last saved.
- **Lyrics Manager: **Fetches and embeds synced or unsynced lyrics for audio files. The card shows the window's seven controls in the same order and with the same labels: **Include subfolders**, **Lyric Source:** (a read-only lrclib/sidecar combobox), **Request Timeout (s):** (1-60 seconds in 1-second steps), **Skip files that already have lyrics**, **Store unsynced lyrics when no synced lyrics are available**, **Parallel Processing** and **Workers:** (a 1-8 slider). The timeout opens at 10 seconds and the workers at the machine default; the provider opens at lrclib and both write switches open on. Every setting is saved once and shared with the window, so either surface opens on what the other last saved.

## Utility Tools

The cards are grouped under six captions, in workflow order: Convert & Import, Tags & Artwork, Analysis & Inspection, Repair & Processing, Organise & File Handling, and Plugins last. Cards are alphabetical inside a group, and a caption always starts a fresh row. The order on screen is the order a sequential batch runs its steps in.

Each card header shows its step number in that order and marks the step Ready or Blocked as its fields change; a tool whose switch is off counts as Ready. The Run Order Notes table below gives each card's place in the run, and the tab's Guide: Run order link opens it. A blocked step names the missing field in the Settings Required dialog, and the run report opens with the order used (for example, Order: Metadata Scrubber → Music Format Converter). Every card setting, including which tools are ticked, is saved when Master Driver closes and restored at the next launch. Every card also puts a controlling field before the fields it decides: a switch or selector that changes another field's choices or enabled state sits above that field, and the card keeps the same order as the tool's own window.

### Convert & Import

- **ASX Playlist Extractor: **Extracts audio streams from ASX playlist files, restores files replaced by a Duplicate Finder stub, and can include subfolders; Live Update uses permanent extraction. The card shows the same **Include subfolders** switch as the standalone window. The setting is saved once and shared with the window, launcher and `audiosuite asx-extract`, so each surface opens on what the other last saved; a change saves at once, and a launcher flag or batch value overrides only that run and saves nothing.
- **CD Ripper: **Rips CDs to FLAC, MP3, OGG, M4A, WAV, or Opus with MusicBrainz metadata lookup. Card options follow the order of the CD Ripper window's shared controls and use the same labels: an optional Tracks filter, Output Directory, Output Format, Quality, Write CUE sheet alongside ripped tracks, Verify Rips, Test and copy (verify all tracks first), Read Mode and Read Attempts (Paranoid only), each on its own row. The format list shows the title-case names and the quality choices follow a format change at once, including a pre-filled format, and the slider keeps its place while the choices change. The output folder and every other setting are one saved value shared with the window, so both open on what the other last saved. Read Attempts is greyed unless Read Mode is Paranoid, and choosing Test and Copy turns Verify Rips on as rip-twice. The CD drive choice, the MusicBrainz and Discogs lookups, the album metadata fields and the interactive track list belong to the window only, because they need the disc in the drive and your review; a card note says so.
- **CUE Sheet Generator: **Writes one `.cue` sheet for a folder of track files, one `FILE` block per track with its number, title and performer. The sheet defaults to `album.cue` beside the tracks, and the folder is read one level deep, because each folder is its own album. Card options follow the window's labels and order: **Sheet file (optional):**, **Album title:** and **Album artist:**. All three settings are saved once and shared with the standalone window, launcher and `audiosuite cue generate`, so the window and card open on what the other last saved and the command uses the saved value when an option is omitted; a change saves at once, and a launcher flag or batch value overrides only that run and saves nothing.
- **Music Format Converter: **Detects the input format, then converts to a selected output format and quality. Card options follow the window's labels and order: `Output Directory:`, `Output Format:`, `If Output Exists:`, `Stream copy (remux, no re-encode)`, `Quality Preset:`, `Rate Mode:` and `Bitrate (kbps):` on one row, `Sample Rate:`, `Resampler:`, `Bit Depth:`, `Delete original files after successful conversion` with the same red warning as the window, `Normalize MP3 output to target loudness`, `Target Loudness (LUFS):` and `Apply TPDF dither when reducing bit depth`. Bitrate, Rate Mode, Resampler, Stream copy and the sample rate reach the converter through the same validation the window uses, so a codec cannot be asked for a pair it does not support: unsupported options block the step with the reason before a window opens. If Output Exists on the card offers Replace, Skip and Rename and defaults to Replace, because a batch cannot prompt, while the window keeps Ask as its default and the card note says so. The sample-rate and bit-depth lists are the tool's own, so every value a card offers is one the parser accepts; a codec can still refuse a supported value, as SPX does for any sample rate other than Keep source because libspeex supports only 8, 16 or 32 kHz. Bit Depth is greyed out unless the output format is WAV, the card follows the format as soon as it changes, including a pre-filled one, and it resets the depth to auto with the same amber caption as the window when you pick another format. All fourteen settings are saved once and shared with the window, so either surface opens on what the other last saved: a saved Ask opens as Replace on the card while the window keeps Ask. Subfolders are scanned and mixed source formats are accepted, and the output-format list narrows to what the detected inputs can actually reach and offers only supported outputs.

### Tags & Artwork

- **Album Art Normalizer: **Resizes and normalises embedded artwork with a selectable target size and supports folder.jpg normalisation. Card options follow the order of the standalone window's shared controls: **Include subfolders** first, then **Embedded Image Resolution:**, a slider over 600×600, 800×800, 1000×1000 and 1200×1200 that opens at 800×800 and shows the 600 to 1200 px span. The slider shows the size label while storing the pixel number (600, 800, 1000 or 1200) for `--size`. The resolution and the subfolder choice are each one saved value shared with the standalone window, so either surface opens on what the other last saved.
- **Artwork Extractor: **Writes each file's embedded cover beside it as `cover.jpg` or `cover.png` without rewriting a tag or audio byte. The card shows the same three controls as the standalone window, in the same order and with the same labels: **Include subfolders**, **Sidecar name:** and **Replace an existing sidecar**. Existing sidecars are kept unless Replace an existing sidecar is ticked, and Include subfolders walks a library tree. All three settings are saved once and shared with the standalone window, launcher and `audiosuite artwork`, so each surface opens on what the other last saved; a change saves at once, and a launcher flag or batch value overrides only that run and saves nothing.
- **Tag Editor: **Edits common tags in an interactive grid. The card carries the note "Tag Editor has no batch settings and opens for interactive editing." The driver passes its directory, mode, auto-start and auto-end settings to the window, so a batch cannot be rewritten mid-run.
- **Tag Field Updater: **Scans and updates tag fields. The card shows the same five controls as the standalone window, in the same order and with the same labels: `Rule template:` with its Edit... button, `Saved group:` with Load and Save as..., `Tag from filenames`, the required hint while the pattern box is empty, the multi-line `Filename patterns:` editor with the full default pattern set and the `Only fill blank tags` switch, followed by the dry-run note. Selecting a template clears the filename source, and loading a group fills the pattern box and fill choice. The five settings are saved once and shared with the window and the command line, so each surface opens on what the other last saved; a change on either surface is saved at once, and opening the card or starting a run never saves. A launcher flag overrides only its own setting for that run without changing the saved value.

### Analysis & Inspection

- **Library Statistics Dashboard: **Reads existing tags and presents read-only library statistics. The card shows the same **Scan Mode:** choice (Incremental Scan, Full Scan or Direct Scan), the five optional export rows **Export CSV (optional):**, **Export JSON (optional):**, **Export M3U (optional):**, **Export HTML (optional):** and **Export Rekordbox XML (optional):** with Browse buttons, and the **Camelot column** switch, in that order. The standalone window shows the same **Scan Mode:** row below its control strip, whose **Mode:** keeps the shared Dry Run and Live Update choices; both surfaces use the same caption column, so no label is cut off. All seven settings are saved once and shared with the standalone window, launcher and `audiosuite stats`, so each surface opens on the value the other last saved; a given option or batch value overrides only that run and saves nothing. The card passes its Camelot choice explicitly, including `--no-camelot` when switched off, so a saved tick cannot leak into a batch run.
- **Spectral Viewer: **Renders and exports FFT spectrograms of the selected files. The card offers the same seven settings as the window, with the same labels, order, bounds and step: **Export folder (optional):** with Browse (dialog title `Select Spectrogram Export Folder`), one **Time (s):** row with inline start and end fields and the `0 = to end` rule, **Max frequency (Hz):**, **Colour range (dB)** (10 to 140 in steps of 5), **FFT size (samples):** (256 to 16384 in steps of 256) and **Colour map:** (magma, inferno, viridis, plasma or `gray`). All seven settings are saved once and shared with the standalone window, launcher and command, so either surface opens on the value the other last saved; a change saves at once, and a launcher flag overrides only its own setting for that run. A red caption under the typed fields explains an invalid window, and the card checks the same rule before launch so a bad value marks the step Blocked with the viewer's reason. A batch with an export folder writes one PNG per file without opening a window, while a batch with no folder keeps the window.

### Repair & Processing

- **Channel Tools: **Applies mono, dual-mono, phase, mid/side and width rules in place. The card shows the same rows as the standalone window: **Include subfolders**, **Operation:**, **Width (percent):**, **Dual-mono source:** and **Invert target:**, with the same choice names, order and ranges. The card prints the rule the chosen settings apply, in the same words the standalone window uses. The operation, width, source, invert target and sub-folder choice are saved once and shared with the standalone window, so either surface opens on the value last saved by the other.
- **Duplicate Finder: **Finds duplicate recordings by fingerprint and quarantines, deletes or stubs the extras. The card shows the same four controls as the window, in the same order and with the same labels: **Exact matching:**, **Similarity threshold:** (0.02 to 0.40 in steps of 0.01), **On duplicate:** with its hint line and **Quarantine folder:** with its hint line and **Browse** button (dialog title `Select Quarantine Folder`). The card greys the Quarantine folder and its caption unless the duplicates are quarantined, exactly as the window does. All four settings are saved once and shared with the standalone window and the command line, so each surface opens on what the other last saved; a launcher flag overrides only its own setting for that run without changing the saved value.
- **Pitch / Time: **Changes tempo or pitch across the selected folder: Tempo mode changes length and keeps pitch, Pitch mode changes pitch and keeps length. Each result is a new file beside its source, and the original is never modified. The card shows the same **Change:** choice (Tempo or Pitch) followed by **Tempo rate (factor):** and **Pitch shift (semitones):** sliders as the standalone window, in the same order and with the same labels and bounds. The window's live `Setting:` line stays in the window only, because it reports the setting and is not a card input. All three settings are saved once and shared with the standalone window, launcher and `audiosuite pitchtime`, so either surface opens on the value the other last saved; a change saves at once, and a launcher flag or batch value overrides only that run and saves nothing.
- **Restoration (Declip): **Reconstructs flat-topped peaks lost to clipping, removes clicks, corrects wow and reduces reverb. The card uses the same ordered **Stages:** list editor, caption, hint and empty default as the window, then the same **Mode:** and six settings with the same labels, bounds and step. A non-empty stage list is passed as `--stages`, for example `decrackle,declip`. Diagnosis is not offered in the card because it never starts a write batch: the card carries the note "Note: Diagnose is available in the Restoration window or with audiosuite declip --diagnose." The nine settings are saved once and shared with the standalone window.
- **Spectral Repair: **Repairs one or more regions of a spectrogram. The card offers the same seven settings as the window, with the same labels, bounds and step: Operation, Band (Hz), one **Time (s):** row with inline start and end fields and the `0 = to end` rule, Attenuation (dB), Heal method (interpolate, spectral or harmonic) and FFT size (samples). The Regions list, Add Region and Remove Region stay in the window, because a batch applies one selection to every file; the card carries the note "Note: The Regions list, Add Region and Remove Region are available in the Spectral Repair window; a batch run applies the selection above to every file." All seven settings are saved once and shared with the standalone window, so either surface opens on the value the other last saved, and a launcher flag overrides only its own setting for that run. The window adds Apply All, the Regions list editor and looped Play Before and Play After previews.
- **Stem Separator: **Separates tracks into vocals, drums, bass, other, guitar and piano stems. The card shows the same rows as the standalone window: **Include subfolders**, then the **Output** group with **Stem output folder:** (with the same **Select Stem Output Directory** Browse dialog), **Format:**, **Bit depth:** and **Sample rate:**; the **Model and device** group with **Demucs model:**, **Device:** and Re-check; and the **Stems** group with **Two stems: vocals and instrumental**, the three-column grid **Vocals**, **Drums**, **Bass**, **Other**, **Guitar**, **Piano**, and **Also write the mix**. The required caption is the same six-stem sentence as the window and hides once the output folder is set and a selectable stem is ticked or Two stems is on. Guitar and piano are greyed out for four-stem models and every stem switch is greyed out in Two-stem mode. All fifteen settings are saved once and shared with the standalone window, so either surface opens on the value last saved by the other. The device choices and the sentence about the device the run will use match the window, with a Re-check button, so a batch says whether torch will use the GPU before it starts.
- **Waveform Editor: **Opens the Waveform Editor window for the selected folder with its shared settings filled in: **Edit script:** (for example `crop:0-60,gain:-3`), **Rewrite source files in place**, **Output folder (optional):** and **Output format:** in that order. The card and window save all four settings in the same place and declare the interactive editor controls in a card note. The window loads the folder's first supported audio file, and edits are applied and saved in the window; the launch writes nothing by itself. In-place overrides Output folder and Output format; those seed the Save As suggestion and Dry run plan. A blank or malformed script marks the step Blocked before launch, the card refuses an output folder or explicit format when In-place is ticked, and a red caption explains the conflict.

### Organise & File Handling

- **Audio Joiner: **Joins a folder's files into one output in the order you set, with gaps or equal-power crossfades at the boundaries. The card shows the same parameter rows as the standalone window: **Segments:** with the ordered list editor (**Move up**, **Move down** and **Reload**), **Output file (optional):** with the same Browse dialog, **Gap (ms):**, **Crossfade (ms):** and **Stream-copy when every segment already matches the first file**. The card and the window save the five settings in the same place, so either surface opens on the value the other last saved.
- **Tag-Based File Reorganizer: **Moves or copies files into a folder hierarchy based on tags. The card shows the same four rows as the standalone window, in the same order: **Destination Directory:** (required, with the red required caption while blank), **Action:** (**Copy** or **Move** in a drop-down), **Specific Artists Pattern:** and **Various Artists Pattern:** (multi-line boxes starting at the same default templates). The card's Browse dialog uses the same title, **Select Destination Directory**, and the card and window save the four settings in the same place, so either surface opens on the value last saved by the other.
- **Track Splitter: **Splits recordings into tracks at their silent gaps. The card shows the same rows as the standalone window: **Tracks go to:**, **Minimum silence (ms):**, **Silence threshold (dBFS):**, **Minimum track (ms):**, **Boundary:**, **Naming pattern:** and **Write a CUE sheet describing the source's track starts**. The card and the window save the seven settings in the same place, so either surface opens on the value last saved by the other. A blank or bad naming pattern shows the required caption or the tool's reason and marks the step Blocked before launch.

### Plugins

- **Example Tool: **The bundled example plugin's card, kept as a worked demonstration of the plugin system. It is enabled by default; turn it off in the plugin preferences if you do not want it in the tab.

A plugin with no UI entry is rendered as a generic card, with its installed origin shown.

### Run Order Notes

| Card id | Run order note |
|---|---|
| asx_extractor | Runs first: extracts the playlist's tracks into the library so every later step sees them. |
| cd_ripper | Runs in Convert & Import after ASX extraction, writing ripped tracks before conversion. |
| cue_sheet | Runs after the CD ripper, writing the folder's sheet from the tracks already present. |
| converter | Runs before analysis: it writes the converted files that Library Statistics and the viewer then scan. |
| album_art_normalizer | Runs in Tags & Artwork before artwork embedding, resizing the image files the Artwork Extractor then embeds. |
| artwork | Runs after album art normalisation, embedding the cover the tag steps expect. |
| tag_editor | Runs before the field updater, so its edits are the tags the later steps read. |
| tag_field_updater | Runs after Tag Editor, updating fields from tags or filenames. |
| library_stats | Runs after conversion so its scan sees the converted files and final tags. |
| spectral_viewer | Runs in Analysis & Inspection after conversion; with an export folder it writes one image per file. |
| channel_tools | Runs in Repair & Processing before duplicate scanning, applying the channel rule to the files. |
| duplicate_finder | Runs after the repair steps so it compares the final files and can quarantine copies. |
| pitch_time | Runs before restoration, changing speed or pitch on the selected files. |
| restoration | Runs after Pitch / Time so restoration cleans the audio that step produced. |
| spectral_repair | Runs after Restoration, applying its saved spectral edit to the folder. |
| stem_separator | Runs after the repair steps, writing each track's stems into its own subfolder. |
| waveform_editor | Runs after Stem Separator, opening the Waveform Editor window with the folder's first supported file and its saved waveform script prefilled. |
| audio_joiner | Runs in Organise & File Handling before the Reorganizer, joining the files it is given. |
| file_reorganizer | Runs after Audio Joiner, moving or copying files into the tag-driven folders the splitter then uses. |
| track_splitter | Runs last, splitting the organised recordings into tracks. |
| example_tool | Runs last as a plugin step, after every built-in utility. |

## Batch Execution

The driver builds a step for every selected registered tool. In sequential mode, steps run in the displayed order. In Parallel mode, independent steps may run together, while declared dependencies are held until their required step completes. Tempo depends on BPM when both are selected. Standalone tools are marked as skipped by the parallel batch path because they open their own interface.

Each step reports pending, waiting, running, completed, refused, failed, or skipped status. The orchestrator retries failed subprocess steps using the suite's retry policy. The final report opens with the order the steps ran in, and includes totals, failed and skipped counts, individual step results, and elapsed time.

A step that fails with a transient file-system error (a permission or input-output error) is retried twice: the driver waits two seconds, then four, before trying again. After the second retry the step is marked failed and the batch carries on with the next step, so one locked or unreadable file cannot abandon the rest of the run. A step that never completed shows as failed and carries no note, because there is no finished work to caveat. The one ordering the driver imposes is declared rather than learned: Tempo waits for BPM when both are selected.

A step whose required step did not succeed is skipped rather than started, in both sequential and Parallel mode. Its line gives the reason: skipped: dependency 'bpm' failed when BPM ran and failed, or did not run when BPM was itself skipped. Starting Tempo against files BPM never tagged would write a tempo marking derived from nothing and report the step as completed, which is why the dependant is refused instead.

A step is reported as refused when another run was already processing its folder. The step did nothing at all, so its line carries the reason rather than a failure, and any step that needed it is skipped in the same way.

While a batch runs, the control strip shows one line per step (for example, `[2/6] Mood Analyzer ▶ running  (0:12)`), an overall line with the completed count, the elapsed time and an estimate of the rest (for example, `Overall: 1/6 completed · 1 running · Elapsed: 0:12 · ETA: 0:45`), and a progress bar. The estimate is the average duration of the steps that have already finished multiplied by the number still to run; after a first batch, the per-tool durations the driver records in audio_suite_config.json (under tool_durations) let it show an estimate before any step has finished on later runs. The progress widgets appear when the batch starts and hide when it completes.

## Safe Operating Practices

- Use Dry Run first, especially for conversion, reorganization, artwork changes, and metadata cleanup.
- Keep a backup of important audio files before Live Update or any operation that moves, copies, deletes, or overwrites files.
- Confirm the directory path before launching. The driver validates that required directories exist.
- For conversion, review the detected input format, output format, quality, output directory, and delete-originals setting.
- Do not close the application while a batch is running unless you accept that child processes may be interrupted.
- Open Undo Tag Edits from the UNDO tab to restore batch changes; it restores tag edits, in-place audio writes byte for byte (including Audio Refinery's Normalise stage), moved files, copies that a run made, files a run deleted (including Duplicate Finder delete and ASX stub removals), removed playlists, and stubs a run created.

## Troubleshooting

- **The process will not start: **Select the required directory, verify that it exists, and select at least one tool or Refinery stage.
- **A card is missing: **The card is loaded from the registry and its card module. Check the application log for an import or card-build warning.
- **A standalone tool does not run in the batch: **Open standalone tools from their cards, and open Undo Tag Edits from the UNDO tab. Standalone tools are designed to launch their own window and are not ordinary blocking batch steps.
- **The output is unchanged: **Confirm that the run was Live Update rather than Dry Run, and check the per-step status and logs for failures or skips.
- **Startup is blocked: **The launcher pre-flight check found a compile or import-chain problem. Correct the reported source or dependency issue, then start the launcher again.

## Related Launchers

Every registered tool also has its own suite launcher where one exists. The Master Driver uses the registry's script filename and category to decide how to launch it; direct launchers are useful when a tool needs its own dedicated workflow or window.

The five DSP utilities REFINE absorbed are the exception: they no longer have launchers of their own. Their full option sets live on REFINE's stages - the Custom DSP editor on the enhancement stage, and the true-peak, loudness-range and lossless controls on the normalise stage - and the command-line route is audiosuite refine with the stage selected.

## Stop, Help and Reports

- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.

### Quick Help

Quick Help in the Help menu opens a short index of this guide's sections. It links to Setup, Dry Run and Live Update, Results and Troubleshooting.

1. Setup: choose the folder and the settings. Dry Run only writes a report and changes no file.
2. Press Start. The Processing tab shows each file as it is done.
3. Stop ends the run after the file being written. Nothing else is started.
4. Results shows what happened. View Log opens the report, and Undo This Run puts the files back as they were.

Help > User Guide opens the full guide, and Help > Glossary explains the audio words.
