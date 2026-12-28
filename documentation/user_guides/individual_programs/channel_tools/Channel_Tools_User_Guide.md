---
title: Channel Tools - User Guide
subtitle: Based on the current Channel Tools implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Channel Tools applies one channel rule to every audio file in a folder, in place. It covers the jobs that sit between "the file plays" and "the file is right": collapsing a stereo mix to mono, duplicating one good channel, flipping a phase inversion, widening or narrowing a stereo image, and folding a 5.1 or 5.0 mix to stereo with the published ITU-R BS.775 matrix.

The rule is applied to each file's samples and written back to the same path through the suite's shared in-place workflow, so the file's tags, sample rate and bit depth survive, a live write can be undone, and an operation that changes nothing writes nothing.

The window has three tabs: Setup holds the folder, the run mode and the operation with its parameters; Processing shows the run's progress and one status line per file; Results appears when the run finishes, with the counters, the rule that ran, the report line and the View Log, Open Folder, Undo This Run and Report Folder... buttons.

## Supported Audio

Channel Tools scans the shared Audio Suite supported-format list, one folder deep. The read-only extensions (`.ape`, `.mpc`, `.dsf`) are reported as skipped rather than half-written, because they cannot be rewritten in place.

A 24-bit source stays 24-bit: the in-place writer pins the source's own PCM depth instead of letting the encoder default to 16-bit.

## Quick Start

1. Open Channel_Tools.pyw.
1. On the Setup tab, select the folder to scan, or use the restored last folder.
1. Choose the operation from the list and move the slider or choose the channel it reads, if it has a parameter; the rule line under the controls says exactly what will run.
1. Choose Dry Run for the first pass; the tool opens in Live Update.
1. Click **Apply Channels**.
1. Watch the Processing tab while the run works through the folder.
1. Read the Results tab for the counters, then open the run report with **View Log**.

A Dry Run reports every file the way a live run would and writes no audio, so it is the cheap way to check a folder before rewriting it.

## Setup Tab

![The Setup tab: the source folder, run mode, the operation list with its parameters, the rule line and Apply Channels](images/setup.png)

- **Source Music Directory: **The folder to scan. The last folder used is restored on the next launch, and **Browse...** picks a new one.
- **Mode: **Dry Run reports what would change and writes nothing; Live Update writes the audio back. The tool opens in Live Update and remembers nothing about the mode between launches.
- **Operation: **One of the eight rules listed under **The Rules**. The tool starts on the operation the last run used.
- **Width (percent): **A slider from 0 to 400 in steps of 5, showing the chosen width above its track and the span at its right. Read by the *Stereo width* operation only. `100` leaves the image alone, `0` collapses it to mono, `200` doubles the side signal. Typing a value snaps the width to the nearest 5-step and shows it as a whole number on both surfaces. The width is saved and restored on the next launch.
- **Dual-mono source: **Read by the *Dual mono* operation only: which channel is copied to both sides. The choice is saved and restored on the next launch.
- **Invert target: **Read by the *Phase inversion* operation only: which side is negated. The choice is saved and restored on the next launch.
- **Include subfolders: **Also reads the selected folder's sub-folders. Off (the
  default) scans the selected folder only. The choice is saved for the next run,
  and the run report states `Sub-folders: yes` or `Sub-folders: no`.

The tool saves the operation, width, dual-mono source, invert target and
sub-folder choice once, and the Master Driver's Channel Tools card reads the
same saved values. A choice changed in this window opens the same way on the
card, and a choice changed on the card opens the same way here.
- **Auto Start, Auto End, Clear Logs, Parallel: **Shown for a Master Driver launch and labelled *(driver only)*. A standalone launch leaves them unused.
- **Apply Channels: **Starts the run. It reads the folder, the operation and its parameter, then hands the batch to a worker so the window stays responsive.
- **The rule line: **Under the controls, the line restates the rule the current widgets describe, or says what is wrong with them. It is the sentence the run report and every per-file line will carry.

## The Rules

| Operation | Stored id | What it computes | Needs stereo |
|---|---|---|---|
| Mono, arithmetic mean | `mono_mean` | `0.5 x (L + R)`, the channel sum attenuated 6 dB | no |
| Mono, sum attenuated 3 dB | `mono_minus3db` | `(L + R) / sqrt(2)`, the same sum attenuated 3 dB | no |
| Dual mono | `dual_mono` | copies the named channel to both sides | no |
| Invert phase | `invert_phase` | negates the named side, or both | no |
| Mid/side encode | `ms_encode` | left = `M = 0.5 x (L + R)`, right = `S = 0.5 x (L - R)` | yes |
| Mid/side decode | `ms_decode` | left = `M + S`, right = `M - S` | yes |
| Stereo width | `width` | `M +- (width/100) x S`, i.e. scales the side signal and decodes | yes |
| Surround downmix | `downmix_bs775` | ITU-R BS.775: `L = FL + 0.707 FC + 0.707 BL`, `R = FR + 0.707 FC + 0.707 BR`, LFE excluded, 7.66 dB headroom applied | 5.0 or 5.1 |

