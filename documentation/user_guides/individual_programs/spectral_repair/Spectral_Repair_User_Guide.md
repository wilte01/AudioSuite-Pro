---
title: Spectral Repair - User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

Based on the current Spectral Repair implementation (FFT 2048, hop 512, Hann
window)

## Overview

![The Spectral Repair window with a sample file open: the control panel on the left, the spectrogram on the right and the status and report strip below it](images/window.png)

Spectral Repair draws an audio file's spectrogram, lets you select a region of
it, and repairs that region: lower a band (a hum, a whistle, a resonance), or
fill a hole from the material around it (a click, a cough, a chair creak). It
then writes the repaired audio back over the file, keeping its sample rate, bit
depth and tags, and records one undoable step in the shared undo log.

Unlike the Spectral Viewer, which only ever writes images, this tool rewrites
audio. It is a separate program for exactly that reason.

The tool has two front ends over one engine: the window you are reading about,
and the headless `audiosuite spectral` command, which repeats one saved
selection across a whole folder.

## Quick Start

1. Open Spectral_Repair.pyw.
1. Type a file's path, or click Open and choose one.
1. The file's spectrogram appears, with time left to right and frequency bottom
   to top.
1. Drag a rectangle over the noise you want to remove. The band and time fields
   fill themselves from the drag.
1. Choose an operation, then click Apply.
1. Read the report under the picture: it says how many cells changed, how far
   the band fell, and how much the cells around it moved.
1. Click Save to write the repair over the file.

## What You Are Looking At

- **Time axis:** seconds from the start of the file. The window opens showing
  the whole file.
- **Frequency axis:** hertz, from 0 to half the sample rate.
- **Colour:** loudness in dB relative to the loudest cell in the view. The
  scale covers 90 dB below that peak, so a quiet click on a quiet passage is
  still visible.
- **One pixel is not one frame.** A ten-minute file is tens of thousands of
  frames wide and a canvas is about a thousand pixels, so each pixel column
  shows the loudest and quietest cell it covers. A click two frames wide
  therefore stays visible instead of being averaged away.

## Making a Selection

You can select a region in either of two ways, and they describe the same
thing:

- **Drag** a rectangle on the spectrogram. Dragging in any direction works; the
  corners are sorted for you.
- **Type** the band (`LOW-HIGH` in hertz) and the time window (start and end in
  seconds) into the panel. Leave end at 0 to run to the end of the file.

Scroll the mouse wheel over the picture to zoom around the pointer, and click
Full view to return to the whole file. Zooming changes what is drawn, never the
analysis.

## The Operations

| Operation | What it does | When to use it |
| --- | --- | --- |
| Attenuate | Lowers the selected cells' level by the dB set on the Attenuation slider, keeping their phase. | Hum, whistle, a steady resonance, a nearby conversation bleeding in. |
| Heal | Fills the selected cells from the material around them. `interpolate` reads across time; `spectral` reads across frequency. | Clicks, coughs, a short burst of noise, a dropped sample. |

An attenuation must be 0 dB or less: a boost in a band is a different
operation with a different risk (clipping), and this tool does not offer it.

The panel's Attenuation and FFT size are sliders: each prints its current value
above the track and the range it accepts to its right (-60 to -1 dB, and 256 to
16384 samples). The band (`LOW-HIGH`) and the time window stay typed, because
they name a region of the file rather than choose from a fixed set of values.

The batch command also offers `replace`, which copies the selection from a
donor file of the same length and sample rate (`--source`). The window does not
offer it, because it has no donor picker; use the command for that workflow.

## The Repair Report

Every Apply prints what it measured, not a promise:

- **Cells changed:** how many time/frequency cells the operation wrote, and how
  many bins and frames they span.
- **Band in the mask:** the level inside the selection before and after the
  operation wrote it, in dB, and the difference - the attenuation you asked
  for.
