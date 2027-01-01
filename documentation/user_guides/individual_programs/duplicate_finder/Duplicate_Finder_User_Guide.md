---
title: Duplicate Finder - User Guide
subtitle: Based on the current Duplicate Finder implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Duplicate Finder notices when two files in a library are **the same recording** — the FLAC master and the 128 kbit/s copy you made for a phone, the album track and the version that came back from a compilation — and offers to set the extra copies aside.

It answers that question two ways. **Fingerprint matching** (the default) compares Chromaprint fingerprints, so a FLAC master and its 128 kbit/s copy group together even though not one byte agrees. **Exact matching** hashes instead: the file's bytes, or the samples after decoding, so a renamed copy and a tag-edited copy are reported without decoding a fingerprint at all. The two can run in one pass and are labelled separately in the report.

It compares audio, not file names or tags. The suite's own AcoustID client can tell you that one file **is** a particular recording; this tool answers the different question a library owner asks: **of these four hundred files, which ones are the same recording as each other?**

You choose what happens to the extra copies. **Move to quarantine** (the default) moves them into a folder and records every move in the suite's undo history, so you can put them back. **Delete** and **Replace with an ASX stub** send them to the operating system's Recycle Bin; the first such run installs the required Recycle Bin support automatically. The stub points at the kept file and can be restored later by the ASX Playlist Extractor. The kept copy is never modified.

## Supported Files

The scan walks the selected folder recursively and fingerprints every file with an extension the suite supports — MP3, FLAC, OGG, Opus, M4A, MP4, WAV and AIFF variants. An unreadable file is reported and skipped; it never stops the run.

## System Requirements

This tool needs the Chromaprint fingerprint calculator (`fpcalc`), which ships in the suite folder, and the same ffmpeg/ffprobe pair every audio tool uses. Where a binary is missing the run reports it instead of producing empty fingerprints.

## Quick Start

1. Open Duplicate_Finder.pyw.
1. Select the folder holding the library. Sub-folders are included.
1. Leave Dry Run selected and click SCAN FOR DUPLICATES.
1. Read the report in the Results tab: one **KEEP** line per recording, followed by its duplicates and each one's measured distance.
1. If the groups look right, choose Live Update and pick **On duplicate** from the dropdown - `quarantine`, `delete`, or `asx-stub`; the line beneath the box names the action (Move to quarantine, Delete (Recycle Bin), or Replace with an ASX stub) - then run again.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup opens with the shared Run Controls strip — the source folder, **Browse**, the **Mode** dropdown, the driver's Auto Start / Auto End / Clear Logs / Parallel display, and the **SCAN FOR DUPLICATES** button — followed by the shared Presets row and the four controls this tool owns, in this order: **Exact matching:**, **Similarity threshold:**, **On duplicate:** with its hint line, and **Quarantine folder:** with its own hint line and **Browse** button. The settings scroll in their own column when the window is shorter than they are, so the Run Controls strip and the **SCAN FOR DUPLICATES** button stay in place at any window size.

- **Exact matching:** `off` (the default) fingerprints only; `only` groups files whose bytes or decoded samples are identical and never runs the fingerprint calculator; `also` reports both kinds in one run. Hashing decodes every file, so `only` and `also` take longer than a fingerprint scan — but they find the copies a fingerprint threshold can miss, such as two identical files whose tags differ.
- **Similarity threshold:** the maximum bit-error rate at which two fingerprints count as one recording. Lower is stricter. The slider spans 0.02 to 0.40 in steps of 0.01, with its current value above the track and the range printed beside it. The default **0.10** was measured, not guessed: on the reference set the same recording at different bitrates scored 0.0000–0.0002 and the closest pair that must stay apart scored 0.1580.
- **On duplicate:** what a live run does with each duplicate. The dropdown lists the three values `quarantine`, `delete` and `asx-stub`, and the hint line under the box spells out the action for the chosen one: `quarantine` is **Move to quarantine** (the default and the only option that uses the quarantine folder), `delete` is **Delete (Recycle Bin)**, and `asx-stub` is **Replace with an ASX stub**, which writes a small playlist beside the duplicate and then sends the duplicate to the Recycle Bin; the ASX Playlist Extractor can recreate the file from that stub.
- **Quarantine folder:** where Move to quarantine sends duplicates. Leave it blank to use a `duplicate_quarantine` folder inside the scanned directory; the hint under the row points to that default. **Browse** opens the folder picker with the title `Select Quarantine Folder`. The entry and **Browse** are disabled for the two Recycle Bin options.
- **Presets:** the shared preset row saves the threshold, the quarantine folder, the duplicate handling and the run mode.

