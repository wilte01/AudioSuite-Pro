---
title: Album Art Sync - User Guide
subtitle: Based on the current Album Art Sync implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Album Art Sync finds album artwork online from the album and artist metadata already present in a music directory, lets you review or automatically select a candidate, and embeds the selected image into every supported audio file in that directory. In Live Update mode it also writes a folder.jpg copy.

The tool works one album at a time: it reads artist, album, and Album Artist metadata from the first supported file and uses that lookup identity for that folder. Make sure the first file has accurate tags before starting a search. By default the selected folder is the album and sub-folders are not read. Turning on **Include subfolders** treats every folder beneath the selected one as its own album: each folder's first file supplies its own identity, each album is looked up once, and the selected cover is written to that folder's files only, so one album's cover never reaches another's.

## Source Lookup Order

Sources are queried in this order, stopping when a usable image is selected:

1. Cover Art Archive: queried first. When the first file carries a MusicBrainz release ID (written by the Audio Fingerprinter's identifier write), the exact release is looked up; otherwise the release-group IDs are used.
1. MusicBrainz: identifies the release and supplies the IDs needed by Cover Art Archive and Fanart.tv.
1. Fanart.tv: queried when MusicBrainz returns release or recording-group IDs.
1. Deezer: used as the next artwork source.
1. iTunes Store: used as the final fallback source.

The search logs the sources queried and records the source ultimately selected. Network requests use the suite request timeout, which is 10 seconds by default.

## Candidate Filtering and Ranking

- **Minimum dimensions: **Candidates smaller than the configured minimum on either axis are rejected. The default is 500 pixels.
- **Album matching: **Deezer and iTunes candidates must pass fuzzy album-name matching. The default threshold is 0.85.
- **Trusted source: **Cover Art Archive and Fanart.tv candidates skip album-name filtering because the MusicBrainz identity has already been used.
- **Quality order: **Candidates that pass guardrails are ranked by album match score first, then image area. The picker displays the ranked list.
- **Audit trail: **The log records candidate dimensions, match results, rejections, and the selected source.

## Quick Start: GUI

1. Open Album_Art_Synch.pyw from the AudioSuite-Pro folder.
1. On Setup, select the directory containing the album's supported audio files (MP3, FLAC, OGG, Opus, M4A, MP4, WAV, AIFF/AIF, WavPack, Monkey's Audio, Musepack, Speex or DSF).
1. Choose Dry Run for a preview or Live Update to write tags.
1. Move the **Embedded Res:** slider to 600, 800, 1000, or 1200 pixels; it snaps to those four sizes.
1. Set **Min Image Dimension (px):** and **Album Match Threshold:** with their sliders; each snaps to its stops, and a command-line flag may pass a wider valid value for that run without changing the saved stop.
1. Decide whether to enable **Purge Hidden System Art**.
1. Tick Include subfolders if the selected folder is a library tree: each sub-folder is then treated as its own album, with its own lookup and cover.
1. Click BEGIN ALBUM ART SYNCH.
1. In interactive mode, review candidates with the previous and next buttons, then ACCEPT or REJECT.
1. Review the Results tab and art_sync_log.txt after completion.

## GUI Tabs

### Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory control, run mode, **Include subfolders**, the preset row, the three search settings, the purge option, and the start button, all as flat rows with no group boxes. Every setting on the tab is saved once and shared with the Master Driver card, so either surface opens on the value the other last saved. A folder-only launch keeps the saved settings, and an explicit command-line flag overrides only its own setting for that run without changing the saved value; minimum dimension and match threshold flags keep values between or beyond the slider stops for that run. The application validates that the directory exists and contains supported audio files before searching. The last directory can be restored through shared suite configuration.

- **Include subfolders: **Off by default, which reads only the selected folder as one album. When ticked, every folder beneath the selected folder is treated as its own album, with its own lookup and cover.
- **Embedded Res: **A slider that snaps to 600, 800, 1000, or 1200 pixels, with the current size above its track and the span at its right. The default is 800.
- **Min Image Dimension (px): **A slider that snaps to 200, 300, 400, 500, 600, 800, or 1000 pixels. A candidate smaller than this on either axis is rejected. The default is 500.
- **Album Match Threshold: **A slider that snaps to 0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95 and 1.00. A Deezer or iTunes candidate below it is rejected. The default is 0.85.
- **Purge Hidden System Art: **When enabled, removes albumartsmall.jpg, folder.jpg, cover.jpg, and files beginning with albumart_ before writing artwork.
- **Presets: **Save execution mode, embedded resolution, and purge choice under a name, load a saved preset, or delete a preset.
- **Auto Start / Auto End: **Auto Start begins a driven launch automatically. Auto End closes the window after successful completion, cancellation, or an error after a short delay.
- **Clear Logs / Parallel: **These values mirror Master Driver orchestration state and are display-only for this tool's own processing logic.

### Processing

![The Processing tab part-way through a run](images/processing.png)

Processing shows the current search or embedding status, a progress bar, a live log, and Cancel. Cancellation is checked during lookup and while embedding files. A cancellation request stops further work and marks the operation as cancelled in the Results view.

### Results

![The Results tab after a finished run](images/results.png)

Results reports completion, cancellation, no artwork found, or partial success. The Results tab names this run's report file and carries **View Log**, **Open Folder**, **Undo This Run** and **Report Folder...**. View Log opens art_sync_log.txt in the source directory. Open Folder opens the source directory because synchronisation modifies files in place.

