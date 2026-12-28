---
title: Metadata Scrubber - User Guide
subtitle: Based on the current Metadata Scrubber implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Metadata Scrubber removes metadata from supported audio files and restores only the fields you choose to keep. Artist, album, and title are always preserved as essential identity tags. The scrubber can also preserve selected custom fields, lyrics, Album Artist, and embedded artwork.

Dry Run reports what would be scrubbed without changing files. Live Update performs a tag wipe followed by restoration and records tag-edit snapshots for undo support.

## Supported Files

The scrubber works with fifteen containers: MP3, FLAC, OGG, Opus, M4A, MP4, WAV, AIFF, AIF, WavPack (.wv), Monkey's Audio (.ape), Musepack (.mpc), Speex (.spx), DSD (.dsf), and WMA (.wma). Those are the only files it lists, samples, or processes.

AAC is the format the suite can read that the scrubber still refuses: the suite's tag layer has no ADTS handler, so the file could not be read or rewritten. A folder holding only AAC files reports "No supported audio files found" rather than an error per file.

The five containers added in 2.1.7 keep their own tag model through the wipe-and-restore cycle: WavPack, Monkey's Audio and Musepack preserve raw APEv2 items (so multi-value text stays multi-value and cover art stays binary), Speex preserves Vorbis comments like OGG does, and DSF preserves ID3 frames like WAV does. WMA preserves raw ASF attributes through the shared ASF handler, including multi-value attributes and `WM/Picture` artwork. A scrub is metadata-only: the audio samples are not re-encoded.

The GUI discovers custom tags by sampling up to 100 supported audio files in the selected directory, or in the whole tree when **Include subfolders** is ticked. Processing then scans the supported files the same way.

- **Always preserved: **Artist, album, and title, using format-specific tag representations.
- **Optional lyrics: **MP3 USLT/SYLT, Vorbis lyrics/syncedlyrics (including OGG Speex), APEv2 lyrics/syncedlyrics, the M4A/MP4 lyrics atom where supported, and WMA `WM/Lyrics`/`WM/SyncedLyrics` attributes.
- **Optional Album Artist: **MP3 TPE2 and corresponding Album Artist fields in supported containers, including WMA `WM/AlbumArtist`.
- **Optional artwork: **MP3 APIC, Vorbis metadata block picture, MP4/M4A cover art, and WMA `WM/Picture`.
- **Custom tags: **Discovered custom fields are selectable and restored through the shared format-aware tag handler.

## Quick Start

1. Open Metadata_Scrubber.pyw.
1. Use Browse & Scan to select the directory.
1. Review the discovered custom tags and choose which to preserve.
1. Set Lyrics, Album Artist, and Embedded Art preservation as needed.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN SCRUBBING and review Processing and Results.
1. Run again in Live Update only after confirming the preservation choices.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory/run-controls panel, presets, preservation toggles, custom-tag checklist, and start button. Browse & Scan both selects the folder and discovers custom tags. Previously preserved custom-tag choices are marked saved and automatically ticked when they are found again.

- **Preserve Lyrics (USLT/SYLT): **Keeps lyrics frames or equivalent format-specific lyrics fields.
- **Preserve Album Artist (TPE2): **Keeps the Album Artist field; enabled by default.
- **Preserve Embedded Art (APIC): **Keeps embedded cover art; enabled by default.
- **Include subfolders: **Off by default, which scans only the selected folder. When ticked, every supported file in every subfolder is scrubbed in one pass and each result names its path relative to the selected folder. The four switches are each one saved value shared with the Master Driver card, so either surface opens on the value the other last saved; the scope is also saved with a preset.
- **Custom tag checklist: **Select discovered TXXX descriptions or equivalent custom fields to restore after scrubbing. The checklist belongs to this window only, because the batch handshake has no kept-tag option; the Master Driver card carries a note saying custom tags are chosen in the Metadata Scrubber window's tag checklist.
- **Presets: **Save and restore mode, the three preservation toggles and the subfolder scope. Dynamic custom-tag selections are saved separately as last-used preferences after Live Update under the shared `metadata_scrubber_kept_tags` key.

## Tag Discovery

The GUI scans up to 100 supported audio files for custom tag descriptions: TXXX descriptions for ID3-based formats (MP3, WAV, AIFF, AIF, DSF), Vorbis comment keys for FLAC/OGG/Opus/Speex, APEv2 item keys for WavPack/Monkey's Audio/Musepack, MP4 freeform tag names for M4A/MP4, and ASF attribute names for WMA. It excludes known system or technical descriptions containing terms such as ReplayGain, BPM, Tempo, Initial Key, MusicBrainz, AcousticID, Barcode, MediaType, or OriginalDate. This keeps the checklist focused on user-defined metadata rather than fields managed by other suite tools.

