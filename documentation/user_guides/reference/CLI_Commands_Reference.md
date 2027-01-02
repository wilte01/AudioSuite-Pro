---
title: CLI Commands Reference
subtitle: Every audiosuite command, its flags, and the headless scripting contract
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

All CLI commands are accessed via the `audiosuite` entry point:

```bash
audiosuite <command> <directory> [options]
```

## ENRICH commands

The eleven tagging and analysis tools. Run them in this order for complete
results: **Metadata Scrubber**, **Audio Fingerprinter**,
**ReplayGain Analyzer**, **Album Genre Tagger**, **Genre Sync**,
**BPM Analyzer**, **Tempo Analyzer**, **Key Detector**, **Mood Analyzer**,
**Album Art Sync**, **Lyrics Manager**. The order matters in two places only:
Tempo Analyzer reads the BPM tag that BPM Analyzer writes, and Album Genre
Tagger writes the album-level genre (`ALBUMGENRE`) before Genre Sync derives
each file's `Genre` from that hierarchy.

Every command that changes a file accepts `--dry` / `--live` (analyse only, or
write) and `--json` / `--text` (one JSON document on stdout, or the report);
the complete shared set is in **Options every command accepts**. Each section
below lists its own flags and repeats the mode flag wherever the command's
two modes do something different.

### Metadata Scrubber

Strip tag clutter from supported audio files - comment spam, foreign frames,
and the tools that wrote them - while keeping what makes the file usable. WMA
is scrubbed through its ASF attributes; AAC is the one format the scrubber
refuses, because it has no tag handler for it. Every other supported container
is scrubbed.

```bash
audiosuite scrub <directory> [--keep-tags TAGS]
    [--preserve-lyrics/--no-preserve-lyrics]
    [--recursive/--no-recursive] [OPTIONS]
```

**Options:**

- `--keep-tags TAGS` — comma-separated custom tags to keep; an empty value keeps none. Overrides the saved checklist for this run only; omit it to use the saved `metadata_scrubber_kept_tags` selection
- `--preserve-lyrics` / `--no-preserve-lyrics` — Keep the lyrics frames (default: preserve)
- `--preserve-album-artist` / `--no-preserve-album-artist` — Keep the album-artist frame (default: preserve)
- `--preserve-embedded-art` / `--no-preserve-embedded-art` — Keep embedded artwork (default: preserve)
- `--recursive` / `--no-recursive` — Scan sub-folders; the report names each file by its path inside the scanned folder (default: off)

The three flags do not cover custom fields. By default the command preserves
every custom tag the Metadata Scrubber window kept on its last live run (the
saved `metadata_scrubber_kept_tags` selection in `audio_suite_config.json`), so
a headless run keeps the same custom tags the window's checklist would. Pass
`--keep-tags` to override that selection for one run without changing what the
window saved.

**Examples:**

```bash
audiosuite scrub "D:\Music\Downloads" --dry
audiosuite scrub "D:\Music\Downloads" --no-preserve-embedded-art
audiosuite scrub "D:\Music\Downloads" --live --keep-tags "ARTISTGENRE,TITLEGENRE"
```

### Audio Fingerprinter

Generate a Chromaprint fingerprint for every audio file and identify it
through AcoustID, optionally enriching the match from the MusicBrainz
database. `--musicbrainz` costs one MusicBrainz request per unique recording
(plus one per unique release) at MusicBrainz's documented one request per
second, so it is off by default.

```bash
audiosuite fingerprint <directory> [--lookup/--no-lookup]
    [--write-tags/--no-write-tags] [--threshold N] [--max-length N]
    [--album-mode/--no-album-mode] [--album-min N] [--mbid-region CC]
    [--musicbrainz/--no-musicbrainz] [--write-mbids/--no-write-mbids]
    [--write-isrc/--no-write-isrc] [--submit-isrc/--no-submit-isrc]
    [--mb-auth oauth|app-token] [--mb-user USER] [--fpcalc PATH]
    [--recursive/--no-recursive] [--api-key KEY] [--json] [--dry]
```

- `--lookup` (default: on) — query AcoustID for each fingerprint. Without an API key the command exits instead of silently fingerprinting only.
- `--write-tags` (default: off) — write the AcoustID fingerprint/id tags. Requires live mode.
- `--threshold N` — minimum AcoustID score, 0.0-1.0 (default: 0.5).
- `--max-length N` — seconds of audio passed to `fpcalc` (default: 120).
- `--fpcalc PATH` — path to the bundled `fpcalc` executable, when it is not found on `PATH`.
- `--api-key KEY` — AcoustID key for this run only, overriding the stored or environment key. Prefer the stored key: argv is visible in process listings and shell history.
- `--album-mode` (default: off) — cluster a folder's lookups by release group and tag only when the album is decided; ambiguous albums stay untagged.
- `--album-min N` — votes needed to form an album cluster (default: 3).
- `--mbid-region CC` — preferred release country (ISO 3166-1 alpha-2) used only to break a tie between otherwise identical releases (omitting it uses the region the window saved, if one is set).
- `--musicbrainz` (default: off) — look the matched recording up in MusicBrainz: retrieve its ISRCs and release facts (date, label, country), and let MusicBrainz break an AcoustID near-tie the file's own tags could not settle. A lookup failure never fails a file; it degrades to the AcoustID-only result and says so in the message.
- `--write-mbids` (default: off) — also write `MUSICBRAINZ_TRACKID` / `ARTISTID` / `ALBUMID`. Requires `--write-tags` and live mode.
- `--write-isrc` (default: off) — write the retrieved ISRCs, in the format's native convention (`TSRC` for MP3/WAV/AIFF/DSF, `----:com.apple.iTunes:ISRC` for M4A/MP4, an `ISRC` comment/item for FLAC/OGG/Opus/WV/APE/MPC). Requires `--musicbrainz`, `--write-tags` and live mode.
- `--submit-isrc` (default: off) — submit the ISRCs the files' own tags carry to MusicBrainz for their matched recording, skipping codes already registered. Requires `--musicbrainz` (the recording lookup is what identifies the known codes). In dry mode the exact XML payload is printed and nothing is posted; live mode needs a token from `MUSICBRAINZ_TOKEN` or the encrypted store. The token is never accepted as a flag: argv is visible in process listings and shell history.
- `--mb-auth oauth|app-token` (default: `oauth`) — how the submission is authenticated. `oauth` sends the token as a bearer token (scope `submit_isrc`); `app-token` uses a legacy application token over HTTP Digest, which MusicBrainz has deprecated.
- `--mb-user USER` — MusicBrainz account name, required only by `--mb-auth app-token` (digest sends both a username and the token).
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each folder's album cluster separate (default: off).

**Examples:**

```bash
audiosuite fingerprint "D:\Music\Unknown-Arm" --dry
audiosuite fingerprint "D:\Music\Unknown-Arm" --live --write-tags --musicbrainz
audiosuite fingerprint "D:\Music\Unknown-Arm" --live --write-tags --musicbrainz --write-isrc --json
audiosuite fingerprint "D:\Music\Ripped-CD" --musicbrainz --submit-isrc --dry
audiosuite fingerprint "D:\Music\Ripped-CD" --musicbrainz --submit-isrc --live
```

### ReplayGain Analyzer

Measure perceived loudness and write the standard ReplayGain tags, or the
RFC 7845 R128 gain tags for Opus. The measurement is metadata only and
reversible by deleting the tags; `--apply-gain` is the one mode that changes the
audio, and only for MP3.

```bash
audiosuite replaygain <directory> [--target-lufs LUFS] [--apply-gain/--no-apply-gain] [--tag-mode auto|replaygain|r128] [--recursive | --no-recursive] [OPTIONS]
```

**Options:**

- `--target-lufs LUFS` — reference loudness the gain is measured against; one of `-12`, `-14`, `-16`, `-18`, `-23` (default: -16)
- `--apply-gain` / `--no-apply-gain` — after tagging, bake the track gain into MP3 files losslessly by adjusting the global-gain header (default: off)
- `--tag-mode {auto,replaygain,r128}` — tag format: `auto` writes R128 gain tags for Opus and ReplayGain tags for other formats, `replaygain` keeps the older Opus ReplayGain gain comments for compatibility, and `r128` refuses non-Opus files with a named message (default: auto)
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each folder's album gain separate (default: off)

**Examples:**

```bash
audiosuite replaygain "D:\Music\Album" --dry
audiosuite replaygain "D:\Music\Album" --apply-gain --json
audiosuite replaygain "D:\Music\Opus" --tag-mode r128 --live
```

### Album Genre Tagger

Consolidate album-level genre tags from the file's custom-field hierarchy,
writing `ALBUMGENRE` only once the album's tracks agree.

```bash
audiosuite album-genre <directory> [--dry] [--json] [--coverage N] [--recursive]
```

**Options:**

- `--coverage N` — Minimum coverage percentage 0–100 before writing (default: 50)
- `--recursive` / `--no-recursive` — Also scan sub-folders, each kept as its own album (default: off)

**Examples:**

```bash
audiosuite album-genre "D:\Music\Various" --dry
audiosuite album-genre "D:\Music\Various" --json
audiosuite album-genre "D:\Music\Various" --coverage 75
audiosuite album-genre "D:\Music" --recursive
```

### Genre Sync

Derive the standard genre tag from the custom genre fields already stored in
each file - `TITLEGENRE`, `ARTISTGENRE`, `ALBUMGENRE` and `ALBUMARTISTGENRE` -
through a deterministic priority tree, so the standard field matches the
hierarchy the rest of the library uses.

```bash
audiosuite genre-sync <directory> [--dry] [--recursive | --no-recursive] [--json]
```

**Examples:**

```bash
audiosuite genre-sync "D:\Music\Library" --dry
audiosuite genre-sync "D:\Music\Library" --recursive
audiosuite genre-sync "D:\Music\Library"
```

**Options:**

- `--recursive` / `--no-recursive` - also scan sub-folders (default: off).
  Omitting the flag uses the scope the window or card last saved, else off; an
  explicit flag overrides the saved scope for that run.

### BPM Analyzer

Detect tempo and write the BPM tag. A positive estimate needs evidence: noise
fits a tempo grid, so a file whose onset envelope has no periodicity at the
detected tempo is reported as a skip instead of being tagged with a fabricated
number. `--bpm-min` / `--bpm-max` choose between octave readings - they never
edit a measured tempo, and an out-of-band tempo is reported as measured. A file
at least twice the analysis duration long whose opening window carries no pulse
is measured again from its middle, at the same length, before it is skipped.
Each success reports its onset periodicity at the final tempo; `--json`
carries the winning window (`head` or `middle`) in `results`. Live Update also
writes `BPM_CONFIDENCE` (periodicity to two decimals) as a custom field.

```bash
audiosuite bpm <directory> [--bpm-min N] [--bpm-max N] [--duration SEC] [--recursive | --no-recursive] [OPTIONS]
```

**Options:**

- `--bpm-min N` — lower bound for choosing between octave readings (default: 75)
- `--bpm-max N` — upper bound for choosing between octave readings (default: 175)
- `--duration SEC` — seconds of audio analysed (default: 30)
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each file's path relative to the source (default: off)

**Examples:**

```bash
audiosuite bpm "D:\Music\Library" --dry --json
audiosuite bpm "D:\Music\Library" --bpm-min 60 --bpm-max 200
```

### Tempo Analyzer

Derive a human-readable tempo marking from the BPM tag that BPM Analyzer
wrote. It performs no analysis of its own: with no BPM tag there is nothing to
convert, and the file is skipped.

