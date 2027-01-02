# Changelog

All notable changes to AudioSuite-Pro are documented in this file.

This file records what a **user** can observe: a tool's behaviour, a flag or a
default, a supported format, an error message, a workflow step, or a measured
speed or size difference. Entries are written in plain English, with British
spelling, so that someone who uses the suite can follow them without reading
the code. Developer-facing changes — the release gate, CI, the tests, tooling,
behaviour-neutral refactors and dependency bumps no output sees — are recorded
in [TECHNICAL_CHANGELOG.md](TECHNICAL_CHANGELOG.md) instead, so a reader
deciding whether to upgrade is not handed them in between.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Versions of the tools are released together with the suite (the single
`version` in `pyproject.toml` covers the whole distribution).

Each section is grouped under `### Added`, `### Changed`, `### Deprecated`,
`### Removed`, `### Fixed` or `### Security`, in that order, with each heading
used once, and every bullet belongs to exactly one of them.

## [Unreleased]

### Changed
- **Audio Refinery's Master Driver REFINE tab now shows the same three
  stage-mode selectors as the standalone Setup tab.** Pop & Click Remover and
  Silence Trimmer / Fader each show `Execution Mode:` (`Dry Run` or
  `Live Update`, default `Live Update`), and Audio Normaliser shows
  `Select Mode:` (`Dry Run`, `Normalize` or `Lossless Normalize`, default
  `Normalize`). The standalone selectors now display their defaults instead of
  a blank box. The selectors are shown greyed and are display-only on both
  surfaces: the run follows the run's `Mode` control, and normalisation also
  follows the `Strategy` selector. The Audio Refinery and Master Driver guides
  describe the selectors.
- **ASX Playlist Extractor window, card and command line now share one saved
  scope setting.** The `Include subfolders` switch on the Setup tab is the
  first control on the Master Driver card, and the card's guide link now reads
  `Guide: Include Subfolders` like the window and the other tools. The scope
  choice shares one saved value between the window, card, launcher and
  `asx-extract`, so the window and card open on what the other last saved; a
  change saves at once, and opening a window or starting a run saves nothing.
  Old nested card values move to the shared store. Presets save and restore
  the scope with the action mode. Omitting `--recursive` uses the saved scope,
  and `--recursive`, `--no-recursive` or a launcher flag overrides only that
  run and saves nothing.
- **Tag Editor's Master Driver card now says it has no batch settings.** The
  card on the Utilities tab keeps no parameter rows and shows the note "Tag
  Editor has no batch settings and opens for interactive editing." The Tag
  Editor guide and the Master Driver guide repeat the note. The card still
  opens the editor with the driver's music directory, mode, auto-start and
  auto-end settings, and the window keeps all of its interactive editing
  controls.
- **Pitch / Time window, card and command line now show the same controls and
  one saved store.** The Master Driver card's `Tempo (rate)` and `Pitch
  (semitones)` radio choices are now `Tempo` and `Pitch`, under the same
  `Change:` caption and beside the same `Tempo rate (factor):` and `Pitch
  shift (semitones):` labels as the standalone window; the live `Setting:`
  line stays under the window's sliders as feedback and does not appear on the
  card. The mode, rate and pitch shift share one saved value between the
  window, card, launcher and `audiosuite pitchtime`, so the window and card
  open on what the other last saved; a change saves at once, and opening a
  window or starting a run saves nothing. Old nested card values move to the
  shared store. Omitted command-line options use the saved setting: with
  neither option, `audiosuite pitchtime` follows the saved mode and value,
  `--rate` selects tempo mode, and `--semitones` selects pitch mode; naming
  both remains a usage error, and a rate outside `0.25` to `4.0` or off the
  `0.05` step, or a shift outside `-24` to `24` or off the `0.1` step, is
  refused before the run starts. A given option, launcher flag or batch value
  overrides only that run and saves nothing.
- **CUE Sheet Generator window, card and command line now share one saved
  store.** The Setup tab's `Sheet file:` caption is now `Sheet file
  (optional):`, matching the Master Driver card and showing that the field is
  optional. The sheet file, album title and album artist share one saved value
  between the window, card, launcher and `audiosuite cue generate`, so the
  window and card open on what the other last saved and the command uses the
  saved value when an option is omitted; a change saves at once, and opening a
  window or starting a run saves nothing. The Browse button on both surfaces
  opens the same save dialog (`Select CUE Sheet File`, `.cue` filter,
  `album.cue` default), starting from
  an existing target when one is set. Old nested card values move to the shared
  store. Omitted command-line options use the saved value: `audiosuite cue
  generate` follows the saved Sheet file, Album title and Album artist, and an
  explicit `--output`, `--title` or `--artist` (including a blank value)
  overrides only that run and saves nothing. The Master Driver card passes all
  three values on every batch run, blanks included, so a cleared card field
  overrides a saved window value for that run.
- **Artwork Extractor window, card and command line now show the same controls
  and one saved store.** The Setup tab now shows `Include subfolders` first,
  above `Sidecar name:` and `Replace an existing sidecar`; its old `Also read
  sub-folders` wording and last-place scope switch are gone, and the label
  matches the Master Driver card and every other tool's scope switch. All three
  settings share one saved value between the window, card, launcher and
  `audiosuite artwork`, so each surface opens on what the other last saved; a
  change saves at once, and opening a window or starting a run saves nothing.
  Old nested card values move to the shared store. Omitted command-line options
  use the saved value: `audiosuite artwork extract` follows the saved sidecar
  name, Replace switch and scope, and `audiosuite artwork report` follows the
  saved scope. The new `--no-force` overrides a saved Replace switch, the
  launcher accepts `--no-force` too, and an explicit `--name`, `--force`,
  `--no-force`, `--recursive` or `--no-recursive` overrides only that run and
  saves nothing. A sidecar name carrying a path is refused before a run starts,
  by the command line, the window and the Master Driver card, with the same
  message.
- **Library Statistics Dashboard window, card and command line now show the
  same controls and one saved store.** Both surfaces show `Scan Mode:`
  (Incremental Scan, Full Scan or Direct Scan, default Incremental Scan),
  followed by the five optional export rows `Export CSV (optional):`,
  `Export JSON (optional):`, `Export M3U (optional):`, `Export HTML
  (optional):` and `Export Rekordbox XML (optional):` with Browse buttons, and
  the `Camelot column` switch, in that order. The window's old `Mode:` caption
  on the scan choice and `Export (optional)` group heading are gone and its
  export labels now carry `(optional)`; the card's old `Camelot column in the
  CSV export` wording is gone. The window's run-controls strip keeps the
  shared `Mode:` choice (Dry Run or Live Update), `Scan Mode:` sits on its own
  line below the strip as on the card, and the caption column fits every label
  so `Export Rekordbox XML (optional):` is not cut off. A Dry Run scan writes
  no export files, and the run report records the Mode and the Scan Mode. All
  seven settings share one saved value between the window, card, launcher and
  `audiosuite stats`, so each surface opens on the value the other last saved;
  a change saves at once, including choosing a path with Browse, and opening a
  window or starting a run saves nothing. Omitted command-line options use the
  saved value: with no mode flag, `audiosuite stats` follows the saved Scan
  Mode (Incremental Scan when none is saved) instead of always walking the
  whole library without the cache; omitted `--export-csv`, `--export-json` and
  `--camelot` use the saved values, and the new `--no-camelot` overrides a
  saved tick. The saved tick applies to CSV and HTML exports only, so it never
  makes an M3U or Rekordbox XML export fail; the launcher accepts
  `--no-camelot` too. A given option, launcher flag or batch value overrides
  only that run and saves nothing. Old nested card values move to the shared
  store.
- **Duplicate Finder window, card and command line now show the same controls
  and one saved store.** Both surfaces show `Exact matching:`, `Similarity
  threshold:` (slider 0.02 to 0.40 in steps of 0.01), `On duplicate:` with its
  hint line and `Quarantine folder:` with its hint line and `Browse` button
  (dialog title `Select Quarantine Folder`), in that order. The window's old
  `Comparison` group heading and its old `Browse...` label on the quarantine
  folder row are gone, the card's old `Similarity (0.02–0.40):` and
  `Quarantine folder (blank: default):` labels are gone, and both surfaces now
  grey the quarantine
  folder, its caption and Browse the same way when the handling is not
  quarantine. All four settings share one saved value between the window,
  card, launcher and `audiosuite duplicates`, so each surface opens on the
  value the other last saved; a change saves at once, including choosing a
  quarantine folder with Browse, and opening a window or starting a run saves
  nothing. Omitted command-line options use the saved value; a given option,
  launcher flag or batch value overrides only that run and saves nothing,
  including a blank `--quarantine-dir ""` which uses the default folder for
  that run. `--threshold` must be between 0.02 and 0.40 on the 0.01 slider
  step; an out-of-range or off-step value is refused, not rounded. Old nested
  card values move to the shared store.
- **Spectral Viewer window, card and command line now show the same controls
  and one saved store.** Both surfaces show `Export folder (optional):` with
  Browse (dialog title `Select Spectrogram Export Folder`), one `Time (s):` row
  with inline `start` and `end` fields, `Max frequency (Hz):`, `Colour range
  (dB):` (slider 10 to 140 in steps of 5), `FFT size (samples):` (slider 256 to
  16384 in steps of 256) and `Colour map:` (the five saved colour maps,
  default magma), in that order. The window's old `Time window (s)` caption, separate
  start and end rows and colonless `Max frequency (Hz)` and `Colour map` labels
  are gone, and the export folder field joins the window. A red caption under
  the typed fields explains an invalid time window or frequency, using the same
  rule as the card and launcher, and Render now refuses a negative start
  instead of slicing from the end. All seven settings share one saved value
  between the window, card, launcher and `audiosuite spectrogram`, so each
  surface opens on the value the other last saved; a change saves at once,
  including choosing an export folder with Browse, and opening a window or
  starting a run saves nothing. Omitted
  command-line options use the saved value, a given option, launcher flag or
  batch value overrides only that run, and an off-step FFT size or colour range
  is refused, not rounded. Old nested card values move to the shared store. A
  batch export refuses an invalid saved window, and a refused command-line
  window names the option to fix.
- **Waveform Editor window, card and command line now show the same controls
  and one saved store.** Both surfaces show `Edit script:`, `Rewrite source
  files in place`, `Output folder (optional):` and `Output format:` (`auto`,
  `wav` or `flac`) in that order. The window groups the last three under
  `Output`, and the card's old `Edits (comma-separated):` label is gone. The
  window's old `Edit script` section caption is now `Edit script:` on the
  shared row. The window's edit
  script row and Output group use the same builders as the card, and both show
  a red caption while the options conflict: in-place cannot be combined with
  an output folder or with a format other than `auto`. The card now states
  that the edit actions, selection, fade curve, gain, peak target, playback and
  Save actions are in the window, and the guide lists those interactive
  controls. All four settings share one saved value between the window, card,
  launcher and command line, so each surface opens on the value the other last
  saved; a change saves at once, and opening a window or starting a run saves
  nothing. An omitted command-line option uses the saved value, while `--edit`
  is still required to run the headless command. `--no-in-place` is new, and a
  given option, launcher flag or batch value overrides only that run and leaves
  the saved value alone. The card always sends all four settings explicitly,
  including `--no-in-place` when its switch is cleared, so a cleared switch or
  blank folder overrides a saved value. The card's Browse dialog is titled
  `Select Waveform Output Folder`.
- **Stem Separator window, card and command line now show the same controls,
  wording and saved values.** Both surfaces use `Include subfolders` first,
  then the group headings `Output`, `Model and device` and `Stems`. Under
  `Output` they show `Stem output folder:`, `Format:`, `Bit depth:` and
  `Sample rate:`; under `Model and device` they show `Demucs model:` and
  `Device:` with `Re-check`; under `Stems` they show `Two stems: vocals and
  instrumental`, the six switches `Vocals`, `Drums`, `Bass`, `Other`, `Guitar`
  and `Piano` in the same three-column grid, and `Also write the mix` in that
  order. The card's leading spaces and its old `Output Folder:`, `Model:` and
  `Also write the mix (sum of the selected stems)` labels are gone. The red
  required caption now names all six stems and shows on both surfaces while
  the output folder is blank or no selectable stem is ticked outside two-stem
  mode: "Required — each track gets its own subfolder here: vocals, drums,
  bass, other, guitar and piano. At least one stem must be ticked." All fifteen
  settings share one saved value between the window, card, launcher and
  command line, so each surface opens on the value the other last saved; a
  user change saves at once, and opening a window or starting a run saves
  nothing. An omitted command-line option uses the saved value; a given
  option, launcher flag or batch value overrides only that run and leaves the
  saved value alone. `--output-dir` is now optional in the help and uses the
  saved Stem output folder when omitted, with a clear error if neither is set;
  `--no-two-stem` and `--no-mix` are new, and the card always sends an explicit
  positive or negative switch for two-stem and mix so a cleared switch
  overrides a saved true value. A blocked card step now says `Stem output
  folder is required — choose a destination folder.`
- **Audio Joiner window, card and command line now show the same controls and
  one saved store.** Both surfaces show `Segments:` with the same ordered list
  editor (`Move up`, `Move down` and `Reload`), `Output file (optional):` with
  the same Browse dialog (`Select Joined Output File`, `.wav` default, WAV and
  all files), `Gap (ms):`, `Crossfade (ms):` and `Stream-copy when every
  segment already matches the first file` in that order. The window's old
  `Join into:` label is now `Output file (optional):`. The five settings share
  one saved value between the window, card, launcher and command line, so each
  surface opens on the value the other last saved; a change saves at once, and
  opening a window or starting a run saves nothing. An omitted command-line
  option uses the saved value; a given option, launcher flag or batch value
  overrides only that run and leaves the saved value alone. `--gap-ms` and
  `--crossfade-ms` accept 0 to 10,000 in steps of 100 and refuse any other value
  with a message. The segment list has a scrollbar, so a folder with more
  entries than the seven visible rows still shows every segment.
- **Tag Field Updater window, card and command line now use the same controls
  and one saved store.** Both surfaces show `Rule template:` with `Edit...`,
  `Saved group:` with `Load` and `Save as...`, `Tag from filenames`, the
  required hint, the multi-line `Filename patterns:` editor, `Only fill blank
  tags` and the dry-run note in that order. Both open with the full default
  pattern list, and the card now has the same Load, Save as... and Edit...
  buttons as the window instead of a note. The five settings share one saved
  value between the window, the card and the command line, so each surface
  opens on the value the other last saved; a change saves at once, and opening
  a window or starting a run saves nothing. An omitted command-line option now
  uses the saved value: a saved template wins over a saved filename mode,
  which wins over the slash rule, and a saved fill choice applies. An explicit
  flag overrides only its own setting for that run without changing the saved
  value, and a launcher launch passes the card's fill choice explicitly.
- **Spectral Repair card and window now show the same controls with the same
  wording.** Both surfaces show `Operation:`, `Band (Hz):`, one `Time (s):` row
  with inline `start` and `end` fields and the `0 = to end` rule,
  `Attenuation (dB):`, `Heal method:` and `FFT size (samples):` in the same
  order. The window loses its `Selection and operation` heading and keeps its
  Regions list, Add Region and Remove Region controls. The card adds a note
  that the Regions list, Add Region and Remove Region are available in the
  window, because a batch run applies one selection to every file. The command
  line takes its defaults and choices from the same definition, and refuses an
  attenuation outside -60 to -1 dB or not a whole dB, and an FFT size outside
  256 to 16384 samples or not a multiple of 256, with a message instead of
  clamping it. The seven settings are saved once and shared between the
  window, the card and the command line, so each surface opens on the value the
  other last saved; a folder-only launch keeps the saved settings, and an
  explicit command-line flag overrides only its own setting for that run
  without changing the saved value; omitting a command-line option now uses
  the saved value too.
- **Restoration card and window now show the same controls with the same
  wording and saved values.** Both surfaces use `Mode:`, `Clipping threshold:`,
  `Max plateau width (ms):`, `Click ratio over median:`, `Max click width
  (ms):`, `Minimum drift (cents):` and `Reverb time (s):`. The card replaces
  its free-text Stages box with the window's ordered `Stages:` list editor
  (Add Stage, Remove, Up and Down), the same hint and an empty default; an
  empty list runs the single Mode stage, and Remove may empty the list. The
  window loses its group headings and Chain presets controls. The card carries
  a note that Diagnose is available in the window or with `audiosuite declip
  --diagnose`. The scope, stage list, mode and six sliders are saved
  once and shared between the window and the card, so either surface opens on
  the value the other last saved; an old card-only saved value is read until a
  shared value is saved, after which the shared value wins. A folder-only
  launch keeps the saved settings, and an explicit command-line flag overrides
  only its own setting for that run without changing the saved value; omitting
  a command-line option now uses the saved value too. The command line refuses
  a threshold off the 0.50-1.00 range or 0.01 step, a plateau width outside
  1-100 whole milliseconds, a click ratio outside 2.0-10.0 in 0.1 steps, a
  click width outside 1.0-20.0 ms in 0.5 steps, a drift outside 0.5-20.0 cents
  in 0.5 steps, a reverb time outside 0.2-2.0 seconds in 0.1 steps, an empty
  `--stages` list and an unknown stage name with a message instead of clamping
  it.
- **Genre Sync card and window now show the same control with the same
  wording and saved value.** Both surfaces label the scope `Include subfolders`.
  The setting is saved once and shared between the window and the card, so
  either surface opens on the value the other last saved; an old card-only
  saved value is read until a shared value is saved, after which the shared
  value wins. A folder-only launch keeps the saved scope, and an explicit
  command-line flag overrides the scope for that run without changing the
  saved value; omitting `--recursive`/`--no-recursive` now uses the saved
  scope too.
- **Tempo Analyzer card and window now show the same controls with the same
  wording and saved values.** Both surfaces label the scope `Include subfolders`
  and the scheme `Tempo Naming Scheme:` with the same read-only list of seven
  schemes (Italian, English, Descriptive, Numeric, Simplified, Dance and
  Running). Both settings are saved once and shared between the window and the
  card, so either surface opens on the value the other last saved; an old
  card-only saved value is read until a shared value is saved, after which the
  shared value wins. A folder-only launch keeps the saved settings, and an
  explicit command-line flag overrides only its own setting for that run
  without changing the saved value; omitting `--recursive`/`--no-recursive`
  now uses the saved scope too. The command line refuses an unknown scheme with
  a message that lists the valid names.
- **Lyrics Manager card and window now show the same controls on the same
  rows with the same wording and saved values.** Both surfaces label the
  timeout `Request Timeout (s):`, offer the same read-only **Lyric Source:**
  combobox listing registered providers (currently `lrclib`/`sidecar`; the
  card's free-text box is gone), and use the
  canonical `Include subfolders`, `Skip files that already have lyrics`,
  `Store unsynced lyrics when no synced lyrics are available`,
  `Parallel Processing` and `Workers:` controls in the same order. The card's
  old plain-lyrics wording and the window's ThreadPoolExecutor caption are
  gone. The timeout is a 1 to 60 second slider in 1-second steps starting at
  10, and workers is a 1 to 8 slider starting at one per logical CPU capped at
  8. All seven settings are saved once and shared between the window and the
  card, so either surface opens on the value the other last saved; an old
  card-only saved value is read until a shared value is saved, after which the
  shared value wins. A folder-only launch keeps the saved settings, and an
  explicit command-line flag overrides only its own setting for that run
  without changing the saved value; omitting `--parallel` or `--workers` now
  uses the saved setting too. The command line refuses a timeout off the
  1-second step or outside 1 to 60 seconds, and a worker count outside 1 to
  8, with a message instead of clamping it.
- **Mood Analyzer card and window now show the same controls on the same rows
  with the same wording and saved values.** Both surfaces label the analysis
  length `Analysis Duration (s):` (the window's old
  `Analysis Duration (seconds):` label is gone) and offer the same 10 to 600
  second slider in 10-second steps starting at 90, alongside the canonical
  `Include subfolders`, `Parallel Processing` and `Workers:` controls in the
  same order. The window's duration and worker number boxes become sliders
  matching the card's bounds (workers 1 to 8, default one per logical CPU
  capped at 8). All four settings are saved once and shared between the window
  and the card, so either surface opens on the value the other last saved; an
  old card-only saved value is read until a shared value is saved, after which
  the shared value wins. A folder-only launch keeps the saved settings, and an
  explicit command-line flag overrides only its own setting for that run
  without changing the saved value. The command line refuses a duration that
  is off the 10-second step or outside 10 to 600 seconds, and a worker count
  outside 1 to 8, with a message instead of clamping it.
- **Key Detector card and window now show the same controls on the same rows
  with the same wording and saved values.** Both surfaces label the analysis
  length `Analysis Duration (s):` (the window's old
  `Analysis Duration (seconds):` label is gone) and offer the same 10 to 600
  second slider in 10-second steps starting at 90, alongside the canonical
  `Include subfolders`, `Parallel Processing` and `Workers:` controls in the
  same order. The window's duration and worker number boxes become sliders
  matching the card's bounds (workers 1 to 8, default one per logical CPU
  capped at 8). All four settings are saved once and shared between the window
  and the card, so either surface opens on the value the other last saved; an
  old card-only saved value is read until a shared value is saved, after which
  the shared value wins. A folder-only launch keeps the saved settings, and an
  explicit command-line flag overrides only its own setting for that run
  without changing the saved value. The command line refuses a duration that
  is off the 10-second step or outside 10 to 600 seconds, and a worker count
  outside 1 to 8, with a message instead of clamping it.
- **BPM Analyzer card and window now show the same controls on the same rows
  with the same wording and saved values.** Both surfaces label the beat range
  `BPM Range (Min - Max):` (the card's old `BPM Range:` label is gone), offer
  the same two-slider range from 40 to 300 minimum and 60 to 400 maximum
  starting at 75 to 175, and use the canonical `Include subfolders`,
  `Analysis Duration (s):`, `Parallel Processing` and `Workers:` labels in the
  same order. The window's worker number box becomes a 1 to 8 slider matching
  the card's bounds and default, and the window's ProcessPoolExecutor caption
  is gone from both surfaces. All six settings are saved once and shared
  between the window and the card, so either surface opens on the value the
  other last saved; an old card-only saved value is read until a shared value
  is saved, after which the shared value wins. A folder-only launch keeps the
  saved settings, and an explicit command-line flag overrides only its own
  setting for that run without changing the saved value.
- **Album Art Sync card and window now show the same controls on the same rows
  with the same wording and saved values.** Both surfaces label embedded
  artwork size `Embedded Res:` (the card's old `Max Resolution:` label is gone),
  offer the same 600 to 1200 px range with 800 as the start value, and use the
  canonical `Include subfolders`, `Min Image Dimension (px):`,
  `Album Match Threshold:` and `Purge Hidden System Art` labels; the card's old
  `Purge existing artwork first` wording is gone, and the window's
  Configuration group box is removed so the controls sit in flat rows. All
  five settings are saved once and shared between the window and the card, so
  either surface opens on the value the other last saved; an old card-only
  saved value is read until a shared value is saved, after which the shared
  value wins. A folder-only launch keeps the saved settings, and an explicit
  command-line flag overrides only its own setting for that run without
  changing the saved value; minimum-dimension and album-match-threshold flags
  can use any value the command accepts, including values between the slider
  stops.
- **Album Genre Tagger card and window now show the same controls on the
  same rows with the same wording and saved values**. Both surfaces label the
  coverage slider `Minimum Coverage (%):` (the card's old `Min. Coverage %:`
  label is gone), use the same 0 to 100 range with 50 as the start value, and
  show the same **Include subfolders** switch above it. The scan scope and
  Minimum Coverage are saved once and shared between the window and the card,
  so either surface opens on the value the other last saved; an old card-only
  saved value is read until a shared value is saved, after which the shared
  value wins. A folder-only launch keeps the saved settings, and an explicit
  command-line flag overrides only its own setting for that run without
  changing the saved value.
- **ReplayGain Analyzer card and window now show the same parameters on the
  same rows with the same wording and saved values.** Both surfaces label the
  loudness slider `Target LUFS Level:` (the card's old `Reference LUFS:` label
  is gone), offer the five stops `-12, -14, -16, -18, -23` with `-16.0` as the
  start and the `-23 to -12` span caption, use the shared `Auto`, `ReplayGain`
  and `R128` Tag format labels, and carry `Apply track gain losslessly to MP3
  files` (the card gains the window's lossless MP3 gain switch, off by
  default). The scan scope, Target LUFS Level, Tag format and lossless MP3
  gain switch are saved once and shared between the window and the card, so
  either surface opens on the value the other last saved; an old card-only
  saved value is read until a shared value is saved, after which the shared
  value wins. A folder-only launch keeps the saved settings, and an explicit
  command-line flag overrides only its own setting for that run without
  changing the saved value; the driver passes the card's lossless gain switch
  as `--apply-gain` or `--no-apply-gain`, and the window now mirrors the
  driver's Clear Logs and Parallel flags correctly when they follow the card's
  options.
- **Metadata Scrubber card and window now show the same parameters on the
  same rows with the same wording and saved values.** Both surfaces label the
  four switches `Include subfolders`, `Preserve Lyrics (USLT/SYLT)`,
  `Preserve Album Artist (TPE2)` and `Preserve Embedded Art (APIC)`, in that
  order, and the card's old `Preserve all USLT lyrics (recommended)` wording
  is gone. The scan scope and all three preservation switches are saved once
  and shared between the window and the card, so either surface opens on the
  value the other last saved; an old card-only saved value is read until a
  shared value is saved, after which the shared value wins. A
  folder-only launch keeps the saved switches, and an explicit command-line
  flag overrides only its own switch for that run without changing the saved
  value. The custom-tag checklist stays in the window, because the batch
  handshake has no kept-tag option; a card note says so, and the checklist's
  saved selection (`metadata_scrubber_kept_tags`) remains shared with the
  headless `scrub` command (`--keep-tags` still overrides it for one run
  only).
- **Audio Fingerprinter card and window now show the same parameters on the
  same rows with the same wording.** Both surfaces use `Include subfolders`,
  `fpcalc Binary (auto-detected if empty):` with a Browse button, `Look up
  tracks in the AcoustID database`, `AcoustID API Key:`, `Write AcoustID tags
  to matched files`, `Also write MusicBrainz identifiers (track / artist /
  album) on a match`, `MBID Region:`, `Query MusicBrainz directly`, `Also
  write the retrieved ISRCs`, `Submit the files' own ISRCs to MusicBrainz`,
  `MusicBrainz Token (OAuth, scope submit_isrc):`, `Album Match`, `Min Score:`
  and `Max Length (sec):`. The card now offers the missing MusicBrainz
  identifier, ISRC submission and Album Match controls, masks both credential
  fields with Save, Clear and a status line (the API key was plain text on the
  card), and the Max Length slider steps by one second on both surfaces. The
  dependent write and ISRC switches are greyed out until their prerequisites are
  on, and turning a prerequisite off clears them. An old plaintext AcoustID key
  saved in the Master Driver's nested card settings is moved into the encrypted
  store on first open and removed from the plaintext copy. The
  card's fpcalc field gains Browse, using the same `Select fpcalc Executable`
  dialog as the window, and the driver passes the new `--submit-isrc` and
  `--album-mode` flags for its switches. All twelve non-credential settings -
  scope, fpcalc path, lookup, tag writing, MusicBrainz, ISRC, region, album
  match, score and Max Length - are saved once and shared between the window
  and the card, so either surface opens on what the other last saved; an old
  saved value of 121 from the card's earlier 5-second slider opens as the
  120-second default. A folder-only launch keeps the saved values and a
  command-line flag overrides only its own setting; the CLI now accepts
  `--no-write-tags` and refuses an out-of-range score or Max Length. Typing a
  whole number into a slider's value box now stores that whole number, so the
  Max Length box works on both surfaces. The credentials stay in their
  encrypted stores. Existing saved regions, scopes and command lines still
  work, and the card's old plaintext API key setting is no longer written.
