---
title: ReplayGain Analyzer - User Guide
subtitle: Based on the current ReplayGain Analyzer implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

ReplayGain Analyzer measures integrated loudness and true peak for supported audio files, calculates track and folder-level ReplayGain values, and can write the results to metadata. Files are grouped by their containing folder: each folder receives its own album gain and album peak based on the files measured there.

The tool can optionally apply the measured track gain losslessly to MP3 files after writing the tags. This changes MP3 frame gain without re-encoding the audio.

For Opus files, the default **Tag format** (Auto) writes the RFC 7845 R128 gain tags `R128_TRACK_GAIN` and `R128_ALBUM_GAIN` instead of the older ReplayGain gain tags, and keeps the peak tags. Choose **ReplayGain** in the window or `--tag-mode replaygain` on the command line to keep the older Opus comments for compatibility. Choose **R128** to require R128 tags: non-Opus files are refused with a named message.

## Supported Files

The analyser uses the shared Audio Suite supported formats, including MP3, FLAC, OGG, M4A, MP4, Opus, WAV, and AIFF variants. The selected directory is scanned and folders are processed independently; tick **Include subfolders** to walk its sub-folders as well. It is off by default, so a run measures only the folder you chose unless sub-folders are asked for, and each folder still receives its own album gain.

## System Requirements

This tool requires ffmpeg and ffprobe to be installed and on PATH. ffmpeg decodes and encodes the audio formats the suite reads and writes; ffprobe reads stream metadata (duration, codec, bitrate) for analysis tools. The suite shows a startup warning naming any missing binary and how to install it.

- Windows: winget install Gyan.FFmpeg
- macOS:   brew install ffmpeg
- Linux:   sudo apt install ffmpeg

## Quick Start

1. Open ReplayGain_Analyzer.pyw.
1. Set **Source Music Directory** to the music folder.
1. Choose a **Target LUFS Level** with the slider (the window opens on -16.0 LUFS). Tick **Include subfolders** when the albums live in sub-folders of the selected folder; off by default, only that folder is measured.
1. Leave **Tag format** on **Auto** unless you need the older Opus ReplayGain comments (**ReplayGain**) or Opus-only R128 enforcement (**R128**).
1. Leave **Mode** on Dry Run for the first pass.
1. Tick **Apply track gain losslessly to MP3 files** only when you explicitly want MP3 audio gain adjusted.
1. Click **BEGIN REPLAYGAIN ANALYSIS** and review the folder/file results.
1. Run again with **Mode** set to Live Update when the calculated values are acceptable.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

The tab is headed **ReplayGain Analyzer & Tagger** and reads top to bottom in the order a run needs it: the Run Controls strip, the Include subfolders switch, the Presets row, the Target LUFS Level slider, the Tag format choice, the optional MP3 gain switch, then BEGIN REPLAYGAIN ANALYSIS. The application validates the directory and target before starting. The scan scope, Target LUFS Level, Tag format and lossless MP3 gain switch are saved once and shared with the Master Driver card, so either surface opens on the value the other last saved.

- **Source Music Directory: **The folder to scan, in the Run Controls strip; **Browse** opens the folder dialog.
- **Mode: **Dry Run measures and previews values without tag writes; Live Update writes ReplayGain tags.
- **Auto Start / Auto End: **Honoured when the Master Driver passes them. **Auto Start** is greyed out in a standalone launch because only the driver can request an automatic start; **Auto End** stays editable there, but only a driver launch acts on it.
- **Clear Logs / Parallel: **Marked **"(driver only)"** and greyed out; they mirror the driver's orchestration state and do nothing in a standalone run.
- **Presets: **The combobox lists saved presets, **Save** stores the current settings under a name, and **Delete** removes the selected one. A preset stores the target LUFS and the run mode.
- **Target LUFS Level: **A slider with five stops: -12, -14, -16, -18 and -23 LUFS; the window opens on -16.0. The values mean -23.0 LUFS = broadcast standard and -14.0 LUFS = streaming loudness. Track gain is target LUFS minus measured LUFS. Album gain uses the integrated loudness of the folder's tracks measured as one continuous signal, which is the standard ReplayGain album definition.
- **Tag format: **Auto (the default) writes R128 gain tags for Opus files and the four ReplayGain tags for every other format. ReplayGain writes the four ReplayGain tags for every format, including Opus, for compatibility with older files. R128 writes R128 gain tags for Opus and refuses non-Opus files with a named message.
- **Apply track gain losslessly to MP3 files: **Off by default. After tagging, bakes track gain into MP3 files losslessly; it applies only to MP3 files and is not a re-encode.
- **Include subfolders: **Off by default. When ticked, the run also scans sub-folders and gives each one its own album gain; when unticked, only the selected folder is measured.
- **BEGIN REPLAYGAIN ANALYSIS: **Starts the run with the target and options currently shown.

