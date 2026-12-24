---
title: Tag Editor — User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

The Tag Editor is an interactive grid for common audio metadata fields. It recursively loads supported audio files, displays their tag values in an editable table, and applies validated single-field edits, bulk transformations, and CSV imports to the selected files. When the window opens with a Source Music Directory that already holds files, or after you choose a new folder, a quick read fills the Library Grid in place, without a click and without changing tabs. Beside the nine core fields, the editor lists `disc`, artwork, plain and synced lyrics, custom fields and multi-value cells for the containers that support them. Every live write is recorded as one undoable batch, so an entire apply run can be restored from Undo Tag Edits.

## Quick Start

\1. Launch Tag_Editor.pyw. If the Source Music Directory already holds files (the folder from your last session, or the folder the Master Driver passed), a quick read starts by itself and fills the Library Grid inside Setup.\
2. To use another folder, click Browse & Scan and choose it; the quick read starts again for the new folder. You can also type a folder into Source Music Directory and press Enter.\
3. The first page of tags appears at once and the rest fill the grid in the background. To read the whole folder again and write the scan report, click LOAD & SCAN LIBRARY.\
4. Select one or more file rows.\
5. Choose a field, type a value, and click Apply to Selection.\
6. Keep the Mode at Dry Run to preview changes, or choose Live Update to write tags.\
7. Use Export CSV... / Import CSV... to work on the grid in a spreadsheet.\
8. After an apply run opens Results, click Back to Setup to return to the grid.

## The Window

![The Setup tab: the folder to scan, the run mode and the tag-editing options](images/setup.png)

The editor is a three-tab window, like the rest of the suite.

| Tab | What it shows |
| --- | --- |
| 1. Setup | The Run Controls strip (source folder, Browse & Scan, Mode, Auto Start, Auto End), the single-field and bulk edit controls, the CSV buttons, the Library Grid tag panel with its own scroll area and status line, Stop, and LOAD & SCAN LIBRARY. |
| 2. Processing | The progress strip for the run in progress: progress bar, Processed / Skipped / Errors counters, the per-file line list and Stop. You can click away from this tab at any time. |
| 3. Results | The latest run's summary and total time, the report line, and the View Log, Open Folder, Undo This Run, Report Folder... and Back to Setup controls. |

All three tabs stay clickable at every moment, even while a scan runs. The window never switches to Setup by itself, and a scan never takes you to Processing or Results: a full scan fills the grid in place and refreshes the Results summary in the background. A finished apply run still opens Results, where **Back to Setup** returns you to the grid when you click it.

The **Run Controls** strip is the suite's standard one:

- **Source Music Directory** is the folder every run reads. Browse & Scan opens the suite's folder dialog at the current folder and remembers the choice for the next launch. Choosing a new folder starts a quick read at once; typing a folder into the box and pressing Enter, or moving focus away, does the same.
- **Mode** is Dry Run or Live Update. It applies to every apply run (Apply to Selection, Apply Bulk, Import CSV), never to a read or scan.
- **Auto Start** and **Auto End** are honoured when the Master Driver passes them; **Clear Logs** and **Parallel** are shown as the driver set them and are executed by the driver.
- The quick read fills the Library Grid inside Setup with no click and writes no report. It reads the tags in pages, so the first rows appear at once and a very large folder does not freeze the window. Its status line says `Reading tags... 25 of 200 files`, then `Loaded 200 audio file(s)`, `Reading stopped after 40 file(s).` or `No audio files found in this folder.`
- **LOAD & SCAN LIBRARY** at the bottom of the tab runs the full scan of the folder in the background. The tag table fills in the Library Grid panel inside Setup, the file list stays where it is, the screen does not move, and the scan report is written. **Stop** ends the quick read or the full scan after the file being read, so no file is left half-read, and it also ends the progress strip.
- **Stop** sits in Setup beside the start button and at the bottom of the Processing strip. Both Stop buttons stop the quick read, the full scan and an apply run.

## Supported File Formats

The Tag Editor uses the AudioSuite shared tag handlers and supports the suite's canonical audio extensions:

