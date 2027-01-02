---
title: Tag Editor — User Guide
version: auto
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

The Tag Editor is an interactive grid for common audio metadata fields. It recursively loads supported audio files, displays their tag values in an editable table, and applies validated tag changes to the selected files: a single-field edit, a bulk transformation, Copy fields, a saved template, a CSV import or an online Lookup. Every tag-changing action is a tick box; nothing is written until you click **EXECUTE TAG REQUESTS**, which runs all ticked requests as one apply batch. With no request ticked, the same button runs the full library scan. When the window opens with a Source Music Directory that already holds files, or after you choose a new folder, a quick read fills the Library Grid in place, without a click and without changing tabs. Beside the nine core fields, the editor lists `disc`, artwork, plain and synced lyrics, custom fields and multi-value cells for the containers that support them, and shows a read-only ReplayGain gain summary for the file's track and album gains (Opus R128 gains are converted to ReplayGain dB values). Every live write is recorded as one undoable batch, so an entire apply run can be restored from Undo Tag Edits.

## Quick Start

\1. Launch Tag_Editor.pyw. If the Source Music Directory already holds files (the folder from your last session, or the folder the Master Driver passed), a quick read starts by itself and fills the Library Grid inside Setup.\
2. To use another folder, click Browse & Scan and choose it; the quick read starts again for the new folder. You can also type a folder into Source Music Directory and press Enter.\
3. The first page of tags appears at once and the rest fill the grid in the background.\
4. Select one or more file rows.\
5. Tick the tag requests you want: Apply single field edit, Apply bulk operation, Copy fields, Apply template, Import CSV or Lookup. When a request asks for a reference file, CSV file, template name or lookup fields, choose them then; nothing is written yet. Untick a box to drop its request.\
6. Keep the Mode at Dry Run to preview changes, or choose Live Update to write tags.\
7. Click EXECUTE TAG REQUESTS. All ticked requests run together as one apply batch. With no request ticked, the button runs the full library scan and writes the scan report.\
8. Use Export CSV... to export the grid, or tick Import CSV to apply a spreadsheet of edits.\
9. After an apply run opens Results, click Back to Setup to return to the grid.

## The Window

![The Setup tab: the folder to scan, the run mode, the tag-request tick boxes and the loaded Library Grid](images/setup.png)

The editor is a three-tab window, like the rest of the suite.

| Tab | What it shows |
| --- | --- |
| 1. Setup | The Run Controls strip (source folder, Browse & Scan, Mode, Auto Start, Auto End), the single-field and bulk edit controls, the tag-request tick boxes, the request summary line, Export CSV..., the Library Grid tag panel with its own scroll area and status line, Stop, and EXECUTE TAG REQUESTS. |
| 2. Processing | The progress strip for the run in progress: progress bar, Processed / Skipped / Errors counters, the per-file line list and Stop. You can click away from this tab at any time. |
| 3. Results | The latest run's summary and total time, the report line, and the View Log, Open Folder, Undo This Run, Report Folder... and Back to Setup controls. |

All three tabs stay clickable at every moment, even while a scan runs. The window never switches to Setup by itself, and a scan never takes you to Processing or Results: a full scan fills the grid in place and refreshes the Results summary in the background. A finished apply run still opens Results, where **Back to Setup** returns you to the grid when you click it.

The **Run Controls** strip is the suite's standard one:

- **Source Music Directory** is the folder every run reads. Browse & Scan opens the suite's folder dialog at the current folder and remembers the choice for the next launch. Choosing a new folder starts a quick read at once; typing a folder into the box and pressing Enter, or moving focus away, does the same.
- **Mode** is Dry Run or Live Update. It applies to every apply run started by EXECUTE TAG REQUESTS (Apply single field edit, Apply bulk operation, Copy fields, Apply template, Import CSV and Lookup), never to a read or scan.
- **Auto Start** and **Auto End** are honoured when the Master Driver passes them; **Clear Logs** and **Parallel** are shown as the driver set them and are executed by the driver.
- The quick read fills the Library Grid inside Setup with no click and writes no report. It reads the tags in pages, so the first rows appear at once and a very large folder does not freeze the window. Its status line says `Reading tags... 25 of 200 files`, then `Loaded 200 audio file(s)`, `Reading stopped after 40 file(s).` or `No audio files found in this folder.`
- **EXECUTE TAG REQUESTS** at the bottom of the tab runs every ticked tag request as one apply run in the background. With no tag request ticked, it runs the full scan of the folder in the background: the tag table fills in the Library Grid panel inside Setup, the file list stays where it is, the screen does not move, and the scan report is written. The summary line above the Library Grid names the ticked requests, or says `No tag requests ticked — EXECUTE runs a full scan.` **Stop** ends the quick read, the full scan or an apply run after the file being read, so no file is left half-read, and it also ends the progress strip.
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

