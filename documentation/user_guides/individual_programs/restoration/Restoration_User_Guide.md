---
title: Restoration (Declip) - User Guide
subtitle: Based on the current Restoration implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Restoration rebuilds the peaks a recording lost to clipping. A clipped signal is not merely loud: everything above the ceiling was cut off, so the waveform's top and bottom are **flat**, and that flat edge is what the ear hears as a gritty, smeared distortion on loud passages.

The tool finds those flat tops — against the file's own peak, so a limiter ceiling below full scale is found as readily as a 0 dBFS master — and reconstructs each one by interpolating through the clean samples either side of it. A file with nothing to repair is reported as clean and **left exactly as it is**.

The tool ships four repair modes, chosen in **Mode:**.

- **declip** (the default) rebuilds flat-topped peaks lost to a limiter or a clipped master.
- **decrackle** removes impulse clicks — the single-sample spikes of a dirty transfer, an old edit or a digital drop-out — and reports how many it found and what it left behind.
- **wowflutter** corrects slow pitch drift (wow and flutter) and reports the drift in cents before and after.
- **dereverb** removes a room's tail and reports the late/early ratio, the spectral tilt and the pre-echo it measured.

One run applies one mode by default. To apply several repairs in one order, use a stage chain: add stages in the stage list or pass `--stages`, and the run applies them in order in one undoable batch. Order matters: de-crackle before declip removes loud clicks whose peak would otherwise hide a clipped ceiling from the declipper's own-peak threshold.

## Stage chains and diagnosis

- **Stages:** the ordered stage list is empty by default, which runs the one **Mode:** stage shown by the controls. **Add Stage** appends a copy of the stage being edited as a new stage at the end of the chain. Select a stage in the list to load its mode and settings into the controls below; changing **Mode:** or a slider edits the selected stage. **Remove** deletes the selected stage and allows the list to become empty. **Up** and **Down** move the selected stage earlier or later. Each stage runs on the audio the stage before it returned, in one undoable batch.
- **Diagnose:** measures every file in the folder with the current thresholds. The scan runs on a worker thread, so the window stays responsive while it works; the confirmation question appears when the scan finishes. It reports clipping, impulsive clicks, pitch drift and reverb decay with the measured values beside each verdict, and recommends an ordered chain. Nothing is written until you start a run, and the recommended stages replace the current chain only after you answer Yes to the confirmation question. Start is refused while a scan runs, and Diagnose is refused while a run or another scan is in progress.
- **Presets:** the ordinary **Presets** row saves the repair mode, every mode's settings, the run mode and the window's stage chain. Named stage chains are not stored separately.
- **Report:** a chain of more than one stage prints `Repair: decrackle -> declip` and one settings line per stage in the report header. Each file's line lists every stage in order, and the Processing grid names the current stage as `Stage 2 of 4: declip`.

## Supported Files

The processor scans the shared Audio Suite supported-format list: MP3, FLAC, OGG, Opus, M4A, MP4, WAV, AIFF and AIF, WavPack, Speex, WMA, AAC, and the read-only Monkey's Audio, Musepack and DSF. Read-only containers are reported and skipped, because an in-place repair has to write the file back.

## System Requirements

This tool requires ffmpeg and ffprobe to be installed and on PATH. ffmpeg decodes and encodes the formats the suite reads and writes; ffprobe reads stream metadata. The suite shows a startup warning naming any missing binary and how to install it.

- Windows: winget install Gyan.FFmpeg
- macOS:   brew install ffmpeg
- Linux:   sudo apt install ffmpeg

## Quick Start

1. Open Restoration.pyw.
1. Select the folder holding the files to check.
1. Leave Dry Run selected and click BEGIN RESTORATION.
1. Read the report: `[FOUND]` marks a file that would be repaired, `[SKIP]` a file that is already clean.
1. If the found count looks right, choose Live Update, run again, and audition a repaired file against your backup.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup opens with the shared Run Controls strip — source folder, **Browse**, the **Mode** dropdown (Dry Run or Live Update), and the driver's Auto Start / Auto End / Clear Logs / Parallel display — followed by the *Include subfolders* switch and the Presets row, then this tool's flat stage editor, **Mode:** selector and six settings without group headings. The **Stages:** list box, its **Add Stage**, **Remove**, **Up**, **Down** and **Diagnose** buttons and the hint come first, then **Mode:** and each mode's settings. The settings scroll in their own column when the window is shorter than they are, and the **BEGIN RESTORATION** button sits at the bottom of the tab, so the Run Controls strip, the *Include subfolders* switch and the button stay in place at any window size.

