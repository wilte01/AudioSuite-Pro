---
title: Artwork Extractor - User Guide
subtitle: Based on the current Artwork Extractor implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Artwork Extractor writes each file's embedded cover beside it as a sidecar
image — `cover.jpg` or `cover.png`. A player, a phone or a folder view that
ignores embedded pictures then still shows the album's art, and the album folder
gains a cover it did not have to be given.

Nothing else changes: no tag is rewritten and no audio byte is touched. The
picture is read through the suite's one artwork reader and written through the
suite's one sidecar writer, so the window and `audiosuite artwork extract`
cannot disagree about which image a file carries, what its format is, or what
the sidecar should be called.

The window has three tabs: Setup holds the folder, the sidecar options and the
action; Processing shows the run; and Results appears when the run finishes,
with the counts and the run report.

## Quick Start

1. Open Artwork_Extractor.pyw.
1. On the Setup tab, select the folder holding the album or the library.
1. Tick **Include subfolders** only if the whole library tree should be read.
1. Leave **Sidecar name** at `cover` unless you want a different stem.
1. Tick **Replace an existing sidecar** only if the existing covers should be overwritten.
1. Click **Extract Artwork**.
1. Check the Results tab for the counts, then open the folder to see the sidecars.

A Dry Run writes the report and no sidecar, so you can see exactly what a live
run would write — and what it would keep — before anything on disk changes.

The Setup settings are saved once and shared with the Master Driver card and
`audiosuite artwork`: each surface opens on the values the other last saved, and
a change saves at once. A launcher flag, batch value or command-line option
overrides only that run and saves nothing.

## Setup Tab

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

The run-controls strip at the top of Setup holds the folder and the mode:

- **Source folder:** The folder to read. It is scanned one level deep unless **Include subfolders** is ticked.
- **Mode:** Dry Run or Live Update. The window opens on Live Update; Live Update writes the sidecars, and Dry Run writes only the report.

Below the strip are the three shared settings, in this order:

- **Include subfolders:** Off by default, because each folder is its own album. Tick it to extract across a library tree; each picture is still written beside the file it came from.
- **Sidecar name:** The base name of the written file. The extension is chosen from the image's own bytes, so `cover` produces `cover.jpg` for a JPEG and `cover.png` for a PNG. A name carrying a path is refused: a sidecar must land in the album folder it belongs to.
- **Replace an existing sidecar:** Off by default. An existing `cover.jpg` is reported as kept and is left exactly as it is, bytes and timestamp alike — overwriting a curated cover destroys the better copy. Tick this to replace it.

All three settings are saved as you change them and shared with the Master
Driver card and the command line, so each surface opens on what the other last
saved. Opening the window or starting a run saves nothing.

## Processing Tab

![The Processing tab part-way through a run: the progress bar, the files counter, one status line per finished file and the Stop button](images/processing.png)

The Processing tab shows the run's heading, the progress bar, a counter of the
files finished, one status line per file and the **Stop** button. Each status
line names the outcome: `[EXTRACTED]` with the written path, `[KEPT]` for an
existing sidecar left alone, `[NO ART]` for a file without embedded artwork, or
`[ERROR]` with its reason.

## What Gets Written

For each supported audio file:

- **A picture the suite can name** is written beside the file as `<name>.jpg` or `<name>.png`. The extension and the reported mime come from the image's own bytes, never from the mime the container claims, so a file storing PNG data under an `image/jpeg` label becomes `cover.png`.
- **A picture the suite cannot name** is reported as an error rather than written under a made-up extension. GIF album art is the common case; the suite does not silently turn it into a JPEG.
- **No embedded picture** is reported as `[NO ART]` and is not a failure. A WAV or AIFF rip whose container holds no artwork scans cleanly.
- **An existing sidecar** is `[KEPT]` unless **Replace an existing sidecar** is ticked, in which case it is `[EXTRACTED]` again.

One file's failure never stops the run: a corrupt file is counted as an error
and the next file is read.

