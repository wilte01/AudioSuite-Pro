---
title: BPM Analyzer - User Guide
subtitle: Based on the current BPM Analyzer implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

BPM Analyzer estimates the tempo of audio files with librosa beat tracking and can write the detected BPM into the file's metadata. It scans a selected directory, analyses a configurable leading portion of each file, constrains the estimate to a chosen BPM range, and reports each result with its onset periodicity in the Processing tab and log.

Dry Run is analysis-only. Live Update writes the BPM tag and the `BPM_CONFIDENCE` custom field, and participates in the suite's tag-edit undo batch.

## Supported Audio

The analyser uses the shared Audio Suite supported-format list, including MP3, FLAC, OGG, M4A, Opus, WAV, and AIFF variants. The selected directory must contain at least one supported audio file.

## Quick Start

1. Open BPM_Analyzer.pyw.
1. Select the music directory.
1. Drag the BPM minimum and maximum sliders and choose an analysis duration.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN BPM ANALYSIS.
1. Review the detected values and errors in Processing and Results.
1. Run again in Live Update when the detections are acceptable and you want tags written.

## Setup

Setup contains the directory picker, mode, BPM range, analysis duration, subfolder scope, optional parallel processing, worker count, presets, and the start button. The GUI restores the last directory and all six settings through shared suite configuration, and the Master Driver card shares the same labels, controls, bounds and saved values. A folder-only launch keeps the saved settings, while an explicit command-line flag overrides only its own setting for that run without changing the saved value.

![The Setup tab: the one-line run summary, source directory, Dry Run mode, BPM range, analysis duration, worker settings and presets](images/setup.png)

- **BPM Range (Min - Max): **Two sliders on one row, with the minimum and maximum shown above their tracks and the span at the row's right. The minimum spans 40 to 300 BPM and the maximum 60 to 400, the same limits the run enforces. The ends cannot be dragged past each other. Defaults are 75 to 175.
- **Analysis Duration: **A slider from 10 to 300 seconds in 10-second steps, with the chosen length above its track and the span at its right. It defaults to 30 seconds in the GUI, the Master Driver and the command line, because 30 seconds is the window the beat-detection floor was calibrated on. A longer window analyses more of a track but lowers the periodicity score on music that changes feel, and can refuse a track that has a real beat.
- **Include subfolders: **Off by default, which scans only the selected folder. When ticked, every supported file in every subfolder is analysed in one pass and each result is labelled with its path relative to the selected folder. The choice is remembered for the next run on this machine and saved with a preset.
- **Parallel Processing: **When enabled, CPU-bound detection runs in separate processes. When disabled, the shared thread-based processing path is used.
- **Workers: **A slider from 1 to 8 in whole-worker steps, with the chosen count above the track and the range at its right. The default is one worker per logical CPU, capped at 8. The Master Driver card offers the same slider with the same bounds and default.
- **Presets: **Save and load BPM range, duration, subfolder scope, parallel mode, worker count, and run mode settings through shared configuration.

## Detection Behaviour

For each file, librosa loads mono audio for the configured maximum duration using its beat tracker. The signal is upcast to float64 for the tool's internal processing. Audio is resampled to 22.05 kHz for analysis, so the same music gives the same result whatever sample rate its file is stored at. The raw tempo estimate is then normalised to a scalar, octave-corrected by doubling or halving only when the folded level carries a pulse of its own, and rounded to an integer.

- **Outside-range tempo: **A measured tempo outside the configured range is tagged as measured, and its line says so, for example BPM 60 (outside 75-175). The range chooses between octave-equivalent readings of the same pulse; it never moves a value to a boundary or to an octave the audio does not support.
- **Opening window with no pulse: **If a track is at least twice the analysis duration long and its opening window shows no pulse, the middle of the track is measured at the same length and the better-evidenced window decides the tempo. A song whose first 30 seconds are an intro, a spoken passage or a free-time opening is therefore tagged from its body instead of being skipped. The 0.10 minimum does not change, so a file with no pulse anywhere is still skipped.
- **No detectable beat or silence: **A file with no discernible beat, or one that is effectively silent, is reported as [SKIP] and left untagged.
- **Existing BPM: **In Live Update, the log and on-screen status include the prior BPM when it differs from the new detected value.
- **Evidence on success: **Every successful detection reports its onset periodicity at the final tempo; the JSON result also names the winning window (`head` or `middle`). In Live Update the periodicity is also written to the `BPM_CONFIDENCE` custom field to two decimals. Files with no pulse are still skipped, and the skips, errors and outside-range records are unchanged.

## Dry Run and Live Update

