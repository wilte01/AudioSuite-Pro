---
title: Album Genre Tagger - User Guide
subtitle: Based on the current Album Genre Tagger implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Album Genre Tagger consolidates per-track TITLEGENRE metadata into one album-level genre value. It reads the supported audio files whose tags it can read in a selected directory, checks how many files contain TITLEGENRE, builds a sorted list of unique genre values, and writes that result to ALBUMGENRE on every file when the coverage requirement is met. It also marks the result with ALBUMDERIVED = Y.

The tool is intentionally guarded by a coverage check. If too few files have TITLEGENRE, it stops before Phase 2 so an incomplete track-level sample does not produce an album-level tag.

The selected folder is one album. The *Include subfolders* switch keeps that rule for a whole tree: when it is ticked, every folder below the selected one that holds audio is read, gated and written as its own album, so one album's consolidated genre never reaches another album's files. Leave it off to process the selected folder alone.

## Supported Input and Output

- **Input files: **Any of the fifteen suite audio formats whose tags the shared tag layer can read are scanned: .mp3, .flac, .ogg, .m4a, .mp4, .opus, .wav, .aiff, .aif, .wv, .ape, .mpc, .spx, .dsf, and .wma. `.aac` has no tag handler, so its tags cannot be read.
- **Input tag: **TITLEGENRE is read from each file through the shared, format-aware tag handler (TXXX for ID3 files, Vorbis comments for FLAC/OGG/Opus/Speex, APEv2 items for WavPack/Monkey's Audio/Musepack, MP4 freeform tags for M4A/MP4, and ASF attributes for WMA).
- **Output tag: **ALBUMGENRE receives the sorted unique genres joined with semicolons and spaces, stored through the same format-aware handler as the input.
- **Derived flag: **ALBUMDERIVED is written as Y when the consolidation write runs.
- **Other files: **Files outside those fifteen extensions are not part of this operation. Sub-folders are included only when *Include subfolders* is ticked.

## How Consolidation Works

1. The selected directory is scanned for supported audio files. With *Include subfolders* ticked, every folder below it that holds audio is scanned too, and each folder is treated as its own album.
1. Phase 1 reads TITLEGENRE from each supported audio file and records readable values.
1. Coverage is calculated per album folder, as files with TITLEGENRE divided by the audio files whose tags can be read.
1. If a folder's coverage meets the configured minimum, its unique genre values are sorted alphabetically.
1. The sorted values are joined into one string, for example Rock; Soul; Vocal.
1. Phase 2 writes that folder's ALBUMGENRE and ALBUMDERIVED to every supported file whose tags can be read in that folder. An `.aac` file is reported as skipped and is not written, because it has no tag handler to write through.

A file without tags, without TITLEGENRE, or with an unreadable tag is counted as a read error and does not contribute to coverage. An `.aac` file has no tag handler, so it can never carry TITLEGENRE: it is reported as a read error and left out of the coverage denominator, which keeps it from lowering the percentage for an otherwise fully tagged album. If every file in the folder is raw AAC, there is no coverage figure to measure: the run stops and reports that no file could be read.

## Quick Start

1. Open AlbumGenre_Tagger.pyw from the AudioSuite-Pro folder.
1. On Setup, select the directory containing the album's audio files.
1. Move the Minimum Coverage slider to the percentage of files that must have TITLEGENRE.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN GENRE CONSOLIDATION.
1. Review the Phase 1 coverage result and the proposed consolidated genre.
1. Run again with Live Update when the result is correct.

## GUI Tabs

### Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory picker, run mode, the Minimum Coverage slider, shared run controls, presets, and the start button. The selected path must exist and be a directory. The last-used directory is restored from shared suite configuration when no path is supplied. The scan scope and Minimum Coverage are saved once and shared with the Master Driver card, so either surface opens on the value the other last saved.

- **Minimum Coverage (%): **A slider over the integers from 0 through 100, showing the chosen percentage above its track and the span at its right. The default is 50, meaning at least half of the audio files must have TITLEGENRE.
- **Include subfolders: **Off by default. When ticked, each folder below the selected one is processed as its own album: Phase 1, the coverage gate and the Phase 2 write all apply per folder, and a folder that fails the gate is skipped while the others continue.
- **Dry Run: **Reads and consolidates the data and reports what would be written without changing tags.
- **Live Update: **Writes ALBUMGENRE and ALBUMDERIVED to the supported audio files after the coverage gate passes.
- **Presets: **Save and reload the current run mode and minimum coverage through the shared suite configuration, or delete a saved preset.
- **Auto Start / Auto End: **Auto Start can begin a Master Driver launch automatically. Auto End closes the window after completion or a coverage failure when enabled.
- **Clear Logs / Parallel: **These values mirror Master Driver orchestration state; the Album Genre Tagger analysis itself is single-threaded.

### Processing

![The Processing tab part-way through a run](images/processing.png)

The Processing tab shows Phase 1 progress with processed count, files that contain TITLEGENRE, and read errors. It then lists Phase 2 dry-run or update statuses for each supported audio file. The progress bar reserves an additional step for the write phase.

### Results

![The Results tab after a finished run](images/results.png)

Results shows elapsed time, total files, files with TITLEGENRE and their coverage percentage, unique genres found, files updated or would be updated, and read or write errors. It also displays the consolidated album genre string. View Log opens AlbumGenre_Tagger_Log.txt, and Open Folder opens the source directory because tags are changed in place.

## Logs and Recovery

The GUI writes AlbumGenre_Tagger_Log.txt in the selected directory. The log contains the mode, directory, scan scope, coverage requirement, Phase 1 results, coverage decision, unique genre counts, consolidated tags, Phase 2 statuses, and summary. A run over more than one folder names each folder before its Phase 1 section and reports one `folder: genres` line per album. Use the suite's Undo Tag Edits workflow for available snapshots, and retain an independent backup before live metadata changes.

## Coverage Gate

The gate compares the actual coverage percentage with Minimum Coverage. The comparison requires coverage to be at least the configured value. The denominator is the number of scanned files whose tags can be read, so a file with no tag handler does not count against the album. For example, with 10 readable audio files and 5 readable TITLEGENRE values, coverage is 50.0 percent: a 50 percent requirement passes, while a 60 percent requirement fails. Two fully tagged files beside one unreadable container still measure 100.0 percent.

The gate is applied to each album folder separately. When a single folder's gate fails, the application writes a failure log and shows the total, files with TITLEGENRE, measured coverage, required coverage, and an insufficient coverage status; no ALBUMGENRE or ALBUMDERIVED writes are attempted. In a recursive run, a folder that fails is reported and skipped while the folders that pass are still written.

## Dry Run and Live Update

- **Dry Run: **The writer validates each target operation and reports [DRY RUN], but does not modify any tags.
- **Live Update: **The writer saves the consolidated value and ALBUMDERIVED flag to each supported audio file after Phase 1 passes.
- **In-place operation: **There is no output directory; source files are updated in their selected directory.
- **Undo support: **The run is placed inside the suite batch undo context for tag edits. Keep backups for dependable recovery.

## Command Line

The registered command is album-genre. It supports unattended analysis and uses the same coverage gate as the GUI. Examples:

python -m audio_suite_shared.cli_app album-genre <folder> --dry\
python -m audio_suite_shared.cli_app album-genre <folder> --coverage 75\
python -m audio_suite_shared.cli_app album-genre <folder> --coverage 50 --json\
python -m audio_suite_shared.cli_app album-genre <folder> --recursive

The --coverage option accepts 0 through 100 and defaults to 50. The --recursive / --no-recursive pair is off by default; with --recursive, each folder below the selected one that holds audio is processed as its own album. Use the shared dry-run option to preview changes and --json to print the structured result. The command reports coverage failures separately from ordinary write errors. A run that cannot measure anything (an empty folder, or one holding only containers whose tags cannot be read) writes nothing and exits 1, with the reason on stderr and in the JSON document's error field.

## Master Driver Use

From the Master Driver, open ENRICH and select Album Genre Tagger. The card shows the window's two controls in the same order and with the same labels: **Include subfolders** and **Minimum Coverage (%):**. Both settings are saved once and shared with the window, so either surface opens on what the other last saved. The driver passes the shared directory, Dry Run or Live Update mode, start and end flags, the configured coverage value, and its Include subfolders switch. A driven launch can auto-start, while the child window displays inherited orchestration controls.

## Troubleshooting

- **No supported audio files found: **Select a directory containing files in one of the fifteen audio formats whose tags it can read. Other file types are ignored, and sub-folders are scanned only when *Include subfolders* is ticked.
- **Coverage check failed: **Add or repair TITLEGENRE tags, choose a directory with the intended album files, or lower the minimum only when the available metadata is sufficient for your workflow.
- **Genres are missing: **The source file may have no tags, no TITLEGENRE field, or an unreadable tag. Review Phase 1 entries and the log.
- **The result contains several genres: **That is expected when multiple unique TITLEGENRE values exist; the tool sorts them and joins them in one ALBUMGENRE string.
- **Write errors occurred: **Check file permissions, locks, and the per-file messages in AlbumGenre_Tagger_Log.txt.
- **Nothing changed: **Confirm that the run was Live Update rather than Dry Run and that the coverage gate passed.

## Stop, Help and Reports

- **Stop: **Click Stop on the Processing tab. The file in hand finishes and
  keeps its result, the run report is written, and the files not yet started
  are skipped. The report says how many were not started.
- **Live Update question: **A Live Update run asks "Write Changes?" before
  it touches the first file. Yes starts the run; No leaves every file as it
  was. Dry Run never asks, and a run started by the Master Driver does not
  ask, because nobody is at the window to answer.
- **Quick Help: **The button opens a short help page inside the window, so it
  works without a word processor. Help still opens this guide.
- **Undo This Run: **The Results tab has this button. It puts back the tags
  this run wrote, asks before it changes anything, and is greyed out when the
  run wrote nothing to undo.
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