| Format | Extensions | Tag Convention |
| --- | --- | --- |
| MP3 | .mp3 | ID3v2 |
| FLAC | .flac | Vorbis comments |
| Ogg Vorbis | .ogg | Vorbis comments |
| Opus | .opus | Vorbis comments |
| Ogg Speex | .spx | Vorbis comments |
| MPEG-4 Audio | .m4a, .mp4 | iTunes atoms |
| WAV | .wav | Embedded ID3v2 |
| AIFF | .aiff, .aif | Embedded ID3v2 |
| WavPack | .wv | APEv2 |
| Monkey's Audio | .ape | APEv2 |
| Musepack | .mpc | APEv2 |
| DSD | .dsf | Embedded ID3v2 |
| WMA | .wma | ASF attributes |
| AAC | .aac | No handler - listed, read as an error |

WMA files use the shared ASF handler: the editable fields map to `Title`, `Author`, `WM/AlbumTitle`, `WM/AlbumArtist`, `WM/TrackNumber`, `WM/PartOfSet`, `WM/Year`, `WM/Genre` and `Description`, and custom attributes, artwork (`WM/Picture`), lyrics, multi-value attributes and key-rule fields are supported through the same handler. AAC is listed by the load walk because the shared format list contains it, but the suite's tag layer has no ADTS handler, so an AAC file appears with a read error instead of a row of editable values.

## Editable Fields

The Tag Editor's field list includes the nine core fields shared by the suite (Title, Artist, Album, Album Artist, Track, Disc, Year, Genre and Comment), plus Artwork, Plain Lyrics, Synced Lyrics and any number of `custom:NAME` fields. The shared nine-field list used by the other tools is unchanged; bulk operations in the Tag Editor use those core fields only.

| Field | Validation | Clear Behaviour |
| --- | --- | --- |
| Title | Free-form text up to 4096 characters; space-pipe-space separates multiple values | Removes the title tag or list |
| Artist | Free-form text up to 4096 characters; space-pipe-space separates multiple values | Removes the artist tag or list |
| Album | Free-form text up to 4096 characters; space-pipe-space separates multiple values | Removes the album tag or list |
| Album Artist | Free-form text up to 4096 characters; space-pipe-space separates multiple values | Removes the album-artist tag or list |
| Track | 'N' or 'N/M', numbers 1–9999 | Removes the track tag |
| Disc | Free-form text | Removes the disc tag |
| Year | Four-digit year or ISO date | Removes the year/date tag |
| Genre | Free-form text up to 4096 characters; space-pipe-space separates multiple values | Removes the genre tag or list |
| Comment | Multiline text up to 4096 characters | Removes the comment tag |
| Artwork | JPEG image file path or `data:image/...;base64,...` URI | Removes the embedded picture |
| Plain Lyrics | Multiline text up to 4096 characters | Removes plain lyrics without changing synced lyrics |
| Synced Lyrics | Valid LRC text up to 4096 characters (timestamped lines) | Removes synced lyrics without changing plain lyrics |
| custom:NAME | Text up to 4096 characters; NAME starts with a letter, digit or underscore and uses letters, digits, spaces, underscores, dots or dashes (up to 128 characters) | Removes that custom field |

## Extended Fields, Multi-Value, Lyrics and Artwork

The Field combobox can be typed into: choose one of the listed fields or type `custom:NAME` directly to read, write or clear a freeform field. Discovered custom fields appear in the grid's **Custom Fields** column and in CSV exports, and you can also select one by typing its `custom:NAME` key in the Field box. Custom field names are case-insensitive and are shown in upper case (`custom:MY_FIELD`), so the key is the same on every container.

**Multi-value editing.** Title, Artist, Album, Album Artist and Genre accept a list in one cell. Separate the values with ` | ` (space, vertical bar, space). A literal vertical bar inside one value is written `\|` and a literal backslash is written `\\`. A plain value with no separator is stored as a single value exactly as typed, so an existing genre such as `Rock; Pop` stays one value. Multiple values are stored in each container's native form: ID3v2.4 null-separated text frames (MP3 and the ID3-based WAV/AIFF/DSF containers are upgraded automatically), Vorbis comment lists (FLAC, Ogg Vorbis, Opus, Speex), multiple MP4 data atoms, NUL-separated APEv2 items, and repeated WMA/ASF attributes.

