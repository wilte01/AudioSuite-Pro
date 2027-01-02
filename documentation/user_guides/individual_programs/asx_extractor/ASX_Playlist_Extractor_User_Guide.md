---
title: ASX Playlist Extractor - User Guide
subtitle: Based on the current ASX Playlist Extractor implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

ASX Playlist Extractor processes Windows Media ASX playlist files in a selected directory. It reads each playlist's first usable ref link, resolves the linked audio file, verifies that the target exists, and optionally copies that audio file into the selected directory. In permanent mode it then removes the ASX playlist, leaving the audio file as the extracted result.

It also restores a file that Duplicate Finder replaced with a suite stub: the kept audio is copied under the original name and the duplicate's tag snapshot is reapplied. The tool is deliberately staged: it does not remove an ASX playlist when its audio copy or restore fails, which keeps the playlist available when an extraction cannot be completed.

## Input and Output

- **Input: **Files whose extension is .asx, matched case-insensitively. They are read from the selected folder only unless **Include subfolders** is ticked.
- **Playlist reference: **The first <ref> XML element with a non-empty href attribute.
- **Audio result: **The referenced audio file is copied into the selected directory with metadata preserved by copy2.
- **Stub restore: **A playlist carrying the `AudioSuite:stub-version` marker is restored instead of merely copied: the kept audio is copied under the stub's stem and the keeper's extension, then the duplicate's tag snapshot is applied. The stub is removed only after the final file exists.
- **Playlist cleanup: **In permanent mode, the ASX file is recorded in the suite's undo history first, then sent to the system Trash when send2trash is available; otherwise it is unlinked. If the undo snapshot cannot be recorded, the playlist is left in place and the item fails as AUDIO COPIED BUT ASX REMOVAL FAILED.
- **Log: **Extraction_Log.txt is written in the selected directory with failures, successful extractions, mode, date, and summary counts.

## Quick Start

1. Open ASX_Playlist_Extractor.pyw from the AudioSuite-Pro folder.
1. On Setup, select the directory containing the ASX playlists. Tick **Include subfolders** if the playlists are in album folders.
1. Choose Dry Run (Simulated) first to inspect playlist parsing and targets.
1. Click START EXTRACTION.
1. Watch the Processing tab list each playlist as it is checked, then open the extraction log from Results.
1. Use Execute Extraction (Permanent) only after confirming the dry-run results.

## GUI Tabs

### Setup

![The Setup tab, filled in for a Dry Run with the sample folder: source folder, run controls, presets, Include subfolders, auto-end and START EXTRACTION](images/setup.png)

Setup contains the target directory, action mode, shared run controls, presets, and the start button. The last-used directory can be restored from shared suite configuration. A Master Driver launch can provide the directory and inherited control values through the launcher handshake.

- **Dry Run (Simulated): **Parses and verifies playlists and writes the report, but does not copy audio or remove ASX files.
- **Execute Extraction (Permanent): **Copies successful audio targets into the selected directory and removes only playlists whose copies and cleanup succeed.
- **Include subfolders: **Also read .asx files below the selected folder. Off by default; the window and the Master Driver card share one saved value, so either surface opens on what the other last saved. A change saves at once, and a launcher flag overrides only that run.
- **Presets: **Save, load, and delete the current action mode and Include subfolders choice through the shared suite preset storage.
- **Auto Start: **Begins extraction automatically after a driven launch when enabled.
- **Auto End: **Closes the window about two seconds after the run completes when enabled.
- **Clear Logs / Parallel: **Mirror Master Driver orchestration state and are display-only for this extractor's processing path.

### Processing

![The Processing tab part-way through a run: the progress bar, counters, per-playlist status lines and the Stop button](images/processing.png)

The Processing tab is the suite's shared run display: a progress bar over the playlists in the selected folder, a counters line (**Extracted** and **Failed**), and one line per playlist as it is parsed and verified. Each playlist is classified as a success or failure during parsing and verification. Permanent extraction may reclassify a parsed success as a failure if copying or ASX removal fails.

### Results