The Field combobox can be typed into: choose one of the listed fields or type `custom:NAME` directly to read, write or clear a freeform field. Discovered custom fields appear in the grid's **Custom Fields** column and in CSV exports, and you can also select one by typing its `custom:NAME` key in the Field box. ReplayGain gain comments stay visible there as raw custom fields while the read-only **ReplayGain** column shows the decoded track and album gain summary. Custom field names are case-insensitive and are shown in upper case (`custom:MY_FIELD`), so the key is the same on every container.

**Multi-value editing.** Title, Artist, Album, Album Artist and Genre accept a list in one cell. Separate the values with ` | ` (space, vertical bar, space). A literal vertical bar inside one value is written `\|` and a literal backslash is written `\\`. A plain value with no separator is stored as a single value exactly as typed, so an existing genre such as `Rock; Pop` stays one value. Multiple values are stored in each container's native form: ID3v2.4 null-separated text frames (MP3 and the ID3-based WAV/AIFF/DSF containers are upgraded automatically), Vorbis comment lists (FLAC, Ogg Vorbis, Opus, Speex), multiple MP4 data atoms, NUL-separated APEv2 items, and repeated WMA/ASF attributes.

**Artwork.** Choose Artwork in the Field box and put either a JPEG file path or a `data:image/jpeg;base64,...` data URI in Value. Clear field removes the picture. The grid shows a short summary such as `Embedded (image/jpeg)` instead of the full data URI, and selecting the row loads the data URI into Value. CSV exports write the data URI; CSV imports accept a data URI or a JPEG path inside the loaded library folder. Only JPEG bytes can be written by the editor; a PNG cover embedded by another program is read into the grid, but replacing it requires JPEG input.

**Lyrics.** Plain Lyrics and Synced Lyrics are independent slots: clearing or writing one leaves the other untouched. Synced Lyrics must be valid LRC with timestamped lines. MP3, WAV, AIFF, DSF, FLAC, Ogg Vorbis, Opus, Speex, WavPack, Monkey's Audio, Musepack and WMA support both slots; M4A/MP4 supports plain lyrics only and reports synced lyrics as not available.

**Custom fields.** Every supported container can carry custom fields. The Metadata Scrubber and the shared handler API use the same names: ID3 TXXX descriptions, Vorbis comments, iTunes freeform atoms, APEv2 items and ASF attributes. A custom field value is validated as text up to 4096 characters; Clear field removes the matching field.

## Using the Grid

The Library Grid is the tag panel at the bottom of the Setup tab. Its status line above the table reports the read state. The table has its own vertical and horizontal scroll bars and a fixed row height, so a large library scrolls inside the panel and the window stays inside the screen rather than growing past it. The File column shows each filename; the remaining columns show the current values for the nine core fields, plus Artwork, Plain Lyrics, Synced Lyrics, a read-only **ReplayGain** summary and a Custom Fields summary. The ReplayGain column shows `Track` and `Album` gains such as `Track +2.34 dB; Album -1.50 dB`; for Opus files it converts R128_TRACK_GAIN and R128_ALBUM_GAIN to ReplayGain dB values and falls back to older REPLAYGAIN gain comments when R128 gains are absent. The ReplayGain column is display-only; edit a ReplayGain or R128 comment through Field by typing its `custom:NAME` key. Rows can be selected individually or with the keyboard and mouse (Ctrl and Shift work as usual). Selecting one row loads its current value into the edit form (for a custom field, type its `custom:NAME` key first).

To prepare a single-field edit, select one or more rows, choose a field, type a value, and tick Apply single field edit. Files whose current value already matches the requested value are reported as unchanged and are not rewritten.

## Tag Requests

Every action that changes tags is a tick box on the Setup tab. All six start unticked, and ticking one prepares a request only: no file is changed until you click EXECUTE TAG REQUESTS.