- **Stages:** the ordered stage list, empty by default; see *Stage chains and diagnosis* above. Select a stage to edit its settings; stages run in order.
- **Mode:** `declip`, `decrackle`, `wowflutter` or `dereverb` for the selected stage. The settings of the mode not chosen for a stage are kept but ignored when that stage runs, so a preset that carries every set still runs what it says.
- **Clipping threshold:** how close to the file's own peak a sample must be to count as a clipping candidate. The default **0.98** means "within 2 % of the loudest sample in this file", which finds a ceiling the source was limited to as well as a full-scale one; it runs from **0.50** to **1.00** in steps of **0.01**. Lowering it widens the candidate search; the flat-top test below still decides what is actually repaired.
- **Max plateau width (ms):** the longest flat top the repair will attempt, from **1** to **100 ms** in whole milliseconds. The default is **50 ms**. A wider plateau is counted and reported but never invented, because it is more likely to be the waveform itself — a square wave, a synthesised pad, an edit — than a clipped peak.
- **De-crackle settings:** **Click ratio over median:** (default **4.0**, i.e. +12 dB above the local median, from **2.0** to **10.0** in steps of **0.1**) and **Max click width (ms):** (default **2.0 ms**, from **1.0** to **20.0 ms** in steps of **0.5**). Both are explained under *De-crackle* below.
- **Wow/flutter settings:** **Minimum drift (cents):** (default **3.0**, from **0.5** to **20.0** in steps of **0.5**): a file whose measured drift is below it is left untouched. Explained under *Wow and flutter* below.
- **De-reverb settings:** **Reverb time (s):** (default **0.6**, from **0.2** to **2.0** in steps of **0.1**): the room decay the repair assumes. Explained under *De-reverb* below.
- **Include subfolders:** Also reads the selected folder's sub-folders. Off (the
  default) scans the selected folder only. The choice is saved for the next run,
  and the run report's header states `Sub-folders: yes` or `Sub-folders: no`.
- **Presets:** the shared preset row saves the repair mode, every mode's settings, the run mode and the window's stage chain. The nine settings are also saved in the shared configuration store, so the window and the Master Driver card open on the values last saved by either surface.

## How Detection Works

Three rules, each of which exists to keep clean audio out of the repair:

1. **Candidates** are the samples at or above the threshold fraction of the file's own peak. A file whose peak is below about −26 dBFS is not examined at all: near-silence is flat everywhere.
1. **The plateau** is only the run of samples at the **highest** magnitude inside a candidate region. A peak that merely touches the ceiling is curved — exactly one sample sits at the top — so it yields no plateau and is left alone.
1. **Clean context** must exist on both sides: the samples immediately either side have to sit below the plateau's level. Without that, the "flat top" is simply the waveform, which is why a square wave is refused rather than rounded off.

A plateau is also rejected when the reconstruction cannot rise above it by at least a small margin (about −60 dBFS). If a repair cannot beat the original, it is not a repair.

## How the Repair Works

The flat top is rebuilt with a cubic-spline interpolation through the clean samples either side of it. A flat top **under**-estimates the true peak, so the spline's natural overshoot is the restoration: for a clipped sine it returns the arc the waveform had before the ceiling cut it.

The result is capped at full scale, so the repair cannot introduce clipping of its own, and a second pass over the repaired file finds nothing to do.

## De-crackle

A click is a sample (or a very short run) that stands far above its own neighbourhood. The detector applies three rules, each of which keeps a different piece of music out of the repair:

1. **Above the local median:** a sample must exceed the **click ratio** times the median magnitude of a 10 ms window around it, and an absolute floor, so a quiet passage is not scooped up by its own noise.
1. **Short:** the run above that threshold must be no wider than **Max click width (ms):** (2 ms). A scratch, a drop-out or a drum's body is wider, and interpolating across it would invent audio rather than rebuild a sample.
1. **Isolated:** the run must stand well above the audio on both sides of it — measured on a drum fixture at 0.8–1.2× the surrounding level (rejected) and on an injected click at 4.6× (accepted). This is what keeps a drum's attack from being sanded off.

