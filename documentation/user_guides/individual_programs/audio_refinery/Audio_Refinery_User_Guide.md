---
title: Audio Refinery - User Guide
subtitle: Based on the current Audio Refinery implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Audio Refinery is a single-pass audio processing pipeline. It loads each source file once, runs the selected stages in memory, exports the result, restores the original tags, and optionally applies loudness normalisation. The final file is placed in a separate output folder or atomically replaces the source when running in place.

The window has three tabs in the order a run happens: **1. Setup**, **2. Processing**, **3. Results**. Inside Setup the controls read top to bottom: Presets, the run controls, the Include subfolders switch, the output folder, the **Best Audio** row, then the seven stage panels and the **Plugins** card in the order the pipeline runs them - Pop & Click Remover, Silence Trimmer / Fader, Noise Reduction, Parametric EQ, Dynamics, Audio Enhancer, the **Plugins** card, Audio Normaliser - and finally Reset Progress and BEGIN REFINERY. The stage panels scroll in their own column when the window is shorter than they are, so the paths, the **Best Audio** row and the two buttons stay in place at any window size. The stages run in this order: **Declick -> Trim -> Noise Reduction -> EQ -> Dynamics -> Enhance -> Normalise**. This guide follows the window in that order.

The pipeline is designed to combine several suite tools without repeatedly decoding and encoding the same file. It validates file integrity before expensive DSP work, sizes its worker slots from the CPU count (at most eight), retries transient failures, and records completed files in a hash-based registry.

## Supported Audio

The refinery discovers the shared Audio Suite audio extensions, including MP3, FLAC, OGG, M4A, Opus, and WAV. The pipeline uses pydub/FFmpeg-backed decoding and format-aware export. Files must pass existence, readability, size, container-header, decode, sample-rate, duration, and channel checks before processing.

## System Requirements

This tool requires ffmpeg and ffprobe to be installed and on PATH. ffmpeg decodes and encodes the audio formats the suite reads and writes; ffprobe reads stream metadata (duration, codec, bitrate) for analysis tools. The suite shows a startup warning naming any missing binary and how to install it. The Parametric EQ response curve needs matplotlib. When matplotlib is not installed, the panel reports that the response curve is unavailable; the EQ controls and the run still work without the curve.

- Windows: winget install Gyan.FFmpeg
- macOS:   brew install ffmpeg
- Linux:   sudo apt install ffmpeg

## Quick Start

1. Open Audio_Refinery.pyw.
1. On the Setup tab, select a source folder containing supported audio files.
1. Optionally choose an output folder; leave it blank for in-place replacement.
1. Pick a saved Preset, or use the stage selection the window opens with. On a first launch, Pop & Click Remover, Silence Trimmer / Fader, Audio Enhancer and Audio Normaliser are enabled, while Noise Reduction, Parametric EQ and Dynamics are off; after a run, the window restores the stage switches and Best Audio boxes you last saved. To clear every stage and Best Audio in one click, clear SELECT ALL.
1. Open each stage's Settings to adjust it: add Parametric EQ bands to shape the tone, or set the compressor and limiter under Dynamics.
1. Leave Mode set to Dry Run for the first pass.
1. Click BEGIN REFINERY.
1. Follow the run on the Processing tab, then review the Results tab's counters, refinery_log.txt and audition controls.
1. Switch Mode to Live Update only after confirming the intended stages and output.

## The Setup Tab

![The Setup tab on a first launch, with the Best Audio row and the scrollable stage panels in the order the pipeline runs them](images/setup.png)

The Setup tab holds everything a run needs, in the order you work through it.

### Presets

The Presets row saves, loads, and deletes the complete stage configuration, including stage toggles and stage parameters. Loading a preset restores the stage panels you see - including the Parametric EQ band table and its curve - so the window always shows the settings the next run will use.

### Run Controls

