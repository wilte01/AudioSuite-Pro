# Suite overview

AudioSuite-Pro is 33 first-party tools behind one Click CLI and one Master
Driver GUI, for processing, repairing, analysing and tagging a music library.
Every tool also runs on its own; the driver exists so a library can be handled
as a pipeline instead of one window at a time.

This page is the map. Each tool's own guide is the manual — the
{doc}`../index` links all of them.

## How the tools are grouped

The grouping is the suite's own, and it is what the Master Driver's tabs show:

| Tab | Category | Tools | What belongs here |
| --- | --- | --- | --- |
| REFINE | `refinery` | Audio Refinery | The multi-stage audio pipeline: declick, trim, reduce noise, parametric EQ, dynamics, enhance, normalise in one decode/encode pass. Settings are shared with the standalone Audio Refinery window. |
| ENRICH | `enrich` | 11 | Reading and writing metadata — scrubbing, fingerprinting, ReplayGain, genre, BPM, tempo, key, mood, artwork, lyrics. |
| UTIL | `utility` | 20 | Everything else except Undo Tag Edits: conversion, extraction, ripping, editing, duplicate detection, audio repair, and the batch tools that do not fit either pipeline stage. |
| UNDO | none — opens its own window | Undo Tag Edits | Undo Tag Edits alone: it restores tags, in-place audio writes and file changes from a saved run. It is not a batch step, and it does not sit on the UTIL tab. |

The counts come from the tool registry, which also generates the table on
{doc}`../index`. A first-party tool's category decides which tab it appears
on, with one exception: Undo Tag Edits is a `utility` tool, but the Master
Driver's UNDO tab holds it on its own and leaves it out of UTIL
(`UTILITY_TAB_EXCLUDED_IDS` in `audio_suite_shared/tool_plugin.py`). A
first-party tool's card is `master_driver/ui/cards/<id>_card.py`, and the tool
appears in its tab once that module exists; a plugin supplies its own
`[tool.ui]` card builder or gets the generic plugin card automatically.

## Running a batch

- **Order is declared, not learned.** The driver runs a category's selected
  tools in the manifest's `order` value, and `DEPENDENCY_GRAPH` adds hard
  edges on top (today: Tempo Analyser after BPM Analyser). A tool that needs a
  tag an earlier tool writes reports the file as *skipped* rather than failing
  it, so the rest of the batch still produces a usable library.
- **A failed step does not stop the run.** Transient file-system errors are
  retried twice (2 s, then 4 s); a step that still fails is marked FAILED and
  the batch continues. The policy is described in
  {doc}`../resilience`.
- **Two ways to run the same work.** The CLI does it headlessly
  (`audiosuite <command>`), the Master Driver does it with progress, retries and
  a summary. The [CLI reference](../../user_guides/reference/CLI_Commands_Reference.md)
  lists every command and its `--json` payload. A command's exit status matches
  its summary: `0` clean (skipped files included), `1` finished with per-file
  errors or stopped fatally, `2` a usage error.

## Scanning sub-folders

Most batch tools read one folder. A library tree is handled by the **Include
subfolders** switch, and it is **off by default**: a run reads the folder you
selected, and ticking the switch reads every sub-folder beneath it as well.

- **One switch, two surfaces.** The Setup tab carries *Include subfolders* and
  saves it with the rest of the run settings. A headless run uses `--recursive`,
  and `--no-recursive` for the flat scan; neither flag means the default, which
  is flat.
- **The report says which scope ran.** A finished run's header states
  `Sub-folders: yes` or `Sub-folders: no`, so a result can be read back without
  guessing how the folder was walked.
- **Results carry the relative path.** Files found below the selected folder
  are listed by their path relative to it, so two tracks called
  `01 - Intro.flac` in different album folders stay distinguishable.
- **A folder that is an album stays one album.** Album Genre Tagger and Album Art
  Sync keep every folder its own album even with the switch on: each folder's
  identity is read, looked up and written separately, so one album's genre or
  cover never reaches another's files. Audio Refinery's album mode works the
  same way - each folder in a sub-folder scan is measured as its own album.

The tools whose Setup tab offers the switch are Audio Fingerprinter,
ReplayGain Analyzer, Mood Analyzer, BPM Analyzer, Key Detector, Tempo Analyzer,
Genre Sync, Stem Separator, Album Art Normalizer, Lyrics Manager, Restoration,
Album Genre Tagger, Album Art Sync, ASX Playlist Extractor, Metadata Scrubber,
Audio Refinery and Channel Tools. Artwork Extractor offers the same switch under
the label **Also read sub-folders**. Tools that walk the tree in every run
rather than offering a switch say so in their guide - for example Music
Format Converter, Library Statistics Dashboard, Tag Editor, Tag-Based File
Reorganizer, Duplicate Finder, Track Splitter, Tag Field Updater and Spectral
Viewer. CUE Sheet Generator and Pitch / Time read the selected folder only.

## Where to go next

| You want | Read |
| --- | --- |
| What one tool does, setting by setting | that tool's user guide, linked from the {doc}`../index` |
| Every command and flag, or scripting the suite | [CLI commands reference](../../user_guides/reference/CLI_Commands_Reference.md) |
| What an error message means and where the logs are | {doc}`messages` |
| How retries, failure handling and cleanup work | {doc}`../resilience` |
| API keys, file handling, what the suite treats as untrusted | {doc}`security` |
| Building the suite's own code | [contributing](../../../CONTRIBUTING.md), {doc}`../api`, {doc}`../plugins` |