- **Music Format Converter card and window now show the same parameters on
  the same rows with the window's wording.** Both surfaces label `Output
  Directory:`, `Quality Preset:`, `Delete original files after successful
  conversion`, `Normalize MP3 output to target loudness`, `Target Loudness
  (LUFS):` and `Apply TPDF dither when reducing bit depth`. Rate Mode and
  Bitrate sit on one row with their own labels on both, the window's
  `Post-Conversion Options:` heading is removed, and the card shows the same
  red delete-originals warning as the window. Bit Depth now shows the same
  amber reset caption on both surfaces when a chosen format cannot carry a
  selectable depth: the slider is disabled, the depth resets to Auto, and the
  caption names the format. The window still offers Ask, Replace, Skip and
  Rename for If Output Exists with Ask as its default, while the card offers
  Replace, Skip and Rename with Replace as its default because a batch cannot
  prompt; a card note explains the difference, and the converter's Browse
  dialog uses the shared `Select Output Directory` title. All fourteen settings
  are saved once and shared between the window and the card, so either surface
  opens on what the other last saved; a saved Ask opens as Replace on the card
  while the window keeps Ask. The Output Format list offers only supported
  outputs (APE, MPC and DSF are excluded), and the card's folder scan shows the
  same warning, colour and fallback choices as the window. The `convert`
  command now defaults to `mp3` like the window and card, refuses
  `--target-lufs` values outside -40 to -5 LUFS or off the 0.5 step, and a
  folder-only launch keeps the saved settings while an explicit flag overrides
  only that run.
- **Album Art Normalizer card and window now show the same parameters with
  the same labels, stops and saved values.** Both surfaces offer the same
  `Include subfolders` switch and `Embedded Image Resolution:` slider with
  the same four stops (`600×600`, `800×800`, `1000×1000`, `1200×1200`),
  the same `800×800` start and the same `600 to 1200 px` span caption. The
  slider shows the size label while still storing and passing the pixel
  number (`600`, `800`, `1000` or `1200`) to `--size`, so existing saved
  values and command lines are unchanged. The resolution and the subfolder
  choice are saved once and shared between the window and the card, so
  either surface opens on the value last saved by the other; an old saved
  card value is read once and moved to the shared setting on the next
  window run or card save. A launch without `--recursive` keeps the saved
  scope.
- **CD Ripper card and window now show the same parameters with the same
  names, order, choices and saved values.** Both surfaces label the format
  `Output Format:` and list `FLAC`, `MP3`, `OGG`, `M4A`, `WAV` and `Opus`
  while still saving the same format ids, and the CUE sheet option reads
  `Write CUE sheet alongside ripped tracks` everywhere. Verify Rips, Test
  and copy (verify all tracks first), Read Mode and Read Attempts (Paranoid
  only) each sit on their own row in the same order on both surfaces, and
  the output folder uses the same `Select CD Ripper Output Directory`
  Browse title. The card's `Tracks:` filter has an optional hint caption,
  and a card note explains that the CD drive choice, the MusicBrainz and
  Discogs lookups, the album metadata fields and the interactive track
  list belong to the window only. The output folder and the other eight
  settings are saved once and shared between the window and the card, so
  either surface opens on the value last saved by the other; an old saved
  card value is read once and moved to the shared setting on the next card
  save. The output folder is saved as you type, and an invalid or
  below-minimum Read Attempts entry shows 4 again when you leave the field or
  start the rip.
- **Channel Tools card and window now show the same parameters with the
  same names, order, choices and saved values.** The card's `Channel rule:`
  row is now `Operation:` and lists the eight rule names; `Width % (stereo
  width):` is `Width (percent):`; and the combined `Source / invert side:`
  row becomes the window's separate `Dual-mono source:` (`Left`, `Right`)
  and `Invert target:` (`Both sides`, `Left only`, `Right only`) rows. The
  card now prints friendly choices instead of raw stored ids, and both
  surfaces show the five rows in the same order. The operation, width,
  dual-mono source, invert target and sub-folder choice are saved once and
  shared between the standalone window and the card, so a choice changed
  on one surface opens on the other as well; an old saved card value is
  read once and moved to the shared setting on the next card save. Typing a
  width snaps it to the nearest 5-step and stores the whole number.
- **Track Splitter's saved values and slider text match on both surfaces.**
  Typing a detection value snaps it to the nearest step and shows a whole
  number, and a saved value opens as that whole number on both surfaces. A
  launch with no mode flag keeps the saved mode, and a launch that omits a
  setting's flag preserves its saved value instead of replacing it. Numerical
  command-line values snap to the same slider steps as the window and card.
- **Tag-Based File Reorganizer card and window now show the same parameters
  with the same names, order, choices and saved values.** Both surfaces label
  the folder `Destination Directory:`, with the same red required caption
  while it is blank. `Action:` is a drop-down that shows `Copy` and `Move`
  while still saving `copy` or `move`, replacing the window's radio buttons
  and the card's raw-id list. Both pattern templates sit in stacked
  multi-line boxes labelled `Specific Artists Pattern:` and `Various Artists
  Pattern:` after `Action:`, so the card can now hold multi-line templates
  and the window no longer hides them behind tabs. The order is destination,
  action, specific pattern, then various pattern, with the same default
  templates on both surfaces and the same Browse dialog title, `Select
  Destination Directory`. The destination, action and both patterns are
  saved once and shared between the window and the card, so either surface
  opens on the value last saved by the other. A blank destination on the
  card blocks the step with "Destination Directory is required — choose a
  destination folder."

### Fixed
- **Audio Refinery's standalone window now has SELECT ALL and a working Clear
  Logs option.** SELECT ALL sits at the front of the Run Controls strip in
  both the standalone Setup tab and the Master Driver's REFINE tab: ticking it
  enables all seven stages together, clearing it disables them all and also
  clears Best Audio and every stage Auto box, and it follows the individual
  stage boxes. Clear Logs is live in the standalone window and deletes only
  the previous `refinery_log.txt` in the output folder before a confirmed run
  starts, leaving other files there untouched; the Master Driver's Clear Logs
  clears the scanned folder's `.txt` log files after the batch, and a window
  launched by the Master Driver keeps its option greyed. The REFINE tab starts
  with every stage and Best Audio unchecked, the standalone window restores
  your last saved switches, and the Setup figure shows the first-launch
  defaults with the new control and Best Audio unticked.
- **Restoration and Audio Joiner cards now open on Python 3.11.** Opening
  either card in the Master Driver on Python 3.11 used to fail with a
  `TypeError`; both cards now open and save their settings as usual.

## [4.0.0] - 2026-12-25

### Added
- **CLI parity and undo safety: `audiosuite scrub --keep-tags`, undo for
  duplicates and playlists, and strict snapshots for those removals and the
  Audio Normaliser.** `audiosuite scrub` adds `--keep-tags TAGS`
  (comma-separated custom tags; an empty value keeps none), overriding the
  saved `metadata_scrubber_kept_tags` checklist for that run only; without
  the flag the saved selection is used as before. Duplicate Finder's Delete
  and ASX stub handlings, the ASX Playlist Extractor's playlist removal and
  the Audio Normaliser's own rewrite now record a strict undo snapshot
  before they touch the file: undo restores the duplicate's original bytes
  and removes the stub, puts a removed ASX playlist back and removes its
  extraction copies, and restores normalised audio byte for byte. When no
  undo batch is active or the snapshot cannot be recorded, the action is
  refused with the reason and no further change is made: Duplicate Finder
  reports `[REFUSED]` and keeps the duplicate, the ASX extractor reports
  `AUDIO COPIED BUT ASX REMOVAL FAILED: <reason>` and keeps the playlist, and
  the Audio Normaliser leaves the file as it was. Existing best-effort
  snapshots in other tools, including the Audio Refinery pipeline, are
  unchanged.
- **Opus files get R128 loudness tags, and ReplayGain Analyzer has a Tag format
  choice.** **Tag format** offers Auto (the default), ReplayGain and R128. Auto
  writes `R128_TRACK_GAIN` and `R128_ALBUM_GAIN` on Opus files, removes the old
  ReplayGain gain comments there, keeps the ReplayGain peak comments and leaves
  the Opus header output gain alone; other formats keep the four ReplayGain
  tags. ReplayGain keeps the older Opus comments for compatibility, and R128
  refuses non-Opus files with a named message. The same choice appears on the
  Master Driver card, and `audiosuite replaygain` adds
  `--tag-mode auto|replaygain|r128` (default: auto).
- **Key Detector, BPM Analyzer, Mood Analyzer and Library Statistics share key
  codes, confidence details and DJ export.** Key Detector writes the `CAMELOT`
  code and `KEY_CONFIDENCE` custom field (two decimals) beside the key and
  reports both per file; an `Unknown` result still writes nothing. BPM Analyzer
  writes `BPM_CONFIDENCE` (the onset periodicity to two decimals) beside the BPM
  and reports the evidence on every success. Both tools' `--json` output adds a
  `results` record per analysed file, and Mood Analyzer adds a `model` field and
  per-file `results` naming its explicit heuristic model
  `russell-circumplex-heuristic-v1`. Library Statistics gains an `--export
  rekordbox` option, an **Export Rekordbox XML** field in the window and an
  export row on the Master Driver card: it writes a Rekordbox XML collection
  and playlist that Engine DJ's Import Assistant also reads, with Camelot codes
  in `Tonality`, escaped text and proper file locations. The XML was validated
  by tests only because neither Rekordbox nor Engine DJ was installed on the
  development host.
- **CD Ripper gains archival extraction, verification and logging.** Read TOC
  in full mode and CD-TEXT packs, so disc titles and artists fill empty
  metadata before the online lookup and never overwrite fields you edited. A
  non-silent pre-track-1 hidden track is saved as `HTOA.wav` in the album
  folder and noted in the CUE sheet with `REM HTOA` lines; a
  silent pregap reports none and a refused read reports HTOA unreadable and
  continues. AccurateRip mode also checks the verify-only CUETools Database
  (CTDB): a match can upgrade a no-entry or offline result, a mismatch blocks
  the track, and nothing is uploaded. Read Mode offers Burst, Secure (the
  default) and Paranoid, where Paranoid requests the C2 check on every read
  and needs Read Attempts (default 4, minimum 3) clean agreeing reads.
  Test and Copy verifies every track to temporary PCM before encoding only
  the tracks that passed. Every session writes an EAC-style `rip.log` with
  the drive, TOC, HTOA, CD-TEXT, read mode, retries, C2/SCSI errors,
  AccurateRip/CTDB results and per-track outcomes. The Metadata step adds
  Discogs candidate search by barcode/catalogue number or artist and title
  through the shared provider; candidates are shown and never selected for
  you. The same options are on the Setup tab, the Master Driver card and as
  `--read-mode`, `--read-attempts` and `--test-and-copy` on `audiosuite cd-rip`.
  CD Ripper remains Windows-only.
- **The Tag Editor looks up release metadata from MusicBrainz and Discogs.**
  Tick **Lookup** on the Setup tab to open a panel that prefills Artist, Title,
  Album and Year from the selected file, searches MusicBrainz, Discogs or
  both, and lists candidates with source, confidence, year, track count and
  formats. Each candidate shows the file's current value beside the proposed
  value for title, artist, album, year and genre; tick the fields and click
  **Add to Tag Requests** to queue them, then click **EXECUTE TAG REQUESTS**
  to apply every ticked request through the normal dry-run-aware path inside
  one undo batch. A release result never overwrites a track title with the
  album name. Discogs needs a free API token stored encrypted in the suite
  config with **Discogs token...** or the `DISCOGS_TOKEN` environment
  variable; the token is never shown, logged or reported. `audiosuite tag-edit
  PATH --lookup {musicbrainz,discogs,both}` lists candidates, and `--candidate
  N` with optional `--fields` applies one; offline, HTTP 429/5xx, bad-token
  and no-result outcomes are named results.
- **The Tag Field Updater gains conditions and named rule templates.** A rule
  template is a named ordered list of conditional field rules saved in the
  shared config next to the action groups: set, replace, prefix, suffix, change
  case or the slash rule, each with an optional condition (always, field is
  empty or not empty, equals, contains, regular expression, or filename matches
  a pattern). Rules run in order against a working copy, so a later rule sees
  an earlier rule's value. The Setup tab has a Rule template box and an
  **Edit...** editor for adding, reordering, saving and deleting templates;
  selecting one selects Dry Run, and Live Update stays an explicit choice.
  From the command line use `--template NAME`, `--preview` for the file / field
  / before / after / rule table, `--save-template NAME --rule JSON`,
  `--list-templates` and `--delete-template NAME`. Existing action groups and
  the slash rule are unchanged.
- **The Tag Editor gains extended fields, custom fields, multi-value cells,
  lyrics and artwork.** The Field list now includes Disc, Artwork, Plain
  Lyrics, Synced Lyrics and any `custom:NAME` freeform field, while the
  shared nine-field `EDITABLE_FIELDS` list and the ASX stub schema v1 stay
  unchanged. Title, Artist, Album, Album Artist and Genre accept several
  values separated by ` | ` (with `\|` and `\\` escapes) and store them
  natively: ID3v2.4 null-separated frames for MP3/WAV/AIFF/DSF, Vorbis
  comment lists, MP4 data atom lists, NUL-separated APEv2 items and
  repeated WMA/ASF attributes. Artwork can be set from a JPEG path or data
  URI and removed; plain and synced lyrics are independent slots (M4A/MP4
  supports plain lyrics only); custom fields read, write and clear on every
  supported container. The grid shows the new columns and a Custom Fields
  summary, CSV export/import covers the extended fields and appends sorted
  `custom:NAME` columns (artwork cells accept a data URI or a JPEG path
  inside the library folder), and Copy Fields, Templates and `audiosuite
  tag-edit --field` accept the new fields. Bulk operations stay on the nine
  core fields, and every write keeps the audio unchanged and joins the
  normal undo batch.
- **WMA files now carry editable tags across the suite.** WMA/ASF has a shared
  tag handler: the nine editable fields map to `Title`, `Author`,
  `WM/AlbumTitle`, `WM/AlbumArtist`, `WM/TrackNumber`, `WM/PartOfSet`,
  `WM/Year`, `WM/Genre` and `Description`, and custom attributes, artwork
  (`WM/Picture`), plain and synced lyrics, ReplayGain, ISRC and the key-rule
  genre fields are supported. The Tag Editor loads WMA files, the Tag Field
  Updater rewrites their genre fields and writes filename fields, Album Genre
  Tagger reads and writes `TITLEGENRE`/`ALBUMGENRE`/`ALBUMDERIVED`, Album Art
  Sync embeds cover art, Copy Fields accepts WMA references, and Metadata
  Scrubber discovers WMA custom attributes to scrub and preserve them. Raw
  AAC is still refused because it has no tag handler.
- **Stem Separator gains a six-stem model, two-stem mode and WAV or FLAC
  output.** The model list now has three choices: `htdemucs` (the default,
  four stems), `htdemucs_ft` (four stems, slower and finer) and `htdemucs_6s`,
  which adds **Guitar** and **Piano**; piano and guitar are refused for the
  four-stem models. **Two stems** (or `--two-stem`) exports `vocals` and an
  `instrumental` that is the sum of every other stem, scaled by its measured
  peak when it would clip, with the gain reported in the per-file line.
  **Format** (WAV or FLAC), **Bit depth** (16 or 24 bits, or the source file's
  depth) and **Sample rate** (the model's 44.1 kHz or the source file's rate)
  are offered in the window, the CLI and the Master Driver card; the mix
  follows the same choices, and 16-bit WAV at 44.1 kHz stays the default. The
  run log names the model and the output choices. The window puts Model and
  device above Stems, and the mix switch is named for both formats. The guide
  adds a note on installing a CUDA build of PyTorch and confirming it in the
  device report, and the CLI reference lists the new options.
- **The Windows installer now installs version 4.0.0.** The new file is
  `AudioSuite-Pro-Setup-4.0.0.exe`, and Help > About in a copy installed from
  it reads `Version 4.0.0`. It carries the 4.0.0 source and tools.

### Changed
- **Duplicate Finder removals, ASX playlist removal and the Audio
  Normaliser's own rewrite now refuse to change a file when no undo
  snapshot can be recorded.** Previously Duplicate Finder Delete and ASX
  stub and ASX playlist removal had no undo snapshot, and the Audio
  Normaliser's snapshot covered only tags. Each action now checks for an
  active undo batch and records a byte-level snapshot before touching the
  file; if either fails, the file is left in place and the action is
  reported refused with the reason. The Audio Refinery keeps its own
  pipeline-scope snapshot as it was, so its undo behaviour is unchanged,
  and the album-gain writer keeps its tag snapshot.
- **Opus loudness gains read back again, and the loudness tools agree.**
  Reading Opus tags, Library Statistics completeness and the Tag Editor show
  the gain of an R128-tagged Opus file by converting it to the ReplayGain
  equivalent; older Opus files with only ReplayGain gain comments still read.
  Audio Refinery now measures loudness through the same shared probe as
  ReplayGain Analyzer and Library Statistics QC, so the three tools agree
  within 0.1 dB on integrated loudness, loudness range and true peak for the
  same file. Audio Refinery dry runs, live normalisation and album figures use
  the same measurement as before, only from the shared path.
- **The Tag Editor runs every tag change from tick boxes with EXECUTE TAG
  REQUESTS.** The start button is now **EXECUTE TAG REQUESTS**, and Apply
  single field edit, Apply bulk operation, Copy fields, Apply template,
  Import CSV and Lookup are tick boxes that start unticked. Ticking a box
  prepares a request: Copy fields, Apply template, Import CSV and Lookup ask
  for their reference file, template, CSV file or lookup fields, and
  cancelling unticks the box; no audio tag is written yet. The summary line
  above the Library Grid names the ticked requests, or says that EXECUTE runs
  a full scan. Clicking **EXECUTE TAG REQUESTS** runs every ticked request as
  one apply run, report, undo batch and Results summary; with no request
  ticked it runs the full library scan. The Lookup panel button now reads
  **Add to Tag Requests**, and Export CSV... stays an immediate button.
- **CD Ripper can store the Discogs API token itself, through one shared token
  window.** The Tag Editor's Lookup panel and the CD Ripper's Discogs Fallback
  open the same **Discogs API Token** window to add or clear the free token,
  and the token is still stored encrypted and never shown again. When a
  Discogs search has no token, the program that needs it opens the window
  first: the CD Ripper continues the search after you save the token, and the
  same happens for the Tag Editor's **Both** and **Discogs** searches. The
  window has Save Token and Cancel buttons, plus Clear Saved Token when a
  token is saved; a blank save shows a hint and keeps the window open, and
  Cancel clears the typed text. If `DISCOGS_TOKEN` is set, the window says
  that token is still active after a save or clear.
- **Every window and Master Driver card now puts a controlling field before the
  fields it decides.** If one field changes another field's choices or turns it
  on or off, the controlling field now comes first, across the whole suite.
  Visible moves include: the Music Format Converter's Output Directory first,
  Delete originals before its loudness settings, and If Output Exists, Stream
  copy, Rate Mode, Sample Rate and MP3 loudness normalisation controls before
  the encode settings they limit, with Rate Mode before Bitrate, Sample Rate
  before Resampler and the MP3 loudness switch before its Target LUFS slider;
  the Stem Separator's Format, Bit depth, Sample rate and Two stems before
  the stems they govern; Restoration's Stages before Repair mode; Duplicate
  Finder's Exact matching before Similarity; the Audio Fingerprinter's fpcalc
  Path first, AcoustID API Key directly after the Lookup switch and MBID
  Region after the MBID-write switch; the Tag Editor's Clear field switch
  before the Value entry; Tag Field Updater's Saved group selector before the
  switch, pattern box and blank-fill choice it fills; Audio Refinery's Trim by
  before its silence and
  range fields, its EQ buttons below the sliders, its Normalise target
  selector before the target fields and its Safe mode switch before the chain
  list; Audio Enhancer's Karaoke Strength directly after the Karaoke switch;
  the Waveform Editor's Fade curve before the Fade buttons; and Library
  Statistics' Camelot column tick after the Export rows. Master Driver cards
  match their windows, including Audio Joiner's Output file before the gap and
  crossfade sliders, Track Splitter's Output folder first, Pitch / Time's
  Change row before both sliders, the Waveform Editor's in-place switch before
  the output fields it overrides, and the Spectral Viewer's time window and
  frequency before the colour range, FFT size and colour map. The Tag Field
  Updater's Action group selector also leads its filename controls. Guides and
  figures are updated to match.
- **CD Ripper's Setup tab now follows the order you work in, and dependent
  controls stay in step.** Read Disc leads into release lookup and metadata,
  then the output folder, format, quality and CUE sheet option, then
  verification and read options. Verify Rips lists Twice, AccurateRip and Off
  in that order, and Test and Copy sits beside Verify Rips: ticking Test and
  Copy while verification is Off changes Verify Rips to Twice, and choosing
  Off clears Test and Copy. Read Mode comes before Read Attempts on the same
  row, and Read Attempts is enabled only in Paranoid mode. The Read Mode
  control has a Guide link of its own, and the Master Driver card keeps the
  same order. The MusicBrainz row is labelled as the automatic first choice,
  and the Discogs row is labelled Discogs Fallback with a hint that it uses
  the album fields above when MusicBrainz has no match. A Discogs token...
  button under the row stores the free Discogs API token the fallback needs.
  The guide explains both lookups and when to use each. The Setup figure is
  updated.
- **The Tag Editor fills the Library Grid in place, and a folder reads its tags
  as soon as it has files.** Opening the window now starts a quick read when
  the Source Music Directory already holds files, and choosing a new folder
  starts another; the first page of tags appears at once and the rest fill the
  grid in the background, so a large folder does not freeze the window.
  **EXECUTE TAG REQUESTS** with no request ticked still runs the full scan and
  writes the scan report, but the tags now fill the grid inside Setup with the
  file list in view and the window stays where it is. Setup, Processing and
  Results are clickable at any time, even during a scan; Processing shows the
  progress strip with Stop, and Stop ends the read, the scan and the progress
  strip. No run moves you to Setup, and a full scan refreshes the Results
  summary without taking you there. Results stays the home of the write job
  and gains a Back to Setup button that works only when clicked. The Glossary
  now holds 88 definitions, adding quick read.

### Fixed
- **CD Ripper now verifies AccurateRip v2 submissions correctly and detects
  read offsets on discs whose database entries carry the v2 checksum.**
  Matching tries both local checksums against the single primary checksum the
  database stores, never against the Frame450CRC field, and the offset scan
  uses Frame450CRC for entries submitted as v2 before confirming with the full
  verification pass; a read-offset scan also retries transient drive errors
  with a reopened handle before skipping a track. MusicBrainz network
  timeouts are now a non-fatal warning, so CD-TEXT and manual metadata load.
- **M4A and MP4 files now accept the `disc` field.** A shared editable-tag
  guard rejected `disc` before the existing `disk` atom branch could run. Tag
  Editor, Copy Fields, CSV import and filename patterns can write it now.
- **CD Ripper background actions now finish safely.** Reading a disc, the C2
  and read-offset tests, Discogs search, ripping and CUE splitting now pass
  their progress and results back to the window instead of a background worker
  updating it directly. A finished action shows its result or error message
  and leaves the window ready for the next action. Search is disabled while a
  lookup runs, and a second start during a rip is ignored.

## [3.6.0] - 2026-12-21

### Added
- **Audio Refinery lets you pick its broadband denoise engine, and adds DPDFNet.** The
  Noise Reduction panel lists **Spectral gate (profile)** (the default), **RNNoise
  (speech)** and **DPDFNet (speech)**, and the CLI and Master Driver accept
  `--broadband-engine spectral|rnnoise|dpdfnet` with `--denoise-amount`. A missing
  engine is offered by the GUI on first use, and a headless run stops once with the
  missing package named instead of failing every file. DPDFNet needs the optional `ml`
  extra and downloads its 48 kHz high-resolution model (about 10.5 MB) on first use. It
  keeps the source's sample rate, channel count, length and bit depth, processes each
  channel separately so stereo stays stereo, and accepts 24-bit sources without the
  RNNoise 16-bit opt-in. On the 3-minute stereo fixture it ran at about 0.34× real time
  (62 s). It caps each frequency bin at 12 dB of attenuation (the package's own
  recommended setting), so real music at Neural Amount 100% stays the same music about
  12 dB quieter rather than being silenced; because it is trained on speech, audition
  music and lower the amount to blend the source back in. The run report, CLI JSON log
  and guide name the
  engine and the measured attenuation. RNNoise keeps its 16-bit output and wider-source
  refusal, and an unknown saved engine is refused by name rather than treated as
  spectral. The user guide and CLI reference describe the new choices and DPDFNet's
  limits.
- **Restoration runs ordered multi-mode stage chains and diagnoses a folder.**
  The Repair mode group gains a stage list with **Add Stage**, **Remove**,
  **Up** and **Down**; selecting a stage loads its mode and settings, and the
  run applies every stage in order in one undoable batch. A **Diagnose**
  button measures clipping, impulsive clicks, pitch drift and reverb decay,
  shows the measured values, and offers the recommended stages only after a
  confirmation; it writes nothing. The scan runs on a worker thread, so the
  window stays responsive while it works, and the confirmation appears when
  the scan finishes. Start is refused while a scan runs, and Diagnose is
  refused while a scan or run is active. Named chains save, load and delete under
  **Chain presets** (`restoration_chain_presets`), and the ordinary presets
  also carry the window's stages. The report header and worker progress name
  each stage (`Stage 2 of 4: declip`), and every stage's measured figures stay
  in the file's line. The `audiosuite declip` command accepts
  `--stages decrackle,declip` and `--diagnose` (text or JSON, no writes); the
  existing single-mode flags and presets keep working. The Master Driver card
  gains an optional **Stages** field. The Restoration guide and CLI reference
  are updated.
- **New Waveform Editor edits audio on a waveform and previews the result.**
  The window opens one audio file, draws each channel on a waveform canvas,
  and supports drag selection, a playhead, zoom, crop, delete, copy, paste,
  fades, gain, peak normalise and an edit script such as `crop:0-60,gain:-3`.
  Up to 50 undo steps are kept in memory. Play, Play from pointer, Play
  original and Play edited use temporary preview files, and Level match turns
  down only the louder side of the A/B pair. Play original always uses the
  file as opened, even after 50 edits trim the undo history. Save As writes a
  WAV or FLAC copy and refuses the open source path; Save over original
  replaces a WAV or FLAC source inside one undo batch, and Undo save restores
  the original bytes while the window stays open. Dry run reports the planned
  path and measurements without writing. The headless
  `audiosuite waveform` command keeps its batch copy and in-place modes, with
  the same edit grammar and validation as the window. Copies and in-place
  results hold audio only and do not carry tags. The Master Driver card opens
  the window with the saved script prefilled. The Waveform Editor guide is in
  the user guides.
- **Spectral Viewer now shows its visible time range and opens the selected
  file in the Waveform Editor.** The time-range readout under the file list
  follows the toolbar's zoom and pan, and Open in Waveform Editor launches the
  Waveform Editor with the rendered file. An empty or failed scan clears the
  readout and disables Export PNG and Open in Waveform Editor. Spectral Viewer
  stays read-only.

- **Music Format Converter adds explicit bitrate, VBR/CBR choice, resampler
  choice, stream copy, artwork preservation and overwrite rules.** The Setup
  tab, CLI and Master Driver card share one set of encoding options. Bitrate
  sets an explicit kbps value for lossy output and overrides the quality
  preset; Rate Mode chooses Auto, VBR or CBR where the codec supports it, and
  an unsupported choice is refused with a named message before the run starts
  (OGG and SPX take no explicit bitrate or CBR, WMA takes no VBR, SPX refuses
  any sample rate other than Source because libspeex accepts only 8, 16 or
  32 kHz, an explicit bitrate with VBR is Opus only, and lossless targets take
  neither). Resampler chooses SoXR (default) or SWR whenever a sample-rate
  conversion runs, and the chosen engine appears in the FFmpeg filter chain.
  Stream copy remuxes an already-compatible audio stream with no encoder or
  filter, keeps the bitstream bit-identical, skips incompatible pairs with a
  reason, and reports `[COPIED]` instead of `[CONVERTED]`; it refuses any
  rate, depth, bitrate or rate-mode change. Embedded cover art is kept when
  the target format can hold it (MP3, M4A, MP4, ALAC, FLAC and WMA); targets
  that cannot carry a picture (WAV, AIFF/AIF, OGG, Opus, SPX, AAC and
  WavPack) convert the audio and drop the picture instead of failing. Other
  video and subtitle streams are dropped, and custom tags also survive in
  M4A and MP4 output. If Output Exists offers Ask (the GUI default), Replace,
  Skip or Rename: Skip leaves the existing file untouched, Rename writes the
  next free `_1`, `_2` name and reports it, and the CLI and Master Driver
  default to Replace. The CLI gains `--bitrate`, `--rate-mode`, `--resampler`,
  `--copy`/`--no-copy` and `--overwrite`; saved presets carry the new settings
  and a preset's Ask value becomes Replace for a CLI run.

### Changed
- **The CLI and saved settings name the RNNoise engine `rnnoise`.** `--broadband-engine
  neural` is no longer accepted; use `--broadband-engine rnnoise` (or `dpdfnet`). A
  settings file written before the picker existed that stores `neural` still loads as
  RNNoise, and the Noise Reduction panel shows the engine under its new name.
- **Spectral Repair repairs several regions, adds Harmonic heal and plays a
  looped before/after preview.** The window keeps an ordered Regions list:
  each drag adds a region, Add Region adds the typed band and time, Remove
  Region deletes the active one, and the active region is highlighted in the
  list and on the spectrogram. Apply repairs the selection in the panel
  fields (selecting a region loads it); Apply All repairs every region in
  order and the report prints measured figures for each one. Heal gains
  `harmonic`: it follows steady partials from the frames
  before and after the selection and rebuilds them across it; other bins
  keep interpolation; `interpolate` and `spectral` stay. Play Before
  and Play After loop the selection before and after the pending repair; Stop
  ends the loop and removes the preview file. The audio file is not changed
  until Save. The `audiosuite spectral` command accepts `--method harmonic`,
  and the Spectral Repair guide shows the current window.
- **The Waveform Editor, Artwork Extractor, CUE Sheet Generator and Spectral
  Repair user guides now show screen shots, and the Spectral Viewer picture
  shows the current window.** The Artwork Extractor and CUE Sheet Generator
  guides show their Setup, Processing and Results tabs. The Waveform Editor and
  Spectral Repair guides show the window with a sample file open. The Spectral
  Viewer picture is recaptured to show the current layout: the full-width path
  entry, the Browse and Scan row, the range captions and the Open in Waveform
  Editor button.
- **The new-user presentation, suite overview and Master Driver guide match
  the current Master Driver.** Undo Tag Edits now sits on its own UNDO tab,
  not the UTIL tab: the presentation has a dedicated UNDO slide, names all
  five tabs and shows Undo Tag Edits only there. Every utility that had no
  card (Waveform Editor, Spectral Repair, Restoration (Declip), Channel
  Tools, Pitch / Time, Duplicate Finder, Artwork Extractor, CUE Sheet
  Generator, Audio Joiner and Track Splitter) now has one, Tag Field Updater
  moves from the ENRICH genre slide to the UTIL maintenance slide, the suite
  overview quotes 20 UTIL tools plus the UNDO tab and names the tools that
  walk sub-folders in every run, and the Master Driver guide describes all 20
  UTIL cards (CUE Sheet Generator, Artwork Extractor and Pitch / Time had no
  bullet) and no longer says Undo Tag Edits leaves file moves alone: it moves
  files back, removes copies a saved run made and restores files a run
  deleted.

### Fixed
- **DPDFNet no longer silences real music at Neural Amount 100%.** The run now
  passes the package's recommended 12 dB per-frequency-bin attenuation limit. On a
  20 s real music excerpt the output stayed the same music at about 12 dB lower RMS
  instead of falling from -15 dB to -105 dB; a spoken test passage kept its level and
  shape. The guide describes the limit and its measured effect.
- **A bare Audio Refinery launch now runs the settings it restored, and CLI flags
  change only what they name.** Opening the window with no flags no longer overwrote
  the saved stages, noise engine and switches with the command-line defaults, so the
  panel and the run agree. A launch that passes a flag, such as `--source`, keeps the
  saved settings for every other option, and the stage and noise checkboxes follow
  the run.
- **Waveform Editor and Spectral Repair no longer hide their bottom lines at
  the default window size.** The Waveform Editor status bar and the Spectral
  Repair status and report strip keep their rows below the canvas instead of
  being squeezed off the bottom edge. The Spectral Repair control panel sizes
  itself to its controls, so the slider range captions and the Full view button
  stay visible at increased display scaling.
- **Waveform Editor and Spectral Viewer now read clearly in Light and Dark
  modes.** Disabled buttons use a readable muted colour. The Waveform Editor
  chart labels and canvas follow the active theme. Spectral Viewer's plot, axis
  labels, file-list scrollbar and navigation toolbar follow Dark mode. Slider
  tracks are easier to see in both modes, and Export PNG keeps a white
  background in Dark mode. Clipped labels and button rows are fixed. Long file
  paths now use a full-width entry, with Open, Browse and Scan below it.
- **`Waveform_Editor.pyw` now opens a file without `--edit`, so Open in
  Waveform Editor works.** A path alone shows the file in the window instead of
  failing with "Give at least one edit". A direct launch no longer shows the
  Dry Run note unless `--dry` is passed.

## [3.5.1] - 2026-12-17

### Changed
- **Master Driver now opens Undo Tag Edits from its own UNDO tab.** The tab
  comes after UTIL. Its card opens by default and keeps Open Undo and the guide
  links. Undo Tag Edits is not part of a batch run, so the UNDO tab has no
  folder bar, Mode, SELECT ALL, Auto Start, Auto End, Clear Logs or Parallel
  controls. UTIL keeps every other card, caption, order and control. Undo
  behaviour is unchanged.
- **File Reorganizer's action area now links its Mode explanation to the
  User Guide.** The inline note beside Copy and Move is replaced by a
  `Guide: Mode` link that opens the Setup and Actions section. The Mode
  choices and the Preview-first workflow are unchanged.
- **Master Driver cards now link descriptions to their User Guides.** The
  card descriptions and short captions are replaced by one small `Guide` link
  per card that opens the tool's guide section. The run-order notes move to a
  table in the Master Driver guide's Run Order Notes section, with one
  `Guide: Run order` link on the UTIL tab. The Settings footer links to the
  SETTINGS section, and the ENRICH tab drops its short caption beside the
  Guide: Include Subfolders link. The own-mode note on CD Ripper and the
  generic-plugin note stay on their cards. Album Art Normalizer uses the
  Master Driver Mode option like the other cards, so its card no longer carries
  an own-mode note. No feature or warning was removed.
- **Repair, conversion, channel and file-handling tools now link explanations
  to their User Guides.** Restoration, Track Splitter, Channel Tools,
  Duplicate Finder, Music Format Converter, CUE Sheet Generator, Audio Joiner,
  Pitch / Time and Stem Separator replace their inline Setup explanations and
  captions with `Guide` links that open the matching guide section. The
  Restoration guide now says why a low-drift file is left alone, the Track
  Splitter guide says each track is cut by re-encoding, and the Music Format
  Converter guide explains that higher quality presets give larger files. The
  delete-originals warning, the FFmpeg notice and the duplicate handling hint
  stay in the windows. No feature or warning was removed.
- **Guide links stay readable in Dark mode.** Guide links now use a lighter
  accent colour on dark cards, so the text meets the contrast minimum.
- **Master Driver, Spectral Repair, Spectral Viewer and Undo Tag Edits now
  have Quick Help.** It opens the same section index as the other tool
  windows. In Master Driver it is in the Help menu; in the other three windows
  it is a button beside Help and Glossary. The guides now describe Quick Help.
- **CD Ripper now has a Quick Help button.** It opens the same section index
  as the other tool windows, with links to Overview, Setup & Lookup, Rip Tab,
  Results and Troubleshooting. Help and Glossary stay beside it. The CD Ripper
  guide now describes Quick Help.
- **Analysis and inspection tools now link explanations to their User
  Guides.** BPM Analyzer replaces its BPM range and analysis duration captions
  with Guide links, and the wrong BPM range constraint hint is gone. Key
  Detector, Mood Analyzer and Tempo Analyzer link their parallel, mood-model
  and BPM prerequisite text to the guides. CD Ripper links Setup, track
  editing, verification, results and C2 diagnostic explanations; its C2 result
  messages are shorter and link to the C2 Reliability Diagnostic section.
  Library Statistics links its read-only note and still shows the
  missing-matplotlib message, which the guide now explains. Spectral Repair
  links its selection hint to Making a Selection. The Mood Analyzer guide now
  explains that parallel analysis bypasses the GIL, and the CD Ripper guide
  adds the administrator-rights and C2 retry notes. No feature or warning was
  removed.
- **Audio Refinery and its stage panels now link explanations to the Audio
  Refinery guide.** The Refinery Setup and Results tabs, the Plugins card, the
  Audio Normaliser tolerance row and the Pop & Click Remover dry-run caption
  replace inline explanations with `Guide` links. The guide now explains the
  empty plugin-parameter state, the Best Audio and Preview decision rules, the
  missing-matplotlib response-curve notice, and the Custom DSP editor's
  BEGIN REFINERY instruction. No feature or warning was removed.
- **Explanations now live in the User Guides, with a Guide link where they
  used to sit.** Each shell window shows a short `Guide` link under its Setup
  heading that opens the guide's Overview in a small reader window, with
  buttons for the full guide and the Glossary. Quick Help now lists links to
  the guide's sections instead of repeating the four shared steps, and the
  shared `Include subfolders` and `Analysis Duration` captions are Guide
  links. The Undo Tag Edits window links to a corrected `What Can Be Undone`
  section that names the current tools that write audio in place, and the
  Master Driver guide now holds the Quick Help steps. No feature or warning
  was removed.
- **Enrich and tagging tools now link settings explanations to their User
  Guides.** Album Art Normalizer, Album Genre Tagger, Artwork Extractor,
  Audio Fingerprinter, Genre Sync, Lyrics Manager, ReplayGain Analyzer and Tag
  Field Updater replace inline Setup explanations and captions with `Guide`
  links that open the matching guide section. The Album Art Normalizer card in
  the Master Driver has the same link for its image rules. The Audio
  Fingerprinter guide now explains how to register an AcoustID application key,
  what the per-user API key is for, how keys are stored and how to override
  them. No feature or warning was removed.
- **The Windows installer now installs version 3.5.1.** The new file is
  `AudioSuite-Pro-Setup-3.5.1.exe`, and Help > About in a copy installed from
  it reads `Version 3.5.1`. It carries the 3.5.1 source and tools.

### Fixed
- **Undo Tag Edits now follows the saved colour palette and theme.** Its window
  uses the same Light, Dark or System theme, colour palette, text sizes and
  control styles as the other Audio Suite tools. Changing the palette or theme
  in Master Driver Settings applies the next time Undo Tag Edits opens.
- **Audio Refinery Quick Help shows its guide sections again.** Quick Help for
  Audio Refinery now lists Overview, Setup, Dry Run and Output Safety, Results
  and Troubleshooting instead of opening an empty window.
- **Include subfolders switches in the standalone tools and the Master Driver
  ENRICH tab now have a `Guide: Include Subfolders` link.** Metadata Scrubber,
  Album Art Sync, ASX Playlist Extractor, Channel Tools, Key Detector and
  Mood Analyzer now show the link beside the switch. The Master Driver ENRICH
  tab links its global switch to the guide. The switches that already had a
  link now name the option, instead of the shorter `Guide` label. The Album
  Art Sync guide now explains the switch in its Setup section.
- **Guide links keep the highlighted line readable in Dark mode.** The line
  that a Guide link opens now uses dark text on its pale-yellow highlight
  instead of white text, so it can be read in Dark mode.
- **Folder pickers accept legal names with apostrophes, brackets, parentheses,
  commas, ampersands and accented letters.** A folder named
  `[2025] I've Tried Everything But Therapy (Complete Edition)` is now kept
  when you pick it with Browse. Paths that contain `..`, a reserved Windows
  device name, a control character or a character Windows forbids are still
  refused.