**Artwork.** Choose Artwork in the Field box and put either a JPEG file path or a `data:image/jpeg;base64,...` data URI in Value. Clear field removes the picture. The grid shows a short summary such as `Embedded (image/jpeg)` instead of the full data URI, and selecting the row loads the data URI into Value. CSV exports write the data URI; CSV imports accept a data URI or a JPEG path inside the loaded library folder. Only JPEG bytes can be written by the editor; a PNG cover embedded by another program is read into the grid, but replacing it requires JPEG input.

**Lyrics.** Plain Lyrics and Synced Lyrics are independent slots: clearing or writing one leaves the other untouched. Synced Lyrics must be valid LRC with timestamped lines. MP3, WAV, AIFF, DSF, FLAC, Ogg Vorbis, Opus, Speex, WavPack, Monkey's Audio, Musepack and WMA support both slots; M4A/MP4 supports plain lyrics only and reports synced lyrics as not available.

**Custom fields.** Every supported container can carry custom fields. The Metadata Scrubber and the shared handler API use the same names: ID3 TXXX descriptions, Vorbis comments, iTunes freeform atoms, APEv2 items and ASF attributes. A custom field value is validated as text up to 4096 characters; Clear field removes the matching field.

## Using the Grid

The Library Grid is the tag panel at the bottom of the Setup tab. Its status line above the table reports the read state. The table has its own vertical and horizontal scroll bars and a fixed row height, so a large library scrolls inside the panel and the window stays inside the screen rather than growing past it. The File column shows each filename; the remaining columns show the current values for the nine core fields, plus Artwork, Plain Lyrics, Synced Lyrics and a Custom Fields summary. Rows can be selected individually or with the keyboard and mouse (Ctrl and Shift work as usual). Selecting one row loads its current value into the edit form (for a custom field, type its `custom:NAME` key first).

Apply to Selection sends the same field edit to every highlighted file. Files whose current value already matches the requested value are reported as unchanged and are not rewritten.

Every apply run — Apply to Selection, Apply Bulk and Import CSV — runs in the background. Setup, Processing and Results stay clickable while it runs; when it finishes, the window opens the **Results** tab with the batch totals: how many files were in the batch, how many changed, how many already matched, and how many failed. Click **Back to Setup** there to return to the grid, which keeps the values the run wrote, so the next edit works from the current state.

## Bulk Operations

![The Processing tab during a bulk run: the progress bar and a status line per finished file](images/processing.png)

The Bulk Operations panel applies a transformation to every selected row in one undoable apply run.

| Operation | Effect |
| --- | --- |
| Set Blank | Stores an empty string in the selected field without removing the tag. |
| Clear Field | Removes the selected field from each highlighted file. |
| Swap Fields | Exchanges the selected field with the second field on every row. |
| Case Convert | Converts the selected field to Title Case, Upper Case, or Lower Case. |
| Normalize Slashes (TXXX Rule) | Replaces bare '/' separators with '; ' while preserving ' / ', matching the Tag Field Updater rule. |

Swap Fields uses both field selectors and ignores rows where the two values are already equal. Normalize Slashes is limited to text fields so track totals and dates cannot be corrupted. Bulk operations stay on the nine core fields; edits to Artwork, Lyrics, Synced Lyrics and custom fields use Apply to Selection, Copy Fields, Templates or CSV import.

## Copy Fields and Templates

**Copy Fields…** copies tag values from a reference track onto the rows you have
selected: choose the reference file, give the fields (comma-separated, e.g.
`title,artist,album,album_artist` or
`disc,artwork,lyrics,synced_lyrics,custom:MY_FIELD`), then run it as a dry run
to see each field's before and after value. Multi-value cells copy in the same
` | ` syntax. Fields that already match are listed as unchanged, and fields the
reference file does not carry are left alone and named in the status line. A
field the reference container cannot carry (for example synced lyrics on M4A)
is reported as not available. **Templates…** stores the selected row's values
under a name in your suite preferences; type a saved template's name to apply
it, or `save:<name>` to store the current selection instead. Every apply is one
undo batch, so **Undo** reverts the whole run.

From the command line: `audiosuite tag-edit TARGET --copy-from REFERENCE
--fields title,artist,album`, where `TARGET` is a file or a folder (the folder is
walked for tag-writable files). Add `--dry` for the diff without writing.