## Logs and Recovery

The GUI writes art_sync_log.txt in the source directory after a non-cancelled run. Logs include the lookup identity, queried sources, candidate audit, selected source, purge activity, embedding progress, warnings, and final status. With **Include subfolders** on, the log and the report's summary name the scope (`Sub-folders: yes`) and how many folders were read (`Folders: N`); a folder whose tags cannot be read, or whose lookup or write fails, is logged as `[SKIP FOLDER]` and the rest of the run continues. Use the suite's Undo Tag Edits workflow for available tag snapshots, and maintain an independent backup for reliable recovery.

## Interactive Artwork Picker

When the GUI receives candidates, it opens a modal picker on the main UI thread. The picker shows a preview, source, candidate title, dimensions, and position in the ranked list. Use < and > to browse. ACCEPT returns the displayed image to the synchroniser; REJECT or closing the picker returns no image and prevents an artwork update.

## Dry Run and Live Update

- **Dry Run: **Performs metadata lookup, filtering, ranking, and image selection, then logs what would be embedded without changing audio files or writing folder.jpg.
- **Live Update: **Embeds the selected artwork into every supported file and writes folder.jpg at the configured folder-image size of 1000 pixels.
- **In-place operation: **The selected directory's files are updated in place. Keep a backup of important files before a live run.
- **Undo support: **The operation participates in the suite batch undo mechanism for recorded tag edits. This does not replace independent backups.

## Artwork Output

The applier downloads the selected image, creates a folder.jpg copy at up to 1000 x 1000 pixels, and prepares embedded JPEG bytes at the selected embedded size. It then calls the shared artwork tag helper for each supported file. A file-level embedding warning is logged while processing continues with other files; a fatal preparation error produces a failed result.

The directory is scanned for every extension in the shared Audio Suite format list: MP3, FLAC, OGG, Opus, M4A, MP4, WAV, AIFF/AIF, WavPack, Monkey's Audio, Musepack, Speex, DSF, WMA and AAC. The source lookup identity is taken from the first supported file, while the selected image is applied across the files in the directory: the containers the shared tag layer can write receive the artwork (WMA stores it in its `WM/Picture` ASF attribute), and an AAC file is logged as a file-level warning because the tag layer has no handler for it.

## Configuration

Fanart.tv credentials are loaded from one file, `album_art_sync/config/album_art_config.json`, and are encrypted through the suite KeyManager with the key stored beside it as `album_art_config.key`. The window and every command-line or batch run read that same file, so a key entered once in the window is used everywhere.

If the file is missing, the loader looks for a copy left by an earlier version in `album_art_sync/album_art_config.json` or `album_art_sync/core/album_art_config.json`. When it finds one it copies the file and its `.key` into the config folder and leaves the originals untouched, so you can still recover them by hand. If the file is missing entirely, a template with empty keys is created. Do not place credentials in the guide, source code, or command line.

- **Request timeout: **10 seconds by default.
- **Minimum candidate dimension: **500 pixels by default; the Master Driver's handshake accepts 200 through 2000 (the plain command line takes any integer).
- **Album match threshold: **0.85 by default; the Master Driver's handshake accepts greater than 0.0 through 1.0 (the plain command line takes any number).
- **Folder image size: **1000 pixels.

## Command Line

The registered command is album-art. It automatically selects the top-ranked candidate and is useful for unattended runs. Examples:

python -m audio_suite_shared.cli_app album-art <folder> --dry\
python -m audio_suite_shared.cli_app album-art <folder> --embed-size 1000\
python -m audio_suite_shared.cli_app album-art <folder> --no-purge --min-dimension 700\
python -m audio_suite_shared.cli_app album-art <folder> --match-threshold 0.90 --json

CLI options include --embed-size, --purge/--no-purge, --min-dimension, --match-threshold, the shared --dry/--live mode switch, --recursive/--no-recursive for the sub-folder scope, and --json. The CLI does not show the interactive picker; it downloads the highest-ranked candidate automatically.

## Master Driver Use

From the Master Driver, open ENRICH and select Album Art Sync. The card shows the window's five controls in the same order and with the same labels: **Include subfolders**, **Embedded Res:**, **Min Image Dimension (px):**, **Album Match Threshold:** and **Purge Hidden System Art**. Every setting is saved once and shared between the window and the card, so either surface opens on what the other last saved. The driver passes the shared directory, mode, start and end behaviour and the five settings through the launch handshake; a value passed explicitly overrides only that setting for the launch, and a folder-only launch keeps the saved settings. A driven launch can auto-start, and the child window shows inherited orchestration values.

## Troubleshooting

- **No supported audio files found: **Check the selected directory and confirm it contains supported audio files.
- **No artwork found: **The APIs returned no usable candidates, every candidate failed the dimension or album-match guardrails, or the picker was rejected.
- **Wrong album candidates: **Use accurate Album and Album Artist tags, increase the match threshold, or reject the candidate in the picker.
- **Fanart.tv is unavailable: **The resolver falls through to Deezer and then iTunes. Check encrypted Fanart configuration and network access if the fallback sources are insufficient.
- **Partial success: **Review art_sync_log.txt for per-file embedding warnings and check whether files are writable.
- **Purge removed an image: **Disable Purge Hidden System Art when existing folder.jpg, cover.jpg, albumartsmall.jpg, or albumart_ files must be retained.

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
