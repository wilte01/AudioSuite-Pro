---
title: Library Statistics Dashboard - User Guide
subtitle: Based on the current Library Statistics implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Library Statistics Dashboard scans a music library and aggregates metadata that is already present in audio tags. It is read-only: it does not analyse audio, detect new values, or write tags. The dashboard shows summary counts, charts, missing-data lists, and tag completeness results.

The window has eight tabs: Setup holds the folder, the run-controls strip with its Mode (Dry Run or Live Update), the Scan Mode row, the five optional export paths and the actions; Processing shows the scan's progress and status; Results appears when a scan finishes, with the counters, the run report and the scanned folder; and Summary, Charts, Missing Data, Completeness and Artwork Gaps hold the dashboard itself.

## Quick Start

1. Open Library_Stats.pyw.
1. On the Setup tab, select a music folder or use the restored last folder.
1. Leave **Mode** on Live Update to write the export files at the end of the scan, or choose Dry Run to scan without writing them.
1. Leave **Scan Mode** on Incremental Scan for normal repeated scans; choose Full Scan to rebuild the cache, or Direct Scan to ignore it.
1. Click Scan Library.
1. Open the Results tab to see the counters, then review Summary, Charts, Missing Data, Completeness and Artwork Gaps.
1. View Log opens this scan's report; Open Folder opens the scanned folder.
1. Use Export, Save CSV, or Save JSON when you need a report outside the dashboard.
1. To write a file at the end of every Live Update scan, set **Export CSV (optional)**, **Export JSON (optional)**, **Export M3U (optional)**, **Export HTML (optional)** or **Export Rekordbox XML (optional)** on Setup; Browse picks the file, and an empty field writes nothing. A Dry Run scan writes none of them. The M3U field writes a playlist, the HTML field writes a self-contained report page, and the Rekordbox XML field writes a collection DJ apps can import; the Camelot column applies to the CSV and the HTML.
1. The Setup settings are saved once and shared with the Master Driver card and `audiosuite stats`: each surface opens on the values the other last saved. A launcher flag or batch value overrides only that run and saves nothing.

## Scanning

![The Setup tab: the folder to scan, the Mode and Scan Mode choices, the five optional export files, the Camelot column and the action buttons](images/setup.png)

![The Processing tab during a scan: worker slots, the progress bar and a status line per finished file](images/processing.png)

- **Recursive walk: **The scanner walks the selected directory tree and includes supported audio extensions.
- **Read-only tags: **It reads BPM, key, genre, mood, tempo marking, album artist, artist, album, and release year values.
- **Formats: **The format breakdown is based on supported file extensions, including MP3, FLAC, OGG, M4A, Opus, WAV, and AIFF variants.
- **Unreadable files: **Files that cannot be read are skipped from tag aggregation rather than stopping the complete scan.
- **Background scan: **The GUI scans on a worker thread and updates the dashboard when complete.

## Mode, Scan Mode and Cache

The run-controls strip at the top of Setup has the same **Mode** choice as every other window: **Dry Run** or **Live Update**. The window opens on Live Update. A Master Driver launch with `--dry` or `--live` sets the strip for that run; the choice is not saved. A Live Update scan writes the export files set on Setup when it finishes. A Dry Run scan shows the same dashboard and writes the same run report, but it writes no export files, and the status line says `Dry run: export files not written.` when an export path is set. Export, Save CSV and Save JSON always write the file you pick, in either mode.

The **Scan Mode** row sits on its own line below the strip. It is the one control for the cache choice. The window opens on the saved Scan Mode; the Master Driver's `--incremental`, `--refresh` and `--direct` flags override it for that run. A change saves at once.

The optional cache is a SQLite database at ~/.audiosuite/library_cache.db. It stores raw tag values, file metadata, modification times, and paths. With the cache in use, unchanged files whose modification time matches the cache can be reused without rereading their tags. The report is still aggregated from the complete current cache scope.

- **Incremental Scan: **The default. Uses the cache for faster repeated scans; changed files are reread and stale rows are removed. The cache also stores each file's artwork coverage, so a repeat scan reports it without reopening an unchanged file - a cache written by an earlier version is reread once to fill that in.
- **Full Scan: **Clears cached entries for the selected directory and rebuilds them from the files currently present. The Refresh button selects this mode and starts the scan in one click.
- **Direct Scan: **Reads the library directly, without using the SQLite cache at all.

The strip also carries Auto Start and Auto End, which mirror the Master Driver's orchestration options. Auto Start is driver-only, and a launch from the driver locks the strip so the inherited values stay visible but cannot be changed inside the tool. When Auto End is set, the window closes shortly after a scan finishes.

