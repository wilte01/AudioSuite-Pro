# PLAN_2026-12-10 — User experience, whole suite

Status: **Phase 3 done** (Phase 1 pushed as `60c744b`; items J, K, L, M, N, O,
Q built; the 14 tools with their own run loop now honour Stop; P built). See the
decision log for C and H, which were already present.
Owner: Terry. Reviewer: Buffy.

This plan governs the end-user experience review of all 32 tools and the Master
Driver. The review read the source only; it did not launch the programs, so no
statement here claims observed runtime behaviour.

## Audience and ground rules

1. Terry uses the suite first. Other people must be able to use it on their own
   computer, from an install package Terry builds. So a fresh machine with no
   files from Terry is the reference case, and first-launch checks matter.
2. **No loss of feature or function.** Every item is additive, or a safer and
   clearer way of doing what already exists.
3. Existing defaults stay. Run reports stay in the scanned music folder. Dry
   Run stays the default mode.
4. The smallest supported screen is 1366x768.
5. Help stays a short page inside the app, not the full guide.

## Evidence behind the review

- One window shell serves 27 tools (`audio_suite_shared/suite_app.py`), so one
  shared friction repeats across the suite.
- Window sizes are not fitted to the screen (`platform_utils.setup_window`).
- ffmpeg and ffprobe are external tools (`system_requirements.py`); they are not
  shipped, so a fresh machine meets the missing-tool notice.
- Help opens a `.docx` (`open_help`), which a machine without Word cannot show.
- The installer writes to `{localappdata}\AudioSuite-Pro` (`audiosuite.iss`), so
  an ordinary user can write the config that sits beside the code.

## Phase 1 — first launch and small relief

| ID | Where | Problem | Change | Effort |
|---|---|---|---|---|
| A | Shared window setup | A default window (850x950, or 1250x950) is taller than a 1366x768 screen, so Start sat below the desktop. | Fit the size to the screen, keeping the saved size when it fits. | Small |
| B | All sliders (`ui_rows`) | Values could only be dragged. | Value box above each slider is editable; typed values are clamped and snapped. Choice sliders keep read-only text. | Small |
| C | Start button | Nothing changed at once, so users pressed Start twice. | **Already present.** `SuiteApp.start_processing` disables the button, clears the list, selects the Processing tab and sets the status before the run; six tools also change the button text. No change made. | — |
| D | Preset dialog (`ui_presets`) | No Cancel; a blank name closed silently; the same name overwrote silently. | Cancel button, a hint on a blank name, and a "Replace preset?" question. | Small |
| E | Run reports | The report was hard to find once the window closed. | Results tab names the report file. Reports keep their place in the music folder. | Small |
| F | Error sentences (`exceptions`) | One of 16 generic sentences, with no file name. | `failure_reason` names the file from the error's path, or from a caller's subject, and never repeats a name already in the sentence. | Small |
| G | Setup tabs | No line saying what the run does. | `run_summary` on each tool, shown under the Setup heading by the shell. | Small |
| H | Metadata Scrubber | Raw tag names (TPE2, APIC, USLT/SYLT). | **Already present.** The three labels read "Preserve Lyrics (USLT/SYLT)", "Preserve Album Artist (TPE2)", "Preserve Embedded Art (APIC)" — plain word first, raw name in brackets. No change made. | — |
| I | Missing-tool notice (`preflight`) | A message box cannot be copied from, and it returned at every launch. | A window with Copy and "Do not show this again". The check still runs and still logs. | Small |

## Phase 2 — safety and recovery

| ID | Where | Problem | Change | Effort |
|---|---|---|---|---|
| J | 20+ batch windows | No Stop. A wrong folder meant waiting or killing the window. | Stop that ends after the current file, writes the report, then stops. | Medium |
| K | All windows | Closing during a run destroyed the work with no warning and no report. | Ask "A run is in progress. Stop and close?", then write a partial report. | Small |
| L | Results tab | No way to undo the run just watched. | "Undo this run", using the existing undo data. | Medium |
| M | BPM Analyzer | Saves three settings only; band and duration reset each run. | Save and restore all settings. | Small |
| N | Help | Help needs a `.docx` viewer a fresh machine may not have. | A short Help page inside the app. The guide menu item stays. | Medium |
| O | Live write actions | Live writes run with no confirmation. | Ask before a live write. Dry Run stays the default. | Small |
| Q | Run reports | Moved here from Phase 1: reports are hard to collect from many music folders. | An optional report folder. The music folder stays the default. | Medium |

