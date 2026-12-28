---
title: Music Format Converter - User Guide
subtitle: Based on the current Music Format Converter implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Music Format Converter converts a directory of audio files to another format with FFmpeg. It preserves metadata and, where the target format can carry it, embedded cover art through the conversion path, supports format-specific quality controls, explicit bitrate and VBR/CBR choices where the codec allows them, can resample audio with a choice of resampler, can copy an already-compatible audio stream without re-encoding, can choose WAV bit depth, dithers bit-depth reductions with TPDF noise, and optionally applies lossless MP3 loudness gain after conversion.

The converter accepts one or more input formats in a folder. It scans the input directory before processing and offers the union of the valid output formats for the formats it finds; each file is converted from its own detected format.

## Requirements

- **FFmpeg: **Required for conversion. The GUI checks availability before starting.
- **Input directory: **Scanned recursively — every subfolder is included automatically.
- **Mixed input formats: **Supported. Each file is converted from its own format to the target, and the detected files are listed per format.
- **Output structure: **Subfolders are mirrored in the output directory, so tracks with the same filename in different subfolders stay separate.

## Supported Formats

- **Lossy: **MP3, AAC, M4A, OGG, Opus, MP4, WMA, and SPX are recognised as lossy formats.
- **Channel limit: **MP3 and SPX hold at most two channels. A 5.1 (or wider) source aimed at either is skipped with a reason instead of downmixed; FLAC, WAV and AIFF keep the layout.
- **Lossless/uncompressed: **FLAC, WAV, ALAC (M4A container), APE, AIFF, AIF, WV, MPC, and DSF are recognised as lossless input categories.
- **ALAC output: **ALAC is written inside an M4A container, so the output file is named with the .m4a extension, not .alac. ALAC and AAC-M4A share that extension, so a later run to either format replaces the earlier .m4a file with the same name.
- **Unsupported output: **APE, MPC, and DSF can be detected as input but are excluded as outputs because the converter has no supported encoder for them.
- **Conversion restrictions: **A same-format job is skipped unless it asks for a WAV bit-depth change, a sample-rate conversion or stream copy, which rewrites the audio; lossy input cannot be converted to a lossless output because quality cannot be recovered. When the output folder is the input folder, a same-format re-render or remux is written to a temporary file and swapped in atomically, so the original is only replaced by a complete file.

## System Requirements

This tool requires ffmpeg and ffprobe to be installed and on PATH. ffmpeg decodes and encodes the audio formats the suite reads and writes; ffprobe reads stream metadata (duration, codec, bitrate) for analysis tools. The suite shows a startup warning naming any missing binary and how to install it.

- Windows: winget install Gyan.FFmpeg
- macOS:   brew install ffmpeg
- Linux:   sudo apt install ffmpeg

## Quick Start

1. Open Music_Format_Converter.pyw.
1. Select an input directory containing audio files.
1. Select an output format from the formats the detected inputs allow.
1. Set Stream copy when wanted, choose quality from its menu, rate mode and an explicit bitrate for lossy output, set sample rate and bit depth on their sliders where applicable, pick a resampler when the rate changes, and choose an output folder.
1. Leave Delete Originals disabled and review the Dry Run preview first.
1. Click the conversion start button and monitor Processing.
1. Review Results and the conversion log before using deletion or a large batch.

## Setup

![The Setup tab with the sample folder selected: the run controls, presets, Output Directory, Output Format, If Output Exists, Stream copy, Quality Preset, Rate Mode and Bitrate on one row, Sample Rate, Resampler, Bit Depth, the delete-originals warning, MP3 loudness with target loudness, dither and START CONVERSION](images/setup.png)

