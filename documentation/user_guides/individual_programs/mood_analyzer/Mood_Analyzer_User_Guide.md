---
title: Mood Analyzer - User Guide
subtitle: Based on the current Mood Analyzer implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Mood Analyzer estimates musical mood directly from the audio signal. It analyses a selected directory, derives arousal and valence features, maps them to three mood words, and can write mood, confidence, and energy metadata. It does not rely on pre-existing mood tags.

By default the tool analyses the selected directory only; tick **Include subfolders** to walk the whole tree in one pass. Each file is then named by its path relative to the selected folder, and the report's header states which scope ran.

## Supported Files

The analyser uses the shared Audio Suite supported audio extensions, including MP3, FLAC, OGG, M4A, MP4, Opus, WAV, and AIFF variants. Subfolders are read only when **Include subfolders** is ticked.

## Quick Start

1. Open Mood_Analyzer.pyw.
1. Select the directory containing the audio files.
1. Choose an analysis duration, whether to include subfolders, and optional parallel settings.
1. Leave Dry Run selected for the first pass.
1. Click the analysis start button.
1. Review the per-file results and mode-specific log.
1. Run again in Live Update when you want mood tags written.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory picker, run mode, analysis duration, scope switch, parallel worker controls, presets, and shared run controls. The last-used directory and all four settings are restored through shared suite configuration. The subfolder scope, analysis duration, parallel switch and worker count are saved once and shared with the Master Driver card, so either surface opens on the value the other last saved.

- **Analysis Duration (s): **A slider from 10 to 600 seconds in steps of 10. It defaults to 90 seconds in the GUI, the Master Driver and the command line. Shorter values are faster but sample less of each track. The command line refuses a value outside the range or off the 10-second step; it never clamps the value.
- **Include subfolders: **Off by default, which scans only the selected folder. When ticked, every supported file in every subfolder is analysed in one pass and each result is labelled with its path relative to the selected folder. The choice is remembered for the next run on this machine and saved with a preset.
- **Parallel Processing: **When enabled, CPU-bound mood analysis uses ProcessPoolExecutor to bypass the Python GIL for CQT / FFT work; otherwise the thread-based path is used. The switch is remembered on this machine and shared with the Master Driver card.
- **Workers: **A slider from 1 to 8 workers; the default is one worker per logical CPU, capped at 8. The chosen count is remembered on this machine and shared with the Master Driver card.
- **Presets: **Save and restore directory, mode, duration, subfolder scope, parallel mode, and worker count.
- **Dry Run / Live Update: **Dry Run reports without writing. Live Update writes the derived values to files.

## Mood Model

The signal mood engine scores two axes. It is a deterministic heuristic signal model, identified as `russell-circumplex-heuristic-v1`. It is not a trained valence-arousal model and was not fitted to a labelled mood corpus. The GUI report header names this model identifier, each per-file report line shows the computed confidence, and the JSON payload carries the model and confidence for every result.

Arousal represents energy versus calm and uses tempo, spectral flux, zero-crossing rate, and RMS energy. Valence represents positive versus dark character and uses musical mode, key-detection strength, spectral brightness, and low-band energy. The resulting point is mapped to three descriptive words. Tags and thresholds are unchanged.

- **Mood words: **Stored as a semicolon-separated string such as Energetic;Bright;Confident.
- **Confidence: **A decimal from 0 to 1 describing how strongly the analysis matched.
- **Energy: **An integer band from 1, calm, through 6, very energetic.

## Processing Behaviour

![The Processing tab part-way through a run](images/processing.png)

1. Discover supported audio files directly inside the selected directory, or in every subfolder when Include subfolders is on.
1. Load each file for the configured analysis duration. Every file is decoded at a sample rate of 22.05 kHz, so the sample rate it is stored at cannot change the mood.
1. Analyse the signal and derive mood, confidence, and energy.
1. In Dry Run, report the values without writing metadata.
1. In Live Update, write the mood, confidence, and energy tags.
1. Write the mode-specific report and show the final summary.