## Phase 3 — information

| ID | Where | Problem | Change | Effort |
|---|---|---|---|---|
| P | Master Driver → About | No version number. | Show the version and add a Copy button. | Small |

## Phase 3 delivery (2026-12-10)

- **P** Help > About names the running version as `Version 3.3.1`, read from
  `pyproject.toml` through `project_version.declared_version()`, and a Copy
  button puts that line on the clipboard with a one-line confirmation.
  `ui_dialogs.show_message` gained the optional `copy_text` and grows to its
  content, so the longer body is not cut; it measures within 640x480. Tests:
  `TestAboutShowsTheVersion`, `test_copy_text_is_copied_and_confirmed`.
- **P, guide.** The Master Driver guide's About bullet already claimed
  "version information", which was not true; it now says what the box shows and
  that Copy hands the line over. The `.docx` was re-rendered and
  `build_user_guides.py --check` reports 34 artefacts current. No other guide
  names the About box (`git grep -l About -- documentation/user_guides`).

## Phase 2 delivery (2026-12-10)

- **J** `audio_suite_shared/run_stop.py` is the one stop signal. The shell's
  Processing tab has a Stop button; `process_batch`, `run_parallel_processing`
  and `run_cpu_bound_processing` skip a file that has not started, so the file
  being written finishes. Tests: `test_run_stop.py`, `TestStopButton`.
- **K** `SuiteApp._on_close_requested` asks "Run In Progress" and, on Yes,
  stops the run and closes when it ends. `platform_utils` publishes its own
  close handler so the geometry is still saved. Tests: `TestCloseDuringRun`.
- **L** The Results tab has "Undo This Run". The shell records the undo batches
  that existed before the run and enables the button only for a new batch of
  its own tool. Tests: `TestUndoThisRun`.
- **M** BPM Analyzer saves and restores `bpm_min`, `bpm_max` and `bpm_duration`.
- **N** A "Quick Help" button on every shell window shows the short page; the
  Help button still opens the full guide.
- **O** A live run asks "Write Changes?" when the window is visible and was not
  launched by the Master Driver; Dry Run never asks. Tests:
  `TestLiveWriteConfirmation`.
- **Q** A "Report Folder..." button chooses where reports go, with a No answer
  that keeps the music folder. The default is unchanged. Tests:
  `TestReportFolder`.

Not changed: the run report's name, the Dry Run default, and the folder claim.

## Phase 2b — Stop in the tools that own their loop (2026-12-10)

Phase 2 put the stop check in the shared loops. A tool whose run never reaches
them ignored the button. Each tool below was read from its own `run_*` entry
point and its per-item loop; the check is the first statement of the loop body,
so the item in hand finishes, the report is still written, and the completion
callback still fires with its counters counting only the work done. Every loop
writes `stopped_note()` (one line, `STOPPED: N file(s) not started.`) so a
stopped report says what is missing.

Fixed in 2b (14 tools):