Setup contains the input directory, output directory, output format, If Output Exists, Stream copy, quality preset, rate mode and bitrate, sample-rate slider, resampler, WAV bit-depth slider, delete originals with its warning, MP3 loudness normalisation with target loudness and dither, presets, and run controls. Changing the input folder triggers a scan and updates the detected-format label and output-format choices. All fourteen Setup settings are saved once in suite configuration and shared with the Master Driver card, so either surface opens on what the other last saved. The settings scroll in their own column when the window is shorter than they are, so the title, the presets and the run controls stay above them and the **START CONVERSION** button stays at the bottom of the tab, below the settings, at any window size. The conversion rules and supported formats in this guide are the reference for what a job does.

- **Input Directory: **The source folder to scan. The converter processes supported files in that directory.
- **Output Directory: **Optional separate destination. If blank, output defaults to the input directory.
- **Output Format: **The selected target extension. The menu excludes the detected input format, invalid lossy-to-lossless targets, and unsupported APE, MPC, and DSF output.
- **If Output Exists: **What to do when the output file already exists: Ask (the GUI default), Replace, Skip, or Rename. Ask prompts before a live run when a target exists: Yes replaces, No skips, and Cancel stops the run. Skip leaves the existing output untouched and reports the source as skipped. Rename picks the next free name (`_1`, `_2`, ...) and reports the name it wrote. The CLI and Master Driver default to replace. On the Master Driver card the list offers Replace, Skip and Rename with Replace as its default, because a batch cannot prompt; a card note says so, and the window keeps Ask as its default.
- **Stream copy (remux, no re-encode): **Off by default. When ticked, the audio bitstream is copied unchanged with no encoder and no filter, so the decoded audio is bit-identical to the source. It is allowed only when the source codec already fits the target: MP3 to MP3, AAC to AAC/M4A/MP4, ALAC to M4A/MP4, FLAC to FLAC, Vorbis to OGG, Opus to Opus, WMA to WMA, WavPack to WV, Speex to SPX, and PCM to WAV or AIFF. Any other pair is skipped with a reason. A copied run reports `[COPIED]` and `Stream copy (no encode)` instead of a conversion. Stream copy cannot change the sample rate, WAV bit depth, bitrate or rate mode.
- **Quality Preset: **Format-specific codec quality or bitrate selection.
- **Rate Mode and Bitrate (kbps): **Rate Mode chooses Auto, VBR or CBR where the codec supports it. Bitrate (kbps) sets an explicit bitrate for lossy output and overrides the quality preset; leave it blank to use the preset. The two controls sit on one row in the window and on the Master Driver card. A request the codec cannot honour is refused with a named message before the run starts.
- **Sample Rate: **A slider that snaps to Keep source or one of the supported rates: 44100, 48000, 88200, 96000, 176400, or 192000 Hz. SPX output accepts only Keep source: libspeex accepts only 8, 16 or 32 kHz, so FFmpeg chooses a supported rate and any explicit rate is refused. The rate it currently holds is shown above the track and the accepted rates to its right.
- **Resampler: **Chooses SoXR (the default) or SWR whenever a sample-rate conversion runs, and the chosen engine appears in the FFmpeg resampler filter chain.
- **Bit Depth: **A slider that snaps to Auto, 16, 24, 32, or float, with source-preserving behaviour where supported. It is disabled unless WAV is the output format. Selecting WAV as the output for a WAV folder re-renders at the chosen depth (or keeps the source depth when Auto is left in place). When you choose a format that does not store a selectable bit depth, the slider is disabled, a chosen depth resets to Auto, and the same amber caption appears in the window and on the card naming the format and the reset.
- **Delete original files after successful conversion: **Deletes the source only after a successful converted output exists, with confirmation in the GUI. A red warning under the switch on both surfaces says the original files will be permanently deleted.
- **Normalize MP3 output to target loudness: **Optionally measures the converted MP3 and applies lossless track gain toward the target LUFS, default -16 LUFS.
- **Target Loudness (LUFS): **A slider from -40 to -5 LUFS in 0.5 steps, default -16 LUFS, with its current value above the track and the accepted range to the right.
- **Apply TPDF dither when reducing bit depth: **On by default. Applies triangular-PDF dither whenever the output depth is lower than the source, for WAV and AIFF alike. This removes the tonal quantization distortion that a bare depth reduction produces; leave it on unless you specifically need bit-identical legacy output.
- **Resampling: **Whenever a sample rate other than Source is chosen, the conversion uses the selected resampler for a steep, alias-free anti-alias filter.