## CSV Import and Export

Import CSV... applies a batch of per-file edits to the loaded library. The CSV needs a file column (file, filename, or path) plus one column per editable field. Column headers may use the field key (`disc`, `artwork`, `lyrics`, `synced_lyrics`, `custom:MY_FIELD`, `album_artist`) or the display label (Album Artist). Export CSV... always writes the extended columns in the order Title, Artist, Album, Album Artist, Track, Disc, Year, Genre, Comment, Artwork, Plain Lyrics, Synced Lyrics, and appends one sorted `custom:NAME` column for every custom field found in the loaded rows. The exported layout begins:

| file | title | album_artist | disc | year | custom:MY_FIELD |
| --- | --- | --- | --- | --- | --- |
| Artist/01 - One.mp3 | One | Various | 1/2 | 1999 | value |
| Artist/02 - Two.mp3 | Two | Various | 1/2 | 1999 | |

Multi-value cells use ` | ` and the same backslash escaping as the editor. Artwork cells hold the full `data:image/...;base64,...` URI; an import cell may also name a JPEG file inside the loaded library folder. File values may be absolute or relative to the loaded library folder, so a spreadsheet exported by Export CSV... can be edited and re-imported directly. Export CSV... writes the loaded grid as UTF-8 CSV with one row per file, using an empty cell for a tag that is not set.

Every file value must point inside the loaded library folder. A value that climbs out with a parent-directory reference (..), names a folder elsewhere on the machine, or uses a drive-relative path is reported as an error for that row and skipped, so a pasted spreadsheet can never retag files outside the folder you loaded. Import CSV... also refuses to run until a library folder is selected, because that folder is what file values are resolved against.

Empty cells mean leave unchanged, so re-importing an exported grid never clears a tag. Unrecognised columns are ignored; the Results tab names them under **Ignored columns**. Rows naming a missing or unsupported file, and cells that fail validation, are reported per row and do not stop the remaining rows from applying. Import reads the strip's Mode and records one undo batch for the whole file.

## Online Metadata Lookup

**Lookup...** on the Setup tab opens the Metadata Lookup panel for the selected row. The panel prefills Artist, Title, Album and Year from the file's tags, lets you edit the query and choose **Both**, **MusicBrainz** or **Discogs**, and lists the release candidates with source, confidence, artist, album, year, track count and formats. MusicBrainz works without an account. Discogs needs a free API token: click **Discogs token...** to open the shared Discogs token window, or choose **Both** or **Discogs** and click Search; with no token stored, that window opens first and the search starts after you save. Choose **MusicBrainz** to search without a token. The token is stored encrypted in the suite configuration; you can also set the `DISCOGS_TOKEN` environment variable instead, and while it is set it takes priority. The token is never shown again, logged or written to a report. The CD Ripper opens the same token window, so use whichever program needs the token first.

Select a candidate to see the file's current value beside each proposed field. Title is proposed only when a provider returns a track-level title, so a release search never replaces a track title with the album name. Tick the fields to apply and click **Apply to Selected Rows**. The write goes through the normal apply path: Dry Run reports the comparison without writing, Live Update writes inside one tag_editor undo batch, and **Undo** or Undo_Tag_Edits.pyw restores the original tags. Offline, rate-limited (HTTP 429), bad-token and no-result outcomes are reported by name and never close the window or lose the query.

From the command line, `audiosuite tag-edit PATH --lookup both` lists the candidates and the current-to-proposed fields; add `--candidate N` (with optional `--fields artist,album,year`) to apply one, and `--dry` to preview without writing. `--query TEXT` overrides the tag-based query. Listing only never writes. `--json` reports the run in the standard tag-edit payload.

## Dry Run and Live Update

**Mode** on the Run Controls strip selects Dry Run or Live Update, and Dry Run is the default. A dry run reads current values and reports the proposed old/new comparison without writing any tag. Choose Live Update to write changes; the strip is the only place that decides, and every apply run reads it when it starts. When launched from the Master Driver, the driver's utility mode selection sets the strip's initial value.

## Run Reports

![The Results tab after a finished run: totals, elapsed time, the report line, and the View Log, Open Folder, Undo This Run, Report Folder... and Back to Setup controls](images/results.png)