Each detected run is rebuilt by interpolation through the clean samples either side — a cubic spline for narrow runs, a straight line for wide ones — and the result is bounded to full scale. A repair that does not reduce the impulse count is **discarded** and the input returned unchanged.

### What the report says

Every figure is measured on the audio the run wrote, not on the settings it was given:

- **Clicks** — the impulse count before and after.
- **Residual** — the **peak** left in 1 ms windows around each click's original position, in dB. The peak, not the window's total energy: over a millisecond a tone outweighs one click, so an energy figure would report the tone and hide the click.
- **Control** — the energy change everywhere *else*, in dB. A file that was merely made quieter shows up here; a repair does not.

A production line reads like `Removed clicks - 20 click(s) -> 0, residual -3.1 -> -26.0 dB (23.0 dB down), control +0.00 dB`.

### Measured behaviour

On a 1 kHz tone at 0.05 amplitude (a quiet passage) with 20 injected single-sample clicks at 0.7:

- **Impulses:** 20 before, **0** after — a **100 %** reduction.
- **Residual peak:** −3.1 dB before, −26.0 dB after — **23.0 dB** down.
- **Control region:** **+0.00 dB** (nothing outside the clicks moved).
- **A plain −6 dB gain change on the same file fails the acceptance:** the count is unchanged (0 % reduction) and the residual falls only 6 dB, so the metric cannot be passed by making the audio quieter.
- **Drum fixture** (decaying noise hits every 150 ms): no impulse detected, file returned unchanged.

## Wow and flutter

Wow (slow, once or a few times a second) and flutter (faster) are **pitch** modulation: a tape machine, a warped disc or a bad speed crystal runs slightly fast and slow, so a steady tone wanders around its true pitch. That is why the measurement is a pitch track and the repair is a time-warp, not a filter.

### What it measures

Each analysis frame's loudest bin is refined by interpolating its two neighbours in the log-magnitude spectrum, which recovers the tone's frequency to a fraction of a bin. Frames more than 40 dB below the file's loudest frame are unvoiced and dropped, so silence contributes no pitch. Every reading's deviation from the file's median pitch is taken in **cents** (`1200 × log2(f / median)`), and the **standard deviation** of those deviations is the drift figure.

### How it corrects

At each frame the ratio between the file's median pitch and the measured pitch is the read speed needed to bring that moment back to the centre pitch. The curve is smoothed over a few frames, bounded to ±10 % (about 165 cents) so one bad reading cannot lurch, and normalised to a mean of 1 before it is integrated — so the warp consumes exactly as much audio as the file holds and the **duration does not change**. Every channel is read through the same curve, so a stereo pair keeps its timing. A file whose drift is below **Minimum drift (cents):** is left untouched: there is nothing to correct, and resampling it would only cost quality.

### Measured behaviour

On 2 s of a 1 kHz tone with synthetic 0.5 Hz, 30-cent wow:

