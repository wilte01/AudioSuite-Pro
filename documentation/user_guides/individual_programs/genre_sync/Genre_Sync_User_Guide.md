---
title: Genre Sync - User Guide
subtitle: Based on the current Genre Sync implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Genre Sync derives the standard Genre field from custom genre metadata already stored in each audio file. It reads the file's TITLEGENRE, ARTISTGENRE, ALBUMGENRE, ALBUMARTISTGENRE, and Album Artist values, applies a deterministic priority tree, and can write the selected genre plus a derived-source marker.

The tool processes supported audio files in the selected folder, or in every subfolder when **Include subfolders** is ticked, with one worker slot per logical CPU (at most eight). Dry Run reports the decisions without changing tags; Live Update writes changes in place.

## Supported Input

Genre Sync uses the shared Audio Suite supported-extension list, including MP3, FLAC, OGG, M4A, Opus, WAV, and AIFF variants. The selected directory must contain at least one supported audio file.

## Quick Start

1. Open Genre_Sync.pyw.
1. Select the music directory.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN GENRE UPDATE.
1. Review the selected source and skipped/error entries in Processing and Results.
1. Run again in Live Update when the derived Genre values are acceptable.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory picker, mode, shared run controls, presets, a Guide link to the resolution rules, and the start button. The last-used directory is restored from shared suite configuration.

- **Dry Run: **Analyse and report the selected genre without writing metadata.
- **Live Update: **Write the standard Genre field and the derived marker when a usable source is resolved.
- **Presets: **Save, load, and delete the run mode and subfolder scope through shared suite preset storage.
- **Include subfolders: **Off by default, which scans only the selected folder. When ticked, every supported file in every subfolder is processed in one pass and each result is labelled with its path relative to the selected folder. The choice is saved once and shared with the Master Driver card, so either surface opens on what the other last saved, and a preset also carries it.
- **Auto Start / Auto End: **A Master Driver launch can start automatically and close the window after completion when configured.
- **Clear Logs / Parallel: **These values mirror Master Driver orchestration state; the tool's own worker processing remains managed by its processor.

## Genre Resolution Rules

For each file, the resolver applies these rules in order:

1. TITLEGENRE always wins when it contains a non-blank value.
1. For an Album Artist equal to Various Artists, use ARTISTGENRE first, then ALBUMGENRE.
1. For all other albums, use ALBUMGENRE first, then ALBUMARTISTGENRE.
1. If no usable field exists, report No genre fields available and do not update the file.

The resolver treats ordinary whitespace and several Unicode blank characters as empty. A field that exists but contains only visual whitespace cannot become the selected genre.

## Tags Written

On a Live Update when a source is resolved, Genre Sync writes the selected value to the format-appropriate standard Genre field, such as TCON for MP3, and writes the derived source marker through the shared tag helper. The marker identifies the winning source:

- **Title selection: **Derived value Title.
- **Artist selection for Various Artists: **Derived value Artist.
- **Album selection: **Derived value Album.
- **Album Artist selection: **Derived value Album Artist.
- **Undo: **Live tag writes are recorded in the suite's batch undo context.

## Status Categories

Each Processing line opens with one of these status tokens in square brackets:

- **UPDATED: **Live Update changed the genre fields.
- **DRY_RUN: **A usable source was selected and the file would be updated in Live Update; the line says Would set.
- **SKIPPED: **The current standard Genre already equals the resolved genre.
- **NO_CHANGE: **No usable custom genre field matched the rules, so there is nothing to set.
- **ERROR: **Tag reading, resolution, or writing raised an error for the file.

## Processing and Results

![The Processing tab part-way through a run](images/processing.png)

![The Results tab after a finished run](images/results.png)



Processing shows one worker slot per logical CPU (at most eight), a progress bar, the processed, updated, skipped and error counts, and per-file decision text. Work is retried through the shared processor recovery path. Results reports the total, updated, skipped, no-genre and error counts with the elapsed time, then opens the Results tab when complete.

## Logs

- **Dry Run log: **genre_dry_run_log.txt in the selected directory.
- **Live log: **genre_sync_log.txt in the selected directory.
- **Sections: **Mode, Sub-folders, updated or would-update files, already-correct skips, files with no genre fields, errors, and a summary with counts and elapsed time.

## Command Line

The registered command is genre-sync. Examples:

python -m audio_suite_shared.cli_app genre-sync <folder> --dry\
python -m audio_suite_shared.cli_app genre-sync <folder> --live\
python -m audio_suite_shared.cli_app genre-sync <folder> --recursive --dry\
python -m audio_suite_shared.cli_app genre-sync <folder> --json

The CLI accepts the shared directory, dry-run/live, sub-folder scope, and JSON options. It validates that the supplied path exists and is a directory. Text output reports files, updated, skipped, no-genre, errors, and elapsed time. Omitting `--recursive`/`--no-recursive` uses the scope the window or card last saved, else off; an explicit flag overrides the saved scope for that run without changing the saved value.

## Master Driver Use

From the Master Driver, open ENRICH and select Genre Sync. The card shows the window's **Include subfolders** control with the same label, and the setting is saved once and shared with the window, so either surface opens on what the other last saved. The driver passes the directory, Dry Run or Live Update mode, subfolder scope, Auto Start, Auto End, and display-only orchestration state. A driven launch can auto-start and locks inherited controls in the child window.

## Troubleshooting

- **No supported audio files found: **Select a directory containing supported audio files, or tick Include subfolders when the audio lives in subfolders.
- **No genre fields: **Check TITLEGENRE, ARTISTGENRE, ALBUMGENRE, and ALBUMARTISTGENRE values and confirm they are not blank or whitespace-only.
- **A file is already correct: **SKIPPED is expected when the standard Genre already equals the resolved value.
- **Unexpected source selected: **Check the Album Artist value: Various Artists changes precedence from Album Genre to Artist Genre.
- **Tags did not change: **Confirm Live Update was selected. Dry Run never writes metadata.
- **A file errors: **Review the per-file message and genre_sync_log.txt for tag-reader or writer details.

## Safety and Recovery

Run Dry Run first and review which field wins for each file. Live Update modifies tags in place. Keep backups of important files and use the suite's Undo Tag Edits workflow for available snapshots.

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