## Quality Options

Higher quality presets give better quality and larger files.

- **MP3: **VBR V0 (highest), VBR V2 (high), CBR 192 kbps (medium), or CBR 128 kbps (low).
- **AAC: **AAC at 320, 256, 192 or 128 kbps (same tiers as M4A).
- **FLAC: **Always compression level 8; no quality tiers apply.
- **WV (WavPack): **Always lossless; no quality tiers apply.
- **OGG: **Vorbis quality 10, 8, 6 or 4.
- **M4A: **AAC at 320, 256, 192 or 128 kbps.
- **MP4: **AAC at 320, 256, 192 or 128 kbps (same tiers as M4A).
- **Opus: **256, 192, 128 or 96 kbps.
- **ALAC: **Always lossless; no quality tiers apply. Output is an M4A-container file.
- **AIFF / AIF: **24-bit PCM at highest/high, 16-bit PCM at medium or low. Because the quality preset alone selects the depth, the dither option applies to the 16-bit tiers as well.
- **WMA: **320, 256, 192 or 128 kbps.
- **SPX (Speex): **Speex quality 8, the codec's top tier (a single fixed tier).

Explicit bitrate and rate mode are checked against what each codec actually honours:

- **MP3: **VBR tiers V0/V2/V4/V6 and CBR tiers 320/256/192/128 kbps; explicit bitrate 32 to 320 kbps with CBR or Auto.
- **AAC, M4A and MP4: **VBR quality 2/1.5/1/0.5 and CBR tiers 320/256/192/128 kbps; explicit bitrate 32 to 512 kbps with CBR or Auto.
- **OGG (Vorbis): **VBR quality 10/8/6/4 only. CBR and explicit bitrate are refused because libvorbis ignores a target bitrate.
- **Opus: **VBR (default) and CBR at 256/192/128/96 kbps; explicit bitrate 16 to 510 kbps. Opus is the only codec that accepts an explicit bitrate together with VBR.
- **WMA: **CBR only at 320/256/192/128 kbps; explicit bitrate 32 to 512 kbps. VBR is refused.
- **SPX: **VBR quality 8 only. CBR and explicit bitrate are refused. An explicit sample rate is refused too: SPX accepts only 8, 16 or 32 kHz, so leave Sample Rate on Keep source and let FFmpeg choose the rate.
- **Lossless targets: **FLAC, WAV, AIFF/AIF, ALAC and WV refuse an explicit bitrate and any explicit VBR or CBR choice.
- **Mixed pairs: **An explicit bitrate with VBR is refused for every codec except Opus; choose CBR or Auto instead. A bitrate outside the codec's range is refused with the range named.

## Artwork and Tags

Embedded cover art is kept when the target format can carry it: an attached picture is copied into MP3, M4A, MP4, ALAC, FLAC and WMA output. WAV, AIFF/AIF, OGG, Opus, SPX, AAC and WavPack cannot take an attached picture stream through FFmpeg, so the audio converts normally and the picture is dropped instead of failing the file. Real video streams and subtitle tracks are dropped for every target. Standard tags travel with `-map_metadata 0`. MP3, FLAC, OGG, Opus and WMA outputs keep custom tags through FFmpeg; M4A and MP4 outputs also keep custom tags, which are restored after the encode as iTunes freeform atoms because FFmpeg's MP4 muxer drops unknown fields. In a stream copy the codec bitstream is unchanged and the report says copy, not encode.