- **CD Ripper shows the right tracks for each disc of a multi-disc set.**
  Read Disc now picks the MusicBrainz disc that matches the disc in the drive,
  so disc 1 of a two-disc release shows disc 1's tracks instead of disc 2's
  tracks. The Album Metadata area shows the disc number and total disc count,
  such as Disc: 1 of 2. The CD Ripper guide and its Setup & Lookup picture are
  updated.
- **A stop requested before a Tag Editor scan begins is honoured.** The scan
  used to clear the request and load the whole folder; it now stops at once.
- **The Music Format Converter command line refuses an empty `--quality`
  value.** An empty value now exits with status 2 and names the four accepted
  choices instead of selecting highest.

## [3.5.0] - 2026-12-15

### Added
- **Utility cards remember their settings between sessions.** Every value a
  card uses for a batch, including which tools are ticked, is saved when Master
  Driver closes and restored at the next launch. A missing or older saved value
  falls back to the card's own default.
- **Each utility card shows its step number and whether it can run.** The
  header gives the step's place in the batch and marks it Ready or Blocked as
  the card's fields change, with a switch turned off counting as Ready. Each
  card also carries one sentence on where its step sits in the run, and the run
  report opens with the order used.
- **A Spectral Viewer batch with an export folder writes images without opening
  a window.** Every file gets its own PNG in the chosen folder, and a dry run
  writes nothing. A batch with no export folder opens the window as before.

### Changed
- **The blocked-run dialog names the field that is missing.** When a step
  cannot run because a required field is blank, the dialog now lists the tool
  and the reason, such as the output folder it needs, instead of only the tool
  name.
- **The Converter and CD Ripper cards follow a format change at once.** A
  pre-filled or newly chosen format now updates the Converter's Bit Depth
  field and the CD Ripper's quality slider and format list without waiting for
  a click, and the slider stays in place. When the Converter resets a bit depth
  the chosen format cannot carry, it now says so beside the field instead of
  changing the value silently.
- **The Spectral Viewer and Track Splitter cards check typed values before
  launch.** A bad time window, maximum frequency or naming pattern marks the
  step Blocked, and the blocked-run dialog gives the tool's own reason.
- **The Windows installer now installs version 3.5.0.** The new file is
  `AudioSuite-Pro-Setup-3.5.0.exe`, and Help > About in a copy installed from
  it reads `Version 3.5.0`. It carries the 3.5.0 source and tools.

### Fixed
- **Every tool that can write changes now asks `Write Changes?` before a live
  run.** Live Update used to ask only in Key Detector and Mood Analyzer; all the
  other tools that write files, tags or undo history now show the same question
  and start only after `Yes`. `No` leaves the files untouched.
- **Artwork Extractor asks before closing while a run is in progress.** Closing
  the window during a run now shows a `Run In Progress` question: `Yes` stops
  after the current file and closes the window when the run ends, and `No`
  returns to the run. Closing an idle window still closes without a question.
- **Mood Analyzer refuses an Analysis Duration outside 10 to 600 seconds.** The
  GUI now checks the typed value against the same range as the command line and
  Master Driver and shows an `Invalid Duration` message with the reason, so the
  run does not start. The guide is updated.
- **The Music Format Converter command line treats `--quality low` as low and
  rejects unknown values.** Low now selects the low tier for every format (for
  example 128 kbps MP3 and 16-bit AIFF), and an unknown or numeric value exits
  with status 2 and names the four accepted choices: highest, high, medium and
  low. The guide and CLI reference are updated.
- **The metadata scrubber command line describes its video support.** Its
  `--help` text now says it scrubs metadata from the supported audio and video
  files, not only MP3 files.
- **Undo This Run now works in Channel Tools, Restoration and Pitch / Time, and
  Spectral Repair adds Undo Save.** Channel Tools, Restoration and Pitch / Time
  record one undo batch for each live run, so Undo This Run restores what the
  run changed or removes the files it created; Spectral Repair adds an `Undo
  Save` button beside `Save` that puts back the file as it was before the last
  save, stays greyed out until a save, and reloads the restored file; the
  Restoration, Pitch / Time and Spectral Repair guides are updated. Undo This
  Run now reports skipped files and names restore failures in a warning, and a
  failed undo keeps the button available to retry.
- **Audio Refinery's Undo This Run restores rewritten audio as well as tags.**
  Each in-place snapshot now stores the file's bytes before the write, so undo
  puts back the audio and its tags. The Audio Refinery guide is updated.
- **Tag Editor's Stop button now stops a folder load walk.** The Processing
  tab's Stop button is enabled during a load, and either Stop sets the shared
  stop flag that ends the walk instead of loading the whole folder.