### The two mono rules are not interchangeable

They differ by exactly **3.01 dB**, and both are offered because either can be the right answer.

- The **mean** is the quieter of the two. A signal panned dead centre (`L = R`) sums to `2L`, and the mean returns it as `L`, the level one channel had on its own.
- The **3 dB** rule is the same sum attenuated 3 dB instead of 6 dB, so it is 3.01 dB louder than the mean for a correlated pair *and* for an uncorrelated one. Pick it when the mean leaves the result too quiet.

Both rules are measured in the suite's tests on a correlated and an uncorrelated pair, so the 3.01 dB gap is a locked property rather than a description.

### Width and clipping

Width is a percentage around unity, from **0** to **400**.

- `0` removes the side signal: both channels become the mid signal, which is mono content in a stereo file.
- `100` is unchanged. The workflow recognises that and does not rewrite the file at all.
- `200` doubles the side signal, a wider image.
- `400` is four times the side signal, the practical maximum.

Widening can push a peak past full scale. When it does, the samples are clamped to +/-1.0 and the file's line says `clamped to full scale`, so a clipped result is never silent about it. A Dry Run reports the same line.

### Mid/side pairs

Encode writes the mid signal on the left channel and the side signal on the right, so an encoded file is an ordinary stereo file whose two channels are mid and side rather than left and right. Decode turns it back. Both steps keep the file's length, rate and depth, and `decode(encode(x))` returns `x`.

### The surround downmix and its headroom

The *Surround downmix* operation is the one rule that reads a 5.0 or 5.1 file. It applies the published ITU-R BS.775 matrix:

- `L = FL + 0.707 FC + 0.707 BL` and `R = FR + 0.707 FC + 0.707 BR`; the `(side)` variants use `SL`/`SR` at the same coefficient.
- The centre and the surrounds enter at **-3.01 dB** (0.707).
- The **LFE channel is left out**. BS.775 folds the five full-band channels, and the low-frequency effects channel is not part of the stereo mix.
- The whole fold is attenuated by its **worst case**: the largest sum of coefficients one output can receive is 1 + 2 x 0.707 = 2.414, so the result is 7.66 dB quieter and no source within full scale can clip it. The rule line and the run report state that attenuation, so a fold is never quietly 7.66 dB down.

A 5.1 file whose container reports no channel layout is still folded when you choose this operation, because the coefficients depend on the channel count and the 5.0/5.1/5.0(side)/5.1(side) maps share them. A stereo or mono file is refused: it needs a 5.0 or 5.1 source, not a pair.

### Mono, stereo and surround sources

- **A mono rule accepts either layout.** A file that is already mono is skipped as unchanged rather than rewritten.
- **Dual mono on a mono file** copies the one channel it has to both sides, which is how a mono recording becomes a true stereo file.
- **Mid/side, width and phase inversion of both sides need two channels.** A mono file is refused with `this rule needs a stereo file` instead of being guessed at.
- **A surround file is folded only by *Surround downmix*.** Every other rule refuses it with the channel count it found (`this one has 6 channels, and picking a pair would discard the rest`), so a 5.1 file is never reduced to a pair by a rule that did not name the matrix.

## Processing Tab

![The Processing tab part-way through a Dry Run: the progress bar, the file counter and one status line per finished file](images/processing.png)

The tab shows the status line, a progress bar over the files in the run and a counter. Every finished file adds one line in the shared in-place shape: `[FOUND] name -> rule` for a file a Dry Run would change, `[FIXED] name -> rule` for one a live run rewrote, `[SKIP] name -> reason` for one the rule left alone, and `[ERROR] name: message` for one that could not be read.

The counter reads `Files: processed/total | Errors: n`, so a long folder shows progress even while the status line is static.

## Results Tab

![The Results tab after a Dry Run: the counters, the rule that ran, the report line and the action buttons](images/results.png)

The completion heading is **Channel Edit Complete!**, over five lines: the files scanned, the files changed, the files left unchanged, the errors, and the rule that ran. **View Log** opens the run report, **Open Folder** opens the folder that was scanned, **Undo This Run** puts back the files a live run rewrote, and **Report Folder...** chooses where later run reports go.

A Dry Run counts a file it *would* change as changed, so its counters read the same way as a live run's.

## Dry Run and Live Update

