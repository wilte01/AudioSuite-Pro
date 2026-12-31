---
title: Waveform Editor - User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Waveform Editor edits the audio samples of one recording: it crops, deletes,
copies, pastes, fades, changes gain and peak-normalises. It reads any format the
suite decodes, and writes WAV or FLAC. Output copies go in a folder you choose
or beside the source, or over the source itself for WAV and FLAC.

The tool has two front ends over the same editing engine: this window and the
headless `audiosuite waveform` command. The window shows each channel on a
waveform canvas, keeps up to 50 undo steps, previews the original and edited
audio side by side, and writes nothing to disk until you click **Save As...**
or **Save over original**.

The window, the command line and the Master Driver card share one edit-script
grammar, the same validation and the same saved settings. A script that is
refused in one place is refused in the other. Each surface opens on the value
the other last saved; a change saves at once, and a command-line option, launcher
flag or batch value overrides only that run.

## Quick Start

Window:

1. Open Waveform_Editor.pyw.
1. Click **Open** and choose an audio file, or type its path and click
   **Open**. A folder opens its first supported audio file.
1. Drag across the waveform to select a range, or type the start and end in
   **Selection (seconds)**.
1. Use the **Edit** buttons, or type an edit script and click **Apply script**.
1. Use **Play**, **Play from pointer** or **Play original** and
   **Play edited** to check the result. Tick **Level match** to compare at the
   quieter level.
1. Click **Save As...** to write a WAV or FLAC copy, or **Save over original**
   to replace a WAV or FLAC source. **Undo save** puts the source back while
   the window stays open.

Command line:

1. Run `audiosuite waveform "D:\Music\track.wav" --edit crop:5-60 --dry`.
1. Read the planned output path. Nothing has been written.
1. Run the same command without `--dry` to write
   `D:\Music\track_edited.wav`.

Master Driver:

1. Open Master_Driver.pyw and go to the UTIL tab.
1. Tick **Waveform Editor**.
1. Type the edits in the **Edit script:** box, for example
   `delete:10-12,gain:-3`.
1. Leave **Rewrite source files in place** off for copies, or tick it to
   rewrite WAV and FLAC files in place.
1. Leave **Output folder (optional):** blank to write copies beside the
   sources, or choose a folder.
1. Pick the **Output format:**, or leave it at **auto**.
1. Choose a source folder and click **LAUNCH UTILITY PROCESS**. The Waveform
   Editor window opens on the folder's first supported file with the saved
   script filled in.

## The Window

![The Waveform Editor window with a sample file open: the control panel on the left, both channels on the waveform canvas, and the status bar along the bottom](images/window.png)

The window has three parts: the control panel on the left, the waveform canvas
on the right, and the status bar along the bottom. **Quick Help**, **Help** and
**Glossary** sit at the bottom-right corner of the window. The **Guide:
Overview** link at the top of the panel opens this section.

The control panel holds these groups:

- **Audio file** — the path box and **Open**. A folder opens its first
  supported audio file in sorted order. Opening another file resets the
  selection, undo history and clipboard.
- **Selection (seconds)** — the start and end of the range, plus the playhead
  readout. A drag on the waveform fills both boxes.
- **Edit** — **Fade curve**, **Crop**, **Delete**, **Copy**, **Paste**, **Fade in**,
  **Fade out**, **Gain (dB)** with its **Gain** button, **Peak
  target (dBFS)** with its **Normalise** button, and the **Edit script:** box
  with **Apply script**.
- **Output** — **Rewrite source files in place**, **Output folder
  (optional):** with **Browse**, and **Output format:** (`auto`, `wav` or
  `flac`). A red caption explains a conflict, such as in-place with an output
  folder or with a format other than `auto`.
- **View and history** — **Zoom -** and **Zoom +** change the visible time span;
  **Full view** shows the whole file. **Undo** and **Redo** step through the
  edit history.