- **Spectral Viewer range captions and the CD Ripper status line are no longer
  clipped.** The Spectral Viewer's left panel now fits `10 to 140` and `256 to
  16384` at 1200 x 800, and the CD Ripper's drive status sits on its own wrapped
  line under the buttons instead of being cut off at 900 px. Their guide
  pictures are retaken.
- **The guides now describe the 3.4.0 windows, and every guide picture was
  retaken from the running tool.** The tool guides, the command-line reference,
  the Glossary and the suite pages now match the current labels, options,
  defaults, formats and Master Driver card fields. Every picture shows the
  current Glossary, Help and Quick Help buttons, the run summary line, the Stop
  button, and the report path with Undo This Run and Report Folder... on the
  Results tab. The Glossary now puts Hum Removal inside the Noise Reduction
  panel, the cue sheet entry names the tool that splits one, and Pitch / Time
  is spelled as the window spells it.
- **The new-user presentation and the README match the app.** The slides show
  the Master Driver's four tabs, the Refinery's full stage order and the
  current tool and format lists, and the README notes that the Audio Refinery
  is the REFINE tab rather than a card.
- **The security page and the suite overview name the current protections and
  options.** The security page lists the programs the suite may start and the
  encrypted Audio Fingerprinter keys that belong in a backup, and the overview
  lists every window that has Include subfolders.

## [3.4.0] - 2026-12-14

### Added
- **A new Glossary explains the audio words the guides use.** The page holds
  87 definitions in one A to Z list, in plain British English.
- **Every guide ends with the words it uses.** Each tool guide and the CLI
  reference now close with a short list of the audio words that document
  prints, with the same plain definition as the Glossary. A word earns a place
  only when the guide uses it twice or more, so a word from a file name or one
  passing example stays out. The Master Driver leaves the Refinery's stage
  names to the Refinery guide. A reader no longer has to search an 87-word page
  for the word in front of them.
- **The Glossary opens from every window.** Each tool window now has a
  Glossary button beside Help, and the Master Driver has Help > Glossary. The
  installer carries the page, so it works on a fresh machine.
- **Every guide now names the Glossary.** Each user guide and the CLI
  reference opens with one sentence: some words may be new to you, the Glossary
  explains them, and Help > Glossary in the Master Driver opens it.

### Fixed
- **The File Reorganizer card marks its destination as required.** A batch with
  no output directory used to launch the window and then stop with *No
  Destination*. The card now says the folder is required, in the same red line
  the Stem Separator card uses, and the batch reports the step as unconfigured
  instead of opening a window that refuses the run.
- **The Duplicate Finder card now shows when its quarantine folder is not
  used.** Choosing *delete* or the ASX-stub replacement greyed the field's input
  only, so an empty white box still read as a folder the run would use. The
  caption, the field's fill and the Browse button now turn grey together, and
  the row follows every route that sets the disposition, not only a click in
  the list.
- **A Tag Field Updater step with no pattern now blocks the batch.** Ticking
  *Tag from filenames* on the card while the pattern box was blank launched the
  window anyway, and the window then warned at start and did nothing. The card
  now says a pattern is required above the box, and the batch reports the step
  as unconfigured instead of launching it, the same way the Stem Separator card
  blocks a run with no output folder.
- **Two batch steps no longer send a setting their window ignores.** The
  Duplicate Finder card sent its quarantine folder even when the run was set to
  delete duplicates or replace them with an ASX stub, and the window reads that
  folder for quarantine only. The File Reorganizer card sent an empty
  `--output-dir` when no destination was chosen, which is not what the window
  does; it now sends the flag only when a folder is set, and the window still
  says "No Destination" itself.
- **Three more Utility card controls now reach the run.** The Tag Field Updater
  card held one filename pattern, so a batch could not try the window's several
  patterns in turn or reload a saved action group by name. The card now has the
  window's pattern box, one pattern per line, and a Saved group list that fills
  it. The Library Statistics card offered CSV and JSON, while the window's
  Export dialog also writes an M3U playlist and an HTML report; both now have a
  field on the card and reach the run. The Stem Separator card kept its own
  copy of the device names and showed no device status, so a batch could pick
  CUDA and never learn that torch would use the CPU; the card now offers the
  same choices as the window and shows the same sentence, refreshed when the
  choice changes.
- **The Duplicate Finder card and its window offer one similarity range.** The
  card's slider ran 0.01 to 1.00 while the window's ran 0.02 to 0.40, so a batch
  could ask for a rate the window cannot set. Both now read `THRESHOLD_MIN` and
  `THRESHOLD_MAX` from `duplicate_finder/core/models.py`, and a cross-cutting
  test builds both sliders and compares them.
- **The Spectral Viewer card has the window's Time window and Max frequency
  fields.** The card could not set the slice of the file to render or the top
  frequency to show, so a batch always drew the whole file at full range. The
  launcher now reads `--start-s`, `--end-s` and `--max-freq`, and the window
  opens on them. The `-s` suffix keeps `--start`/`--end` for the driver's
  auto-start and auto-end handshake.
- **The Music Format Converter card offers the rates and depths the converter
  accepts.** The card kept its own sample-rate list, so it offered 8000, 11025,
  16000 and 22050, which the validator refuses, and it could not ask for 88200,
  176400 or 192000. It also left out 32-bit float. Both lists now come from the
  tool's own presets. The card also gains the window's TPDF dither switch, which
  sends `--no-dither` when cleared.
- **Three Utility card controls now reach the run.** A batch step showed a
  value the run did not use. The CD Ripper card's quality level and Verify
  Rips mode stopped at the launcher: a driver launch always ripped at the
  format's first level and verified twice. Both now pre-fill the window, and
  the rip uses them. The Spectral Viewer card's colour map was read and then
  dropped, so every launch drew magma; the window now opens on the chosen map.
  The Library Statistics card's Camelot tick reached the checkbox but not the
  CSV a scan writes; `--camelot --export-csv X` now writes the column, the same
  way the Export dialog does.
- **Every Utility card now offers the controls its window offers.** A batch
  run can set the same options a hand run sets, and some cards could not set
  them while others sent a different value than they showed. The CUE Sheet
  card has the sheet file, album title and album artist. Library Statistics
  has the window's Incremental, Full and Direct scan modes and the Camelot
  tick. The Track Splitter has the naming pattern and the window's slider
  steps. The Spectral Viewer has the colour map. The Spectral Repair card has
  the selection start and end, the heal method and the FFT size. The Tag
  Field Updater has the Tag from Filenames block. The Audio Joiner's output
  file has a Browse button. The Restoration and Pitch / Time sliders use the
  window's own bounds and steps, and the File Reorganizer starts at the
  window's pattern templates.
- **Preview decisions works in the Master Driver, and in the Audio Refinery
  window.** The button in the Best Audio row was greyed out in the Master
  Driver's REFINE tab, and in the standalone window it measured nothing and
  showed no text. It now measures the first files in the source folder, shows
  the file and the time each measurement came from, and writes nothing. The
  scan follows the Include subfolders choice.
- **Preview decisions says what it is doing, and its report opens in its own
  window.** The measurement ran on the window's own thread, so the window
  stopped answering and the button looked dead while it worked. It now runs in
  the background: the row says which file it is on and how many there are, and
  the button is greyed until it finishes. The report - one line per file - then
  opens in a window that scrolls, so the stage cards keep their height instead
  of being squeezed into the bottom of the screen.
- **Analyse noise works in the Master Driver.** The button sits in the Noise
  Reduction card, under Settings, and was greyed out in the REFINE tab. It now
  measures the folder's first file and reports the hum, the noise floor and the
  profile region a run would choose, exactly as the standalone window does.
- **Analyse noise measures in the background too.** Its one decode ran on the
  window's own thread, so a slow file froze the window while the button looked
  dead. It now names the file while it works, and the report appears in the
  Noise Reduction card itself, where the stage is set up.
- **Analyse noise stays usable while the noise stage's Auto box is ticked.**
  Ticking Auto greys that stage's settings, because Auto supplies them for the
  run, and it greyed the Analyse button with them. That is exactly when you
  want to see the noise the run would decide on. The button now stays live in
  the Audio Refinery window and in the Master Driver's REFINE tab, while the
  card's own settings stay locked.
- **The CD Ripper card offers the output quality and verification the
  standalone window offers.** The card has a Quality control again: it lists
  the chosen format's own levels and the level picked there reaches the
  ripper, instead of the format's default. It also has the Verify Rips row,
  with twice, off and accuraterip.
- **The Master Driver's cards react to the choices they offer.** Channel
  Tools now shows the rule the chosen operation applies, Duplicate Finder
  explains each duplicate handling and greys the Quarantine folder when a run
  would not use it, and the Music Format Converter greys Bit Depth unless the
  output format carries one. Each card now does what the standalone window
  already did.
- **The Glossary says when no word program is set.** On a computer with no
  program for Word files, Help > Glossary now says so, gives the path of the
  file, and opens its folder, instead of leaving Windows to ask which program
  to use.
- **A program opened the wrong way now says what to do.** Windows starts a
  `.pyw` file from the install folder with a different Python, so the program
  stopped and wrote an error to the log, with no message on the screen. It now
  shows a short notice: start the programs from the Start Menu group
  AudioSuite-Pro, and do not open the `.pyw` files in the install folder. The
  Start Menu shortcuts already worked; this changes only what the wrong launch
  tells you.
- **`audiosuite` works from any folder again.** The command installed with the
  suite failed with `ModuleNotFoundError: No module named 'audio_suite_shared'`
  unless it was run from the install folder. It now finds the suite wherever
  it is run from, and it does not change the `PYTHONPATH` of the window you
  ran it in.
- **Uninstalling the suite removes its PATH entry.** The installer added
  `…\AudioSuite-Pro\bin` to your PATH, so you could type `audiosuite` in any
  folder. The uninstaller used to leave that entry behind, pointing at a folder
  that no longer existed, and every command window opened afterwards inherited
  it. The entry is removed now, and the rest of your PATH is left as it was.

## [3.3.1] - 2026-12-11

### Added
- **Help > About names the version you are running, and copies it.** The About
  box shows the suite version, such as `Version 3.3.1`, and a Copy button puts
  that line on the clipboard so you can paste it into a message. A short
  "Copied." under the button says the copy worked.
- **A slider's value can be typed as well as dragged.** Every numeric slider
  now has an editable box above its track. Type a number and press Enter, or
  leave the box, and the slider moves to it: a value past the end of the range
  is pulled to the nearest end, and one between two steps lands on the nearest
  step. The box always shows the value the slider holds. A slider that offers a
  fixed list of choices keeps a read-only label, because it has no number to
  type.
- **Each program's Setup tab says what its run will do.** A short sentence sits
  under the Setup heading, saying what the run reads and what it writes. It is
  the same sentence in all 27 programs of the shared window, so the tab answers
  the question "what happens if I press Start?" before the button is pressed.
- **The Results tab names the run's report.** After a run the tab shows the path
  of the report file beside View Log. The report is still written in the music
  folder you scanned, and it is now easy to find again after the window has
  closed.
- **Reports can go to a folder you choose.** A new *Report Folder...* button on
  the Results tab picks a folder, and every later run writes its report there.
  Choose No, or pick nothing, and reports stay in the music folder, which is
  where they go until a folder is chosen.
- **A run can be stopped without closing the window.** The Processing tab has a
  Stop button. The file being written finishes and keeps its result, the report
  is written, and the files not yet started are skipped. The button is for the
  long batch that turns out to be working on the wrong folder.
- **Stop now reaches every program that runs a folder.** Fourteen programs run
  their own loop and used to ignore the Stop button, so it worked only in the
  others. Stop now ends Album Art Normalizer, Album Art Sync, Album Genre
  Tagger, Artwork Extractor, ASX Playlist Extractor, CD Ripper, Duplicate
  Finder, File Reorganizer, Library Statistics' cover pass, Pitch / Time,
  Spectral Repair, Tag Editor, Tag Field Updater and Track Splitter after the
  item in hand, and the run report says how many were not started. The two
  album programs stop between albums, because an album's tags or covers are
  decided together. Duplicate Finder moves nothing if a stop arrives during its
  scan, because acting on a half-done scan could remove a file whose duplicate
  was never examined. Closing the window while a batch
  runs now shows *Run In Progress*: Yes stops the run, writes its report and
  then closes the window; No goes back to the run.
- **The run you have just watched can be undone from its own Results tab.**
  *Undo This Run* puts back the tags that run wrote. It acts only on the run of
  the window's own tool, asks before it changes anything, and is greyed out when
  the run wrote nothing that can be undone.
- **A short help page is inside the window.** *Quick Help* opens a short page in
  the app, which a fresh machine can show without a word processor. The Help
  button still opens the full guide.

### Changed
- **A window opens at a size the screen can hold.** The 850x950 and 1250x950
  windows were taller than a 1366x768 screen, so Start sat below the desktop. A
  window now opens inside the screen - 80 pixels shorter than its height and 40
  pixels narrower than its width, with a 640x480 floor - and a size saved on a
  bigger screen is cut down to fit instead of being kept out of reach.
- **The preset dialog can be cancelled, and it no longer overwrites in
  silence.** *Save Preset* gains a Cancel button, says why it cannot save a
  blank name instead of closing, and asks *Replace preset?* before a saved name
  is overwritten.
- **An error about a file now names the file.** A failure that held a path used
  to show one of sixteen general sentences; it now names the file it is about,
  and does not say the name twice when the sentence already holds it.
- **A live run asks before it writes.** A Live Update run whose window is on
  screen now shows *Write Changes?* before it touches the first file. Yes starts
  the run; No leaves every file as it was. A Dry Run never asks, and a run the
  Master Driver starts is not held, because nobody is there to answer.
- **BPM Analyzer remembers its band and its analysis length.** The minimum,
  maximum and duration values are saved with the rest of the settings, so a
  repeated task starts where the last one left off instead of at 75-175 BPM and
  30 seconds.

### Fixed
- **`audiosuite doctor` names the version of an installed copy.** An
  installation made by the installer carries no pip package record, so the
  check used to print `installed not installed` and `version UNKNOWN` while
  the copy was complete and current. It now reads the version from the
  `pyproject.toml` the copy ships, says where it read it, and passes the
  version check, so a correct installation is no longer told to repair
  itself.

## [3.3.0] - 2026-12-09

### Added
- **Album Art Sync can scan a library tree, one album per folder.** The tool
  gains an *Include subfolders* tick box, the shared
  `--recursive` / `--no-recursive` pair on its command, and a switch on its
  Master Driver card. Off is the default: a run reads only the folder you
  chose. With it on, every folder holding audio is treated as its own album -
  its first file supplies the artist and album, that album is looked up once,
  and the selected cover is written to that folder's files only, so one
  album's cover never reaches another's. A folder whose tags cannot be read,
  or whose lookup or write fails, is logged as `[SKIP FOLDER]` and the rest of
  the run carries on. The run log and report state `Sub-folders: yes` or
  `Sub-folders: no`, and a tree run adds `Folders: N`.

### Changed
- **Album Art Sync and Album Art Normalizer use sliders throughout.** The
  Album Art Sync card's Max Resolution, Min Image Dimension and Album Match
  Threshold are sliders over the values the command accepts, and its Setup
  tab now shows the minimum dimension and the match threshold as well, so the
  card offers nothing the window does not. Album Art Normalizer's card shows
  Target Size as a slider over the same four sizes its window offers.
- **Library Statistics' export paths offer a Browse button.** The Setup tab
  gains an *Export (optional)* group with a CSV field and a JSON field; Browse
  picks the file, and a set field is written when a scan finishes. A name with
  no folder is written beside the scanned folder, and the extension is added
  when it is missing. The Master Driver card's two export fields get the same
  button, so a batch scan writes the same files from the same choices.
- **Every slider now shows its value and the range it accepts.** The
  Audio Refinery's Dynamics controls - threshold, ratio, attack, release,
  makeup, ceiling, lookahead and the limiter's release - are sliders instead
  of typed boxes, bounded by the ranges the stage itself enforces; so are the
  normalise stage's true-peak target and the Parametric EQ band's frequency,
  gain and Q, the frequency on a logarithmic track so the low end stays
  usable. A slider prints the value it currently holds above the track and
  the span it accepts to the right of it, wherever it appears, so no number
  has to be typed to find out what is allowed.
- **The Master Driver's cards read the same way, top to bottom.** Every card
  that scans a folder now shows *Include subfolders* as its first option,
  above the card's description and its own settings, so the same choice is
  always in the same place. Numeric settings are sliders instead of typed
  fields - BPM range and analysis length, worker counts, restoration
  thresholds, splitter gaps, spectrogram FFT size, stereo width, tempo and
  pitch shift, and the rest - and a range's two ends cannot be dragged past
  each other. Any card that writes to a folder offers a Browse button, so the
  destination is picked rather than typed: CD Ripper, Track Splitter,
  Tag-Based File Reorganizer, Spectral Viewer and Duplicate Finder's
  quarantine folder join Music Format Converter and Stem Separator.
- **Every Master Driver card slider is the same width.** The Reference LUFS
  track on the ReplayGain Analyzer card was wider than the slider on every
  other card; all card sliders - including the worker counts and a range's two
  ends - now draw the same track, so the Settings rows line up.
- **Every program's settings are sliders too.** The individual windows now
  match the Master Driver: BPM range and analysis length, the fingerprinter's
  match score and length limit, genre coverage, the lyrics request timeout,
  joiner gap and crossfade, stereo width, tempo and pitch shift, splitter
  thresholds, spectral repair's attenuation and FFT size, spectrogram colour
  range and FFT size, converter target loudness, and the Silence Trimmer's
  worker count are sliders instead of typed boxes. Drop-downs that offered a
  numeric range are sliders that still offer only those values: album-art
  sizes, embedded-art resolutions, the converter's sample-rate and bit-depth
  presets, and the CD Ripper's per-format quality levels. Every slider prints
  its current value above the track and its accepted span to the right.
- **The Master Driver's BPM card matches the BPM Analyzer window.** Its
  minimum, maximum and analysis-duration sliders now span 40-300 BPM,
  60-400 BPM and 10-300 seconds, the limits the standalone window validates,
  so a range the card offers is one the run accepts.
- **Every Setup tab reads in the same order.** A program's tab now shows its
  Run Controls strip, then the options every program shares - *Include
  subfolders* and *Presets* - then its own settings, then the button. The
  *Include subfolders* switch used to sit at the end of each program's own
  options, the preset row came above the Run Controls strip in the Music
  Format Converter, Pop & Click Remover and Silence Trimmer, and Album Art
  Sync and Channel Tools placed the switch among their own controls. Nothing
  about what the options do has changed; only where they appear.
- **The Music Format Converter's Setup tab reads top to bottom.** The
  **START CONVERSION** button now sits at the bottom of the tab, below the
  settings, instead of sitting between the settings and the Run Controls
  strip. The shaded box that explained what a conversion does has been
  removed; this guide's *Supported Formats*, *Setup* and *Conversion
  Behaviour* sections already cover that material.
- **The Audio Fingerprinter's Setup tab reads top to bottom too.** Its
  **START FINGERPRINTING** button now sits at the bottom of the tab, below the
  settings and the *Include subfolders* switch, instead of sitting between
  them and the Run Controls strip.
- **Every program's start button now sits at the bottom of its Setup tab.**
  The ASX Playlist Extractor, Artwork Extractor, Audio Joiner, Channel Tools,
  CUE Sheet Generator, Pitch / Time and Track Splitter used to place their
  launch button above the guidance that follows the options; the CD Ripper
  put START RIPPING above its track grid; and the File Reorganizer's
  Preview / Execute / Stop row and Library Statistics' Scan Library / Refresh
  / Export row sat directly under their settings rows. Each is now pinned to
  the bottom of the tab, below every option and explanation, so the page
  reads in one direction: source and run controls, options, then the button
  that starts the run.

### Fixed
- **Restoration's Setup tab fits the screen again.** The four repair modes,
  their sliders and their explanations asked for 1331 pixels of height, more
  than a 1152-pixel-high desktop shows, so the last mode and even the
  **BEGIN RESTORATION** button could sit out of reach. The settings now scroll
  in their own column: the title, the Run Controls strip, the *Include
  subfolders* switch and the start button stay in place at any window size,
  and a scrollbar appears only while the settings are taller than the space
  they have.
- **Five more Setup tabs fit the screen.** The Music Format Converter, Audio
  Refinery and Audio Fingerprinter asked for more height than a Setup tab gets
  at the shipped window size, so their start button sat below the bottom edge
  - in the Audio Refinery's case the **BEGIN REFINERY** button was not drawn
  at all. The Stem Separator and Duplicate Finder were close enough that a
  window saved even slightly shorter clipped theirs. All five now scroll their
  settings in their own column, as Restoration's does: the title, the run
  controls, the start button and the *Include subfolders* switch stay in
  place, and the Audio Refinery's stage cards scroll inside a launch row that
  keeps its height, so an expanded pipeline can still be started.

## [3.2.0] - 2026-12-06

### Added
- **The Master Driver's ENRICH tab has one Include subfolders switch for
  every card.** Ticking it ticks every ENRICH card's own *Include subfolders*
  option and clearing it clears them all, in the same way SELECT ALL works. It
  changes only the ENRICH cards: a utility's or the Refinery's scope keeps its
  own setting. Off is the default.
- **Audio Fingerprinter and ReplayGain Analyzer can scan sub-folders on
  request.** Both ENRICH tools gain an *Include subfolders* tick box, the shared
  `--recursive` / `--no-recursive` pair on their commands, and a switch on their
  Master Driver step. Off is the default: each run reads only the folder you
  chose, and turning it on walks the sub-folders, keeping each folder's album
  gain (ReplayGain) or album cluster (Fingerprinter) separate. The tick is
  remembered across restarts and the run report states `Sub-folders: yes` or
  `no`. A tree that used to be scanned whole now needs the switch ticked.
- **Ten tools can scan sub-folders on request.** BPM Analyzer, Tempo Analyzer,
  Key Detector, Mood Analyzer, Genre Sync, Stem Separator, Album Art Normalizer,
  Lyrics Manager, Restoration and Channel Tools each gain an *Include subfolders*
  tick box, a `--recursive` / `--no-recursive` pair on its command, and a switch
  on its Master Driver step. It is off by default, so a run of one folder
  behaves exactly as it did; when it is on, a tool's window remembers the tick
  across restarts, each file is reported by its path inside the scanned folder,
  and the run report states `Sub-folders: yes` or `no`.
- **Audio Refinery can scan sub-folders, and an output folder now mirrors the
  tree.** A recursive run writes `Album A/01 - Track.flac` to
  `<output folder>/Album A/01 - Track.flac` instead of flattening it, so two
  albums holding tracks of the same name no longer overwrite each other, and
  *Play Result* follows the first file into its own sub-folder. A source folder
  that holds only album folders is no longer refused with "No Audio Files" when
  the scan goes below it, and the run report states `Sub-folders: yes`.
  Album mode measures each discovered folder as its own album, so a tree of
  albums keeps each album's relative levels instead of moving every album by
  one gain. The album table and `refinery_album.csv` then put a *Folder* column
  first, which a run that measured one album does not have; files loose in the
  scanned folder are an album of their own, shown as `.`.
- **Metadata Scrubber can scan sub-folders on request.** Its Setup tab gains an
  *Include subfolders* tick box, its command a `--recursive` / `--no-recursive`
  pair, and its Master Driver step a matching switch. It is off by default, so a
  single-folder scrub behaves exactly as before; when it is on, the tag checklist
  samples the whole tree, each result names its path inside the scanned folder,
  the run report states `Sub-folders: yes`, and the tick is remembered across
  restarts and saved with a preset.

- **Album Genre Tagger can scan sub-folders, one album at a time.** Its Setup
  tab gains an *Include subfolders* tick box, its command a `--recursive` /
  `--no-recursive` pair, and its Master Driver step a matching switch. Off is
  the default, so a run still treats the folder you chose as one album; when it
  is on, every folder below it that holds audio is read, gated and written as
  its own album, so a sub-folder's genre never reaches its parent's or its
  neighbour's files. A folder that fails the coverage gate is skipped while the
  others are written, the run report states `Sub-folders: yes` or `no`, and the
  tick is remembered across restarts.
### Removed
- **Mood Analysis Batch Tagger has retired.** Mood Analyzer's *Include
  subfolders* switch does everything it did — one run over a whole tree, the
  same three mood tags with the same values, and the same per-file report — so
  the standalone window, its `audiosuite mood-analysis-batch` command and its
  guide are gone. Analyse a tree with one Mood Analyzer run; the Master Driver
  no longer shows its utility card.

### Fixed
- **`audiosuite replaygain --text` names each track and its ReplayGain values.**
  A text run printed only the per-file counter (`[3/12]`) and
  `Folder done: <path>`, so a finished album showed no track name, gain or peak.
  Each folder now prints its album gain and peak followed by one line per file,
  in filename order, with the file's name, its loudness, and the track gain,
    track peak and status it received. A file that could not be measured keeps
  its name and the reason in its error line.

## [3.1.0] - 2026-12-03

### Added
- **Channel Tools can fold a 5.0 or 5.1 file to stereo with a documented
  matrix.** The new *Surround downmix* operation applies ITU-R BS.775 -
  `L = FL + 0.707 FC + 0.707 BL`, `R = FR + 0.707 FC + 0.707 BR`, LFE excluded -
  names it in the rule line, and applies the headroom attenuation it reports
  (7.66 dB for 5.1), so no source within full scale can clip the result. Every
  other rule still refuses a surround file by name rather than picking a pair.
- **Library Statistics' QC payload reports each channel on its own.** The
  `--qc-json` output gains a per-channel peak and RMS list, in channel order,
  beside the per-channel DC offset it already carried. A 5.1 file whose centre
  channel sits 6 dB quiet is now visible instead of averaged into one figure;
  the nine QC columns and the CSV export are unchanged.
- **A QC row now says which channel map its loudness figure refers to.**
  Loudness is weighted by channel role - the surrounds count 1.41, the LFE
  0 - so a 5.1 number is not a stereo one. Every QC row carries the layout
  the container declares (`channel_layout`) and the weighting the figure
  was taken with (`loudness_weighting`), in both `--qc-csv` and
  `--qc-json`, and the pass prints the standard once above the table. A
  file whose container declares no layout says so instead of guessing.

### Changed
- **A source with more channels than the target holds is skipped, not
  downmixed.** Music Format Converter reports
  `[SKIPPED] <file> - '<file>' has 6 channels, and MP3 holds at most 2; this
  suite does not downmix silently.` and carries on with the rest of the batch.
  MP3 and Speex hold at most two channels; FLAC, WAV and AIFF carry the layout.
- **Audio Refinery refuses a run whose stages would narrow the layout.** If the
  decoded source has 6 channels and the finished audio has 2, the file is
  reported as an error naming both counts and no output file is written,
  instead of a silently downmixed file replacing the original.

### Fixed
- **`audiosuite scrub` keeps the custom tags the window keeps.** The command
  built its preserve list from the three preservation flags alone, so a
  headless run cleared every custom field the Metadata Scrubber window's
  checklist had saved (the `metadata_scrubber_kept_tags` selection). It now
  reads that selection and preserves those tags, exactly as the window does.
- **Five more CLI commands now start from the preferences their window saved.**
  `audiosuite tempo` uses the saved tempo scheme, `audiosuite lyrics` the saved
  provider, timeout, skip-existing and plain-fallback settings,
  `audiosuite fingerprint` the saved release region, `audiosuite channels` the
  operation the last run applied, and `audiosuite mood-analysis-batch` the saved
  analysis duration. Each falls back to its old default only when nothing has
  been saved, and an explicit flag still wins, so a scheduled run and a window
  run no longer produce different tags or different audio.

## [3.0.0] - 2026-12-01

**This is a major release by the suite's own definition - three new subsystems,
not extensions of existing ones - and nothing in it breaks an existing
workflow.** Audio Refinery can render a chain of your own VST3/AU plugins, in an
isolated worker process with a two-minute per-file limit, so a plugin that
crashes or hangs fails one file and the batch continues. Spectral Repair opens a
recording's spectrogram and lets you attenuate or heal a region you drag,
reporting what the audio outside the selection did; a ten-minute file renders
its grid at 960x420 in 1.41 s, and one revert restores a whole folder to its
pre-run SHA-256. Restoration gains three modes beside `declip`, each measured on
the audio it wrote and each refusing a plain gain change: de-crackle takes 20
injected clicks to 0 with the residual peak 23.0 dB down, wow/flutter takes
30-cent wow to 0.5 cents (98 %) without moving the duration, and de-reverb takes
a synthetic room's late/early ratio from -14.0 to -31.6 dB (17.6 dB) with the
tilt at +0.02 dB per octave and the dry attack -0.19 dB.

### Added

- **Restoration can reduce reverb.** The **Repair mode** selector gains
  `dereverb`: the room's tail is measured as the ratio of late (150-400 ms)
  to early (0-80 ms) energy around the file's attacks, and the repair
  subtracts the tail its decay model predicts while protecting the first
  50 ms of every attack, so the dry sound stays where it was. The report
  quotes the late/early ratio before and after, the change in the dry
  component's spectral tilt and the change in pre-onset energy. On seven dry
  clicks convolved with a synthetic room of RT60 0.6 s the ratio falls from
  -14.0 to **-31.6 dB** (17.6 dB down), the tilt moves +0.02 dB per octave
  and the early level -0.19 dB; a dry file is left byte-identical and a
  steady pad is skipped because it has no decaying tail. `--mode dereverb`
  with `--dereverb-rt60` (0.6 s by default) on the command line; the Master
  Driver card and presets carry the mode and its setting.

- **Restoration can correct wow and flutter.** The **Repair mode** selector
  gains `wowflutter`: slow pitch drift - the wander of a tape, a warped disc or
  a tired speed crystal - is measured as a pitch track, in cents against the
  file's own median pitch, and the repair time-warps the audio back to a steady
  speed without changing its length. The report quotes the drift before and
  after, how far the mean pitch moved and how far the duration moved. On 2 s of
  a 1 kHz tone with 0.5 Hz, 30-cent wow the drift falls from 21.7 to **0.5
  cents** (98 %), the mean moves +0.35 cents and the duration +0.00 ms; a steady
  tone is left byte-identical, and a plain -6 dB gain change fails the
  measurement because it moves no pitch. Files whose drift is below the
  **Minimum drift** setting (3.0 cents by default) are skipped, and a correction
  that does not reduce the measured drift is discarded. On the command line,
  `declip` accepts `--mode wowflutter` with `--wow-drift-cents`; the Master
  Driver card and presets carry the mode and its setting.

- **Restoration can remove impulse clicks.** The tool gains a **Repair mode**
  selector: `declip` (the default, unchanged) or `decrackle`. A click is a
  sample standing at least four times (+12 dB) above the median of the audio
  around it, no wider than 2 ms and louder than the samples either side of it -
  which is why a drum hit is not treated as damage. Each click is rebuilt from
  the clean samples either side, and the run reports what it measured on the
  file it wrote: the click count before and after, the **peak residual** left in
  1 ms windows around them, and the change in the rest of the file, so a run
  that only made the file quieter is visible as one. A repair that does not
  reduce the click count is discarded and the file left as it was. On a
  reference with 20 injected clicks the count falls from 20 to 0 with the
  residual 23.0 dB down and the rest of the file unmoved (+0.00 dB); a plain
  -6 dB gain change on the same reference fails that measurement. On the
  command line, `declip` gains `--mode` with `--crackle-ratio` and
  `--crackle-max-ms`; the Master Driver card passes the mode and both modes'
  settings, and a preset saves them.

- **Spectral Repair: edit a recording's spectrogram and write it back.** A
  new tool opens an audio file, draws its spectrogram, and repairs the region
  you drag a box around. **Attenuate** lowers a band - a hum, a whistle, a
  resonance - by the amount you enter; **Heal** fills a hole from the audio
  either side of it, which is how a click, a cough or a chair creak comes out.
  Every edit reports what it measured: the cells it changed, how far the band
  fell, and whether the audio just outside the selection moved. That last
  figure is the honest one - a repair that only lowered the volume moves both
  together and says so. Undo and Redo walk the edits without touching the
  file, Before shows the recording as it was opened, and Save writes the
  audio back keeping its format, sample rate, bit depth and tags. Each save is
  one step you can revert in the Undo Tag Edits window. The headless
  `audiosuite spectral` command repeats one saved selection across a folder,
  with `--dry` to measure without writing anything; a file the selection
  cannot address is skipped and left untouched, and one revert restores the
  whole folder.

- **Audio Refinery can render a chain of your own VST3/AU plugins.** The Setup
  tab gains a **Plugins** panel: **Add…** picks a `.vst3` or `.component`
  bundle, **Up**/**Down** set the order, **Bypass** keeps a plugin in the chain
  without rendering it, and **Parameters…** pins its parameter values. The
  suite ships no plugin binaries and downloads none - a chain stays empty until
  you add one. The chain renders in its own worker process, one per file, after
  the EQ, Dynamics and Enhancement stages; a plugin that crashes, fails to load
  or overruns the two-minute per-file limit fails that file only, and every
  remaining file renders with it skipped. A file the chain could not render is
  reported with the plugin's name, and the batch report carries one line naming
  the plugin that was skipped, so a chain that silently stopped working is
  visible. **Safe mode** bypasses every plugin for a run and puts back exactly
  the switches it changed. The Plugins card is collapsed until you open its
  **Settings**, like every other stage, so the Setup tab keeps its previous
  height and the launch button stays on screen on a laptop. The chain is saved
  with the rest of the stage settings. On the command line, `refine` gains
  `--plugin PATH` (repeatable, in render order), `--plugin-state FILE` (a chain
  saved from the panel, including
  each plugin's state and parameter values) and `--no-plugins`; a missing bundle
  or a damaged preset is one command error before any file is opened, and a Dry
  Run says it did not render the chain.

- **A launcher's command window can stay open after the run.** A player that
  starts `audiosuite` closes the command window it created as soon as the
  command finishes, so the summary of a short run was gone before it could be
  read. Add `--no-end` after the command - `audiosuite bpm "D:\Music" --no-end`
  - and the window waits for you to press Enter; `--end`, the default, closes
  it as before (`--noend` is accepted for it too). A script, a pipe and a
  burst's extra launches never wait: the option does nothing without a terminal
  to read, and nothing on a window the suite hid for a launch another run has
  already claimed. `--no-end --json`
  still prints one JSON document, with the prompt on stderr. `spectrogram`'s
  `--end` is still the end of the rendered window in seconds, so that command
  takes `--no-end` alone.

### Changed

- **Spectral Repair's report says what you will hear, not only what it
  wrote.** The band figure used to be the mask's own attenuation, so an 18 dB
  request read as an 18 dB drop while the saved audio fell about 14.7 dB on a
  steady tone: the frame straddling the start of the selection is not edited,
  and the band's own leakage sits just beside the cells the operation wrote.
  The report now prints both figures - the level in the mask and the level
  measured in the audio the edit renders - and Save repeats the audio's figure
  for the file it wrote.

- **A burst of launches no longer opens a command window for every track.**
  MusicBee's external application starts `audiosuite` once for each selected
  track, and Windows gave every one of those processes its own command window,
  so a ten-track selection opened ten windows and only one of them was doing
  the work. A launch whose window belongs to that launch alone now hides it
  straight away, and the run that starts working shows its window again; a run
  another run has already refused keeps its window hidden while it reports
  that. A window you opened yourself from a terminal is left alone, so a music
  player now shows a single command window for an album.

- **Lyrics Manager runs over a folder once, however many times it is
  launched.** A player that starts `audiosuite lyrics` for each selected track
  - MusicBee's external application does - used to start one process per
  track, all scanning and tagging the same album at the same moment. The first
  run now does the work; the others report `Another audiosuite run is already
  processing this folder: lyrics, PID 12345, started 2026-11-29T09:04:05; this
  run did nothing.` and exit 1 without writing a file. The guard belongs to
  the folder rather than to one command, so a different tool started over the
  same folder - BPM Analyzer while Lyrics Manager is working, say - is refused
  the same way instead of rewriting the tags underneath it. The album's tags
  are written by one run instead of ten, and its lyric lookups are no longer
  refused by the service for arriving in a burst.

- **Every tool that rewrites tags now waits its turn over a folder.** The
  same one-run-per-folder guard is shared by Lyrics Manager, BPM Analyzer, Key
  Detector, Tempo Analyzer, Mood Analyzer, Mood Analysis Batch Tagger, Album
  Genre Tagger, Genre Sync, Tag Field Updater, Metadata Scrubber, both
  album-art commands, ReplayGain Analyzer and Audio Fingerprinter, so
  a second tool started over the album you are already working on reports
  `Another audiosuite run is already processing this folder: bpm, PID 12345,
  started 2026-11-29T09:04:05; this run did nothing.` and exits 1 instead of
  saving a tag block over the one the other run has already read. The
  commands that write new files - Audio Refinery, the format converter, the
  splitter, the joiner and the renamer - are unaffected, because they leave
  the source album alone.

- **A window and the Master Driver take the same turn over an album.** A batch
  started from a tool's own window - and a Master Driver step, which opens
  that window with the album on its command line - now claims the folder it is
  about to tag, so a command-line run or another window started over the same
  album is refused with the same sentence instead of rewriting the tags
  underneath it. The claim is taken before any file is touched and released
  when the run ends, even if it fails: a refused window reports `Folder
  Already In Use`, names the run holding the folder, changes nothing and
  leaves its Start button ready. As on the command line, the tools that write
  their results elsewhere are unaffected.

### Fixed

- **Safe mode keeps its switches when the settings reload.** A settings file
  or a preset rewrites the run's chain, and the Plugins card used to forget
  which switches Safe mode had changed: turning it off afterwards restored
  nothing, so a plugin you had isolated could render on the next run. Safe
  mode now remembers the switches by plugin, keeps every plugin a reload
  writes bypassed while it is on, and puts back exactly the switches it
  changed when you turn it off. While it is on, bypassing a plugin by hand is
  refused with a line saying why, because Safe mode and an active plugin
  cannot both be true.

- **A run that never started no longer keeps its album claimed.** If a window
  took the folder and then could not start its work, the claim stayed until
  the window closed: that album could not be processed again from the window,
  and every other run over it - another window, a command line, a Master
  Driver step - reported the folder in use while nothing was happening. The
  window now gives the claim back as soon as the start fails, and one program
  still never claims a folder twice, so the release cannot let two runs write
  one album's tags at the same moment.

- **A Master Driver step that was refused is reported as refused, not
  completed.** The one-run-per-folder guard made a parallel batch with two tag
  writers over one album refuse the second step. That window said so, changed
  nothing and exited cleanly, and the batch counted it as completed: the report
  said a tag writer had written the album when it had not. A window the driver
  launched now closes with an exit status of its own when it refuses, instead
  of sitting idle behind a dialog the batch would wait on for ever, and the
  report marks that step refused and skips every step that depended on it
  rather than running them over untagged files.

- **The command line no longer stops when it cannot write to the terminal.**
  In a PowerShell window every line went through Click's Windows console
  writer, which raised `OSError: Windows error: 6` and ended the run before it
  read a single file, so a batch looked as though it had found nothing while
  every file kept its old tags. Every command's progress, errors, summary and
  the stale-install warning are now written straight to the terminal's own
  streams, which the same window accepts without complaint.

- **The command line now records what it ran.** Every run writes its
  command - `Command: audiosuite bpm "D:\Music\Album" --dry` - to
  `logs/audiosuite_cli.log`, and a command it refuses is written there with
  the reason it gave, including a command name it does not recognise. The
  file no longer sits empty: `--log-level` still chooses what you see in the
  window, while the log always keeps at least normal running detail. A refused
  command is shown once in the window, in its usual usage form; the logged copy
  is kept for the files rather than echoed back underneath it.

- **Help pages print in a PowerShell window too.** `audiosuite --help`,
  `audiosuite <command> --help` and the `artwork`, `cue` and `plugins` help
  pages are written straight to the terminal instead of through Click's
  console writer, so asking the command line for help no longer ends in
  `Windows error: 6`.

- **`audiosuite --version` prints in a PowerShell window too.** The version
  line is written straight to the terminal instead of through Click's console
  writer, so asking which version is installed no longer ends in
  `Windows error: 6`.

- **A `--json` run that cannot deliver its document now fails visibly.** If
  the document cannot be written — a closed or detached stdout, or a handle
  the console has taken away — the command says why on stderr and exits 1,
  instead of finishing at 0 with an empty stdout. A script that parses the
  payload can trust exit 0 to mean a document was delivered.

- **A mistyped command line now explains itself instead of crashing.** If a
  command was given the wrong input — a track where it needs its album folder,
  for example — the run printed nothing and ended with a crash report. It now
  shows the usage line and the reason (`Error: Invalid value for 'DIRECTORY':
  Directory '…' is a file.`) and exits with status 2, so a script can tell a
  mistyped invocation from a failed one.

- **Every tool's per-file line is plain ASCII.** The arrow separating a file
  name from its outcome printed as a literal `\u2192` on a Windows console,
  because the console's text encoding cannot represent it; Album Art
  Normaliser's skip lines did the same with an em dash. BPM, Tempo, Mood, Genre
  Sync, Album Art Normalizer, Key Detector, Metadata Scrubber, Music Format
  Converter, Lyrics Manager and the shared in-place workflow now use `->` (or
  `-`), so `[TAGGED] Vienna.mp3 -> synced lyrics` reads the same everywhere.
  The output test now inspects the per-file display line, the log line and the
  action text both lines are built from, so a new arrow cannot slip back in;
  reading the log line also caught the remaining em dashes in BPM, Key
  Detector, Mood Analyzer, Lyrics Manager and Album Art Normalizer's error
  lines, and Music Format Converter's conversion arrows, so the saved run
  report is ASCII too. Two lines escaped that pass because the text comes back
  from a function the display line calls: Album Art Normalizer's skip line
  ("No embedded artwork - skipped.") and the Fingerprinter's match detail
  (`[TAGGED] Vienna.mp3 - Vienna - Ultravox (score 0.98)`). The test now
  follows those calls, so the whole line is read wherever it was built, and a
  size reads `800x800` instead of the multiplication sign a console garbles.

- **Album Art Normaliser's session log is plain ASCII.** Its section rules were
  runs of box-drawing lines, sizes read `800×800`, each file's outcome sat
  behind an arrow and each failure behind a cross - none of which a Windows
  console can print, and all of which are written into the run report the View
  Log button opens. The rules are dashes, a size reads `800x800`, the arrow is
  `->` and a failure starts `ERROR:`.

- **The Fingerprinter's album and ISRC report lines are plain ASCII too.** The
  run report's `[ALBUM] ... decided` and `[ISRC] ...` lines are written into
  the scanned folder's `fingerprint_*_log.txt`, where an em dash is a character
  a Windows console and the copied report cannot print. They now use ` - `,
  like every other report line, and the output test reads those report lines
  directly, so one cannot slip back in.

## [2.9.0] - 2026-11-20

### Added

- **Audio Refinery can work out its own settings from the file.** A new
  **Best Audio** option measures each file before processing it and chooses the
  stages' parameters instead of using the values in their panels. Tick the
  Best Audio box to do that for all six stages that support it, or tick the
  smaller **Auto** box in a single stage's header. Audio Normaliser has no Auto
  box: its loudness target, true-peak ceiling and album mode are delivery
  decisions rather than measurements, so Best Audio never touches them.

  It is an addition, not a replacement. A stage still runs only when its own
  checkbox is ticked, its preset name is never changed, and a manual run or a
  saved preset behaves exactly as it did. While a stage's Auto box is ticked,
  that stage's manual entries are greyed out with a caption saying why; the
  values you typed stay in them and come back, editable, the moment you untick
  Auto.

  What it decides, per stage: the click repair width (narrowed to the widest
  defect actually found, never widened); whether detected silence is worth
  cutting; which hum partials to notch (the ones the file carries); whether the
  broadband gate is safe for this file; one high-pass band when the file has
  real sub-bass rumble; whether a bypassed limiter must hold the delivery
  ceiling; and, for a Custom enhancement rack, a presence and high-shelf lift
  capped at 2 dB each. A lossy source whose top octave is missing is reported
  rather than boosted.

- **A read-only Preview decisions button** in the Best Audio row measures the
  first 25 files of the source folder and reports what each stage would choose
  for them, naming the file and the time. It starts no run, writes no file and
  records no progress.

- **Every run that used Best Audio writes `refinery_decisions.csv`** beside the
  run log: one row per file per stage, naming the measurement, the value, the
  threshold it was compared against and the parameter it produced. Skipped
  files appear there too, since they print no stage lines.

- **A Best Audio run measures what it wrote.** After a file is written the run
  re-measures it, and if it missed what it claimed - a true-peak ceiling, a
  loudness target, new clipping - the report says so with both numbers and
  leaves the audio alone.

### Changed

- **The results tab opens with level matching ticked after a Best Audio run.**
  The difference a measured run makes is mostly a level difference, so the
  comparison starts fair; the switch is the same one as before and can be
  unticked, and a manual run's default is unchanged.

- **`audiosuite refine` and the Master Driver accept `--best-audio` and
  `--auto-stage`.** The first is the all-six shortcut; the second is repeatable
  and names one stage. An explicit list wins over the shortcut, and a Driver
  run sends one `--auto-stage` per selected stage in pipeline order.

## [2.8.0] - 2026-11-18

### Added

- **Audio Refinery can measure a folder before deciding to clean it.** The
  Noise Reduction panel's new **Analyse noise** button reports the hum a file
  carries (50 or 60 Hz, which partials and how far above the floor), the noise
  floor, and the profile region a run would choose - measured with the same
  detectors and on the same first file the run would take, and written nowhere.
  It is a report rather than a preview of the sound, so it answers "is this
  stage worth enabling, and where should its profile sit?" without changing a
  byte. Fixed alongside it: white noise whose high partials happened to stand
  out was reported as 60 Hz hum (one file measured order 6 at 9 dB), and the
  detector now requires a partial at the mains frequency or its octave, so a
  clean recording is reported as having no hum.

- **Audio Refinery's Noise Reduction stage now says what it removed.** Each
  file's line and the run report carry the hum it measured (`39 dB above
  floor`, `none detected`, or `60 Hz manual` for a fixed setting), how much the
  broadband half removed on its own, and the share of the spectrum it touched
  (`bins=78%`) - so "20 dB off 2 % of the sound" no longer reads like "every
  frequency thinned a little". A run that writes a file having removed under
  0.5 dB warns instead of implying a result: `WARNING: removed under 0.5 dB, so
  this run changed almost nothing`. A no-op and a clean file are now
  distinguishable; a clean file still writes nothing at all.

- **Audio Refinery works out each file's noise floor instead of assuming
  it.** **Auto profile (quietest, flattest stretch)** is now on, so the floor
  comes from a window the file chooses instead of the first 500 ms. That
  default was an intro more often than it was noise: a hot intro set a floor
  that pulled 4 dB out of the music while the real floor survived. The stage
  keeps every 400 ms window within 12 dB of the quietest stretch in the file -
  anything louder is content, not a floor - trials the flattest 12 against its
  loudest stretch, drops any whose profile would take more than 1 dB out of it
  (a
  window of the music itself measured 22.9 dB there, a window 10 dB under a
  noise bed 1.0-2.2 dB), then decides by flatness, with level breaking a
  flatness tie. That order is what makes a musical rest safe. A rest can be the
  quietest stretch in the file and still be music: its profile gates the rest
  (23 dB measured) while removing 0.04 dB from the hiss the run exists to
  remove. But on a music/rest/hiss file the rest's profile and the hiss's
  profile both take 0.00 dB out of the loudest stretch, so the trial ties at
  zero there and flatness - the hiss reads 0.85 against a tonal rest far below
  it - picks the hiss, not the trial. The per-file line and the run report
  name the window used and its reading
  (`profile=auto 12.4-12.8 s at -62 dBFS, trial 0.0 dB`), and unticking the box
  keeps the **Noise Start (ms)**/**Noise End (ms)** region as the override,
  reported as `profile=manual 0-500 ms`.

- **Audio Refinery's hum removal measures the file before it notches it.**
  **Enable Hum Removal** now defaults to **Auto (detect)**: it decides whether
  the mains hum is 50 or 60 Hz, finds which harmonics actually carry it and how
  strong each is, and notches only those. A 50 Hz recording no longer loses
  eight 60 Hz-spaced notches out of its bass, and a hum carrying only its
  fundamental no longer loses seven silent ones. Each file's line and the run
  report state the finding (`hum=on 50 Hz auto, 4 harmonics, 21 dB`), so what
  was measured is visible; a manual **50 Hz**/**60 Hz** choice remains as the
  override that notches the fixed cascade, so a known-hum catalogue behaves as
  it did.

- **Audio Refinery's Noise Reduction panel can run a neural model.**
  The stage already removed mains hum and gated hiss against a noise profile it
  measured from a region you picked. A new **Engine** choice beside
  **Enable Broadband Noise Reduction** adds **Neural (RNNoise)** - the same
  speech-trained model that needs no noise profile - so a file that needs hum
  removed and broadband noise suppressed is cleaned in one pass and one encode
  instead of a REFINE run followed by a denoise run. **Neural Amount (%)** blends
  the model's output with the source, because the model is trained on speech and
  attenuates tonal content. Its output carries 16-bit resolution whatever the
  source's, so a file wider than 16 bits is refused with its name and depth
  instead of being quietly lowered - the spectral gate handles those files at
  full depth. **Allow 16-bit output** is the explicit opt-in for a run that does
  want the downmix: the file is then written genuinely at 16 bits, not into a
  wider container, and the per-file line names the depth it narrowed from.
  `audiosuite
  refine` gains `--broadband-engine`, `--denoise-amount` and
  `--allow-16bit-output`, and the first run
  that selects the neural engine offers to install it; a headless run without it
  stops once with the install instruction instead of failing every file. The spectral
  profile engine remains the default, so an existing preset, settings file or
  command behaves exactly as it did.

### Removed

- **The standalone ML Denoiser program is retired.** Its RNNoise engine now
  runs inside Audio Refinery's Noise Reduction stage (**Engine - Neural
  (RNNoise)**), so the program, its launcher icon, its Master Driver card, the
  `audiosuite denoise` command and its guide are gone and the suite ships one
  fewer tool. Nothing is lost from a REFINE run: the same model, the same
  **Neural Amount (%)** blend, the same 16-bit refusal with its opt-in, and the
  per-file line that reports the attenuation it measured. A script that called
  `audiosuite denoise` should run `audiosuite refine` with
  `--broadband-engine neural` and `--denoise-amount` instead.

## [2.7.1] - 2026-11-15

### Added

- **M4A, WMA and WavPack files now report clipping, dropouts and phase.** Those
  three QC columns were counted from samples the audio library read, and it
  cannot open a lossy container: in one 405-track library 187 files reported
  them blank while their loudness and true peak measured normally. The samples
  now come from an FFmpeg decode when the library refuses the file, at the
  file's own sample rate and channel count, so a whole share of a library stops
  dropping out of three columns. Thirteen M4A tracks that had lost all three
  now report them - one with 736 clipped frames and one silence run. For a
  lossy file the figures describe what the decoder outputs, which is what a
  player feeds to the converter.

## [2.7.0] - 2026-11-15

### Added

- **The before/after audition can now compare at the same loudness, blind.** Two
  switches sit beside Play Original and Play Result: **Level match** measures both
  files and turns down the louder one, so a louder master cannot win an A/B it
  should not; **Blind A/B**, which relabels the pair as A and B in a random order
  and holds the mapping back while you listen. Nothing is ever boosted, your files
  are never rewritten - the matched pair is a temporary preview - and a file whose
  loudness cannot be measured says so instead of playing an unfair comparison.

- **The library export can now tell you how the audio itself sounds, not just how
  it is tagged.** `--qc` adds nine quality-control columns to a CSV or HTML
  export - integrated loudness, loudness range, true peak, sample peak, crest
  factor, DC offset, phase correlation, clipped samples and dropouts - and the
  HTML page gains a section naming the worst offenders, clipping first. The same
  table is available on its own with `--qc-csv` and `--qc-json`, and
  `--qc-workers` measures several files at once - by default half your CPU
  cores, capped at eight, so a QC export no longer runs one file at a time.
  Measured on a 405-track library of album-length files, that is about 0.46 s
  per track at the default against 3.1 s one at a time; more workers stopped
  paying past that point.
  The run reports how many files were measured and which was worst, and the
  same counts and ranking appear in
  the JSON payload and at the top of the HTML section, so the three never
  disagree. It is opt-in because it decodes every file. A figure that does not
  exist is left blank rather than shown as zero: a mono file has no phase
  correlation, and a file shorter than three seconds has no loudness range.

- **An album run's per-track table is on the Results tab, not only in a file.**
  The Refinery's Results tab now lists the album report under the counters: one
  row per track with the album's loudness, that track's loudness and true peak,
  the gain it was given, whether the ceiling limited it, and how far it ends from
  the album target. A run that was not in album mode shows no table, because
  there is no album to report.

- **Album loudness runs now report every track, not just the album.** A run in
  Album loudness mode writes `refinery_album.csv` beside its own log, one row
  per track: the album's measured loudness, that track's measured loudness and
  true peak, the gain it was given, whether the true-peak ceiling limited it,
  and how far it ends from the album target. A track more than
  `--album-deviation-lu` LU away (default 3) is named in the batch report, so a
  track the album's single gain left behind says so instead of hiding in the
  numbers. A Dry Run shows the same table and writes no audio.

- **A new Pitch / Time tool changes a folder's speed or pitch.** Tempo mode
  plays each file faster or slower without moving its pitch, so a rehearsal can
  be slowed down to learn a part; Pitch mode moves the pitch without changing
  the length, so a song recorded in the wrong key can be moved into a singable
  one, and 12 semitones is an octave. Every result is written beside its source
  under a name that says what was done - `song_tempo_1.25.wav`,
  `song_pitch_-2st.wav` - so the original is never replaced. The source's
  sample rate, channel count, bit depth and tags are kept. A setting that asks
  for no change is reported as a skip instead of re-encoding the file for
  nothing. The Master Driver card picks the mode and sends that one setting,
  and the command line gains `audiosuite pitchtime`, which takes `--rate` or
  `--semitones` (never both) and `--dry` for a run that measures without
  writing.

- **The Audio Refinery's Dynamics stage has its own Setup panel.** Tick the
  stage, open Settings, and you can set the compressor (threshold, ratio,
  attack, release and makeup gain) and the limiter (ceiling, lookahead and
  release). The range each control accepts is printed beside it, and a value
  outside that range is reported in the panel and kept out of the run. Loading a
  preset or launching from the Master Driver shows the settings the run will
  use, and SELECT ALL includes the stage.

- **The Audio Refinery can now even out a track's dynamics.** A new Dynamics
  stage adds a compressor, which turns down the loudest passages so the quieter
  ones can be heard, and a true-peak limiter, which stops the output going
  above a ceiling you set. It runs after Parametric EQ and before Audio
  Enhancement. On the command line, `refine --stages dynamics` runs it, and any
  one of `--comp-threshold`, `--comp-ratio`, `--comp-attack`, `--comp-release`,
  `--comp-makeup`, `--limiter-ceiling`, `--limiter-lookahead` or
  `--limiter-release` selects it as well. The run log reports the measured
  maximum and average gain reduction plus the output's loudness and true peak. A
  setting outside its range is refused before any file is opened, a bypassed
  stage leaves the file byte-identical, and copy mode refuses the stage, because
  a stream copy cannot decode the audio.

- **The Parametric EQ has its own panel and a live response curve.** Pick a
  kind of band, type its frequency, gain and Q (how wide the band is), then
  press Add or Update to put it into the run. Selecting a row loads it back for
  editing, and Remove deletes it. The curve under the table is drawn from the
  same filters the run applies, so it shows the shape the file will get, and
  Bypass keeps the bands while leaving the sound alone. High-pass and low-pass
  bands grey out the gain and Q boxes, because the installed engine's
  first-order filters take neither. The stage is included in SELECT ALL on the
  Refine tab.

- **The Audio Refinery can shape tone with a parametric EQ.** A run may now
  stack up to eight bands - low shelf, high shelf, peaking, high-pass or
  low-pass - each with its own frequency, gain and Q, where the enhancement
  presets offer only three fixed shelves. On the command line,
  `refine --eq-band "peaking,1000,2.5,1.0"` adds a band (repeat the flag for
  each one), and `--stages eq` runs the rack; giving a band selects the stage,
  so a flag and a stage list cannot disagree. The rack runs after noise
  reduction and before enhancement, so the preset's compressor and limiter act
  on the shaped signal, and it is saved with the rest of the settings. A band
  at or above the file's Nyquist frequency (half its sample rate) is refused
  rather than moved, and a bypassed or empty rack leaves the signal
  bit-identical. High-pass and low-pass bands are first-order in the installed
  engine: they take no gain and no Q, and one that carries either is refused
  instead of ignored. The Setup tab shows the bands in a table with a live
  response curve, drawn by measuring the filters the run applies.

- **Help > Licences shows the licence texts that ship with your copy.** The
  Master Driver's Help menu has a new **Licences** entry. It opens a read-only
  window listing the suite's own GPL-3.0 licence, the third-party notices, and
  the two bundled programs' LGPL texts together with a record of the upstream
  release each came from. The texts are read from your installation
  (`%LOCALAPPDATA%\AudioSuite-Pro\licenses\`) and fall back to
  `packaging/licenses/` in a source checkout, so the entry works before an
  installer has been built. **Open in default app** hands the selected file to
  your usual viewer, and a copy that ships no texts says so instead of opening
  an empty window.

- **`audiosuite licences` prints the same texts in a terminal.** The command
  prints each document's title and full text, and `--json` publishes the
  inventory: the folder this copy reads from plus each document's title, file
  name and character count. A packaging script or a licence audit can therefore
  read what a build carries without a display. Both views read one source, so
  the command and Help > Licences cannot disagree about what a copy ships. The
  exit status distinguishes a build with no texts (0) from one whose texts
  cannot be read (1).

### Changed

- **The guides spell English the same way throughout.** Every guide's prose now
  uses British spelling - normalised, analyser, behaviour, centre - instead of
  the mix of two that had built up, including in two section headings. The words
  the suite itself ships keep their own spelling: a button caption, an
  operation name, a command name and a folder name are quoted as they appear on
  screen and in a terminal. No instruction, measured figure or setting changed.

- **What's New now reads in plain English.** Every entry in this file says what
  you can do or will see, instead of naming the function, test or module behind
  it, and a term such as LUFS, true peak or dry run is explained the first time
  it appears. Entries that carried a number keep it where the number changes the
  decision to upgrade, and entries were restated in British spelling. Nothing
  about how the suite behaves has changed, and no release has been renumbered:
  this is the same history, written for someone who does not read the code.

- **The Audio Refinery guide explains tone and dynamics in depth.** The guide
  now covers every Parametric EQ band kind, with measured Q width, shelf
  behaviour, a table of fixes by frequency and command-line examples. It also
  covers every Dynamics control, with measured reduction figures, how to read
  the run's maximum and average reduction and output levels, starting points
  for four kinds of job, and what the stage cannot do. A new section, How the
  Stages Work Together, explains the fixed order - why EQ runs before Dynamics,
  and Dynamics before the enhancer and normaliser - and walks an over-bright CD
  rip through the whole chain. Both panels are pictured with Settings open, and
  the chain's complete Dry Run report is reproduced line by line, beside the
  report the same chain writes on a live run, so a reader knows what each stage
  will say before running anything. It also explains what a Dry Run reports in
  Peak target mode.

### Fixed

- **Files whose names contain a semicolon or an ampersand are measured instead
  of refused.** The measurement pass rejected any path holding ``;``, ``|``,
  ``<``, ``>``, a backtick or a double quote, with "Dangerous character in
  argument" - so a downloaded track storing its title as "Shanks &amp; Bigfoot"
  or "Feel The Love" in quotes never reached FFmpeg at all, and the export
  reported it with no loudness, peak or range. The characters are ordinary in a
  filename: no shell ever ran, so refusing them protected nothing and lost the
  measurement. Those five files in a 405-track library now report their
  loudness, true peak and range like any other. A NUL is still refused, because
  an argument cannot carry one, and the internal wrappers now refuse a shell
  outright rather than accepting one through an option.

- **Key Detector names a key for dense mixes whose harmony is buried under the
  drums.** A file whose first analysis finds no defensible key is analysed a
  second time with the percussion removed, and gets a key when the harmony in
  that view is clear. A file the first analysis names keeps its key, because the
  second view never overrides one. Noise and atonal material is still reported
  without a key, and accuracy on the labelled corpus is unchanged at seven of
  eleven.

- **Key Detector judges a track whose opening has no key on the rest of the
  song.** The first analysis only ever heard the opening 90 seconds, so a track
  that starts with a spoken passage, a drum roll-in or a bare pad was reported
  DETECTED (not tagged) even when the song itself had an obvious key. A file at
  least twice the analysis duration long is now measured a second time from its
  middle, at the same length and against the same evidence bar, and that second
  measurement supplies the key only when the first found none - a key the first
  analysis names is never changed. Files too short to hold two full windows, and
  material with no key anywhere, are reported exactly as before.

- **BPM Analyzer no longer skips a track whose first 30 seconds are an intro.**
  The opening window was the only audio analysed, so a song that starts with a
  free-time intro, a spoken passage or a bare pad was refused as having no
  discernible beat even when its body had an unmistakable groove. On one album
  three of 37 tracks were skipped that way, and the same three measured
  0.47-0.56 against the 0.10 minimum once their middle was examined. A track at
  least twice the analysis duration long is now measured a second time from its
  middle, at the same length, and the better-evidenced window decides the tempo.
  The minimum itself has not changed, so a genuinely beatless file is still
  skipped and left untagged.

- **A Dry Run's Normalise line quotes the audio the run will normalise.** The
  preview measured the source file, so with EQ or Dynamics enabled it named a
  starting level and a planned gain the live run would never use: the same
  reference track read -15.9 LUFS in a Dry Run and -20.8 LUFS in the run that
  wrote it. The preview now measures the audio the stages produced, through a
  temporary file it removes before returning, so a Dry Run's Normalise figure
  matches the live report and no file is touched.

- **A Dry Run no longer rewrites files in the Audio Refinery.** The window's
  mode only reached its own display, and the command line only reached the JSON
  summary, so a Dry Run processed and overwrote every file while reporting
  itself as a dry run - including a run started from the Master Driver with Dry
  Run ticked. The mode now reaches the settings the pipeline reads: a Dry Run
  decodes, measures and reports what each enabled stage would do, and leaves
  every file byte-identical.

- **Channel Tools waits when the Master Driver's Auto Start is off.** A launch
  that supplied a folder applied the channel setting immediately and rewrote
  the files, even though Auto Start had not been ticked. Auto Start now decides:
  with it off the window opens with the folder and rule ready and waits for
  Apply Channels, and with it on the batch starts as before.

- **The Audio Refinery accepts a run whose only stage is Parametric EQ.** Both
  the standalone window and the Master Driver's LAUNCH REFINERY answered
  "Please enable at least one Refinery stage" for an EQ-only selection, because
  their check still listed the five stages that came before the EQ stage.

## [2.6.0] - 2026-11-11

### Added

- **A new artwork command: save embedded covers out, or report where they are
  missing.** `audiosuite artwork extract <folder>` writes each file's cover
  beside it as `cover.jpg` or `cover.png`, choosing the extension from the
  image's own bytes so PNG data stored under a JPEG label is not written as
  `.jpg`. An existing cover file is kept untouched, bytes and timestamp
  included, unless you pass `--force`, and `--recursive` covers a whole library
  tree. `audiosuite artwork report <folder>` lists the files with no embedded
  artwork and, with `--min-bytes` or `--min-dimension`, the artwork larger than
  a size you set; it changes nothing on disk. Both commands can publish JSON,
  and a format that cannot hold artwork (a WAV or AIFF rip, say) is reported as
  an outcome rather than a failure. Library Statistics' CSV and HTML exports
  gain `has_art`, `art_bytes`, `art_width` and `art_height` columns, added after
  the existing ones, so a spreadsheet shows which albums still need a cover.

- **Library Statistics reports missing artwork, including on a repeat scan.**
  The Missing Data tab, the console report and the `stats --json` payload now
  say how many files have no embedded artwork, and the run report prints the
  same number. An incremental scan still answers for a library it did not
  reopen, so a repeat scan stays as fast as before; a cache written by an
  earlier version is read once more to fill the fact in, rather than reporting
  a guess.

- **An album view that fills in missing covers.** The new Artwork Gaps tab
  lists every album with files that have no embedded artwork, worst covered
  first. Its Extract Covers button writes a `cover.jpg` (or `cover.png`) beside
  each listed album, taken from a picture a file in that album already has, so
  a player shows a cover without any file being retagged. Dry Run reports the
  same outcome without writing, an existing cover file is kept unless the run
  replaces it, and an album with no artwork anywhere is reported rather than
  changed. The pass writes `library_stats_artwork_log.txt` into the scanned
  folder, and the tab's View Artwork Log opens it.

- **A picture of how much of the library has covers.** The Charts tab now shows
  an Artwork Coverage panel beside its tag charts. It counts the files that
  embed a cover against the rest of the library and prints the percentage, from
  the counts the scan already took. Clicking the panel opens the Artwork Gaps
  tab, so the figure leads straight to the albums it counted.

- **The artwork list and chart keep up with covers you have just written.**
  After a live cover pass, the albums it covered leave the Artwork Gaps list and
  the Artwork Coverage figure counts their files as covered, so the dashboard
  shows the finished work without another scan. A dry run changes nothing, an
  album whose folders were only partly covered stays listed, and the next scan
  measures the files again.

- **Artwork Extractor: a window, and a Master Driver batch step.** Extracting
  covers now has its own window (`Artwork_Extractor.pyw`): pick a folder, set
  the name for the cover file, choose whether an existing one may be replaced
  and whether sub-folders are read, then run live or as a dry run that writes
  only the report. Every run writes `artwork_extractor_sync_log.txt` or
  `artwork_extractor_dry_run_log.txt` beside the files it read, and View Log
  opens it. On the Master Driver's UTIL tab, in the Tags & Artwork section, the
  card carries the same three options, and a batch schedules the window as its
  own step, passing the driver's folder, mode and Auto Start/Auto End settings.
  The step depends on no other step.

- **Exact duplicate matching, by bytes or by decoded audio.** The Duplicate
  Finder can now answer a narrower question beside its fingerprint scan.
  `--exact only` groups files whose bytes are identical - a renamed copy, a
  backup - or whose samples decode identically even when their tags differ, and
  skips fingerprinting entirely; `--exact also` reports both kinds in one run.
  The report labels a byte-identical copy `[EXACT]` and a decoded match
  `[EXACT PCM]`, so the two claims stay distinguishable, and a file an exact
  group already names is not counted again in a fingerprint group. Matching is
  off by default, so an existing scan behaves exactly as before. Hashing
  decodes each file, so the exact modes take longer than a fingerprint scan;
  both hashes are cached beside the fingerprint. The window's **Exact
  matching** control, the Master Driver card and the batch pass the choice
  through, and the JSON payload adds `exact_groups`, `exact_duplicates` and
  `hashed`.

- **A CUE sheet for a folder of tracks, from a window or the command line.**
  CUE Sheet Generator (`CUE_Sheet_Generator.pyw`) describes every file in a
  folder as its own track and writes `album.cue` beside them. A track number
  comes from the file's track tag, then from an `NN - Title` file name, then
  from its position; titles and performers come from the same tags, and you can
  set an album title and artist. A folder where two files claim one track
  number is refused with both file names named, rather than written as a sheet
  a player cannot read. A dry run writes the run report and leaves an existing
  sheet alone. The window is on the Master Driver's UTIL tab and can run as a
  batch step, which uses the driver's folder and mode through the same shared
  builder as `cue generate`.

- **Copy tag fields from a reference file, or from a saved template.** The Tag
  Editor's Setup tab has two new buttons. **Copy Fields…** lets you choose a
  reference track and the fields to take from it, review a per-field comparison
  in a dry run, then apply. **Templates…** saves the selected row's values under
  a name and applies one to a selection. The command line does the same without
  a window: `tag-edit TARGET --copy-from REF --fields title,artist`, where
  TARGET is a file or a folder. Fields the reference does not carry are left
  alone and named in the status line, a file whose format cannot take a field
  is reported with that format's reason instead of being skipped silently, and
  one undo batch covers the whole apply.

- **A peak target beside the loudness target.** The Refinery's Normalise stage
  can now move a file by the difference between its true peak (the highest
  level it reaches between samples) and a target you choose, instead of pushing
  loudness to a LUFS figure: use `--target-mode peak --target-peak -1.0`, or
  the new Target row on the Setup tab. One fixed gain is applied, so a track
  keeps its own dynamics and only its level moves. A file already inside the
  tolerance is left byte-identical, and the stage reports both the sample peak
  and the true peak it measured after writing. A gain that would pass full
  scale is held by the limiter rather than clamped. Peak mode works for WAV and
  AIFF as well as the normalise encoders, keeps a 24-bit source at 24 bits, and
  cannot be combined with Album loudness: choosing one clears the other, and
  the command line refuses the pair.

- **The Normalise stage now writes WAV and AIFF.** Loudness and album mode no
  longer refuse a PCM container: a WAV or AIFF file is normalised in place,
  keeps its own bit depth (a 24-bit master stays 24-bit) and its sample rate,
  and album mode measures a PCM album like any other. A format the stage still
  cannot write is refused with a message whose format list comes from the same
  table that decides it, so the message cannot go stale.

### Changed

- **Key Detector's command line analyses the same 90 seconds as its window.**
  `audiosuite key` defaulted to a 30-second analysis while the window, the
  Master Driver and the argument parser used 90, so a folder read from the
  command line was analysed over a third of the audio the same run would read
  from the window. All of them now read one setting, and Mood Analyzer - already
  at 90 seconds - reads it too; `--duration` still overrides it. BPM Analyzer
  keeps its separately calibrated 30-second window.

- **BPM Analyzer analyses 30 seconds by default everywhere.** The window and the
  Master Driver used to start at 90 seconds while the `bpm` command used 30, so
  the same track could be tagged by one entry point and reported as having no
  discernible beat by another. The window is now one value, and it is the length
  the beat-detection floor was calibrated on: on a 120-track sample of a
  44.1/48 kHz MP3 library, the 90-second window refused 10% of tracks that 30
  seconds analyses. A shorter window is also faster. 90 seconds and any other
  value from 10 to 300 remain available in the window, in the Master Driver and
  as `--duration` on the command line.

- **The Utilities tab is grouped, and alphabetical inside each group.** Nineteen
  cards sat in one flat list whose order was the history of the tool list - ties
  broken by name, each new tool dropped wherever a number was free - so the last
  cards moved without anyone deciding to. The tab now shows six captioned
  sections in workflow order: Convert & Import, Tags & Artwork, Analysis &
  Inspection, Repair & Processing, Organise & File Handling, then Plugins last
  (the bundled Example Tool is the plugin card). Cards are alphabetical inside a
  group, a caption always starts a fresh row, and a card whose Settings are open
  still spans the full width. The order on screen is still the order a
  sequential batch runs its steps in, so a run now follows the grouped list:
  ASX Playlist Extractor and CD Ripper before Music Format Converter, and
  Album Art Normalizer ahead of the tag tools.

- **The Enrich tab is grouped too.** Eleven cards now sit under five captions -
  Tag Cleanup, Identification, Loudness & Genre, Analysis, Artwork & Lyrics -
  instead of one flat stack. Unlike the Utilities groups, these keep their
  existing order: the enrich sequence is the order in which the tools support
  each other (Tempo Analyzer reads the BPM tag BPM Analyzer writes, Album Art
  Sync runs after the tag rewrites), so grouping only adds headings and never
  moves a tool. A sequential batch therefore runs exactly what it ran before.

### Fixed

- **Re-encoding a WAV folder at a new bit depth or sample rate.**
  `convert --format wav --bit-depth 16`, and the window's WAV bit-depth and
  sample-rate controls, used to skip every WAV file as "same format". A
  same-format WAV job is now rendered when it asks for a depth or rate change:
  with a separate output folder the new file is written there, and with the
  default output folder (the input folder) the file is re-rendered in place
  through a temporary file, so the original is only replaced by a complete
  render. A same-format job with no depth or rate change still skips, and WAV
  stays selectable as an output for a WAV folder.

- **Spectrograms report levels below -80 dB instead of stopping there.** The
  Spectral Viewer's colour range can be set up to 140 dB, but every bin quieter
  than -80 dB used to be stored as -80, so a wider range drew a flat floor
  instead of the quiet detail it promised. A -100 dB tone now measures -98.8 dB
  (rounding and windowing account for the rest); the default 80 dB view is
  unchanged, and digital silence still sits at the bottom of the range.

- **BPM Analyzer's verdict no longer depends on a file's sample rate.** Audio
  was analysed at whatever rate the file was stored at, but the beat analysis
  works in fixed-size steps and the "no discernible beat" floor was calibrated
  on 22 050 Hz clips, so a 44.1 or 48 kHz file was effectively scored on
  half-length steps. Genuine music fell under the floor because of that alone:
  two tracks on one album were reported `[SKIP] ... no discernible beat` while
  the other six were tagged, and the same recording could be refused or tagged
  differently depending on how it was stored - `chopin_rubato_74.ogg` was
  refused at 44.1 kHz although it measures 0.124 against the 0.10 floor at
  22 050 Hz. Analysis now converts every file to 22 050 Hz first, so a
  recording's own rate no longer moves its verdict or its BPM: `hiphop_86.ogg`
  reports 86 BPM whether it is stored at 22.05, 44.1 or 48 kHz, instead of 161
  at the higher rates. Tempos from 44.1 and 48 kHz files can therefore differ by
  a beat level from what earlier versions tagged. Skip lines also print the
  measured score to three decimals, so a near miss can no longer read
  `onset periodicity 0.10, minimum 0.10` as though it had passed.

- **Key Detector and Mood Analyzer report the same result whatever a file's
  sample rate.** Both tools analysed at the rate the file was stored at, and
  both of the features they judge depend on that: the key comes from a
  chromagram whose bins follow the decode rate, and the mood engine's beat
  tracking uses the same fixed step as BPM Analyzer. The same recording could
  therefore be tagged two ways - on one album "After Forever" read G at
  22 050 Hz and Gm at 44.1 kHz, and "Into the Void" read C#m against F#, while
  in the test corpus `krautrock_152.ogg` read `Playful;Energetic;Hopeful`
  against `Hopeful;Warm;Playful`. Both now analyse at 22 050 Hz, the rate their
  thresholds were calibrated on. Keys and moods from 44.1 and 48 kHz files can
  therefore differ from what earlier versions tagged, so re-analysing a folder
  is worthwhile if its key tags look inconsistent.

- **`cue generate` numbers tracks the way it always said it did.** The
  reference and the command's own help stated that track numbers come from the
  files' tags, but only an `NN - Title` file name was read, so a folder whose
  names carry no number got one sheet and a tagged album got another. The
  number is now taken from the track tag first, then from the name, then from
  the file's position, and a folder where two files claim the same number is
  refused with both file names named instead of being written as a sheet a
  player cannot follow. `--json` still reports the same fields.

- **A format the Normalise stage cannot write is skipped, not failed.** An MP4,
  WMA or AAC file in a run that included Normalise used to report `Normalise
  stage failed:` with the encoder message, and the work the other stages had
  already done was thrown away with it. The file now reports a skipped stage
  naming the reason and the formats the stage writes, is left untouched, and
  every other enabled stage still runs. A Dry Run predicts the same skip
  instead of promising a normalisation the live run would refuse. The `[SKIP]`
  line shows the reason exactly as written, so format names keep their capital
  letters.

- **The Master Driver guide lists every utility.** Its Utility Tools section
  named ten of the eighteen, and filed Lyrics Manager under Utility although
  the tool belongs to Enrich. The section is now one list per group covering
  all eighteen, and Lyrics Manager appears with the Enrich tools.

## [2.5.0] - 2026-11-08

### Added

- **Join recordings into one file, with a crossfade or a gap between them.** The
  new Audio Joiner (`Audio_Joiner.pyw`, `audiosuite join`) writes a folder's
  files into one output in the order you set, and the Setup tab shows that order
  as a list you can rearrange, with the planned length of the result underneath.
  A crossfade blends each join over the length you give, equal-power so the
  middle of the fade does not dip the way a straight line does; a gap instead
  inserts silence of that length, and asking for both at once is refused with
  both settings named rather than silently picking one. The joined length is the
  segments plus the gaps minus the overlaps, and it is shown before the run
  starts. When every segment already matches the first file's format, sample
  rate and channel count and no crossfade or gap is asked for, the join copies
  the audio instead of re-encoding it, and the run report says so; otherwise every
  segment is re-encoded to the first file's rate and channels. The output keeps
  the first segment's tags. A file name that itself contains a comma - `1-03
  Johnny, Don't Do It.mp3`, say - is still one entry: the split is confirmed
  against the folder's own files, so the order is honoured instead of the name
  being cut at its comma. `--order` names the join order, `--output` names the
  file, and `--gap-ms` / `--crossfade-ms` / `--copy` / `--no-copy` set the
  rest; an empty `--order` joins every supported file in the folder in sorted
  order. A Dry Run reports the plan and the resulting length and writes
  nothing, and each run writes a report beside the folder it read.