The four settings are saved once in the shared suite configuration. The standalone window, the Master Driver card and `audiosuite duplicates` read that one saved store, so each opens on what the other last saved. A user edit saves at once, opening a surface or starting a run saves nothing, and a launcher or command-line flag overrides only its own setting for that run without changing the saved value.

## How a Scan Works

1. Every supported file under the folder is fingerprinted with `fpcalc -raw`; the fingerprint is cached so the next run does not repeat that work. With **Exact matching** set to `only` this step is skipped, and each file is hashed instead: its raw bytes (SHA-256) and its decoded samples at the file's own rate and channel count, packed as 32-bit PCM. A tag edit changes the first hash and not the second, which is how a retagged copy is still reported as the same audio; a re-encode, a resample or a different depth changes the second as well.
1. Two files are compared only when their durations agree closely and their fingerprints share an exact sub-fingerprint, which is what keeps a large library affordable.
1. Each candidate pair is measured with a bit-error rate after aligning the two fingerprints — an MP3 adds a few tens of milliseconds of padding, so an unaligned comparison would report two encodings of one recording as different.
1. Pairs at or below the threshold are joined, and a connected group of files becomes one recording.
1. With exact matching on, files that share a digest are grouped first and labelled `[EXACT]` (identical bytes) or `[EXACT PCM]` (identical samples, different bytes). A file already named by an exact group is not repeated in a fingerprint group.
1. The **keeper** is chosen from measured file properties only: lossless first, then bitrate, then sample rate, then the longer file. Tags are deliberately **not** consulted — they are exactly what is unreliable in a duplicate set.
1. A live run applies **On duplicate** to every non-keeper. Quarantine moves it into the chosen folder (adding ` (2)`, ` (3)`… rather than overwriting). Delete sends it to the Recycle Bin. ASX stub writes `<name>.asx` beside it, checks that the playlist parses and points at the keeper, and only then sends the duplicate to the Recycle Bin. The keeper is only ever read.

## Dry Run and Live Update

- **Dry Run:** fingerprints, groups and reports. Nothing is moved, no stub is written and the quarantine folder is not even created. The report says what the live run would do.
- **Live Update:** applies the chosen handling. Quarantine records every move in the suite's undo history; Delete and ASX stub record the removed duplicate's bytes (and the stub, for `asx-stub`) in that journal before the file goes to the Recycle Bin, so Undo Tag Edits puts the audio back and removes the stub. Recovery is also available from the Recycle Bin, or from the ASX Playlist Extractor for a stub. When no undo batch is active or the snapshot cannot be recorded, the action is refused, the report shows `[REFUSED]` with the reason, and the file stays where it is. An interactive run asks once before it removes anything. The kept copy is left byte-identical.
- **Report:** each run writes `duplicate_finder_dry_run_log.txt` (or `duplicate_finder_sync_log.txt` for a live run) into the folder it scanned. The Results tab's **View Log** opens it.

## The Fingerprint Cache

Fingerprinting is the slow part of a scan, so each file's fingerprint is stored and reused. A stored fingerprint is trusted only while the file's modification time **and** size are unchanged — a file replaced by a copy that preserved its timestamps is fingerprinted again. The cache lives in one place, `~/.audiosuite/duplicate_cache.db`, never inside the music folder.

## Processing and Results

![The Processing tab part-way through a run: the progress bar, counters, worker slots, per-file status lines and the Stop button](images/processing.png)

![The Results tab after a finished run: the summary, report path and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)



Processing shows one worker slot per logical CPU (at most eight), a progress bar, the shared processed / skipped / error count and one line per file: `[FINGERPRINT]` or `[CACHED]` while scanning, `[EXACT]` when an exact-only run hashes a file, `[SKIP]` for a file without a readable fingerprint, `[REFUSED]` when a delete or stub is refused because no undo snapshot could be recorded, and `[ERROR]` for a file that could not be hashed.

Results shows the completion summary with the group count, how many of those are exact groups, the duplicate count, how many files were quarantined, deleted or stubbed (or would be, in a dry run) and how many had no fingerprint, beside **View Log**, **Open Folder**, **Undo This Run** and **Report Folder...**, with the report path shown beneath them.

## Command Line