![The Results tab after a finished run: the counters, report path and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

Results shows the completion heading, the run's total, extracted and failed counts, and how long it took, with View Log, Open Folder, Undo This Run and Report Folder..., and the report path shown beneath the buttons. View Log opens Extraction_Log.txt, the report the run wrote in the selected directory. Open Folder opens that directory, because extracted audio is copied there.

## ASX Parsing Rules

The parser reads playlist text as XML using ElementTree. An XML declaration is removed before parsing when present, which accommodates declarations whose stated encoding does not match the actual text. The first <ref> with an href is used, and element and attribute names are matched case-insensitively, so the conventional uppercase `<REF HREF="...">` form works. Playlists that declare a DTD or entity (DOCTYPE/ENTITY) are rejected outright to block XML entity-expansion attacks.

- **Relative href: **Resolved relative to the directory containing the ASX file.
- **Absolute href: **Resolved as an absolute filesystem path.
- **Alternate-extension fallback: **If the referenced audio file is missing, the parser tries the first existing same-stem sibling file in any of the sixteen suite supported audio extensions (.mp3, .flac, .ogg, .m4a, .mp4, .opus, .wav, .aiff, .aif, .wv, .ape, .mpc, .spx, .dsf, .wma, and .aac), preferring the shared SUPPORTED_EXTENSIONS order.
- **Malformed XML: **Reported as INVALID XML IN ASX.
- **DTD/entity payload: **Reported as DTD-BEARING ASX REJECTED before any parsing occurs.
- **No reference: **Reported as NO REF LINK IN ASX.
- **Missing target: **Reported as FILE NOT FOUND or DIRECTORY NOT FOUND depending on the resolved path.
- **Not an audio file: **A reference that resolves to a directory or to a file outside the supported audio extensions is reported as NOT AN AUDIO FILE.
- **Suite stub: **A playlist with `AudioSuite:stub-version` is restored; an unknown version or malformed stub is reported as `STUB ERROR: ...` and is never treated as a plain playlist.

## Dry Run and Permanent Extraction

- **Dry Run: **Runs scan, parse, and verification, records what was found, writes the report, and leaves both source audio and ASX playlists unchanged.
- **Permanent mode: **Copies each verified audio file with metadata preserved, then removes the corresponding ASX only after the copy succeeds. Before the playlist is trashed or unlinked, its bytes are recorded in the undo history; the whole run shares one undo batch, so Undo Tag Edits removes the copies and restores the playlists together.
- **Copy failure: **The ASX is retained and the item is recorded as COPY FAILED.
- **Removal failure: **The audio copy remains, but the item is recorded as AUDIO COPIED BUT ASX REMOVAL FAILED; the reason follows the label. When the cause is a missing undo batch or a snapshot that could not be recorded, the playlist is left in place.
- **Stub restore: **The keeper is copied to a temporary file in the destination folder, the stub's tags are written there, the decoded audio is checked against the keeper, and only then is the file renamed into place. A tag-write failure leaves no final file and keeps the stub. The recreated name is the stub's stem plus the keeper's extension (a FLAC payload never gets an `.mp3` name). Tags that were absent on the duplicate are cleared rather than inherited from the keeper; ReplayGain, custom frames, chapters and PNG cover art are not restored.
- **Undo support: **Successful copies and each removed playlist are recorded in the suite file-reorganization undo context. Undo removes the copies a run made and restores each playlist's original bytes, so a permanent run can be reversed while the batch is in its history. When no undo batch is active or a playlist snapshot cannot be recorded, the playlist is not removed and the copy is reported as failed. Keep independent backups when permanently changing a library.

## Extraction Log

Extraction_Log.txt contains the processed directory, timestamp, selected mode, a failures section, a successful extractions section, and a final count summary. Failure records include the ASX filename, reason, and attempted audio path. Successful records include the ASX filename and resolved audio path.

## Command Line

The registered command is asx-extract. Examples:

python -m audio_suite_shared.cli_app asx-extract <folder> --dry\
python -m audio_suite_shared.cli_app asx-extract <folder>\
python -m audio_suite_shared.cli_app asx-extract <folder> --recursive\npython -m audio_suite_shared.cli_app asx-extract <folder> --json

The CLI accepts --recursive, --dry and --json. Omitting --recursive uses the scope the window or card last saved, else off; an explicit --recursive or --no-recursive overrides the saved scope for that run and saves nothing. Without --dry, extraction is permanent. The JSON option prints the structured result; normal text output reports total ASX files, extracted successes, recreated stubs, failures and errors. The directory must exist and be a directory.

## Master Driver Use

From the Master Driver, open UTIL and select ASX Playlist Extractor. The card shows the same Include subfolders switch as the window, and the one setting is saved once and shared with the standalone window, launcher and audiosuite asx-extract, so each surface opens on what the other last saved; a change saves at once, and a batch value overrides only that run and saves nothing. The driver passes the shared directory, action mode, the Include subfolders setting, Auto Start, Auto End, Clear Logs, and Parallel handshake values. The child window displays inherited controls and can start automatically when requested.

## Troubleshooting

- **No ASX files found: **Confirm that the selected directory contains .asx files. Subdirectories are not scanned unless **Include subfolders** is ticked.
- **Invalid XML: **Open the ASX file and check that it is well-formed XML with a usable <ref href="..."> element.
- **File not found: **Check the href path relative to the playlist. The parser also tries the first same-stem sibling in a supported audio extension when applicable.
- **Copy failed: **Check destination permissions, file locks, available space, and whether the source audio is readable.
- **ASX remains after extraction: **The audio copy or playlist removal failed; review the failure entry in Extraction_Log.txt.
- **The run did not change files: **Confirm that Dry Run (Simulated) was not selected.

## Safety Recommendations

Always run Dry Run first and inspect the log. Permanent mode changes the directory by copying audio and removing ASX playlists. A stub restore depends on the kept file: if it has been moved or deleted, the stub is reported FILE NOT FOUND and left in place. A playlist whose undo snapshot cannot be recorded is not removed: the copy is reported AUDIO COPIED BUT ASX REMOVAL FAILED and the playlist stays in place. Although send2trash normally provides a recovery path for removed playlists, do not rely on Trash or undo records as a substitute for a backup.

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
- **Undo This Run: **The Results tab has this button. It reverses what this
  run changed (copies it made are removed and playlists it removed are restored),
  asks before it changes anything, and is greyed out when the run wrote nothing
  to undo.
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
