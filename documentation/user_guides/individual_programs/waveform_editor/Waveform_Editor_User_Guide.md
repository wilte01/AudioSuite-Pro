---
title: Waveform Editor - User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Waveform Editor edits the audio samples of a recording: it crops, deletes,
copies, pastes, fades, changes gain and peak-normalises. It reads any format the
suite decodes, and writes WAV or FLAC. Output copies go beside the source, in a
folder you choose, or over the source itself for WAV and FLAC.

This release ships the editing engine, the headless `audiosuite waveform`
command, the Master Driver card and a headless launcher. It opens no editing
window yet. The command line and the card share one edit-script grammar and the
same validation, so a script that is refused in one place is refused in the
other.

## Quick Start

Command line:

1. Run `audiosuite waveform "D:\Music\track.wav" --edit crop:5-60 --dry`.
1. Read the planned output path. Nothing has been written.
1. Run the same command without `--dry` to write
   `D:\Music\track_edited.wav`.

Master Driver:

1. Open Master_Driver.pyw and go to the UTIL tab.
1. Tick **Waveform Editor**.
1. Type the edits in the **Edits** box, for example `delete:10-12,gain:-3`.
1. Leave **Output folder** blank to write copies beside the sources, or choose
   a folder.
1. Pick the output format, or leave it at **auto**.
1. Leave **In-place** off for copies, or tick it to rewrite WAV and FLAC files
   in place.
1. Click **LAUNCH UTILITY PROCESS**.

## Edit Script Grammar

An edit script is one or more edits separated by commas. On the command line,
repeat `--edit` or use commas inside one value; the two forms can be mixed.
Every edit works on the audio left by the previous edit, so
`delete:0-5,gain:-3` reduces the level of the audio that remains after the
deletion.

Times are in seconds. `end` in the end position, or as the paste position,
means the current end of the buffer.

| Edit | Meaning |
| --- | --- |
| `crop:START-END` | Keep only the named span. |
| `delete:START-END` | Remove the named span. Removing the whole buffer is refused. |
| `copy:START-END` | Copy the named span into the clipboard for this file. |
| `paste:AT` | Insert the clipboard at `AT`; `paste:end` appends it. |
| `fade-in:START-END[:linear\|equal_power]` | Fade in over the span. The default curve is `linear`. |
| `fade-out:START-END[:linear\|equal_power]` | Fade out over the span. The default curve is `linear`. |
| `gain:DB[:START-END]` | Change gain by `DB`; with a range, only inside the range. |
| `normalise:TARGET_DB[:START-END]` | Raise or lower the peak to `TARGET_DB` dBFS; with a range, only inside the range. |

Notes on the grammar:

- **The clipboard belongs to one file.** A batch that copies and pastes uses a
  fresh clipboard for each file. `paste` fails when nothing has been copied.
- **The start is a time, not `end`.** The start must be `0` or greater, and the
  end must be later than the start.
- **Curves.** `linear` changes level evenly; `equal_power` follows a
  quarter-sine and keeps power steady when two fades overlap.
- **Gain** accepts a finite value up to 1000 dB in either direction. A gain
  that would overflow the sample range is refused.
- **Normalise** takes a target of 0 dBFS or lower. Normalising silence is
  refused.
- **Full-scale peaks.** PCM WAV and FLAC outputs clip samples to the range
  -1 to +1. A floating-point WAV keeps values above full scale.

## Command Line Options

```bash
audiosuite waveform PATH [--edit SPEC ...] [--dry|--live]
    [--output-dir DIR] [--format auto|wav|flac] [--in-place] [--json|--text]
```

- `PATH` — one audio file or a folder. A folder is scanned recursively and its
  supported files are processed in sorted order.
- `--edit SPEC` — an edit, repeatable. At least one edit is required.
- `--dry` / `--live` — validate, decode and measure without writing, or write
  the results. The default is live.
- `--output-dir DIR` — folder for output copies. The default writes copies
  beside each source.
- `--format auto|wav|flac` — output format for copies. `auto` keeps a WAV
  source as WAV, keeps a FLAC source as FLAC, and writes every other container
  as FLAC.
- `--in-place` — rewrite each WAV or FLAC source instead of making a copy.
- `--json` / `--text` — publish the run in the shared JSON schema, or print
  the text report. The default is text.

Examples:

```bash
audiosuite waveform "D:\Music\Set" --edit crop:2-90 --edit fade-out:84-90
audiosuite waveform "D:\Music\Set" --edit delete:0-2,gain:-3 --dry
audiosuite waveform "D:\Music\Set" --edit normalise:-1 --format flac --output-dir "D:\Out"
audiosuite waveform "D:\Music\Set\track.flac" --edit "fade-in:0-2:equal_power" --in-place
```

## Master Driver Card

The Waveform Editor card sits in the **Repair & Processing** group of the UTIL
tab, after Stem Separator. Its controls match the command line:

- **Edits** — the comma-separated edit script. A blank or malformed script
  marks the step Blocked with the parser's reason.
- **Output folder** — optional folder for copies. A Browse button chooses it.
- **Output format** — `auto`, `wav` or `flac`.
- **In-place** — rewrite WAV and FLAC sources. When ticked, the card refuses an
  output folder or a format other than `auto`, because in-place rewriting keeps
  the source format.
- **Guide: Overview** — opens this section of the guide.

The driver passes the folder, dry-run mode, the saved edit script and the
output options to the launcher. The step is Blocked when any of those options
is invalid.

## Output Files and Bit Depth

A copy is named `<stem>_edited.wav` or `<stem>_edited.flac` in the output
folder, or beside the source when no folder is set. An output copy replaces an
existing file with the same name.

The sample rate and channel count stay as they were. The tool keeps the bit
depth when it can:

- **WAV copies and in-place WAV writes** keep 8-bit unsigned PCM, 16-bit PCM,
  24-bit PCM, 32-bit PCM, 32-bit float or 64-bit float. Any other WAV subtype is
  written as 16-bit PCM.
- **FLAC copies and in-place FLAC writes** keep 16-bit or 24-bit PCM. Any other
  FLAC subtype is written as 16-bit PCM.
- **Other containers** are decoded through the suite's shared loader and
  written as 16-bit PCM in the chosen output format.

Copies hold audio only; tags are not copied in this release. In-place edits
replace the whole file, so tags are not carried over either. Keep a copy of a
tagged source if you need its tags after an in-place edit.

## In-Place Editing and Undo

`--in-place` (or the **In-place** tick on the card) rewrites each WAV or FLAC
source. It refuses another container, an output folder, or an explicit format.
The tool writes the edited audio to a temporary file, records an undo snapshot
of the source in the shared batch history, and then replaces the source. A
failure while writing removes the temporary file and leaves the source as it
was.

Each live in-place run is recorded as one undo batch. Restore the original
audio bytes with Undo Tag Edits or `python utilities/undo.py`. A dry run records
no batch.

## Dry Run

`--dry` validates the edit script and options, decodes every file, applies the
edits in memory and measures the result. It creates no output folder, writes no
audio, and records no undo snapshot. Each file is reported as planned, with its
intended output path.

If any file fails, the run reports the error for that file, continues with the
rest, and exits 1. A usage error, such as a bad edit or an impossible option
combination, exits 2.

## JSON Output

`--json` publishes the shared payload with these extra fields:

- `path` — the file or folder passed to the command.
- `edits` — the parsed edits, in order.
- `output_dir` — the chosen output folder, or null.
- `format` — the format choice (`auto`, `wav` or `flac`).
- `in_place` — whether in-place rewriting was requested.
- `written` — the number of files written.
- `files` — one object per file with `source`, `output`, `status` and `error`.

In a dry run, each file's status is `planned`, the files list carries the path
each copy would use, and `written` is 0.

## Troubleshooting

- **"Give at least one edit, for example crop:0-10."** Add `--edit`, or type
  an edit in the card's Edits box.
- **"Unknown edit operation".** Use one of `crop`, `delete`, `copy`, `paste`,
  `fade-in`, `fade-out`, `gain` or `normalise`.
- **"In-place rewriting cannot be combined with an output folder."** Clear the
  folder, or untick In-place to write copies.
- **"In-place rewriting keeps the source format."** Leave the format at `auto`,
  or write copies instead.
- **"In-place rewriting keeps only WAV and FLAC files."** Use copy mode for
  other containers, beside the source or in an output folder, with `--format
  flac` if needed.
- **"Why is my file still unaltered?"** Check the mode. The Master Driver's
  global Mode defaults to Dry Run, so a run measures and reports without
  writing until you choose Live Update.
- **In-place tags are gone.** The source was replaced with audio only. Restore
  the original with the undo batch, then work on a copy if you need the tags.