## Conversion Behaviour

1. Discover supported files in the input directory.
1. Validate that input and output formats are compatible, and refuse any bitrate, rate mode, sample rate, resampler or stream-copy pair the codec cannot honour.
1. Resolve the output name with the If Output Exists rule (replace, skip or the next free `_1`, `_2` name).
1. Build FFmpeg parameters for the selected format, quality, explicit bitrate, rate mode, sample rate, bit depth and resampler.
1. Apply the dither and resampler filter: TPDF dither on a depth reduction, and the selected resampler (SoXR or SWR) on any sample-rate conversion. A stream copy adds no filter.
1. Convert each file with retry handling and write the output filename with the target extension; a stream copy passes the audio bitstream through unchanged.
1. Preserve metadata, keep embedded cover art in the formats that can hold it, drop other video and subtitle streams, and restore MP4 custom tags the muxer would drop.
1. Optionally measure and losslessly adjust MP3 output toward the target LUFS.
1. Optionally delete the original after output success and record the deletion snapshot.

## Dry Run and Live Update

- **Dry Run: **Simulates each valid conversion, estimates input/output size, reports deletion, stream-copy and MP3-normalisation actions, previews the name a rename rule would use and reports files a skip rule would leave alone, and writes no audio files or directories.
- **Live Update: **Runs FFmpeg conversion and writes outputs to the destination or input directory.
- **Skipped: **Same-format jobs that request neither a bit depth nor a sample rate, lossy-to-lossless conversions, unsupported output targets, and configured recovery skips are reported as skipped.
- **Errors: **FFmpeg failures, timeouts, permissions, and unexpected failures are reported as errors.
- **Undo: **Original deletion is recorded in the suite file-delete undo context; conversion itself does not alter the source unless Delete Originals is enabled.

## Processing and Results

![The Processing tab during a run: the status line, progress bar, counters, per-file status lines and the Stop button](images/processing.png)

