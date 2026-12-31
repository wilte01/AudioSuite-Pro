---
title: Stem Separator — User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Stem Separator splits a mixed track into its component parts with Demucs, an open-source source-separation model. The default model writes vocals, drums, bass and everything else; the six-stem model adds guitar and piano, and Two-stem mode writes just the vocal and an instrumental made from everything else. Each part is written as its own file in an output folder, as WAV or FLAC at 16 or 24 bits, and the tool can also write a mix of the parts you selected.

The source files are never modified. Every run produces new files, so there is nothing to undo: keep the originals where they are and delete the output folder if a separation is not useful.

Separation is computationally expensive. A five-minute stereo track takes roughly one to two minutes on a modern CPU, and considerably less on a CUDA GPU. Demucs downloads its model weights on first use (about 80 MB, cached afterwards), so the first run of a session needs a network connection.

## Supported Files

The processor reads the shared Audio Suite supported formats, including MP3, FLAC, OGG, M4A, MP4, Opus, WAV and AIFF variants. Files are resampled to 44.1 kHz stereo before separation, because that is the shape Demucs' model accepts; a mono source is duplicated to two channels. Output is 16-bit WAV at the model's 44.1 kHz by default; choose FLAC, 24-bit depth, or the source file's own depth and sample rate when you need them.

## System Requirements

This tool requires ffmpeg and ffprobe to be installed and on PATH. ffmpeg decodes and encodes the audio formats the suite reads and writes; ffprobe reads stream metadata (duration, codec, bitrate) for analysis tools. The suite shows a startup warning naming any missing binary and how to install it.

- Windows: winget install Gyan.FFmpeg
- macOS:   brew install ffmpeg
- Linux:   sudo apt install ffmpeg

Demucs and torch are an optional dependency. The first live run that needs them offers a one-time download (about 2.5 GB); accepting it installs them where the tool can use them, checks that Demucs loads, and then continues the run by itself. A dry run never needs them. A headless run installs the suite's 'ml' extra instead (uv sync --extra ml).

The PyPI torch wheel for Windows is a CPU build. A machine with an NVIDIA card therefore still reports CPU unless a CUDA build of torch is installed; the Device line on the Setup tab states exactly what torch measured. To use the GPU, install a CUDA build of PyTorch that matches your CUDA driver version from pytorch.org into the suite's environment (from the suite root: `uv pip install --python .venv/Scripts/python.exe torch --index-url https://download.pytorch.org/whl/cu128`), then click Re-check on the Setup tab. The Device line names the CUDA device when torch reports it usable, or states the reason it stayed on CPU.

## Quick Start