```bash
audiosuite tempo <directory> [--scheme NAME] [--dry] [--json] [--recursive | --no-recursive]
```

**Options:**

- `--scheme NAME` — tempo naming scheme: `Italian`, `English`, `Descriptive`, `Numeric`, `Simplified`, `Dance` or `Running` (default: Italian)
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each file's path relative to the source (default: off)

Omitting `--scheme` or `--recursive`/`--no-recursive` uses the value the
Tempo Analyzer window or Master Driver card last saved, so a headless run and a
window run make the same choices; Italian and off apply only when nothing has
been saved. An explicit flag overrides only its own setting for that run
without changing the saved value. An unknown scheme is refused with an error
that lists the valid names.

**Examples:**

```bash
audiosuite tempo "D:\Music\Library" --dry
audiosuite tempo "D:\Music\Library" --scheme Italian --live --json
```

### Key Detector

Detect musical key from a chromagram and write it in each format's native tag
(`TKEY` for MP3/WAV/AIFF, `initialkey` for FLAC/OGG/Opus, the `initialkey`
atom for M4A/MP4). A known key also writes the `CAMELOT` code and the
two-decimal `KEY_CONFIDENCE` custom field through the shared Camelot mapping;
an `Unknown` result writes nothing. `--json` carries `results` with `camelot`
and `key_confidence`.

```bash
audiosuite key <directory> [--duration SEC] [--recursive | --no-recursive] [OPTIONS]
```

**Options:**

- `--duration SEC` — seconds of audio analysed (default: 90)
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each file's path relative to the source (default: off)

**Examples:**

```bash
audiosuite key "D:\Music\Library" --dry --json
audiosuite key "D:\Music\Library" --live --duration 60
```

### Mood Analyzer

Estimate mood from the audio signal itself - valence and arousal - and tag it.
Nothing is read from other tags, so this runs independently of the rest of the
chain. The model is the deterministic heuristic signal model
`russell-circumplex-heuristic-v1`, not a trained valence-arousal model; the
GUI report header names it, the per-file report lines record the confidence,
and the JSON carries both. `--json` also carries `results`, one record per
analysed file.

```bash
audiosuite mood-analyzer <directory> [--duration SEC] [--recursive | --no-recursive] [OPTIONS]
```

**Options:**

- `--duration SEC` — seconds of audio analysed (default: 90)
- `--recursive` / `--no-recursive` — also scan sub-folders, keeping each file's path relative to the source (default: off)

**Examples:**

```bash
audiosuite mood-analyzer "D:\Music\Album" --dry
audiosuite mood-analyzer "D:\Music\Album" --live --json
```

### Album Art Sync

Fetch and embed album artwork from multiple sources (MusicBrainz, Fanart.tv,
Deezer, iTunes). Candidates are filtered by album-name fuzzy matching and
quality-ranked by resolution, and the best match is embedded without user
interaction.

```bash
audiosuite album-art <directory> [--embed-size N] [--min-dimension N]
    [--match-threshold F] [--purge/--no-purge] [--recursive/--no-recursive]
    [OPTIONS]
```

**Options:**

- `--embed-size N` — Embedded resolution in pixels (default: 800)
- `--min-dimension N` — smallest acceptable candidate dimension in pixels; smaller images are rejected (default: 500)
- `--match-threshold F` — album-name fuzzy-match threshold, 0.0–1.0 (default: 0.85)
- `--purge` / `--no-purge` — Purge hidden thumbnail files (default: purge)
- `--recursive` / `--no-recursive` — Read sub-folders, each as its own album (default: off)

**Examples:**

```bash
audiosuite album-art "D:\Music\Beatles" --embed-size 1200 --no-purge
audiosuite album-art "D:\Music\Beatles" --dry
audiosuite album-art "D:\Music" --recursive --dry
```

### Lyrics Manager

Fetch synced lyrics from a remote source and embed them into audio files.
Files are matched to the lyric source by their artist and title tags; files
whose tags are missing or contain "Unknown" are skipped.

```bash
audiosuite lyrics <directory> [--provider NAME] [--request-timeout SEC]
                   [--skip-existing/--no-skip-existing]
                   [--plain-fallback/--no-plain-fallback]
                   [--recursive/--no-recursive]
                   [--parallel/--no-parallel] [--workers N] [OPTIONS]
```

**Options:**

- `--provider NAME` — lyric source: any registered provider, currently `lrclib` or `sidecar` (default: lrclib)
- `--request-timeout SEC` — per-request timeout in seconds, 1–60 in 1-second steps (default: 10.0)
- `--skip-existing` / `--no-skip-existing` — Skip files that already contain lyrics (default: skip-existing)
- `--plain-fallback` / `--no-plain-fallback` — Store unsynced lyrics when no synced lyrics are available (default: plain-fallback)
- `--recursive` / `--no-recursive` — also read the selected folder's
  sub-folders, or scan that folder only

An omitted option uses the value the Lyrics Manager window last saved, so a
headless run and a window run make the same choices; the stated default is the
fallback used when nothing has been saved. This includes `--parallel` and
`--workers`, which otherwise use the saved parallel switch and up to 8 worker
slots. An out-of-range or off-step timeout or worker value is refused with an
error instead of being clamped.

Synced lyrics are embedded as an ID3 `SYLT` frame for MP3/WAV/AIFF and in the
`SYNCEDLYRICS` Vorbis comment for FLAC/OGG/Opus. Unsynced lyrics (the fallback)
use `USLT` for MP3/WAV/AIFF, `LYRICS` for FLAC/OGG/Opus and `©lyr` for
M4A/MP4. Each run records a batch in the undo log so tags can be reverted.

**Examples:**

```bash
audiosuite lyrics "D:\Music\Unknown-Arm"
audiosuite lyrics "D:\Music\Unknown-Arm" --live --parallel --workers 8
audiosuite lyrics "D:\Music\Unknown-Arm" --provider sidecar --json
```

## REFINERY command

### Audio Refinery

Run the single-pass Refinery pipeline. Stages are selected with the
`--stages` comma-separated list (order is fixed), and the declick, trim,
reduce-noise, enhance and normalise stages run the same processors the
standalone pop/click, silence, noise, enhancement and loudness windows
used to: REFINE is now the only way to reach them, since those windows and
their own commands were retired. A VST3/AU chain is not selected with
`--stages`: give `--plugin` or `--plugin-state`, and the chain runs as its own
stage.

```bash
audiosuite refine <directory> [--stages LIST] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — Simulate the selected stages and report, or write the results (default: live)
- `--stages LIST` — Comma-separated stages to run: `declick`, `trim`, `reduce_noise`, `eq`, `enhance`, `normalise` (default: declick,trim,enhance,normalise)
- `--best-audio` / `--no-best-audio` — Measure each file and let the six stages choose their own parameters instead of using the ones in the rest of this list. It never switches a stage on or off, never changes a preset name and never moves a delivery target, so it composes with everything above and below (default: off)
- `--auto-stage STAGE` — Let one stage choose its own parameters: `declick`, `trim`, `reduce_noise`, `eq`, `dynamics` or `enhance`. Repeat it for several stages; an explicit list wins over `--best-audio`, which is the all-six shortcut
- `--output DIR` — Output directory (default: source dir)
- `--plugin PATH` — Add a VST3 (Windows/macOS) or AU (macOS) bundle to the render chain; repeat it to add several, in render order. A chain is its own stage: it runs after the EQ, Dynamics and Enhancement stages and before the file is written, and a plugin that crashes or times out fails that one file while the rest of the run continues. With no plugin flag the run has no chain, exactly as a Refinery run did before 3.0.0
- `--plugin-state FILE` — Use a saved chain preset (from the Refinery's Plugins panel): its slots, bypass switches, parameter overrides and each plugin's saved state all come back, and its slots render before any `--plugin` paths. Omit it and only the `--plugin` paths (if any) render
- `--no-plugins` — Run without a plugin chain; it cannot be combined with `--plugin` or `--plugin-state`
- `--sensitivity F` — Declick sensitivity (default: 0.31)
- `--width N` — Declick max defect width in ms (default: 2)
- `--threshold DB` — Trim silence threshold dBFS (default: -50)
- `--fade` / `--no-fade` — Apply fade in/out during the trim stage (default: no-fade)
- `--fade-in MS` — Fade-in length (default: 500)
- `--fade-out MS` — Fade-out length (default: 1000)
- `--trim-mode [silence|exact]` — `silence` trims detected leading/trailing silence; `exact` keeps a millisecond range (default: silence)
- `--trim-start MS` — Exact trim start in ms; an unset start means the file's beginning
- `--trim-end MS` — Exact trim end in ms; use with `--trim-mode exact`, and not together with `--trim-duration`
- `--trim-duration MS` — Exact trim length in ms, used instead of `--trim-end`
- `--trim-copy` / `--no-trim-copy` — Cut the exact range with a stream copy instead of a re-encode: frame-accurate, no re-encode, and it cannot run beside the declick, reduce-noise, enhance or normalise stages (default: no-trim-copy)
- `--reduce-hum` — Enable hum removal via notch filtering
- `--hum-auto` / `--no-hum-auto` — Measure each file's mains frequency and the harmonics it actually carries, and notch only those; `--no-hum-auto` notches the fixed cascade at `--hum-frequency`
- `--hum-frequency [50|60]` — Mains frequency override; omit it and each file's own hum is measured
- `--hum-harmonics N` — Harmonics to filter, 1–20 (default: 8)
- `--hum-quality Q` — Notch Q factor, 1–100 (default: 30)
- `--reduce-broadband` — Enable broadband noise reduction
- `--noise-start MS` — Manual noise-profile start in ms; giving it (or `--noise-end`) turns detection off
- `--noise-end MS` — Manual noise-profile end in ms; giving it (or `--noise-start`) turns detection off
- `--profile-auto` / `--no-profile-auto` — Measure each file's quietest, flattest stretch as the noise profile and name it in the run report; detection is on unless `--no-profile-auto` keeps `--noise-start`/`--noise-end`
- `--gate-threshold DB` — Gate threshold above the noise floor in dB (default: 3.0)
- `--broadband-engine [spectral|rnnoise|dpdfnet]` — Broadband engine: `spectral` gates against a noise profile; `rnnoise` runs the RNNoise speech model (ml extra), which writes 16-bit audio, so a source wider than 16 bits is refused unless `--allow-16bit-output` is given; `dpdfnet` runs the DPDFNet speech model (ml extra) at the source rate, channels, length and bit depth (default: spectral)
- `--denoise-amount PCT` — How much of a neural engine's output to keep, 1–100 % (default: 100)
- `--allow-16bit-output` — Allow RNNoise to narrow a source wider than 16-bit to its own 16-bit output; the run report then states the depth it narrowed from. DPDFNet keeps the source's bit depth and ignores this flag (default: off)
- `--preset NAME` — Enhancement preset: Mild, Moderate, Aggressive, Custom (default: Moderate)
- `--karaoke` / `--no-karaoke` — Remove centre-panned content (lead vocals) (default: no-karaoke)
- `--karaoke-strength F` — Karaoke removal strength, 0.0–1.0 (default: 1.0)
- `--reverse` — Reverse the audio (default: off)
- `--phaser` — Apply a phaser effect (default: off)
- `--flanger` — Apply a flanger effect (default: off)
- `--chorus` — Apply a chorus effect (default: off)
- `--eq-band BAND` — A parametric EQ band as `kind,freq,gain,q`, where `kind` is `lowshelf`, `highshelf`, `peaking`, `highpass` or `lowpass` and the Q is optional (for example `peaking,1000,3.0,1.0`); repeat it for up to eight bands, and giving one implies the `eq` stage
- `--comp-threshold DB` — Compressor threshold in dBFS, -60 to 0; giving any dynamics flag implies the `dynamics` stage (default: -18.0)
- `--comp-ratio RATIO` — Compressor ratio, 1–20 (default: 4.0)
- `--comp-attack MS` — Compressor attack in ms, 0.1–200 (default: 10.0)
- `--comp-release MS` — Compressor release in ms, 1–2000 (default: 100.0)
- `--comp-makeup DB` — Makeup gain after compression, -24 to 24 dB (default: 0.0)
- `--limiter-ceiling DBTP` — True-peak ceiling the limiter holds, -24 to 0 dBTP (default: -1.0)
- `--limiter-lookahead MS` — Limiter lookahead in ms, 0–20 (default: 5.0)
- `--limiter-release MS` — Limiter release in ms, 1–2000 (default: 100.0)
- `--target-lufs LUFS` — Normalisation target, one of `-12`, `-14`, `-16`, `-18`, `-23` (default: -14.0)
- `--tolerance DB` — Normalisation tolerance (default: 0.5)
- `--true-peak DBTP` — True-peak ceiling for the normalise stage, -9 to 0 (default: -1.5)
- `--lra LU` — Loudness-range target for the normalise stage, 1–20 (default: 11.0)
- `--normalise-mode [normalise|lossless]` — `normalise` re-encodes through loudnorm; `lossless` rewrites an MP3's global gain instead (default: normalise)
- `--target-mode [lufs|peak]` — `lufs` pushes integrated loudness to `--target-lufs`; `peak` moves the file by one static gain until its true peak reaches `--target-peak`, so the track's own dynamics stay as they are (default: lufs)
- `--target-peak DBTP` — True-peak target for `--target-mode peak`, -6 to 0; it cannot be combined with `--album-mode` (default: -1.0)
- `--album-mode` / `--no-album-mode` — Measure the folder once as one album and move every track by that single gain; a track that would break the true-peak ceiling is limited on its own (default: no-album-mode)
- `--album-deviation-lu LU` — How far a track may end from the album target before the run names it in the batch report; the per-track table (`refinery_album.csv`) is written beside the run's log either way, 0.1–20 (default: 3.0)
- `--recursive` / `--no-recursive` — Scan sub-folders beneath the chosen folder as well as the folder itself. Each file keeps its path relative to that folder, so an output folder receives the same tree and two albums with same-named tracks cannot overwrite each other; the run report states `Sub-folders: yes` (default: off). With `--album-mode`, each folder the scan finds is measured as its own album, and the album table and CSV add a `folder` column when a run planned more than one

**Examples:**

```bash
audiosuite refine "D:\Music" --stages declick,trim,reduce_noise,enhance,normalise
audiosuite refine "D:\Music" --stages reduce_noise --reduce-hum --hum-frequency 50 --dry
audiosuite refine "D:\Music" --stages trim,normalise --fade --fade-in 250
audiosuite refine "D:\Music" --stages trim --trim-mode exact --trim-start 12000 --trim-end 30000
audiosuite refine "D:\Music" --stages trim --trim-mode exact --trim-end 45000 --trim-copy
audiosuite refine "D:\Music" --stages eq,enhance --eq-band "peaking,1000,2.5,1.0" --eq-band "highpass,40"
audiosuite refine "D:\Music" --stages dynamics,normalise --comp-threshold -20 --limiter-ceiling -1
audiosuite refine "D:\Music" --stages declick,trim --plugin "<VST3 folder>\Vendor\Tape.vst3"
audiosuite refine "D:\Music" --plugin-state "<your home>\.audiosuite\refinery_chain.json"
audiosuite refine "D:\Music" --stages declick,trim,reduce_noise,eq,enhance --best-audio --dry
audiosuite refine "D:\Music" --stages trim,reduce_noise --auto-stage trim --auto-stage reduce_noise
audiosuite refine "D:\Music" --recursive --stages normalise --output "D:\Refined"
```

## UTIL commands

Conversion, extraction, ripping, single-purpose audio processing and library
maintenance. The audio-altering commands here are the standalone forms of the
Refinery stages, plus tools the pipeline does not contain.

### Music Format Converter

Convert audio files between formats, with format-specific quality, explicit
bitrate, VBR/CBR mode where the codec supports it, resampler choice, stream
copy, artwork (where the target allows it) and tag preservation, and overwrite
rules.

```bash
audiosuite convert <directory> [--format FMT] [--quality Q]
    [--bitrate KBPS] [--rate-mode MODE] [--resampler ENGINE]
    [--copy | --no-copy] [--overwrite RULE] [--sample-rate HZ]
    [--bit-depth BITS] [--output-dir DIR] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — List the files that would be converted, or convert them (default: live)
