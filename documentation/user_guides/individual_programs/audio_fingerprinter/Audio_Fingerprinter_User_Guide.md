---
title: Audio Fingerprinter - User Guide
subtitle: Based on the current Audio Fingerprinter implementation
---

Some words in this guide may be new to you. The Glossary explains them. To open it, use Help > Glossary in the Master Driver.

## Overview

Audio Fingerprinter generates Chromaprint fingerprints with the external fpcalc utility and can identify tracks through AcoustID. It can run as a fingerprint-only analysis, identify likely recordings, or write AcoustID metadata to matched files. The selected directory is scanned for supported audio files using one worker slot per logical CPU (at most eight); tick **Include subfolders** to walk its sub-folders too, which is off by default so a run reads only the folder you chose.

## Prerequisites

- **fpcalc: **Install Chromaprint fpcalc, add it to PATH, set FPCALC, or choose its executable in Setup.
- **AcoustID application key: **Required when lookup is enabled. Get a free application key by registering an application at https://acoustid.org/my-applications. The key shown at acoustid.org/api-key is the per-user key, only for fingerprint submission, not an application key. Keys are stored encrypted in suite configuration; the ACOUSTID_API_KEY environment variable overrides the stored value, and a one-run CLI option can supply a key for that run.
- **Network access: **Lookup mode contacts AcoustID with a default 30-second timeout and a one-request-per-second rate limit. MusicBrainz requests share one HTTP session and one-request-per-second limiter with the Tag Editor's metadata lookup, so both tools honour the same rate limit in one process.

## Quick Start

1. Open Audio_Fingerprinter.pyw.
1. Select the directory containing audio files.
1. Confirm that fpcalc is found and configure an AcoustID application key if lookup is enabled.
1. Leave Dry Run selected and use the default minimum score of 0.5.
1. Keep Write AcoustID tags disabled for the first pass.
1. Click START FINGERPRINTING and review the Results tab and log.
1. Use Live Update with tag writing enabled only after reviewing matches.

## GUI Setup

![The Setup tab, filled in for a Dry Run with the sample folder](images/setup.png)

Setup contains the directory picker, fpcalc path, lookup switch, masked API key controls with Save Key, Clear and a status line, tag-writing switches, Min Score and Max Length sliders, and shared run controls. The last-used directory is restored from suite configuration. All non-credential settings on this tab are saved once in suite configuration and shared with the Master Driver card; credentials stay in their encrypted stores. The settings scroll in their own column when the window is shorter than they are, so the run controls and the **Include subfolders** switch stay above them, and the **START FINGERPRINTING** button stays at the bottom of the tab at any window size.