![The Results tab after a finished run: the completion heading, elapsed time, summary, report path and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

Processing shows one worker slot per logical CPU (at most eight), progress, converted/skipped/error counts, and per-file status lines. Results reports totals, the elapsed time and the report path. Converted lines include source and output sizes, optional loudness-gain status, and original-deletion status. The Results tab also carries Undo This Run and Report Folder... beside View Log and Open Folder.

## Logs

The converter writes its processing log in the resolved output directory. The header records the Output Format, Quality Preset, Bitrate, Rate Mode, Resampler, Stream Copy, Overwrite, Sample Rate, Bit Depth, Directories, Delete Originals and Dither (TPDF). The per-file entries contain conversion or copy status, format transition, size information, skipped reasons, errors, and summary counts. A copied file is reported as `[COPIED]` with `Stream copy (no encode)`; an encode stays `[CONVERTED]`.

## Command Line

The registered command is convert. Examples:

python -m audio_suite_shared.cli_app convert <folder> --format flac --dry\
python -m audio_suite_shared.cli_app convert <folder> --format mp3 --quality highest --output-dir <out>\
python -m audio_suite_shared.cli_app convert <folder> --format mp3 --normalize-mp3 --target-lufs -16\
python -m audio_suite_shared.cli_app convert <folder> --format m4a --delete-originals --live --json\
python -m audio_suite_shared.cli_app convert <folder> --format wav --bit-depth 16 --no-dither\
python -m audio_suite_shared.cli_app convert <folder> --format mp3 --bitrate 192 --rate-mode cbr\
python -m audio_suite_shared.cli_app convert <folder> --format flac --sample-rate 96000 --resampler swr\
python -m audio_suite_shared.cli_app convert <folder> --format mp3 --copy --overwrite rename

CLI options include --format, --quality, --bitrate, --rate-mode, --resampler, --copy/--no-copy, --overwrite, --sample-rate, --bit-depth, --output-dir, --dither/--no-dither, --normalize-mp3, --target-lufs, --delete-originals/--keep-originals, --dry/--live, --preset, and --json. `--format` defaults to `mp3`, the same default as the window and card. `--target-lufs` accepts -40 to -5 LUFS in 0.5 steps. A CLI flag overrides the saved value for that run without changing it; omitting a flag keeps the value last saved. Saved presets can supply output, quality and encoding settings; a preset's Ask overwrite value, like a saved Ask passed to the command, becomes Replace for a CLI run because the CLI has no prompt.

## Master Driver Use

From the Master Driver, open UTIL and select Music Format Converter. The card detects input formats from the shared directory, passes the shared mode and orchestration state, and launches the converter workflow. The card rows match the window's labels and order: `Output Directory:`, `Output Format:`, `If Output Exists:`, `Stream copy (remux, no re-encode)`, `Quality Preset:`, `Rate Mode:` and `Bitrate (kbps):` on one row, `Sample Rate:`, `Resampler:`, `Bit Depth:`, `Delete original files after successful conversion` with the same red warning, `Normalize MP3 output to target loudness`, `Target Loudness (LUFS):` and `Apply TPDF dither when reducing bit depth`. If Output Exists on the card offers Replace, Skip and Rename and defaults to Replace because a batch cannot prompt, while the window offers Ask by default, and a card note says so. Bit Depth is greyed out unless the chosen format carries one, and the card resets it to auto with the same amber caption as the window when the format changes. All fourteen settings are saved once and shared with the window, so either surface opens on what the other last saved; a saved Ask opens as Replace on the card while the window keeps Ask. If the card's encoding options cannot work together (for example an explicit bitrate for OGG, VBR for WMA, or a sample rate for SPX), the step blocks with the reason before a window opens.

## Troubleshooting

- **No output format available: **The input may have no supported files, may contain only APE, MPC, or DSF files, or every valid output may be prohibited by conversion rules.
- **Some files skipped in a mixed run: **Files already in the target format, and lossy files targeted at a lossless format, are skipped per file — the rest still convert.
- **Two sources produced the same output name: **When two files in one folder share a stem but differ in extension (for example song.flac and song.wav both targeting song.mp3), with Replace or Skip only the first is converted and the other is reported as skipped rather than overwriting the first output. With Rename the second gets the next free `_1` name instead.
- **FFmpeg required: **Install FFmpeg and ensure the application can find it before starting.
- **Conversion skipped: **Check whether the input and output are the same format without a bit-depth or sample-rate change, or whether a lossy-to-lossless conversion was requested.
- **Originals were not deleted: **Deletion occurs only after output success and may fail separately; review the status and log.
- **MP3 normalisation failed: **Conversion can still succeed while gain status reports measurement or gain failure. Review the log and output file.
- **A bitrate, rate mode, sample rate or resampler was refused: **The message names the codec and what it accepts. OGG and SPX take no explicit bitrate or CBR; WMA takes no VBR; explicit bitrate with VBR is Opus only; lossless targets take neither; SPX refuses any sample rate other than Keep source because libspeex accepts only 8, 16 or 32 kHz; valid bitrate ranges are MP3 32 to 320 kbps, AAC/M4A/MP4 32 to 512, Opus 16 to 510 and WMA 32 to 512.
- **A stream copy was skipped: **The source codec does not fit the target container, or it needs a sample-rate, bit-depth, bitrate or rate-mode change that a copy cannot make. Clear Stream copy to re-encode instead, or review the reported reason.
- **An existing output was left alone: **With If Output Exists set to Skip, the existing file is kept and the source is reported as skipped. Choose Replace to overwrite it, or Rename to write the next free `_1`, `_2` name.

## Safety and Recovery

Use Dry Run first and choose a separate output directory while testing. Keep Delete Originals disabled until outputs are verified. Live deletion is recorded for undo support, but independent backups remain the safest recovery method.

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