1. Open Stem_Separator.pyw.
1. Select the music directory that holds the files to split.
1. Choose an output folder for the stems.
1. Choose the model: htdemucs (default, four stems), htdemucs_ft (four stems, slower and finer) or htdemucs_6s (adds guitar and piano). Tick Two stems for vocals and instrumental only, or leave the stems ticked and clear the ones you do not need.
1. Leave the format, bit depth and sample rate at their defaults (16-bit WAV at the model's 44.1 kHz), or choose FLAC, 24-bit, or the source file's own depth and rate.
1. Leave Dry Run selected and start: the report lists what would be written.
1. Switch to Live Update and start again to write the stems.
1. Open the Results tab to read the counts and the log.

## Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the source picker, the run mode and the shared run controls, and the settings in three groups. The settings scroll in their own column when the window is shorter than they are, so the run controls and the **BEGIN STEM SEPARATION** button stay in place at any window size. The same group headings, labels, required caption and three-column stem grid appear on the Master Driver card.

**Include subfolders** sits at the top of the settings. Off by default. When ticked, every supported audio file below the source folder is separated too, each keyed by its own track name.

**Output** holds the destination and the file choices, in this order:

- **Stem output folder: **Required. Each track gets its own subfolder inside it. The Browse dialog is titled **Select Stem Output Directory**. While the folder is blank, or while no stem the chosen model offers is ticked outside two-stem mode, the red required caption reads: "Required — each track gets its own subfolder here: vocals, drums, bass, other, guitar and piano. At least one stem must be ticked."
- **Format: **WAV (default, uncompressed) or FLAC (lossless compression, smaller files).
- **Bit depth: **16 (default), 24, or source to match the input file. A 24- or 32-bit integer source writes 24-bit; a floating-point source writes 32-bit float WAV or 24-bit FLAC (FLAC has no floating-point encoding); a lossy source writes 16-bit.
- **Sample rate: **model keeps the model's 44.1 kHz (default); source resamples the stems back to the input file's sample rate.

**Model and device** holds the separation model and the compute device:

- **Demucs model: **htdemucs is the default: four stems. htdemucs_ft is the fine-tuned variant: better stems, roughly four times slower because it runs one model per stem. htdemucs_6s adds guitar and piano; it is slower, and its extra stems are lower quality than the four main ones.
- **Device: **auto uses CUDA when torch reports it usable and CPU otherwise. cpu and cuda force one; forcing cuda when it is not usable stops the run with a message that says why. Re-check refreshes the device sentence below the row.

**Stems** holds the stem selection, in this order:

- **Two stems: vocals and instrumental: **Exports the vocal and an instrumental built from every non-vocal stem instead of the stem list. If that sum would exceed full scale it is scaled down so it cannot clip, and the per-file line reports the gain in dB. The stem switches below are greyed out while this is ticked.
- **Stem switches: **Vocals, drums, bass, other, guitar and piano in a fixed three-column grid: Vocals, Drums and Bass on the first row, Other, Guitar and Piano on the second. Guitar and piano belong to htdemucs_6s and are greyed out for the four-stem models. At least one must be ticked; only ticked stems are separated, which shortens a run that needs one part.
- **Also write the mix: **Writes the sum of the exported stems next to them. The mix is named mix.wav for WAV output and mix.flac for FLAC. A mix of all the stems reconstructs the original track as closely as the model can.
- **Dry Run / Live Update: **Dry Run reports the plan and writes nothing. Live Update separates and writes the stems.

All fifteen settings — Include subfolders, Stem output folder, Format, Bit depth, Sample rate, Demucs model, Device, Two stems, the six stem switches and Also write the mix — are saved once and shared with the Master Driver card. Either surface opens on the value last saved by the other, and only a user edit saves. Opening the window or starting a run saves nothing. A command-line option overrides the saved value for that run only and never saves it.

## How Separation Works

1. Discover the supported audio files in the selected directory, and in its subfolders when Include subfolders is ticked.
1. Decode the next file once, resampling it to 44.1 kHz stereo.
1. Run the Demucs model on it to produce the four stems, or six with htdemucs_6s.
1. Keep the stems you selected, or in Two-stem mode the vocal and the peak-scaled sum of every non-vocal stem, and write each one in the chosen format and bit depth at the model rate or the source rate.
1. Write the mix when a mix was requested.
1. Report the file and move on to the next one. A two-stem instrumental that was scaled to avoid clipping names its gain in the line.

Several files are separated in parallel by the shared worker pool. The model is loaded once per run and reused, so the loading cost is paid once rather than per file.

## Output Layout

Each source file writes into its own folder:

    <output>/<track>/vocals.wav\
    <output>/<track>/drums.wav\
    <output>/<track>/bass.wav\
    <output>/<track>/other.wav\
    <output>/<track>/guitar.wav      (htdemucs_6s)\
    <output>/<track>/piano.wav       (htdemucs_6s)\
    <output>/<track>/mix.wav        (only when a mix is requested)

With Two-stem mode the folder holds vocals and instrumental instead. With FLAC output every file ends in .flac, including mix.flac.

Two sources with the same name but different extensions (song.flac and song.wav) would target the same folder. The first one is separated and the second is reported as skipped, so one file never overwrites another's stems.

## Dry Run and Live Update

- **Dry Run: **Lists each file and the stems that would be written: four for the default model, six with htdemucs_6s and two with Two-stem mode. It does not load the model, download weights, probe the source or create the per-track folder, and it works without the 'ml' extra.
- **Live Update: **Separates each file and writes the stems. The source file is not touched.
- **Disk space: **Each stem is a full-length file, so a separation of a lossless album needs several times the album's size; a six-stem run writes six files per track. WAV stems are uncompressed, while FLAC is lossless and smaller.

## Processing and Results

![The Processing tab part-way through a run](images/processing.png)

![The Results tab after a finished run](images/results.png)



Processing shows the worker slots, progress, processed/separated/skipped/error counts and a line per file, such as [SEPARATED], [SKIPPED] or [ERROR]. The run log's first line names the model and the output format, depth and rate. When a two-stem instrumental was scaled to avoid clipping, its [SEPARATED] line reports the gain in dB. Results reports the files examined, how many were separated, how many stem files were written, the device used, the elapsed time and the output folder, and can open the log and the output folder.

## Command Line

The registered command is stems. Examples:

audiosuite stems <folder> --output-dir <stems> --dry\
audiosuite stems <folder> --output-dir <stems> --stems vocals,bass\
audiosuite stems <folder> --output-dir <stems> --model htdemucs_ft --mix\
audiosuite stems <folder> --output-dir <stems> --model htdemucs_6s --stems guitar,piano --format flac --bit-depth 24\
audiosuite stems <folder> --output-dir <stems> --two-stem --format flac\
audiosuite stems <folder> --output-dir <stems> --device cpu --live --json
audiosuite stems <folder> --output-dir <stems> --recursive

Options include --output-dir, --model htdemucs|htdemucs_ft|htdemucs_6s, --stems (comma-separated), --two-stem/--no-two-stem, --format wav|flac, --bit-depth source|16|24, --sample-rate model|source, --mix/--no-mix, --device auto|cpu|cuda, --recursive/--no-recursive, the shared --dry/--live option and --json. An option the command does not receive uses the saved setting shared with the window and card. For example, omitting --output-dir uses the saved Stem output folder; if neither the flag nor a saved folder gives a destination, the command stops with a clear error that names the output folder. Omitting --stems uses the saved stem selection, or every stem of the model when none is saved. An explicit option overrides the saved value for that run only and is never saved back. A live run without the 'ml' extra exits non-zero with a message naming the missing dependency.

## Master Driver Use

From the Master Driver, open UTIL and select Stem Separator. The card shows the same **Include subfolders** switch, the same **Output**, **Model and device** and **Stems** group headings, the same labels, the same required caption and the same three-column stem grid as the window, in the same order. The card's Browse dialog uses the same **Select Stem Output Directory** title. The card and the window save all fifteen settings in the same shared store, so either opens on the value last saved by the other. Guitar and piano are greyed out for the four-stem models and every stem switch is greyed out in Two-stem mode, as in the window. The driver passes the directory, mode, start/end behaviour and every setting through the launch handshake, including explicit positive or negative `--two-stem` and `--mix` switches, so a cleared card switch overrides a saved true value for that run without changing the saved value. With no output folder, or with no stem ticked outside Two-stem mode, the card shows the required caption and the step is blocked with `Stem output folder is required — choose a destination folder.`

## Troubleshooting

- **A dialog about installing Demucs: **The first live run offers the one-time download. Accept it and the run continues once the install verifies; a failed download says why, and a dry run works without it.
- **Device says CPU on a machine with a GPU: **The installed torch is a CPU build. Install a CUDA build of torch for your driver version (see System Requirements), then click Re-check on the Setup tab; the reason line names which case applies.
- **Piano or guitar was refused: **Those stems belong to the htdemucs_6s model. Choose htdemucs_6s, or export the four standard stems.
- **The instrumental is quieter than expected: **In Two-stem mode the instrumental is the sum of the other stems. When that sum would exceed full scale it is scaled down so it cannot clip, and the [SEPARATED] line reports the gain in dB.
- **No files found: **Select a directory containing supported audio files; subfolders are scanned only when Include subfolders (or --recursive) is on.
- **A file errors: **Check codec support, file permissions, free temporary disk space and the per-file log line.
- **The first run pauses: **Demucs is downloading its model weights. Later runs use the cache.
- **A track was skipped as a duplicate: **Another source with the same name already produced that output folder in the same run. Separate them in separate runs.

## Safety and Recovery

Use Dry Run first to confirm the file list and the destination, then audition the stems before deleting anything. Separated stems are never a perfect reconstruction; keep the original files, and keep a backup of anything irreplaceable.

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