- `--format FMT` — output format (default: mp3)
- `--quality Q` — `highest`, `high`, `medium` or `low` (default: highest)
- `--bitrate KBPS` — explicit bitrate in kbps for lossy output; overrides the quality preset (MP3 32–320, AAC/M4A/MP4/WMA 32–512, Opus 16–510; OGG, SPX and lossless targets refuse it)
- `--rate-mode [auto|vbr|cbr]` — rate-control mode (default: auto). VBR is refused for WMA and lossless targets, CBR is refused for OGG and SPX, and an explicit bitrate with VBR is Opus only
- `--resampler [soxr|swr]` — resampler used for sample-rate conversion (default: soxr)
- `--copy` / `--no-copy` — remux the audio stream without re-encoding when the source codec fits the target container (default: off). Incompatible pairs are skipped with a reason; a copy cannot change the sample rate, bit depth, bitrate or rate mode
- `--overwrite [replace|skip|rename]` — what to do when the output exists: replace, leave it and skip the source, or write the next free `_1`, `_2` name (default: replace)
- `--sample-rate [source|44100|48000|88200|96000|176400|192000]` — output sample rate; `source` keeps the input's rate (default: source). SPX accepts only `source` because libspeex supports only 8, 16 or 32 kHz; FFmpeg chooses a supported rate and any explicit rate is refused
- `--bit-depth [auto|16|24|32|float]` — bit depth for WAV output; `auto` preserves the source depth (default: auto)
- `--output-dir DIR` — output directory
- `--normalize-mp3` / `--no-normalize-mp3` — losslessly adjust MP3 output to a target loudness (default: off)
- `--target-lufs LUFS` — target integrated loudness when `--normalize-mp3` is set (default: -16.0)
- `--delete-originals` / `--keep-originals` — remove the source file after a successful conversion (default: keep)
- `--dither` / `--no-dither` — TPDF dither when the output depth is lower than the source, WAV/AIFF only (default: on)
- `--preset NAME` — load settings from a saved preset; a saved Ask overwrite value becomes Replace for the CLI

Embedded cover art is kept in MP3, M4A, MP4, ALAC, FLAC and WMA output; WAV,
AIFF/AIF, OGG, Opus, SPX, AAC and WavPack map the audio stream only and drop
the picture so the conversion still succeeds. Other video and subtitle streams
are dropped, standard tags travel with `-map_metadata 0`, and custom tags
survive in MP3, M4A, MP4, FLAC, OGG, Opus and WMA output. A copy run reports
`[COPIED]` and `Stream copy (no encode)`; an encode reports `[CONVERTED]`. A
request the codec cannot honour is refused with a named message before any file
is written.

**Examples:**

```bash
audiosuite convert "D:\Music\WAV" --format flac --output-dir "D:\Music\FLAC" --dry
audiosuite convert "D:\Music\FLAC" --format mp3 --quality high --normalize-mp3
audiosuite convert "D:\Music\WAV" --format flac --bit-depth 24 --sample-rate 96000 --json
audiosuite convert "D:\Music\FLAC" --format mp3 --bitrate 192 --rate-mode cbr
audiosuite convert "D:\Music\FLAC" --format opus --bitrate 96 --rate-mode cbr
audiosuite convert "D:\Music\WAV" --format flac --sample-rate 48000 --resampler swr
audiosuite convert "D:\Music\MP3" --format mp3 --copy --overwrite rename
```

### ASX Playlist Extractor

Extract audio files from ASX playlists, or restore a file that Duplicate Finder
replaced with a suite stub.

```bash
audiosuite asx-extract <directory> [--recursive] [--dry] [--json]
```

**Options:**

- `--recursive` / `--no-recursive` — also process `.asx` playlists in sub-folders (default: off).
  Omitting the flag uses the scope the window or card last saved, else off; an
  explicit flag overrides the saved scope for that run.

A plain playlist copies its referenced audio and removes the playlist as
before. A playlist carrying the `AudioSuite:stub-version` marker is restored:
the kept audio is copied under the stub's stem and the keeper's extension, the
stub's tag snapshot is applied, and the stub is removed only after the final
file exists. A failed restore leaves the stub in place. A plain playlist's
removal is recorded in the suite's undo history before the playlist is sent to
the Trash or unlinked, so undo restores it; when that snapshot cannot be
recorded the playlist is left in place and the item fails as `AUDIO COPIED BUT
ASX REMOVAL FAILED: <reason>`.

**Examples:**

```bash
audiosuite asx-extract "D:\Playlists" --dry
audiosuite asx-extract "D:\Music" --recursive
audiosuite asx-extract "D:\Playlists" --json
```

### Album Art Normalizer

Normalise embedded album artwork - resize it to one consistent dimension - in
the suite's supported audio files: MP3, FLAC, OGG, Opus, M4A, MP4, WAV,
AIFF/AIF, WavPack, Monkey's Audio, Musepack, Speex and DSF.

```bash
audiosuite artnormalize <directory> [--size N] [--recursive | --no-recursive]
                       [--dry] [--json]
```

**Options:**

- `--size N` — embedded image size in pixels (default: 800)
- `--recursive` / `--no-recursive` — also read the selected folder's
  sub-folders, or scan that folder only

**Examples:**

```bash
audiosuite artnormalize "D:\Music\Library" --size 1000 --dry
audiosuite artnormalize "D:\Music\Library" --json
```

### Artwork Extractor

The extractor has a window of its own, `Artwork_Extractor.pyw`, and the window
and `artwork extract` write the sidecar through one shared implementation:
select a folder, choose the name and the two switches, and the run writes the
same images the command below writes. The window, card and command share one
saved set of options: **Include subfolders**, **Sidecar name:** and **Replace an
existing sidecar**. With no matching option the command uses the saved value;
a given option overrides it for that run and saves nothing. The command is the
documented entry point; the window adds the run report, a dry run and the batch
step. On the Master Driver's UTIL tab it is a batch step: it takes the driver's
folder, run mode, Auto Start/Auto End pair and the card's settings, and writes
the same sidecars and report — the batch needs no second command.

### Artwork extract

Write each file's embedded cover beside it as a sidecar image. Nothing else
changes: no tag is rewritten and no audio byte is touched.

```bash
audiosuite artwork extract <directory> [--name NAME] [--force | --no-force] [--recursive | --no-recursive] [--json]
```

**Options:**

- `--name NAME` — sidecar base name; the extension follows the image format (default: cover); omit it to use the saved name
- `--force` / `--no-force` — replace an existing sidecar, or keep it; without `--force` an existing file is left exactly as it is, bytes and timestamp alike (omitted uses the saved switch)
- `--recursive` / `--no-recursive` — also read subfolders, or keep to one level (default: off); omitting both uses the saved scope