- **Playback and A/B** — **Level match original and edited**, **Play**, **Play
  from pointer**, **Play original**, **Play edited** and **Stop**, with a
  caption that shows the playback state.
- **Save** — **Save As...**, **Save over original**, **Undo save** and **Dry
  run**.

The canvas draws a min/max envelope for each channel. One drag selects a time
range; one click places the playhead. The mouse scroll wheel zooms around the
pointer. Zooming changes only the view, never the audio.

Buttons that need a file, a selection or a saved overwrite stay disabled until
they can be used. The status bar reports what happened, measurements after an
edit, and every refusal reason.

## Making a Selection

- **Drag** across the waveform from left to right, or right to left. The drag
  keeps its exact sample range even though the two entry boxes show seconds to
  three decimals.
- **Type** a start in **start** and an end in **end**. Typing replaces the drag
  selection with the typed times. Leave both blank for no selection. Leave
  **end** blank with a start filled to select to the end of the audio.
- **One click** on the canvas moves the playhead to that time.
- **Scroll** on the canvas zooms in or out around the pointer. Use **Zoom -**,
  **Zoom +** and **Full view** for the same control without the mouse.

A selection is cleared after every edit. A reversed range, a negative time, a
non-number, or a start at or past the end of the audio is refused with a
message in the status bar and no change to the audio. **Crop**, **Delete**,
**Copy**, **Fade in** and **Fade out** need a selection; **Gain** and
**Normalise** use the selection when one is set and the whole file when it is
blank.

## Edit Actions

Every action edits the in-memory audio and adds one step to the undo history.
Nothing is written to disk until you save. The audio keeps its sample rate and
channel count.

- **Crop** keeps only the selected range.
- **Delete** removes the selected range. Deleting the whole file is refused.
- **Copy** puts the selected range in the window clipboard. **Paste** inserts
  the clipboard at the selection start, or at the playhead when no selection
  is set. The clipboard belongs to the window and is cleared when another file
  opens.
- **Fade in** and **Fade out** fade the selected range to or from silence. The
  **Fade curve** list offers `linear` and `equal_power`.
- **Gain** changes the level by the number of decibels in **Gain (dB)**. A
  negative value is quieter; a positive value is louder. The level is kept in
  floating point, so a peak above 0 dBFS is allowed until a PCM save clips it.
- **Normalise** sets the peak level of the selection, or of the whole file, to
  the **Peak target (dBFS)** value. The target must be 0 dBFS or lower.
  Normalising silence is refused.
- **Apply script** runs the comma-separated script in the **Edit script:** box
  as one undo step. A script saved by the Master Driver or `--edit` is
  pre-filled in this box but is not applied until you click **Apply script**.

When an action is refused, the status bar gives the reason and the audio and
history stay unchanged.

## Playback and A/B Preview

**Play** plays the edited audio from the start. **Play from pointer** starts at
the playhead. **Stop** stops playback. Each preview is written as a temporary
16-bit PCM WAV in the system temp folder and passed to the shared playback
layer; the open audio file is never changed. The folder keeps the two most
recent preview files and removes older ones. It is removed when another file
opens and when the window closes. Any edit stops playback first.

**Play original** plays the audio as it was opened, even after more than 50
edits have trimmed the undo history. **Play edited** plays the current edited
audio. Tick **Level match original and edited** to compare the
two at the same level: the louder side is turned down to the quieter side's
RMS level and the quieter side is never boosted. If one side is silent, level
matching is skipped.

If no playback backend is available, the caption under the buttons explains
that the preview could not be played. Editing and saving still work.

## Undo and Redo

The window keeps up to 50 edit steps. **Undo** steps back one edit and
**Redo** re-applies one undone edit; the buttons are enabled only when a step
exists in that direction. A new edit after an undo drops the redo trail. Undo
and Redo change only the in-memory audio, never a saved file.

Undoing back to the audio as opened makes the document unmodified, which
disables **Save over original** again. History starts again when another file
opens.