- **Include subfolders: **Walks the selected directory's sub-folders, keeping each folder separate for Album Match. Off by default: a run scans only the selected folder unless this is ticked.
- **fpcalc Binary (auto-detected if empty): **Leave blank for FPCALC/PATH resolution or browse to an executable with Browse. The status line reports the resolved path.
- **Look up tracks in the AcoustID database: **Queries AcoustID after fingerprint generation; enabled by default and requires a key.
- **AcoustID API Key: **A masked field: enter a key and Save Key to encrypt it into suite configuration, or Clear to remove the stored key. The status line names where the key resolves from. Get a free application key by registering an application at https://acoustid.org/my-applications (the key shown at acoustid.org/api-key is the per-user key, only for fingerprint submission, not an application key). Keys are stored encrypted in the suite config; the ACOUSTID_API_KEY environment variable overrides the stored value. An old plaintext card key is moved into the encrypted store on first open.
- **Write AcoustID tags to matched files (requires Live Update): **Writes match metadata only for a match in Live Update mode; disabled by default.
- **Also write MusicBrainz identifiers (track / artist / album) on a match: **Adds MUSICBRAINZ_TRACKID, MUSICBRAINZ_ARTISTID and (when one release is unambiguous) MUSICBRAINZ_ALBUMID to the AcoustID tags. Needs the option above and Live Update; disabled by default, and its switch stays greyed out while tag writing is off (turning tag writing off clears it). The album id is never guessed - a recording is typically released many times, and the id is written only when exactly one release survives the selection criteria below.
- **MBID Region: **Optional two-letter country code (ISO 3166-1 alpha-2, e.g. GB) stored in suite configuration. It only breaks ties between otherwise identical releases (same track and disc counts, same release group); it can never select a release on its own.
- **Query MusicBrainz directly: **Queries MusicBrainz directly for the matched recording: its ISRCs and its release's date, label and country. Off by default, because MusicBrainz allows one request per second and an album therefore costs one request per unique recording plus one per unique release. A failed lookup never fails a file: the file keeps its AcoustID result and the message names the failure.
- **Also write the retrieved ISRCs: **Writes the retrieved ISRCs in each format's native convention - the ID3 TSRC frame for MP3/WAV/AIFF/DSF, the ----:com.apple.iTunes:ISRC freeform atom for M4A/MP4, and an ISRC comment/item for FLAC/OGG/Opus/WavPack/APE/Musepack. Needs the enrichment option above, Write AcoustID tags, and Live Update; disabled by default, and its switch stays greyed out until both prerequisites are on (turning either off clears it). A lookup that returns no ISRCs never blanks an ISRC the file already had.
- **Submit the files' own ISRCs to MusicBrainz: **Offers the ISRCs each file's own tags carry to MusicBrainz for its matched recording. Needs MusicBrainz enrichment, because that lookup is what tells the run which ISRCs are already registered, so only new codes are sent. Disabled by default, and its switch stays greyed out while MusicBrainz enrichment is off (turning it off clears it). In Dry Run the exact XML payload is written to the log and nothing is posted; a Live Update needs a token.
- **MusicBrainz Token (OAuth, scope submit_isrc): **A masked field: enter an OAuth access token with the submit_isrc scope and Save Token to store it encrypted in the suite config, or Clear to remove it. The status line names where the token resolves from. The MUSICBRAINZ_TOKEN environment variable overrides the stored value. The token is never accepted as a command-line argument, because argv is visible in process listings and shell history. The legacy application-token alternative (HTTP Digest) is CLI-only: --mb-auth app-token --mb-user <name>.
- **Album Match: **Clusters each folder's lookups by MusicBrainz release group and tags only when the album is decided. A release group forms a cluster when at least three files (the --album-min default) carry candidates in it; the cluster is decided when its score (files voting times average confidence) leads the runner-up by 25 percent. Well-known albums often tie exactly (one test album produced eight clusters at the same score, because a recording appears on every release group containing it); when the files share one album tag and it matches exactly one tied cluster, that cluster is decided - the user's own tag is the evidence, and a match against several clusters still refuses to guess. Ambiguous albums are left untagged with the whole tied set named in the log. Files no decided cluster claims fall back to per-file matching. Disabled by default.
- **Min Score: **A slider over 0.0 to 1.0 in steps of 0.05, showing the chosen score above its track and the accepted span at its right; default 0.5. Higher values are stricter.
- **Max Length (sec): **A slider over 1 to 600 seconds in steps of 1 second, showing the chosen length above its track and the accepted span at its right; default 120. The chosen length is saved once and shared with the Master Driver card; an old saved value of 121 from the earlier 5-second card slider opens as 120. fpcalc still reports full file duration for lookup checks.
- **Dry Run / Live Update: **Dry Run prevents tag writes. Live Update is required for tag writing.

## Processing and Results

![The Processing tab part-way through a run: the progress bar, counters, worker slots, per-file status lines and the Stop button](images/processing.png)

![The Results tab after a finished run: the counters, elapsed time, report path and the View Log, Open Folder, Undo This Run and Report Folder... buttons](images/results.png)

Processing shows total and processed counts, errors, per-file status lines, and a worker-slot label per logical CPU (at most eight). Each file is fingerprinted, optionally looked up, and optionally tagged. Results reports Total, Identified matches, No Match, Tags Written and Errors, with the elapsed time; it adds an Album Ambiguous count when any folder tied in Album Match mode, and shows the ISRC submission outcome when that ran. Lookup skipped is reported in the run log's SUMMARY.

The GUI writes fingerprint_dry_run_log.txt or fingerprint_live_log.txt in the input directory. Results are sorted by file path when displayed.

In Album Match mode the log starts with one [ALBUM] line per folder summarising the cluster decision, files decided by an album carry an 'album consensus' note in their message, and the summary adds an Album Ambiguous count when any folder tied.