The extension and the reported mime come from the image's own bytes, never from
the mime the container claims, so a file storing PNG data under an `image/jpeg`
label is written as `cover.png`. Only JPEG and PNG pictures get a sidecar
extension; a picture the suite cannot name is reported as an error rather than
written under a made-up one. A file with no embedded artwork is reported
(`[NO ART]`) and is not a failure, so a WAV or AIFF rip without an artwork
container scans cleanly. An existing sidecar is reported (`[KEPT]`), and
`--force` replaces it; `--no-force` keeps it even when the saved switch is on.

The JSON payload adds `extracted`, `kept`, `no_art` and `sidecar_name` to the
shared counters.

**Examples:**

```bash
audiosuite artwork extract "D:\\Music\\Album"
audiosuite artwork extract "D:\\Music" --recursive --name folder --json
```

### Artwork report

Name the files whose embedded artwork is missing, and the ones whose picture is
larger than a size or dimension you consider too big. Read-only: it writes
nothing, and because it takes no `--dry` flag its payload reports `dry_run` as
false like every other command without a mode.

```bash
audiosuite artwork report <directory> [--min-bytes N] [--min-dimension N] [--recursive | --no-recursive] [--json]
```

**Options:**

- `--min-bytes N` — also flag artwork at or above this size in bytes; `0` disables that check (default: 0)
- `--min-dimension N` — also flag artwork whose longer side reaches this many pixels; `0` disables it (default: 0)
- `--recursive` / `--no-recursive` — also read subfolders, or keep to one level (default: off); omitting both uses the saved scope

The JSON payload adds `without_art`, `oversized`, `missing_art`, `oversized_art`,
`min_bytes` and `min_dimension` to the shared counters.

**Examples:**

```bash
audiosuite artwork report "D:\\Music" --min-dimension 1500 --json
```

### CD Ripper

Rip audio CD tracks to files from a command line.

```bash
audiosuite cd-rip DRIVE [--output-dir DIR] [--format FMT] [--tracks LIST] [--cue] [OPTIONS]
```

**Options:**

- `--output-dir DIR` — Destination folder (required for ripping; not needed with `--detect-read-offset`)
- `--format [wav|mp3|flac|ogg|m4a|opus]` — Output audio format (default: flac)
- `--tracks LIST` — Comma-separated track numbers to rip (default: all)
- `--quality TEXT` — Format-specific quality preset string
- `--cue` / `--no-cue` — Write a CUE sheet alongside the ripped tracks (default: no-cue)
- `--verify [twice|accuraterip|off]` — Track verification: `twice` re-reads each track and compares, `accuraterip` additionally cross-checks against the AccurateRip database and performs a verify-only CTDB lookup, `off` disables verification (default: twice). Per-track outcomes are reported with EAC's wording - `Accurate (confidence N)` for a database match, `Rip-twice verified` for the local check, `Not in database`, `Unavailable (offline)`, or `Not accurate` (which is never written). A CTDB match upgrades a no-entry or offline AccurateRip result; a CTDB mismatch blocks the track. A failed track can be re-ripped from the Results tab; nothing is retried automatically
- `--read-mode [burst|secure|paranoid]` — Low-level sector read mode: `burst` reads each chunk once, `secure` takes two agreeing reads (default), `paranoid` requests the C2 check on every read and requires `--read-attempts` clean agreeing reads
- `--read-attempts N` — Clean agreeing reads required in paranoid mode (default: 4); values below 3 are raised to 3.
- `--test-and-copy` — Extract and verify every track to temporary PCM first, then encode only tracks that pass verification; mismatched tracks are reported and not encoded
- `--detect-read-offset` — Measure the drive's read offset against the AccurateRip database using the inserted CD and persist it for the drive; applied automatically to future rips. Needs a multi-track disc present in the database and network access; exits non-zero and persists nothing on failure

**Examples:**

```bash
audiosuite cd-rip D: --output-dir /output/flac --format flac
audiosuite cd-rip D: --output-dir /output/mp3 --format mp3 --tracks 1,2,3
audiosuite cd-rip D: --output-dir /output/flac --cue
audiosuite cd-rip D: --output-dir /output/flac --verify accuraterip
audiosuite cd-rip D: --output-dir /output/flac --read-mode paranoid --read-attempts 6
audiosuite cd-rip D: --output-dir /output/flac --test-and-copy
audiosuite cd-rip D: --detect-read-offset
```

### Restoration (Declip)

Reconstruct the flat-topped peaks a clipped recording lost, remove impulse
clicks, correct slow pitch drift or reduce a room's tail. Every mode lives in
this one command: `--mode` picks one repair, or `--stages` runs an ordered chain
in one undoable batch, and `--diagnose` reports measured recommendations without
writing. A file with nothing to repair is skipped and not rewritten, and a
repair that cannot beat its source is not written either.

```bash
audiosuite declip <directory> [--mode MODE] [--stages LIST] [--diagnose]
    [--threshold F] [--max-run-ms MS] [--recursive|--no-recursive] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — Report the files that would be repaired only, or write the repairs (default: live)
- `--mode MODE` — `declip`, `decrackle`, `wowflutter` or `dereverb`; an explicit `--mode` without `--stages` ignores any saved chain, and an omitted option keeps the saved mode (default: declip)
- `--stages LIST` — ordered comma-separated stages, for example `declip,decrackle`; overrides `--mode` and uses each mode's supplied settings; empty or unknown entries are a usage error. Omit it and the saved chain runs; with no saved chain, `--mode` applies
- `--diagnose` — measure every file and print recommended stages with the measured values; supports `--json` and writes no file, tag or report
- `--threshold F` — declip: fraction of the file's own peak that counts as clipped, 0.50-1.00 in steps of 0.01 (default: 0.98)
- `--max-run-ms MS` — declip: longest flat top to reconstruct, in whole milliseconds from 1 to 100 (default: 50)
- `--crackle-ratio F` — decrackle: how far above the local median a sample must sit to be a click, as a ratio from 2.0 to 10.0 in steps of 0.1 (default: 4.0)
- `--crackle-max-ms MS` — decrackle: longest run still treated as a click, in milliseconds from 1.0 to 20.0 in steps of 0.5 (default: 2.0)
- `--wow-drift-cents C` — wowflutter: pitch drift below which a file is left alone, in cents from 0.5 to 20.0 in steps of 0.5 (default: 3.0)
- `--dereverb-rt60 S` — dereverb: reverberation time the correction assumes, in seconds from 0.2 to 2.0 in steps of 0.1 (default: 0.6)
- `--recursive` / `--no-recursive` — read sub-folders as well as the selected folder, or keep to one level
  (default: off)

A value outside its range or off its step grid is refused as a usage error, as
are an empty `--stages` list and an unknown stage name. An option you omit uses
the saved value shared with the window and the Master Driver card; an option
you pass applies to that run only and does not overwrite the saved value. A
threshold close to 1.0 only considers samples at the very top of the file, which
is how a limiter ceiling below full scale is still found.

The `decrackle` mode reports the impulse count and the **peak residual** it
measured before and after in 1 ms windows around each click, plus the energy
change in the rest of the file (the control region). The `wowflutter` mode
reports the pitch drift in cents before and after, how far the mean pitch moved,
and the change in duration; it time-warps the audio to a steady speed and keeps
the sample count, so a file's length does not change. The settings of the mode
not chosen are accepted and ignored, so one argv can carry every set.

The `dereverb` mode reports the late/early ratio in dB before and after, the
change in the dry component's spectral tilt in dB per octave, and the change in
pre-onset energy.  It subtracts the tail its decay model predicts, protects the
first 50 ms after each attack, keeps the sample count, and leaves a file alone
when its late window does not decay (a dry recording, or a sustained pad).

**Examples:**

```bash
audiosuite declip "D:\Music\Loud" --dry
audiosuite declip "D:\Music\Loud" --live --threshold 0.95 --max-run-ms 20
audiosuite declip "D:\Music\Vinyl" --dry --mode decrackle --crackle-ratio 4.0
audiosuite declip "D:\Music\Tape" --live --mode wowflutter --wow-drift-cents 3.0
audiosuite declip "D:\Music\Hall" --live --mode dereverb --dereverb-rt60 0.8
audiosuite declip "D:\Music\Shellac" --dry --stages decrackle,declip
audiosuite declip "D:\Music\Shellac" --diagnose --json
```

With `--diagnose`, the JSON payload adds a `diagnosis` list with one object per
file carrying its `recommended_stages`, measured `findings` and any per-file
`error`. The run's exit status is 1 when any file failed or the folder held no
supported audio.

### Spectral Repair

Repeat one saved spectrogram repair across a folder: lower a band, or fill a
selection from the material around it. A file the selection cannot address is
skipped and not rewritten, and the whole run is one undo batch.

```bash
audiosuite spectral <directory> [--op attenuate] [--band 50-60] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — Measure and report only, or write the repairs (default: live)
- `--op NAME` — `attenuate`, `heal` or `replace` (default: attenuate)
- `--band LOW-HIGH` — the selection's frequency band in hertz (default: 50-60)
- `--db DB` — how far `attenuate` lowers the band; -60 to -1 dB in steps of 1 (default: -12)
- `--start S` / `--end S` — the selection's time window in seconds; 0 = to end for end, which runs to the end of each file
- `--method NAME` — `heal`'s fill method: `interpolate` (across time), `spectral` (across frequency) or `harmonic` (steady partials continued through the region from the frames before and after it, then the rest filled by interpolation)
- `--source FILE` — donor file `replace` copies the selected cells from; it must be the same length and sample rate
- `--n-fft N` / `--hop-length N` — analysis window and hop in samples (defaults: 2048 and 512); `--n-fft` runs from 256 to 16384 in steps of 256, and `--hop-length` from 64 to 8192

Omitted options use the values the window or the Master Driver card last
saved for `--op`, `--band`, `--db`, `--start`, `--end`, `--method` and
`--n-fft`; an explicit flag overrides its own setting for that run only and
does not change the saved value. `--hop-length` is not saved and keeps its
default of 512.

A reversed or malformed band, a positive attenuation, an attenuation outside
-60 to -1 dB or not a whole dB, an FFT size outside 256 to 16384 or not a
multiple of 256, and a `replace` without `--source` are refused as usage
errors. Every file the run rewrites has its
original bytes stored in the undo log first, so one revert restores the folder
exactly.

**Examples:**

```bash
audiosuite spectral "D:\Music\Hum" --band 50-60 --db -18 --dry
audiosuite spectral "D:\Music\Clicks" --op heal --band 900-1100 --method spectral
audiosuite spectral "D:\Music\Clicks" --op heal --band 900-1100 --method harmonic --start 1.2 --end 1.8 --dry
```

### Duplicate Finder

Find the files that are the same recording by comparing audio fingerprints, then
move, delete or replace the extra copies. The kept copy is never written.

