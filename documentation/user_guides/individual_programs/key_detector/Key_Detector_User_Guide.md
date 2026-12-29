---
title: Key Detector - User Guide
subtitle: Based on the current Key Detector implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Key Detector estimates the musical key of audio files from their signal using librosa chroma analysis and Krumhansl-Schmuckler key profiles. It can report the detected key, its confidence and its Camelot code without changing files, or write the key to the standard musical key metadata field with `CAMELOT` and `KEY_CONFIDENCE` custom fields beside it.

The tool scans supported audio files in a selected directory, analyses a configurable leading duration, and processes files with configurable worker parallelism.

## Supported Audio

The detector uses the shared Audio Suite supported-extension list, including MP3, FLAC, OGG, M4A, Opus, WAV, and AIFF variants. The selected directory must contain supported audio files.

## Quick Start

1. Open Key_Detector.pyw.
1. Select the music directory.
1. Choose an analysis duration and optional parallel processing settings.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN KEY DETECTION.
1. Review detected keys, skipped files, errors, and the log.
1. Run again in Live Update when you want the key tags written.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory picker, run mode, analysis duration, subfolder scope, parallel worker controls, presets, and the start button. The last-used directory and all four settings are restored through shared suite configuration. The subfolder scope, analysis duration, parallel switch and worker count are saved once and shared with the Master Driver card, so either surface opens on the value the other last saved.

- **Analysis Duration (s): **A slider from 10 to 600 seconds in steps of 10. It defaults to 90 seconds in the GUI, the Master Driver and the command line. Shorter analysis is faster but may provide less musical context. The command line refuses a value outside the range or off the 10-second step; it never clamps the value.
- **Include subfolders: **Off by default, which scans only the selected folder. When ticked, every supported file in every subfolder is analysed in one pass and each result is labelled with its path relative to the selected folder. The choice is remembered for the next run on this machine and saved with a preset.
- **Parallel Processing: **When enabled, CPU-bound librosa chroma work uses ProcessPoolExecutor to bypass the Python GIL. When disabled, the thread-based path is used. The switch is remembered on this machine and shared with the Master Driver card.
- **Workers: **A slider from 1 to 8 workers; the default is one worker per logical CPU, capped at 8. The chosen count is remembered on this machine and shared with the Master Driver card.
- **Presets: **Save and restore directory, mode, duration, subfolder scope, parallel mode, and worker-count settings.
- **Dry Run / Live Update: **Dry Run detects without writing. Live Update writes the detected key metadata, plus the `CAMELOT` code and the two-decimal `KEY_CONFIDENCE` custom field when a key passes the existing gate. An `Unknown` result writes nothing.

## Detection Algorithm

1. Load up to the configured duration of audio with librosa.
1. Convert the signal to mono analysis data and promote it to float64 for internal processing. Audio is resampled to 22.05 kHz for analysis, so the same music gives the same key whatever sample rate its file is stored at.
1. Build a constant-Q chromagram and average it over time into a 12-element pitch-class profile.
1. Correlate the profile against all rotations of the 12-note major and minor Krumhansl-Schmuckler templates.
1. Select the strongest major or minor correlation and convert it to conventional display notation.

Major keys are displayed without a suffix, while minor keys end in m. Common flat spellings are used for Eb, Ab, Bb, and their supported minor equivalents; C# and F# remain sharp-spelled in the display conventions.

Each per-file line reports the key's confidence and its Camelot code (for example `C (Camelot 8B, conf 0.87)`). The Camelot mapping is shared with Library Statistics, so the wheel position written to `CAMELOT` is the same code the CSV, HTML and Rekordbox exports show.

## Silent and Existing-Key Behaviour

- **Silent audio: **Zero-energy audio cannot produce a meaningful chromagram correlation and is reported as an error.
- **Dry Run with existing key: **A file that already has a key tag is skipped rather than re-analysed in Dry Run.
- **Live Update with existing key: **The file is analysed and the tag is rewritten; the status includes the previous key when it differs.
- **Detection failure: **The file is reported as an error or recoverable skip while other files continue.
- **Material with no defensible key: **When the winning correlation does not lead the runner-up by a decisive margin -- broadband noise, percussive material, atonal music -- the file is reported as DETECTED (not tagged) and no key is written, even in Live Update. A file that already has a key tag keeps it. This is deliberate: Key Detector never writes the literal value "Unknown" into your library, because that reads as a musical fact it cannot support and would block a better result on a later run.
- **Dense mixes: **When a file's first analysis finds no defensible key, it is analysed once more with the percussion removed, because a busy mix can bury the harmony under the drums. That second view votes only on the harmonic content and has to clear a stricter evidence bar than the first, so a file cannot gain a key it does not support -- it can only gain one where the harmony really is there. A file the first analysis names keeps that key; the second view never overrides it.
- **Tracks with a keyless opening: **A file both analyses still refuse is measured once more from the middle of the track, at the same analysis duration and against the same evidence bar, because the opening 90 seconds are often an intro. A file the first window names is never re-sampled, and a file shorter than twice the analysis duration keeps its single measurement, so this can add a key but never change or remove one.
- **Accuracy: **A named key is the best fit the correlation supports, not a certainty. Measured on the suite's labelled corpus of CC0 Bach preludes (eleven excerpts, `tests/data/key_corpus`), seven of the eleven are named correctly at the default settings, and eight of eleven on the full performances at the 90-second window. The misses are all a functional neighbour of the tonic - the dominant, the mediant or the relative minor - because those share most of the tonic's pitch classes. A close runner-up therefore means a hint rather than a fact: check the file before trusting the key on ambiguous material.