- **Dry Run: **decodes every file, applies the rule and reports `[FOUND]` without writing audio.
- **Live Update: **applies the rule, writes the result back and reports `[FIXED]`.
- **Unchanged files: **a file the rule leaves byte-identical is reported `[SKIP]` in both modes and its bytes are never touched.
- **Failures: **a file that cannot be decoded is reported `[ERROR]` and counted, and the run continues with the next file.

## The Run Report and the Logs

Every run writes a report beside the files it scanned:

- `channel_tools_dry_run_log.txt` for a Dry Run;
- `channel_tools_sync_log.txt` for a live run.

The report opens with `CHANNEL TOOLS REPORT`, names the mode, the folder, the operation and the sub-folder scope, and draws a
`=` rule. One line per file follows, in the same shape the Processing tab shows, then a `SUMMARY:` block with the files, changed, unchanged and error counts and the run time.

**View Log** opens this report, not the program's diagnostic log. That one is written under `logs/` and records the frame count, export parameters and errors for support, so the two files have different audiences.

## Undo

A live run records a byte-level snapshot of each file it rewrites in the suite's batch undo, taken while the source still holds its pre-run audio. Undo restores the original bytes, audio and tags alike. A Dry Run records nothing.

## Command Line

```text
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation mono_mean --dry
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation width --width 200
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation dual_mono --source-channel right
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation invert_phase --invert both
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation ms_encode --json
python -m audio_suite_shared.cli_app channels "D:\Music\Sample Album" --operation downmix_bs775 --dry
```

- `--operation` takes one of the stored ids in **The Rules**; omitting it applies the operation the last run used, and `mono_mean` only when none is saved. Pass it explicitly to override the saved choice.
- `--width` takes 0 to 400 and is read by `width` only.
- `--source-channel` takes `left` or `right` and is read by `dual_mono` only.
- `--invert` takes `left`, `right` or `both` and is read by `invert_phase` only.
- `--recursive` / `--no-recursive` selects the scan scope; omitting it uses the
  saved choice.
- `--dry` / `--live` selects the mode; the default is a live run, the same as the window's opening mode.
- `--json` / `--text` selects the output shape. The JSON payload carries the tool and command names, the mode, `total`, `processed`, `succeeded`, `skipped`, `errors` and the per-file log lines.

Text mode prints one summary line and the rule, and the command exits 1 when any file failed and 0 otherwise.

## Master Driver Use

From the Master Driver, open the utilities list and select Channel Tools. The driver passes the folder, the run mode, the start and end flags and the operation with its parameters and the sub-folder scope through `Channel_Tools.pyw`, so the child window opens on the rule the driver's card showed. A driven launch can start the run on its own, and the driver's step fails when the child reports an error.

## Troubleshooting

- **Every file was skipped as unchanged:** the chosen mono rule has nothing to do to a one-channel file, or the width is `100`. Both are skips, not errors.
- **A stereo rule refused the folder:** *Dual mono*, *phase inversion*, *mid/side* and *width* need two channels. A mono file is refused with `this rule needs a stereo file`; use a mono rule, or convert the layout first.
- **A surround file was refused:** only *Surround downmix* accepts one. Choose `downmix_bs775`, or use a rule that matches the file's layout; the line names the channel count it found.
- **The width slider stops at 400:** that is the run's maximum side gain, four times the side signal. Widen in stages, or normalise afterwards, if you need more.
- **The widened file sounds clipped:** that is what happened. The side signal pushed peaks past full scale and they were clamped, and the file's line says `clamped to full scale`. Use a smaller width, or normalise afterwards.
- **A 24-bit file came back at a different depth:** it should not, because the writer pins the source's PCM codec. Check the file's report line and the diagnostic log under `logs/` for the export parameters.
- **The file is read-only:** `.ape`, `.mpc` and `.dsf` cannot be rewritten in place and are skipped with that reason.
- **Nothing happened when Apply Channels was clicked:** the folder is empty, missing, or holds no supported audio; the window warns about a missing folder and a run over an empty folder reports zero files.

## Safety and Recovery

In place means exactly that, so run a Dry Run first and keep backups of anything irreplaceable. A mid/side encode is a working state rather than a finished file: keep the original until the decode has written it back, because encoding twice does not return the source. Use the suite's Undo Tag Edits workflow, or the batch undo, to restore the bytes a live run rewrote.

## Related Tools

- **Audio Normalizer** adjusts loudness and peaks, for level rather than channel layout.
- **Metadata Scrubber** edits tags only, and never samples.
- **Restoration** repairs de-clipping, hum and clicks, so repair before widening an image.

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
- **Undo This Run: **The Results tab has this button. It puts back the files
  this run rewrote, audio and tags alike, asks before it changes anything, and
  is greyed out when the run wrote nothing to undo.
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