| Tick box | What the request does | Choice when you tick it |
| --- | --- | --- |
| Apply single field edit | Sets or clears the chosen Field to Value on every highlighted row. | None; it uses Field, Clear field and Value. |
| Apply bulk operation | Runs the chosen bulk operation on every highlighted row. | None; it uses the Bulk Operations selectors. |
| Copy fields | Copies the chosen fields from a reference track onto every highlighted row. | Choose the reference file, then type the fields to copy. |
| Apply template | Applies a saved template's editable fields to every highlighted row. | Type a saved template name; `save:<name>` saves the selected row as a template and leaves the box unticked. |
| Import CSV | Applies per-file edits from a CSV file. | Choose the CSV file. |
| Lookup | Applies fields from a metadata lookup candidate. | Open the Lookup panel, add fields and click Add to Tag Requests. |

When you tick a box that needs a choice, the window asks for it at once and remembers it for the request; cancelling the choice leaves the box unticked. The summary line above the Library Grid names each ticked request and its choice, and returns to `No tag requests ticked — EXECUTE runs a full scan.` when you untick every box. Untick a box to drop its request.

Click **EXECUTE TAG REQUESTS** to run every ticked request as one apply batch. Apply single field edit, Apply bulk operation, Copy fields, Apply template and Lookup use the rows highlighted at the moment you click; Import CSV maps each file from the CSV's own file column. Requests run in the order the boxes appear on the Setup tab: Apply single field edit, Apply bulk operation, Copy fields, Apply template, Import CSV, then Lookup. When two requests change the same field, the later request in that order sets the final value. This keeps the Tag Editor in line with the rest of the suite: prepare the requests, then run them together. If the batch has no changes to make, for example a bulk operation where every selected row already matches, the status line says so and no run starts.

Every apply run runs in the background. Setup, Processing and Results stay clickable while it runs; when it finishes, the window opens the **Results** tab with the batch totals: how many files were in the batch, how many changed, how many already matched, and how many failed. Click **Back to Setup** there to return to the grid, which keeps the values the run wrote, so the next request works from the current state.

## Bulk Operations

![The Processing tab during a bulk run: the progress bar and a status line per finished file](images/processing.png)

Tick **Apply bulk operation** to prepare a transformation for every selected row; it runs when you click EXECUTE TAG REQUESTS, in the same one undoable apply run as any other ticked requests.

| Operation | Effect |
| --- | --- |
| Set Blank | Stores an empty string in the selected field without removing the tag. |
| Clear Field | Removes the selected field from each highlighted file. |
| Swap Fields | Exchanges the selected field with the second field on every row. |
| Case Convert | Converts the selected field to Title Case, Upper Case, or Lower Case. |
| Normalize Slashes (TXXX Rule) | Replaces bare '/' separators with '; ' while preserving ' / ', matching the Tag Field Updater rule. |

Swap Fields uses both field selectors and ignores rows where the two values are already equal. Normalize Slashes is limited to text fields so track totals and dates cannot be corrupted. Bulk operations stay on the nine core fields; edits to Artwork, Lyrics, Synced Lyrics and custom fields use Apply single field edit, Copy fields, Apply template or Import CSV.

## Copy Fields and Templates

Tick **Copy fields** to copy tag values from a reference track onto the rows you
have selected. The window asks for the reference file, then for the fields
(comma-separated, e.g. `title,artist,album,album_artist` or
`disc,artwork,lyrics,synced_lyrics,custom:MY_FIELD`). The request keeps the
reference values it read; nothing is written until you click EXECUTE TAG
REQUESTS. Run it as a dry run to see each field's before and after value.
Multi-value cells copy in the same ` | ` syntax. Fields that already match are
listed as unchanged, fields the reference file does not carry are left alone
and named as Fields not in reference in the Results summary, and a field the
reference container cannot carry (for example synced lyrics on M4A) is reported
as not available. Copy fields applies to the rows highlighted when you click
EXECUTE TAG REQUESTS.

Tick **Apply template** to apply a saved template. The window lists the saved
names: type a saved template's name to add it to the tag requests, or
`save:<name>` to store the selected row's values under that name in your suite
preferences instead. Saving a template does not change audio files and leaves
the box unticked. A queued template applies its editable fields to the rows
highlighted when you click EXECUTE TAG REQUESTS. Every apply is one undo batch,
so **Undo** or Undo_Tag_Edits.pyw reverts the whole run.

From the command line: `audiosuite tag-edit TARGET --copy-from REFERENCE
--fields title,artist,album`, where `TARGET` is a file or a folder (the folder is
walked for tag-writable files). Add `--dry` for the diff without writing.