- **Split recordings into tracks at their silent gaps.** The new Track Splitter
  (`Track_Splitter.pyw`, `audiosuite split`) finds the silences in a folder's
  recordings with FFmpeg's own silence detector and cuts each one into numbered
  tracks in a `split/` folder beside it, at the source's own bit depth. Three
  settings decide what counts as a gap - the shortest silence, the level that
  counts as silence, and the shortest track worth writing - and a fragment
  below that length merges into its neighbour instead of becoming a stray file.
  The cut lands halfway through the gap by default; `--boundary start` and
  `--boundary end` give the silence to the track before or after it. Leading
  and trailing silence is discarded rather than written as a track, the run
  report says how much, and a wholly silent file is refused with that reason.
  Each run also writes a CUE sheet describing the source image, so the split
  can be re-created or burned with track marks; `--no-cue` turns it off. A Dry
  Run reports the plan per file and writes nothing.

- **Every tool's guide shows the windows it describes.** All 29 tool guides now
  carry pictures taken from the running program: their Setup, Processing and
  Results tabs, the CD Ripper's Rip tab, and the Spectral Viewer, Master Driver
  and Undo Tag Edits windows. Each Processing picture shows that
  tool's own run - its per-file status lines, worker slots and counters - so
  the Metadata Scrubber guide shows a scrub run and the Genre Sync guide a genre
  resolution, never another tool's output.

- **Album loudness normalisation in the Audio Refinery.** The Normalise stage
  gains an **Album loudness** option and a `--album-mode` flag. When it is on,
  the folder is measured once as a single album - ReplayGain's own definition of
  album loudness - and every track moves by that one gain, so the album's
  relative levels survive instead of each file being pushed to the target. A
  track whose peak plus that gain would exceed the true-peak ceiling is limited
  on its own: only that track's gain is reduced, and the run log names it. An
  album already within tolerance plans no gain and leaves every file
  byte-identical; a Dry Run reports the planned gain per file and writes
  nothing. Album mode uses the same encoders as per-file normalisation, so a
  format with no normalise encoder is refused with the same message. The
  Refinery guide also states the shipped target default (-14 LUFS) instead of
  the retired -16.

- **Exact time-range trimming in the Audio Refinery.** The Trim stage gains a
  **Trim by** choice: Silence (the existing behaviour) or **Exact range**, with
  Start, End and Duration fields and matching `--trim-mode exact`,
  `--trim-start`, `--trim-end` and `--trim-duration` options. An exact range is
  cut from the decoded audio, so it is accurate to the millisecond and the file
  is still written once, with its bit depth preserved. **Stream copy**
  (`--trim-copy`) keeps the source's own frames instead: nothing is re-encoded,
  the cut lands on the container's frame boundary, and the run log reports the
  length the copy actually produced together with the offset - an MP3 frame is
  about 26 ms, which is more than the range asked for. Copy mode covers MP3,
  FLAC, M4A/MP4, OGG and Opus and refuses other formats by name; it also
  refuses a run that enables a stage needing the decoded audio (declick, noise
  reduction, enhance or normalise) before the first file is opened, rather than
  quietly re-encoding. A range past a file's end fails that file with both
  lengths in the message, and a range flag without `--trim-mode exact` is
  refused instead of ignored.