| Tool | Loop that was uncovered | What a stop finishes |
|---|---|---|
| Album Art Normalizer | `run_processing` per file | the file's artwork |
| Album Art Sync | `resolve_and_apply` per album folder | the album's cover set |
| Album Genre Tagger | `run_analysis` per album folder | the album's genre writes |
| Artwork Extractor | `run_extraction` per file | the file's sidecar |
| ASX Playlist Extractor | `run_cli_extraction` and the window's `_run`, per playlist | the playlist in hand (no copy or removal after a stop) |
| CD Ripper | `_run_session` per track | the track being ripped |
| Duplicate Finder | `_hash_files`, `_fingerprint_files`, `run_duplicate_scan` | the scan phase in hand; a partial scan moves nothing |
| File Reorganizer | `FileReorganizer.run` per file | the file in hand (joins the window's own Stop) |
| Library Statistics | `run_cover_extraction` per folder | the folder's cover |
| Pitch / Time | `run_pitch_time` per file | the file in hand |
| Spectral Repair | `run_spectral_repair` per file | the file in hand, then the temp folder is cleaned |
| Tag Editor | `apply_edits` per field write | the field write in hand |
| Tag Field Updater | `scan_directory` per file | the file in hand (joins the window's own stop flag) |
| Track Splitter | `run_split` per source file | the source in hand and its tracks |

Already covered by the shared loops (read, not changed): BPM Analyzer, Tempo
Analyzer, Key Detector, Mood Analyzer, Genre Sync, Metadata Scrubber, Music
Format Converter, ReplayGain Analyzer, Stem Separator, Audio Fingerprinter,
Audio Refinery, Restoration, Lyrics Manager and Channel Tools.

Not applicable, with the reason: Audio Joiner writes one file from many
segments, so a stop between segments would leave a cut join; CUE Sheet
Generator writes one sheet per folder; Spectral Viewer only lists a folder;
Audio Enhancer has no window, because it is the DSP library Audio Refinery's
covered loop runs.

Album-level tools stop **between albums**, not inside one: both album tools
decide an album's tags or cover from all of its files and then write them
together, so stopping mid-album would leave half an album written. The report
says `folder(s)` there, and `track(s)` for the ripper.

## Decision log

| Date | Item | Decision | Evidence |
|---|---|---|---|
| 2026-12-10 | Review scope | Plan only, read from source; nothing was launched. | Plan-mode constraint. |
| 2026-12-10 | C | Dropped as already implemented. | `SuiteApp.start_processing` disables the button and sets the status before `_start_run`; six tools set their own text ("Joining...", "Splitting...", "Writing..."). |
| 2026-12-10 | H | Dropped as already implemented. | `metadata_scrubber/ui/setup_tab.py` labels already put the plain word first. |
| 2026-12-10 | E | Reduced to naming the report file. An optional report folder needs per-tool plumbing and is not additive to Phase 1; kept for a later phase. | Each tool names `_log_path` itself; a central override would change where 27 tools write by default. |
| 2026-12-10 | A | The screen is Tk's full screen size, minus 80 px height and 40 px width, with a 640x480 floor. A saved size from a bigger screen is cut and its corner kept. | `platform_utils._fit_to_screen`. |
| 2026-12-10 | G | All 27 tools show the sentence in the same place: the shell packs it after the heading label it finds by title. | `SuiteApp._setup_summary`, `_find_heading`. |
| 2026-12-10 | I | The notice window lives in `launch_failure.show_notice_dialog`, the one launcher dialog; the reuse lock refuses a second copy. | `tests/test_shared_code_reuse.py::test_no_module_builds_its_own_launcher_error_dialog`. |
| 2026-12-10 | Preset dialog | The Save and Cancel buttons are the dialog's own children, so the existing lock that finds a button on the dialog keeps working. | `test_ui_common.py::TestSavePresetDialog`. |
| 2026-12-10 | Notes | Every changed file carries a `Changed in 3.3.1` note, and the note budget baseline was re-recorded. | `python utilities/changed_in_budget.py --record`. |
| 2026-12-10 | Push | Phase 1 was pushed to `origin/main` as `60c744b`. | `da9e2ae..60c744b main -> main`. |
| 2026-12-10 | J | One process-wide stop signal, not a flag per tool: a window runs one batch at a time (the folder claim proves it), and the check sits in the shared loops. A tool whose own loop does not call `process_batch` is not covered yet. | `run_stop.py`, `file_processor_base.py`, `parallel_pool.py`. |
| 2026-12-10 | O | The question appears only for a visible, interactive window. A driver launch is unattended, and a hidden window cannot answer. | `SuiteApp._live_write_confirmed`. |
| 2026-12-10 | Q | The report folder is one shared setting (`report_folder`), applied by the shell's own report writer. A tool with its own writer keeps the music folder. | `SuiteApp._report_path_for_run`. |
| 2026-12-10 | Defect | The 2b gate found the Refinery's real-window test writing the developer's own `audio_suite_config.json` through the window's `<Configure>` geometry save, which the suite's guard rightly refuses; the exception was raised inside a Tk callback and its storm left a dialog on the shared root. The geometry save now logs any other failure instead of raising into Tk, an `AssertionError` still propagates so the guard keeps failing a test that writes the real config, and the test's fixture stubs the writer. | `platform_utils._save_geometry`, `audio_refinery/tests/test_app.py::real_app`. |
| 2026-12-10 | 2b | Stop is not a per-tool setting: `stopped_note(remaining, unit)` in `run_stop.py` writes the one report line, and each uncovered loop checks `stop_requested()` as its first statement. Duplicate Finder is the one tool that acts on its scan, so a stop during hashing or fingerprinting skips the action phase and moves nothing. | `run_stop.py`, `duplicate_finder/core/file_processor.py`. |
| 2026-12-10 | P | The version is not a second constant: the About line calls `declared_version()`, the source `audiosuite --version` and the guides' subtitles use. An unreadable manifest reports `Version unknown` instead of raising into Tk, because About must still open when the install is broken. The Copy button lives in the shared dialog (`show_message(copy_text=...)`) rather than in the driver, so the driver keeps no window code and the guard against hand-built dialogs still holds. | `master_driver/app.py::_version_line`, `audio_suite_shared/ui_dialogs.py::_build_action_row`. |
| 2026-12-10 | Records | Phase 1 and Phase 2 were committed without their change-history records. Both files and this log were written afterwards, with no code change: the seven user-facing items of each phase went to `CHANGELOG.md` under `[Unreleased]`, and the shared stop flag, the API reference entry and the note baseline to `TECHNICAL_CHANGELOG.md`. Every Python file of both commits already carried its `Changed in 3.3.1` line, so no file needed one added. | `CHANGELOG.md`, `TECHNICAL_CHANGELOG.md`, `[Unreleased]`. |
| 2026-12-15 | 1 Live Update | Every writing window asks before a live run; `_live_write_confirmed` gains an explicit `is_live` flag and a safe root check. | `audio_suite_shared/suite_app.py`, `tests/test_suite_app_contract.py::test_every_writing_window_asks_before_a_live_run`. |
| 2026-12-15 | 2 Close during run | Artwork Extractor asks `Run In Progress`; `Yes` requests stop and closes when the run ends, `No` keeps the run, an idle window closes directly. | `artwork_extractor/app.py::_on_close`, `artwork_extractor/tests/test_app.py::TestClosingDuringARun`. |
| 2026-12-15 | 3 Mood duration | The GUI uses the shared 10-600 bounds through the new `_validate_extra_start_inputs` hook and shows `Invalid Duration` with the reason. | `mood_analyzer/app.py`, `mood_analyzer/tests/test_app.py`. |
| 2026-12-15 | 4 Converter quality | `--quality` accepts only highest/high/medium/low, low maps to the lowest tier in every format, and unknown or numeric values are a click usage error (exit 2). | `music_format_converter/cli.py`, `music_format_converter/core/ffmpeg_params.py`, `music_format_converter/tests/test_cli.py::TestQualityOption`. |
| 2026-12-15 | 5 Scrubber help | The scrub help names supported audio and video files. | `metadata_scrubber/cli.py`, `metadata_scrubber/tests/test_cli.py`. |
| 2026-12-15 | 6 InputValidator | Kept `validate_file_path`: it is already wired through `validate_directory_path` in the Master Driver and Audio Refinery pickers; no broad UI enforcement because the pattern rejects valid non-ASCII paths. | `audio_suite_shared/security/input_validator.py`, `master_driver/tests/test_app.py::TestBrowseValidation`. |
| 2026-12-15 | 7 Undo | Channel Tools, Restoration, Pitch / Time wrap one `active_batch` per run and record a baseline; Audio Refinery snapshots overwritten bytes; Spectral Repair adds `Undo Save` beside `Save` because it has no run-level Results tab. | `channel_tools/app.py`, `restoration/ui/app.py`, `pitch_time/core/engine.py`, `audio_refinery/core/pipeline.py`, `spectral_repair/app.py`; guides and tests. |
| 2026-12-15 | 7 Review follow-up | Pitch / Time `_start_run` records the undo baseline after the live-write question, because its button and driver auto-start bypass the base `start_processing`. `SuiteApp._undo_last_run` reads `RevertResult.reverted`, `failed`, `skipped` and `errors`, warns `Undo Incomplete` with error details, and keeps the button and batch for retry when a revert fails. | `pitch_time/app.py`, `audio_suite_shared/suite_app.py`, `pitch_time/tests/test_app.py::TestUndoThisRun`, `audio_suite_shared/tests/test_suite_app.py::TestUndoLastRun`. |
| 2026-12-15 | 8 Tag Editor Stop | The load walk checks the shared stop flag, the app clears both stop flags at start, Stop sets both, and `_prepare_run` enables the Processing Stop button. | `tag_editor/core/processor.py`, `tag_editor/ui/app.py`, `TestSharedStopSignal`, `TestStopButtons`. |
| 2026-12-15 | 9 Layout | Spectral Viewer `PANEL_WIDTH` is 360 px; the CD Ripper drive status is a full-width wrapped row under the buttons. | `spectral_viewer/ui/controls.py`, `cd_ripper/ui/drive_config_panel.py`, `TestPanelFit`, `TestStatusLayout`. |
| 2026-12-15 | Records | User fixes went to `CHANGELOG.md`, technical details and tests to `TECHNICAL_CHANGELOG.md`; guides and docx were rebuilt and two figures retaken; baseline recorded at 3661 lines across 38 versions. | `CHANGELOG.md`, `TECHNICAL_CHANGELOG.md`, `tests/data/changed_in_baseline.json`. |
| 2026-12-15 | Push | Changes committed locally only; pushing to `origin/main` is left to Terry. | User instruction. |
| 2026-12-15 | 6 InputValidator follow-up | Fixed the path check that refused the reported existing folder `D:\Users\Public\Music\Ripped\Teddy Swims\[2025] I've Tried Everything But Therapy (Complete Edition)`. `validate_file_path` no longer uses the ASCII `SAFE_PATH_PATTERN` allowlist; it checks each component with the shared `ILLEGAL_FILENAME_PATTERN` (skipping the drive/root anchor so the drive colon stays valid), so legal brackets, parentheses, apostrophes, commas, ampersands and accented letters pass while traversal, reserved device names, control characters and forbidden characters stay refused. Tests cover the exact path and legal names in both `test_input_validator.py` suites, `master_driver/tests/test_app.py::TestBrowseValidation` and `master_driver/tests/test_refinery_tab.py::TestRefineBrowseActions`; `documentation/docs/user/security.md` updated (no guide screenshot affected); note budget re-recorded. | `audio_suite_shared/security/input_validator.py`, tests, `documentation/docs/user/security.md`, changelogs |
| 2026-12-15 | 3.5.0 review notes | Seven follow-up notes fixed: `TagEditorProcessor.scan_directory` keeps a stop set before the scan begins; the Tag Editor comment typo reads `unstopped`; Mood Analyzer's test drops a redundant local `tkinter` import and assertion; Spectral Repair's tests simplify the single-item `with` and cover `_save` success, missing-file, failure and the two undo-save failure paths; the writing-window sweep parses source with `ast` and has a self-check; the converter CLI refuses an empty `--quality`; and the technical changelog calls `QUALITY_PRESETS` a tier tuple, not keys. The per-file note lock is re-baselined to `94c740f` with the `Changed in 3.5.1` marker and the budget is recorded at 3678 lines across 40 versions. | `tag_editor/core/processor.py`, `tag_editor/ui/app.py`, `mood_analyzer/tests/test_app.py`, `spectral_repair/tests/test_app.py`, `tests/test_suite_app_contract.py`, `music_format_converter/cli.py`, `tests/test_release_notes.py`, `tests/data/changed_in_baseline.json` |

## Phase 1 delivery (2026-12-10)

Built:

- **A** `platform_utils._fit_to_screen` and a fitted restore for a saved size
  from a bigger monitor. Tests: `TestWindowFitsTheScreen`,
  `test_a_saved_size_bigger_than_the_screen_is_reduced`.
- **B** `ui_rows._apply_typed_value` and the value box above every numeric
  slider; choice sliders keep their read-only label. Tests: `test_ui_rows.py`.
- **D** `save_preset_dialog` gained Cancel, a blank-name hint and a replace
  question. Tests: `TestSavePresetDialog` in `test_ui_presets.py`, and the
  updated lock in `test_ui_common.py`.
- **E** `build_results_tab` returns a `report_label`; `SuiteApp` fills it with
  the report path when a run completes.
- **F** `failure_reason(exc, subject=…)` names the file. Tests:
  `TestFailureReasonNamesTheFile`.
- **G** `SuiteApp.run_summary`, `SuiteApp._setup_summary` and `_find_heading`,
  with one sentence set on each of the 27 shell tools.
- **I** `launch_failure.show_notice_dialog` with Copy and "Do not show this
  again"; `preflight.dismiss_requirements_notice`. Tests:
  `TestRequirementsNoticeSetting`, `test_the_notice_is_skipped_when_the_user_dismissed_it`.

Not built, with evidence recorded above: **C** and **H** (already present).


## Open questions for Terry

1. Guides: the shared Setup tab and preset dialog changed. The `.docx` guides
   need a wording and screenshot pass on a 96 dpi machine.
2. Phase 2 order: J (Stop) first, or K (close during a run) first?
3. The smallest screen stays 1366x768 unless Terry says otherwise.