## Fingerprinting Pipeline

1. Discover supported audio files below the selected directory, walking sub-folders only when **Include subfolders** is ticked (off by default).
1. Resolve fpcalc using the explicit path, FPCALC, or PATH.
1. Run fpcalc with the selected maximum length and parse DURATION and FINGERPRINT.
1. Skip lookup when disabled or when no key is available.
1. Send the fingerprint and duration to AcoustID when lookup is enabled.
1. Filter candidates by score and duration consistency, then choose the best recording.
1. Optionally write Acoustid Fingerprint and Acoustid Id in Live Update mode.

Album Match mode runs the same pipeline in two phases: every file is fingerprinted first (the live log shows ANALYSED lines), then all lookups run through the rate-limited batch client, each folder is clustered by MusicBrainz release group, and only decided albums are tagged.

## AcoustID Matching

- **Score threshold: **Candidates below the selected score are discarded; scores range from 0.0 to 1.0.
- **Duration guard: **Candidates must have a duration consistent with the file using the service's seven-second threshold plus a five-percent allowance for long tracks.
- **Candidate limit: **Up to ten distinct recording candidates are retained per lookup.
- **Near ties: **When top scores are within 0.10, existing artist and title tags resolve the tie when they agree. With MusicBrainz enrichment on, the remaining ambiguity is offered to MusicBrainz: a recording whose title and artist match the file's tags wins, then one that appears on a release matching the file's album tag, then one that has ISRCs registered. MusicBrainz never overrides a tie it cannot separate - rank order is kept and the ambiguity and runner-up are reported.
- **No match: **A file receives NO MATCH when no candidate remains above the score and duration guardrails.
- **Album clustering: **In Album Match mode each folder's candidates are grouped by MusicBrainz release group. A group with at least the album-minimum of voting files forms a cluster scored as (files voting) times (average confidence). A cluster is decided only when it leads the runner-up by 25 percent; otherwise the album is reported ambiguous and its files are left untagged with both clusters named. A decided cluster pulls each voting file to its best candidate inside the winning release group, which resolves remix-versus-original near ties that per-file scores cannot. Files outside the decided cluster keep the per-file matching described above, including the tag-aware near-tie break.

## Tags and Key Storage

When a match is found and tag writing is enabled in Live Update mode, the shared writer records the Chromaprint as Acoustid Fingerprint and the selected service identifier as Acoustid Id. Tag changes participate in the suite batch undo system.

When Write MusicBrainz identifiers is also enabled, the run writes the matched recording as MUSICBRAINZ_TRACKID, the credited artist as MUSICBRAINZ_ARTISTID, and - only when exactly one release survives - the release as MUSICBRAINZ_ALBUMID. The identifiers are stored in each format's native convention: TXXX frames for MP3/WAV/AIFF, Vorbis comments for FLAC/OGG/Opus, and iTunes freeform atoms for M4A/MP4.

The album id uses the releases already reported by AcoustID - no separate MusicBrainz lookup is made. Candidates are narrowed in order by an existing MUSICBRAINZ_ALBUMID on the file, the album title, the folder's track count and disc count (Album Match folders provide these), the release-group type, and finally the MBID Region preference. A criterion that would eliminate every candidate is ignored, and if more than one release still survives the field is simply not written. In per-file runs the track and disc counts are usually unknown, so the album id resolves less often than the track and artist ids.

The effective API key is resolved from ACOUSTID_API_KEY first, then the encrypted acoustid_api_key value in shared suite configuration. A CLI --api-key value is used for that run. Do not place keys in scripts or logs.

## MusicBrainz Enrichment and ISRCs

Enrichment is an addition to the AcoustID result, never a replacement for it. Each run creates one rate-limited MusicBrainz client with a per-entity cache, so an album of twelve tracks on one release costs twelve recording requests and one release request - not twenty-four. Requests are spaced to MusicBrainz's documented one per second limit, so an album run takes noticeably longer with enrichment enabled. MusicBrainz lookup can also break an AcoustID near-tie that the file's own tags cannot settle (see **AcoustID Matching**).

ISRCs are validated and normalised before the write: values are upper-cased (ISO 3901 ISRCs are case-insensitive) and duplicates dropped. The write is additive to the AcoustID tags: it happens only after those tags land successfully, only in Live Update, and only when Write AcoustID tags and Write ISRCs are both enabled. Every write is recorded in the batch undo log with the other tag edits.