```bash
audiosuite duplicates <directory> [--on-duplicate MODE] [--threshold F] [--exact MODE] [--quarantine-dir DIR] [--cache PATH] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — Report the duplicate groups only, or handle the extra copies (default: live)
- `--on-duplicate [quarantine|delete|asx-stub]` — what a live run does with each duplicate (default: quarantine): move it to the quarantine folder, send it to the Recycle Bin, or replace it with a restorable ASX stub. Omitting the flag uses the saved setting.
- `--threshold F` — maximum bit-error rate for two fingerprints to count as one recording (default: 0.1). Omitting the flag uses the saved setting; the slider range is 0.02-0.40 in steps of 0.01, and an out-of-range or off-step value is refused, not rounded.
- `--exact [off|only|also]` — exact matching beside the fingerprint comparison (default: off): `only` groups files whose bytes or decoded samples are identical and skips fingerprinting entirely; `also` reports both kinds in one run. Hashing decodes each file, so the exact modes cost more time than a fingerprint scan. Omitting the flag uses the saved setting.
- `--quarantine-dir DIR` — where a live run moves duplicates. Omitting the flag uses the saved folder; a blank value (`--quarantine-dir ""`) clears it for that run only and uses a `duplicate_quarantine` folder inside the scanned directory
- `--cache PATH` — the fingerprint cache file; defaults to `duplicate_cache.db` in the suite's cache directory

Omitted options use the saved window or card values; an explicit flag overrides its
own setting for that run only and saves nothing. `--threshold` must be on the
0.01 slider step and inside 0.02-0.40; an off-step or out-of-range value is
refused, not rounded.

Quarantine moves the non-keepers and records each move in the suite's undo
history. Delete and `asx-stub` send them to the Recycle Bin instead; neither
calls a permanent delete, and the stub can be restored later with `asx-extract`.
Every removal is recorded in the undo history before the file is touched (the
duplicate's bytes for delete; the duplicate's bytes and the stub for
`asx-stub`), so Undo Tag Edits brings the audio back and removes the stub.
When no undo batch is active or the snapshot cannot be recorded, the action is
refused: the report shows `[REFUSED]` with the reason and the file is left
untouched. The first Delete or `asx-stub` run installs Recycle Bin support
automatically.
The JSON payload adds `groups`, `duplicates`, `exact_groups`, `exact_duplicates`,
`hashed`, `quarantined`, `deleted` and `stubbed` to the shared counters. The
report labels a byte-identical copy `[EXACT]` and one that only matches after
decoding `[EXACT PCM]`, so the two claims stay distinguishable.

**Examples:**

```bash
audiosuite duplicates "D:\Music" --dry
audiosuite duplicates "D:\Music" --live --quarantine-dir "D:\Quarantine"
audiosuite duplicates "D:\Music" --live --on-duplicate delete
audiosuite duplicates "D:\Music" --live --on-duplicate asx-stub
audiosuite duplicates "D:\Music" --dry --threshold 0.08 --json
audiosuite duplicates "D:\Music" --dry --exact only
```

### Tag Field Updater

Scan and update tag fields - by default replacing a bare `/` in a tag value
with `; ` - and record an undo batch so the whole run can be reverted.

```bash
audiosuite tag-update <directory> [--no-plugin-tags] [--dry] [--json] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — Compute and report the rewrites only, or write them (default: live); with a filename source or saved template the run is a dry run unless `--live` is passed
- `--no-plugin-tags` — skip tag processors contributed by enabled plugins (default: plugins run)
- `--pattern TEXT` — filename pattern tried in order, repeatable; using one switches to the filename source and overrides any saved source for this run only
- `--action-group NAME` — load a named pattern set saved in the suite config; its saved fill choice applies unless `--only-fill-blanks`/`--overwrite` is given
- `--save-action-group NAME` — save this run's patterns under this name
- `--list-action-groups` — list the saved action groups and exit
- `--only-fill-blanks` / `--overwrite` — keep a tag that already has a value (default), or replace it; overrides the saved choice for this run only
- `--template NAME` — run a saved rule template of ordered conditional field rules (dry run unless `--live`); cannot be combined with `--pattern` or `--action-group`; omitted, a saved template wins over a saved filename mode
- `--preview` — with `--template`, force a dry run and print the file / field / before / after / rule table
- `--save-template NAME` with repeatable `--rule JSON` — validate and save a rule template
- `--list-templates` — list the saved rule templates and exit
- `--delete-template NAME` — delete a saved rule template and exit

With `--dry` the rewrites are computed and reported but nothing is written: no
file is saved and no undo record is created. With a filename pattern the run is
a dry run unless `--live` is passed, and it prints the parsed fields for every
file so a mis-parse is visible before it is written.

The window, the Master Driver card and this command share one saved value for
Rule template, Saved group, Tag from filenames, Filename patterns and Only fill
blank tags in `audio_suite_config.json`. An omitted optional flag uses the saved
value: a saved rule template wins over a saved filename mode, which wins over
the slash rule; a saved fill choice applies to filename mode and templates. An
explicit flag overrides only its own setting for that run and is not saved.

**Examples:**

```bash
audiosuite tag-update "D:\Music" --dry
audiosuite tag-update "D:\Music" --live
audiosuite tag-update "D:\Music" --no-plugin-tags --json
audiosuite tag-update "D:\Music" --pattern "%track%. %artist% - %title%" --dry
audiosuite tag-update "D:\Music" --pattern "%artist% - %title%" --live
audiosuite tag-update "D:\Music" --action-group Bandcamp --live
audiosuite tag-update "D:\Music" --list-action-groups
audiosuite tag-update "D:\Music" --template GenreClean --preview
audiosuite tag-update "D:\Music" --template GenreClean --live
```

### Tag Editor

Edit tag fields, or import a CSV of per-file edits. Single-file mode writes
one field, including the extended Tag Editor fields (`disc`, `artwork`,
`lyrics`, `synced_lyrics` and `custom:NAME`) and ` | ` multi-value cells;
CSV mode takes a library directory and applies the edits the CSV records.

```bash
audiosuite tag-edit PATH --field FIELD --value TEXT [--dry] [--json]
audiosuite tag-edit DIRECTORY --csv EDITS.csv [--dry] [--json]
audiosuite tag-edit TARGET --copy-from REFERENCE --fields FIELD[,FIELD...] [--dry] [--json]
audiosuite tag-edit PATH --lookup {musicbrainz,discogs,both} [--query TEXT] [--candidate N] [--fields LIST] [--dry] [--json]
```

**Options:**

- `--dry` / `--live` — Preview the edit, or write it (default: live)
- `--field FIELD` — field to write in single-file mode: a core key or label, `disc`, `artwork`, `lyrics`, `synced_lyrics`, or `custom:NAME`
- `--value TEXT` — new field value
- `--clear` — remove the field instead of setting it
- `--csv PATH` — import a CSV of per-file edits; the command's path argument must then be a library directory
- `--lookup {musicbrainz,discogs,both}` — search the online metadata providers for one file; lists candidates and their current-to-proposed fields without writing
- `--query TEXT` — free-text lookup query; defaults to the file's artist, title and album tags
- `--candidate N` — apply the one-based Nth lookup candidate through the normal edit path; optional `--fields` limits the proposed fields applied
- `--fields LIST` — comma-separated fields to copy (with `--copy-from`) or apply (with `--lookup --candidate`)

**Examples:**

```bash
audiosuite tag-edit /Music/track.mp3 --field title --value "New Title"
audiosuite tag-edit /Music/track.mp3 --field comment --clear --dry
audiosuite tag-edit /Music/track.mp3 --field "custom:MY_FIELD" --value "value"
audiosuite tag-edit /Music/track.mp3 --field artwork --value cover.jpg
audiosuite tag-edit /Music --csv /Music/edits.csv --dry
audiosuite tag-edit /Music --copy-from /Music/ref.flac --fields title,artist,album --dry
audiosuite tag-edit /Music/track.mp3 --lookup both
audiosuite tag-edit /Music/track.mp3 --lookup musicbrainz --candidate 1 --fields artist,album,year --live
```

### Stem Separator

Separate audio files into stems with Demucs, an optional extra installed by
`uv sync --extra ml`. The default model splits into vocals, drums, bass and
other; `htdemucs_6s` adds guitar and piano, and `--two-stem` writes the vocal
and the summed instrumental.

The command shares the standalone window's saved settings. An omitted option
uses the saved value from that store; a given option overrides the saved value
for that run only and never saves. If no output folder is given and none is
saved, the command stops with a clear error that names the output folder.

```bash
audiosuite stems <directory> [--output-dir DIR] [--model NAME] [--stems LIST] [--two-stem | --no-two-stem] [--format FMT] [--bit-depth DEPTH] [--sample-rate RATE] [--mix | --no-mix] [--device DEVICE] [--recursive | --no-recursive] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — List the stems that would be written, or run the separation (default: live)
- `--recursive` / `--no-recursive` — also separate supported audio files in subfolders, keyed by their own track name; omitted uses the saved scope
- `--output-dir DIR` — directory the per-track stem folders are written into; omitted uses the saved Stem output folder, and a blank result is an error
- `--model [htdemucs|htdemucs_ft|htdemucs_6s]` — Demucs model; omitted uses the saved model (default: htdemucs)
- `--stems LIST` — comma-separated stems to export; omitted uses the saved stem selection, or every stem of the model when none is saved
- `--two-stem` / `--no-two-stem` — export two stems instead: vocals and instrumental, or the model's stems; an instrumental that would clip is scaled by its peak and the gain is reported; omitted uses the saved switch
- `--format [wav|flac]` — output format for the stems and the mix; omitted uses the saved format (default: wav)
- `--bit-depth [source|16|24]` — output bit depth; `source` matches the input file; omitted uses the saved bit depth (default: 16)
- `--sample-rate [model|source]` — output sample rate; `source` matches the input; omitted uses the saved sample rate (default: model)
- `--mix` / `--no-mix` — also write the mix (`mix.wav` or `mix.flac`), the sum of the exported stems, or write no mix; omitted uses the saved switch (default: no-mix)
- `--device [auto|cpu|cuda]` — compute device; `auto` uses CUDA when torch reports it usable; omitted uses the saved device (default: auto)

**Examples:**

```bash
audiosuite stems "D:\Music\Album" --output-dir "D:\Music\Stems" --dry
audiosuite stems "D:\Music\Album" --output-dir "D:\Music\Stems" --model htdemucs_ft --mix
audiosuite stems "D:\Music\Album" --output-dir "D:\Music\Stems" --model htdemucs_6s --stems guitar,piano --format flac --bit-depth 24
audiosuite stems "D:\Music\Album" --output-dir "D:\Music\Stems" --two-stem --format flac
audiosuite stems "D:\Music\Album" --output-dir "D:\Music\Stems" --sample-rate source --bit-depth source
audiosuite stems "D:\Music" --output-dir "D:\Music\Stems" --recursive --dry
audiosuite stems "D:\Music\Album" --no-two-stem --no-mix --dry
```

### Library Statistics Dashboard

Scan a library and report aggregate tag statistics. Read-only: no tag and no
audio byte is ever written. The window, Master Driver card, launcher and
command share one saved value for the scan mode, the five export paths and the
Camelot switch: omitted mode, `--export-csv`, `--export-json` and `--camelot`
options use the saved value, and given options override only that run without
saving.

```bash
audiosuite stats <directory> [--incremental/--full] [--refresh] [OPTIONS]
```

**Options:**

- `--incremental` / `--full` — `--incremental` uses the SQLite cache and re-reads only changed files; `--full` turns incremental off and reads without the cache. With neither this flag nor `--refresh`, the saved Scan Mode applies (Incremental Scan when none is saved)
- `--refresh` — full re-scan that rebuilds the cache from scratch (the saved Full Scan mode)
- `--export-csv PATH` — write per-file metadata as a CSV spreadsheet; omitted uses the saved CSV path when one is set
- `--export-json PATH` — write the full report as a JSON file; omitted uses the saved JSON path when one is set
- `--export [m3u|csv|html|rekordbox]` — export the scan as a playlist, a column-aware CSV, a self-contained HTML page, or a Rekordbox XML `DJ_PLAYLISTS` collection for Rekordbox and Engine DJ (default: no export)
- `--export-path PATH` — where `--export` writes; defaults to `<folder>_library.<ext>` beside the scanned folder (`<folder>_library.xml` for rekordbox)
- `--export-columns NAMES` — comma-separated columns for a csv/html export (path, format, artist, title, album, album_artist, track, disc, year, genre, bpm, key, camelot, mood, tempo_marking, duration); refused for m3u and rekordbox
- `--camelot` / `--no-camelot` — add the Camelot key column to the CSV/HTML export, or suppress a saved tick (appends to the original CSV columns; an explicit `--camelot` is refused with m3u or rekordbox); omitted uses the saved Camelot setting for CSV/HTML only, so a saved tick never affects or fails an m3u or rekordbox export
- `--qc` — add the nine QC columns (loudness, loudness range, true peak, sample peak, crest factor, DC offset, phase, clipped samples, dropouts) and the worst-offender section to a csv/html export; measures every file, so it is off unless given
- `--qc-csv PATH` — write the per-file QC table as CSV on its own, without an export; each row names its `channel_layout` and BS.1770 `loudness_weighting`
- `--qc-json PATH` — write the per-file QC table, counts and worst offenders as JSON, with the same layout and weighting fields on every row
- `--qc-workers N` — how many files the QC measurement reads at once (empty: half the CPU cores, capped at 8)
- `--completeness` — also report tag completeness for BPM, key, genre, mood, artwork and ReplayGain
- `--detail [title|artist|album|track_number|year|bpm|key|genre|mood|tempo_marking|album_art|replaygain]` — with `--completeness`, list the files missing the given tag
- `--trend` — show the recorded completeness trend for this directory
- `--history-limit N` — snapshots to show with `--trend` (default: 12)
- `--no-history` — do not record this run's completeness snapshot
- `--no-plugin-analysis` — skip analysis contributions from enabled plugins

**Examples:**

```bash
audiosuite stats "D:\Music" --completeness
audiosuite stats "D:\Music" --incremental --completeness --detail bpm --json
audiosuite stats "D:\Music" --trend --history-limit 6
audiosuite stats "D:\Music" --export-csv "D:\Reports\library.csv" --json
audiosuite stats "D:\Music" --export m3u --export-path "D:\Music\mix.m3u"
audiosuite stats "D:\Music" --export csv --export-columns path,artist,title,camelot
audiosuite stats "D:\Music" --export html --camelot
audiosuite stats "D:\Music" --export rekordbox --export-path "D:\Music\collection.xml"
```

`--export rekordbox` writes the Rekordbox XML format version `1.0.0`: a
`COLLECTION` of `TRACK` elements and a `PLAYLISTS` tree in album-then-track
order, each `TRACK` carrying `Name`, `Artist`, `Album`, `Genre`, `TotalTime`,
`AverageBpm`, `Tonality` and a `Location` of `file://localhost/` plus the
URL-quoted absolute forward-slash path. Columns, `--camelot` and `--qc` are
refused for this export. The XML has been validated by tests only; a manual
import into Rekordbox or Engine DJ has not been recorded.