The registered command is duplicates. Examples:

python -m audio_suite_shared.cli_app duplicates <folder> --dry\
python -m audio_suite_shared.cli_app duplicates <folder> --live --quarantine-dir D:/Quarantine\
python -m audio_suite_shared.cli_app duplicates <folder> --live --on-duplicate delete\
python -m audio_suite_shared.cli_app duplicates <folder> --live --on-duplicate asx-stub\
python -m audio_suite_shared.cli_app duplicates <folder> --dry --threshold 0.08 --json\
python -m audio_suite_shared.cli_app duplicates <folder> --dry --exact only\
python -m audio_suite_shared.cli_app duplicates <folder> --live --exact also --on-duplicate quarantine

Options include --on-duplicate, --threshold, --quarantine-dir, --exact, --cache, the shared dry-run/live option and --json. Omitted options use the saved window or card values; an explicit flag overrides its own setting for that run only and saves nothing. `--threshold` must be between 0.02 and 0.40 and on the 0.01 slider step; an out-of-range or off-step value is refused, not rounded. `--quarantine-dir ""` clears a saved folder for that run only and uses the `duplicate_quarantine` folder inside the scanned directory. The JSON payload adds `groups`, `duplicates`, `exact_groups`, `exact_duplicates`, `hashed`, `quarantined`, `deleted` and `stubbed` beside the shared counters, so a script can decide what to do without parsing the report.

## Master Driver

Duplicate Finder appears as a utility tool with its own card. The card shows the same four controls as the window, in the same order and with the same labels: **Exact matching:**, **Similarity threshold:** (0.02 to 0.40 in steps of 0.01), **On duplicate:** with its hint line, and **Quarantine folder:** with its hint line and **Browse** button. The driver passes the folder, the mode, the threshold, the duplicate handling, the exact-matching choice and the quarantine folder explicitly, including a blank folder, and the window mirrors only the options the driver gave and leaves the other saved values in place. A driven override is run-only: the window opens with the card's values and does not save them over the shared store.

## Troubleshooting

- **No supported audio files:** the folder holds no file with a supported extension. Point at the library folder itself.
- **Nothing is found, but two files look identical:** set **Exact matching** to `only` or `also`. A tag-only difference can push two encodings far apart at the fingerprint threshold, while the byte or PCM hash catches it directly; hashing is the slower path but it answers a narrower question.
- **0 groups, but you know there are duplicates:** raise the similarity threshold a little (0.10 → 0.15). A re-encode with a heavy limiter, or a different mastering, can move the distance; the report prints every measured distance so you can see how far apart the pair really is.
- **Something grouped that should not have:** lower the threshold. Two arrangements that share an intro can share fingerprints at a loose setting.
- **A file shows [SKIP]:** fpcalc could not fingerprint it — usually corrupt or truncated. The rest of the run continues.
- **A duplicate was not moved:** check the report for an `[ERROR]` line naming the move; a read-only quarantine folder is the usual cause.
- **Delete or ASX stub did nothing:** check the report for an `[ERROR]` or `[REFUSED]` line. A `[REFUSED]` line means no undo batch was active or the snapshot could not be recorded, so the action was refused and the duplicate left untouched. If Recycle Bin support could not be installed automatically, the run refuses before it starts and leaves every file in place; a failed stub write also leaves the duplicate in place by design.
- **A stub will not restore:** the kept file is the stub's only content source. If it was moved or deleted, the ASX Playlist Extractor reports `FILE NOT FOUND` and leaves the stub alone.
- **The quarantine is gone from the next scan:** that is deliberate. The quarantine folder is skipped by the walk, so a second run cannot re-find what the first one moved.

## Safety and Recovery

A dry run changes nothing at all. Quarantine moves files and records every move in the suite's undo history, so Undo Tag Edits can put them back while the batch is still in its history. Delete and ASX stub record the duplicate's bytes (and the stub, for `asx-stub`) before the Recycle Bin call, so Undo Tag Edits restores the audio and removes the stub; the Recycle Bin and the ASX Playlist Extractor remain extra recovery paths. If no undo batch is active or the snapshot cannot be recorded, the action is refused (`[REFUSED]` in the report) and the file is left untouched. The kept copy is never written. Keep your own backups of masters you care about.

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
  run changed (quarantined files return, deleted duplicates and stubs are put
  back, and stubs the run wrote are removed), asks before it changes anything,
  and is greyed out when the run wrote nothing to undo.
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