- **Source Music Directory: **Required directory containing supported audio files. The application validates the directory and checks for audio before starting.
- **Mode: **Dry Run (the default) or Live Update. Dry Run validates and decodes each file and runs the enabled stages' detection without writing anything; Live Update runs the selected stages and writes the results.
- **SELECT ALL: **Sits at the front of the Run Controls strip. Ticking it enables all seven refinery stages together, and clearing it disables them all; it shows ticked while every stage is enabled and clears itself when you untick any single stage. Clearing SELECT ALL also clears Best Audio and all six stage Auto boxes, so no Auto option stays ticked behind the cleared stages; ticking SELECT ALL again enables the seven stages but leaves Best Audio off until you tick it. The Master Driver's REFINE tab has the same checkbox in the same place.
- **Auto Start, Auto End, Clear Logs, Parallel: **These mirror the Master Driver's control strip. Run the tool standalone and Auto Start and Parallel are greyed out, while Auto End is editable but has nothing to end; Clear Logs is live and deletes only the previous `refinery_log.txt` in the output folder before a new run starts, leaving other files there untouched. When the Master Driver launches the Refinery window, these options are greyed out because that run's controls and log cleanup belong to the driver; inside the Master Driver's REFINE tab, Auto Start, Auto End and Clear Logs are live and apply to the driver's run (its Clear Logs deletes the scanned folder's `.txt` log files after the batch finishes).

### Output Folder

Optional. Blank means in-place replacement; a selected existing directory receives results with the source filenames, under the same sub-folder they came from when **Include subfolders** is ticked. The directory must already exist.

### Include Subfolders

Off by default. Ticked, the run scans every folder beneath the source folder as well as the folder itself, and each file keeps the path it was found under: `Album A/01 - Track.flac` is written to `<output folder>/Album A/01 - Track.flac`, so two albums holding tracks of the same name never overwrite each other. An in-place run needs no path handling - each file is processed where it is.

The choice is remembered for this machine, and the run report states `Sub-folders: yes` when the scan went below the source folder. The Master Driver's Refine tab shows the same switch and passes it to the run it launches.

Album mode works with **Include subfolders**: each folder found in the scan is measured as its own album, so a tree of album folders keeps each album's relative levels instead of moving the whole tree by one gain. Files sitting directly in the scanned folder count as one album of their own, shown as `.`.

### Stage Controls

The seven collapsible stage panels and the Plugins card sit below the paths, in the order the pipeline applies them. Each panel has a checkbox that enables the stage for the run, and a **Settings** expander that reveals that stage's controls. Tick a stage and open its Settings to change anything; the values you see are the values the run uses.

The stage panels and the Plugins card are collapsed until you open their **Settings**, so the tab stays as tall as the number of open panels, not the number of stages. **Reset Progress** and **BEGIN REFINERY** sit at the bottom of the tab and stay on screen with the panels closed.

At least one stage must be enabled. On a first launch the window opens with Pop & Click Remover, Silence Trimmer / Fader, Audio Enhancer and Audio Normaliser enabled, and Noise Reduction, Dynamics and Parametric EQ disabled; after a run it restores the stage switches you last saved, and the Master Driver's REFINE tab starts with every stage unchecked. Enable an optional stage when a file needs it. SELECT ALL sits at the front of the Run Controls strip in both the standalone window and the Master Driver's REFINE tab, changes all seven stage selections together, and clears Best Audio and its Auto boxes when you clear it.

### Plugins

**Plugins** hosts third-party VST3 (Windows and macOS) and Audio Unit (macOS) plugins: the bundles your DAW uses, not the suite's own Python extensions. The suite ships no plugin binaries and downloads none, so the chain is empty until you add one.

- **Safe mode** sits above the chain and bypasses every plugin in one action. Unticking it restores exactly the switches it changed, so a plugin you had already bypassed stays bypassed.
- **Add…** picks a `.vst3` or `.component` bundle and appends it. The list is the render order; **Up** and **Down** move a plugin, **Remove** takes it out, and **Bypass** leaves it in the chain without rendering it.
- **Parameters…** lists the plugin's parameters - the ones the last **Scan plugins…** read, plus any value you pinned earlier - and saves them with the chain. There is no bespoke editor per plugin: this generic list is the whole parameter surface. If no parameters are known for a plugin yet, the dialog says so; **Scan plugins…** reads the ones a metadata loader reports.
- **Scan plugins…** finds the bundles installed in the standard folders so their parameters can be listed. Scanning reads the folders; it never processes a file and never renders anything.

The chain renders in a separate worker process, one worker per file, after the EQ, Dynamics and Enhancement stages and before the file is written. A plugin that crashes, refuses to load or overruns its two-minute limit fails **that file only**: the run reports the plugin by name, skips it for the remaining files, and finishes them. When the failure names no plugin - a timeout, or a worker that died before it could say which plugin it was running - the whole chain is skipped for the rest of the run instead, which is the safe reading of the same event. The batch report then carries one caveat naming what was skipped, so a chain that stopped working is visible instead of silent. Every plugin runs with your permissions - a bundle you did not install yourself is a trust decision.

A Dry Run does not render the chain (it would write the very file the dry run exists to avoid); its report says so.

### Best Audio

**Best Audio** measures each file and lets the stages choose their own parameters, instead of using the numbers in their panels. Tick the **Best Audio** box to do that for all six stages that support it, or tick the smaller **Auto** box in a single stage's header. **Normalise** has no Auto box: its numbers are delivery decisions - a loudness target, a true-peak ceiling, album mode - and not measurements of a file, so Best Audio never touches them.

What it measures, stage by stage:

- **Pop & Click Remover** counts the clicks and narrows the repair width to the widest defect it actually found. It never widens the repair: a defect wider than the maximum you set is reported, not chased.
- **Silence Trimmer / Fader** measures the leading and trailing silence and cuts it only when the amount is worth a re-encode. It never adds fades and never moves an exact range.
- **Noise Reduction** measures which mains frequency a file carries and how many partials, and notches only those; it confirms the broadband gate is safe for the file (a floor well under the music, and a profile that would not gate the loudest stretch) rather than enabling it on a guess.
- **Parametric EQ** appends one high-pass band when the file carries real sub-bass rumble. It never edits or removes a band you drew, and it leaves a rack that already has a high-pass alone.
- **Dynamics** un-bypasses the limiter when the file's predicted peak would break the delivery ceiling. The compressor is never touched.
- **Audio Enhancer** lifts the presence and high-shelf gains by at most 2 dB each when a Custom rack has a measured high-frequency deficit. It only does this when the preset is **Custom**: with Mild, Moderate or Aggressive selected the preset is yours, and a lossy source whose top octave is missing is reported rather than boosted.

While a stage's **Auto** box is ticked, that stage's manual entries are greyed out with a caption saying why, and the values you typed stay in them. The Noise Reduction card's **Analyse noise** button stays live, because it measures and reports what the stage would decide rather than setting anything. Untick Auto and the entries come back, editable, exactly as you left them. Nothing is hidden and no switch is changed: a stage still runs only when its own checkbox is ticked, and Best Audio only decides the parameters inside it.

**Preview decisions** measures the first files in the source folder without writing anything, and names the file and the time each measurement came from. It is a report, not a run: no file is touched, no progress is recorded and no report is written.

Neither **Best Audio** nor **Preview decisions** ever changes a stage switch, a saved preset or a delivery target. Clearing SELECT ALL clears **Best Audio** and every stage **Auto** box as well, so a cleared stage set never leaves an Auto option ticked.

Decisions are taken in pipeline order, on the signal each stage will receive. When the trim decides to cut, the rest is measured on the trimmed audio - otherwise a stretch of leading silence would look like the quietest, flattest noise profile in the file and switch the gate on for a stretch that will not exist by the time the stage runs.

When a run with any Auto stage finishes, it writes `refinery_decisions.csv` beside the run's log: one row per file per stage, naming the measurement, the value, the threshold it was compared against and the parameter it produced. Skipped files appear there too, because a skipped file prints no stage lines. A run with Auto ticked nowhere writes no such file and behaves exactly as it did before.

The run report names the selection on its second line, so a finished run says whether its parameters were measured - for example `Mode: DRY RUN - BEST AUDIO: 3 of 6 stages (declick, trim, enhance)`. A run with Auto ticked on any stage also opens the Results tab with **Level match** already ticked, because the difference a measured run makes is mostly a level difference; untick it to hear the result at its own level, and a run with Best Audio off still opens it unticked.

The written file is measured again afterwards. If it misses what the run claimed - a true-peak ceiling, a loudness target, new clipping - the report says so with both numbers and the audio is left alone.

#### Pop & Click Remover

- **Execution Mode: **Default Live Update; the other choice is Dry Run. The selector is shown greyed and is display-only: the run follows the window's Mode control. The Master Driver's REFINE tab shows the same selector.
- **Click sensitivity: **Default 0.31; controls click detection. Lower values are more aggressive according to the stage model.
- **Maximum defect width: **Default 2 ms; limits the click width repaired.

#### Silence Trimmer / Fader

- **Execution Mode: **Default Live Update; the other choice is Dry Run. The selector is shown greyed and is display-only: the run follows the window's Mode control. The Master Driver's REFINE tab shows the same selector.
- **Trim by: **Silence (the default) trims detected leading and trailing silence. Exact range keeps the millisecond span you enter instead: set Start (default 0) plus either End or Duration, never both. The range is checked against each file's own length before anything is written, so a range past the end of a file fails that file with both lengths in the message.
- **Trim threshold: **Default -50 dBFS; defines silence for trimming.
- **Fades: **Optional fade-in default 500 ms and fade-out default 1000 ms after trimming.
- **Exact trim accuracy: **Without Stream copy the range is cut from the decoded audio, so it is sample-accurate to the millisecond, and the file is written once through the normal export path with its bit depth preserved. With Stream copy on, the source's own frames are copied, so nothing is re-encoded but the cut lands on the container's frame boundary: an MP3 frame is about 26 ms, and the run log reports the length the copy actually produced and how far it moved. Stream copy cannot run beside the Declick, Noise Reduction, EQ, Enhance or Normalise stage, because those need the decoded audio; the run refuses that combination before touching a file rather than quietly re-encoding and calling it a copy. It supports MP3, FLAC, M4A/MP4, OGG and Opus; other containers are refused with a message that names the container.

#### Noise Reduction

Off until you tick the stage. Two independent halves: hum removal, then a broadband engine you choose.

![The Noise Reduction panel opened to Settings, with the stage and broadband noise reduction ticked and DPDFNet selected](images/noise_reduction.png)

- **Enable Hum Removal: **removes mains hum. **Auto (detect)** is the default: the stage measures the file, decides whether the hum is **50 Hz** or **60 Hz**, finds which of its harmonics actually carry hum and how strong each is, and notches only those. That matters because the wrong frequency both misses the hum and cuts clean music - a 50 Hz recording loses bass to a 60 Hz cascade - and a fixed cascade also cuts seven silent notches a hum that carries only its first partial never needed. The per-file line and the run report state the measurement, for example `hum=on 50 Hz auto, 4 harmonics, 21 dB`, so what was found is visible. **Harmonics (1-20)** (default 8) is the highest partial the detector will look for, and **Q Factor (1-100)** (default 30) is the notch width. Choosing **50 Hz** or **60 Hz** instead turns detection off and notches the fixed cascade at that frequency up to the harmonic count, which is the override for a known-hum catalogue.
- **Enable Broadband Noise Reduction: **turns on the broadband half, using the engine selected below.
- **Engine - Spectral gate (profile): **the default. It measures a noise profile and silences everything below that floor plus a **Gate Threshold (dB)** default 3. It keeps the source's bit depth and everything above the floor, which is what a music file wants. **Auto profile (quietest, flattest stretch)** is on by default: the stage cuts each file into 100 ms frames, finds every 400 ms window within 12 dB of the quietest - anything louder is content, not a floor - trials the flattest 12 of them against the file's loudest stretch, and drops any window whose profile would take more than 1 dB out of it: a window of the loud music itself takes 23 dB out of that stretch and is always dropped. Among the windows that pass, flatness decides, because a noise floor is flat where a musical rest is tonal, and level breaks a flatness tie. That order matters when the trial finds nothing to choose between: on a file of music, a rest and hiss, the rest's profile and the hiss's profile each take 0.00 dB out of the loudest stretch, so the tie at zero falls to flatness - the hiss measures 0.85 against a tonal rest far below it - and a rest cannot become the profile just by being quiet. That matters because the first 500 ms is an intro more often than it is noise. The per-file line and the run report name the window used and what the trial measured, for example `profile=auto 12.4-12.8 s at -62 dBFS, trial 0.0 dB`, so a run that gated too much can be inspected. Untick it to keep **Noise Start (ms)** and **Noise End (ms)** - defaults 0 to 500 ms - which is the override for a file whose floor you know; the line then reads `profile=manual 0-500 ms`. A file too short to measure (under 300 ms) keeps the manual region.
- **Engine - RNNoise: **needs no profile. It is RNNoise, a small recurrent network trained on speech: it estimates speech probability every 10 milliseconds and rebuilds each frame with the noise band suppressed. **Neural Amount (%)** default 100 keeps the model's own result; a lower value blends the source back in. The model is trained on speech and attenuates tonal content, so audition it on music. Its output carries 16-bit resolution whatever the source's, so a 24-bit file is refused: use the spectral gate or DPDFNet for it, or denoise a 16-bit copy. **Allow 16-bit output (narrow a wider source)** is the explicit opt-in for when you do want that file narrowed - the run then writes a real 16-bit file rather than a wider container around 16-bit samples, and says so in the per-file line.
- **Engine - DPDFNet: **needs no profile. It is DPDFNet, a speech-trained neural denoiser that runs on CPU through ONNX Runtime. It keeps the source's sample rate, channel count, length and bit depth, and processes each channel separately so stereo stays stereo. The default 48 kHz high-resolution model is about 10.5 MB and downloads on first use. **Neural Amount (%)** default 100 keeps the model's own result; a lower value blends the source back in. It is trained on speech and attenuates tonal content, so each frequency bin is capped at 12 dB of attenuation (the package's own recommended limit): on a 20 s real music excerpt at Neural Amount 100% the output kept the same music about 12 dB quieter instead of silencing it, and a spoken test passage kept its level and shape. Lower the amount to blend more of the source back in, and audition music before a batch. Its output is float, so a 24-bit source stays 24-bit and does not need the RNNoise 16-bit opt-in. There is no separate music-trained neural engine: the spectral gate remains the default for music.

Every file's line and the run report name the broadband engine (`broadband=spectral`, `broadband=rnnoise` or `broadband=dpdfnet`) and state what the stage measured: the hum it found (`39 dB above floor`, `none detected`, or `60 Hz manual` for a fixed cascade), the overall attenuation (`Attenuated 6.0 dB`), and, for the spectral gate, how much the broadband half removed on its own (`gate=4.1 dB`) and the share of the spectrum it touched (`bins=78%`) - a lot of decibels off a few bins and a little off every bin are different repairs, and the two numbers say which happened. When a run writes a file having removed under 0.5 dB it says so: `WARNING: removed under 0.5 dB, so this run changed almost nothing`. That is a no-op and is not the same as a clean file, which produces no file and reports `No noise detected — audio already clean`.

**Analyse noise** measures the folder's first file and reports without touching it: the hum it carries (frequency, partials and level), the noise floor, and the profile region a run would choose. The numbers come from the same detectors a run uses, so setting the panel against them matches what the run would do; nothing is decoded to disk, processed or written. Use it to decide whether the stage is worth enabling, and where its profile region should sit when you untick Auto profile.

The neural engines need the optional `ml` extra: RNNoise uses `pyrnnoise`, and DPDFNet uses `dpdfnet` and downloads its 48 kHz model on first use. The first run that selects a missing engine offers to install it and then starts; a headless run without it stops once with the install instruction naming the missing package instead of failing every file. The engine choice is explicit - `spectral`, `rnnoise` or `dpdfnet` - and an unknown saved engine is refused rather than silently replaced by the spectral gate. A settings file written before the picker existed that says `neural` loads as RNNoise.

This stage runs the engine as one part of a REFINE run, so the cleaned audio goes to your output folder beside the other stages and the run report states the engine name and the attenuation it measured. For RNNoise, a source wider than 16 bits is refused before any file is processed, because the model's output carries 16 and the export would otherwise keep the source's depth. **Allow 16-bit output** is the RNNoise opt-in past that refusal: the written file is genuinely 16-bit and the stage line names what it narrowed from, `16-bit output (narrowed from a 24-bit source)`, so a downmix is a choice you made and can see rather than a silent one. DPDFNet returns float, keeps the source's bit depth, and never needs that opt-in.

#### Parametric EQ

Off until you tick the stage. Parametric EQ shapes tone with up to eight bands. It runs after Noise Reduction and before Dynamics, so it changes what the compressor hears: a boost you add here can push those frequencies over the threshold, and the compressor then turns part of it back down. Decide the tone first, then set the compressor against the shaped signal.

**The five band kinds**

| Kind | What it shapes | Gain | Q |
|---|---|---|---|
| peaking | a bell around the centre frequency: lift or cut one region and leave its neighbours alone | +/-24 dB | 0.1-18 |
| lowshelf | everything below the corner, fading in through the corner | +/-24 dB | 0.1-18 |
| highshelf | everything above the corner, fading in through the corner | +/-24 dB | 0.1-18 |
| highpass | removes what is below the corner and passes the rest | not used | fixed |
| lowpass | removes what is above the corner and passes the rest | not used | fixed |

**What frequency, gain and Q do**

- **Hz** is where the band acts: the centre of a bell, the corner of a shelf, or the point a high-pass or low-pass filter has already fallen 3 dB.
- **dB** is how far the band moves the level: negative cuts, positive boosts. It is the gain at the centre or in the shelf's flat part, not the gain everywhere.
- **Q** is how narrow the band is. It matters most on a peaking band, where a low Q spreads the change over whole octaves and a high Q confines it to a narrow slice. The table below measures a +6 dB bell at 1 kHz, one octave either side of its centre.

| Q | Gain an octave away (500 Hz and 2 kHz) |
|---|---|
| 0.5 | +3.8 dB |
| 0.7 | +2.9 dB |
| 1.0 | +1.9 dB |
| 2.0 | +0.6 dB |
| 4.0 | +0.2 dB |
| 8.0 | below +0.1 dB |

A practical reading of that: Q 0.3-0.7 shapes a whole region (the low end, overall brightness), Q 0.7-1.5 is a musical cut or lift, Q 2-4 targets a problem area such as a resonant note or a boxy cabinet, and Q 6-18 is surgical and best used to cut, because a narrow, high-gain boost rings.

Q on a shelf is not "width" in the way it is on a bell. At the default 0.707 the shelf is smooth. Raising it makes the shelf resonant: a 100 Hz lowshelf with +6 dB and Q 0.707 measures +5.6 dB at 50 Hz, +3.0 dB at the 100 Hz corner and +0.4 dB at 200 Hz, while the same shelf at Q 1.5 measures +7.2 dB at 50 Hz and -1.2 dB at 200 Hz. Leave shelves at 0.707 unless that resonant lift is what you want.

High-pass and low-pass are first-order filters, so their gain and Q sliders are disabled while one is selected: a control that cannot apply is not offered. Their slope is gentle - a 40 Hz high-pass measures -7.0 dB at 20 Hz, -3.0 dB at 40 Hz and -1.0 dB at 80 Hz, which is 6 dB per octave. Two identical high-pass bands stack to 12 dB per octave (the same 40 Hz pair measures -14.0 dB at 20 Hz and -6.0 dB at 40 Hz), which is useful when one band does not remove enough rumble.

**Adding, editing and removing a band**

Tick **Parametric EQ** and open its **Settings**:

![The Parametric EQ panel opened to Settings, with the guide's four-band example rack and its response curve](images/parametric_eq.png)

- **Kind, Hz, dB and Q:** choose the kind, set the other three with their sliders, then press **Add / Update**. Each slider prints the value it holds above the track and the range it accepts to its right; the frequency slider is logarithmic, so the low end of the spectrum is not squeezed into the first few pixels.
- **Editing a band:** selecting a row loads it back into those fields, so Add / Update replaces that band rather than adding a second copy of it, and **Remove** deletes the selected one.
- **The curve:** drawn under the table from the same filters the run applies, by measuring their impulse response, so it shows the shape the file will have. The panel writes each edit straight into the run's configuration, which is why the curve and the audio cannot disagree. The curve needs matplotlib. When matplotlib is not installed, the panel reports that the response curve is unavailable, and the rest of the stage still works.
- **Bypass:** keeps the bands in the panel and in a saved preset while leaving the signal untouched, and an empty rack does the same.

**Reading the curve**

The horizontal axis is frequency, 20 Hz to 20 kHz on a logarithmic scale; the vertical axis is dB, -24 to +24. A flat line on 0 dB is a rack that changes nothing. Because the curve is the sum of every band, overlapping bands add up: two +3 dB bells at the same frequency make +6 dB. Use it to check what a shelf really does at the edges of the spectrum, and to see a boost that is wider than you intended before you run the file.

**Starting points for common jobs**

| Aim | Band |
|---|---|
| Remove rumble and keep the low end | highpass, 30-40 Hz |
| Less mud in the lower middle | peaking, 250-400 Hz, -1.5 to -3 dB, Q 0.8-1.2 |
| Tame a harsh or sibilant top | peaking, 3-6 kHz, -1.5 to -3 dB, Q 1.5-3.0 |
| Add air without adding hiss | highshelf, 10-12 kHz, +1.5 to +2.5 dB, Q 0.707 |
| More weight in a thin recording | lowshelf, 80-120 Hz, +1.5 to +3 dB, Q 0.707 |
| A deliberate lo-fi or telephone sound | highpass at 300 Hz and lowpass at 3.4 kHz |

For an over-bright 1980s CD rip, one workable rack is a highpass at 30 Hz, a peaking cut of 2 dB at 300 Hz (Q 1.0), a peaking cut of 2.5 dB at 3.5 kHz (Q 1.5) and a highshelf lift of 2 dB at 10 kHz (Q 0.707). The same rack on the command line:

```
python -m audio_suite_shared.cli_app refine <folder> --eq-band "highpass,30" --eq-band "peaking,300,-2,1.0" --eq-band "peaking,3500,-2.5,1.5" --eq-band "highshelf,10000,2,0.707"
```

Start with cuts: a cut buys headroom for the compressor that follows, while a broad boost spends it.

**Limits, refusals and storage**

A band outside 20 Hz to 20 kHz, a gain past +/-24 dB, a Q outside 0.1 to 18, or a high-pass/low-pass band carrying a gain or a non-default Q is reported in the panel and never enters the rack, and a band at or above the file's Nyquist frequency is refused by the run rather than moved. A rack holds at most eight bands. A preset stores the stage's toggle and every band, and loading one restores the table and the curve. The stage cannot run beside Stream copy, which writes the source's own frames without decoding them.

#### Dynamics

Off by default. Tick the stage and open its Settings to set the compressor and limiter, or enable it from the command line (--stages dynamics, or any dynamics flag), a saved preset, or a Master Driver launch. Every control is a slider: its current value sits above the track and the range the stage accepts sits to its right, so a setting can never be typed outside its limits. It is a compressor followed by a true-peak limiter, and the run reports what it measured rather than what you asked for. Dynamics does not set the final loudness: the Audio Normaliser does that later when it is enabled.

![The Dynamics panel opened to Settings, with the compressor and limiter set to the control-a-spiky-mix starting point](images/dynamics.png)

**The compressor**

| Control | Default | What it does |
|---|---|---|
| Threshold | -18 dBFS | the level where reduction starts; quieter material is left alone |
| Ratio | 4.0 | how much the level above the threshold is reduced, as X:1 |
| Attack | 10 ms | how quickly reduction reaches full strength after the signal crosses the threshold |
| Release | 100 ms | how quickly it backs off again once the signal falls back |
| Makeup | 0 dB | a static gain added after compression; it is not counted as reduction |

How much comes off is predictable from the threshold and ratio. A steady tone 12 dB above the threshold is reduced by about 9 dB at 4:1 and 6 dB at 2:1 on paper; the installed compressor has a fixed soft knee, so it eases in early and measures a little less. Measured on tones:

| Tone level | Threshold | Ratio | Measured reduction |
|---|---|---|---|
| -6 dBFS | -18 dBFS | 2:1 | 5.4 dB |
| -6 dBFS | -18 dBFS | 4:1 | 8.1 dB |
| -12 dBFS | -18 dBFS | 2:1 | 2.4 dB |
| -12 dBFS | -18 dBFS | 4:1 | 3.6 dB |
| -18 dBFS | -18 dBFS | either | 0.0 dB |

A ratio of 1.0 measures no reduction at all, even with the tone 34 dB above the threshold, so 1.0 is the way to run the limiter on its own.

- **Threshold** is the control to reach for first. Lower it and more of the file is compressed; raise it towards the loud moments and only peaks are caught.
- **Ratio** decides character. 1.5-2.5 glues a performance without flattening it, 3-4 controls a mix that jumps around, and above 6 the effect is obvious and best used on a problem rather than a whole track.
- **Attack** decides what happens to the first moments of a hit. 1-10 ms holds transients down and can soften drums; 20-40 ms lets the attack through and then controls the body, which usually keeps more punch.
- **Release** decides how the level recovers. Under about 30 ms the level can pump on bass notes; 50-150 ms suits most music; very long releases keep the gain down between phrases and can make a track feel quieter over time.
- **Makeup** restores the level compression removed. Because the report measures the output, raising makeup shows up as a higher output LUFS, not as less reduction.

**The limiter**

| Control | Default | What it does |
|---|---|---|
| Ceiling | -1.0 dBTP | the true-peak level the limiter will not let the signal pass |
| Lookahead | 5 ms | how far ahead it looks for a peak, so it can turn the gain down before the peak arrives |
| Release | 100 ms | how quickly it recovers after a peak |

The limiter uses oversampled true-peak detection, so it holds inter-sample peaks that a sample-peak meter would miss, and -1.0 dBTP leaves a little room for the lossy encoders MP3 and OGG use. It only acts on what crosses the ceiling: a 0 dBFS sine through a -1.0 dBTP ceiling measures 1.0 dB of reduction and comes out at -1.0 dBTP, while a quiet track passes through untouched. Shorter lookahead catches faster peaks but can distort them; the 5 ms default is a reasonable compromise, and longer lookahead is smoother at the cost of more internal delay.

**Reading the run log**

The stage writes one line per file:

```
[Dynamics] Max 4.3 dB reduction (mean 1.4 dB), -17.6 LUFS / -1.9 dBTP
```

- **Max** is the largest reduction in any 50 ms block: the hardest the compressor and limiter worked on that file.
- **Mean** is the average over the audible blocks (blocks below -60 dBFS are skipped, because silence says nothing about ratio).
- A high max with a low mean means occasional peaks were caught, which is what a limiter does. A mean close to the max means the compressor worked almost continuously, which is what heavy compression sounds like.
- **LUFS and dBTP** describe the rendered output, measured from the audio that would be written. They are not the requested settings, and they do not include the makeup gain in the reduction figures.
- "No reduction - signal unchanged" means nothing crossed the threshold and the file was left byte-identical.

**Starting points**

| Aim | Threshold | Ratio | Attack | Release | Makeup | Ceiling |
|---|---|---|---|---|---|---|
| Gentle glue that keeps the dynamics | -22 dBFS | 2.0 | 20 ms | 200 ms | +2 dB | -1.0 dBTP |
| Control a spiky mix | -20 dBFS | 3.0 | 10 ms | 120 ms | +1 dB | -1.5 dBTP |
| Limiter only, as a peak safety net | any | 1.0 | 10 ms | 100 ms | 0 dB | -1.0 dBTP |
| Dense, loud master | -24 dBFS | 4.0 | 5 ms | 80 ms | +3 dB | -1.0 dBTP |

These are starting points, not targets: the report tells you what the file actually needed, so adjust the threshold until the mean reduction sits where you want it (roughly 1-2 dB for glue, 2-4 dB for control) and listen to the result.

**How Dynamics fits with the other stages**

- **After Parametric EQ:** the compressor reacts to the shaped signal, so an EQ boost raises the level the compressor sees. If a bass lift disappears after compression, either cut elsewhere instead of boosting, raise the threshold, or lower the ratio.
- **Before Audio Enhancer:** the enhancement presets carry their own compressor and limiter. Running both means two stages of gain reduction, so either use Dynamics with a preset whose own compression is mild (Mild, or Custom with its compressor set neutral) or leave Dynamics off and let the preset do the work. The log names each stage separately, so you can see which one moved the level.
- **Before Audio Normaliser:** normalisation runs last and sets the final loudness. With the default Playlist loudness target it measures the compressed result, so a heavily compressed track needs less gain and the final file can be quieter than the Dynamics report suggests. The report's LUFS is the level before normalisation.
- **Peaks and the ceiling:** the limiter's ceiling applies at this point in the chain. When the Audio Normaliser runs afterwards with the Playlist loudness target it enforces its own True peak target, so the final peak is that target; if the ceiling must be the last word, use the Peak target and set its True peak to the ceiling you want, or turn normalisation off.
- **Dry Run:** the compressor and limiter really run on the decoded audio and are really measured, so a Dry Run's reduction and level figures are the ones a live run would write. Nothing is written during the Dry Run.
- **Stream copy:** the stage cannot run beside Stream copy, which writes the source's own frames without decoding them.

**What Dynamics cannot do**

It can only reduce what is there. A master that was already compressed hard has no dynamics left for this stage to preserve, and no setting restores them: that needs the original recording. Use Dynamics to shape an uncompressed or lightly processed track, or to hold a ceiling, rather than to repair a squashed one.

#### Audio Enhancer

- **Preset: **Mild, Moderate, Aggressive, or Custom. Selecting Custom shows a Configure Custom DSP button that opens the stage's own non-modal editor, so the stage itself stays compact and every control is reachable; changes apply to the run as you make them. When Audio Normaliser is active, the refinery suppresses enhancement output gain so final loudness is controlled by the normaliser, and the Output Gain control is hidden because it has no effect.
- **Enhancement effects: **Relevant to the Custom preset: Reverse audio, Karaoke (centre-vocal removal with a 0.0-1.0 strength), Phaser, Flanger, and Chorus. Each is off by default, and the built-in Mild, Moderate, and Aggressive presets leave them off.

Changes in the Custom DSP editor apply immediately. Close the editor and press **BEGIN REFINERY** in the main window when you are happy with them.

#### Audio Normaliser

- **Select Mode: **Default `Normalize`; the other choices are `Dry Run` and `Lossless Normalize`. The selector is shown greyed and is display-only: the run follows the window's Mode control and the Strategy selector. The Master Driver's REFINE tab shows the same selector.
- **Target: **Playlist loudness (the default) targets integrated loudness in LUFS. Peak targets the file's true peak in dBTP instead, with one static gain, so the track keeps its own dynamics and only its level moves. Peak mode and Album loudness cannot be combined: choosing one clears the other, and the command line refuses the pair.
- **Target LUFS: **Permitted targets are -12, -14, -16, -18, and -23 LUFS; default -14.0.
- **Tolerance: **Default 0.5 LUFS; used by the normalisation stage to avoid unnecessary adjustment when loudness is already close to target.
- **True peak target: **Default -1.0 dBTP; used by the Peak target. A gain that would push the sample peak past full scale is held by the limiter instead of being clamped, and the stage reports the sample peak and the true peak it measured after the write. A file already within the tolerance is left byte-identical.
- **Strategy: **Normalise (the default) re-encodes through FFmpeg loudnorm. Lossless rewrites an MP3's global gain and re-encodes nothing; other formats fall back to the loudnorm re-encode.
- **Album loudness: **Off by default. When on, each folder in the scan is measured once as its own album, and that folder's tracks move by its single gain, so the album's relative levels survive instead of each track being pushed to the target. A sub-folder scan therefore measures every album folder separately; files loose in the scanned folder are one album of their own. A track whose peak plus that gain would exceed the True Peak ceiling is limited on its own: only that track's gain is reduced, and the run log names it. An album already within tolerance plans no gain at all and every file is left byte-identical. A Dry Run reports the planned gain per file and writes nothing. Album mode writes through the same encoders as per-file normalisation (MP3, FLAC, OGG, M4A, Opus, WavPack, Speex, WAV and AIFF), so a container with no normalise encoder is refused with the same message a per-file run gives. A lossless WAV or AIFF source keeps its own bit depth, so a 24-bit master is not reduced to 16 bits by the rewrite. Tracks already recorded in the completion registry are not rewritten, so their level will not match a freshly normalised album: use Reset Progress for a whole-album run. The run also writes a per-track table beside its own report, `refinery_album.csv`, with each track's measured loudness, true peak, the gain it was given, whether the ceiling limited it, and how far it ends from the album target; when the run measured more than one album, a **Folder** column comes first. A track more than `--album-deviation-lu` LU from that target (default 3) is named in the batch report, so an album whose one gain leaves a track behind says so instead of hiding it in the numbers. A finished run also shows the same table on the Results tab, so the numbers do not have to be opened in a spreadsheet to be read.

Loudness measurements use the shared Audio Suite probe, the same measurement path as ReplayGain Analyzer and Library Statistics QC. For the same file the three tools agree on integrated loudness, loudness range and true peak within 0.1 dB.

**A Dry Run in Peak target mode**

Peak target takes no loudness measurement. The stage reads the true peak of the audio the earlier stages produced and works out the one static gain that would reach the target, plus whether the limiter has to hold the sample peak at full scale. A Dry Run reports that plan and applies nothing:

```
    [Normalise] Would apply +6.4 dB to reach -1.0 dBTP (ceiling 0.0 dBFS)
```

Run for real, the same chain applies the gain and reports what the written file measured, which is the figure to check against the target:

```
    [Normalise] Peak-normalised from -7.5 to -1.0 dBTP (+6.50 dB); measured -0.8 dBTP true peak, -0.8 dBFS sample peak
```

The two lines agree on the plan to within a tenth of a decibel (+6.4 against +6.50 dB), because the Dry Run measures the processed audio exported as a WAV while the live run measures the encoded file it is about to write, and encoding can move a true peak slightly. The written peak, -0.8 dBTP in this run, can land a fraction above the target for the same kind of reason: the live line prints what it measured, not what was asked for. "Peak already within tolerance" in either line means no gain was planned and the file was left byte-identical.

### Reset Progress and BEGIN REFINERY

- **Reset Progress: **Clears the source folder's completion registry so every file can be processed again.
- **BEGIN REFINERY: **Starts the run with the stage selection and settings currently shown.

## How the Stages Work Together

The Refinery decodes each file once, runs the enabled stages in a fixed order on the samples in memory, and writes once. The order is not a preference you can rearrange: each stage receives what the previous stage produced, and that is what makes some combinations work and others cancel out.

1. **Integrity and load:** the file is checked and decoded, and its tags are read.
1. **Pop & Click Remover:** repairs defects on the recording before anything shapes or compresses them. A click that reaches the EQ is shaped into something else, and one that reaches the compressor triggers gain reduction on the samples after it.
1. **Silence Trimmer / Fader:** fixes the time range everything else works on, so a fade or an exact range is not measured against audio that is about to be removed.
1. **Noise Reduction:** removes hum and broadband noise before the tone and dynamics stages, so those stages shape music rather than shaping and then lifting noise.
1. **Parametric EQ:** shapes the spectrum immediately before Dynamics, so the compressor reacts to the tone you actually want.
1. **Dynamics:** compresses and limits the shaped signal, before the enhancement preset's own chain.
1. **Audio Enhancer:** applies its preset, which can include its own compression, shelves and effects, to the controlled signal.
1. **Audio Normaliser:** measures the finished audio and sets its loudness last, because every earlier stage changes the level.
1. **Export and finish:** one encode, tag restore, byte-level undo snapshot, atomic replace.

**Where EQ and Dynamics sit, and why it matters**

- **EQ before Dynamics.** The compressor reacts to level, and every EQ move changes level in its own part of the spectrum. Boosting 100 Hz by 6 dB makes the bass cross the threshold sooner, so the compressor reduces exactly the boost you just added; the track can end up no fuller, only more compressed. Cut instead of boosting where you can, and set the threshold after the EQ is settled. The reverse problem is also real: a cut reduces what the compressor sees, so it may then do less than you expected.
- **Noise Reduction before both.** Hum and hiss are level too. Shaped by EQ and lifted by makeup gain, they become more audible than they were, which is why the cleaning stage comes first.
- **Dynamics before Audio Enhancer.** The enhancement presets carry their own compressor and limiter. Running Dynamics and then an Aggressive preset is two stages of gain reduction in a row; the log names both, and the second works on an already compressed signal. Mild, or a Custom preset with its own compressor set neutral, keeps the two from fighting.
- **Normalise last.** It is the only stage that knows the final loudness. A compressed track needs less gain to reach the same target, and with the default Playlist loudness target the normaliser applies its own True peak target, so it can move the peak that the Dynamics limiter just set. Use the Peak target when a specific ceiling must survive.
- **One decode, one encode.** Every combination above still costs a single encode. Enabling two more stages changes what the encode contains, not how many times the file is written.

**An end-to-end example: an over-bright 1980s CD rip**

The track is harsh around 3 kHz, has rumble below 30 Hz, and jumps in level compared with the rest of the album:

- **Pop & Click Remover:** on, defaults.
- **Silence Trimmer / Fader:** on, threshold -50 dBFS, no fades for a track that starts immediately.
- **Noise Reduction:** off, because no hum is audible.
- **Parametric EQ:** on, with highpass 30 Hz, peaking 300 Hz -2 dB (Q 1.0), peaking 3.5 kHz -2.5 dB (Q 1.5) and highshelf 10 kHz +2 dB (Q 0.707).
- **Dynamics:** on, threshold -20 dBFS, ratio 3.0, attack 10 ms, release 120 ms, makeup +1 dB, ceiling -1.5 dBTP.
- **Audio Enhancer:** Mild, or off: the Dynamics stage already controls the level, and a second compressor would flatten the result.
- **Audio Normaliser:** on, Playlist loudness, -14 LUFS, True peak -1.0 dBTP.

A Dry Run runs every enabled stage on the decoded audio and reports what each one found, without writing. A live run writes the same information into its log as it goes. Here is the complete report of that chain, run on the suite's own 20-second mono reference track rather than an album, so the figures belong to that file - your own track's will differ:

```
Audio Refinery - Processing Log
==================================================
[DONE] blues_shuffle_152.ogg
    [DryRun] Loaded OK (RMS: -15.1 dBFS, 20000ms, 1ch)
    [Declick] No clicks found - audio already clean
    [Trim] No silence detected - original length maintained
    [EQ] Applied 4 band(s): highpass, peaking, peaking, highshelf
    [Dynamics] Max 8.9 dB reduction (mean 4.1 dB), -20.6 LUFS / -7.4 dBTP
    [Normalise] Would adjust loudness from -20.8 to -14.0 LUFS
==================================================
SUMMARY:
Total: 1  Processed: 1  Succeeded: 1  Skipped: 0  Errors: 0  Time: 1.1s
```

Read it in the order the stages ran: the load line records what was decoded, Declick and Trim say there was nothing for them to change, EQ names the four bands it applied, Dynamics reports what it measured, and Normalise says what it would do. Nothing in the folder changed - the Dry Run reports the plan, and the source file is still the only file there.

The EQ line names the rack in the order the bands were added, and the Dynamics line is the measured report described under Dynamics above. On this reference track the mean reduction came back at 4.1 dB, the top of the control range: the settings above are a starting point, not a setting to copy, and that figure is the signal to raise the threshold. If the mean comes back near 0.0 dB, the compressor never engaged, so either lower the threshold or leave the stage off.

**The same chain run for real**

Switch Mode to Live Update and the same chain writes refinery_log.txt into the output folder, with the processed file beside the source and the counters unchanged (one processed, none skipped). The report has the same shape; what changes is the stage lines that describe what happened rather than what was found, and there is no load line in a live run:

```
Audio Refinery - Processing Log
==================================================
[DONE] blues_shuffle_152.ogg
    [Declick] No clicks found - audio already clean
    [Trim] No silence detected - original length maintained
    [EQ] Applied 4 band(s): highpass, peaking, peaking, highshelf
    [Dynamics] Max 8.9 dB reduction (mean 4.1 dB), -20.6 LUFS / -7.4 dBTP
    [Normalise] Adjusted loudness from -20.8 to -14.0 LUFS for playlist consistency
==================================================
SUMMARY:
Total: 1  Processed: 1  Succeeded: 1  Skipped: 0  Errors: 0  Time: 3.7s
```

The Normalise line reads the same in both reports, and that is the point of a Dry Run: -20.8 LUFS is the level the EQ and Dynamics left behind, which is what normalisation acts on. The preview measures that processed audio, not the source, so the figure it quotes is the figure the live run uses. The source on its own measures -15.9 LUFS, several dB away from where the chain ends up, which is why a preview taken from the file would misstate both the starting level and the gain needed.

## Pipeline Stages

When enabled, stages run in this implementation order:

1. Integrity validation: checks existence, readability, file size, magic bytes, decoding, sample rate, duration, and channels.
1. Load: reads original tags and decodes the source audio.
1. Pop & Click Remover: detects and repairs clicks using sensitivity and maximum defect width.
1. Silence Trimming / Fading: removes silence using a dBFS threshold and can apply fade-in and fade-out. In Exact range mode it keeps the millisecond range you enter instead of detecting silence; with Stream copy on, the range is cut with one stream copy and no re-encode.
1. Noise Reduction: optionally removes mains hum and/or broadband noise using its noise profile and gate settings, or the selected neural engine (RNNoise or DPDFNet).
1. Parametric EQ: applies the band rack - up to eight low-shelf, high-shelf, peaking, high-pass or low-pass bands - to shape tone before any dynamics processing. A bypassed stage, or one with no bands, leaves the signal untouched. See Parametric EQ above for the band kinds, the measured Q behaviour and starting points.
1. Dynamics: applies the compressor and holds the true-peak limiter ceiling, then reports the measured maximum and mean reduction and the output's loudness and true peak. A bypassed pair leaves the signal untouched. See Dynamics above for the controls, the report and starting points.
1. Audio Enhancement: applies the Mild, Moderate, Aggressive, or Custom DSP preset; Custom adds per-effect toggles (reverse, karaoke, phaser, flanger, chorus).
1. Plugins: renders the VST3/AU chain in the plugin host's worker process, in list order, with each slot's saved state and parameter values applied. A fully bypassed chain, or one whose every plugin was skipped as unstable, leaves the signal untouched. A plugin failure fails this file and is named in the run's report and caveat.
1. Export: writes the processed audio once using format-appropriate encoding settings - only when a stage changed the audio.
1. Normalise: optionally measures loudness and applies the configured target and tolerance - either the LUFS playlist target, or a true-peak target in dBTP. When no earlier stage changed the audio, FFmpeg normalises the source directly in one pass. In album mode each scanned folder is measured once, before any file is processed, and that folder's tracks move by its single gain.
1. Finish: restores tags, records an undo snapshot of the file it replaces, and atomically replaces or creates the output file. A file no stage changed is left byte-identical and reported SKIPPED.

## Dry Run and Output Safety

In Dry Run, each valid file is loaded and the enabled stages run their detection on the decoded audio without writing anything: the click, silence, noise, EQ, dynamics, and enhancement stages report what they found, and Normalise measures the source and reports the loudness it would apply. No output is written, no temp file is left behind, and no completion record is created. Results include a DryRun stage with RMS, duration, and channel information, plus one entry per stage detection.

A live run that changes nothing is reported SKIPPED and leaves the file byte-identical: no re-encode, tag rewrite, undo snapshot, or replace. A lossy source is therefore not re-encoded just because a stage was enabled. A file that does change is written to a temporary file in the output directory, tagged, and only then atomically moved into the final output path. If a stage or export fails, the temporary file is removed and the original remains intact.

## Completion Registry

The refinery stores successful completion records in _refinery_completed.log in the source folder. Each record contains a SHA-256 hash and filename. A file is skipped only when both its name and pre-processing hash match a recorded completion, so a renamed or modified file is eligible for processing again. Only a run that wrote the file records a completion: a file left unchanged or seen in a Dry Run is not recorded, so a later run with different settings still processes it. Use Reset Progress to clear all records for the selected source folder.

## The Processing Tab

![The Processing tab part-way through a run](images/processing.png)

Processing shows one worker slot per logical CPU (at most eight), progress, and per-file DONE, SKIP, or ERROR entries. Each completed file's entry includes stage messages and metrics. The run cannot be edited from here: the stage selection is fixed when BEGIN REFINERY is pressed.

## The Results Tab

![The Results tab after a finished run](images/results.png)

Results reports processed, succeeded, skipped, errors, and elapsed time. It can compare the original and result audio when a suitable pair exists; Dry Run has no result audio to play. **View Log** opens the run report described below, **Open Folder** opens the folder the run wrote to, the `Report:` line names this run's report, **Undo This Run** puts back the audio and tags of each file a live run rewrote in place or the previous output file it replaced, and **Report Folder...** chooses where later reports go.

### Auditioning the result

**Play Original** and **Play Result** play the two halves of the last run's first file. Two switches sit beside them, and both are off until you tick them:

- **Level match** measures both files' loudness and attenuates the louder one to the quieter one, so the comparison is about the processing rather than about which file is louder. Nothing is ever boosted, so the previews cannot clip, and your own files are never rewritten - the matched versions are temporary previews. A file whose loudness cannot be measured says so in the caption instead of playing an unfair pair.
- **Blind A/B** hands the two previews over as **A** and **B** in a random order, with the buttons relabelled, so you cannot know which is the processed one while you listen. The mapping is held back until the run is over rather than printed beside the buttons.

The pair is prepared once per run: pressing Play again reuses the same previews, and a blind pair is not re-randomised between clicks.

An album run adds the album report table under the counters: one row per track with the album's measured loudness, that track's measured loudness and true peak, the gain it was given, whether the True Peak ceiling limited it, and how far it ends from the album target. The figures are the ones the run planned and applied, and they are the same rows written to refinery_album.csv, so the window and the file agree. A run that measured more than one album puts a Folder column first, so a track name shared by two albums can be told apart. The table is not shown for a run that was not in album mode, because there is no album to report and an empty table would read as a measurement that failed.

## Logs and Recovery

The pipeline writes refinery_log.txt in the resolved output directory. It includes per-file stage output - including the EQ stage's band message - and a final total, processed, succeeded, skipped, error, and time summary. This is the run report **View Log** opens. The diagnostic log that configure_logging writes in logs/ is separate, and is for troubleshooting rather than for reviewing a run.

Live writes are recorded in the suite batch undo system: the Refinery stores each file's bytes before an in-place rewrite, so undo restores its audio and tags alike. That pipeline snapshot is best-effort: an unbatched run writes without an undo entry, and a failed snapshot does not block the write. The Normalise stage runs inside the pipeline with that same best-effort snapshot; the normaliser's strict refusal and album-gain tag snapshot apply only when the normaliser's own path is called directly with snapshot recording on. Keep independent backups before in-place processing even though failures are protected by temporary output and atomic replacement.

## Command Line

The registered command is refine. Examples:

python -m audio_suite_shared.cli_app refine <folder> --dry\
python -m audio_suite_shared.cli_app refine <folder> --output <output> --stages declick,trim,enhance,normalise\
python -m audio_suite_shared.cli_app refine <folder> --stages declick,enhance --preset Mild\
python -m audio_suite_shared.cli_app refine <folder> --reduce-hum --hum-frequency 60 --json\
python -m audio_suite_shared.cli_app refine <folder> --stages trim --trim-mode exact --trim-start 12000 --trim-end 30000\
python -m audio_suite_shared.cli_app refine <folder> --stages eq --eq-band "peaking,1000,2.5,1.0" --eq-band "highpass,40"
python -m audio_suite_shared.cli_app refine <folder> --stages dynamics,normalise --comp-threshold -20 --comp-ratio 4 --limiter-ceiling -1
python -m audio_suite_shared.cli_app refine <folder> --stages declick,trim --plugin "<VST3 folder>\Vendor\Tape.vst3"
python -m audio_suite_shared.cli_app refine <folder> --plugin-state "<your home>\.audiosuite\refinery_chain.json" --no-plugins
python -m audio_suite_shared.cli_app refine <folder> --recursive --stages normalise --output <output>

CLI options cover output directory, dry run, stages, the plugin chain (--plugin, one bundle per flag and repeatable; --plugin-state, a saved chain preset from the Plugins panel; --no-plugins, which cannot be combined with either), declick sensitivity and width, trim threshold and fades, the exact trim range (--trim-mode, --trim-start, --trim-end, --trim-duration, --trim-copy/--no-trim-copy), hum and broadband reduction, enhancement preset, the parametric EQ rack (--eq-band, one "kind,freq,gain,q" band per flag, up to eight; giving one implies the eq stage), the dynamics pair (--comp-threshold, --comp-ratio, --comp-attack, --comp-release, --comp-makeup, --limiter-ceiling, --limiter-lookahead, --limiter-release; giving any of them implies the dynamics stage), the enhancement effect flags (--reverse, --karaoke/--no-karaoke, --karaoke-strength, --phaser, --flanger, --chorus), target LUFS, tolerance, true peak, LRA, the normalise strategy (--normalise-mode), the normalise target (--target-mode lufs|peak with --target-peak in dBTP), album mode (--album-mode/--no-album-mode), the album report's deviation window (--album-deviation-lu), the scan scope (--recursive/--no-recursive), and JSON output. If --output is omitted, results are written in place.

The eq stage runs after noise reduction and before dynamics and enhancement, so the preset's compressor and limiter act on the shaped, compressed signal. The dynamics stage is a compressor followed by a true-peak limiter; a bypassed pair leaves the signal untouched, and an out-of-range value is refused before any file is opened. Its band kinds are lowshelf, highshelf, peaking, highpass and lowpass; a highpass or lowpass band is first-order, so it takes no gain and no Q. A band at or above the file's Nyquist frequency is refused rather than moved, and a rack with no bands or with bypass on leaves the signal untouched.

## Master Driver Use

Audio Refinery is the Master Driver's REFINE pipeline. The driver embeds the Refinery Setup controls, passes source and output folders, and supplies inherited Auto Start, Auto End, Clear Logs, and mode values. The driver uses its own batch orchestration; the Refinery's Parallel control is not an independent pipeline switch.

## Troubleshooting

- **No audio files found: **Select a source folder containing supported files directly discoverable by the processor.
- **Integrity check failed: **The file may be empty, unreadable, malformed, undecodable, outside size/duration/sample-rate/channel limits, or have invalid container headers.
- **Channel count changed by a stage: **The run names the source's channel count and the count the enabled stages produced, and writes nothing. Disable the stage that cannot preserve the layout rather than letting it downmix in silence.
- **Files are skipped on a later run: **They match the completion registry by filename and SHA-256. Use Reset Progress when a full rerun is intended.
- **The Parametric EQ is ticked but nothing changes: **Check Bypass in the EQ panel and check that the rack holds at least one band; either one leaves the signal untouched. A band at or above the file's Nyquist frequency is refused by the stage, and the message gives the band and the limit it needed.
- **An EQ band will not enter the rack: **The panel reports the reason: the frequency must be 20 Hz to 20 kHz, the gain within +/-24 dB, the Q within 0.1 to 18, and a high-pass or low-pass band takes no gain and the default Q.
- **Dynamics reports no reduction: **Nothing crossed the threshold, or the ratio is 1.0. Lower the threshold by 3-6 dB or raise the ratio; the figures are measured, so 0.0 dB means the stage changed nothing and the file was left byte-identical.
- **The file got quieter with Dynamics on: **compression reduces level, and Makeup is the control that gives it back. If Audio Normaliser is enabled it re-levels the result afterwards, so judge the finished file rather than the Dynamics report.
- **An EQ boost stopped mattering after compression: **the compressor reacts to the shaped signal. Prefer a cut elsewhere, raise the threshold, or lower the ratio, and watch the mean reduction in the Dynamics line.
- **Peaks sit above the Dynamics ceiling in the finished file: **normalisation runs afterwards and enforces its own True peak target. Use the Peak target with the ceiling you want when the ceiling must be the final word, or turn normalisation off.
- **The Parametric EQ curve is flat although bands exist: **check Bypass. A bypassed rack keeps its bands and leaves the signal alone, and the run log says so.
- **The Normalise stage skips a container: **The stage writes MP3, FLAC, OGG, M4A, Opus, WavPack, Speex, WAV, AIFF and AIF, and keeps a lossless source's bit depth. A container with no encoder (for example MP4, WMA or AAC) is reported as a skipped file naming that reason and the formats the stage writes, the file is left untouched, and every other enabled stage still runs. Convert it to one of those formats if you want it normalised.
- **The exact trim refused the run: **Stream copy cannot share a run with a stage that decodes the audio (declick, noise reduction, eq, enhance, normalise). Turn Stream copy off to trim with a re-encode, or disable those stages. A range flag without Exact range mode is refused at the command line rather than silently ignored.
- **The stream copy is a few milliseconds longer or shorter: **That is the frame boundary, not a defect: a copy keeps whole frames, and the run log reports the measured length with the offset. Turn Stream copy off when the exact millisecond matters.
- **Output directory error: **The selected output directory must already exist and be a directory; leave it blank for in-place mode.
- **Normalisation behaves unexpectedly: **Remember that the normaliser controls final level when active, and enhancement output gain is suppressed in that case.
- **A stage fails: **Review refinery_log.txt for the stage-specific error. The original source is protected if the final replacement is not reached.

## Safety Recommendations

Run Dry Run first, prefer a separate output folder while tuning stages, and listen to the original/result audition pair. Use in-place mode only with backups. Reset the completion registry when configuration changes require already completed files to be processed again.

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
- **Undo This Run: **The Results tab has this button. It puts back the audio and
  tags of each file this live run rewrote in place, or the previous output file
  it replaced, asks before it changes anything, and is greyed out when the run
  wrote nothing to undo.
- **Closing during a run: **Closing the window asks first. Yes stops the run,
  writes its report and closes the window; No returns to the run.
- **Report Folder...: **The Results tab has this button. It picks one folder
  for later run reports. Choose No and reports stay in the music folder,
  which is where they go until a folder is chosen.
- **Window size: **The window opens at a size the screen can hold. A size saved
  on a bigger screen is cut down to fit, so the start button stays on the screen.