### Fixed

- **Every legal file name is a legal input, everywhere.** The suite's file name
  check accepted only letters, digits, `_`, `-`, `.` and spaces, so it called
  names like `1-03 Johnny, Don't Do It.mp3` or `Ships Don't Disappear (Do
  They_).mp3` unsafe - names every supported operating system accepts - while
  the Track Splitter and the CUE splitter each kept their own copy of the
  character rules. There is now one declaration of the characters no file
  system can hold (the Windows-forbidden set plus control characters and
  reserved device names), and the splitter, the CUE splitter and the Audio
  Joiner all use it. Everything else survives: commas, apostrophes, brackets,
  `&`, `#`, `@`, `;`, `=` and non-Latin script. A splitter naming pattern and a
  joiner output name keep their punctuation, and a name the file system
  genuinely cannot hold is refused with the name in the message rather than
  failing at the write.

- **Guides show emphasis instead of asterisks.** Section references written in
  italics used to reach the Word copies as literal `*text*`; they now appear as
  bold text. The Duplicate Finder, Restoration, Tag Editor, Tag Field Updater
  and CLI reference pages are the ones that carried them. A guide the Help
  button opens therefore shows the controls, the worker slots, the per-file
  status lines and the finished summary it describes, with a caption beneath
  each picture, and the same picture renders in the Word copy as in the
  Markdown source. Each picture shows the whole window, so a control docked
  along the bottom edge - BPM Analyzer's Begin button, for one - is in the
  picture rather than cropped away.

## [2.4.3] - 2026-11-06

### Changed

- **Library Statistics Dashboard works in one window of seven tabs.** Setup
  holds the folder, the scan mode and the actions; Processing shows a scan's
  progress and status; Results appears when a scan finishes with the counters,
  the total time, View Log and Open Folder; and Summary, Charts, Missing Data
  and Completeness keep their existing content. The old Cache checkbox and
  Refresh button are now one **Mode**: Incremental Scan (the default), Full
  Scan, or Direct Scan for no cache, with Refresh still starting a full scan in
  one click. The window's title bar and the tab strip match the rest of the
  suite.

- **File Reorganizer works in one window of three tabs.** Setup holds the source
  directory with its Mode / Auto Start / Auto End strip, the presets, the
  destination, the Copy/Move choice and both pattern templates; the planned
  paths, a progress bar and the four counters are on Processing; a Results tab
  replaces the old completion dialog and adds View Log and Open Folder. Dry Run
  is now the Mode selector and still starts selected, so Execute stays read-only
  until you switch to Live Update. Launching it from the Master Driver now fills
  in the `--live`, `--start` and `--end` options instead of ignoring them, and
  saved presets - including ones saved before this change - still restore the
  dry-run state.

### Fixed

- **Every scan writes a report, and View Log opens it.** A scan now writes
  `library_stats_scan_log.txt` into the folder it scanned: the mode and cache
  settings, the format breakdown, the missing-tag counts, and a SUMMARY block
  with the counters and timings. Before this, the dashboard kept its results on
  screen and wrote no run record.

- **File Reorganizer writes a run report, and View Log opens it.** Every run now
  writes `reorganizer_dry_run_log.txt` (Preview, or Execute while Mode is Dry
  Run) or `reorganizer_sync_log.txt` (Execute in Live Update) into the scanned
  Source Music Directory: the run's settings, one line for every resolved path,
  skip or pattern error, and a SUMMARY block with the four counters and the
  elapsed time. The Results tab's View Log opens that report. Before this, the
  tool wrote no run record at all - the per-file detail only reached
  `logs/file_reorganizer.log`, the program's diagnostic log - so View Log
  answered "No log file available yet" even after a live copy.

- **The Master Driver's failure dialog says why a tool did not start.** A tool
  that refused its arguments - a source folder that no longer exists, for
  example - used to reach you as `Module failed: Library Statistics Dashboard
  (exit code 1)`, with the reason visible nowhere: the tool's own sentence went
  to a console a launched window does not have. The dialog now quotes that
  reason under the exit code (for example `Folder path does not exist:
  D:/Music/10cc`), and the tool's log records the same sentence.

## [2.4.2] - 2026-11-04

### Changed

- **Tag Field Updater reports WMA files as unsupported.** Rewriting a `.wma`
  file's genre fields needed a tag writer the suite's shared tag layer does not
  have, so the tool now leaves the file untouched and reports `Unsupported
  format: .wma (WMA carries no tag writer)` instead of changing tags. WMA files
  stay readable and convertible, and no other tool's behaviour changes.

## [2.4.1] - 2026-11-04

### Added

- **WMA is now a first-class format, not a converter-only one.** Every tool that
  lists the suite's formats now finds and converts `.wma` files, which until now
  were visible only inside the Music Format Converter. Writing one produces a
  real Windows Media Audio file (wmav2 audio in an ASF container); tag writing
  is not offered yet, so a tagging tool reports the file as skipped rather than
  damaging it.

- **Raw AAC (`.aac`) is recognised as an input.** Such files are listed and
  converted; tags are not written, because raw AAC carries no usable tag block.
  Use `.m4a` when tags matter.

### Fixed

- **Undo no longer lists a file whose tag write failed.** A tagging tool that
  could not write a file still added it to the run's undo list, so Undo offered
  a file it could do nothing for - and reverting it only rewrote the tags the
  file already had. The failed file is now reported as an error and left out of
  the undo list; files the same run did change are unaffected.

- **An unsupported target extension is refused.** Previously the shared export
  path silently wrote MP3 audio into a file named for the other extension, so a
  file could open fine while its name and its audio disagreed. It now reports an
  error instead.

## [2.4.0] - 2026-11-02

### Added

- **The Duplicate Finder can now delete duplicates or replace them with a
  restorable stub.** The new **On duplicate** control offers **Move to
  quarantine** (the default, unchanged), **Delete (Recycle Bin)**, and **Replace
  with an ASX stub**. Delete and stub both send the duplicate to the operating
  system's Recycle Bin - there is no permanent-delete path - and an interactive
  live run asks for confirmation first. The stub is written beside the duplicate
  and points at the kept file, carrying the duplicate's title, artist, album,
  album artist, track, disc, year, genre and comment plus its MusicBrainz IDs,
  ISRCs, lyrics and JPEG cover art. A dry run reports what it would do and
  changes nothing. The command line gains `--on-duplicate`, and the summary adds
  `deleted` and `stubbed`.

- **Delete and stub runs install Recycle Bin support automatically.** If the
  interpreter running the tool does not have `send2trash` yet, the first such
  run installs it into that interpreter, so you are not asked to run a package
  command. If the install cannot be completed, the run stops before touching a
  file and says so.

- **ASX Playlist Extractor restores a stub's original name and tags.** Run it on
  a folder containing a suite stub and it recreates the removed file from the
  kept audio: the stub's name with the kept file's extension, and the
  duplicate's tag snapshot applied after clearing the tags the copy inherited.
  The restore is built at a temporary path and renamed into place only after its
  tags are written and its audio is checked against the kept file, so a failure
  leaves no half-restored file and keeps the stub. ReplayGain, custom frames,
  chapters and PNG cover art are not carried; the guide records why.

### Changed

- **The ASX Playlist Extractor can include subfolders.** **Include subfolders**
  (or `--recursive` on the command line) finds `.asx` files below the selected
  folder as well as in it; it is off by default, so the existing top-level
  behaviour is unchanged.

### Fixed

- **An ASX playlist written with an uppercase `<REF HREF="...">` is now read.**
  The parser matched only the lowercase element name, so a valid playlist from a
  Windows Media-era writer was reported `NO REF LINK IN ASX`. Element and
  attribute names are now matched regardless of case, and a reference must
  resolve to a regular file with a supported audio extension.

## [2.3.1] - 2026-11-02

### Changed

- **The Utilities tab no longer offers five audio-processing cards, and REFINE
  runs that work instead.** Pop & Click Remover, Silence Trimmer, Noise
  Reduction, Audio Enhancer, and Audio Normalizer have moved out of the tab to
  REFINE's matching stages - declick, trim, reduce noise, enhance, and
  normalise - so one pipeline run covers them, with REFINE's Dry Run reporting
  what each enabled stage would detect. The five are no longer shipped
  separately: their standalone windows, their launchers and their own commands
  (declick, silence-trim, reduce, enhance, normalise) are gone, and REFINE's
  stages carry their full option sets - including the normalise stage's
  true-peak ceiling, loudness-range limit and lossless mode - so nothing needs a
  second window to be reached.

### Fixed

- **Card text and every tool's Run Controls now follow the chosen theme.** With
  Theme Mode set to Dark, or to System on a dark operating system, the Parallel
  Processing checkbox in the Master Driver's BPM Analyzer card and the three
  option checkboxes in its Lyrics Manager card were black on the dark card body
  (measured 1.26:1) and are now legible. In each tool's Run Controls strip the
  driver-locked Source Music Directory value painted Tk's own light-grey box -
  light grey text on near-white, inside a dark window (2.04:1) - and a locked
  Browse button was worse still (1.13:1); a locked control now shows the suite's
  read-only surface with readable text, and a locked Mode dropdown is no longer
  drawn like an editable one. All four theme states are covered: Light, Dark,
  and System on both.

- **A card's Settings opened from the Utilities tab's right-hand column now
  fill the window.** Before, opening a card from the right column showed its
  settings across the right half only, while a card in the left column filled
  the tab; both columns now open across the window, and the remaining cards
  reflow below the open one as before.

- **A REFINE run that changes nothing now leaves the file byte-identical.**
  When no enabled stage finds anything to repair - no clicks, no silence, no
  noise, and loudness already inside tolerance - the file is reported SKIPPED
  instead of being re-encoded, re-tagged and replaced, and it is not counted as
  a completed file. A file that does need work is still written as before. Dry Run
  now reports what the enabled stages would detect (clicks, trimmed silence,
  noise, the enhancement's projected gain, and the loudness Normalise would
  apply) instead of only loading the file, and a normalise-only run makes one
  FFmpeg pass instead of two.

- **Text follows the chosen theme in the states the theme used to miss.** Dark -
  or System on a dark operating system - no longer leaves text black on a dark
  box: the CD Ripper's "Rip Complete!" heading and its CD-insert instructions,
  the Master Driver's caveat notes and its settings footer, the SETTINGS strip
  button, and a checkbox's label while the pointer is over it all now use the
  suite's colours. Buttons that are unavailable until a run starts show readable
  text instead of Tk's own grey, and a checkbox's indicator box is drawn in the
  colour of the card it sits on rather than a fixed white square.

## [2.3.0] - 2026-10-31

### Added

- **The Duplicate Finder finds files that are the same recording, and deletes
  nothing.** A new utility tool fingerprints every file in a folder, groups the
  ones that are the same recording, and reports each group with the copy it
  proposes to keep - chosen by measured quality (lossless first, then bitrate,
  then sample rate, then length), never by tags. The default similarity
  threshold of 0.10 is the measured one: four encodings of one recording scored
  0.0000-0.0002 on the reference set, while the closest pair that must stay
  apart scored 0.1580. A live run **moves** the extra copies into a quarantine
  folder and records every move for undo; the kept copy is left byte-identical,
  a dry run moves nothing, and a second scan skips the quarantine folder so it
  cannot re-find what it moved. Fingerprints are cached, so a rescan of an
  unchanged library does not repeat the work.

- **Restoration (Declip) rebuilds the peaks a clipped recording lost.** A new
  utility tool finds the flat-topped runs a ceiling left behind - measured
  against the file's own peak, so a limiter set below full scale is found as
  readily as a 0 dBFS master - and reconstructs each one by drawing a curve
  through the clean samples either side. On the reference tone the measured
  distortion falls from -21.38 dB to -46.82 dB and the peak returns from
  -1.938 dBFS to -0.188 dBFS against the original's -0.100. A file with nothing
  to repair is **skipped and not rewritten**, a square wave (whose waveform is
  itself flat) is refused rather than rounded, and a repair keeps the source's
  tags, sample rate, channel count and bit depth - a 24-bit source stays
  24-bit.

- **Two new commands and two new windows.** `audiosuite duplicates` reports
  duplicate groups (its JSON payload adds `groups`, `duplicates` and
  `quarantined`) and `audiosuite declip` repairs clipping. Both are in the
  Master Driver with their own cards, and both have a standalone window
  (`Duplicate_Finder.pyw`, `Restoration.pyw`) with the suite's three tabs, Run
  Controls strip and undo-backed live writes.

## [2.2.1] - 2026-10-30

### Changed

- **The Tag Field Updater window now matches the suite's layout, and a driven
  run is read-only.** Its single flat column became the standard **Setup /
  Processing / Results** tabs: Processing shows the current file, a progress
  bar, the shared `Processed / Skipped / Errors` count and one line per file,
  and Results carries the completion summary (still naming skipped and failed
  files), **View Log** and **Open Folder**, so the old dialog is gone. Setup
  opens with the suite's **Run Controls** strip - **Browse & Scan**, a **Mode**
  dropdown (**Dry Run** / **Live Update**), and the driver's **Auto Start**,
  **Auto End**, **Clear Logs** and **Parallel** settings - and the window now
  starts in **Dry Run**, so writing tags is an explicit switch to Live Update.
  A Master Driver launch locks the source and mode, and its Auto Start / Auto
  End options take effect: a scan begins only when asked, and the window closes
  itself once the batch's step is done instead of waiting to be closed by hand.

- **The Tag Field Updater writes a run report next to the music, like every
  other tool.** Each run leaves `tag_field_updater_dry_run_log.txt` (or
  `tag_field_updater_sync_log.txt` in Live Update) in the folder it scanned: the
  mode, directory, source and patterns in the header, one line per file
  (`[UPDATED]`, `[WOULD UPDATE]`, `[UNCHANGED]`, `[SKIP]`, `[NO MATCH]`,
  `[ERROR]`), then the summary the Results tab shows. **View Log** opens it, so
  the per-file detail no longer lives only in the suite log. The folder chooser
  opens where you last looked and the folder is remembered for the next launch,
  as it is in every other tool.

- **The Tag Editor window matches the suite's layout, and every edit run leaves
  a report.** The grid window's flat layout became the standard **Setup /
  Processing / Results** tabs. Setup opens with the suite's **Run Controls**
  strip - **Browse & Scan**, the **Mode** dropdown (**Dry Run** / **Live
  Update**), and the driver's **Auto Start**, **Auto End**, **Clear Logs** and
  **Parallel** settings - and keeps the edit controls and the grid below it;
  **LOAD & SCAN LIBRARY** fills the grid, with a **Stop** button that ends the
  walk after the file it is reading. Processing shows the progress bar, the
  per-file lines and the shared `Processed / Skipped / Errors` counts while a
  load or an apply runs; Results shows the finished run's summary, its total
  time, **View Log** and **Open Folder**. Dry Run is still the default, and the
  strip's Mode is what every apply run reads. A Master Driver launch locks the
  source and mode, and its Auto Start / Auto End options now take effect.

- **The Tag Editor writes a run report next to the music.** A load walk leaves
  `tag_editor_scan_log.txt` in the folder it read; an apply run leaves
  `tag_editor_dry_run_log.txt` (or `tag_editor_sync_log.txt` in Live Update).
  Each has the run and mode in the header, one line per file or per edit
  (`[READ]`, `[WOULD WRITE]`, `[WRITTEN]`, `[UNCHANGED]`, `[FAILED]`,
  `[SKIPPED]`), then the summary the Results tab shows, and **View Log** opens
  it - so what a run did to which file no longer exists only in `logs/`.

## [2.2.0] - 2026-10-30

### Added

- **The Tag Field Updater can tag from file names.** A library whose only
  information is in its file names could not be cleaned in this suite at all;
  the new source reads a name into tag fields with an ordered list of patterns
  and writes them (`audiosuite tag-update D:/Music --pattern "%track%. %artist%
  - %title%"`). Placeholders are the fields the Tag Editor already writes
  (artist, title, album, album artist, track, disc, year, genre, comment), and
  a pattern that would split a name ambiguously is refused rather than guessed
  at: number fields match digits only, so `05 - Artist - Title` cannot read the
  dash as a track. The mode runs as a **dry run** unless `--live` is passed, and
  prints the parsed fields per file, because a wrong split writes tags the file
  then looks authoritative with. `--only-fill-blanks` (the default) leaves a tag
  that already carries a value alone; `--overwrite` replaces it. Pattern sets
  are saved by name in the shared `audio_suite_config.json`, and a parsed genre
  still goes through the existing slash rule while an artist such as `AC/DC`
  does not.

- **Playlist, HTML and Camelot exports in the Library Statistics Dashboard.**
  The dashboard already read every tag a playlist needs and could only hand
  them out as CSV or JSON. `audiosuite stats --export m3u` now writes an
  extended M3U (an `#EXTM3U` header, one `#EXTINF` line and one absolute
  forward-slash path per file, in album-then-track order, with `-1` for an
  unknown duration), `--export html` writes a self-contained page with no
  external assets, and `--export-columns` picks the columns while `--camelot`
  adds the harmonic-mixing key code. The CSV export keeps its original columns
  and order unless a column set is asked for, so existing users are unaffected.
  The window's Export dialog gained M3U and HTML beside CSV/JSON and a Camelot
  column checkbox. Camelot is a pure mapping from the key the Key Detector
  already wrote, maps both spellings of each enharmonic pair to the same code,
  and leaves a file with no key empty rather than guessing.

## [2.1.7] - 2026-10-29

### Added

- **The Audio Normalizer's true-peak ceiling and loudness range are
  configurable.** `--tp` (default -1.5 dBTP) and `--lra` (default 11 LU) reach
  both loudnorm passes from the command line and from the Setup tab's sliders,
  and each processed file now reports the true peak the re-encode **achieved**,
  so a ceiling the encoder could not hold is visible instead of assumed. A
  ceiling above -1.0 dBTP asks for confirmation first, because a lossy re-encode
  can clip there. The defaults are unchanged, and a re-run at the same target
  stays inside the existing tolerance and is skipped, so no file is encoded
  twice.

- **The metadata scrubber can see WavPack, Monkey's Audio, Musepack, Ogg Speex
  and DSF files.** `.wv`/`.ape`/`.mpc` scrub through their APEv2 items, `.spx`
  through its Vorbis comments and `.dsf` through its ID3 tag; artist, album,
  title and the flagged lyrics, album-artist and artwork items are preserved and
  restored on undo. A scrub stays metadata-only: the decoded duration and
  per-channel RMS are identical before and after, and the undo round trip is
  proved on a real `.wv`. `.wma` is now the only format the scrubber reports as
  unsupported.

### Changed

- **ReplayGain album gain comes from the album's combined signal.** Album
  loudness was a duration-weighted average of each track's loudness, which is
  exact only when every track is measured the same way. Measured on a 20 s
  -10 dBFS plus 20 s -35 dBFS pair, the weighting is 3.00 dB below the combined
  signal's loudness (+2.70 dB against -0.30 dB album gain), and 2.33 dB below on
  an album with a mostly silent tail - both outside ReplayGain's 0.5 dB
  expectation, because the quiet track falls under the combined signal's own
  gate. The folder is now measured once as one continuous stream; the weighted
  formula remains only as the fallback for a folder whose combined signal cannot
  be read, and the folder log says which route was used. The cost is one extra
  read of the album.

### Fixed

- **Normalising no longer resamples every file to 192 kHz - and works again on
  current FFmpeg.** The loudness filter computes at 192 kHz and hands its audio
  on at that rate, and the normalise command never fixed the output rate, so a
  2 s 16-bit 44.1 kHz FLAC came back as a 192 kHz 24-bit file at about ten times
  the size: a silent change of sample rate and bit depth on every normalise
  pass. The same freedom broke the stage outright on FFmpeg builds after 8.0,
  whose FLAC encoder rejects the 384 000-sample block that rate implies
  (`invalid block size: 384000`), so the stage failed on every file. The command
  now fixes the source's own rate (and FLAC's bit depth), skips the fix for
  encoders whose rate set cannot hold it - `opus` takes 8/12/16/24/48 kHz only,
  and an explicit `-ar` also suppresses FFmpeg's own resampler - and caps FLAC
  frames at 4096 samples without padding the last one. Verified on a 2 s,
  44.1 kHz, 16-bit source: -30.95 to -15.95 LUFS, 44 100 Hz and 16-bit on the
  way out, on both FFmpeg 8.0.1 and a current development build.

- **The library cache no longer trusts a modification time alone.** A file
  replaced by one that keeps its timestamp - `cp -p`, a backup restore, a
  same-second rewrite - kept its cached row, so the statistics report served the
  tags of the file that no longer existed. A cached row is now matched on
  modification time *and* size; a row written before the size was filled never
  matches, so it is read once more and heals.

- **Console and log output is ASCII-only.** A cp1252 console - Windows' default
  - cannot encode an em dash, a tick, a ballot X or an arrow, so the affected
  tool raised `UnicodeEncodeError` mid-run instead of printing its status line.
  92 symbols across 25 files were rewritten to their ASCII forms (typography
  stays in comments and documentation, which no console renders), and a check
  now scans every message the programs print so the problem cannot drift back.

- **A 24-bit WAV or AIFF rewritten in place came back 16-bit.** The shared
  export path passed no sample-format argument, so FFmpeg's WAV/AIFF writers
  used their 16-bit default while the rate and channel count survived - a silent
  loss of precision on every in-place rewrite. The exporter now pins the
  source's PCM format (`pcm_s24le` from a 24-bit source, `pcm_s16le`/`pcm_s32le`
  for 16/32-bit) and leaves lossy targets alone. Verified by decoding the output
  of all seven writers: 32 kHz, mono, 24-bit in is 32 kHz, mono, 24-bit out.

- **The guides quoted the wrong worker and format counts.** Every tool sizes its
  worker grid from the logical processor count (capped at eight), not the four
  slots those guides claimed - so on any machine with more than four processors
  the guide disagreed with the window beside it - and the shared format set has
  held fourteen containers since 1.1.0, not nine. The Lyrics Manager guide also
  named status labels (`[LIKE]`, `[ALREADY]`, `[NO MATCH]`, `[PLAIN]`) the tool
  never prints. All 32 guides were read against the code and corrected, and the
  claims of this kind - format counts, worker counts, flags, status labels and
  file names - are now checked against the code, so the next drift is caught
  before a release instead of shipping.

## [2.1.6] - 2026-10-28

### Fixed

- **The Refinery reports a file it cannot read instead of crashing on it.** Its
  file check asked the operating system whether a path existed and was a
  regular file, and on Python 3.11 and 3.12 a locked or permission-denied path
  made that question itself fail - so the whole check ended instead of failing
  that one file with a reason. It now asks once, in a way that always answers,
  and all three answers (does it exist, is it a file, how big is it) come from
  that one look.

- **The Master Driver's menu bar no longer shows a tear-off row above Help.**
  Tk menus carry an optional tear-off entry by default; on some Tk versions it
  is drawn as a dashed line that shifts every entry down by one. The menu bar is
  now built without it, so the entries you see are the entries that act.

## [2.1.5] - 2026-10-27

### Added

- **The What's New panel can open the complete changelog.** The panel only shows
  the releases since the last one you saw, so the rest of the history was
  unreachable from inside the app. A **Full Changelog** button now opens a
  scrollable window listing every released section of this file, newest first -
  version headings, entries and bold lead-ins, drawn by the same reader as the
  panel. Closing it records nothing as seen, so browsing the archive never hides
  the pending notes the panel was opened to show.

- **The full changelog is also on the Help menu.** A **Full Changelog** entry
  opens the same history window straight from the Master Driver, so the archive
  no longer requires opening the What's New panel first. A copy whose changelog
  has no released sections says so instead of opening an empty window.

### Fixed

- **The command reference and the new-user presentation cover all 30 tools.**
  The CLI reference documented the flags of only eight tools and listed 24 of
  the 37 commands in its *All Commands* table; the presentation named 26 of the
  30 tools, and its opening slides claimed "26 Windows desktop tools" and "26
  separate windows" while the suite shipped 30; the README's table listed all
  30, but its opening line still said 27. From the reference or the presentation
  a reader could not learn that Tag Editor, Stem Separator, Spectral Viewer or
  ML Denoiser existed. The reference is now grouped by stage with a section per
  tool, every flag taken from the command line itself; the presentation gains
  two slides plus format-matrix and task-chooser rows, and reads its tool count
  from the tool list instead of quoting a number. Every quoted tool count in the
  README, the contributor and security notes, the documentation pages and the
  guides is now checked against that list, so a stale number fails before a
  release.

## [2.1.4] - 2026-10-26

### Added

- **The CLI commands reference has a Word copy, built like every user guide.**
  `user_guides/reference/CLI_Commands_Reference.md` is now rendered to
  `CLI_Commands_Reference.docx` by the same script that turns each tool's
  Markdown guide into the Word file its Help button opens, so the reference has
  a regeneration path and can no longer be a hand-maintained binary. The source
  gained the same front matter the tool guides use, and its wrapped option
  bullets were joined into one line each, because the renderer ends a bullet at
  the first line that is not indented. `--check` and the guide checks now cover
  the `reference/` folder alongside the per-tool guides.

### Changed

- **CLI commands exit 1 when a batch finishes with errors.** A run that reported
  `1 errors` in its summary and its `--json` payload still returned status 0, so
  a scheduler or script could not tell a clean run from one that converted,
  tagged or normalised nothing. The status now follows the count the run
  printed: **0** clean (including skipped files), **1** completed with per-file
  errors or crashed, **2** a usage error. Only the status changed - `--json`
  documents are byte-identical - and an all-skipped folder still exits 0.
  `audiosuite plugins list` follows the same rule, exiting 1 when it reports a
  rejected plugin. Scripts that relied on 0 after errors will now see the
  failure, which is the point of the change.

### Fixed

- **Tag Field Updater counts a failed file once.** The per-file scan and the
  per-format handlers both added to the error tally, so one corrupt file was
  reported as two errors in the summary and the `--json` payload. The count is
  now taken once, where the failure is classified.

- **Every audio-tool subprocess call goes through the shared secure wrapper.**
  The Audio Enhancer's FFmpeg decode and encode started programs directly, and
  the CD Ripper's Eject button built a PowerShell command string by
  interpolation; both bypassed the allowlist of programs the suite is allowed to
  run. The enhancer now uses the shared wrapper - the raw-audio decode passes a
  new option so its binary output is no longer decoded as text - and drive
  eject/reveal moved into a Tk-free helper: the Windows tray opens through MCI
  from a validated single drive letter (no process, no shell), while other
  systems' eject and the Explorer reveal pass fixed argument lists. A tray that
  refuses to open now says so in a dialog instead of looking like a no-op.

- **A batch no longer starts a step whose dependency failed.** The Master Driver
  added a failed step to the same set that releases its dependants, so a failed
  BPM analysis still let Tempo run - writing tempo markings derived from files
  that were never tagged - and the report counted that step as completed.
  Sequential mode consulted no dependency graph at all and did the same. Both
  modes now mark the dependant **skipped** with the reason on its line
  (`skipped: dependency 'bpm' failed`, or `did not run` when the dependency was
  itself skipped), including every step above it in the chain.

## [2.1.3] - 2026-10-25

### Fixed

- **Album Art Sync reads one configuration file in every run mode.** The window
  and the command-line/batch pipeline worked out the configuration location from
  their own place in the program, so the window read
  `album_art_sync/album_art_config.json` while the pipeline read
  `album_art_sync/core/album_art_config.json`. On an installation where the
  Fanart.tv keys were entered in the window, batch runs found an empty file and
  silently lost that source. Both now read
  `album_art_sync/config/album_art_config.json`. A copy left at either old
  location is moved on first load together with its `.key` - a settings file
  copied without its key cannot be decrypted - and the originals are left in
  place.

- **The Metadata Scrubber no longer offers formats it cannot open.** Its file
  discovery used the suite-wide extension list while the loader handled nine
  formats, so a valid WavPack, Monkey's Audio, Musepack, Speex or DSD file in a
  chosen folder was listed and then reported `[UNREADABLE]` with an error count
  - a failure against a file that is perfectly fine. Discovery and the loader
  now come from one table, so the scrubber offers, samples and processes exactly
  the nine it can scrub: MP3, FLAC, OGG, Opus, M4A, MP4, WAV, AIFF and AIF. Tag
  sampling for the preserve list uses the same table, so it no longer spends its
  100-file budget on files that will not be processed.

- **Audio Enhancer dry runs measure the chain the live run writes.** Dry Run
  bypassed the five effects, so a preview with karaoke, phaser, flanger, chorus,
  reverse or the output gain enabled reported the level of a *different* signal:
  karaoke on a centred mix showed -9.9 dBFS where the written file measures near
  silence. The bypass is gone and both modes run the settings you chose; the
  only remaining difference is that a dry run writes no file and copies no tags.

## [2.1.2] - 2026-10-25

### Fixed

- **Album ReplayGain is weighted by track duration.** A folder's album gain used
  the plain average of its tracks' loudness, so a ten-second track counted as
  much as a thirty-minute one. The audited pair (10 s at -10 LUFS against 30 s
  at -30 LUFS) was tagged as +4.0 dB where the combined signal needs about
  -0.1 dB. Album loudness is now the duration-weighted mean-square energy of the
  measured files (ReplayGain 2.0-compatible): the same pair is tagged at about
  -0.1 dB, and a real measurement of the folder agrees within 0.2 dB. A file
  whose duration cannot be read is reported as a per-file error instead of
  being counted as zero.

- **ALAC conversions now write an M4A file instead of failing.** Every ALAC run
  failed with `Error initializing the muxer ... Invalid argument`, because the
  output was named `song.alac` and FFmpeg picks its output format from the file
  extension; `.alac` names a codec, not a file format. The converter now names
  each output for its container, so ALAC is written as `song.m4a` and the audio
  decodes identically to the source. ALAC and AAC-M4A share the `.m4a`
  extension, so a later run to either format replaces the earlier file with the
  same name.

### Security

- **File Reorganizer and CD Ripper refuse paths that escape the destination.**
  Tag values are untrusted input, and the Reorganizer's path resolver kept `..`,
  so a file tagged `album="../../evil"` was copied above the chosen
  destination (the resolver returned `..\..\evil`). The resolver now refuses a
  `.`/`..` component, a drive-qualified value (`C:\Music`) and a
  `\\server\share` value instead of rewriting them, and every destination is
  checked to be inside the chosen folder before anything is written. The CD
  Ripper's file name cleaning no longer returns a bare `.` or `..`, and its
  per-track output path is checked the same way before any folder is created.
  Refusals surface as a pattern error (File Reorganizer) or a failed track (CD
  Ripper) and write nothing.