## Two-Phase Processing

![The Processing tab part-way through a run](images/processing.png)

1. Discover supported audio files (sub-folders only when **Include subfolders** is ticked) and group them by containing folder.
1. Phase 1 measures each file's integrated LUFS and true peak in parallel, with retry handling.
1. For each folder, measure its tracks as one continuous signal in a second FFmpeg pass, then calculate album gain as target LUFS minus that combined loudness. This is what a player's album mode expects: passages that fall below the album's relative gate are left out, which a per-file weighted average cannot reproduce. The second pass costs one extra decode of the folder's total length, and the folder's log header names the route that produced the value.
1. Calculate album peak as the maximum true peak among files in that folder.
1. In Dry Run, report the track and album values without writing.
1. In Live Update, write the track gain, album gain, track peak, and album peak tags using the selected Tag format. For Opus in Auto or R128 mode, the gains are written as R128 Q7.8 integer comments and the peaks stay as ReplayGain comments.
1. Optionally apply lossless MP3 gain after successful tagging.

## ReplayGain Values and Tags

- **Track Gain: **The per-file gain required to reach the target, formatted such as +2.34 dB.
- **Album Gain: **The folder-level gain derived from the loudness of that folder's tracks measured as one continuous signal, which is what a player applies to the album as a whole.
- **Track Peak: **The measured true-peak value for the file, converted from dBFS to the linear amplitude (0.0–1.0) ReplayGain peak tags use.
- **Album Peak: **The highest true peak measured among files in the folder (the loudest linear amplitude, not the largest dBFS), in the same linear form.

For formats other than Opus, the shared tag writer stores REPLAYGAIN_TRACK_GAIN, REPLAYGAIN_ALBUM_GAIN, REPLAYGAIN_TRACK_PEAK, and REPLAYGAIN_ALBUM_PEAK using format-appropriate metadata representations.

For Opus, the default Auto mode stores the two gains as ASCII Q7.8 integers named R128_TRACK_GAIN and R128_ALBUM_GAIN, rounded with `round((gain_dB - 5.0) * 256)` and clamped to the signed 16-bit range, because R128 is relative to -23 LUFS while ReplayGain is relative to -18 LUFS. The old REPLAYGAIN_TRACK_GAIN and REPLAYGAIN_ALBUM_GAIN comments are removed. R128 has no peak tags, so REPLAYGAIN_TRACK_PEAK and REPLAYGAIN_ALBUM_PEAK stay in place, and the OpusHead output gain is left untouched. No R128 loudness-range or true-peak tags are invented. The compatibility mode ReplayGain writes the four REPLAYGAIN comments and removes stale R128 gain comments so one scheme is authoritative.

When ReplayGain Analyzer reads an Opus file back, or Library Statistics checks ReplayGain completeness for it, the R128 integer is converted to the -18 LUFS ReplayGain equivalent (`value / 256 + 5.0` dB). Files that carry only the older REPLAYGAIN gain comments still read through the fallback. Live writes participate in the suite's tag-edit undo batch.

## Dry Run and Live Update

- **Dry Run: **Measures values and displays folder/file results but never writes tags or applies MP3 gain.
- **Live Update: **Writes the four ReplayGain fields for non-Opus files, or the R128 gain comments and ReplayGain peak comments for Opus in Auto/R128 mode, then optionally applies MP3 lossless gain. In R128 mode a non-Opus file gets an error row and a named “R128 tag mode applies to Opus files only” message.
- **Measurement failure: **A file with unavailable LUFS metrics is reported as an error and excluded from the folder calculation.
- **Tag write failure: **The file stays in the report with an error status and the reason is written to the log; a refused or failed tag write counts as an error in the summary.
- **Lossless gain failure: **Tagging may succeed while the optional post-tag gain reports an error status; review the per-file result and log.