## CSV Import and Export

Tick **Import CSV** and choose a CSV file to prepare a batch of per-file edits for the loaded library. Nothing is written until you click EXECUTE TAG REQUESTS. The CSV needs a file column (file, filename, or path) plus one column per editable field. Column headers may use the field key (`disc`, `artwork`, `lyrics`, `synced_lyrics`, `custom:MY_FIELD`, `album_artist`) or the display label (Album Artist). Export CSV... is an immediate button and does not change tags: it writes the extended columns in the order Title, Artist, Album, Album Artist, Track, Disc, Year, Genre, Comment, Artwork, Plain Lyrics, Synced Lyrics, and appends one sorted `custom:NAME` column for every custom field found in the loaded rows. The exported layout begins:

| file | title | album_artist | disc | year | custom:MY_FIELD |
| --- | --- | --- | --- | --- | --- |
| Artist/01 - One.mp3 | One | Various | 1/2 | 1999 | value |
| Artist/02 - Two.mp3 | Two | Various | 1/2 | 1999 | |

Multi-value cells use ` | ` and the same backslash escaping as the editor. Artwork cells hold the full `data:image/...;base64,...` URI; an import cell may also name a JPEG file inside the loaded library folder. File values may be absolute or relative to the loaded library folder, so a spreadsheet exported by Export CSV... can be edited and re-imported directly. Export CSV... writes the loaded grid as UTF-8 CSV with one row per file, using an empty cell for a tag that is not set.

Every file value must point inside the loaded library folder. A value that climbs out with a parent-directory reference (..), names a folder elsewhere on the machine, or uses a drive-relative path is reported as an error for that row and skipped, so a pasted spreadsheet can never retag files outside the folder you loaded. The Import CSV request is refused until a library folder is selected, because that folder is what file values are resolved against.

Empty cells mean leave unchanged, so re-importing an exported grid never clears a tag. Unrecognised columns are ignored; the Results tab names them under **Ignored columns**. Rows naming a missing or unsupported file, and cells that fail validation, are reported per row and do not stop the remaining rows from applying. The apply run reads the strip's Mode and records one undo batch for the whole batch.

## Online Metadata Lookup

Tick **Lookup** on the Setup tab to open the Metadata Lookup panel for the selected row. The panel prefills Artist, Title, Album and Year from the file's tags, lets you edit the query and choose **Both**, **MusicBrainz** or **Discogs**, and lists the release candidates with source, confidence, artist, album, year, track count and formats. MusicBrainz works without an account. Discogs needs a free API token: click **Discogs token...** to open the shared Discogs token window, or choose **Both** or **Discogs** and click Search; with no token stored, that window opens first and the search starts after you save. Choose **MusicBrainz** to search without a token. The token is stored encrypted in the suite configuration; you can also set the `DISCOGS_TOKEN` environment variable instead, and while it is set it takes priority. The token is never shown again, logged or written to a report. The CD Ripper opens the same token window, so use whichever program needs the token first.

Select a candidate to see the file's current value beside each proposed field. Title is proposed only when a provider returns a track-level title, so a release search never replaces a track title with the album name. Tick the fields to apply and click **Add to Tag Requests**. The panel closes, the Lookup box stays ticked, and the request summary names the provider and candidate; nothing is written yet. Click EXECUTE TAG REQUESTS to apply the stored fields to the rows highlighted at that moment through the normal apply path: Dry Run reports the comparison without writing, Live Update writes inside one tag_editor undo batch, and **Undo** or Undo_Tag_Edits.pyw restores the original tags. Closing the panel without adding fields unticks Lookup and keeps no request. Offline, rate-limited (HTTP 429), bad-token and no-result outcomes are reported by name and never close the window or lose the query.

From the command line, `audiosuite tag-edit PATH --lookup both` lists the candidates and the current-to-proposed fields; add `--candidate N` (with optional `--fields artist,album,year`) to apply one, and `--dry` to preview without writing. `--query TEXT` overrides the tag-based query. Listing only never writes. `--json` reports the run in the standard tag-edit payload.

## Dry Run and Live Update

**Mode** on the Run Controls strip selects Dry Run or Live Update, and Dry Run is the default. A dry run reads current values and reports the proposed old/new comparison without writing any tag. Choose Live Update to write changes; the strip is the only place that decides, and every apply run started by EXECUTE TAG REQUESTS reads it when it starts. When launched from the Master Driver, the driver's utility mode selection sets the strip's initial value.