## [2.1.1] - 2026-10-24

### Added

- **The example plugin's window opens on the folder and run mode the Master
  Driver was set to.** A launcher receives the same arguments as every tool
  (`<directory> --live|--dry --start|--no-start --end|--no-end`); the example
  ignored all four, so it opened empty and always said live. Its window now
  lives in `example_plugin/window.py` (a `.pyw` launcher cannot be imported, so
  nothing in it could be exercised), reads those arguments with the shared
  parser, and fills the folder and mode through the same path Browse uses. It
  also honours `--start` and `--end`: the report runs as soon as the window
  opens, and the window closes when it finishes, so the Master Driver can launch
  it as a batch step. The folder walk runs on a worker thread and reaches the
  window through a queue the window polls, because a worker thread may not touch
  the window directly. A run that failed stays open so its message can be read
  instead of vanishing with the process.

- **The documentation download is self-contained.** The `docs-html` bundle
  now carries every file its pages link to - `README.md`, `CHANGELOG.md`,
  `CONTRIBUTING.md`, `SECURITY.md`, `packaging/` and the guide sources - plus a
  root `index.html`, so a downloaded copy opens on the front door and its links
  resolve without a source checkout. Twelve links were dangling before: six
  targets the build never published, two links written one directory too
  shallow, and four links to Markdown files that the site publishes as pages.
  Publication to GitHub Pages is not part of this release: Pages cannot be
  enabled for a private repository on the free plan, so the bundle is the
  delivery and every link in it is checked.

### Fixed

- **The bundled example plugin's launcher now opens.** Launching `Example Tool`
  from the Master Driver reported only `Module Error — Module failed: Example
  Tool`: the launcher worked out both directories one level too high, so it put
  the suite root where `plugins/` belonged, importing the plugin failed, and the
  pre-flight check scanned the folder above the suite rather than the suite. A
  failed step's dialog now also names the launcher's exit code, since that is
  the only evidence left once its output is gone.

## [2.1.0] - 2026-10-23

### Added

- **A plugin system: third-party tools and analysis in `plugins/`, enabled one
  by one.** A folder under `plugins/` holding a `MANIFEST.toml` can add a tool
  (command, Master Driver toggle and card, optional launcher), a Master Driver
  card body, a tag processor that runs during `tag-update`, and an analysis
  contribution that runs during `stats`. Manifests are read and validated at
  startup without loading any plugin code, so `audiosuite doctor` and the new
  `audiosuite plugins list` can report a plugin that will not load; a plugin's
  code is loaded only once you enable it (`audiosuite plugins enable <id>`,
  stored with every other preference in `audio_suite_config.json`). A refused
  manifest is listed with the key to fix rather than silently skipped: unknown
  keys, duplicate ids, a command that would shadow a suite command, an
  `api_version` this suite does not understand, a launcher outside the plugin
  folder, and an entry point that escapes the plugin's own package are all
  refusals. Plugin tag edits and plugin analysis figures are counted apart from
  the tool's own (`plugin_updates` / `plugin_errors`, `plugin_analysis` /
  `plugin_analysis_errors`), and `--no-plugin-tags` / `--no-plugin-analysis` run
  a tool without them, so a difference between two runs stays attributable.
  `plugins/example_plugin/` demonstrates all four extension points and is the
  template to copy; the development guide documents the manifest. Plugin code
  runs inside the suite's own process - enabling one is a trust decision, and
  the guide says so.

- **`audiosuite doctor` reports the interpreter a tool will run in, and whether
  its optional engine can be found there.** A stale installation and a launch by
  the system Python look the same from the outside: the package is present, the
  tool still cannot load it. The report now names this process's interpreter and
  the one a `.pyw` launcher would use (the project's `.venv` when it exists),
  then checks the AI tools in *that* interpreter - not in the process running
  doctor - and lists each tool with the command that fixes it. A missing extra
  is reported without failing the check, because the first run that needs it
  installs it.

- **The launchers run from the project's `.venv`.** `uv sync --extra ml`
  installs the AI engines into `.venv`, but a double-clicked `.pyw` is started
  by the system Python - so the tool could not see the extra that *was*
  installed, and the first-run installer wrote a second copy into the system
  interpreter. Every launcher now restarts itself under `.venv` when one is
  present, with the same script and arguments and keeping `pythonw.exe` for a
  windowed launch, before the pre-flight check runs. A checkout without a
  `.venv` behaves exactly as before, and a failed restart continues in the
  current interpreter instead of closing the window.

- **The Master Driver's Stem Separator card can browse for its output folder.**
  The Output Folder setting on the UTIL tab was a plain text box, so the stem
  destination had to be typed even though the tool's own Setup tab has always
  offered a Browse button. The card row now carries that button, opening the
  folder dialog at the current value and leaving the box untouched when the
  dialog is cancelled.

- **The AI tools install their own optional engine on first use.** Demucs (Stem
  Separator) and RNNoise (ML Denoiser) live in an optional `ml` package, and a
  run that needed one stopped with "Demucs is not installed ... uv sync --extra
  ml". That instruction is a dead end for a non-technical user, and it installed
  nothing at all when the window had been started by a different interpreter
  than the one the package was installed into - which is exactly what a
  double-clicked `.pyw` does. The first run that needs one now offers a one-time
  download, installs it into the interpreter that is actually running the tool,
  verifies it by loading it in a fresh process and checking the required
  version, then continues the run by itself. A declined or failed install
  reports why and starts nothing; the Stem Separator's dry run never touches it,
  while the ML Denoiser installs for both modes because a dry run measures with
  the model.

### Fixed

- **A launched Stem Separator opens in the mode the Master Driver shows.** The
  run mode was applied *after* an early return on a missing source folder, and a
  standalone utility launch passes an empty folder slot (the tool opens its own
  window and picks its folder itself). The driver's `--live` therefore arrived
  and was read, then dropped: the separator opened in Dry Run while the toolbar
  showed Live Update. The run mode is a setting of its own and is now applied
  before the folder-gated handshake, the order every other tool already uses;
  the Auto Start / Auto End / Clear Logs / Parallel settings stay behind that
  gate because they describe a run an empty launch cannot target.

- **A module whose required settings are still empty is reported instead of
  launched.** The Stem Separator with no output folder (or no stem ticked) made
  the argument builder return an empty list, and the launcher turned that into a
  launch with no arguments: the tool opened as a bare standalone window with no
  source folder and every setting at its own default, so the Master Driver's
  Live Update never arrived and the separator came up in Dry Run. LAUNCH now
  names the modules that still need settings and starts nothing, and the Stem
  Separator card states the rule (an output folder, at least one stem) so the
  reason is visible before the click. The Audio Enhancer's empty output folder
  takes the same check.

- **One Mode selection now applies to every batch the Master Driver launches.**
  The toolbar's Mode dropdown is one control, but ENRICH/REFINE read one
  variable and UTIL another, so picking "Live Update" on ENRICH and then
  launching a utility handed the child `--dry` - the same visibly wrong mode the
  entries above describe. A change to either variable is now copied to the
  other, so the mode the toolbar shows is the mode every launch uses.

## [2.0.0] - 2026-10-23

### Added

- **Stem Separator: split a track into vocals, drums, bass and other.** A new
  tool (window `Stem_Separator.pyw`, command `audiosuite stems`, Master Driver
  UTIL card) runs Demucs on every supported audio file in a folder and writes
  the selected stems under `<output>/<track>/` as 16-bit WAV, plus an optional
  `mix.wav` of the selected stems. The source files are never modified, so the
  tool keeps no undo record. A dry run reports the plan without loading the
  model, downloading its weights or creating the per-track folder, and works on
  an installation without the AI package. Two sources with the same stem name
  (`song.flac` and `song.wav`) target one output folder, so the first is
  separated and the second is reported as skipped instead of overwriting it.
  The Setup tab states the device torch actually found and why, because the
  Windows torch package is a processor build: an explicit `--device cuda` that
  cannot be used stops the run with that reason instead of quietly using the
  processor. `--json` publishes `separated`, `files_written`, `output_dir` and
  `device`, and a user guide is shipped.

- **ML Denoiser: neural noise reduction with RNNoise.** A new tool (window
  `ML_Denoiser.pyw`, command `audiosuite denoise`, Master Driver UTIL card)
  removes broadband noise with RNNoise, a speech-trained network from the same
  optional AI package - no torch is needed, the download is 13 MB, and it
  denoised 30 s of stereo audio in 2.9 s. Files are rewritten in place with
  their tags, each live run records an undo snapshot, and a dry run reports the
  attenuation every file would receive. That report is the point: the model is
  not transparent (it attenuated a 220 Hz tone by 24 dB in the measurement), so
  each line states the before/after level (`Attenuated 6.0 dB (-18.4 -> -24.4
  dBFS)`) instead of claiming a clean denoise. An `--amount` percentage (1-100,
  the same unit the window slider and the driver use) blends the model's output
  with the source for musical material, and a file whose level does not move is
  reported clean and is not re-encoded. RNNoise works internally at 48 kHz and
  can return the wrong length - a 573-sample file came back one sample long - so
  the tool forces the source length, restoring a shortened tail from the source
  rather than fading it to silence. RNNoise has no graphics-card path, so the
  tool reports the processor honestly rather than offering a device option that
  could not change anything.

- **Graphics support is reported from what torch measured, not from the
  hardware.** A graphics card in the machine does not mean a run uses it: the
  torch package in the optional AI set is a processor build, so torch reports no
  usable card even on a machine with a discrete one. The new shared
  `audio_suite_shared.gpu_utils` therefore answers from what torch reported and
  says *why* when the answer is the processor - no torch installed, a
  processor-only build, or support with no usable card - because those have
  three different fixes. `--device auto|cpu|cuda` resolves through the same
  call, so `cpu` never loads torch and an explicit `cuda` that cannot be used
  stops the run with that reason instead of quietly falling back; the Stem
  Separator shows the line on its Setup tab, records it in the program log and
  publishes it as the `device` field in `--json`.

- **A finished batch report closes with one verdict line.** Caveats were printed
  one per step, so judging a twelve-step run meant reading twelve lines and
  working out which ones mattered. The report now ends with a single
  `Batch verdict:` line that names every tool which reported a caveat, in run
  order, and leads with the failure count when steps failed - for example
  `Batch verdict: 1 failed · 2 of 12 steps completed with caveats — BPM
  Analyzer: 2 of 12 tracks measured outside the 75-175 BPM range; CD Ripper: 1
  of 5 tracks did not rip`. It appears only once the batch has finished, so it
  never describes a run that is still going, and it is bounded: past 400
  characters whole caveats are dropped from the end and counted (`; +3 more`),
  because every note is still printed in full on its own step line.

- **The BPM run summary counts tracks whose tempo fell outside the chosen
  range.** Those files are tagged as measured rather than skipped, so the only
  trace of a range that does not suit the library was a note on each file's own
  line - a 200-track batch could hide twenty of them. The Results panel and the
  run log now carry an `Outside BPM range` row (`1 of 12 tracks (band 75-175)`),
  the command line prints the same count after its summary, `--json` publishes
  `outside_range_files` with each file's tempo and band, and the Master Driver's
  step note reads `1 of 12 tracks measured outside the 75-175 BPM range`. A file
  with no beat still counts as skipped and an unreadable one as an error; this
  count is neither.

### Changed

- **The Master Driver's UTIL tab fits the window again.** Seventeen utility
  cards in one column needed 930 pixels of content in a 778-pixel viewport at
  the saved window size, so the last four cards and the LAUNCH button sat below
  the fold, and every new tool pushed them further down. The cards now sit in
  two balanced columns - nine rows, 385 pixels of content at the same size - and
  the card whose Settings are open spans both columns while the cards after it
  reflow behind it. The LAUNCH button is pinned below the scrolling area, so the
  tab's main action no longer has to be scrolled to. Undo Tag Edits, the one
  card that was never a batch tool, was 131 pixels because its three-line
  description sat outside any collapsible body; it is now a normal collapsed
  card with that text inside its Settings.

- **The AI package is opt-in.** Demucs and its torch dependency are available
  for 3.11, 3.12 and 3.14, but the Linux torch download set is 2-3 GB and no
  other tool needs it, so Demucs and RNNoise live in an optional `ml` set.
  Without it the Stem Separator still opens, checks a run and completes a dry
  run, and a live run fails with a message naming the package to install.

- **Repeat Library Statistics scans of the same folder are faster.** Choosing
  between two ways of reading the cache costs two counts (about 16 ms on a
  200 000-row cache), and every read used to pay it, so one scan asking three
  questions about one folder paid three times. The choice is now remembered per
  folder for the life of the scan: three reads of the same folder fall from
  18.7 ms to 3.1 ms, and a stale choice is only ever slower, never wrong.

### Fixed

- **Every window's completion and progress steps survive the fields their
  processor sends.** Audio Enhancer declared only five fields while its
  processor also publishes `processed` and `skipped`, so a finished batch ended
  with an `unexpected keyword argument 'processed'` error and no report was
  written. All fourteen completion handlers and fourteen progress handlers now
  absorb fields they do not use, and a cross-tool check drives the wiring from
  the tree and fails if any handler narrows its signature again; the same check
  pins the one-message error contract every processor relies on. Each tool's
  required completion fields are frozen as well, so a handler that gives one a
  default - the way a discarded count renders as a clean zero - fails before the
  release instead of during a batch.

- **Album Art Normalizer reports what it actually processed.** Its completion
  wiring rebuilt the processor's report field by field with a zero default, so a
  field the processor renamed or stopped sending arrived as a clean `0`/`00:00`
  in the finished report. The report is now passed on as published, and a
  missing field raises with its name. A cross-tool check reads every tool's
  completion wiring and fails if one reintroduces per-field defaults.

- **ReplayGain Analyzer's summary no longer undercounts a mixed batch.** Its
  `Successfully processed` line subtracted the error count from a figure that
  already counted only successes, so two good files beside one failure read as
  1 and a single failure read as -1; the log and the summary panel now report
  the success count itself. Its skipped, error, duration and log-line figures
  are required now, so a report can no longer be written with `Errors: 0` and
  `Time: 00:00` when the numbers never arrived.

- **A slow track is no longer tagged at double its real tempo.** BPM detection
  doubled any estimate below the configured range and clamped whatever was left
  outside it, so a genuine 60 BPM drone under the default 75 BPM floor was
  reported - and written into the file's BPM tag - as 120. The range now chooses
  between octave-equivalent readings only when the doubled reading carries a
  pulse of its own: the drone's doubled grid scores 0.42 against 0.746 for its
  real pulse, under the 0.75 evidence ratio a doubling must reach, so 60 is
  kept - while a genuine half-time reading (which does have those off-beat hits)
  still lands on the faster level. A measured tempo outside the range is tagged
  as measured, and its line says `(outside 75-175)`. `--bpm-min`/`--bpm-max` now
  default to 75/175, so the command line and the window no longer answer the
  same file differently.

- **Analysis batches no longer get slower when you add worker threads.** BPM,
  Key and Mood analysis spend several seconds preparing librosa's numeric
  routines the first time a batch runs. That preparation happened once per
  worker thread instead of once per run, and the threads waited on each other
  while it did, so an eight-file batch took 12.2 s at 8 workers against 5.0 s at
  4 - more threads, less speed. The three analysis tools now prepare those
  routines once before the workers start: the same batch takes 2.8 s at either
  width, and the thread path is 2.9x faster than `--parallel` (8.1 s) on the
  same files. Peak memory is unchanged. A failed preparation never fails the
  batch; the analysis simply prepares on first use as before.

## [1.4.1] - 2026-10-21

### Added

- **The command line names the supported runtime when an installation is
  stale.** Running the `audiosuite` command from a source checkout is now
  checked against `pyproject.toml`: when the installed version differs, every
  command prints a warning naming both versions and the `uv run audiosuite
  --help` line that fixes it. A tool module that cannot be loaded no longer ends
  the process: the rest of the CLI, including `doctor`, stays usable, and the
  missing package is reported with the two commands that repair the environment.
  The README's Installation section documents the runtime and why a bare
  `audiosuite` can resolve to an older global installation.

- **`audiosuite doctor` reports whether this installation points at the
  checkout.** It resolves every first-party package, marks each as found,
  missing, or loaded from another installation, maps a broken package back to
  the commands it takes down (including a tool whose module loaded but whose
  command never registered), and prints the checkout and installed versions. It
  exits 0 only when the versions match and every package and command is present,
  so a pre-flight script can gate on it.

- **Every command's `--json` output now follows one documented schema.** A
  script can read `processed`, `succeeded`, `skipped`, `errors`, `total`,
  `dry_run`, `duration_secs` and `log_entries` from any command's report and get
  the same meaning every time; `succeeded` is `processed - skipped - errors`, so
  it no longer matters which tool counts attempts. Each report also carries
  `schema_version` (1), `tool` and `command`, and tool-specific keys are
  declared per command rather than leaking internal fields. JSON always goes to
  standard output and progress to standard error. A breaking change to a shared
  name bumps `schema_version`.

- **The JSON contract ships as a schema document.** `audio_suite_shared/
  cli_schema.json` (draft 2020-12) holds one variant per command, told apart by
  the constant `command`, and is generated from the same table that builds the
  reports. `audiosuite --json-schema` prints it and exits, so an external
  validator needs no Python import, and a check fails if the committed document
  is stale or a real report does not match its variant.

- **BPM Analyzer's `--json` output explains every refused file.** A skipped file
  used to appear only in the `skipped` count; the report now has a top-level
  `skipped_files` list with each file's `filename`, `reason` and
  `onset_periodicity` (null when the beat tracker found no tempo at all, so no
  score was measured). The records come from the error's own structured detail
  in both the threaded and the `--parallel` paths, and the list is always
  present (empty when nothing was skipped). A parallel top-level `error_files`
  list reports each failed file's `filename`, `reason` and `error_type`, so a
  corrupt or unreadable file no longer looks like a beatless skip. Both lists
  are always present and sorted by file name.

- **The Audio Refinery remembers its pipeline outside the checkout.** The
  last-used stage settings are now saved to
  `~/.audiosuite/refinery_settings.json`, so a session no longer rewrites a
  tracked file and `git status` stays clean. An existing
  `audio_refinery/refinery_settings.json` is read once (and noted in the log) so
  nobody loses their settings on upgrade; the shipped defaults now live in a
  committed `refinery_settings.default.json` generated from the program's own
  defaults, kept byte-identical by a check.

- **`--json` emits one document per run, and that is now a recorded decision.**
  A stream of per-file records was considered and rejected: it would have to
  come from every tool's progress callback, while scripts read the summary. The
  behaviour is documented and checked, so nothing can precede or follow the
  document on standard output.

- **The 8-worker default has a measured memory budget.** A measuring script runs
  a real analysis batch in a fresh process per worker count and reports peak
  memory, so the ceiling that was chosen on speed alone now has a number behind
  it: on a 20-processor machine an 8-file batch peaks at about 790 MB at 8
  workers against the documented 1 GB budget, and the `--parallel` parent stays
  near 50 MB because its children are separate processes. Neither configuration
  needed a lower ceiling, so analysis and conversion keep the same default.

### Fixed

- **`audiosuite cd-rip --json` reports a drive or disc failure in its
  report.** A session that could not open the drive exited 1 with the reason
  only on standard error, so a script saw a bare failure. The rip path and
  `--detect-read-offset` now print one valid report first (`errors: 1`, the
  reason in `error`, `read_offset_frames` null), then exit 1; standard error
  keeps the readable line, and a successful run's report is unchanged.

- **`audiosuite fingerprint` finds the fingerprinting program the repository
  ships.** A source checkout commits `fpcalc.exe`, but the search stopped at
  `--fpcalc`, `FPCALC` and the system path, so every file failed with `fpcalc
  was not found` unless the option was passed. The committed copy is now the
  final fallback (an explicit path, the environment variable and the system path
  still win), the window's status line names it instead of claiming the system
  path, and checks lock both the order and the out-of-the-box run.

- **`audiosuite cd-rip` exits with the drive error instead of hanging.**
  Reading the disc's table of contents raised an audio I/O error for an
  unavailable drive; because that is a suite error and not a system error, it
  escaped the session thread before the completion callback, and the command
  waited forever with no output. A session now always signals completion,
  records the fatal reason (the command turns it into a non-zero exit), logs a
  missing disc as a warning without a traceback, and treats a failed spin-down
  as non-fatal.

- **`audiosuite enhance` no longer reports every file as a worker error.** Its
  progress callback sends a tool-specific `done=` counter that the shared
  callback did not accept, so each file failed with `on_progress() got an
  unexpected keyword argument 'done'` - in text mode as well as JSON. The shared
  callback now absorbs tool-specific counters it does not display.

- **An unreadable file is reported in words that describe it.** BPM Analyzer,
  Key Detector, Mood Analyzer and Spectral Viewer all read audio through the
  shared loader, which now raises one plain-language error: `Could not decode
  '<name>' — the file may be corrupt, truncated, or in a format no available
  decoder can read.` A file deleted between the scan and the decode says so
  instead (`... the file was not found; it may have been moved or deleted.`)
  while keeping the error type callers already handle. Previously the decoder's
  own wording reached users - libsndfile reports an unreadable container as
  "File does not exist or is not a regular file", which told someone looking at
  the file that it had vanished - and a failed FFmpeg fallback logged its exit
  code and error output on top of it. The decoder's own error is kept in
  `logs/<tool>.log`.

- **`--log-level WARNING` now actually quiets the console.** The requested level
  was applied to the global logger only, while each tool carries its own level,
  so its detail messages bypassed that filter and the console printed every
  processing step - including stack traces - during a WARNING run. The console
  now applies the same level, so only warnings and errors reach the screen while
  the per-tool log file keeps its full detail.

- **A fatal command-line failure is now visible in the JSON report.** A failed
  run is recorded as one error (it used to say `-1`) and includes the reason in
  `error`, so a script reading `--json` can see why the run stopped instead of
  only a count it had to interpret.

- **`--json` reports no longer nest tool fields under `extra`.** Completion data
  is published at the top level only when the schema declares it, so internal
  fields cannot change the public report. `cd-rip`'s `log` is now
  `log_entries`, and `stats` reports the library's audio length as
  `library_duration_secs` / `library_duration_str`, so `duration_secs` always
  means the run's own time. `tag-edit` and `cd-rip` publish one set of keys in
  both of their modes, with nulls for the fields a mode does not use.

- **One handled failure produces one line, not a traceback.** A corrupt or
  unsupported file is an expected per-file outcome, so the shared loader logs
  its reason as an error and the full chain of causes as detail. Retries no
  longer print a traceback for each failed attempt or for an error that will not
  improve; only exhausted retries log a final error with the reason. The
  per-file outcome stays the message you read.

- **Silent files are refused instead of tagged with a made-up tempo, key or
  mood.** The shared analysis guard now rejects audio that is effectively silent
  (below about -60 dBFS average level) as well as audio shorter than half a
  second, and BPM Analyzer, Key Detector and Mood Analyzer all apply it before
  analysing. Previously a silent file produced the lowest permitted BPM, a
  confident-looking key from a flat spectrum, or a mood with a confidence score,
  and those values were written to the file as if measured. A silent file now
  reports `Audio is effectively silent (-240 dBFS); nothing to analyse.` and
  leaves its tags untouched.

- **Beatless files report "No tempo detected" instead of a made-up BPM.** When
  the beat tracker finds no beat - a sustained tone, a drone, or a pad with no
  rhythmic hits - it returns a tempo of zero. BPM Analyzer treated that as the
  lowest permitted tempo and tagged it, so a file with no rhythm carried a value
  that looked measured. The file is now left untagged and reported as `[SKIP]
  <file>: No tempo detected — the audio has no discernible beat.`, in both the
  threaded and the multi-process paths.

- **Noise-only files no longer get a made-up tempo.** A positive estimate from
  the beat tracker is not proof of a beat: random hits can be fitted to a tempo
  grid, which is how a noise recording came out as a plausible BPM. BPM Analyzer
  now measures how strongly the pattern of hits repeats at the detected tempo
  and its multiples, and reports `[SKIP] <file>: No tempo detected — the audio
  has no discernible beat.` when it does not, leaving the file untagged. Music
  over a noisy floor still passes: the threshold sits well below a beat that is
  uneven or covered in noise. The skip line and the per-file log include the
  measured score and the 0.10 minimum, so a skipped file shows the evidence
  rather than only the verdict.

- **BPM Analyzer no longer refuses genuine music as noise.** The guard that
  refuses noise-only files now scores how strongly the pattern of hits repeats
  at one, two, three and four beats, instead of at a single spacing, and the
  minimum is 0.10. A set of seven CC0 recordings pins the music side: real
  tracks score 0.154-0.595 while seeded white, pink and brown noise never
  exceeds 0.080, so BPM Analyzer no longer refuses genuine jazz, samba or
  hip-hop for want of a stricter noise margin. Provenance, licences and the
  measured calibration are recorded with the recordings.

## [1.4.0] - 2026-10-19

### Added

- **What's New after an update.** The suite now says what changed instead of
  leaving you to find the changelog: the first time it starts after an update it
  shows that version's release notes in a scrollable panel (headings, entries
  and the bold lead-in on each), and the Master Driver's Help menu can reopen
  them at any time. The panel appears once per version, tracked in the shared
  settings so it never nags, and it stays out of unattended work: a Master
  Driver batch launch never opens it, and `AUDIOSUITE_WHATS_NEW=0` disables the
  automatic panel entirely. Skipping a release does not lose its notes: the
  panel lists every release newer than the last version it showed, newest first,
  each under its own `Version x.y.z` heading.

### Changed

- **Parallel work now uses the machine it runs on.** The default worker count is
  one per logical processor, capped at 8, instead of a fixed 4 (measured: 24
  one-minute tracks from WAV to MP3 in 2.02 s at 4 workers and 1.17 s at 8).
  Every tool's worker slot grid, saved default and the Master Driver's worker
  values follow the same default; each analysis tool's *Workers* control still
  overrides it, and the cap bounds peak memory.

- **Every worker count now comes from one place, and startup logs the value it
  got.** The leftover fixed counts are gone: the Mood Analysis Batch Tagger fell
  back to 4 (instead of the machine default) when a saved worker count was
  corrupt, and the `--workers` help text and six of the generated guides still
  advertised a fixed 4.

- **The startup log says which worker count this machine resolved.** Each launch
  writes one `Workers: 8 resolved (cpu_count=16, ceiling=8)` line, so a slow
  batch can be judged against the machine instead of guessed at.

- **Each file's tags are read once per pass.** Library Statistics read each
  file's tags eight times (174 ms per 100 files) and now reads them once (23 ms
  per 100 files); the CSV export reuses the same reader. Genre Sync,
  Tempo Analyzer, Lyrics Manager, Audio Fingerprinter and Album Art Sync no
  longer load the same file twice for fields read together.

### Removed

- **The Windows Explorer right-click integration is NOT being implemented.**
  The `shell-install` / `shell-uninstall` commands and the per-user
  `AudioSuite-Pro` context menu they registered have been withdrawn, and the
  feature is off the roadmap: it will not be implemented. It was a step too far:
  it gave Explorer a second way into the suite that users could not discover or
  configure from the app itself, and its cascading submenu did not render
  consistently across Explorer builds. The modules, the commands, the README
  section and the platform table were all removed in the same change, so nothing
  advertises a menu that cannot be installed. Use the Master Driver or each
  tool's own launcher instead.

### Fixed

- **A Workers value above the slot grid no longer fails the files.** Key
  Detector, Mood Analyzer, BPM Analyzer and Lyrics Manager let you type any
  worker count into a *Workers* field, but their progress display has a fixed
  number of slots. Asking for more workers than slots handed the extra workers a
  slot that did not exist, so every file past the grid was reported as an
  unexplained per-file error (and the batch lost those files). The count is now
  capped at the number of slots - with one warning, and the capped value is what
  gets saved - and the processing layer applies the same cap for any caller that
  supplies a smaller grid, so a preset, a restored setting or a command-line
  count cannot bring the problem back.

- **A corrupt saved worker count no longer quietly becomes four.** Mood Analysis
  Batch Tagger's saved value went through a fixed fallback of 4, so a
  hand-edited or truncated setting ran at 4 workers on a machine that should
  have used its own default. The fallback now asks the shared resolver, and
  non-numeric, boolean and non-positive values all fall back safely.

- **Silence Trimmer and Mood Analysis Batch Tagger saved a worker count they did
  not run.** Both accepted any typed *Workers* value and stored it as written
  while their processing clamped the run to the progress grid, so the saved
  value disagreed with what actually happened. Both now cap before saving, with
  one warning.

- **A driver launch no longer waits on the worker-count warning.** The cap
  opened a modal dialog even when the Master Driver or `--start` launched the
  tool with nobody to dismiss it, so an unattended batch sat blocked before it
  processed a file. That launch now logs one warning and continues; clicking
  Start yourself still shows the dialog.

## [1.3.0] - 2026-10-18

### Added