### Spectral Viewer

Render FFT spectrograms for one file or a whole directory. Read-only with
respect to the audio: nothing is retagged or re-encoded, and the only files
written are PNG images. `--dry` lists the images it would write and writes
none of them. The window, Master Driver card, launcher and command share one
saved value for the export folder, time window, maximum frequency, colour
range, FFT size and colour map: omitted options use the saved value, and given
options override only that run without saving.

```bash
audiosuite spectrogram PATH [--output-dir DIR] [OPTIONS]
```

**Options:**

- `--dry` / `--live` — List the images that would be written, or render them (default: live)
- `--output-dir DIR` — directory for the PNGs; omitted uses the saved export folder, or beside each source file when that is blank
- `--n-fft N` — FFT window size in samples; omitted uses the saved value; 256 to 16384 in steps of 256 (default: 2048), and an off-step or out-of-range value is refused
- `--hop-length N` — samples between successive frames (default: 512)
- `--start SEC` — window start in seconds; omitted uses the saved value (default: 0.0)
- `--end SEC` — window end in seconds; `0` runs to the end, capped at 600 seconds; omitted uses the saved value (default: 0.0)
- `--max-freq HZ` — highest frequency to show; `0` is Nyquist; omitted uses the saved value (default: 0.0)
- `--db-range DB` — colour floor in dB below the peak; omitted uses the saved value; 10 to 140 in steps of 5 (default: 80.0), and an off-step or out-of-range value is refused
- `--cmap NAME` — `magma`, `inferno`, `viridis`, `plasma` or `gray`; omitted uses the saved value (default: magma)

**Examples:**

```bash
audiosuite spectrogram "D:\Music\Album\01 Track.flac" --dry
audiosuite spectrogram "D:\Music\Album" --output-dir "D:\Spectrograms"
audiosuite spectrogram "D:\Music\Album" --start 30 --end 60 --max-freq 12000 --cmap viridis
```

### Tag-Based File Reorganizer

Move or copy audio files into a folder hierarchy built from their tags.

```bash
audiosuite reorganize <directory> --output-dir DIR [--action copy|move] [OPTIONS]
```

**Options:**

- `--output-dir DIR` — destination directory
- `--action [copy|move]` — defaults to the saved configuration, or `copy` when none is saved
- `--specific-pattern PATTERN` — folder pattern for specific-artist albums
- `--various-pattern PATTERN` — folder pattern for Various Artists albums

**Examples:**

```bash
audiosuite reorganize "D:\Music\Unsorted" --output-dir "D:\Music\Sorted" --dry
audiosuite reorganize "D:\Music\Unsorted" --output-dir "D:\Music\Sorted" --action move --json
```

### Track Splitter

Split each recording in a folder at its silent gaps, writing numbered tracks to
an output folder. The gaps come from FFmpeg's own `silencedetect` filter and the
cuts are sample-accurate re-encodes at the source's bit depth. Leading and
trailing silence is discarded rather than written as a track.

```bash
audiosuite split <directory> [--output-dir DIR] [--min-silence MS] [--silence-db DB] [--min-track MS] [--boundary midpoint|start|end] [--naming PATTERN] [--cue|--no-cue] [--dry|--live] [--json]
```

**Options:**

- `--output-dir DIR` — folder the tracks are written to; unset means a `split` subfolder beside the source (default: source dir)
- `--min-silence MS` — shortest silent run treated as a boundary (default: 700)
- `--silence-db DB` — level at or below which audio counts as silence, relative to full scale (default: -45)
- `--min-track MS` — shortest track kept; a shorter fragment merges into its neighbour (default: 5000)
- `--boundary [midpoint|start|end]` — where inside a silent gap the cut lands (default: midpoint)
- `--naming PATTERN` — output filename pattern with `{track}`, `{title}`, `{album}` and `{artist}` (default: `{track:02d} - {title}`)
- `--cue` / `--no-cue` — write a CUE sheet describing the source image's track starts (default: cue written)
- `--dry` / `--live` — plan the tracks and report them without writing any audio, or write them (default: live)

**Examples:**

```bash
audiosuite split "D:\Music\Live" --dry
audiosuite split "D:\Music\Live" --min-silence 400 --silence-db -40 --min-track 2000
audiosuite split "D:\Music\Live" --output-dir "D:\Music\Live\tracks" --boundary start
audiosuite split "D:\Music\Live" --no-cue --json
```

### Audio Joiner

Join a folder's recordings into one output, in the order you name, with an
optional crossfade or a gap of silence between segments. A crossfade is an
equal-power blend; a gap inserts silence. Asking for both at once is refused.
When every segment already matches the first file's codec, sample rate and
channel count and no boundary processing is asked for, the audio streams are
copied instead of re-encoded; otherwise every segment is re-encoded to the
first file's rate and channels. The output keeps the first segment's tags.

```bash
audiosuite join <directory> [--order A,B,C] [--output FILE] [--gap-ms MS] [--crossfade-ms MS] [--copy|--no-copy] [--dry|--live] [--json]
```

**Options:**

- `--order A,B,C` — file names in join order, separated by commas; a name that itself contains a comma is still one entry, because the split is confirmed against the folder's files; empty joins every supported file in sorted order (default: every file, sorted). Omitting the option uses the saved order; a given value overrides it for this run only and is never saved
- `--output FILE` — output path; unset writes `<first segment>_joined` beside the sources in the first segment's format; a name the filesystem accepts is used as typed, and only characters no filesystem can hold are refused. Omitting the option uses the saved output; a given value overrides it for this run only and is never saved
- `--gap-ms MS` — silence inserted at every boundary, in milliseconds (default: 0). Values run from 0 to 10,000 in steps of 100; any other value is refused with a message. Omitting the option uses the saved value; a given value overrides it for this run only and is never saved
- `--crossfade-ms MS` — equal-power crossfade length at every boundary, in milliseconds (default: 0); cannot be combined with `--gap-ms`. Values run from 0 to 10,000 in steps of 100; any other value is refused with a message. Omitting the option uses the saved value; a given value overrides it for this run only and is never saved
- `--copy` / `--no-copy` — copy the audio streams when every segment already matches, or always re-encode (default: copy when compatible). Omitting the option uses the saved switch; a given flag overrides it for this run only and is never saved
- `--dry` / `--live` — report the plan and the joined length without writing, or write the file (default: live)

**Examples:**

```bash
  audiosuite join "D:\Music\Live" --dry
audiosuite join "D:\Music\Live" --order 01-intro.flac,02-theme.flac --output "D:\Music\Live\set.flac"
audiosuite join "D:\Music\Live" --crossfade-ms 2500 --json
```

### Undo Tag Edits

Undo Tag Edits restores the tags a batch run changed. It has its own window
(`Undo_Tag_Edits.pyw`) and a CLI in `utilities/undo.py`, not an `audiosuite`
sub-command, because it operates on the shared undo database rather than on a
directory of audio:

```bash
python utilities/undo.py list [--limit N]
python utilities/undo.py show <batch_id>
python utilities/undo.py undo <batch_id>
```

See **Undo Batch** at the end of this reference for the batch model and the
`--db` option.

### Channel Tools

Apply one channel rule to a folder in place: a mono downmix in either of its two
calibrations, dual mono, phase inversion, mid/side encode or decode, stereo
width, and the published ITU-R BS.775 surround fold. The file's tags, sample rate and bit depth survive, and a dry run reports
the rule without writing.

```bash
audiosuite channels <directory> [--operation ID] [--width PERCENT]
    [--source-channel left|right] [--invert left|right|both]
    [--recursive|--no-recursive] [--dry|--live] [--json]
```

**Options:**

- `--operation ID` - `mono_mean`, `mono_minus3db`, `dual_mono`, `invert_phase`, `ms_encode`, `ms_decode`, `width`, `downmix_bs775` (default: `mono_mean`)

Omitting `--operation` applies the operation the last run used; `mono_mean` is
the fallback when nothing has been saved.
- `--width PERCENT` - stereo-width percentage from 0 to 400; only `width` reads it, and 100 is the identity (default: 100)
- `downmix_bs775` reads no parameter: it folds a 5.0 or 5.1 source to stereo with ITU-R BS.775 (`L = FL + 0.707 FC + 0.707 BL`, `R = FR + 0.707 FC + 0.707 BR`), leaves the LFE out and applies the 7.66 dB headroom attenuation it reports.
- `--source-channel left|right` - the channel `dual_mono` copies to both sides (default: left)
- `--invert left|right|both` - the side `invert_phase` negates (default: both)
- `--recursive` / `--no-recursive` - read sub-folders as well as the selected folder, or keep to one level
  (default: off; omitting it uses the saved choice)
- `--dry` / `--live` - report the rule and write nothing, or rewrite the audio in place (default: live)

**Examples:**