## Export Paths

The Setup tab has five optional export rows in order: **Export CSV (optional)**, **Export JSON (optional)**, **Export M3U (optional)**, **Export HTML (optional)** and **Export Rekordbox XML (optional)**. Type a path or click Browse to pick it; a cancelled dialog leaves the field as it was. A field that holds a path is written when a Live Update scan finishes, and an empty field writes nothing. A Dry Run scan writes no export file and keeps the status line `Dry run: export files not written.` when a path is set; Export, Save CSV and Save JSON are separate and still work. A name with no folder is written beside the scanned folder, and the extension is added when you leave it off. Each path is saved as you type or pick it and shared with the Master Driver card, so a batch scan can write any of them without opening the window. The `audiosuite stats` command uses the saved CSV and JSON paths when `--export-csv` or `--export-json` is omitted.

## Results Tab

![The Results tab after a finished scan: the Library Scan Complete! heading, total scan time, total files, albums and artists, the report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

When a scan finishes, the window switches to the Results tab. It shows the completion heading, the total scan time, the scan's own counts (total files, albums and artists), the report path, and the View Log, Open Folder, Undo This Run and Report Folder... buttons. The tag-level figures are on the Summary tab and the tabs after it, described below.

Every scan writes its report into the folder it scanned, as `library_stats_scan_log.txt`. The report opens with `LIBRARY STATISTICS REPORT`, the Mode (`DRY RUN` or `LIVE UPDATE`), the Scan Mode, the scanned folder, the cache settings and a rule; then the format breakdown and missing-tag counts; and closes with a SUMMARY block holding the counters, the scan time and the elapsed time. A Dry Run scan writes the report too. Each scan overwrites the previous report. View Log opens it; the program's diagnostic log under `logs/` is a separate file and is not what the button opens.

## Summary Tab

![The Summary tab after a scan: the file, album, album-artist, artist and duration cards, the format breakdown, the major/minor key split and the top artists](images/summary.png)

Summary shows total files, distinct albums, album artists, track artists, and scan duration. It also shows format counts, a major/minor key split, and the top artists by file count.

## Charts Tab

![The Charts tab after a scan: the top-genre pie, the BPM distribution, the top-key bars, the release-year bars, the Artwork Coverage panel and the completeness trend over six recorded scans](images/charts.png)

When matplotlib is installed, Charts displays a top-genre pie chart, BPM distribution histogram, top-key bar chart, and release-year distribution, plus an Artwork Coverage panel and the completeness trend. Artwork Coverage counts the files that embed a cover picture against the rest of the library and prints the percentage, so a gap in the artwork is visible beside the tag distributions; it uses the counts the scan already measured, so it costs no second read. Click that panel to jump straight to the Artwork Gaps tab, which lists the albums behind the figure. If matplotlib is unavailable, the tab reports the installation requirement instead; install it with `pip install matplotlib`.

## Missing Data Tab

![The Missing Data tab after a scan: one count, percentage and bar per missing tag, with files without artwork counted the same way](images/missing_data.png)

Missing Data reports counts and percentages for files without BPM, key, genre, mood, tempo marking, or embedded artwork. The artwork figure comes from the same cache an incremental scan reads, so it reflects covers that were already measured rather than a fresh extraction pass. It uses the total scanned file count as the denominator and displays a simple visual bar for each missing-data percentage.

## Completeness Tab

![The Completeness tab after a scan: a coloured bar per tag field and, beneath it, the per-album heatmap of missing tags](images/completeness.png)

Completeness separately checks whether each supported field is present: Title, Artist, Album, Track Number, Year, BPM, Key, Genre, Mood, Tempo Marking, Album Art, and ReplayGain. For Opus files, the ReplayGain completeness check reads the R128_TRACK_GAIN and R128_ALBUM_GAIN comments and converts them to the ReplayGain equivalent; an older Opus file carrying only REPLAYGAIN gain comments still counts. It shows total, present, missing, and percentage-complete values for each field, plus an overall percentage across all fields.

- **Green: **More than 80 percent complete.
- **Amber: **50 through 80 percent complete.
- **Red: **Below 50 percent complete.
- **Missing files: **The tab lists the specific files missing each field; unreadable files count as missing for completeness purposes.
- **Missing tags by album: **A heatmap under the tag bars shades every album by the percentage of its files missing each tag, with the worst albums at the top. Files without an album tag are grouped together as (no album).
- **Completeness exports: **Save CSV writes the per-tag table; Save JSON includes the full report, the per-album tallies, and missing-file lists.

## Completeness Trend

Each scan records a completeness snapshot in the Library Statistics cache, and the Charts tab draws the overall percentage over time. A snapshot identical to the previous one for the same folder is not recorded again, so opening the dashboard repeatedly does not pad the trend, and only the newest 100 snapshots per folder are kept. Use --trend on the command line to print the series and --no-history to scan without recording a snapshot.

## Artwork Gaps Tab

Artwork Gaps lists the albums whose files are missing embedded artwork, worst-covered first, with how many of each album's files are affected. The list comes from the completeness scan, so opening the tab costs no second read of the library.

![The Artwork Gaps tab after a scan: one line per album with how many of its files carry no cover, and the Extract Covers, Dry Run and View Artwork Log buttons](images/artwork_gaps.png)

**Extract Covers** writes a cover beside each listed album, taken from the picture a file in that album already has: a folder needs one cover, so the first file carrying artwork supplies it and the sidecar is `cover.jpg` or `cover.png` according to the image's own format. An existing sidecar is kept unless the run replaces it, because a curated cover is the better copy. An album where no file has artwork is reported as `NO ART` and nothing is written; **Dry Run** reports the same outcome without writing anything. The pass changes no audio and no tags.

The tab shows one line per album as the pass finishes and writes `library_stats_artwork_log.txt` into the scanned folder; **View Artwork Log** in this tab opens that report. It is a separate file from the scan report the Results tab opens, because the two runs are separate.

A finished pass updates the album list and the Artwork Coverage figure by itself: the albums it covered leave the list and the figure counts their files as covered, so you do not need to scan again to see the work. A written `cover.jpg` sits beside the tracks rather than inside them, so the next scan measures the embedded tag afresh and the figure returns to what the files themselves carry.

## Statistics and Binning

- **BPM: **Grouped into <60, 60-79, 80-99, 100-119, 120-139, 140-159, 160-179, and 180+ bins.
- **Keys: **Aggregated by exact key text and classified into major/minor where the notation is recognised.
- **Moods: **Semicolon-separated mood values are counted as individual mood labels.
- **Years: **Parsed years are grouped into decade labels; missing or unparseable years are Unknown.
- **Albums: **Distinct artist/album pairs are counted as albums.

## Exports

After a scan, Export lets the GUI save the same scan in five shapes, chosen by the file extension you give the dialog. The CSV is intended for spreadsheet use; JSON contains the serialised StatsReport, including distributions, missing-data counts, top lists, and scan details. Completeness has separate CSV and JSON export buttons.

| Format | What it is |
| --- | --- |
| CSV | One row per file, for a spreadsheet |
| JSON | The full StatsReport, for a script |
| M3U | An extended M3U playlist a player opens |
| HTML | A self-contained table page, with no external assets |
| Rekordbox XML | A `DJ_PLAYLISTS` collection and playlist tree for Rekordbox and Engine DJ |

The **Camelot column** switch sits below the five export rows, above the action buttons, and adds the harmonic-mixing code for each file's key to the CSV and HTML exports. Its tick is saved and shared with the Master Driver card and the command line.

The CSV and HTML exports also carry the artwork facts: `has_art` (yes/no),
`art_bytes`, `art_width` and `art_height`. They are read from the file's own
embedded picture, not from a sidecar, so the columns tell you which albums still
need a cover; an unrecognised or absent picture leaves the size columns empty and
`has_art` as `no`. They are appended after the original columns, so a spreadsheet
that reads by name keeps working.

### Rekordbox XML

The Rekordbox XML export writes a `DJ_PLAYLISTS` document at version `1.0.0`, with one `COLLECTION`/`TRACK` entry per audio file and a `PLAYLISTS` tree that lists the tracks in the same album-then-track order as the M3U and HTML exports. Each track carries a sequential `TrackID`, `Name`, `Artist`, `Album`, `Genre`, `TotalTime` in seconds, `AverageBpm`, `Tonality` (the Camelot code when available, otherwise the key tag) and `Location` as `file://localhost/` plus the URL-quoted absolute forward-slash path. Every text value is XML-escaped. Engine DJ needs no separate writer: Engine DJ 5.x's Import Assistant reads a Rekordbox XML file (Preferences > Library > Rekordbox Library, then Import > Rekordbox). The other exports are unchanged. The XML has been validated by parsing tests in this suite; a manual import into Rekordbox or Engine DJ has not been recorded on the development host.

### Playlists and Playlist Order

An M3U export opens with the `#EXTM3U` header, then one `#EXTINF` line (playing time in seconds and `Artist - Title`) and one path per file. Paths are absolute and use forward slashes on every platform, because some players reject a backslash path. An unknown duration is written as -1 rather than 0.

Files are written in playlist order — album artist, then album, then track number, then filename — not in directory-walk order, so an album does not shuffle. A file with no track number sorts after the numbered files in its album, and a file with no tags at all is still listed by its filename.

### The Camelot Wheel

The Camelot code is a pure mapping from the key the Key Detector already wrote, so nothing extra is analysed:

| Key | Camelot | Key | Camelot |
| --- | --- | --- | --- |
| C | 8B | Am | 8A |
| Ab | 4B | Fm | 4A |
| D | 10B | Bm | 10A |
| Ebm | 2A | F# | 2B |

Both spellings of an enharmonic pair map to the same code (G#/Ab, D#/Eb, A#/Bb), and a file with no key — including one the Key Detector deliberately left untagged — gets an empty code rather than a plausible one.

### Quality Control

The export can also measure each file's audio and add nine QC columns: integrated loudness, loudness range, true peak, sample peak, crest factor, DC offset, phase correlation, clipped samples and dropouts. Ask for them with `--qc`; asking costs a real measurement per file, so nothing is measured unless you ask. The loudness, loudness range and true-peak figures come from the shared Audio Suite probe, the same measurement path as ReplayGain Analyzer and Audio Refinery, so the three tools agree within 0.1 dB for the same file.

The `--qc-json` payload goes one step further and lists each channel's own peak and RMS, in channel order: a 5.1 file whose centre channel is 6 dB quiet shows that per channel instead of as one file-wide figure.

Loudness is weighted by channel role, so a surround figure is not the same measurement as a stereo one: BS.1770 gives the front channels a weight of 1.0, the surrounds 1.41 and the LFE 0. Every QC row therefore carries the `channel_layout` the container declares and the `loudness_weighting` its loudness figure was taken with, in both `--qc-csv` and `--qc-json`, and the pass prints the standard once above the table. A container that declares no layout says so rather than guessing, because a mask-less surround file's channel order is not recorded anywhere the measurement can read.

Two of those figures are worth reading carefully. **Phase correlation** near +1 means the channels are in phase, near -1 means one is inverted; a mono file has no correlation at all and shows blank, because a file with one channel cannot be out of phase with itself. **Crest factor** is peak-to-loudness in dB, not a "dynamic range" figure in the loudness-war sense - a squashed master sits near 6-8 dB and a wide one well above 12, but the number is only comparable between files measured the same way.

A figure that could not be measured is blank, never zero: a file shorter than three seconds has no gated loudness range to report, and a mono file has no phase correlation. A file the measurement refused keeps its row and shows why in the QC table's `qc_error` column, so a QC pass never loses a track because its audio could not be read.

Clipped samples, dropouts and phase correlation are counted from the file's own audio, which is read directly when the audio library can open the container and otherwise decoded by FFmpeg at the file's own sample rate and channel count. So an M4A, WMA or WavPack file reports all three like a WAV does, instead of leaving them blank while its loudness and peak still measured. For a lossy file the figures describe what the decoder outputs, which is what a player feeds to the converter; AAC overshoots slightly around full scale, so a hot master can show a few frames at full scale that the encoder never stored as clipped.

Use `--qc-csv` and `--qc-json` to write the per-file QC table on its own, without an export; both carry the layout and weighting columns. The JSON payload also lists the worst offenders, so a script can name them without re-deriving the order, and `--qc-workers` reads that many files at once. Without it, the pass uses half your CPU cores, capped at 8.

That cap comes from measurement, on album-length material rather than short test
files. On a 405-track, 2.66 GB library the pass measured each track in about **3.1 s
when it ran one at a time and 0.46 s at the default** - roughly seven times faster.
Twice the cap measured no quicker: one run came in 10% faster than the cap and the
next 10% slower, which is noise. Four times the cap took three times as long as the
cap, because past that point the extra threads only queue for the disk. On a 20-core
machine that is about half a second per track, and a few minutes for a 400-track
library rather than the twenty it takes serially. Raise `--qc-workers` only after
measuring a gain on your own machine.

### Choosing Columns

The command line can choose the columns (`--export-columns path,artist,title,camelot,has_art`) and adds the Camelot column with `--camelot`. The CSV export keeps its original columns unless you ask for a set; `--camelot` alone appends one column to that original set rather than replacing it. The M3U and Rekordbox XML exports have no columns to choose, and asking for them, or for `--camelot` or `--qc`, is an error rather than a silently ignored flag.

## Command Line

The registered command is stats. Examples:

python -m audio_suite_shared.cli_app stats <folder>\
python -m audio_suite_shared.cli_app stats <folder> --incremental --json\
python -m audio_suite_shared.cli_app stats <folder> --refresh --export-csv report.csv\
python -m audio_suite_shared.cli_app stats <folder> --completeness --detail bpm\
python -m audio_suite_shared.cli_app stats <folder> --trend --history-limit 24\
python -m audio_suite_shared.cli_app stats <folder> --export-json report.json\
python -m audio_suite_shared.cli_app stats <folder> --export m3u\
python -m audio_suite_shared.cli_app stats <folder> --export csv --export-columns path,artist,title,key,camelot\
python -m audio_suite_shared.cli_app stats <folder> --export html --camelot --export-path report.html\
python -m audio_suite_shared.cli_app stats <folder> --export rekordbox --export-path collection.xml\
python -m audio_suite_shared.cli_app stats <folder> --export csv --qc --qc-workers 4\
python -m audio_suite_shared.cli_app stats <folder> --qc-csv qc.csv --qc-json qc.json

Options include --incremental, --full, --refresh, --export-csv, --export-json, --export m3u|csv|html|rekordbox, --export-path, --export-columns, --camelot, --no-camelot, --qc, --qc-csv, --qc-json, --qc-workers, --completeness, --detail title|artist|album|track_number|year|bpm|key|genre|mood|tempo_marking|album_art|replaygain, --trend, --history-limit, --no-history, and --json. The CLI prints aggregate counts, format breakdown, missing-data percentages, optional completeness, and the recorded trend when asked for it.

With no mode flag the command uses the saved Scan Mode (Incremental Scan when none is saved), where it used to walk the whole library without the cache; `--incremental`, `--refresh` or `--full` overrides that for the run. Omitted `--export-csv` and `--export-json` options also use the saved values, and an omitted `--camelot` uses the saved tick for CSV and HTML exports only, so a saved tick never makes an M3U or Rekordbox XML export fail; `--no-camelot` overrides a saved tick. The launcher accepts the same `--camelot` and `--no-camelot` switches. A given option changes only that run and saves nothing.

--export writes one artefact per run: the M3U playlist, the column-aware CSV, the HTML page, or the Rekordbox XML collection. Without --export-path it is written inside the scanned folder as <folder-name>_library.<ext> (`xml` for Rekordbox), and the written path is reported. The export runs before the --json branch, so --json and --export can be combined.

## Troubleshooting

- **No files found: **Select the correct folder and confirm it contains supported audio files in the directory tree.
- **Charts are unavailable: **Install matplotlib in the active environment with `pip install matplotlib`; Summary, Missing Data, and Completeness do not depend on charts.
- **Counts look stale: **Click Refresh to clear the selected directory's cache and rebuild it from current files.
- **A tag appears missing: **The dashboard only reports existing readable tags; run the relevant analyser or tagger first if the field has not been created.
- **Export is disabled: **Complete a scan before exporting. Empty reports cannot be exported from the GUI.
- **A playlist is in the wrong order: **Order is album artist, album, track number, then filename. A file with a missing or non-numeric track number sorts after its numbered siblings; tagging the track numbers fixes the order.
- **A Camelot column is empty: **The file has no key tag, or the Key Detector found none worth tagging. Run the Key Detector first.
- **An export column is rejected: **Only the documented columns exist. A misspelt name fails with the list rather than producing a file missing the column you asked for.
- **A QC column is empty: **Either `--qc` was not given (nothing is measured without it) or that figure does not exist for the file: a mono file has no phase correlation, a file under three seconds has no loudness range. Check the QC table's `qc_error` column for a file that could not be measured at all.
- **The QC export is slow: **It decodes and measures every file, which the other columns do not. It already reads half your cores at once; set `--qc-workers` explicitly if you want more, and write the table once with `--qc-csv` to read it instead of re-measuring.

## Read-Only Safety

Library Statistics only reads audio metadata and writes reports or cache data. It does not modify audio files or tags. The cache is separate from the library and can be refreshed or cleared for the selected directory.

## Stop, Help and Reports

- **Stop: **Click Stop on the Processing tab. The file in hand finishes and
  keeps its result, the run report is written, and the files not yet started
  are skipped. The report says how many were not started.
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