- **Dry Run: **Detects BPM and reports [DRY RUN] without changing metadata.
- **Live Update: **Detects BPM and writes the result with the shared BPM tag writer plus `BPM_CONFIDENCE` (the onset periodicity to two decimals), reporting [TAGGED].
- **Undo: **Live tag changes are recorded in the suite's batch undo context.
- **Failure: **A detection error is reported for that file and counted as an error while other files continue.

## Processing and Results

Processing shows a worker-slot label per logical CPU (at most eight), a progress bar, processed/skipped/error counts, and per-file status lines.

![The Processing tab during a Dry Run: worker slots, the progress bar, the processed/skipped/error counts, one status line per finished file and the Stop button](images/processing.png)

Results reports total files, analysed or tagged files, skipped files, errors, and elapsed time. The completion label distinguishes Analysis Complete from BPM Tagging Complete.

BPM Analyzer does not treat an out-of-range detection as a skip: the value is tagged as measured and its line names the configured range. Skips are reserved for files with no discernible beat, and errors for files that could not be read.

![The Results tab after a finished Dry Run: the Analysis Complete! heading, totals, the Outside BPM range row, elapsed time, the report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

When any file lands outside the range, the Results summary and the run log add an Outside BPM range line, for example 1 of 12 tracks (band 75-175), and the Master Driver's batch note reports the same count after the step.

## Logs

- **Dry Run log: **bpm_dry_run_log.txt in the selected directory.
- **Live log: **bpm_sync_log.txt in the selected directory.
- **Contents: **Mode, BPM range, analysis duration, subfolder scope, parallel settings, per-file BPM results with onset periodicity, errors, counts, and elapsed time.

## Command Line

The registered command is bpm. Its BPM range defaults to 75-175 and its analysis duration to 30 seconds, the same as the GUI and the Master Driver. Examples:

With --json the payload carries `results`, one record per successful detection with the filename, BPM, onset periodicity and winning window (`head` or `middle`), and outside_range_files: one record per file whose tempo landed outside the range, each with the filename, the measured BPM and the band that was configured.

python -m audio_suite_shared.cli_app bpm <folder> --dry\
python -m audio_suite_shared.cli_app bpm <folder> --bpm-min 75 --bpm-max 175 --duration 90\
python -m audio_suite_shared.cli_app bpm <folder> --parallel --workers 4\
python -m audio_suite_shared.cli_app bpm <folder> --recursive\
python -m audio_suite_shared.cli_app bpm <folder> --json

The command accepts --bpm-min, --bpm-max, --duration, --parallel/--no-parallel, --workers, --recursive/--no-recursive, the shared dry-run option, and --json. --recursive scans sub-folders and --no-recursive keeps to one level; the report header states which scope ran. It reports processed, skipped, errors, and elapsed time in text mode. JSON mode returns the same counts as top-level fields plus `results`, one record per successful file with its filename, BPM, onset_periodicity and window; skipped_files, one record per refused file with its filename, reason, and onset_periodicity score (null when no tempo estimate existed); and error_files, one record per failed file with its filename, reason, and error_type.

## Master Driver Use

From the Master Driver, open ENRICH and select BPM Analyzer. The card shows the window's six controls in the same order and with the same labels: **Include subfolders**, **BPM Range (Min - Max):**, **Analysis Duration (s):**, **Parallel Processing** and **Workers:**, all saved once and shared with the window so either surface opens on what the other last saved. The driver passes the directory, mode, BPM range, duration, subfolder scope, worker settings, and orchestration flags through the launch handshake. A driven launch can auto-start and displays inherited controls.

## Troubleshooting

- **No audio files found: **Select a directory containing supported audio files.
- **The run refuses the BPM range: **The minimum must be below the maximum. The two sliders cannot cross, but they can be left equal, which the run refuses; move one of them.
- **The run refuses the duration: **Use 10-300 seconds, the whole span of the slider. Shorter windows trade accuracy for speed.
- **Results seem too high or low: **The tool reports the metrical level it measures; a consistent doubling or halving across a folder is a range question, so widen the range and increase analysis duration for more context.
- **Detection error: **Check whether the file is readable and decodable; review the per-file error and log.
- **Tags did not change: **Confirm Live Update was selected. Dry Run never writes BPM metadata.
- **Parallel run fails: **Try disabling parallel mode or lowering worker count if process startup or system resources are constrained.

## Safety and Recovery

Run Dry Run first and review the detected BPM values. Live Update changes audio metadata in place, so keep backups of important files. Use the suite's Undo Tag Edits workflow for available tag snapshots.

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