## Dry Run and Live Update

- **Dry Run: **Analyses and reports each file without changing it.
- **Live Update: **Writes the three mood-related values through the shared tag helpers.
- **Undecodable or silent files: **They are skipped and not written; analysis failures are reflected in the summary and log.
- **Errors: **Unexpected failures are counted separately from ordinary skipped analysis files.
- **Undo: **Live tag writes run inside the suite tag-edit batch and can be reverted when snapshots are available.

## Processing and Results

![The Results tab after a finished Dry Run: the Analysis Complete! heading, elapsed time, summary counters, report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

Processing shows one worker slot per logical CPU (at most eight), progress, processed/skipped/error counts, and per-file status messages. Results reports total files, analysed/tagged files, skipped files, errors, and elapsed time, and names the report it wrote. **View Log** opens the report, **Open Folder** opens the scanned folder, and the **Undo This Run** and **Report Folder...** buttons sit below them.

## Logs

- **Dry Run log: **mood_dry_run_log.txt in the selected directory.
- **Live log: **mood_sync_log.txt in the selected directory.
- **Contents: **Model (`russell-circumplex-heuristic-v1`), mode, analysis duration, subfolder scope, parallel settings, per-file mood results with confidence, skips, errors, counts, and elapsed time.

## Command Line

The registered command is mood-analyzer. Examples:

python -m audio_suite_shared.cli_app mood-analyzer <folder> --dry\
python -m audio_suite_shared.cli_app mood-analyzer <folder> --duration 60\
python -m audio_suite_shared.cli_app mood-analyzer <folder> --parallel --workers 4\
python -m audio_suite_shared.cli_app mood-analyzer <folder> --recursive\
python -m audio_suite_shared.cli_app mood-analyzer <folder> --live --json

The CLI analyses 90 seconds by default, the same window as the GUI and the Master Driver. It accepts --duration, --parallel/--no-parallel, --workers, --recursive/--no-recursive, the shared dry-run/live option, and --json. --recursive scans sub-folders and --no-recursive keeps to one level. The duration must be 10 through 600 seconds in steps of 10, and --workers must be 1 through 8; an invalid value is refused with a message and is never clamped. Its text summary reports processed, skipped, errors, and elapsed time. With --json the payload carries `model` (`russell-circumplex-heuristic-v1`) and `results`, one record per analysed file with mood, confidence, energy and model; the confidence is the same value written to `MOOD_CONFIDENCE`.

## Master Driver Use

From the Master Driver, open ENRICH and select Mood Analyzer. The driver passes the directory, run mode, duration, subfolder scope, worker settings, start/end behaviour, and orchestration flags through the launch handshake. The card shows the window's four controls in the same order and with the same labels: **Include subfolders**, **Analysis Duration (s):** (10-600 seconds in 10-second steps, starting at 90), **Parallel Processing** and **Workers:** (a 1-8 slider starting at the machine default). The card's scope switch says whether that batch scans subfolders. All four settings are saved once and shared with the window, so either surface opens on what the other last saved. A folder-only launch keeps the saved settings, and an explicit command-line flag overrides only its own setting for that run without changing the saved value. A driven launch can auto-start and displays inherited controls.

## Troubleshooting

- **No supported files found: **Select a directory containing supported audio files directly in that folder, or tick Include subfolders when the audio lives in subfolders.
- **A file is skipped: **It may be undecodable, unsupported by the active decoder, or effectively silent.
- **The mood seems subjective: **The result is signal-derived from measurable audio features, not lyrics, genre tags, or personal judgement.
- **Results differ after changing duration: **The analyser samples a different portion of the track; longer durations can provide more context but take longer.
- **Parallel processing fails: **Disable parallel mode or reduce worker count if process startup or resources are constrained.
- **Tags did not change: **Confirm Live Update was selected. Dry Run never writes metadata.

## Safety and Recovery

Run Dry Run first and review the log. Live Update modifies metadata in place, so keep backups of important files and use the suite's Undo Tag Edits workflow for available snapshots.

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