## Processing and Results

![The Results tab after a finished Dry Run: the Analysis Complete! heading, elapsed time, summary counters, report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

Processing shows the overall status line, the progress bar, the **Processed:** and **Errors:** counter, and the **Active Workers** panel with one **W1…Wn** slot per worker (one per logical CPU, at most eight). Each finished folder adds one line per file to the shared file list, giving the file name, its LUFS, its track gain, the folder's album gain and its status. Results shows **Analysis Complete!** in a Dry Run or **ReplayGain Tagging Complete!** in Live Update, the elapsed time, the summary counters, the report path, and the **View Log**, **Open Folder**, **Undo This Run** and **Report Folder...** buttons.

## Logs

- **Dry Run log: **replaygain_dry_run_log.txt in the selected directory.
- **Live log: **replaygain_sync_log.txt in the selected directory.
- **Contents: **Mode, target LUFS, Tag format, folder album statistics, track LUFS/gain/peak values, statuses, errors, and summary.

## Command Line

The registered command is replaygain. Examples:

python -m audio_suite_shared.cli_app replaygain <folder> --dry\
python -m audio_suite_shared.cli_app replaygain <folder> --target-lufs -16 --live\
python -m audio_suite_shared.cli_app replaygain <folder> --apply-gain --live\
python -m audio_suite_shared.cli_app replaygain <folder> --tag-mode r128 --live\
python -m audio_suite_shared.cli_app replaygain <folder> --recursive --dry\
python -m audio_suite_shared.cli_app replaygain <folder> --target-lufs -14 --json

The CLI accepts --recursive/--no-recursive (walk sub-folders; off by default), --target-lufs, --apply-gain/--no-apply-gain, --tag-mode auto|replaygain|r128 (default auto; Auto writes R128 for Opus and ReplayGain elsewhere, ReplayGain keeps the older Opus comments, and R128 refuses non-Opus files with a named message), the shared dry-run/live option, and --json. Target LUFS is validated by the shared suite rules. In text mode each folder prints its album gain and peak, followed by one line per file, in filename order, giving the file's name, its loudness, and the track gain, track peak and status that were written; a file that could not be measured or whose tag write was refused prints an error line with its name and the reason. JSON contains the structured result.

## Master Driver Use

From the Master Driver, open ENRICH and select ReplayGain Analyzer. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Target LUFS Level:**, **Tag format:** and **Apply track gain losslessly to MP3 files**. Every setting is saved once and shared with the window, so either surface opens on what the other last saved. The driver passes the directory, target LUFS, Tag format, run mode, the card's **Include subfolders** switch, the lossless MP3 gain switch, start/end behaviour, and inherited orchestration controls.

## Troubleshooting

- **No audio files found: **Select a directory containing supported audio files or check that the files are accessible.
- **A folder's album gain looks unexpected: **Album gain is calculated per folder from the loudness of the folder's tracks measured as one continuous signal, using only the files that measured successfully. If that combined measurement cannot be read, the app falls back to weighting each file's energy by its duration, and the folder's log header says which route was used. A file whose duration cannot be read is reported as an error rather than counted as zero, so check the folder's error count before judging the album value.
- **Tags did not change: **Confirm Live Update was selected. Dry Run never writes ReplayGain metadata.
- **MP3 loudness changed unexpectedly: **Apply track gain losslessly to MP3 files is the switch that changes MP3 frame gain after tagging; untick it to write tags only.
- **A file errors: **Review the per-file status and replaygain log for FFmpeg measurement, tag-writing, or gain-application details.
- **Target rejected: **Use one of the suite's permitted target LUFS values.
- **R128 mode refuses a file: **R128 gain tags exist only for Opus. Choose Auto or ReplayGain for FLAC, MP3, M4A and the other formats, or limit an R128 run to Opus files.
- **An Opus file reports an unexpected gain in another player: **Check the player's ReplayGain/R128 setting and whether the file was tagged by an earlier version with REPLAYGAIN gain comments. Auto writes R128 and removes the old gain comments; older files with only ReplayGain comments still read through the fallback.

## Safety and Recovery

Run Dry Run first and inspect track and album values. Live Update changes metadata in place; optional MP3 gain also changes the encoded track's playback gain. Keep backups and use the suite's Undo Tag Edits workflow for available metadata snapshots.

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