## Run Reports

![The Results tab after a finished run: totals, elapsed time, the report line, and the View Log, Open Folder, Undo This Run, Report Folder... and Back to Setup controls](images/results.png)

Each full scan and each apply run writes a report into the folder it read, in the same form the suite's other tools use: a header naming the run (and, for an apply run, its mode), one line per file (or per edit), and a SUMMARY block. The report is plain text and View Log on the Results tab opens it. A quick read writes no report and leaves the last report line and View Log target alone.

A full scan fills the grid in Setup and leaves you on the tab you are on; its summary and `Run Complete!` heading appear on Results without taking you there. An apply run — one ticked request or several — opens Results with `Apply Complete!` (Dry Run) or `Tags Written!` (Live Update). The Results tab's **Back to Setup** button returns you to the Setup tab only when you click it.

| Run | Report file |
| --- | --- |
| EXECUTE TAG REQUESTS (no tag request ticked) | tag_editor_scan_log.txt |
| EXECUTE TAG REQUESTS (one or more ticked requests), Mode = Dry Run | tag_editor_dry_run_log.txt |
| EXECUTE TAG REQUESTS (one or more ticked requests), Mode = Live Update | tag_editor_sync_log.txt |

A full scan lists what it read, one `[READ]` line per audio file with the tag values it found, and an `[ERROR]` line for a file whose tags could not be read. An apply run lists `[WOULD WRITE]` (dry run) or `[WRITTEN]` per changed field with its old and new value, `[UNCHANGED]` where the value already matched, and `[FAILED]` with the reason where a write was refused. CSV rows that could not be planned are listed as `[SKIPPED]` lines.

View Log opens the report of the most recent run. The diagnostic log for the program itself is `logs/tag_editor.log`; it records the same run at a lower level of detail and is not what View Log opens.

## Undo

Every live apply run — one ticked request or several combined by EXECUTE TAG REQUESTS — creates one tag_editor undo batch. Open Undo_Tag_Edits.pyw and revert that batch to restore every file changed by the run. Files that had no tags before the run are restored to their tagless state.

## Command Line

The headless command edits one field in one audio file, or imports a CSV of per-file edits for a library directory. It defaults to live mode; add --dry to preview the change without writing.

audiosuite tag-edit PATH --field title --value "New Title"

audiosuite tag-edit PATH --field comment --clear --dry

audiosuite tag-edit /Music --csv /Music/edits.csv --dry

`--field` accepts any editor field key or label, including `disc`, `artwork`, `lyrics`, `synced_lyrics` and `custom:NAME`; artwork takes a JPEG path or data URI, lyrics take text, and multi-value fields take the ` | ` syntax. With --csv, PATH is the library directory used to resolve relative file values, and it is also the boundary those values may not escape; --field, --value, and --clear cannot be combined with it. Use --json for machine-readable output, including the parsed row count, planned edits, per-row errors, and ignored columns. The command exits with a nonzero status when validation, a row, or a tag write fails.

`--lookup {musicbrainz,discogs,both}` searches the online providers for one file instead of editing a field. Without `--candidate` it only lists candidates and their proposed fields; `--candidate N` applies the Nth candidate (all proposed fields, or the comma-separated `--fields` list), `--query TEXT` replaces the prefilled query, and `--dry` previews without writing. `--lookup` cannot be combined with `--field`, `--value`, `--clear`, `--csv` or `--copy-from`.

## Master Driver

The Tag Editor card appears on the Utilities tab. The card carries the note "Tag Editor has no batch settings and opens for interactive editing." Selecting the card and starting the selected utility opens the editor with the driver's music directory preloaded, and the Run Controls strip is locked to what the driver passed so a batch cannot be rewritten mid-run. The driver's Dry Run / Live Update mode sets the Mode value. If the driver passes a folder without **Auto Start**, a quick read fills the grid as the window opens; with **Auto Start** on, EXECUTE TAG REQUESTS starts by itself after the window opens instead. The driver ticks no tag request, so that automatic run is the full scan. With **Auto End** on the window closes when that run finishes. Clear Logs and Parallel remain driver-owned controls.

## Stop, Help and Reports

- **Stop: **Click Stop on the Setup tab or the Processing strip. It ends the
  quick read, the full scan or the apply run from EXECUTE TAG REQUESTS after
  the file in hand, and it also ends the progress strip. The file in hand finishes and keeps its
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