Release-level facts (date, label, country) are reported in the run log and the JSON output; they are not written as tags in this release. The facts and any MUSICBRAINZ_ALBUMID always describe the same release, because both use the same selection rules.

## Submitting ISRCs to MusicBrainz

Submission is the reverse direction of enrichment: it uploads ISRCs the files already carry, which usually means the codes a CD rip wrote, to the recording AcoustID matched. Codes MusicBrainz already has for that recording, and codes another file in the same batch already contributed, are dropped, so the payload contains only work the service can act on. A file whose tags carry an ISRC MusicBrainz considers invalid is reported and skipped; a bad code never blocks the rest of the run.

A submission is an edit in your account, not a write: MusicBrainz keeps new edits open for review for seven days, and the account's email address must be verified. Always run Dry Run first: in Dry Run the exact XML payload is written to the log and nothing is posted. The payload is generated by the same function that builds the live request, and the codes and recordings are sorted, so the document you review is byte-for-byte what a Live Update posts.

The request goes to the recording endpoint with the mandatory client parameter, as application/xml; charset=UTF-8. Authentication is an OAuth bearer token with the submit_isrc scope or, for accounts that generated one, a legacy application token over HTTP Digest. Digest is deprecated by MusicBrainz and is scheduled for removal; prefer OAuth. The token is stored encrypted in the suite config; the MUSICBRAINZ_TOKEN environment variable overrides the stored value.

A refusal is reported, never retried: HTTP 401/403 means the token lacks the scope, expired, or the account's email is unverified; HTTP 400 means the service rejected the payload as invalid; a network or throttling failure leaves nothing submitted. No submission outcome changes a file's result status, because the files are already tagged.

The outcome is reported wherever you are looking: the Results tab shows ISRC submission followed by the status and, for a refusal, its reason (red when the codes did not reach MusicBrainz, green when they did); the CLI prints the same line to stderr; a batch started from the Master Driver adds it to the Audio Fingerprinter step in the batch report. The run log carries the full detail and, in a dry run, the preview payload.

## Command Line

The registered command is fingerprint. Examples:

python -m audio_suite_shared.cli_app fingerprint <folder> --no-lookup\
python -m audio_suite_shared.cli_app fingerprint <folder> --recursive --dry\
python -m audio_suite_shared.cli_app fingerprint <folder> --threshold 0.7 --max-length 120\
python -m audio_suite_shared.cli_app fingerprint <folder> --write-tags --live --api-key <key>\
python -m audio_suite_shared.cli_app fingerprint <folder> --album-mode --album-min 3 --write-tags --live\
python -m audio_suite_shared.cli_app fingerprint <folder> --write-tags --write-mbids --mbid-region GB --live\
python -m audio_suite_shared.cli_app fingerprint <folder> --musicbrainz --write-tags --live\
python -m audio_suite_shared.cli_app fingerprint <folder> --musicbrainz --write-tags --write-isrc --live\
python -m audio_suite_shared.cli_app fingerprint <folder> --musicbrainz --submit-isrc --dry\
python -m audio_suite_shared.cli_app fingerprint <folder> --musicbrainz --submit-isrc --live\
python -m audio_suite_shared.cli_app fingerprint <folder> --fpcalc <path> --json

Options include --recursive/--no-recursive (walk sub-folders; off by default), --lookup/--no-lookup, --write-tags/--no-write-tags, --write-mbids/--no-write-mbids (needs --write-tags), --mbid-region (two-letter release country tie-break; omitting it uses the region the window last saved, if any), --musicbrainz/--no-musicbrainz (enrich matches from the MusicBrainz database), --write-isrc/--no-write-isrc (needs --musicbrainz and --write-tags), --submit-isrc/--no-submit-isrc (needs --musicbrainz; previews the payload in Dry Run, posts in Live Update), --mb-auth (oauth or app-token) and --mb-user (needed only by app-token), --threshold, --max-length, --fpcalc, --api-key, --album-mode/--no-album-mode (cluster each folder by release group; tag only decided albums), --album-min (minimum voting files per release group, default 3, at least 1), --dry, and --json. A flag you pass overrides its saved value for that run; omitting a flag keeps the value last saved by the window or card, so a folder-only launch changes no saved setting. Lookup requires an API key. Text output reports files, identified matches, tagged files, errors, and elapsed time.