## Saving and Undo Save

**Save As...** asks for a destination and writes a WAV or FLAC copy. The dialog
suggests `<stem>_edited.wav` or `<stem>_edited.flac`, using the Output folder
and Output format passed by the launcher when they were set. Only `.wav` and
`.flac` destinations are accepted; another extension is refused. If no
extension is typed, the suggested one is added. The source is left untouched.
A copy replaces an existing file with the same name. **Save As...** refuses the
open source path; use **Save over original** so **Undo save** can restore it.

**Save over original** replaces the open WAV or FLAC source and is enabled only
when the audio was modified. It asks for confirmation first. The edited audio
is written to a temporary file, the source's original bytes are recorded as one
undo snapshot in the shared batch history (tool `waveform_editor`, operation
`waveform_edit`), and then the source is replaced. A failure removes the
temporary file and leaves the source unchanged. Other containers are refused;
use **Save As...** for them.

**Undo save** puts the file back byte for byte as it was before the last
**Save over original** in this window and reloads it. It asks for confirmation
first. Edits made after that save are discarded when the file reloads. If the
file was locked or the restore partly failed, the status bar says the save
could not be fully undone and the **Undo save** button stays available. The
same batch also appears in Undo Tag Edits until another save replaces it.

The window forgets **Undo save** when it closes or another file opens. The
batch remains in the shared undo history, so Undo Tag Edits or
`python utilities/undo.py` can still restore the source later.

## Dry Run

**Dry run** measures the current edited audio and reports the path a copy
would use, with its duration, peak and RMS values. It writes no audio, creates
no folder and records no undo snapshot. When the launcher had In-place ticked
for a WAV or FLAC source, the plan reports the source path as an in-place
write; otherwise it reports the copy path. A Master Driver Dry Run launch or a
`--dry` launcher argument adds a Dry Run note to the status bar; the window
still writes nothing by itself.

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
  In the window, **Apply script** uses a fresh script clipboard each time and
  leaves the window's **Copy** and **Paste** clipboard alone.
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

The headless command edits files without a window:

```bash
audiosuite waveform PATH [--edit SPEC ...] [--dry|--live]
    [--output-dir DIR] [--format auto|wav|flac] [--in-place] [--json|--text]
```

- `PATH` — one audio file or a folder. A folder is scanned recursively and its
  supported files are processed in sorted order.
- `--edit SPEC` — an edit, repeatable. At least one edit is required; an
  omitted `--edit` does not read the saved script.
- `--dry` / `--live` — validate, decode and measure without writing, or write
  the results. The default is live.
- `--output-dir DIR` — folder for output copies. An omitted option uses the
  saved Output folder (optional), or writes copies beside each source when
  that is blank too.
- `--format auto|wav|flac` — output format for copies. An omitted option uses
  the saved Output format. `auto` keeps a WAV source as WAV, keeps a FLAC
  source as FLAC, and writes every other container as FLAC.
- `--in-place` / `--no-in-place` — rewrite each WAV or FLAC source instead of
  making a copy, or force copies for this run. An omitted pair uses the saved
  in-place switch. In-place cannot be combined with an output folder or an
  explicit format.
- `--json` / `--text` — publish the run in the shared JSON schema, or print
  the text report. The default is text.

A given option overrides only that run and does not change the saved value.

The launcher `Waveform_Editor.pyw` accepts the same path, `--edit`,
`--output-dir`, `--format`, `--in-place`/`--no-in-place` and `--dry`/`--live`
options, and opens the window instead of writing files:

```bash
Waveform_Editor.pyw [path] [--edit SPEC ...] [--output-dir DIR]
    [--format auto|wav|flac] [--in-place|--no-in-place] [--dry|--live]
```

- A path opens that file, or a folder's first supported audio file. With no
  arguments the window opens empty.