Each full scan and each apply run writes a report into the folder it read, in the same form the suite's other tools use: a header naming the run (and, for an apply run, its mode), one line per file (or per edit), and a SUMMARY block. The report is plain text and View Log on the Results tab opens it. A quick read writes no report and leaves the last report line and View Log target alone.

A full scan fills the grid in Setup and leaves you on the tab you are on; its summary and `Run Complete!` heading appear on Results without taking you there. An apply run opens Results with `Apply Complete!` (Dry Run) or `Tags Written!` (Live Update). The Results tab's **Back to Setup** button returns you to the Setup tab only when you click it.

| Run | Report file |
| --- | --- |
| LOAD & SCAN LIBRARY | tag_editor_scan_log.txt |
| Apply run, Mode = Dry Run | tag_editor_dry_run_log.txt |
| Apply run, Mode = Live Update | tag_editor_sync_log.txt |

A load walk lists what it read, one `[READ]` line per audio file with the tag values it found, and an `[ERROR]` line for a file whose tags could not be read. An apply run lists `[WOULD WRITE]` (dry run) or `[WRITTEN]` per changed field with its old and new value, `[UNCHANGED]` where the value already matched, and `[FAILED]` with the reason where a write was refused. CSV rows that could not be planned are listed as `[SKIPPED]` lines.

View Log opens the report of the most recent run. The diagnostic log for the program itself is `logs/tag_editor.log`; it records the same run at a lower level of detail and is not what View Log opens.

## Undo

Every live Apply to Selection, Apply Bulk, or Import CSV run creates one tag_editor undo batch. Open Undo_Tag_Edits.pyw and revert that batch to restore every file changed by the run. Files that had no tags before the run are restored to their tagless state.

## Command Line

The headless command edits one field in one audio file, or imports a CSV of per-file edits for a library directory. It defaults to live mode; add --dry to preview the change without writing.

audiosuite tag-edit PATH --field title --value "New Title"

audiosuite tag-edit PATH --field comment --clear --dry

audiosuite tag-edit /Music --csv /Music/edits.csv --dry

`--field` accepts any editor field key or label, including `disc`, `artwork`, `lyrics`, `synced_lyrics` and `custom:NAME`; artwork takes a JPEG path or data URI, lyrics take text, and multi-value fields take the ` | ` syntax. With --csv, PATH is the library directory used to resolve relative file values, and it is also the boundary those values may not escape; --field, --value, and --clear cannot be combined with it. Use --json for machine-readable output, including the parsed row count, planned edits, per-row errors, and ignored columns. The command exits with a nonzero status when validation, a row, or a tag write fails.

`--lookup {musicbrainz,discogs,both}` searches the online providers for one file instead of editing a field. Without `--candidate` it only lists candidates and their proposed fields; `--candidate N` applies the Nth candidate (all proposed fields, or the comma-separated `--fields` list), `--query TEXT` replaces the prefilled query, and `--dry` previews without writing. `--lookup` cannot be combined with `--field`, `--value`, `--clear`, `--csv` or `--copy-from`.

## Master Driver

The Tag Editor card appears on the Utilities tab. Selecting the card and starting the selected utility opens the editor with the driver's music directory preloaded, and the Run Controls strip is locked to what the driver passed so a batch cannot be rewritten mid-run. The driver's Dry Run / Live Update mode sets the Mode value. If the driver passes a folder without **Auto Start**, a quick read fills the grid as the window opens; with **Auto Start** on, the full scan starts by itself after the window opens instead. With **Auto End** on the window closes when that run finishes. Clear Logs and Parallel remain driver-owned controls.

## Stop, Help and Reports

- **Stop: **Click Stop on the Setup tab or the Processing strip. It ends the
  quick read, the full scan or an apply run after the file in hand, and it
  also ends the progress strip. The file in hand finishes and keeps its
  result, the run report is written for a scan or apply run, and the files not
  yet started are skipped. A stopped quick read says how many rows it loaded
  in the Library Grid status line; the apply report says how many were not
  started.
- **Back to Setup: **The Results tab has this button. Click it to return to
  the Setup tab; nothing moves you there by itself.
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