```bash
audiosuite channels "D:\Music\Live" --dry
audiosuite channels "D:\Music\Live" --operation mono_minus3db --live
audiosuite channels "D:\Music\Live" --operation width --width 150 --json
audiosuite channels "D:\Music\Surround" --operation downmix_bs775 --live
```

### Pitch / Time

Change every file's playback speed (pitch unchanged) or its pitch (length
unchanged), writing each result beside its source under a name that carries the
setting. The source's sample rate, channel count, bit depth and tags are kept,
and the source file is never modified. Omitted options use the saved Pitch /
Time setting: with neither option, the command follows the saved mode and
value; `--rate` selects tempo mode, and `--semitones` selects pitch mode.
Naming both is a usage error, and a given option overrides only that run and
saves nothing. A setting that asks for no change skips every file and reports
why.

```bash
audiosuite pitchtime <directory> [--rate FACTOR] [--semitones N]
    [--dry|--live] [--json]
```

**Options:**

- `--rate FACTOR` - tempo mode: playback speed factor, `1.25` playing a `1.000 s` file in `0.800 s` at the same pitch; accepted range `0.25` to `4.0` in steps of `0.05`; cannot be combined with `--semitones`
- `--semitones N` - pitch mode: shift in semitones, `12` an octave up, with the length unchanged; accepted range `-24` to `24` in steps of `0.1`; cannot be combined with `--rate`
- `--dry` / `--live` - read and measure every file without writing, or write the results (default: live)

**Examples:**

```bash
audiosuite pitchtime "D:\Music\Rehearsal" --rate 1.25
audiosuite pitchtime "D:\Music\Set" --semitones -2 --dry
audiosuite pitchtime "D:\Music\Set" --rate 0.9 --json
```

### Waveform Editor

Edit a recording's waveform: crop, delete, copy, paste, fade, change gain or
peak-normalise. `audiosuite waveform` is the headless command: give one audio
file or a folder; a folder is scanned recursively in sorted order. The
`Waveform_Editor.pyw` launcher accepts the same path and options but opens the
editing window instead of writing. The window shows one waveform per channel,
drag selection, edit buttons, a script box, undo and redo, A/B preview with
optional level matching, Save As, Save over original with Undo save, and Dry
run. `--edit` pre-fills the window's script box without applying it. An edit
script is one or more edits separated by commas; repeat `--edit` or put commas
inside one value. At least one edit is required. Each edit works on the audio
left by the previous edit. The window, card, launcher and command share one
saved value for the edit script, in-place switch, output folder and output
format: omitted options use the saved value, and given options override only
that run without saving.

```bash
audiosuite waveform PATH [--edit SPEC ...] [--dry|--live]
    [--output-dir DIR] [--format auto|wav|flac]
    [--in-place|--no-in-place] [--json]
```

**Edits:** `crop:START-END`, `delete:START-END`, `copy:START-END`, `paste:AT`,
`fade-in:START-END[:linear|equal_power]`,
`fade-out:START-END[:linear|equal_power]`, `gain:DB[:START-END]` and
`normalise:TARGET_DB[:START-END]`. Times are seconds; `end` is the current end
of the buffer. The clipboard belongs to one file.

**Options:**

- `--edit SPEC` - one edit; repeatable and accepts comma-separated edits; at least one is required and a saved script is not used when it is omitted
- `--output-dir DIR` - destination folder for copies; omitted uses the saved output folder, or beside each source file when that is blank; a copy is named `<stem>_edited.<fmt>`
- `--format auto|wav|flac` - output format for copies; omitted uses the saved output format; `auto` keeps WAV as WAV, FLAC as FLAC and writes other containers as FLAC (default: auto)
- `--in-place` / `--no-in-place` - rewrite each WAV or FLAC source with an undo snapshot first, or force copies for this run; omitted uses the saved in-place switch; cannot be combined with `--output-dir` or an explicit `--format`
- `--dry` / `--live` - validate, decode and measure without writing, or write the results (default: live)
- `--json` / `--text` - emit JSON output (default: text)

**Examples:**

```bash
audiosuite waveform "D:\Music\Set" --edit crop:2-90 --edit fade-out:84-90
audiosuite waveform "D:\Music\Set" --edit delete:0-2,gain:-3 --dry
audiosuite waveform "D:\Music\Set" --edit normalise:-1 --format flac --output-dir "D:\Out"
audiosuite waveform "D:\Music\Set\track.flac" --edit fade-in:0-2:equal_power --in-place
```

**Window launcher:**

```bash
Waveform_Editor.pyw [path] [--edit SPEC ...] [--output-dir DIR]
    [--format auto|wav|flac] [--in-place|--no-in-place] [--dry|--live]
```

With no arguments the window opens on its saved Edit script, in-place switch,
output folder and output format. A path opens that file, or a folder's first
supported audio file. `--edit`, `--output-dir`, `--format` and
`--in-place`/`--no-in-place` override only the given settings for this run and
leave the saved values alone; `--output-dir`, `--format` and in-place seed the
Save As suggestion, the Dry run plan and a status-bar launch note. `--dry` and
`--live` are the Master Driver handshake flags; a `--dry` launch adds a
status-bar note, the window writes nothing automatically and saves only when
you click Save As or Save over original. Invalid options are refused before
the window opens.

## Suite commands

### doctor

Check that the installation maps every package in the checkout. It reports the
installed and checkout versions, how many first-party packages resolve from
this checkout, every CLI command a stale install would take down, the
interpreter a launcher would run under, and whether each optional extra
(Demucs, RNNoise, DPDFNet) imports there. It takes no directory and exits 1 when the
install is wrong. An installation made by the installer carries no pip
package record, so its version is read from the `pyproject.toml` the copy
ships and shown beside the words `from pyproject.toml`; such a copy passes
the version check when its packages all resolve.

It also prints the installation root and, beside it, the rule that answered:
the `AUDIOSUITE_ROOT` override, the directory a one-file build unpacked into,
the frozen executable's folder, or the source checkout. A root you did not
expect is usually the reason a later line looks wrong, and the rule says
where to look. Under that root it lists the files the suite owns beside
itself - the shared config, `logs/`, `plugins/`, the user guides, `fpcalc.exe`,
`discid.dll`, `pyproject.toml` and `CHANGELOG.md` - marked `[OK]` or
`[MISSING]`. Those are reported, not gated: a fresh checkout has no config or
`logs/` until the first run creates them, so they never change the exit
status.

```bash
audiosuite doctor [--json]
```

**Examples:**

```bash
audiosuite doctor
audiosuite doctor --json
```

### plugins

Inspect and enable third-party plugins discovered under `plugins/`. Discovery
reads each `MANIFEST.toml` without importing plugin code, so a broken plugin
cannot take down `audiosuite --help`; enablement is stored in the shared
`audio_suite_config.json`.

```bash
audiosuite plugins list [--json]
audiosuite plugins enable PLUGIN_ID [--json]
audiosuite plugins disable PLUGIN_ID [--json]
```

**Examples:**

```bash
audiosuite plugins list
audiosuite plugins enable example_plugin
audiosuite plugins disable example_plugin --json
```

`audiosuite example` is the bundled example plugin's own command (count the
audio files in a folder and report the tags they carry); it exists only while
that plugin is enabled.

### licences

Print the licence texts this installation ships: the suite's own GPL-3.0 licence
and third-party notices, plus the GNU LGPL 2.1 text, Chromaprint's notice and
the bundled-binary provenance record that the installer stages into a
`licenses` folder beside the program files. A source checkout is read from
`packaging/licenses/`, so the command works before an installer has been built.
It takes no directory and reports only what this copy actually carries.

```bash
audiosuite licences [--json]
```

**Examples:**

```bash
audiosuite licences
audiosuite licences --json
```

Text mode prints each document's title and full text. `--json` publishes the
inventory instead - `licence_dir` and one entry per document with its title,
file name and character count - so a script that wants the bytes reads the file
the payload names. A build that carries no texts says so and exits 0; a text
that exists but cannot be read counts as an error and exits 1.

## CUE sheet commands

Parse, generate, and split `.cue` sheets. The `cue` group has three sub-commands:

- `parse` — Inspect an existing sheet's track layout and timestamps.
- `generate` — Build a sheet that matches the audio tracks in a folder or a single file. Its window is the **CUE Sheet Generator**.
- `split` — Split a single-file audio image into per-track files using a sheet (lossless `-c copy`).

### CUE Sheet Generator

The generator has a window of its own, `CUE_Sheet_Generator.pyw`, and the
window and `cue generate` build the sheet through one shared implementation:
select a folder, name the sheet, and the run writes the same text the command
below writes. The window, Master Driver card and command share one saved set of
options: **Sheet file (optional):**, **Album title:** and **Album artist:**. With
no matching option the command uses the saved value; a given option overrides
it for that run and saves nothing. The command is the documented entry point;
the window adds the run report and a dry run. The window is also a Master
Driver batch step: it takes the driver's folder, run mode and Auto Start/Auto
End pair, and writes the same sheet and report the command does — the batch
needs no second command.

### cue parse

```bash
audiosuite cue parse CUE_FILE [--json]
```

Text mode prints a compact track table. `--json` emits the full parsed
structure including REM comments, ISRC codes, PREGAP/POSTGAP and index
timestamps in milliseconds.

**Examples:**

```bash
audiosuite cue parse "D:\Music\Album\Album.cue"
audiosuite cue parse "D:\Music\Album\Album.cue" --json
```

### cue generate

```bash
audiosuite cue generate TARGET [-o FILE] [--title TEXT] [--artist TEXT] [--json]
```

`TARGET` is a directory of ripped track files or a single audio file. A
directory writes `album.cue` next to its tracks by default, and a single audio
file writes `<stem>.cue` beside it. Omitting `--output`, `--title` or
`--artist` uses the saved CUE Sheet Generator value shared with the window and
the Master Driver card; giving one overrides it for that run only and saves
nothing, and a blank value clears the saved setting for that run (a blank
`--output` writes the default path). Each track file becomes its own `FILE` block with one `TRACK`, numbered
from the file's track tag, then from a `NN - Title.ext` filename prefix, then
from its position; titles and artists are read from the same tags. A duplicate
track number is refused with both filenames named, and no sheet is written.

The **CUE Sheet Generator** window (`CUE_Sheet_Generator.pyw`) writes this same
sheet through the same builder, so the command line and the window cannot
describe one folder two ways. `--json` reports the written path (`cue_path`),
the sheet's track count (`tracks`) and the album title (`title`) alongside the
shared counters, so a caller can split the sheet it just made without reading
it back.

**Options:**

- `-o, --output FILE` — Destination `.cue` path; omit it to use the saved Sheet file, or pass a blank value to write the default path for this run (`album.cue` next to a directory, `<stem>.cue` beside a single file)
- `--title TEXT` — Album title for the generated sheet; omit it to use the saved Album title
- `--artist TEXT` — Album artist (`PERFORMER`) for the generated sheet; omit it to use the saved Album artist
- `--json` / `--text` — Emit JSON output (default: text)

**Examples:**

```bash
audiosuite cue generate "D:\Music\Album"
audiosuite cue generate "D:\Music\Album" --title "Greatest Hits" --artist "The Band"
audiosuite cue generate "D:\Music\Album\01 Song.flac" -o out.cue
audiosuite cue generate "D:\Music\Album" --json
```

### cue split

```bash
audiosuite cue split CUE_FILE [-o DIR] [--ffmpeg EXE] [--json]
```

Each track is cut losslessly from the image at its `INDEX 01` timestamp and
tagged with the sheet's title / performer.

**Options:**

- `-o, --output-dir DIR` — Destination folder (default: alongside the CUE sheet)
- `--ffmpeg TEXT` — FFmpeg executable (name on PATH or absolute path)
- `--json` / `--text` — Emit JSON output