- **Pitch drift:** 21.7 cents before, **0.5 cents** after — **98 %** removed (the plan's floor is 50 %).
- **Mean pitch:** moved **+0.35 cents** (the plan allows 1 cent).
- **Duration:** **+0.00 ms** (the plan allows 1 ms).
- **A plain −6 dB gain change on the same file fails the acceptance:** it moves no pitch at all, so the drift reduction is 0 %.
- **A steady tone:** drift 0.0 cents, file returned byte-identical.

## De-reverb

A room is not a filter you can undo with its inverse; it is energy that keeps arriving after the sound that caused it. The tool therefore works on the **decay**: it estimates how much of what it hears now is the tail of what it heard earlier, and subtracts that part.

### What it measures

Attacks come from the signal's own envelope: a 2 ms frame that rises more than fourfold over the loudest of the previous 40 ms, at least a fifth of the file's peak, and at least 150 ms after the last one. Around every attack:

- **early**, 0-80 ms: the dry sound and its first reflections;
- **late**, 150-400 ms: the room's tail.

The **late/early ratio** is their energies in dB; more room means a higher (less negative) ratio. The **spectral tilt** is the slope, in dB per octave, of five octave-band energies taken from the early windows — a gain change cannot move it, but a lost low end can, which is why the plan binds it to 0.5 dB. The **pre-echo** figure is the energy in the 50 ms before every attack compared with the source's own.

### How it corrects

In the STFT domain, the energy seen 50 ms ago, decayed by the assumed reverb time, is subtracted from the energy seen now (`sqrt(1 - tail/power)`, floored at -20 dB). The 50 ms delay is what protects the dry sound: during it the estimate is still reading the silence before the attack, so the gain is 1. Afterwards the estimate follows the tail's own decay and removes almost all of it. Overlap-add rebuilds the frames, so the sample count and the duration do not change.

Two files are left byte-identical: one whose late/early ratio is already below -25 dB (there is no room to remove), and one whose late window does not decay — a sustained pad has no tail to track, only steady sound. A render that does not reduce the measured ratio is discarded as well.

### Measured behaviour

On seven dry clicks (8 ms noise bursts, 600 ms apart) convolved with a synthetic room of RT60 0.6 s:

- **Late/early ratio:** -14.0 dB before, **-31.6 dB** after — **17.6 dB** down (the plan's floor is 3 dB).
- **Spectral tilt:** moved **+0.02 dB per octave** (the plan allows 0.5).
- **Pre-echo:** **-17.2 dB** relative to the source (the plan allows +3).
- **Early level:** **-0.19 dB**, so the dry sound is where it was.
- **A dry click train** measures below -60 dB and is returned byte-identical; **a steady tone** is skipped because its late window does not decay.
- **A plain -6 dB gain change on the same fixture fails the acceptance:** the ratio is unchanged.

## Measured Behaviour (declip)

The numbers below are the acceptance measurements recorded for this version, taken on a 1 kHz reference tone whose true peak is −0.1 dBFS and which was hard-clipped to a 0.8 ceiling:

- **Harmonic distortion:** −21.38 dB before, −46.82 dB after — a **25.45 dB** improvement.
- **Peak:** −1.938 dBFS before, −0.188 dBFS after, against the original's −0.100 dBFS.
- **Clean input:** unchanged, byte for byte, in both dry and live runs.
- **A 0 dBFS ceiling** (a source with a true peak above full scale) cannot be reconstructed inside the file's own scale, so it is reported and left alone rather than clipped further.

## Dry Run and Live Update

- **Dry Run:** detects and reports. Nothing is written; a detected file is marked `[FOUND]` and Result playback stays unavailable.
- **Live Update:** exports the repaired audio to a temporary file, restores the original tags, records the pre-run file in the suite's undo history, then copies the result over the source.
- **Clean files:** a file with nothing to repair is skipped and **not rewritten**, so its bytes are untouched.
- **Depth and rate:** the source's sample rate, channel count and bit depth are preserved — a 24-bit source stays 24-bit.
- **Chains:** a chain takes the same path. A failing stage leaves the source file untouched; when every stage finishes, the whole run is one undo batch, so **Undo This Run** puts back every file the chain rewrote.
- **Undo:** each live write is reversible from **Undo This Run** and from Undo Tag Edits while the batch is still in its capped history.

## Processing and Results

![The Processing tab part-way through a run](images/processing.png)

![The Results tab after a finished run](images/results.png)



Processing shows one worker slot per logical CPU (at most eight), a progress bar, the shared processed / succeeded / skipped / error count and one line per file: `[FIXED]` for a repair, `[FOUND]` in a dry run, `[SKIP]` for a clean file, `[ERROR]` for a file that failed. During a chain, a worker slot names the stage in hand, such as `Stage 2 of 4: declip`, and the file's line quotes each stage's measured result in order.

Results reports total, repaired, skipped and errors with the elapsed time, names the run report on the `Report:` line, and offers **View Log**, **Open Folder**, **Undo This Run**, **Report Folder...** and — after a successful live run — the original/result audition pair.

## Command Line

The registered command is declip. Examples:

python -m audio_suite_shared.cli_app declip <folder> --dry\
python -m audio_suite_shared.cli_app declip <folder> --live --threshold 0.95 --max-run-ms 20\
python -m audio_suite_shared.cli_app declip <folder> --dry --mode decrackle --crackle-ratio 4.0 --crackle-max-ms 2\
python -m audio_suite_shared.cli_app declip <folder> --live --mode wowflutter --wow-drift-cents 3.0\
python -m audio_suite_shared.cli_app declip <folder> --live --mode dereverb --dereverb-rt60 0.6\
python -m audio_suite_shared.cli_app declip <folder> --dry --stages decrackle,declip\
python -m audio_suite_shared.cli_app declip <folder> --diagnose\
python -m audio_suite_shared.cli_app declip <folder> --diagnose --json\
python -m audio_suite_shared.cli_app declip <folder> --dry --json

Options include --mode (declip, decrackle, wowflutter or dereverb), --stages for an ordered comma-separated chain such as `declip,decrackle` (it overrides --mode), --diagnose to print measured recommendations without writing, --threshold and --max-run-ms for declip, --crackle-ratio and --crackle-max-ms for decrackle, --wow-drift-cents for wowflutter, --dereverb-rt60 for dereverb, the shared dry-run/live option, `--recursive`/`--no-recursive` for the
sub-folder scope and --json. A value outside its range or off its step grid is refused as a usage error rather than starting a run that cannot work: --threshold must be 0.50-1.00 in steps of 0.01, --max-run-ms a whole number from 1 to 100, --crackle-ratio 2.0-10.0 in steps of 0.1, --crackle-max-ms 1.0-20.0 in steps of 0.5, --wow-drift-cents 0.5-20.0 in steps of 0.5, and --dereverb-rt60 0.2-2.0 in steps of 0.1. An empty --stages list or an unknown stage name is refused the same way. Omitting an option uses the saved value shared with the window and the Master Driver card; a value you pass applies to that run only and is not saved. An explicit --mode without --stages ignores any saved stage chain for that run. `--diagnose` writes no file, tag or report.

## Audio Refinery and Master Driver

Restoration is available as a standalone utility tool with its own card in the Master Driver. The card uses the same ordered **Stages:** list editor, caption, hint and empty default as the window, then the same **Mode:** and six settings with the same labels, bounds and step; it passes the folder, the run mode, the repair mode, every mode's settings and the ordered stage list as `--stages` when the list is non-empty. Diagnosis is not offered in the Master Driver card because it never starts a write batch: the card carries the note "Note: Diagnose is available in the Restoration window or with audiosuite declip --diagnose." Use the window's **Diagnose** button or `audiosuite declip --diagnose`. The nine settings are saved once and shared with the window, so either surface opens on the value last saved by the other. It is not a Refinery stage in this version.

## Troubleshooting

- **Everything is clean:** that is the expected result for a file that was never clipped. The detector reports a plateau only when the waveform has a genuinely flat top.
- **A loud master is reported clean:** the ceiling may be above the threshold fraction, or the peaks may be curved rather than flat. Try a threshold of 0.95 and check the dry-run report again.
- **A square or synth-heavy track is refused:** its waveform **is** flat, so there is no clean context to interpolate through. Leaving it alone is deliberate.
- **A file with a 0 dBFS ceiling is not repaired:** the reconstruction would have to exceed full scale. Restore that one from a higher-resolution source instead.
- **The repair changed a file you liked better:** the undo history holds the pre-run copy; Undo Tag Edits restores it byte for byte. Audition before running Live Update over a whole library.
- **A click survives a de-crackle run:** it is wider than **Max click width (ms):** or quieter than the click ratio. Raise the ratio's reach by lowering it, or widen the limit for a scratch; the report's `survived the repair` line names the count it could not remove.
- **A reverberant recording is reported clean:** its late window does not decay fivefold-and-a-bit, so the mode read it as sustained sound rather than a tail. That is the intended guard; the report quotes the late/early ratio so you can see what it measured.
- **A wowed file is reported clean:** its drift is below **Minimum drift (cents):**. Lower the value only if you can hear the wobble; the report quotes the drift it measured, so you can check before running again.
- **A drum loop sounds duller after de-crackle:** that should not happen — the isolation rule rejects transients — but check the report: a `[SKIP]` line means the file was left byte-identical, and only a `[FIXED]` line means audio was written.
- **A chain gives an unexpected result:** check the stage order. The stages run top to bottom, and an earlier stage can change the peak or context the next stage measures. Use **Diagnose** or `--diagnose` to see the measured values before choosing an order.
- **Diagnose recommends a stage you did not expect:** the report shows the measured value beside each verdict. Adjust the threshold or slider that gates that mode and diagnose again; nothing is applied or written until you confirm and start a run.
- **A file errors:** check codec support, permissions, temporary disk space, and the per-file message in the Processing tab.

## Safety and Recovery

Run Dry Run first and audition representative files. Live Update replaces the source only after the temporary export succeeds, and every write is recorded for undo. Keep your own backups of masters you care about.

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