- **Band in the audio:** the same band measured in the audio the edit renders,
  and the difference - what you will actually hear. It is always the smaller
  figure, and by a varying amount: the frame straddling the start of the
  selection is not edited, and the band's own leakage sits beside the cells
  that are, so an 18 dB request reads about 14.7 dB on a steady tone. Save
  repeats this figure for the file it wrote.
- **Neighbouring cells:** the level change in the ring of cells just outside
  the selection.

The last figure is the honest one. A selector that removed everything would
move the band and the neighbours together, which is what a plain volume change
looks like. A real band repair moves the band and leaves the room quiet: a
neighbour change near 0 dB is the evidence that the repair was local.

## Undo, Save and Before / After

- **Undo** and **Redo** walk the edits you have applied in this window. They do
  not touch the file: nothing is written until you click Save.
- **Before** shows the file exactly as it was opened, so you can compare it with
  the edit. Click it again (now labelled After) to return.
- **Save** writes the current document over the file. It keeps the file's
  format, sample rate, channels, bit depth and tags, and records the original
  bytes as one undoable step in the Undo Tag Edits window.
- **Undo Save** sits beside Save. It puts the file back as it was before the
  last Save, asks first, and is greyed out until you save. The restored file is
  reloaded into the window.

Saving is the only step that changes anything on disk. A failed save leaves the
file as it was and the temporary copy is removed.

## Command Line

`audiosuite spectral` repeats one saved repair across a folder. The selection
is written once and applied to every audio file; a file the selection cannot
address (too short, or a band above its Nyquist frequency) is skipped rather
than reported as an error, and is never rewritten.

| Flag | Default | Meaning |
| --- | --- | --- |
| --op NAME | attenuate | attenuate, heal or replace. |
| --band LOW-HIGH | 50-60 | The selection's frequency band, in hertz. |
| --db DB | -12 | How far attenuate lowers the band. |
| --start S | 0 | Where the selection starts. |
| --end S | 0 | Where it ends; 0 = to the end of each file. |
| --method NAME | interpolate | heal's fill direction: interpolate or spectral. |
| --source FILE | none | Donor file for replace. |
| --n-fft N | 2048 | Analysis window in samples. |
| --hop-length N | 512 | Samples between frames. |
| --dry / --live | live | --dry measures and reports; it writes nothing. |
| --json / --text | text | Machine-readable summary on stdout. |

A whole folder run is one undo batch: every file that was rewritten has its
original bytes stored first, so one revert restores the folder exactly.

Examples:

audiosuite spectral "D:\Music\Album" --band 50-60 --db -18 --dry

audiosuite spectral "D:\Music\Album" --op heal --band 900-1100 --method spectral

## Supported Formats

Every container the suite can read is accepted: WAV, AIFF, FLAC, MP3, OGG,
Opus, M4A, MP4, WavPack, Speex, WMA, AAC, Monkey's Audio, Musepack and DSF. A
read-only container (Monkey's Audio, Musepack, DSF) is skipped in a batch run,
because it cannot be written back in place.

## Log Files

Diagnostics go to `logs/spectral_repair.log`. The window's status line and
report pane carry the run itself; the log is for triage, not for reading the
result.

## Troubleshooting

- **Nothing to repair:** the window reports that the selection covers no
  cells in the file. The band lies above the file's Nyquist frequency, or the
  time window falls outside it. Widen the band or clear the time window.
- **A file is skipped in a batch run:** the saved selection addresses none of
  its cells, or its container cannot be rewritten in place. The per-file line
  in the run says which.
- **The report says the neighbours moved as much as the band:** the region you
  selected contains the only audio in that stretch, so there is nothing local
  about the change. Select a narrower band, or use Heal instead of Attenuate.
- **The file sounds different from the picture:** check Before to compare with
  the original, and Undo to step back. Nothing is written until Save.

## Quick Help

- **Quick Help: **The button opens a short help page inside the window with links to Overview, Setup, Results and Troubleshooting. It works without a word processor. Help still opens this guide.