- **Spectral Viewer - see what a file actually sounds like.** A new tool draws a
  spectrogram for any supported file, in a window (`Spectral_Viewer.pyw`, with
  matplotlib's own zoom and pan toolbar) or as a batch of PNGs from `audiosuite
  spectrogram <path>`. It reports the codec cut-off, the noise floor, any DC
  offset and any clipping at a glance, and it never writes audio: the only files
  it creates are images. Every image is scaled to its own peak against a stated
  floor, so a quiet master and a hot one are comparable, and the status line
  reports the absolute peak so the two are still distinguishable. `--dry` prints
  the exact image paths it would write and writes none of them.

- **Library Statistics: the Charts tab now actually draws.** matplotlib was
  never a declared dependency, so a fresh installation opened the dashboard with
  a "matplotlib not installed" message where the four charts belong. It is now
  installed with the suite, and the charts are checked against real data (one
  pie wedge per genre, the BPM bucket holding the measured files, one bar per
  key) and against a re-scan replacing the previous chart instead of stacking a
  new one.

- **Library Statistics: the completeness view shows *where* the gaps are, and
  whether they are closing.** Completeness now covers the five primary library
  fields - title, artist, album, track number and year - alongside the analysis
  tags it already tracked, and it reads each file **once** instead of twelve
  times (measured 1.5 ms to 0.16 ms per file on MP3), so the wider view is
  cheaper than the narrow one was. A missing-tags-by-album heatmap sits under
  the tag bars, worst album first, with files that carry no album grouped
  honestly as `(no album)` rather than dropped. Each scan records a completeness
  snapshot in the cache (identical consecutive snapshots are suppressed, the
  newest 100 per folder are kept) and the Charts tab plots the overall
  percentage over time; `stats --trend` prints the series, `--history-limit`
  chooses its length, and `--no-history` keeps a scan from recording anything.

### Changed

- **Library Statistics: cached scans are far faster, with the same numbers.** The
  cache now saves a scan as one transaction instead of one per file (measured on
  20 000 rows: 39.1 s to 0.24 s) and reads every cached modification time in one
  query instead of one lookup per file (113 ms to 17 ms). A report for one album
  inside a large cache no longer reads the whole cache: a small scope resolves
  through an index (0.05 ms against about 17 ms for one full pass over 20 000
  rows) and falls back to a full read when it is not small, because an index is
  slower across a whole library. The choice is made from real row counts,
  existing caches are upgraded in place on first use, and both routes are
  checked to return identical figures.

## [1.2.0] - 2026-10-17

### Added

- **Audio Fingerprinter: send a file's ISRCs to MusicBrainz.** The ISRCs a
  file's own tags carry - typically the codes a CD rip recorded - can now be
  offered back to MusicBrainz for the recording AcoustID matched, with the new
  opt-in `--submit-isrc` and its Setup-tab switch. Only codes the service does
  not already have are sent: the lookup the tool already performs supplies the
  known set, codes another file already contributed are merged, and an invalid
  ISRC is reported and skipped rather than sent. A dry run prints and logs the
  exact document it would send - built by the same code that builds the live
  request, with recordings and codes sorted, so what you review is what a live
  run posts - and a live run needs a token from `MUSICBRAINZ_TOKEN` or the
  encrypted store (with the `submit_isrc` permission; the older
  application-token route stays available on the command line via `--mb-auth
  app-token --mb-user`). The token is never accepted as a command-line argument.
  A submission is a pending public edit that MusicBrainz keeps open for review
  for seven days, so refusals are reported and never retried, and no submission
  outcome changes a file's result. The outcome is reported where you are already
  looking, not only in the run log: the Results tab shows the status and, for a
  refusal, its reason (in the error colour, so a rejected or unauthorised
  submission is not mistaken for success); the command line prints the same line
  to standard error; and a batch started from the Master Driver records it
  against the Audio Fingerprinter step, whose report stays on screen while it
  carries such a note instead of auto-hiding half a second after the batch
  finishes.

- **Batch reports carry each tool's notes.** A tool that finishes with something
  you still have to know - CD Ripper tracks that did not rip (including the ones
  verification rejected), files a tag writer skipped or could not update,
  conversions skipped or failed - now records one line that the Master Driver
  shows on that tool's step in the batch report, so a partial outcome is not
  left behind in a run log nobody opens mid-batch. The analysis tools report the
  tracks they finished without a result for: BPM Analyzer the files whose
  detection failed, Tempo Analyzer the files carrying no BPM tag to derive a
  marking from, and Mood Analyzer the files with no usable audio (undecodable or
  silent) plus any it could not analyse at all. A note never changes a step's
  status: a refused submission or a skipped file is not a failed run. The report
  stays on screen while it carries a note instead of auto-hiding when the batch
  ends, and the note is cleared before each step so a previous batch's note can
  never be attributed to a new run.

- **CD Ripper: AccurateRip confidence, and a manual re-rip of flagged tracks.**
  Every track's verification result now carries the matching database record's
  confidence - the number of other rips that submitted exactly these track
  checksums - and is displayed in EXACT Audio Copy's familiar wording: `Accurate
  (confidence N)`, `Rip-twice verified`, `Not in database`, `Unavailable
  (offline)` or `Not accurate`. There is deliberately no invented "accurate
  versus confident" threshold: one agreeing submission is a match and is shown
  as confidence 1, and when several records match a track the strongest count is
  the one reported. A failed track can now be re-ripped on demand from the
  Results tab; the action runs only the flagged track numbers and replaces their
  rows, leaving every other result untouched, and nothing is ever retried
  automatically.

- **Audio Fingerprinter: MusicBrainz detail and ISRC tags.** AcoustID matches can
  now be filled in from the MusicBrainz database itself: the matched recording's
  ISRCs and its release's date, label and country are retrieved
  (`--musicbrainz`, off by default), and the ISRCs can be written in each
  format's own convention with the new opt-in `--write-isrc` (`TSRC` for
  MP3/WAV/AIFF/DSF, the `----:com.apple.iTunes:ISRC` field for M4A/MP4, an
  `ISRC` comment for FLAC/OGG/Opus/WV/APE/MPC). MusicBrainz also settles an
  AcoustID near-tie the file's own tags could not, but only on evidence that
  separates the candidates - title and artist, then album, then whether an ISRC
  is present - and never overrides a tie it cannot resolve. One rate-limited,
  caching client serves the whole run, so an album costs one request per unique
  recording plus one per unique release at MusicBrainz's documented one request
  per second. An unavailable service leaves the file with its AcoustID-only
  result instead of failing it. The window's Setup tab, the Master Driver card
  and the CLI reference all expose the two new options.

### Changed

- **Audio Enhancer: the Custom DSP controls moved into their own window.** The
  nineteen Custom controls needed 745 pixels and pushed the Setup tab to 1274
  against 887 available at the shipped 880x980 window, so the lower controls
  could not be reached and the BEGIN ENHANCEMENT button was not drawn at all -
  maximising did not help, because the tab still needed more than the roughly
  988 pixels a 1081-pixel-tall display provides. Selecting Custom now shows a
  one-line summary with a **Configure Custom DSP…** button that opens a
  non-modal, scrollable editor; the editor writes into the same values the run
  reads, so it can stay open while a batch starts. The start button is now
  placed before the options, so no preset state can push it out of view.

### Fixed

- **The Master Driver's Audio Enhancer card could not select Custom.** The
  ENRICH card's preset dropdown was a hard-coded list of three names, and the
  standalone window's `--preset` parser declared the same three as its only
  valid choices - so Custom was offered by the tool's own selector and by the
  suite command, but rejected with an error when the driver launched the tool.
  Both lists now come from the same shared definition of the presets, so the
  card lists every preset the tool accepts and one edit keeps every entry point
  in step.

- **The REFINE tab's Audio Enhancer now uses the same Custom DSP editor as the
  standalone tool.** Selecting Custom there still expanded all 19 controls
  inline inside the stage panel (745 pixels), so the REFINE tab ran past the
  bottom of the screen and the lower controls could not be reached - the editor
  fix had only been applied to the standalone window. The stage now shows the
  same summary row and opens the same non-modal editor, which copies its values
  into the settings the pipeline reads, and it still hides Output Gain while the
  Normaliser stage owns the final level.

- **Audio Enhancer: one Preset control instead of two.** The Setup tab showed
  "Presets:" (saved suite presets) and "Enhancement Preset:" (built-in presets)
  as two near-identical dropdowns two rows apart that did different things - one
  only changed DSP values, the other also restored the saved paths. A single
  selector now lists the built-in presets first, then the saved ones below a
  divider, with a caption naming the kind and the built-in preset a saved entry
  carries. Delete is greyed out for built-in presets, and deleting the selected
  saved preset falls back to the built-in preset still in use instead of leaving
  the selector blank.

- **Audio Enhancer: a pre-filled `--preset` now applies that preset's values.**
  The selector changed but the run kept the previous preset's settings, so a
  Master Driver or scripted launch quietly enhanced with the wrong DSP values. A
  pre-filled preset now runs the same update as picking it by hand.

## [1.1.0] - 2026-10-16

### Added

- **Wider input-format support across the suite.** The shared audio-extension
  list now recognises WavPack (`.wv`), Speex (`.spx`), Monkey's Audio (`.ape`),
  Musepack (`.mpc`) and DSD (`.dsf`) alongside the existing formats, so every
  tool finds them. The Music Format Converter classes SPX as lossy and WV/MPC/DSF
  as lossless, and documents APE, MPC and DSF as inputs it can recognise but not
  write, because no encoder is available. The Audio Normalizer handles WavPack
  and Speex through FFmpeg's loudness path, and the Audio Enhancer reports the
  five formats its effects engine cannot re-encode as a clean skip instead of a
  decode error.

- **Optional effects** (Audio Enhancer, and Audio Refinery under the Custom
  enhancement preset): Reverse audio, Karaoke (removing a centred vocal, with a
  0.0-1.0 strength), Phaser, Flanger and Chorus. All are off by default, so
  output is byte-identical to 1.0.1 unless an effect is enabled. Available in
  both windows and on the command line (`--reverse`, `--karaoke/--no-karaoke`,
  `--karaoke-strength`, `--phaser`, `--flanger`, `--chorus`). A dry run never
  applies effects.

### Fixed

- **Audio Enhancer: formats it cannot read no longer look like corruption.**
  Files in the wider input set that the enhancer cannot decode (`.wv`, `.spx`,
  `.ape`, `.mpc`, `.dsf`) were reported as "The file format is invalid or
  corrupted."; they are now a clean skip that names the format.

- **Audio Enhancer: a loaded preset is now applied.** Applying a saved preset
  updated the displayed values but not the values the run actually used, so a
  saved preset had no audible effect. The run settings now carry the loaded
  preset.

- **Audio Refinery: enhancement sliders and effect switches now persist.** The
  enhance panel's sliders wrote to a discarded local copy rather than the run
  settings, so slider changes were lost when the run started; they now write
  back to the settings, and the new effect switches are wired the same way.

- **CD Ripper no longer crashes when `discid` is installed without its library.**
  The tool guarded `import discid` against a missing package only, so a machine
  carrying the Python package but not the `libdiscid` shared library aborted the
  entire tool import with a system error - taking the CD Ripper down before it
  could fall back to reading the disc with FFmpeg. The guard now catches both.

## [1.0.1] - 2026-10-14

Everything below landed after `1.0.0`. The items are grouped Keep-a-Changelog
style and worded against the behaviour actually shipped.

### Added

- **MusicBrainz identifier writing** (Audio Fingerprinter, opt-in). Selected
  AcoustID candidates can now have their MusicBrainz IDs written to the file:
  `TRACKID`/`ARTISTID` whenever a candidate reports them, and `ALBUMID` only
  when exactly one release survives the release filter. The writer refuses to
  guess - a criterion that would empty the set is ignored rather than made up.
  Enable with `--write-mbids` on the command line, the Fingerprinter's switch in
  the window, or the Master Driver card; `--write-mbids` is refused unless tag
  writing itself is enabled. Values are written as ID3 `TXXX`, Vorbis comment,
  and `----:com.apple.iTunes:` fields, so Picard recognises them.

- **Cover Art Archive as the first album-art source** (Album Art Sync). The
  chain is now Cover Art Archive, then MusicBrainz, then Fanart.tv, then Deezer,
  then the iTunes Store. Cover Art Archive is asked first for the file's release
  ID, then for its release group. Because that ID *is* the trust evidence for
  this source, album-name matching is skipped for it exactly as for Fanart.tv,
  while the size and threshold settings still apply. An outage there falls back
  to the previous chain rather than failing a run.

- **Recursive, mixed-format conversion** (Music Format Converter). The input
  scan now walks subfolders and reports a per-format breakdown, and the output
  format list is every target reachable from the formats actually found. An
  unreadable subfolder is logged and skipped so its siblings still convert; only
  an unreadable *root* stops the run. Relative paths are mirrored under the
  output folder, and output subfolders are created only on a live write - a dry
  run leaves no folders behind.

- **Reading MusicBrainz tags back.** Two shared helpers read the identifiers the
  writer produces across MP3, FLAC/Vorbis, MP4 and IFF-ID3, and read the disc
  number, so other tools can use them.

- **Local `.lrc` lyric files** (Lyrics Manager). A new `sidecar` source reads the
  `.lrc` file beside each track (same name, `.lrc` extension) with no network
  access. Choose it with `--provider sidecar` on the command line or in the
  window's source list.

- **Project documentation baseline.** A packaged `README.md` (quick start, a tool
  index of 27 entries kept in step with the tool list, an architecture overview,
  FFmpeg installation notes and a platform-support table), the GPL-3.0 `LICENSE`
  with standard licence metadata, and contributor and security notes. Each
  FFmpeg-dependent tool's guide also gains a System Requirements section with
  per-platform installation hints, worded from one shared source.

- **Key Detector reports more about what it found.** Its analysis returns the
  key, a confidence figure, the winning and runner-up correlations and a
  low-confidence flag, alongside the existing detection.

### Changed

- **Bit-depth reduction is dithered by default, and sample-rate conversion uses
  `soxr`** (Music Format Converter). Any conversion that reduces integer PCM
  depth (WAV/AIFF/AIF) now applies triangular dither automatically, and every
  sample-rate conversion uses the `soxr` resampler. **This changes the bytes of
  every converted file**, so previously converted output is not byte-identical
  to what the new code produces.
  *Moving over:* if something depends on the exact previous output - an
  existing undo snapshot compared against a fresh conversion, or a checksum over
  converted files - re-run the job from the originals rather than from a
  previously converted copy. The run log records the dither decision on every
  batch.
  *Turning it off:* `--no-dither` on the command line, or clearing "Apply TPDF
  dither when reducing bit depth (WAV/AIFF)" in the window (ticked by default).
  The setting is saved with conversion presets. With dither off, the output is
  reproduced byte-for-byte as before.
- **The CLI reference now matches the real defaults.** The `--dry`/`--live`
  default for Album Genre Tagger, Album Art Sync, ASX Playlist Extractor and
  Lyrics Manager was documented as "dry" when every command's actual default is
  live, and the Audio Refinery `--stages` default was documented as "all five"
  when it defaults to declick, trim, enhance and normalise. The reference is now
  checked against the commands themselves.
- **Key detection now uses cosine correlation by default** (Key Detector). The
  engine gained a measured low-confidence threshold (0.25) and reports
  `Unknown` for atonal or noisy material instead of confidently naming a key;
  Pearson is kept but documented as compatibility-only. *Turning it back:*
  `correlation="pearson"` still selects the old engine.
- **Low-confidence key results are no longer written to `KEY` tags.** The status
  reports `DETECTED (not tagged)`, an existing `KEY` tag is never overwritten,
  and `KEY="Unknown"` can no longer mislead a later Dry Run.
- **Python 3.10 is no longer supported; the minimum is now 3.11.** The 3.10
  installation set resolved versions of numpy and scipy that nobody developed or
  shipped against. 3.10 users must upgrade.
- **`audiosuite --help` groups commands by purpose** (Analysis, Tagging, Repair,
  Utilities), and **`--version` reads the version from the project file**, so a
  source checkout no longer reports a wrong or missing installed version.

### Fixed

- **ReplayGain peak tags were written in dBFS instead of plain amplitude.**
  `REPLAYGAIN_TRACK_PEAK` / `REPLAYGAIN_ALBUM_PEAK` carried the raw measurement
  (for example `-0.500000`) while the ReplayGain convention - and the tag
  writer's own contract - requires a value between `0.0` and `1.0`. The peak is
  now converted where the tag is written (`10 ** (peak_dbfs / 20)`, so -6 dBFS
  becomes `0.501187`), and the album peak is the largest of those values rather
  than the largest dBFS figure.

- **A fully silent file was emptied by Silence Trimmer.** Leading and trailing
  silence covered the entire file, so trimming produced an empty result that was
  exported over the original - truncating it to a few dozen bytes and destroying
  its content. Wholly silent files are now reported as a non-destructive `SKIP`
  ("Entire file is silence - skipped") and left byte-identical, in both Dry Run
  and Live Update.

- **Five standalone tools ignored every Master Driver argument.** File
  Reorganizer, Tag Field Updater, Library Statistics, CD Ripper and
  Album Art Normalizer received the driver's options (output folder, format,
  mode and so on) but never read them, so every pre-fill was lost. Each tool
  now reads its driver arguments: File Reorganizer pre-fills source,
  destination, action and
  patterns; Tag Field Updater pre-fills the folder and gains a visible Dry Run
  checkbox; Library Statistics pre-fills folder, scan mode and exports; CD
  Ripper pre-fills output folder, format and CUE, and filters the rip list by
  `--tracks`; Album Art Normalizer maps `--size <pixels>` to the resolution
  dropdown.

- **Library Statistics' Master Driver card showed two controls that did
  nothing.** The "Show tag completeness analysis" checkbox and "Detail Category"
  dropdown had no matching behaviour - the driver passed `--completeness` and
  `--detail` to a tool that ignored them. Both controls and their arguments have
  been removed.

- **The suite log was flooded with per-file detail, burying real failures.**
  `logs/audio_suite.log` held every detail message from every program - per-file
  tag fallbacks, successful program calls, per-file progress - so a
  file of 10 000+ lines made spotting a warning or error impractical. Logging is
  now two-tier: the suite log keeps the startup line plus warnings and above,
  while each program's full detail goes to `logs/<program_name>.log`.

- **The undo history dialog showed wrong tool names.** Its hard-coded list had
  drifted from the tool list: `asx_extractor` and `file_reorganizer` used short
  names that no longer matched, and `audio_fingerprinter`, `lyrics_manager`,
  `silence_trimmer` and `tag_editor` were missing entirely, so their ids appeared
  raw. The four entries were added and the two stale names corrected.

- **The CD Ripper's C2 diagnostic button crashed on a drive error.** Its handler
  caught two system error types but not the suite's own drive error, so a drive
  problem escaped and the window failed. It now catches that error too.

- **`tag_field_updater --dry` wrote tags anyway.** The option was accepted and
  displayed, but the write was not gated on it, so a Dry Run silently modified
  files. Dry Run now genuinely withholds tag writes. `--dry-run` was never a
  real spelling and remains undocumented; the supported spelling is `--dry`.

- **CD Ripper CUE sheets named one file for the whole album.** The sheet wrote a
  single `FILE` entry covering every track, so it pointed at the wrong audio
  after ripping. Each track now gets its own `FILE` entry with the correct
  offset.

- **Album Art Sync and Album Genre Tagger touched the window from worker
  threads.** Both changed widgets off the main thread, which Tk does not
  support. All such updates are now handed to the main thread.

- **The Master Driver read live settings on the launcher thread.** The command
  line it emitted - including the live/dry choice - was read from the widgets
  *after* the worker thread started, so an edit made while a batch was launching
  could change the mode of the run in flight. The full argument list is now
  built on the main thread before the worker starts.

- **`audiosuite artnormalize` raised `TypeError` and did nothing.**   The unified
  command passed an argument the normalisation entry point did not accept.

- **Several swallowed errors are now recorded.** A failed error dialog in the
  File Reorganizer / Tag Field Updater launchers, a corrupt embedded cover image
  in the recursive resize tool, and an unreadable legacy row in the undo history
  were each skipped with no record. The behaviour in those cases is unchanged -
  a corrupt image is still resized, a legacy row is still skipped - but each now
  leaves a log line naming what was skipped and why.

- **Saving suite settings could silently overwrite another tool's save.** The
  read-modify-write ran from a copy of the file taken *before* the cross-process
  lock was acquired, so two tools starting together could clobber each other's
  write. The copy is now dropped the moment the lock is acquired, so every
  locked read-modify-write starts from the file on disk.

- **`--target-lufs` was accepted unchecked by the `normalise`, `refine` and
  `replaygain` commands.** An out-of-range target (for example `999`) passed
  argument parsing and reached the loudness pipeline unchecked. All three now
  refuse it at parse time with `Target LUFS must be one of: -12, -14, -16, -18,
  -23`, and each option's help names the permitted values.

- **LUFS defaults disagreed with the windows and guides they drive.** The
  Audio Normalizer's settings defaulted to -16 LUFS while its command-line
  option, window and guide all said -14 - so a launch with arguments silently
  rewrote the window's -14 back to -16 - and the ReplayGain command defaulted
  to -14 while its window and examples use -16. Defaults now match their
  surfaces: Audio Normalizer -14, ReplayGain -16, Refinery -16 (unchanged).

- **`--end` / auto-close is now honoured in Noise Reduction and Pop & Click
  Remover.** Both logged an "ignored" warning and stayed open when the Master
  Driver asked them to close on completion.

- **Tool and command-line records now reach the suite log file.** Only the
  suite's own logger was attached to `logs/audio_suite.log`, so messages from
  the tools and from every command-line run - which configured only a console
  handler - never reached the file. The logging setup now attaches the same
  rotating handler to every first-party program, and the command line passes its
  `--log-level` through, so verbosity still follows the console setting.

- **Undo now restores whole-file bytes, not just tags.** An in-place repair
  (Noise Reduction, Pop & Click Remover, and anything routed through the shared
  in-place write) can be reverted byte-for-byte to the original file; previously
  only tag contents round-tripped and the audio stayed modified. *Moving over:*
  the undo budget is unchanged (50 entries / 1 GiB) but whole files now count
  against it, so oversized batches prune oldest-first - keep your own backups
  for large runs.

- **Noise Reduction Dry Run reports repairable files honestly.** A file that
  would be repaired now reports `FOUND` instead of `SKIP ("Clean")`, matching
  Pop & Click Remover and what the guide already documented; writes are still
  withheld.

- **A missing or fake `ffmpeg`/`ffprobe` is diagnosed at launch and by the
  finder.** Every launcher now warns at startup, with installation hints, when
  the program is absent, instead of dying with an opaque error on the first
  file, and the finder no longer accepts a *folder* named `ffmpeg(.exe)` as the
  program.

- **A corrupt file that decodes to nothing no longer crashes the analysis
  tools.** The shared "too short to analyse" check crashed on a zero sample
  rate; Key, BPM, Tempo and Mood now report a proper error for that file.

- **Music Format Converter overwrote one output when two sources mapped to the
  same name.** Two files with the same name and different extensions in one
  folder (for example `song.flac` and `song.wav` to `song.mp3`) both converted
  to the same output, so the second silently replaced the first while the run
  reported both as converted. Each output path is now claimed before conversion:
  the first source wins, and the colliding source is reported as `SKIPPED`
  ("already produced from another source") with its original left intact under
  `--delete-originals`.

- **File Reorganizer silently overwrote an existing destination file.** A
  copy or move whose target already existed (a file already there, or two
  sources whose tags resolved to the same name) replaced it with no warning -
  and the undo record stores only paths, so the overwritten bytes were
  unrecoverable. Such targets are now skipped, reported as `SKIPPED
  (destination exists): <target>`, and counted as skipped rather than processed.

- **An internal error crashed the Album Art Sync command with `AttributeError`.**
  On an unexpected error the run returned nothing while its callers assumed a
  report existed, so it ended with `FATAL: 'NoneType' object has no attribute
  'total_files'` and no usable summary. It now returns a failed report with a
  readable `Error: ...` line, and the detailed traceback is kept in the log
  file.

- **One file whose artwork could not be embedded aborted a whole Album Art Sync
  batch.** The embed step caught two error types but not the suite's own error,
  which escaped and stopped the album mid-run. The offending file is now
  reported as a skipped warning and the remaining files are still processed.

- **A valid, already-loud MP3 was reported as "no valid frames".** When every
  gain field of an MP3 already sat at its limit, a gain change that changed
  nothing was counted as "zero frames found", so a batch marked a perfectly good
  file as errored. The pass now distinguishes frames *seen* from frames
  *changed*: an already-loud file is a silent no-change success, and the error is
  raised only for a file that genuinely has no frames.

- **Music Format Converter could delete a source file with no undo record.**
  With `--delete-originals`, the source was removed *before* its undo snapshot
  was written, so a failure to record the snapshot left the file gone with
  nothing to restore it. The snapshot is now taken first, and a snapshot failure
  aborts the delete (reported as `DELETE FAILED`) so the original stays on disk.

## [1.0.0] - 2026-09-26

First recorded baseline. Package metadata, releases and this changelog start
here; this section also records the notable changes *contained* in the baseline,
which were delivered by the pre-release work.

### Added

- Initial distribution: 27 registered tools across the Enrich, Utility and
  Refinery categories, the Master Driver control panel, the shared `audiosuite`
  command line, and the shared foundation the tools are built on.

- **Audio Fingerprinter** (new tool). AcoustID/Chromaprint identification of
  unknown tracks using the bundled `fpcalc` program and the AcoustID service:
  window, Master Driver card, `audiosuite fingerprint` command, encrypted
  API-key storage, rate limiting, and tag-aware resolution of ambiguous scores.
  Album mode (`--album-mode`) groups candidates by MusicBrainz release group, so
  album agreement decides remix-versus-original near-ties.

- **Lyrics Manager** (new tool). Batch fetching and embedding of synced lyrics
  from LRCLIB, written in each format's own way (ID3 SYLT, Vorbis
  `SYNCEDLYRICS`, plain `USLT`/`LYRICS`/`©lyr` fallbacks), with a three-tab
  window, a Master Driver card and an `audiosuite lyrics` command
  (`--skip-existing` on by default).

- **Tag Editor** (new tool). Batch tag editing over an editable library grid -
  bulk set, clear, swap and case-change operations under one undo batch, plus
  CSV import/export (`tag-edit PATH --csv FILE --dry`), written as lossless tag
  edits that leave the audio alone.

- **Sample-rate and bit-depth conversion** (Music Format Converter). Presets
  from 44.1 kHz to 192 kHz plus a `source` passthrough, WAV/AIFF bit-depth
  selection, and `--sample-rate` / `--bit-depth` options.

- **Lossless MP3 volume adjustment** (Audio Normalizer `--mode lossless`,
  ReplayGain `--apply-gain`, Music Format Converter `--normalize-mp3`). A pure
  Python MP3Gain-style gain rewrite - no re-encode, file size unchanged -
  verified by decoding and measuring across MPEG-1/2/2.5, mono to joint stereo,
  and both constant and variable bitrate.

- **CD rip verification and read-offset correction** (CD Ripper).
  `--verify off|twice|accuraterip` (default `twice`) re-reads and cross-checks
  every track, and a mismatch blocks the track write so a corrupt rip is never
  silently saved. Per-drive read-offset detection (`--detect-read-offset`)
  aligns both the verification and the extracted audio for drives whose raw
  stream runs off the sector grid.

- **CUE sheet support** (shared, CD Ripper and the command line). Strict CUE
  read, generate and split (`audiosuite cue ...`), one `.cue` per ripped album,
  and a "Split CUE..." action that splits a single-file image into tracks.

- **Noise Reduction** (new tool) and a fifth Audio Refinery stage. 50/60 Hz hum
  removal with harmonic notch filtering plus broadband noise gating from a
  noise sample you select; `audiosuite reduce` command, window, Master Driver
  card, and a `--reduce-noise` pipeline stage (off by default).

- **A/B listening** (Audio Enhancer, Refinery, Audio Normalizer, Pop & Click
  Remover,
  Silence Trimmer). "Play Original" / "Play Result" buttons on every Results tab
  so before and after can be heard before committing.

- **Tag Completeness Dashboard** (Library Statistics). A colour-coded per-tag
  coverage tab with a missing-files viewer and CSV/JSON export; `audiosuite
  stats --completeness` on the command line.

- **Broader format support.** MP4 (AAC at 192/256/320 kbps) as a conversion
  target and AIFF/AIF as lossless targets; Album Genre Tagger,
  Album Art Normalizer, Metadata Scrubber and Tag Field Updater all extended
  from MP3-only handling to the suite's nine main formats; WAV added to the CD
  Ripper's output list.

- **Four DSP tools registered in the Master Driver** (Audio Enhancer,
  Audio Normalizer, Pop & Click Remover, Silence Trimmer). They previously
  existed only as standalone launchers and now work as full Driver cards in
  batch runs.

- **Audio Refinery file-integrity gate.** Corrupt, truncated or implausible
  files are rejected up front with a clear message instead of failing
  mid-chain.

### Changed

- **WAV output keeps the source's depth by default** (Music Format Converter). A
  24/32-bit or floating-point source is no longer silently reduced to 16-bit; an
  explicit 16/24/32-bit or float override remains available. *Moving over:* if
  you want 16-bit WAV, select the override.

- **Unknown extensions are rejected, not silently re-encoded**
  (Audio Normalizer). Unrecognised files were re-encoded to MP3 while keeping
  their original extension - a quality-loss path; they now fail with a clear
  error.

- **The Master Driver refuses a non-existent folder up front** and reports a
  failing module as a readable "Module Error" dialog while the batch continues,
  instead of a silent thread death that left Run stuck on "PROCESSING…". Ten
  tools' commands likewise print a tool-prefixed reason for an invalid folder.

- **Deleted-file undo storage is bounded by size as well as count**
  (`undo_max_bytes` suite setting, default 1 GiB). *Moving over:* automatic -
  older undo databases convert once on first use.

- **Tool preferences moved to the shared `audio_suite_config.json`** (File
  Reorganizer, CD Ripper), with a guarded one-time migration that retires the
  old tool-local files.

### Removed

- `.wma` from Metadata Scrubber discovery - it was advertised but every `.wma`
  failed to load.

### Fixed

- **Lossless MP3 gain applied wrong, uneven gain to stereo files** (the
  headline fix). A requested +6 dB produced -0.28 dB left / -2.20 dB right,
  because of incorrect bit offsets and because only one of four gain fields per
  stereo frame was updated; low-sample-rate (MPEG-2/2.5) files were only
  half-gained. CRC-protected and free-format MP3s are now refused with a clear
  error instead of having their gain fields silently corrupted, and a failed
  file no longer leaves a phantom undo entry.

- **Audio Enhancer Dry Run overwrote source files.** The setting never reached
  the write, so an "in-place Dry Run" rewrote your originals. Writes and tag
  copies are now genuinely withheld, with measurements still reported.

- **The CD Ripper's command line crashed on every `--format` value.**
  Lowercase choices were looked up in a table keyed by display names; the lookup
  is now case-insensitive at both ends.

- **Tag Editor correctness.** Undo of newly created tags on previously tagless
  files now removes them; clearing the last tag persists again; the Vorbis
  handler creates tags on tagless FLAC/OGG/Opus files; successful rows no longer
  report "Unknown error"; and CSV import paths are confined to the chosen
  library folder instead of allowing `../..` to retag any file on the machine.

- **Concurrent Library Statistics scans raised "database is locked."** Database
  access is now serialised with a shared lock and proper busy timeouts.

- **`Pop_Click_Remover.pyw` never worked standalone** (a missing entry point).

- **A hung per-file conversion no longer stalls the whole batch** (Music Format
  Converter); it fails that file with a clear timeout error. The same per-file
  error containment was applied to crashing workers in Genre Sync, Silence
  Trimmer, Noise Reduction, Pop & Click Remover and Metadata Scrubber, and Genre
  Sync's completion totals are now accurate.

- **Broken Help buttons** (Mood Analyzer, Album Art Sync and others) now open
  their guides, and several swallowed-error paths (launchers, key-file
  permissions, legacy undo rows) now report properly.