- The window starts with the saved Edit script, in-place switch, output folder
  and output format. A given flag overrides only its own setting for this run
  and leaves the saved value alone.
- `--edit` pre-fills the **Edit script:** box; it is applied only when you click
  **Apply script**.
- `--output-dir` and `--format` seed the **Save As...** suggestion and the
  **Dry run** plan. `--in-place`/`--no-in-place` sets the launch hint shown in
  the status bar and in the **Dry run** plan; **Save over original** always
  asks for confirmation.
- `--dry` / `--live` are the Master Driver handshake flags. A `--dry` launch
  adds a Dry Run note to the status bar. Neither makes the window write
  automatically.
- Invalid options are refused before the window opens.

Headless examples:

```bash
audiosuite waveform "D:\Music\Set" --edit crop:2-90 --edit fade-out:84-90
audiosuite waveform "D:\Music\Set" --edit delete:0-2,gain:-3 --dry
audiosuite waveform "D:\Music\Set" --edit normalise:-1 --format flac --output-dir "D:\Out"
audiosuite waveform "D:\Music\Set\track.flac" --edit "fade-in:0-2:equal_power" --in-place
```

## Master Driver Card

The Waveform Editor card sits in the **Repair & Processing** group of the UTIL
tab, after Stem Separator. Its controls are:

- **Edit script:** — the comma-separated edit script. A blank or malformed
  script marks the step Blocked with the parser's reason.
- **Rewrite source files in place** — the in-place hint for WAV and FLAC
  sources. When ticked, the card refuses an output folder or a format other
  than `auto`, because in-place rewriting keeps the source format.
- **Output folder (optional):** — optional folder for copies. A **Browse**
  button chooses it with the **Select Waveform Output Folder** dialog.
- **Output format:** — `auto`, `wav` or `flac`.
- A red caption under the options explains a conflict until it is cleared.
- A note below the options lists the controls that belong to the interactive
  window only: the edit actions, selection, fade curve, gain, peak target,
  playback and Save actions.
- **Guide: Overview** — opens this section of the guide.

The card and the window save the four settings in the same place, so either
surface opens on the value the other last saved. A card change saves at once;
opening the card or starting a run saves nothing. The card always sends all
four settings explicitly, so a cleared switch or blank folder overrides a
saved value for that run only.

When the step runs, the driver opens the Waveform Editor window with the
selected folder, the Dry Run or Live Update handshake, the edit script and the
output options. The window loads the folder's first supported audio file and
fills the **Edit script:** box. It writes nothing by itself; you apply edits and
save in the window. The step is Blocked when any option is invalid before
launch.

## Output Files and Bit Depth

A command-line copy is named `<stem>_edited.wav` or `<stem>_edited.flac` in the
output folder, or beside the source when no folder is set. The window's
**Save As...** dialog uses the same default name and lets you choose any WAV or
FLAC destination. An output copy replaces an existing file with the same name.

The sample rate and channel count stay as they were. The tool keeps the bit
depth when it can:

- **WAV copies and in-place WAV writes** keep 8-bit unsigned PCM, 16-bit PCM,
  24-bit PCM, 32-bit PCM, 32-bit float or 64-bit float. Any other WAV subtype is
  written as 16-bit PCM.
- **FLAC copies and in-place FLAC writes** keep 16-bit or 24-bit PCM. Any other
  FLAC subtype is written as 16-bit PCM.
- **Other containers** are decoded through the suite's shared loader and
  written as 16-bit PCM in the chosen output format.

Preview WAV files are always 16-bit PCM and live only in the temp folder. They
are not output files and are removed when another file opens or the window
closes.

Copies and overwrites hold audio only; tags are not copied in this release.
In-place edits replace the whole file, so tags are not carried over either.
Keep a copy of a tagged source if you need its tags after an in-place edit.

## In-Place Editing and Undo

`--in-place` in the headless command rewrites each WAV or FLAC source. The
**Save over original** button in the window does the same for the open file
after confirmation and only when it has unsaved edits.