**Examples:**

```bash
audiosuite cue split "D:\Music\Album\Album.cue"
audiosuite cue split "D:\Music\Album\Album.cue" -o "D:\Music\Album\Tracks"
```

## All Commands

Every command the CLI ships, including the suite commands that operate on the
installation rather than on a folder of audio. Only tools with a CLI command
appear in the table: Artwork Extractor is represented by its two suite
commands (`artwork extract`, `artwork report`) and Undo Tag Edits has no row
at all. Each tool's own section above documents its flags.

| Command | Tool | Category |
|---|---|---|
| `album-art` | Album Art Sync | Enrich |
| `album-genre` | Album Genre Tagger | Enrich |
| `artnormalize` | Album Art Normalizer | Util |
| `artwork extract` | Artwork extract | Suite |
| `artwork report` | Artwork report | Suite |
| `asx-extract` | ASX Playlist Extractor | Util |
| `declip` | Restoration (Declip) | Util |
| `duplicates` | Duplicate Finder | Util |
| `bpm` | BPM Analyzer | Enrich |
| `cd-rip` | CD Ripper | Util |
| `convert` | Music Format Converter | Util |
| `cue generate` | CUE Sheet Generator | Suite |
| `cue parse` | CUE sheet parser | Suite |
| `cue split` | CUE sheet splitter | Suite |
| `doctor` | Install check | Suite |
| `example` | Example Tool (plugin) | Plugin |
| `fingerprint` | Audio Fingerprinter | Enrich |
| `genre-sync` | Genre Sync | Enrich |
| `key` | Key Detector | Enrich |
| `licences` | Third-party licences | Suite |
| `lyrics` | Lyrics Manager | Enrich |
| `mood-analyzer` | Mood Analyzer | Enrich |
| `plugins disable` | Plugin manager | Suite |
| `plugins enable` | Plugin manager | Suite |
| `plugins list` | Plugin manager | Suite |
| `refine` | Audio Refinery | Refinery |
| `reorganize` | Tag-Based File Reorganizer | Util |
| `replaygain` | ReplayGain Analyzer | Enrich |
| `scrub` | Metadata Scrubber | Enrich |
| `spectral` | Spectral Repair | Util |
| `spectrogram` | Spectral Viewer | Util |
| `join` | Audio Joiner | Util |
| `pitchtime` | Pitch / Time | Util |
| `channels` | Channel Tools | Util |
| `waveform` | Waveform Editor | Util |
| `split` | Track Splitter | Util |
| `stats` | Library Statistics Dashboard | Util |
| `stems` | Stem Separator | Util |
| `tag-edit` | Tag Editor | Util |
| `tag-update` | Tag Field Updater | Util |
| `tempo` | Tempo Analyzer | Enrich |

Undo Tag Edits is the one tool without a row: it operates on the shared undo
database through `utilities/undo.py`, documented under **Undo Batch**.

## Headless / Scripting

The CLI is the headless face of the suite: no window is created, and each command
imports and runs the same processor class the GUI uses, so a result does not
depend on which face you chose. This section covers what is shared by **every**
command; the per-command sections above cover each command's own flags, and the
`All Commands` table is the authoritative list — a tool that is not in it has no
CLI command yet and runs through its `.pyw` launcher or the Master Driver.

### Running it

`uv run audiosuite …` from the checkout is the supported form: it executes the
dependency graph pinned in `uv.lock` against an editable install of these
sources, so the command list always matches the tree. Without `uv`, invoke the
module directly:

```bash
python -m audio_suite_shared.cli_app --help
```

### Running from a music player (MusicBee, foobar2000)

A player runs `audiosuite` as an external command, so point that command at the
**album folder** and start it **once per album**. One run per folder is
enforced: every writing command takes the folder's lock before it reads a file,
so a player that starts a command for each selected track leaves the first run
doing the work and refuses the rest - each of those exits 1 and writes nothing.

Only one command window stays open. Windows creates a console window for every
launched console program, so a ten-track selection used to open ten windows
with one of them doing the work; a launch now hides its own window straight
away, and the run that takes the album shows one, so the only window you see is
the run that is working.

A refused launch is hidden while it happens, so it is recorded instead. The
message names the run holding the folder, the exit status is 1, and the line is
written to `logs/audio_suite.log` (the suite log) and `logs/audiosuite_cli.log`
(that command's own log); with `--json` the usual fatal document is printed. A
run started from a window or the Master Driver records the same refusal in that
tool's own log, and the Master Driver also marks the step refused in its batch
report.

### Grammar

```
audiosuite <command> [OPTIONS] DIRECTORY
```

Most commands take a `DIRECTORY` to scan. The exceptions are `cd-rip` (a
drive, e.g. `D:`), `tag-edit` (a file, a library directory, or a target with
`--copy-from`), `spectrogram` (a file or a directory), `cue parse`/`cue split`
(a `.cue` file), and `doctor`, `plugins` and `licences`, which take none.

### Options every command accepts

- `--dry` / `--live` — analyse and report without writing, or write the result (default: live)
- `--json` / `--text` — one JSON document on stdout, or the human-readable report (default: text)
- `--parallel` / `--no-parallel` — process-level parallelism for CPU-bound stages (default: off)
- `--workers N` — worker count for the parallel path; each command's `--help` prints its own resolved default
- `--end` / `--no-end` — close the command window when the run finishes, or keep it open until you press Enter, for a window a player opened for `audiosuite` (given after the command: `audiosuite bpm "D:\Music" --no-end`; `--noend` is accepted too). `spectrogram`'s `--end` is that command's render window in seconds, so it takes `--no-end` alone.
- `--log-level` — `DEBUG`, `INFO`, `WARNING` or `ERROR`, given **before** the command (default: `WARNING`)
- `--json-schema` — print the locked output schema with a recorded success and failure document per command, then exit (before the command)
- `--version` — print the installed suite version and exit (before the command)

`audiosuite doctor` is the install check: it reports the checkout and installed
versions, resolves every first-party package, names the CLI commands a gap would
take down, and exits 1 when anything is wrong (`doctor --json` publishes the
same findings as one document).

### Exit status

Every command reports the outcome through its exit status, and the status agrees
with the summary it printed:

| Status | Meaning |
|---|---|
| `0` | The run was clean. **Skipped files are not errors** — a folder already in the target format exits 0. |
| `1` | The run finished with at least one per-file error, or it stopped early with a fatal error. The payload's `errors` count matches. |
| `2` | Usage error: an unknown flag, a missing required argument, or a bad value. Click reports it before any work starts. |

A dry run obeys the same rule: `--dry` writes nothing, but an unreadable or
unsupported input is still a real failure, so the status is 1 there too.

```bash
audiosuite convert /Music/tmp --format flac || echo "conversion reported errors"
```

This is the one behaviour change a script may notice: before 2.1.4 a batch that
reported errors still exited 0. The JSON document is unchanged, so a script that
parsed `errors` keeps working; one that relied on the status now sees the same
signal as the summary.

### JSON output

With `--json`, stdout carries **one** document and nothing else: progress and
errors go to stderr, so the output pipes cleanly. The document is written when
the run finishes, not per file — there is deliberately no streaming mode, and
that behaviour is pinned by a test rather than left to convention.

Every document carries `schema_version`, `tool`, `command`, `dry_run`, the
counters (`total`, `processed`, `succeeded`, `skipped`, `errors`), `duration_secs`,
`duration_str`, `log_entries`, and the command's own extras. A recorded example
(`bpm --dry --json` over a one-file folder that could not be analysed):

```json
{
  "schema_version": 1,
  "tool": "bpm",
  "command": "bpm",
  "dry_run": true,
  "total": 1,
  "processed": 1,
  "succeeded": 0,
  "skipped": 0,
  "errors": 1,
  "duration_secs": 5.588,
  "duration_str": "5.6s",
  "log_entries": ["[ERROR] track.wav: BPM detection failed — Audio is too short to analyse (0.05s).\n"],
  "skipped_files": [],
  "error_files": [
    {
      "filename": "track.wav",
      "reason": "Audio is too short to analyse (0.05s).",
      "error_type": "BPMDetectionError"
    }
  ],
  "outside_range_files": [],
  "results": []
}
```

The shape is locked by `audio_suite_shared/cli_schema.json` and validated in CI
against one recording per command, so a script written against this example
keeps working or the gate fails. `--json-schema` prints the whole contract.

### Scripting examples

Collect two analyses and compare their error counts (PowerShell):

```powershell
$bpm = audiosuite bpm "D:\Music\Library" --dry --json | ConvertFrom-Json
$key = audiosuite key "D:\Music\Library" --dry --json | ConvertFrom-Json
Write-Host "BPM errors: $($bpm.errors)  Key errors: $($key.errors)"
```

A full tag-enrichment pass, dry first and live once the report is clean:

```bash
uv run audiosuite bpm /music/library --dry --json
uv run audiosuite key /music/library --dry --json
uv run audiosuite tempo /music/library --dry --scheme Italian --json
uv run audiosuite replaygain /music/library --dry --json
```

Read one counter in a shell pipeline:

```bash
if [ "$(audiosuite bpm /music/library --json | jq '.errors')" -gt 0 ]; then
    echo "BPM analysis reported errors" >&2
fi
```

A weekly scheduled run (cron; on Windows use Task Scheduler with the same
command):

```bash
0 3 * * 0 cd /path/to/AudioSuite-Pro && uv run audiosuite replaygain /music/library --live --json >> /var/log/audiosuite.log 2>&1
```

GUI and CLI differ only in what starts them:

| | GUI (`.pyw` / Master Driver) | CLI (`audiosuite`) |
|---|---|---|
| Window | yes, one per tool or via the control panel | none |
| Batch of tools | sequenced by the Master Driver | one command per invocation; chain them in your shell |
| Mode | Dry Run / Live Update radio | `--dry` / `--live` |
| Progress | tabs, log pane, batch progress bar | stderr, plus the run log |
| Result | the report on screen | the JSON document |
| Undo history | shared batch undo | shared batch undo |

## Standalone Utility Scripts

### Undo Batch

List, inspect, and revert the undo batches written by the suite's batch tools
(for example BPM Analyzer, Tempo Analyzer, ReplayGain Analyzer, Genre Sync,
Metadata Scrubber, Tag Field Updater, Tag Editor, File Reorganizer, Duplicate
Finder, ASX Playlist Extractor and the Audio Refinery). A batch collects every
file a single run touched; `undo` restores the pre-run tags, restores the
original audio bytes for an in-place audio tool (including a normalise
rewrite), reverses file copies and moves, puts back deleted files and removed
playlists, and removes stubs a run wrote. Duplicate Finder's delete and
`asx-stub` handlings, ASX Playlist Extractor playlist removal and the Audio
Normaliser's own rewrite snapshot strictly first: when no batch is active or
the snapshot cannot be recorded, the action is refused and the file is left
untouched. Other in-place tools keep a best-effort snapshot: an unbatched run
still writes without an undo entry.

```bash
python utilities/undo.py list [--limit N] [--db PATH]
python utilities/undo.py show <batch_id> [--db PATH]
python utilities/undo.py undo <batch_id> [--db PATH]
```

Batches live in `~/.audiosuite/undo_log.db` by default.

`--db` may be given before or after the subcommand — both
`undo.py --db PATH list` and `undo.py list --db PATH` select the same
database, and a path given after the subcommand wins. Before iteration-8 C6
the pre-subcommand position was silently overwritten by the subcommand's
default, so the wrong database was read.