## Results Tab

![The Results tab after a finished Dry Run: the Artwork Extracted! heading, total time, the file counts, the report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

The Results tab shows the completion heading, the total time, and the summary:

- **Files:** how many supported audio files the run read.
- **Extracted:** sidecars written (a Dry Run counts what it would write).
- **Kept:** existing sidecars left untouched.
- **Without art:** files with no embedded picture.
- **Mode:** Written or Dry run.
- **Errors:** files whose picture could not be read or written.

The Results tab names this run's report file and carries **View Log**, **Open Folder**, **Undo This Run** and **Report Folder...**. View Log opens this run's report, and Open Folder opens the scanned folder.

## The Run Report

Every run writes its report beside the files it read:

- `artwork_extractor_sync_log.txt` for a live run.
- `artwork_extractor_dry_run_log.txt` for a dry run.

The report opens with `ARTWORK EXTRACTOR` and the mode, then the source folder,
the sidecar name, whether existing sidecars were replaced and whether
sub-folders were read, one line per file (`[EXTRACTED]`, `[KEPT]`, `[NO ART]`
or `[ERROR]` with its reason), and a `SUMMARY:` block with the file and outcome
counts and the elapsed time. A dry run and a live run write different files, so
the report you open is always the run you started.

## Master Driver and Batch Runs

The window is on the Master Driver's UTIL tab, in the **Tags & Artwork**
section. Tick its card and the batch schedules it as its own step: the step
hands the window the folder the driver is pointed at, the driver's Live/Dry
choice, its **Auto Start** / **Auto End** pair and the card's settings. A batch
run therefore starts on its own, writes the sidecars and the report, and
closes.

The card shows the same three controls as the window, in the same order and
with the same labels: **Include subfolders**, **Sidecar name:** and **Replace an
existing sidecar**. All three settings are saved once and shared with the
window, launcher and `audiosuite artwork`, so either surface opens on what the
other last saved; a launcher flag or batch value overrides only that run and
saves nothing.

The step is a leaf: it reads embedded art and writes sidecars, so no other step
has to run before it. If **Replace an existing sidecar** is off — the default —
a batch leaves every cover that is already there alone and reports it as kept.

There is no second command behind the batch step: it is the same window, and
the window writes through the same helpers `audiosuite artwork extract` calls.

## Command Line

The window and the command line do the same job:

```text
audiosuite artwork extract "D:\Music\Album"
audiosuite artwork extract "D:\Music" --recursive --name folder
audiosuite artwork extract "D:\Music\Album" --force --json
audiosuite artwork extract "D:\Music\Album" --no-force --json
```

With no option the command uses the saved Sidecar name, Replace switch and
Include subfolders scope shared with the window. `--name`, `--force` /
`--no-force` and `--recursive` / `--no-recursive` override them for that run
and save nothing. `audiosuite artwork report` is the read-only companion: it
names the files with no artwork and the ones whose picture is larger than a
size or dimension you consider too big, and writes nothing. It uses the saved
scope when `--recursive` / `--no-recursive` is omitted.

`--json` reports `extracted`, `kept`, `no_art` and `sidecar_name` beside the
shared counters, so a script can tell a written sidecar from a kept one.

## Troubleshooting

- **Results says 0 extracted and every file kept:** a sidecar already exists in the folder and **Replace an existing sidecar** is off. That is the safe default; tick it to replace.
- **A file reports `[NO ART]`:** that container holds no embedded picture. Extract nothing from it, or embed art with Album Art Sync first.
- **A file reports an error about the image format:** the embedded picture is not JPEG or PNG, so the suite will not name a sidecar for it.
- **The sidecar is named `.png` but the tags say JPEG:** the tags are wrong; the bytes are PNG, and the sidecar follows the bytes so a player can decode it.
- **Sub-folders were not read:** **Include subfolders** is off. Tick it and run again; nothing already written is disturbed.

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
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
