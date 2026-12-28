---
title: Album Art Normalizer - User Guide
subtitle: Based on the current Album Art Normalizer implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Album Art Normalizer standardizes embedded artwork in the nine formats its embedded-art pipeline maps. It reads the first embedded image, centre-crops non-square artwork, resizes it to a selected square resolution, encodes it as an optimized JPEG, and writes the updated artwork while preserving the other audio metadata.

The GUI also checks for folder.jpg directly inside the selected directory. When present, it is independently normalised to exactly 1000 x 1000 pixels.

## Supported Input

- **Embedded artwork: **Read and written format-aware: ID3 APIC frames for MP3, WAV, AIFF and AIF, Vorbis Picture blocks for FLAC, OGG and Opus, and MP4 covr atoms for M4A and MP4.
- **Audio files: **The nine formats the embedded-art pipeline maps are processed: .mp3, .flac, .ogg, .opus, .m4a, .mp4, .wav, .aiff, and .aif. Other suite formats in the folder are reported as `[SKIPPED]` with an unsupported-format reason.
- **Images: **Embedded data and folder.jpg must be readable by Pillow.

## Quick Start

1. Open Album_Art_Normalizer.pyw from the AudioSuite-Pro folder.
1. On Setup, select the directory containing the music files.
1. Move the **Embedded Image Resolution:** slider to 600×600, 800×800, 1000×1000, or 1200×1200; it snaps to those four sizes.
1. Leave Dry Run selected for the first pass.
1. Click BEGIN ARTWORK NORMALIZATION.
1. Review Processing and Results, then use Live Update when ready.

## GUI Tabs

### Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the folder picker, the **Embedded Image Resolution:** slider, run mode, and shared controls. The folder must exist and be a directory. Select the folder containing .mp3 or .flac files whose embedded artwork you want to resize to a consistent standard. The slider snaps to 600×600, 800×800, 1000×1000 and 1200×1200, opens at 800×800, and prints the chosen size above its track with the 600 to 1200 px span at its right. The chosen size is saved as a shared value when a run starts, and the Master Driver card then opens on the same value. The last-used directory can be restored from the shared suite configuration.

- **Dry Run: **Use for a preview pass before writing artwork changes.
- **Live Update: **Permits resized embedded artwork to be saved to audio files.
- **Auto Start: **Starts processing automatically when inherited from the Master Driver.
- **Auto End: **Closes the application about two seconds after completion when enabled.
- **Clear Logs and Parallel: **Mirror Master Driver state and are display-only for this tool's standalone processing path.
- **Include subfolders: **Also reads the selected folder's sub-folders, writing each file's artwork to that file. Off (the default) scans the selected folder only. The choice is saved as a shared value when a run starts, so the next run and the Master Driver card open on it, and the run report's header states `Sub-folders: yes` or `Sub-folders: no`.

### Processing

![The Processing tab part-way through a run](images/processing.png)

Processing shows a progress bar, live file outcomes, and counts for files examined, images updated, and errors. Work runs in background workers; the normaliser uses one worker per logical CPU by default (at most eight).

### Results

![The Results tab after a finished run](images/results.png)

Results shows total time, files examined, images updated, skipped files, and errors. View Log and Open Folder are available. The GUI writes art_normalize_log.txt in the selected directory.

## Image Processing Rules

Artwork is converted to RGB; artwork that does not match the chosen size is centre-cropped to the largest possible square, resized with Lanczos resampling, and encoded as an optimized JPEG using the suite JPEG quality setting. folder.jpg (if present) is always normalised to 1000×1000 (see **folder.jpg** below). The crop avoids stretching but removes pixels from the longer dimension of a non-square image.

- **Already at target size: **Skipped without rewriting.
- **No embedded artwork: **Skipped because there is no artwork to update.
- **Unreadable image or tag data: **Reported as an error while other files continue.

## folder.jpg

The GUI checks only the selected directory itself for folder.jpg. If found, it is read as RGB, centre-cropped if needed, resized to 1000 x 1000, and saved in place as an optimized JPEG. A missing or already-correct folder.jpg is skipped. The CLI does not run this GUI-only step.

## Command Line

The registered command is artnormalize. It processes embedded artwork in every supported audio format. Examples:

python -m audio_suite_shared.cli_app artnormalize <folder>\
python -m audio_suite_shared.cli_app artnormalize <folder> --size 1000\
python -m audio_suite_shared.cli_app artnormalize <folder> --size 1200 --json

The --size option is an integer square dimension and defaults to 800. `--recursive` also reads sub-folders; `--no-recursive` scans the selected folder only; omitting both keeps the scope last saved by the window or card. The --json option prints the result as formatted JSON; otherwise the command prints processed, skipped, error, and elapsed-time values.

## Master Driver

In the Master Driver, open UTIL and select Album Art Normalizer. The card uses the shared directory, run mode and run controls and launches the tool with the selected path and mode. Its rows follow the standalone window: **Include subfolders** first, then **Embedded Image Resolution:**, a slider over the same four stops (600×600, 800×800, 1000×1000 and 1200×1200) that opens at 800×800 and prints the chosen size above its track with the 600 to 1200 px span. The slider shows the size label while storing the pixel number (600, 800, 1000 or 1200) for `--size`. The resolution and the subfolder choice are each one saved value, shared with the window, so both surfaces open on what the other last saved. A driver launch can inherit control values and auto-start behaviour.

## Safety and Recovery

Use Dry Run before a live run and keep backups of important audio files. Artwork is written back into the original audio files, while folder.jpg is written back as the directory image. The tool participates in the suite's batch undo mechanism for recorded tag edits; this does not replace backups.

## Troubleshooting

- **The run will not start: **Choose an existing directory and a valid resolution.
- **Everything is skipped: **Files may already match the target or have no embedded artwork.
- **The image is cropped: **Centre-cropping is intentional for square output without distortion.
- **A file errors: **Check whether its tags, artwork bytes, or file permissions allow reading and writing.
- **folder.jpg is unchanged: **It may be missing, outside the selected directory, or already 1000 x 1000.
- **The CLI rejects the folder: **Correct the path; CLI argument validation requires an existing directory.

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