If no custom tags are found, the checklist displays No custom tags found, while the always-preserved identity tags and optional standard controls remain available.

## Scrubbing Workflow

1. Load the file with its format-specific mutagen handler.
1. Verify that tags exist; files without tags report NO TAGS.
1. Collect essential tags and the selected optional/custom fields.
1. Record a tag-edit undo snapshot and delete all tags in Live Update.
1. Save the wiped file.
1. Reload it, recreate tags if needed, restore the preserved fields, and save the result.

The operation keeps audio content unchanged; it changes metadata containers and fields. The processing uses one worker thread per logical CPU (at most eight) and reports each file independently.

## Dry Run and Live Update

- **Dry Run: **Reports Would scrub metadata for each discovered file and performs no tag deletion or restoration. It does not update saved tag preferences.
- **Live Update: **Wipes and restores metadata according to the selected preservation settings, then saves tag preferences for the selected custom fields.
- **No tags: **Files without tags are reported as errors rather than modified.
- **Unreadable file: **Files that cannot be opened are reported as UNREADABLE.
- **Corrupt tags: **A failed wipe is reported as CORRUPT TAGS; a failed restoration is reported as WRITE FAILED.

## Processing and Results

![The Processing tab part-way through a run](images/processing.png)

![The Results tab after a finished run](images/results.png)



Processing shows one worker slot per logical CPU (at most eight), processed/skipped/error counts, and per-file status messages. Results reports total files, successfully processed files, skipped files, errors, and elapsed time. The Results tab names this run's report file and carries **View Log**, **Open Folder**, **Undo This Run** and **Report Folder...**.

## Logs

- **Dry Run log: **metadata_dry_run_log.txt in the selected directory.
- **Live log: **metadata_scrubbing_log.txt in the selected directory.
- **Contents: **Mode, subfolder scope, preservation choices, per-file statuses, preserved-tag counts, errors, totals, and elapsed time.

## Command Line

The registered command is scrub. Examples:

python -m audio_suite_shared.cli_app scrub <folder> --dry\
python -m audio_suite_shared.cli_app scrub <folder> --live\
python -m audio_suite_shared.cli_app scrub <folder> --no-preserve-lyrics --json

Options include --keep-tags TAGS, --preserve-lyrics/--no-preserve-lyrics, --preserve-album-artist/--no-preserve-album-artist, --preserve-embedded-art/--no-preserve-embedded-art, --recursive/--no-recursive, the shared dry-run/live option, and --json. All three preservation options default to enabled, and the scan covers the selected folder only unless --recursive is passed; the report's header states which scope ran. Without --keep-tags, custom tags follow the checklist's saved preferences: the command preserves the custom fields the window kept on its last live run (the metadata_scrubber_kept_tags selection in audio_suite_config.json), so a headless run and a window run keep the same fields. --keep-tags takes a comma-separated list and overrides that saved selection for this run only; an empty value keeps no custom tags, and the saved checklist is not changed.

## Master Driver Use

From the Master Driver, open ENRICH and select Metadata Scrubber. The driver passes the directory, mode, start/end behaviour, preservation flags, the subfolder scope, and orchestration state through the launch handshake. A driven launch can auto-start and locks inherited run controls. The card shows the same four switches in the same order and uses the same saved values as this window. The card note says custom tags are chosen in the Metadata Scrubber window's tag checklist, and the batch uses the checklist's saved selection.

## Troubleshooting

- **No custom tags found: **The scanner samples up to 100 supported audio files and filters known system tags. Custom fields in files beyond the sample limit may not appear in the dynamic checklist.
- **Metadata disappeared: **Confirm the intended fields were checked and that the run was Live Update. Unchecked custom tags are intentionally removed. From the command line, custom tags are selected by --keep-tags when given, or by the saved checklist preferences otherwise; a tag in neither is removed by audiosuite scrub.
- **Artwork was removed: **Enable Preserve Embedded Art before a live run; APIC/cover-art preservation is independent of custom-tag selection.
- **Lyrics were removed: **Enable Preserve Lyrics (USLT/SYLT) before a live run.
- **A file errors: **Review the per-file status and metadata_scrubbing_log.txt for unreadable files, missing tags, corrupt tags, or restoration failures.
- **Preferences look stale: **Custom-tag preferences are updated after Live Update, not Dry Run. New tags are unticked until reviewed.

## Safety and Recovery

Run Dry Run first and verify the preservation checklist. Live Update rewrites metadata in place. Keep backups of important files and use the suite's Undo Tag Edits workflow for available tag-edit snapshots.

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