## Master Driver Use

From the Master Driver, open ENRICH and select Audio Fingerprinter. The card repeats the window's rows in the same order and with the same labels: its own **Include subfolders** switch, an optional **fpcalc Binary (auto-detected if empty):** with Browse, **Look up tracks in the AcoustID database**, the masked **AcoustID API Key:** with Save Key, Clear and a status line, **Write AcoustID tags to matched files**, **Also write MusicBrainz identifiers (track / artist / album) on a match**, **MBID Region:**, **Query MusicBrainz directly**, **Also write the retrieved ISRCs**, **Submit the files' own ISRCs to MusicBrainz**, the masked **MusicBrainz Token (OAuth, scope submit_isrc):** with Save Token, Clear and a status line, **Album Match**, and the **Min Score:** and **Max Length (sec):** sliders. Switches whose prerequisite is off are greyed out, and turning a prerequisite off clears the switches that need it. Every non-credential setting on the card (scope, fpcalc path, switches, region, threshold and Max Length) is saved once and shared with the window, so either surface opens on what the other last saved; an old saved value of 121 from the earlier 5-second card slider opens as the 120-second default. The credentials stay in their encrypted stores and are never copied into card settings, and an old plaintext card key is moved into the encrypted store on first open. The driver passes the directory, mode, start/end behaviour and those choices through the launch handshake, including `--submit-isrc` and `--album-mode`. A driven launch can auto-start and displays inherited controls.

## Troubleshooting

- **fpcalc required: **Install Chromaprint, set FPCALC, add fpcalc to PATH, or browse to the executable.
- **API key required: **Configure encrypted storage, set ACOUSTID_API_KEY, or provide --api-key when lookup is enabled.
- **No matches: **Check the threshold, increase analysis length when appropriate, and confirm the recording is represented by AcoustID.
- **Wrong match: **Review score and existing artist/title tags. Near ties are tag-resolved when possible and otherwise marked ambiguous.
- **Tags not written: **Confirm Live Update and Write AcoustID tags are enabled, and that files are writable. Dry Run never writes tags.
- **MusicBrainz album id missing: **The matched recording spans several indistinguishable releases, so the run omits MUSICBRAINZ_ALBUMID rather than guess. Set an MBID Region, use Album Match so the folder's track and disc counts can narrow the candidates, or accept that only the track and artist ids were written.
- **Album files left untagged (ALBUM AMBIGUOUS): **The folder's release-group clusters tied inside the decision margin, so album mode refuses to guess; the log names every tied cluster and its scores, and the files' shared album tag already decides the tie when it matches exactly one of them. Otherwise lower --album-min, fix the album tag, or resolve the ambiguity manually; a run without Album Match still applies per-file matching.
- **MusicBrainz token required: **A Live Update with Submit ISRCs needs a token: store one on the Setup tab, or set MUSICBRAINZ_TOKEN. A Dry Run needs no token - it only shows the payload. The token is never read from argv.
- **ISRC submission NOT AUTHORISED: **MusicBrainz refused the edit. Check that the token carries the submit_isrc scope, has not expired, and that the account's email address is verified. Nothing was submitted and nothing is retried automatically.
- **ISRC submission REJECTED: **The service rejected the payload as invalid. Review the preview: codes must be 12 characters, CC-XXX-YY-NNNNN, and the recording ids must be current (a merged recording needs its new id).
- **ISRC submission skipped: **The log names each file that contributed nothing - because its codes were already registered, its tags carried no ISRC, or the code was not a valid ISRC. Nothing is guessed and nothing is dropped silently.
- **A file errors: **Check codec support, fpcalc output, permissions, network access, and the per-file log message.

## Safety and Recovery

Start with Dry Run and tag writing disabled. Fingerprinting does not alter audio files, but Live Update modifies metadata in place, and ISRC submission creates a public edit in your MusicBrainz account. Keep backups and use the suite's Undo Tag Edits workflow for available tag snapshots; a pending MusicBrainz edit is withdrawn on the MusicBrainz site, not from here.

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