Both write the edited audio to a temporary file, record an undo snapshot of the
source in the shared batch history, and then replace the source. A failure
while writing removes the temporary file and leaves the source as it was. The
temporary file sits beside the destination, so the replacement is atomic.

Each live in-place write is recorded as one undo batch with tool
`waveform_editor` and operation `waveform_edit`. In the window, **Undo save**
restores the last overwrite from that window; from elsewhere, use Undo Tag Edits
or `python utilities/undo.py`. A dry run records no batch.

## JSON Output

The headless `audiosuite waveform --json` command publishes the shared payload
with these extra fields:

- `path` — the file or folder passed to the command.
- `edits` — the parsed edits, in order.
- `output_dir` — the chosen output folder, or null.
- `format` — the format choice (`auto`, `wav` or `flac`).
- `in_place` — whether in-place rewriting was requested.
- `written` — the number of files written.
- `files` — one object per file with `source`, `output`, `status` and `error`.

In a dry run, each file's status is `planned`, the files list carries the path
each copy would use, and `written` is 0. The window does not write JSON.

## Quick Help

- **Quick Help:** The button opens a short help page inside the window with
  links to Overview, Setup, Results and Troubleshooting. It works without a
  word processor. **Help** opens this guide and **Glossary** opens the suite
  glossary.
- **Guide: Overview:** The link at the top of the control panel opens the
  Overview section of this guide.

## Troubleshooting

- **"Open an audio file first."** Click **Open** and choose a supported audio
  file or a folder that holds one.
- **"Could not open ..."** The file may be missing, corrupt, or in a container
  no decoder can read. The message gives the decoder's reason.
- **"Select a range first: drag on the waveform or type start and end times."**
  Drag on the canvas or fill **start** and **end** before Crop, Delete, Copy
  or a fade.
- **"Start and end must be numbers of seconds."** Remove letters or symbols
  from the selection boxes. A blank **end** means the end of the file.
- **"The clipboard is empty. Copy a range first."** Click **Copy** with a
  selection before **Paste**, or use `copy:START-END` before `paste` in a
  script.
- **"Deleting that selection would remove all the audio."** Leave at least one
  frame, or use Crop to keep the part you want.
- **"The target peak must be 0 dBFS or lower."** Lower the **Peak target
  (dBFS)** value. Normalising silence is refused for the same reason.
- **"Give at least one edit, for example crop:0-10."** Type an edit in the
  **Edit script** box, or add `--edit` to the command.
- **"Unknown edit operation".** Use one of `crop`, `delete`, `copy`, `paste`,
  `fade-in`, `fade-out`, `gain` or `normalise`.
- **"Save As writes WAV and FLAC files only."** Choose a `.wav` or `.flac`
  destination. Other containers are not written.
- **"Save over original keeps only WAV and FLAC files."** Use **Save As...**
  for another source container, choosing WAV or FLAC there.
- **Playback is silent.** The caption under the playback buttons explains a
  missing backend. Editing and saving still work; check your system playback
  device.
- **"Why did Save over original do nothing?"** The button is enabled only after
  an edit and only for WAV or FLAC sources. Pick a file and make an edit first.
- **Undo save is greyed out.** The window has no overwrite to undo, or it
  closed or opened another file since the save. Use Undo Tag Edits or
  `python utilities/undo.py` to restore the batch later.
- **"In-place rewriting cannot be combined with an output folder."** Clear the
  folder, or untick In-place to write copies.
- **"In-place rewriting keeps the source format."** Leave the format at `auto`,
  or write copies instead.
- **In-place tags are gone.** The source was replaced with audio only. Restore
  the original with the undo batch, then work on a copy if you need the tags.
- **"Why is my file still unaltered?"** Check the mode. The Master Driver's
  global Mode defaults to Dry Run, and the window never writes without a Save
  click. Use **Save As...** or **Save over original** in the window.