## Dry Run and Live Update

- **Dry Run: **Reports detected keys and skips files that already contain a key tag. No metadata is written.
- **Live Update: **Writes the detected key to the standard key metadata field, including format-appropriate representations through the shared tag helper. A known key also writes `CAMELOT` (for example `8A`) and `KEY_CONFIDENCE` (the confidence to two decimals, for example `0.87`) as custom fields. Files whose key could not be determined are reported instead of written, and no custom field is written for them.
- **Undo: **Live tag changes participate in the suite's batch undo context.

## Processing and Results

![The Processing tab part-way through a Dry Run: the worker slots, the progress bar, the counters, one status line per finished file and the Stop button](images/processing.png)

![The Results tab after a finished Dry Run: the Analysis Complete! heading, elapsed time, summary counters, report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)



Processing shows a worker-slot status per logical CPU (at most eight), a progress bar, processed/skipped/error counts, and per-file messages. Results reports total files, analysed files, skipped files, errors, and elapsed time. The completion label distinguishes Analysis Complete from Key Tagging Complete.

## Logs

- **Dry Run log: **key_dry_run_log.txt in the selected directory.
- **Live log: **key_sync_log.txt in the selected directory.
- **Contents: **Mode, analysis duration, subfolder scope, parallel settings, per-file detected/existing keys with confidence and Camelot, skips, errors, counts, and elapsed time.

## Command Line

The registered command is key. Examples:

python -m audio_suite_shared.cli_app key <folder> --dry\
python -m audio_suite_shared.cli_app key <folder> --duration 120\
python -m audio_suite_shared.cli_app key <folder> --parallel --workers 4\
python -m audio_suite_shared.cli_app key <folder> --recursive\
python -m audio_suite_shared.cli_app key <folder> --live --json

The CLI analyses 90 seconds by default, the same window as the GUI and the Master Driver. It accepts --duration, --parallel/--no-parallel, --workers, --recursive/--no-recursive, the shared dry-run/live option, and --json. --recursive scans sub-folders and --no-recursive keeps to one level; the report header states which scope ran. The duration must be 10 through 600 seconds in steps of 10, and --workers must be 1 through 8; an invalid value is refused with a message and is never clamped. With --json the payload carries `results`, one record per analysed file with `filename`, `key`, `camelot` and `key_confidence`.

## Master Driver Use

From the Master Driver, open ENRICH and select Key Detector. The driver passes the directory, run mode, duration, subfolder scope, worker settings, start/end behaviour, and orchestration flags through the launch handshake. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Analysis Duration (s):** (10-600 seconds in 10-second steps, starting at 90), **Parallel Processing** and **Workers:** (a 1-8 slider starting at the machine default). The card's scope switch says whether that batch scans subfolders. All four settings are saved once and shared with the window, so either surface opens on what the other last saved. A folder-only launch keeps the saved settings, and an explicit command-line flag overrides only its own setting for that run without changing the saved value. A driven launch can auto-start and displays inherited controls.

## Troubleshooting

- **No audio files found: **Select a directory containing supported audio files.
- **Keys are skipped: **In Dry Run, files that already have a key tag are intentionally skipped. Use Live Update to refresh them.
- **Results are uncertain: **Increase analysis duration to provide more musical context, especially for tracks with long intros or varied sections.
- **Silent file error: **Pure silence has no usable pitch-class profile and cannot yield a meaningful key.
- **Parallel processing fails: **Disable parallel mode or reduce worker count if process startup or system resources are constrained.
- **Tags did not change: **Confirm Live Update was selected; Dry Run never writes metadata.

## Safety and Recovery

Run Dry Run first and review the detected keys. Live Update modifies metadata in place, so keep backups of important files. Use the suite's Undo Tag Edits workflow for available tag snapshots.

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
