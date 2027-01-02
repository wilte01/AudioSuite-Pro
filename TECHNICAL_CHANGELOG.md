# Technical changelog

The developer-facing half of AudioSuite-Pro's change history: the release gate,
CI, the tests, tooling, behaviour-neutral refactors and dependency bumps -
changes a user cannot run or observe, and therefore cannot find in
[CHANGELOG.md](CHANGELOG.md).

Both files are promoted in the same cut by `utilities/release.py`. A version
heading that is absent here means that release carried no developer-facing
change, which is why a release with none adds no heading rather than an empty
one.

Each section is grouped under `### Added`, `### Changed`, `### Deprecated`,
`### Removed`, `### Fixed` or `### Security`, in that order, with each heading
used once, and every bullet belongs to exactly one of them.

## [Unreleased]

### Added
- **Audio Refinery embedded stage-mode parity
  (PLAN_2026-12-26_parameter_consistency.md W5-1).**
  `audio_refinery/ui/setup_tab.py` no longer suppresses the three stage-mode
  variables when `embedded=True`; Pop & Click Remover, Silence Trimmer / Fader
  and Audio Normaliser now render the same display-only `Execution Mode:` and
  `Select Mode:` rows in the REFINE tab as in the standalone Setup tab. One
  `state["stage_mode_vars"]` mapping keeps all three variables alive with
  pinned Tcl names, so their defaults (`Live Update`, `Live Update`,
  `Normalize`) display instead of a blank box. The shared builders in
  `pop_click_remover/ui/setup_tab.py`, `silence_trimmer/ui/setup_tab.py` and
  `audio_normalizer/ui/setup_tab.py` render those rows with `state="disabled"`
  and updated docstrings, so the selectors cannot be mistaken for active mode
  controls.
  `tests/test_parameter_parity.py` moves Audio Refinery to `live` with
  `TestAudioRefineryParity`, which builds the real Master Driver REFINE tab
  through `master_driver/ui/refinery_tab.build()` with isolated `AppState` and
  fresh settings, compares every control with the standalone Setup tab, and
  locks the three selectors, labels, choices, defaults and disabled state;
  `audio_refinery/tests/test_setup_tab.py` and
  `master_driver/tests/test_refinery_tab.py` also lock the three selectors.
  The Audio Refinery and Master Driver guides are updated and their DOCX files
  rebuilt; the changed-in baseline and plan decision log are updated. The
  change-history spelling allowance now names the Audio Normaliser Select Mode
  labels, and the Best Audio lock test compares restored states with the
  initial states because the display-only selector stays disabled at rest.
- **ASX Playlist Extractor parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-14).** New
  `asx_extractor/core/parameters.py` holds the shared `ParameterSpec` (`Include
  subfolders`, switch, default `DEFAULT_RECURSIVE_SCAN` false, saved key
  `asx_recursive`), the launcher flag constants and `normalize_recursive`. New
  `asx_extractor/utils/config.py` reads and saves the scope through
  `suite_config.load_tool_preference`/`save_tool_preference` with the legacy
  nested `card_settings.asx_recursive` key as fallback. New
  `asx_extractor/ui/rows.py` installs idempotent window and card preference
  traces. `asx_extractor/app.py` and `ASX_Playlist_Extractor.pyw` seed the
  window from the shared store, apply only given launcher flags and save scope
  changes; `asx_extractor/app.py` also carries `recursive_var` in its preset
  fields (`run_mode`, `recursive`). `asx_extractor/utils/cli_args.py` and
  `asx_extractor/cli.py` derive defaults from the shared spec, let omitted
  `--recursive` use the saved scope and keep explicit flags run-only.
  `master_driver/ui/cards/asx_card.py`, `master_driver/state/app_state.py` and
  `master_driver/runner/arg_builder.py` render the shared row and canonical
  Guide link, save through the shared store and pass the scope to the child.
  `tests/test_parameter_parity.py` moves ASX Playlist Extractor to `live` with
  `TestASXParity`; new `test_parameters.py`, `test_config.py` and `test_rows.py`
  plus updated app, CLI, launcher, card, state, handshake, preference-lock,
  preset and recursive-default tests lock the behaviour. The ASX Playlist
  Extractor, Master Driver and CLI reference guides are updated, their DOCX
  files are rebuilt, and the changed-in baseline and plan decision log are
  updated.
- **Tag Editor card note and parity entry
  (PLAN_2026-12-26_parameter_consistency.md W4-13).** New
  `tag_editor/core/parameters.py` holds the shared
  `NO_BATCH_SETTINGS_NOTE` sentence. `master_driver/ui/cards/tag_editor_card.py`
  renders it as a caption under the Guide link and keeps no parameter rows.
  `tests/test_parameter_parity.py` moves Tag Editor to `live` and asserts its
  card has no parameter controls, shows the shared note and that the Tag
  Editor and Master Driver guides repeat it. `master_driver/tests/test_ui_cards.py`
  locks the card note and the empty parameter body. Both guides, the changed-in
  baseline and the plan decision log are updated; the Tag Editor guide and the
  Master Driver guide DOCX files are rebuilt.
- **Pitch / Time parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-12).** New
  `pitch_time/core/parameters.py` holds the three ordered specs (`MODE`,
  `RATE`, `SEMITONES`), their canonical labels (`Change:`, `Tempo rate
  (factor):`, `Pitch shift (semitones):`), shared saved keys
  (`pitch_time_mode`, `pitch_time_rate`, `pitch_time_semitones`), the Tempo
  and Pitch choices, the shared DSP bounds and step (0.25-4.0 by 0.05 and
  -24-24 by 0.1), launcher/CLI flag constants, `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `LAUNCHER_FIELDS`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES`, the canonical normaliser map and `normalize_value`.
  New `pitch_time/utils/config.py` reads and saves all three values through
  `suite_config.load_tool_preference` with the old nested card keys as
  fallback and exposes `PREFERENCE_SAVERS`, `SAVED_RUN_VALUES` and
  `resolve_run_settings`. New `pitch_time/ui/rows.py` shares `mode_row`,
  `slider_rows` and idempotent
  `trace_window_preferences`/`trace_card_preferences`. `pitch_time/app.py`
  seeds all three variables from the shared store, accepts
  `parsed=cli_args.PitchTimeArgs`, applies only given launcher flags through
  one `_apply_run_values` helper before installing traces, builds the Setup tab
  controls from the shared rows in canonical order, keeps the live `Setting:`
  caption window-only, makes Auto Start follow the parsed `--start` flag and
  passes `parsed` from `main()`. `pitch_time/utils/cli_args.py` derives flags,
  defaults and given markers (`rate_given`, `semitones_given`,
  `run_mode_given`) from the shared definition and validates given values
  through `slider_value_error`. `pitch_time/cli.py` resolves omitted options
  through `resolve_run_settings`, lets a given `--rate` or `--semitones`
  select its mode for that run only and keeps naming both a usage error.
  `master_driver/ui/cards/pitch_time_card.py` uses the shared rows and trace;
  `master_driver/state/app_state.py` seeds the three card variables from the
  shared store and marks them external with their legacy aliases;
  `master_driver/runner/arg_builder.py` builds the card's one mode flag through
  the shared parameter definition. Tests cover the shared parameters, store,
  legacy fallback, rows, AppState seeding, saving and legacy migration,
  real-window launcher override and saved-store lifecycle, card labels and
  window-only caption, CLI saved defaults and overrides, launcher given
  markers, CLI preference lock and driver handshake;
  `tests/test_parameter_parity.py` moves Pitch / Time to `live` with its
  three-control contract and adds `pitch_time.core.parameters` to the
  external card settings lock. The Pitch / Time and Master Driver guides and
  CLI reference are updated with their DOCX files; the changed-in baseline and
  plan decision log are updated; the real `audio_suite_config.json` was not
  edited.
- **CUE Sheet Generator parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-11).** New
  `cue_sheet/core/parameters.py` holds the three ordered specs (`SHEET_FILE`,
  `ALBUM_TITLE`, `ALBUM_ARTIST`), their canonical labels (`Sheet file
  (optional):`, `Album title:`, `Album artist:`), shared saved keys
  (`cue_sheet_output`, `cue_sheet_album_title`, `cue_sheet_album_artist`),
  blank defaults, `DEFAULT_SHEET_NAME = "album.cue"`,
  `SheetFileDialog`/`SHEET_FILE_DIALOG` metadata, launcher flag constants,
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `LAUNCHER_FIELDS`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`, the canonical normaliser
  map and `normalize_value`. New `cue_sheet/utils/config.py` reads and saves
  all three values through `suite_config.load_tool_preference` with the old
  nested card keys as fallback and exposes `PREFERENCE_SAVERS`,
  `SAVED_RUN_VALUES` and `resolve_run_settings`. New
  `cue_sheet/ui/rows.py` shares `browse_sheet_file`, `sheet_file_row`,
  `album_rows` and idempotent
  `trace_window_preferences`/`trace_card_preferences`. `cue_sheet/app.py`
  seeds all three variables from the shared store, accepts
  `parsed=cli_args.CueSheetArgs`, applies only given launcher flags through one
  `_apply_run_values` helper before installing traces, builds the Setup tab
  controls from the shared rows in canonical order and passes `parsed` from
  `main()`. `cue_sheet/utils/cli_args.py` derives flags, defaults and given
  markers (`sheet_file_given`, `album_title_given`, `album_artist_given`,
  `run_mode_given`) from the shared definition. `cue_sheet/cli.py` owns the
  command group (moved out of the shared CLI layer), resolves omitted options
  through `resolve_run_settings` and is registered with its option groups in
  `tests/test_cli_preference_lock.py`; `pyproject.toml` adds `cue_sheet/tests`
  to `testpaths` so the package tests run in the bare gate.
  `master_driver/ui/cards/cue_sheet_card.py` uses the shared rows and trace;
  `master_driver/state/app_state.py` seeds the three card variables from the
  shared store and marks them external with their legacy aliases;
  `master_driver/runner/arg_builder.py` builds the card's run flags through the
  shared parameter definition and always emits all three options, blanks
  included, so a saved window preference never replaces the card's values.
  `cue_sheet/core/export.py` reads its default file name from the shared spec.
  Tests cover the shared parameters, store, legacy fallback, rows, AppState
  seeding, saving and legacy migration, real-window launcher override and
  saved-store lifecycle, card labels, CLI saved defaults and overrides,
  launcher given markers, CLI preference lock and driver handshake, with the
  moved `test_cli.py` covering the command group;
  `tests/test_parameter_parity.py` moves CUE Sheet Generator to `live` with its
  three-control contract and adds `cue_sheet.core.parameters` to the external
  card settings lock. The CUE Sheet Generator and Master Driver guides and CLI
  reference are updated with their DOCX files and a rebuilt Setup figure; the
  changed-in baseline and plan decision log are updated; the real
  `audio_suite_config.json` was not edited.
- **Artwork Extractor parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-10).** New
  `artwork_extractor/core/parameters.py` holds the three ordered specs
  (`RECURSIVE`, `SIDECAR_NAME`, `FORCE`), their canonical labels (`Include
  subfolders`, `Sidecar name:`, `Replace an existing sidecar`), shared saved
  keys (`artwork_recursive`, `artwork_sidecar_name`, `artwork_force`), defaults
  (`DEFAULT_SIDECAR_NAME = "cover"`, the shared recursive default and off),
  launcher/CLI flag constants, `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`, the canonical
  normaliser map, `normalize_value` and `sidecar_name_error`. New
  `artwork_extractor/utils/config.py` reads and saves
  all three values through `suite_config.load_tool_preference` with the old
  nested card keys as fallback and exposes `PREFERENCE_SAVERS`,
  `SAVED_RUN_VALUES` and `resolve_run_settings`; `load_recursive` reads the
  shared `parameters.RECURSIVE` spec. New `artwork_extractor/ui/rows.py` shares
  `include_subfolders_row`, `sidecar_name_row` (wrapping `spec_text_row`),
  `force_row`, `LABEL_WIDTH = 22` and idempotent
  `trace_window_preferences`/`trace_card_preferences`.
  `artwork_extractor/app.py` seeds all three variables from the shared store,
  accepts `parsed=cli_args.ArtworkArgs`, applies only given launcher flags
  through one `_apply_run_values` helper before installing traces, builds the
  Setup tab controls from the shared rows in canonical order with the existing
  Sidecar name guide link beside the row, refuses an invalid sidecar name
  before starting a run, and passes `parsed` from `main()`. The launcher's bare
  launch now keeps Live Update because `run_mode_given` is honoured.
  `artwork_extractor/utils/cli_args.py` derives its defaults and flag names
  from the shared definition and records `run_mode_given`, `sidecar_name_given`,
  `force_given` and `recursive_given`. `artwork_extractor/cli.py` owns the
  command group (moved out of the shared CLI layer), resolves omitted options
  through `resolve_run_settings`, validates `--name` through the shared rule,
  adds `--force/--no-force` from the shared spec, and is registered with its
  option groups in `tests/test_cli_preference_lock.py`; `pyproject.toml` adds
  `artwork_extractor/tests` to `testpaths` so the package tests run in the bare
  gate.
  `master_driver/ui/cards/artwork_card.py` uses the shared rows and trace;
  `master_driver/state/app_state.py` seeds the three card variables from the
  shared store and marks them external with their legacy aliases;
  `master_driver/runner/arg_builder.py` builds the card's run flags through the
  shared parameter definition and blocks an invalid sidecar name before a
  batch run. `artwork_extractor/core/extract.py` reads its function defaults
  from the shared specs and states the canonical scope wording. An invalid
  sidecar edit on either surface leaves the saved name untouched, and the
  validation message is plain UI wording rather than a CLI flag name. Tests
  cover the shared parameters, store, legacy fallback, rows, AppState seeding,
  saving and legacy migration, real-window launcher override and saved-store
  lifecycle, card labels and invalid-name blocking, CLI saved defaults and
  overrides, launcher given markers, recursive-scan loader lock, CLI
  preference lock and driver handshake, with the moved `test_cli.py` covering
  the command group; `tests/test_parameter_parity.py` moves Artwork Extractor
  to `live` with its three-control contract and adds
  `artwork_extractor.core.parameters` to the external card settings lock. The
  Artwork Extractor and Master Driver guides, suite overview, presentation and
  CLI reference are updated with their DOCX files and a rebuilt Setup figure;
  the changed-in baseline and plan decision log are updated; the real
  `audio_suite_config.json` was not edited.
- **Library Statistics Dashboard parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-9).** New
  `library_stats/core/parameters.py` holds the seven ordered specs (`SCAN_MODE`,
  `EXPORT_CSV`, `EXPORT_JSON`, `EXPORT_M3U`, `EXPORT_HTML`, `EXPORT_REKORDBOX`,
  `CAMELOT`), their canonical labels (`Scan Mode:`, the five
  `Export ... (optional):` rows, `Camelot column`), shared saved keys
  (`library_stats_incremental`, `library_stats_export_csv`,
  `library_stats_export_json`, `library_stats_export_m3u`,
  `library_stats_export_html`, `library_stats_export_rekordbox`,
  `library_stats_camelot`), defaults, mode choices, `ExportFileDialog`
  metadata in `EXPORT_FILES`, `EXPORT_KEYS`, `EXPORT_FLAGS`,
  `EXPORT_FLAG_TO_KEY`, `CAMELOT_ON_FLAG`, `CAMELOT_OFF_FLAG`,
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES`, normalisers, mode-to-flag, camelot-flag and
  cache-flag helpers and `mode_error`. New
  `library_stats/utils/config.py` reads and saves all seven values through
  `suite_config.load_tool_preference` with the old nested card keys as
  fallback and exposes `PREFERENCE_SAVERS`, `SAVED_RUN_VALUES` and
  `resolve_run_settings`, wired into the command line. New
  `library_stats/ui/rows.py` shares the Scan Mode
  choice row, five export rows with the shared save-dialog title, extension
  and filter, Camelot switch and idempotent
  `trace_window_preferences`/`trace_card_preferences`.
  `library_stats/app.py` seeds all seven variables from the shared store,
  applies only given launcher flags through one `_apply_run_values` helper
  driven by `mode_given` and `*_given` markers before installing traces,
  writes exports from `EXPORT_KEYS` and `EXPORT_FILES` metadata, uses the
  shared rows and dialogs, removes the `Export (optional)` LabelFrame heading
  and its `_browse_export` helper, keeps `DriverControlsPanel`'s standard
  `Mode:` strip bound to a new `run_mode` variable (Live Update by default;
  `--dry`/`--live` seed it for that run only), puts `Scan Mode:` in its own
  `scan_mode_row` below the strip, skips the export files on a Dry Run with
  the status `Dry run: export files not written.`, adds the Scan Mode to the
  run report header, and passes `parsed` from `main()`.
  `library_stats/ui/rows.py` adds `LABEL_WIDTH`, the caption column that fits
  the longest label, as the default for `scan_mode_row` and `export_rows`,
  used by the window and the card. `library_stats/utils/cli_args.py` moves
  the scan-mode constants to the shared definition, derives its export
  options and mode flags from `EXPORT_FLAG_TO_KEY` and `MODE_FLAGS`, accepts
  `--no-camelot` as well as `--camelot`, and records `mode_given`,
  `run_mode_given`, `camelot_given` and per-export given flags.
  `library_stats/cli.py` derives the Camelot default from the shared
  spec, adds `--no-camelot`, and resolves the saved mode, CSV/JSON export paths
  and Camelot tick through `resolve_run_settings` when the matching explicit
  option is omitted. A saved Camelot tick is suppressed for m3u and Rekordbox
  XML exports, while an explicit `--camelot` for them is still refused; the
  lock registers `resolve_run_settings` and its option groups in
  `tests/test_cli_preference_lock.py`.
  `master_driver/ui/cards/library_stats_card.py` uses the shared rows and
  dialogs; `master_driver/state/app_state.py` seeds the seven card variables
  from the shared store and marks them external with their legacy aliases;
  `master_driver/runner/arg_builder.py` maps the card mode through the shared
  helper, sends `--camelot` or `--no-camelot` explicitly, and builds the five
  export flags from `EXPORT_FLAGS` and `STATE_VARIABLES`. Tests cover the
  shared parameters, store, legacy fallback, rows, Browse saving, AppState
  seeding, saving and legacy migration, card labels, launcher `--no-camelot`
  run-only override, CLI-args given flags, CLI saved defaults and overrides,
  saved Camelot with M3U/Rekordbox exports, explicit Camelot refusal, opposite
  saved-mode overrides, runner mapping and driver handshake;
  `tests/test_parameter_parity.py` moves Library Statistics Dashboard to
  `live` with its seven-control contract (the window strip is read from
  `DriverControlsPanel`), shared export dialogs and run-only launcher test,
  and adds `library_stats.core.parameters` to the external card settings lock.
  The Library Statistics and Master Driver guides and the CLI reference are
  updated with DOCX files and a rebuilt Setup figure; the changed-in baseline
  and plan decision log are updated; the real `audio_suite_config.json` was
  not edited.
- **Duplicate Finder parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-8).** New
  `duplicate_finder/core/parameters.py` holds the four ordered specs
  (`EXACT_MODE`, `THRESHOLD`, `DISPOSITION`, `QUARANTINE_DIR`), their
  canonical labels (`Exact matching:`, `Similarity threshold:`, `On
  duplicate:`, `Quarantine folder:`), shared saved keys
  (`duplicate_exact_mode`, `duplicate_threshold`, `duplicate_disposition`,
  `duplicate_quarantine_dir`), defaults, choices, the 0.02-0.40 bounds with
  0.01 step, `QUARANTINE_DIALOG_TITLE`, `QUARANTINE_HINT`, `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`,
  normalisers and `option_errors`/`options_error` built on
  `slider_value_error`. New `duplicate_finder/utils/config.py` reads and saves
  all four values through `suite_config.load_tool_preference` with the old
  nested card keys as fallback and exposes `PREFERENCE_SAVERS`,
  `SAVED_RUN_VALUES` and `resolve_run_settings`. New
  `duplicate_finder/ui/rows.py` shares the exact-mode and disposition choice
  rows, threshold slider, disposition hint built on `wrapping_caption_label`,
  quarantine folder row with shared Browse text and dialog helper, quarantine
  hint, canonical disposition greying/disable trace, and idempotent
  `trace_window_preferences`/`trace_card_preferences`.
  `duplicate_finder/ui/setup_tab.py` drops the `Comparison` group heading and
  uses the shared rows in the scrolling column; `duplicate_finder/ui/app.py`
  seeds all four variables from the saved store, applies only given launcher
  flags for the run, passes `apply_app_specific=False`, installs traces after
  the CLI apply, applies the seeded disposition to the folder row, uses the
  shared Browse helper and validates the threshold through the shared slider
  rule. `duplicate_finder/utils/cli_args.py` returns a typed
  `DuplicateFinderArgs` with `*_given` markers and refuses out-of-range,
  off-step or unknown option values; `duplicate_finder/cli.py` takes defaults
  and choices from the shared specs, loads saved values for omitted options,
  refuses bad slider values through `slider_option_callback`, resolves and
  trims the effective values and never writes the store.
  `master_driver/ui/cards/duplicate_finder_card.py` uses the shared rows,
  captions and preference traces; `master_driver/state/app_state.py` seeds all
  four variables and declares them external with their aliases;
  `master_driver/runner/arg_builder.py` emits all four options explicitly,
  including a blank `--quarantine-dir`. `tests/test_parameter_parity.py` adds
  `EXPECTED_DUPLICATE_FINDER`, `TestDuplicateFinderParity` and makes
  Duplicate Finder live; `tests/test_cli_preference_lock.py` adds its CLI
  reader with module-specific option requirements;
  `tests/test_driver_handshake_contract.py` adds the card option round trip;
  new `duplicate_finder/tests/test_parameters.py`, `test_config.py` and
  `test_rows.py`; expanded setup-tab, app, CLI-args, CLI, card, AppState,
  runner, parity, guide-link and duplicate-threshold tests cover the shared
  store, legacy fallback, canonical rows and hints, Browse text and dialog,
  run-only launcher overrides, startup no-save path, user-edit saving,
  disposition greying, off-step refusal and explicit blank folder. The
  Duplicate Finder and Master Driver guides and the CLI reference are updated
  with DOCX files and a rebuilt window figure; the changed-in baseline and
  plan decision log are updated; the real `audio_suite_config.json` was not
  edited.
- **Spectral Viewer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-7).** New
  `spectral_viewer/core/parameters.py` holds the seven ordered specs
  (`OUTPUT_DIR`, `START_S`, `END_S`, `MAX_FREQ`, `DB_RANGE`, `N_FFT`, `CMAP`),
  their canonical labels (`Export folder (optional):`, one `Time (s):` row for
  start and end, `Max frequency (Hz):`, `Colour range (dB):`, `FFT size
  (samples):`, `Colour map:`), shared saved keys (`spectral_output_dir`,
  `spectral_start_s`, `spectral_end_s`, `spectral_max_freq`,
  `spectral_db_range`, `spectral_n_fft`, `spectral_cmap`), defaults, bounds,
  steps, colour-map choices, `OUTPUT_DIALOG_TITLE`, `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`, the
  normalisers and `window_error` (moved from `cli_args.py`, which re-exports
  it with the bounds). New `spectral_viewer/utils/config.py` reads and saves
  all seven values through `suite_config.load_tool_preference` with the old
  nested card keys as fallback and exposes `PREFERENCE_SAVERS`. It also
  exposes `format_window_value` and `resolve_run_settings` so the window,
  CLI and batch export share value formatting, saved-value resolution and
  window validation. New
  `spectral_viewer/ui/rows.py` shares the export folder row with Browse
  dialog, one-row time window, max-frequency row, colour-range and FFT-size
  sliders, colour-map choice, validation caption built on the shared
  `wrapping_caption_label`, `browse_export_folder` and idempotent
  `trace_window_preferences`/`trace_card_preferences`.
  `spectral_viewer/ui/controls.py` and `spectral_viewer/app.py` seed all seven
  variables from the saved store, apply only given launcher flags for the run,
  install traces after that override, remove the `_output_dir` attribute, use
  the shared export-folder row and dialog title, show the shared validation
  caption, refuse an invalid window (including a negative start) before
  rendering, use saved fallbacks in `export_batch`, and pass `parsed` from
  `main()`. `spectral_viewer/utils/cli_args.py` returns a typed record with
  `*_given` markers and checks `N_FFT`/`DB_RANGE` through `slider_value_error`
  instead of clamping; `spectral_viewer/cli.py` takes defaults and choices
  from the shared specs, loads saved preferences for omitted `--output-dir`,
  `--n-fft`, `--start`, `--end`, `--max-freq`, `--db-range` and `--cmap`,
  refuses off-step or out-of-range slider values through the shared Click
  `slider_option_callback` in `audio_suite_shared/cli_base.py` (also adopted
  by Restoration, Audio Joiner, Lyrics Manager and the shared analysis CLI
  used by Key Detector and Mood Analyzer), refuses a negative `--end` with
  the shared window message, names the failing option in window errors,
  validates the resolved window and never writes the store.
  `audio_suite_shared/ui_rows.py` adds
  `traced_caption_label` (used by the Waveform Editor and Spectral Viewer
  rows) and an optional `entry_width` on `folder_entry_row` for the narrow
  Spectral Viewer panel.
  `master_driver/ui/cards/spectral_viewer_card.py` uses the shared rows,
  caption and preference traces;
  `master_driver/state/app_state.py` seeds all seven variables and declares
  them external with their aliases. `tests/test_parameter_parity.py` adds
  `EXPECTED_SPECTRAL_VIEWER`, `TestSpectralViewerParity` (including a
  real-window trace lifecycle test) and makes Spectral Viewer live;
  `tests/test_cli_preference_lock.py` adds its CLI readers;
  `tests/test_driver_handshake_contract.py` adds the card option round trip;
  new `spectral_viewer/tests/test_parameters.py`, `test_config.py` and
  `test_rows.py`; expanded app, CLI-args, CLI, card and AppState tests cover
  the shared store, legacy fallback, canonical rows, caption and its position
  under the typed fields, run-only overrides, startup no-save path, saved
  export-folder Browse, omitted-option effective values, all seven override
  values, `parsed.folder_path` seeding, batch export with saved values,
  refusal of a saved-invalid batch window, named CLI window errors, matching
  non-numeric caption/Render messages and slider refusal. The guard locks
  `resolve_run_settings` in the preference lock to all seven options. The
  Spectral Viewer and Master Driver guides and the CLI reference are updated with
  DOCX files and window figure; the presentation wording, changed-in baseline
  and plan decision log are updated; the real `audio_suite_config.json` was
  not edited.
- **Waveform Editor parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-6).** New
  `waveform_editor/core/parameters.py` holds the four ordered specs
  (`EDIT_SCRIPT`, `IN_PLACE`, `OUTPUT_FOLDER`, `OUTPUT_FORMAT`), their
  canonical labels (`Edit script:`, `Rewrite source files in place`,
  `Output folder (optional):`, `Output format:`), shared saved keys
  (`waveform_edits`, `waveform_in_place`, `waveform_output_dir`,
  `waveform_format`), defaults, format choices, the shared
  `OUTPUT_DIALOG_TITLE`, `GROUP_OUTPUT`, `INTERACTIVE_NOTE`,
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES`, normalisers, the format choices/default and
  `options_error` (moved from `file_processor.py`, which re-exports them). New
  `waveform_editor/utils/config.py`
  reads and saves all four values through `suite_config.load_tool_preference`
  with the old nested card keys as fallback and exposes `PREFERENCE_SAVERS`.
  New `waveform_editor/ui/rows.py` shares the edit-script row, in-place switch,
  output folder row with Browse dialog, format choice row, validation caption
  built on the shared `wrapping_caption_label` (now also used by Stem
  Separator), `browse_output_folder` and idempotent
  `trace_window_preferences`/`trace_card_preferences`. `waveform_editor/app.py`
  seeds all four variables from the saved store, applies only given launcher
  flags for the run, installs traces after the CLI apply, removes the
  run-start and Browse bulk saves, puts the Output group after Edit, and parses
  argv with `parse_cli_args` before Tk in `main()`.
  `waveform_editor/utils/cli_args.py` returns a typed `WaveformEditorArgs`
  record with `*_given` markers and adds `--no-in-place` (last spelling wins)
  while keeping `--edit` required, validating the CLI's effective run values
  and checking only the path and explicit flags for a window launch so saved
  transitional values never block opening the window; `waveform_editor/cli.py`
  takes its choices and defaults
  from the shared specs, loads saved preferences for omitted `--output-dir`,
  `--format` and in-place switch, accepts `--no-in-place`, and never writes the
  store. `master_driver/ui/cards/waveform_editor_card.py` uses the shared rows,
  validation caption, interactive note and preference traces;
  `master_driver/state/app_state.py` seeds all four variables in
  `_init_waveform_editor` and declares them external with their aliases;
  `master_driver/runner/arg_builder.py` emits all four settings explicitly,
  including `--no-in-place` and blank `--output-dir`, from the shared spec
  defaults. `tests/test_parameter_parity.py` adds `EXPECTED_WAVEFORM_EDITOR`,
  `TestWaveformEditorParity` and makes Waveform Editor live;
  `tests/test_cli_preference_lock.py` adds its CLI readers; new
  `waveform_editor/tests/test_parameters.py`, `test_config.py` and
  `test_rows.py`; expanded controls, CLI-args, CLI, app, card, runner, AppState
  and utility-card-option-parity tests cover the shared store, legacy fallback,
  canonical rows, caption, real window/card lifecycle, run-only overrides and
  path launches with saved partial scripts or conflicting options.
  The Waveform Editor and Master Driver guides and the CLI reference are
  updated with their DOCX files and window figure; the changed-in baseline and
  the plan decision log are updated; the real `audio_suite_config.json` was not
  edited.
- **Stem Separator parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-5).** New
  `stem_separator/core/parameters.py` holds the fifteen ordered specs
  (`RECURSIVE`, `OUTPUT`, `FORMAT`, `BIT_DEPTH`, `SAMPLE_RATE`, `MODEL`,
  `DEVICE`, `TWO_STEM`, `VOCALS`, `DRUMS`, `BASS`, `OTHER`, `GUITAR`, `PIANO`,
  `MIX`), their canonical labels, shared saved keys (`stem_recursive`,
  `stem_separator_output_dir`, `stem_separator_format`,
  `stem_separator_bit_depth`, `stem_separator_sample_rate`,
  `stem_separator_model`, `stem_separator_device`,
  `stem_separator_two_stem`, `stem_separator_vocals`, `stem_separator_drums`,
  `stem_separator_bass`, `stem_separator_other`, `stem_separator_guitar`,
  `stem_separator_piano`, `stem_separator_mix`), defaults, choices, the shared
  `OUTPUT_DIALOG_TITLE`, `GROUP_TITLES` (`Output`, `Model and device`,
  `Stems`), `SIX_STEM_LIST`, `REQUIRED_HINT` built from `SIX_STEM_NAMES`,
  `STEM_SPECS`, `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the normalisers. New
  `stem_separator/utils/config.py` reads and saves all fifteen values through
  `suite_config.load_tool_preference` with the old nested card keys as
  fallback and exposes `load_stems()` and `PREFERENCE_SAVERS`. New
  `stem_separator/ui/rows.py` shares the group headings, output row, choice
  rows, device row, self-wrapping required caption, two-stem and mix switches,
  three-column × two-row stem grid with model/two-stem enable sync, and
  idempotent `trace_window_preferences`/`trace_card_preferences`.
  `stem_separator/ui/setup_tab.py` builds the shared rows and grid;
  `stem_separator/app.py` seeds all fifteen variables from the saved store,
  applies only given launcher flags for the run, installs traces after the CLI
  apply, removes the run-start and Browse bulk saves, and `main()` parses argv
  with the shared helper before Tk starts.
  `stem_separator/utils/cli_args.py` returns a typed `StemSeparatorArgs` record
  with `*_given` and `live_mode_given` markers and adds `--no-two-stem` and
  `--no-mix`; `stem_separator/cli.py` takes defaults and choices from the
  shared specs, loads saved preferences for omitted options, uses saved
  `load_stems()`, accepts an omitted `--output-dir` with a clear blank-output
  error, and never writes the store.
  `master_driver/ui/cards/stem_separator_card.py` uses the shared rows, group
  headings, required caption, grid and preference traces;
  `master_driver/state/app_state.py` seeds all fifteen variables in
  `_init_stem_separator_vars` plus the shared scope and declares them external
  with their aliases; `master_driver/runner/arg_builder.py` updates the blank
  output message, emits explicit `--two-stem`/`--no-two-stem` and
  `--mix`/`--no-mix` switches, and keeps the recursion pair.
  `tests/test_parameter_parity.py` adds `EXPECTED_STEM_SEPARATOR`,
  `TestStemSeparatorParity` and makes Stem Separator live;
  `tests/test_cli_preference_lock.py` adds its ten CLI readers;
  `tests/test_stem_separator_device_parity.py` locks the explicit negative
  switches. New `stem_separator/tests/test_parameters.py`, `test_config.py`
  and `test_rows.py`; expanded setup-tab, CLI-args, CLI, app, guide-links,
  card, runner, launcher, AppState and utility-card-option-parity tests cover
  the shared store, legacy fallback, canonical rows, grid, caption, real
  window/card lifecycle and run-only overrides. Guides, DOCX files and the
  taller Stem Separator setup figure are updated; buyer figures, the changed-in
  baseline and the plan decision log are updated; the real
  `audio_suite_config.json` was not edited.
- **Audio Joiner parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-4).** New
  `audio_joiner/core/parameters.py` holds the five ordered specs (`ORDER`,
  `OUTPUT`, `GAP`, `CROSSFADE`, `COPY`), their shared labels, saved keys
  (`audio_joiner_order`, `audio_joiner_output`, `audio_joiner_gap_ms`,
  `audio_joiner_crossfade_ms`, `audio_joiner_copy`), defaults, slider bounds
  and step, the shared output dialog constants (`OUTPUT_DIALOG_TITLE`,
  `OUTPUT_DIALOG_EXTENSION`, `OUTPUT_DIALOG_FILETYPES`), the `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and
  `SLIDER_NORMALIZERS` maps, the normalisers and re-exported
  `canonical_slider_text`/`slider_value_error`. New
  `audio_joiner/utils/config.py` reads and saves the five values through
  `suite_config.load_tool_preference` with the old nested card keys as fallback
  and exposes `PREFERENCE_SAVERS`. `audio_joiner/core/join.py` adds
  `available_order()`, which lists the saved order's names first and the rest of
  the folder sorted. New `audio_joiner/ui/rows.py` shares the ordered segment
  editor, name-text helpers, Move up/Move down/Reload button row, output row,
  stream-copy switch, Browse save dialog and idempotent preference tracers.
  The editor's Move up, Move down and Reload logic is one `SegmentEditor`
  helper used by both the window and the card, and the shared ordered-list row
  takes an optional vertical scrollbar that the Audio Joiner list enables.
  `audio_joiner/app.py` seeds its variables from the saved store, applies only
  given launcher flags for the run, installs traces after the CLI apply,
  auto-starts only on `--start`, and uses the shared rows and output dialog.
  `audio_joiner/utils/cli_args.py` records `*_given` flags and
  `live_mode_given`, makes the last `--copy`/`--no-copy` win while skipping
  option values, and checks and canonicalizes sliders through the shared
  definition; `audio_joiner/cli.py` takes its Click defaults from the specs,
  loads saved preferences when options are omitted, validates every slider,
  and leaves the store untouched.
  `master_driver/ui/cards/audio_joiner_card.py` uses the shared editor, rows,
  dialog and traces (cleaning up its variable traces on destroy);
  `master_driver/ui/cards/_card_base.py` gives `add_file_row` an optional
  `label_width`; `master_driver/state/app_state.py` seeds the five variables in
  `_init_audio_joiner` and declares them external with their aliases; and
  `master_driver/runner/arg_builder.py` adds `_build_audio_joiner_args`, which
  resolves the card order against the folder, sends empty order and output
  values explicitly, and always emits the gap, crossfade and copy choices;
  `cli_helpers.mode_flag_given` and `parse_driver_handshake` skip named option
  values, so a value that spells a flag is not read as that flag.
  `tests/test_parameter_parity.py` adds `EXPECTED_AUDIO_JOINER` and
  `TestAudioJoinerParity` and makes Audio Joiner live;
  `tests/test_cli_preference_lock.py` adds the five CLI readers. New
  `audio_joiner/tests/test_parameters.py`, `test_config.py` and `test_rows.py`;
  expanded CLI-args, CLI, app, join, card, runner and AppState tests cover the
  shared store, legacy fallback, real-window/card lifecycle and run-only
  overrides. Guides, DOCX files and the Audio Joiner setup figure are updated;
  the changed-in baseline and plan decision log are updated; the real
  `audio_suite_config.json` was not edited.
- **Tag Field Updater parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-3).** New
  `tag_field_updater/core/parameters.py` holds the five ordered specs
  (`RULE_TEMPLATE`, `ACTION_GROUP`, `FILENAME_MODE`, `PATTERNS`,
  `ONLY_FILL_BLANKS`), their shared labels, saved keys
  (`tag_field_updater_rule_template`, `tag_field_updater_action_group`,
  `tag_field_updater_filename_mode`, `tag_field_updater_patterns`,
  `tag_field_updater_only_fill_blanks`), defaults, `DEFAULT_PATTERNS_TEXT`,
  `REQUIRED_HINT`, `DRY_RUN_NOTE`, `MANAGEMENT_BUTTONS`, `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the
  name, switch and pattern normalisers. New `tag_field_updater/ui/rows.py`
  shares the rule-template, saved-group, filename-switch, required-hint,
  multi-line pattern-editor, blank-fill and dry-run-note builders plus
  `load_group_values`, `save_group`, `split_pattern_lines` and idempotent
  `trace_preferences`. `tag_field_updater/utils/config.py` reads and saves the
  five values through `suite_config.load_shared_preference` with the old
  nested card keys as fallback and exposes `PREFERENCE_SAVERS`.
  `tag_field_updater/ui/setup_tab.py` builds the flat shared rows, and
  `tag_field_updater/ui/app.py` seeds variables from the saved store, applies
  only given CLI flags for the run, installs traces after the CLI apply and
  saves user edits. `master_driver/ui/cards/tag_field_updater_card.py` uses
  the same rows, management buttons and actions; `master_driver/state/app_state.py`
  seeds the five variables from the shared store and declares them external
  with their aliases; `master_driver/runner/arg_builder.py` emits an explicit
  `--only-fill-blanks` or `--overwrite` for every launch.
  `tag_field_updater/utils/cli_args.py` records `*_given` flags and defaults
  from the specs; `tag_field_updater/cli.py` uses the saved active source and
  fill choice when options are omitted and leaves the store untouched.
  `tests/test_parameter_parity.py` adds `EXPECTED_TAG_FIELD_UPDATER`,
  `TestTagFieldUpdaterParity` and makes all 33 surfaces live;
  `tests/test_cli_preference_lock.py` adds the four CLI readers. New
  `tag_field_updater/tests/test_parameters.py` and `test_rows.py`; expanded
  config, CLI-args, CLI, app, card, app-state and runner tests cover the shared
  store, legacy fallback, real-window/card lifecycle and run-only overrides.
  Guides, DOCX files and the Tag Field Updater figure are updated; buyer
  figures, the changed-in baseline and the plan decision log are updated; the
  real `audio_suite_config.json` was not edited.
- **Spectral Repair parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-2).** New
  `spectral_repair/core/parameters.py` holds the seven ordered specs
  (`OPERATION`, `BAND`, `TIME_START`, `TIME_END`, `ATTENUATION`, `METHOD`,
  `N_FFT`), their shared labels, saved keys (`spectral_repair_op`,
  `spectral_repair_band`, `spectral_repair_start`, `spectral_repair_end`,
  `spectral_repair_db`, `spectral_repair_method`, `spectral_repair_n_fft`),
  defaults taken from `RepairSettings()`, the `-60..-1` dB and `256..16384`
  sample bounds and steps, `EDITOR_OPERATIONS`, `BATCH_OPERATIONS`,
  `EDITOR_METHODS`, the `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and `SLIDER_NORMALIZERS`
  maps, the normalisers, `TIME_RANGE_HINT` and `REGIONS_CARD_NOTE`. New
  `spectral_repair/utils/config.py` reads and saves the seven values through
  `suite_config.load_shared_preference` on those top-level keys with the old
  nested `card_settings` keys as fallback, keeps failed writes non-fatal and
  exposes `PREFERENCE_SAVERS`. New `spectral_repair/ui/rows.py` re-exports the
  shared spec row builders, adds `time_range_row()` (one `Time (s):` row with
  inline start and end fields and the `0 = to end` rule) and the idempotent
  `trace_preferences()` helper. `spectral_repair/ui/setup_tab.py` builds the
  panel from the specs, drops the `Selection and operation` heading (D6) and
  keeps the Regions list, Add Region and Remove Region window-only.
  `spectral_repair/app.py` seeds the seven variables from the saved store,
  applies only the CLI flags the launcher gave for that run, then installs
  preference traces so a launch saves nothing; `_settings_from_widgets` and
  `master_driver/runner/arg_builder.py` fall back to the spec defaults.
  `master_driver/ui/cards/spectral_repair_card.py` builds the same seven rows,
  adds the Regions card note and traces user edits idempotently.
  `master_driver/state/app_state.py` seeds all seven variables from the shared
  store and declares them externally saved with their legacy aliases.
  `spectral_repair/utils/cli_args.py` derives defaults, choices and bounds
  from the specs, records `*_given` flags and refuses out-of-range or off-step
  values through `slider_value_error`; `spectral_repair/cli.py` uses the saved
  value when an option is omitted and names the offending option on a refusal.
  `tests/test_parameter_parity.py` adds `EXPECTED_SPECTRAL_REPAIR`,
  `TestSpectralRepairParity` and makes Spectral Repair live.
  `tests/test_cli_preference_lock.py` adds the seven reader mappings. New
  `spectral_repair/tests/test_parameters.py`, `test_config.py` and
  `test_rows.py`; expanded setup-tab, CLI-args, CLI and app tests (including
  real-window isolated-config lifecycle, card round trip, run-only CLI
  overrides and trace idempotence) and `TestSpectralRepairSharedPreferences`
  in `master_driver/tests/test_app_state.py` cover the shared store, legacy
  fallback and overrides. Guides, DOCX files and the Spectral Repair figure are
  updated; buyer figures, the changed-in baseline and the plan decision log
  are updated; the real `audio_suite_config.json` was not edited.
- **Restoration parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W4-1).** New
  `restoration/core/parameters.py` holds the nine ordered specs (`RECURSIVE`,
  `STAGES`, `MODE`, `THRESHOLD`, `MAX_RUN`, `CRACKLE_RATIO`,
  `CRACKLE_MAX_MS`, `WOW_DRIFT`, `DEREVERB_RT60`), their shared labels,
  defaults, bounds, steps, choices, saved keys (`restoration_recursive`,
  `restore_stages`, `restore_mode`, `restore_threshold`, `restore_max_run`,
  `restore_crackle_ratio`, `restore_crackle_max_ms`, `restore_wow_drift`,
  `restore_dereverb_rt60`), the `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`, `SLIDER_NORMALIZERS`,
  `STAGES_HINT`, `DIAGNOSE_CARD_NOTE` and the mode, stage and slider
  normalisers. New `restoration/utils/config.py` reads and saves all nine
  settings through `suite_config.load_shared_preference` with the old nested
  card key as fallback, keeps failed writes non-fatal and exposes
  `PREFERENCE_SAVERS`. New `restoration/ui/rows.py` shares the ordered-list
  name helpers, the button row and the idempotent `trace_preferences()` helper
  over a new `ordered_list_row()` builder in `audio_suite_shared/ui_rows.py`.
  `restoration/ui/setup_tab.py` rebuilds the flat Setup tab from the specs: no
  group headings or Chain presets, the shared ordered `Stages:` editor and
  hint, Mode and the six sliders, with Diagnose kept window-only (D6).
  `restoration/ui/app.py` seeds every variable from the shared store, sets
  `SAVE_RUN_SETTINGS_ON_START = False`, starts with an empty stage list (Mode
  only), applies only CLI-given values for that run without saving, installs
  write traces after `_apply_cli_args` through `_persist_preferences`, keeps
  folder-only launches on saved settings, schedules deferred auto-start and
  removes the run-start saves, chain-preset workflow and
  `UniversalCLIHandler` path. `restoration/utils/cli_args.py` adds
  `*_given` flags for the nine settings, mode and diagnose, validates strict
  bounds and steps through `slider_value_error`, rejects explicit empty
  stages and records explicit tokens. `restoration/cli.py` builds its choices
  and defaults from the specs, falls back to saved preferences when an option
  is omitted and validates bounds and steps as usage errors.
  `master_driver/ui/cards/restoration_card.py` replaces the free-text Stages
  entry with the shared ordered editor, labels and sliders from the specs, the
  window hint and card Diagnose note, and idempotent preference and listbox
  traces. `master_driver/state/app_state.py` seeds all nine variables from the
  shared store and declares them external with their legacy aliases.
  `tests/test_parameter_parity.py` adds `EXPECTED_RESTORATION`,
  `TestRestorationParity`, Listbox capture and the
  `restoration.core.parameters` external-card setting entry, and makes
  Restoration live. `tests/test_cli_preference_lock.py` adds the nine loader
  mappings and readers, and `tests/test_recursive_scan_default.py` reads
  Restoration's scope through the loader. New
  `restoration/tests/test_parameters.py` and `test_config.py`; expanded CLI,
  CLI-args, setup-tab, app (including isolated-config real-window lifecycle,
  folder-only, user-edit and deferred auto-start tests), card, AppState,
  parity, recursive-default and preference-lock tests cover the shared store,
  legacy fallback, run-only overrides, user edits and the empty stage default.
  Guides, DOCX files and the Restoration Setup figure are
  updated; buyer figures, the changed-in baseline and the plan decision log
  are updated; the real `audio_suite_config.json` was not edited.
- **Genre Sync parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-10).** New
  `genre_sync/core/parameters.py` holds the shared `RECURSIVE` spec
  (`Include subfolders`, switch, off default, saved key
  `genre_sync_recursive`), `PARAMETERS`, `STATE_VARIABLES`,
  `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS` and `CARD_SETTING_ALIASES`.
  New `genre_sync/ui/rows.py` shares the idempotent `trace_preferences()`
  helper. New `genre_sync/utils/config.py` reads and saves the scope through
  `suite_config.load_shared_preference` with the old nested card key as
  fallback, keeps a failed write non-fatal and exposes `PREFERENCE_SAVERS`.
  `genre_sync/utils/cli_args.py` derives its default from the shared spec and
  records `mode_given` and `recursive_given`. `genre_sync/cli.py` builds
  `--recursive/--no-recursive` from the spec and uses the saved scope when the
  flag is omitted. `genre_sync/ui/setup_tab.py` takes the switch label from the
  spec. `genre_sync/app.py` seeds the scope from the shared store, sets
  `SAVE_RUN_SETTINGS_ON_START = False`, applies only CLI-given mode and scope
  values without saving, installs write traces after `_apply_cli_args`
  through `_persist_preferences` and removes the run-start scope save and the
  `UniversalCLIHandler` path. `master_driver/ui/cards/genre_sync_card.py`
  rebuilds on `build_card_shell`, `add_scope_row` and `GuideLink` with the
  shared label and idempotent preference traces.
  `master_driver/state/app_state.py` seeds `genre_sync_recursive` from the
  shared store and declares it external with its legacy alias.
  `tests/test_parameter_parity.py` adds `EXPECTED_GENRE_SYNC`,
  `TestGenreSyncParity` and the `genre_sync.core.parameters` external-card
  setting entry, and makes Genre Sync live.
  `tests/test_driver_handshake_contract.py` makes
  `genre_sync.utils.cli_args` driven with a card-to-parser round trip (33
  tools, 25 driven, 8 excluded). `tests/test_cli_preference_lock.py` adds
  `load_recursive`, and `tests/test_recursive_scan_default.py` reads Genre
  Sync's scope through the loader. New
  `genre_sync/tests/test_parameters.py` and `test_config.py`; expanded CLI,
  CLI-args, setup-tab, app (including isolated-config real-window lifecycle,
  folder-only, user-edit and deferred auto-start tests), card, AppState,
  parity, recursive-default, preference-lock and handshake tests cover the
  shared store, legacy fallback, run-only overrides and user edits. Guides,
  DOCX files, buyer figures, the changed-in baseline and the plan decision log
  are updated; the real `audio_suite_config.json` was not edited.
- **Tempo Analyzer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-9).** New
  `tempo_analyzer/core/parameters.py` holds the two ordered specs (`RECURSIVE`,
  `SCHEME`), the shared saved keys (`tempo_recursive`, `tempo_scheme`),
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES` and `normalize_scheme()` (an unknown value falls back
  to `Italian`). New `tempo_analyzer/ui/rows.py` shares the idempotent
  `trace_preferences()` helper. `tempo_analyzer/utils/config.py` reads both
  settings through `suite_config.load_shared_preference` with the old nested
  card keys as fallbacks, writes the scope as a boolean and the scheme in
  normalised form, keeps failed preference writes non-fatal, and exposes
  `PREFERENCE_SAVERS`. `tempo_analyzer/utils/cli_args.py` adds `mode_given`,
  `scheme_given` and `recursive_given`, validates schemes from the shared spec
  and records explicit scope and mode tokens. `tempo_analyzer/cli.py` derives
  its scheme choices and recursive default from the specs, offers
  `--recursive/--no-recursive`, reads the saved scheme and scope when those
  flags are omitted, and keeps the existing `Unknown scheme` usage error.
  `tempo_analyzer/app.py` seeds both variables from the shared store, sets
  `SAVE_RUN_SETTINGS_ON_START = False`, applies only CLI-given scheme, scope
  and mode values without saving, installs write traces after `_apply_cli_args`
  through `_persist_preferences`, removes the direct scheme save from
  `_on_scheme_change` and the run-start scope save, and drops the
  `UniversalCLIHandler` path. `tempo_analyzer/ui/setup_tab.py` builds the scheme
  row from `spec_choice_row` with the shared recursive label.
  `master_driver/ui/cards/tempo_card.py` rebuilds on `build_card_shell`,
  `add_scope_row` and `add_spec_choice_row` with the shared label and choices
  and idempotent preference traces. `master_driver/state/app_state.py` seeds
  `tempo_scheme` and `tempo_recursive` from the shared store and declares them
  external with aliases for the legacy nested card keys.
  `tests/test_parameter_parity.py` adds `EXPECTED_TEMPO`, `TestTempoParity` and
  the `tempo_analyzer.core.parameters` external-card-setting entry, and makes
  Tempo Analyzer live. `tests/test_driver_handshake_contract.py` makes
  `tempo_analyzer.utils.cli_args` driven with a card-to-parser round trip (33
  tools, 24 driven, 9 excluded). `tests/test_cli_preference_lock.py` adds
  `load_recursive`, and `tests/test_recursive_scan_default.py` reads Tempo's
  scope through the loader. New `tempo_analyzer/tests/test_parameters.py`;
  rewritten `test_config.py`; expanded CLI, CLI-args, setup-tab, app (including
  isolated-config real-window lifecycle and deferred auto-start), card,
  AppState, parity, recursive-default, preference-lock and handshake tests cover
  the shared store, legacy fallback, run-only overrides and user-edit saves.
  Guides, DOCX files, Tempo's Setup figure and sidecars, buyer figures, the
  changed-in baseline and the plan decision log are updated; the real
  `audio_suite_config.json` was not edited.
- **Lyrics Manager parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-8).** New
  `lyrics_manager/core/parameters.py` holds the seven ordered specs
  (`RECURSIVE`, `PROVIDER`, `TIMEOUT`, `SKIP_EXISTING`, `PLAIN_FALLBACK`,
  `PARALLEL`, `WORKERS`), the shared saved keys (`lyrics_recursive`,
  `lyrics_provider`, `lyrics_request_timeout`, `lyrics_skip_existing`,
  `lyrics_plain_fallback`, `lyrics_parallel_mode`, `lyrics_max_workers`),
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES` and the normaliser functions. The canonical labels
  are `Include subfolders`, `Lyric Source:`, `Request Timeout (s):`,
  `Skip files that already have lyrics`, `Store unsynced lyrics when no
  synced lyrics are available`, `Parallel Processing` and `Workers:`, with
  defaults `False`, `lrclib`, `10.0`, `True`, `True`, `False` and the machine
  worker default capped at 8; the provider choices come from the live
  provider registry (currently `lrclib` and `sidecar`), the timeout is a
  1-60 step-1 slider and workers a 1-8 step-1
  slider on both surfaces. `lyrics_manager/utils/config.py` loads and saves
  all seven settings through `suite_config.load_shared_preference` with the
  old nested card keys as fallbacks and exposes `PREFERENCE_SAVERS`; new
  `lyrics_manager/ui/rows.py` shares `parallel_row()` and the idempotent
  `trace_preferences()`. `ui/setup_tab.py` is rebuilt on `BaseSetupFrame` with
  `spec_choice_row`, `spec_slider_row`, the shared parallel row and the
  canonical labels, so the old ThreadPoolExecutor caption is gone;
  `audio_suite_shared/ui_rows.py` gives spec choice comboboxes the theme
  foreground and background so the new card control passes the contrast lock.
  `master_driver/ui/cards/lyrics_manager_card.py` replaces the free-text
  provider entry with `add_spec_choice_row`, rebuilds the card from the
  shared rows and specs and adds idempotent preference traces.
  `lyrics_manager/app.py` seeds all seven variables from the shared store,
  installs write traces after `_apply_cli_args` so user edits save while CLI
  and launcher overrides stay run-only, applies each value only when the
  parser records its given flag, removes the run-start saves, adds the
  recursive field to presets, sets `SAVE_RUN_SETTINGS_ON_START = False` and
  caps workers in `_cap_workers`, with run starts passing `save=False` and
  slider edits saving through `_on_workers_changed`.
  `lyrics_manager/cli.py` derives every
  option default and type from the specs, refuses out-of-range or off-step
  timeout/worker values through `slider_value_error` in Click callbacks, and
  reads saved parallel and worker values when those flags are omitted.
  `audio_suite_shared/cli_dataclasses.py` adds the given flags and
  `mode_given` to `LyricsArgs`; `lyrics_manager/utils/cli_args.py` sets them
  and validates parsed timeout/worker values with the shared helper.
  `master_driver/state/app_state.py` seeds all seven card variables from the
  shared store and declares them external with aliases for the old nested
  keys. Lyrics Manager joins the driven table in
  `tests/test_driver_handshake_contract.py` with a real builder-to-parser
  round trip for all seven options and display mirrors, bringing the contract
  to 33 tools (23 driven, 10 excluded). `tests/test_parameter_parity.py` adds
  `EXPECTED_LYRICS`, `TestLyricsParity` and the
  `lyrics_manager.core.parameters` external-card-setting entry, and makes
  Lyrics Manager live. New tests: `lyrics_manager/tests/test_parameters.py`
  and `test_config.py`; expanded setup-tab, CLI, CLI-args, app, card,
  AppState, parity, recursive-default, preference-lock and handshake tests
  cover shared saved values, legacy fallback, isolated-config real-window
  lifecycles, folder-only launches, run-only CLI overrides that leave saved
  JSON unchanged through deferred auto-start, user edits and builder-to-parser
  round trips. Guides, the Setup figure, buyer figures, the changed-in
  baseline and the plan decision log are updated.
- **Mood Analyzer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-7).** New
  `mood_analyzer/core/parameters.py` holds the four ordered specs (`RECURSIVE`,
  `DURATION`, `PARALLEL`, `WORKERS`), the shared saved keys
  (`mood_recursive`, `mood_duration`, `mood_parallel_mode`,
  `mood_max_workers`), `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the normaliser
  functions. The canonical labels are `Include subfolders`,
  `Analysis Duration (s):`, `Parallel Processing` and `Workers:`, with defaults
  `False`, `90`, `False` and the machine worker default capped at 8; duration
  is a 10-600 step-10 slider and workers a 1-8 step-1 slider on both surfaces.
  New `mood_analyzer/utils/config.py` loads and saves the settings through
  `suite_config.load_shared_preference` with the old nested card keys
  (`mood_recursive`, `mood_duration`, `mood_parallel`, `mood_workers`) as
  fallbacks and exposes `PREFERENCE_SAVERS`; new `mood_analyzer/ui/rows.py`
  shares `parallel_row()` and the idempotent `trace_preferences()`.
  `ui/setup_tab.py` is rebuilt on `BaseSetupFrame` with `spec_slider_row`, the
  shared parallel row and a duration Guide link, so the window's free-text entries
  and old duration label are gone. `audio_suite_shared/ui_common.py` drops the
  now-unused `AnalysisSetupFrame`, so no shared code renders that old field.
  `master_driver/ui/cards/mood_analyzer_card.py` rebuilds the card from the
  shared rows and specs with idempotent preference traces. `mood_analyzer/app.py`
  seeds all four variables from the shared
  store, installs write traces after `_apply_cli_args` so user edits save while
  CLI and launcher overrides stay run-only, applies each value only when the
  parser records its given flag, removes the run-start scope save, and sets
  `SAVE_RUN_SETTINGS_ON_START = False` so `SuiteApp.start_processing` caps
  workers with `write_back=False` and writes no preference at run start.
  `mood_analyzer/cli.py` and `mood_analyzer/utils/cli_args.py` pass the Mood
  specs to `analysis_cli` so defaults, bounds, step validation and Click
  callbacks derive from the shared definitions. `master_driver/state/app_state.py`
  seeds all four card variables from the shared store and declares them
  external with aliases for the old nested keys. Mood Analyzer joins the
  driven table in `tests/test_driver_handshake_contract.py` with a real
  builder-to-parser round trip for all four options and display mirrors,
  bringing the contract to 33 tools (22 driven, 11 excluded).
  `tests/test_parameter_parity.py` adds `EXPECTED_MOOD`, `TestMoodParity` and
  the `mood_analyzer.core.parameters` external-card-setting entry, and makes
  Mood Analyzer live. New tests: `mood_analyzer/tests/test_parameters.py` and
  `test_config.py`; expanded setup-tab, CLI, CLI-args, app, card, AppState,
  parity, analysis-duration, recursive-default and handshake locks cover shared
  saved values, legacy fallback, isolated-config real-window lifecycles,
  folder-only launches, run-only CLI overrides that leave saved JSON unchanged
  through deferred auto-start, user edits and builder-to-parser round trips.
  Guides, the Setup figure, buyer figures, the changed-in baseline and the plan
  decision log are updated.
- **Key Detector parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-6).** New
  `key_detector/core/parameters.py` holds the four ordered specs (`RECURSIVE`,
  `DURATION`, `PARALLEL`, `WORKERS`), the shared saved keys
  (`key_recursive`, `key_duration`, `key_parallel_mode`, `key_max_workers`),
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES` and the normaliser functions. The canonical labels are
  `Include subfolders`, `Analysis Duration (s):`, `Parallel Processing` and
  `Workers:`, with defaults `False`, `90`, `False` and the machine worker
  default capped at 8; duration is a 10-600 step-10 slider and workers a 1-8
  step-1 slider on both surfaces. New `key_detector/utils/config.py` loads and
  saves the settings through `suite_config.load_shared_preference` with the old
  nested card keys (`key_recursive`, `key_duration`, `key_parallel`,
  `key_workers`) as fallbacks and exposes `PREFERENCE_SAVERS`; new
  `key_detector/ui/rows.py` shares `parallel_row()` and the idempotent
  `trace_preferences()`. `ui/setup_tab.py` is rebuilt on `BaseSetupFrame` with
  `spec_slider_row`, the shared parallel row and a duration Guide link, so the
  window's free-text entries and old duration label are gone.
  `master_driver/ui/cards/key_card.py` rebuilds the card from the shared rows
  and specs with idempotent preference traces. `key_detector/app.py` seeds all
  four variables from the shared store, installs write traces after
  `_apply_cli_args` so user edits save while CLI and launcher overrides stay
  run-only, applies each value only when the parser records its given flag,
  removes the run-start scope save, and sets
  `SAVE_RUN_SETTINGS_ON_START = False` so `SuiteApp.start_processing` caps
  workers with `write_back=False` and writes no preference at run start.
  `audio_suite_shared/analysis_cli.py` adds given fields and optional
  `duration_spec`/`workers_spec` so `parse_analysis_args`,
  `validate_analysis_args` and `analysis_command` derive defaults, bounds,
  step validation and Click callbacks from the shared specs; `key_detector/cli.py`
  and `key_detector/utils/cli_args.py` pass the Key specs and derive defaults
  from them. `master_driver/state/app_state.py` seeds all four card variables
  from the shared store and declares them external with aliases for the old
  nested keys. Key Detector joins the driven table in
  `tests/test_driver_handshake_contract.py` with a real builder-to-parser round
  trip for all four options and display mirrors, bringing the contract to 33
  tools (21 driven, 12 excluded). `tests/test_parameter_parity.py` adds
  `EXPECTED_KEY`, `TestKeyParity` and the `key_detector.core.parameters`
  external-card-setting entry, and makes Key Detector live. New tests:
  `key_detector/tests/test_parameters.py` and `test_config.py`; expanded
  setup-tab, CLI, CLI-args, app, card, AppState, parity, analysis-duration,
  recursive-default and handshake locks cover shared saved values, legacy
  fallback, isolated-config real-window lifecycles, folder-only launches,
  run-only CLI overrides that leave saved JSON unchanged through deferred
  auto-start, user edits and builder-to-parser round trips. Guides, the Setup
  figure, buyer figures, the changed-in baseline and the plan decision log are
  updated.
- **BPM Analyzer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-5).** New
  `bpm_analyzer/core/parameters.py` holds the six ordered specs (`RECURSIVE`,
  `BPM_MIN`, `BPM_MAX`, `DURATION`, `PARALLEL`, `WORKERS`), the shared saved
  keys, `RANGE_LABEL`, `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the normaliser
  functions. The canonical labels are `Include subfolders`,
  `BPM Range (Min - Max):`, `Analysis Duration (s):`, `Parallel Processing` and
  `Workers:`, with defaults `False`, `75`, `175`, `30`, `False` and the machine
  worker default capped at 8. Both surfaces save the settings under
  `bpm_recursive`, `bpm_min`, `bpm_max`, `bpm_duration`, `bpm_parallel_mode`
  and `bpm_max_workers`. New `bpm_analyzer/utils/config.py` loads and saves the
  six settings through `suite_config.load_shared_preference` with the old
  nested card keys (`bpm_recursive`, `bpm_range_min`, `bpm_range_max`,
  `bpm_duration`, `bpm_parallel`, `bpm_workers`) as fallbacks and exposes
  `PREFERENCE_SAVERS`; new `bpm_analyzer/ui/rows.py` shares
  `range_pair_row()`, `parallel_row()` and the idempotent
  `trace_preferences()`. `ui/setup_tab.py` builds the canonical rows from the
  specs, replaces the worker Entry with the shared 1-8 slider and drops the
  ProcessPoolExecutor caption. `app.py` seeds all six variables from the
  shared store, installs write traces after `_apply_cli_args` so user edits
  persist and CLI/driver overrides stay run-only, applies each value only when
  the parser records its given flag, passes `apply_app_specific=False` to
  `UniversalCLIHandler`, removes the run-start scope save, schedules any
  auto-start from the handler's `should_auto_start`, and passes
  `write_back=False` to `cap_typed_workers` at run start so capping cannot
  change or save a preference. `utils/cli_args.py` adds `bpm_min_given`,
  `bpm_max_given`, `duration_given`, `parallel_mode_given`,
  `max_workers_given` and `recursive_given`, sets each only on a successful
  parse, and takes its defaults from the specs; `cli.py` derives its defaults
  and help from the same specs, declares its own `--workers` option with the
  spec default; `audio_suite_shared/cli_dataclasses.py` builds `BPMArgs`
  defaults from the shared constants and adds the six given fields;
  `audio_suite_shared/constants.py` adds `DEFAULT_BPM_MIN` and
  `DEFAULT_BPM_MAX`; `audio_suite_shared/ui_common.py` adds
  `write_back: bool = True` to `cap_typed_workers`. The card is rebuilt from
  the shared rows and specs with idempotent shared-store traces;
  `master_driver/state/app_state.py` seeds all six variables from the shared
  config and declares them external with aliases for the old nested keys. The
  tool joins the driven table in `tests/test_driver_handshake_contract.py`
  with a real builder-to-parser round trip for all six options and display
  mirrors, bringing the contract to 33 tools (20 driven, 13 excluded).
  `tests/test_parameter_parity.py` adds `EXPECTED_BPM`, `TestBPMParity` and
  the `bpm_analyzer.core.parameters` external-card-setting entry, and makes
  BPM Analyzer live. New tests: `bpm_analyzer/tests/` `test_parameters.py` and
  `test_config.py`; expanded setup-tab, CLI, CLI-args, app, card, AppState,
  recursive-default and handshake locks cover shared saved values, legacy
  migration, folder-only launches, CLI overrides that leave saved JSON
  unchanged through the deferred auto-start and user edits after launch.
  Guides, the Setup figure, buyer figures, the changed-in baseline and the
  plan decision log are updated.
- **Album Art Sync parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-4).** New
  `album_art_sync/core/parameters.py` holds the five ordered specs
  (`RECURSIVE`, `EMBED_SIZE`, `MIN_DIMENSION`, `MATCH_THRESHOLD`, `PURGE`), the
  shared saved keys, `EMBED_SIZE_RANGE_TEXT`, the numeric validation bounds,
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES` and the normaliser functions. The canonical labels are
  `Include subfolders`, `Embedded Res:`, `Min Image Dimension (px):`,
  `Album Match Threshold:` and `Purge Hidden System Art`, with default values
  `False`, `800`, `500`, `0.85` and `True`; both surfaces save the settings under
  `album_art_sync_recursive`, `album_art_sync_embed_size`,
  `album_art_sync_min_dimension`, `album_art_sync_match_threshold` and
  `album_art_sync_purge`. New `album_art_sync/utils/config.py` loads and saves
  the five settings through `suite_config.load_shared_preference` with the old
  nested card keys (`art_sync_recursive`, `art_res`, `art_min_dim`,
  `art_match_threshold`, `art_purge`) as fallbacks and exposes
  `PREFERENCE_SAVERS`; new `album_art_sync/ui/rows.py` shares
  `switch_button()` and the idempotent `trace_preferences()`. `ui/main_tabs.py`
  is rebuilt on `BaseSetupFrame` with flat rows, spec-backed choice sliders and
  the purge switch, and no Configuration group. `app.py` seeds all five
  variables from the shared store, installs write traces after `_apply_cli_args`
  so user edits persist and CLI/driver overrides stay run-only, applies each
  value only when the parser records its given flag, keeps validated
  minimum-dimension and threshold flags between or beyond the slider stops for
  the run via `min_dimension_text()` / `match_threshold_text()`, passes
  `apply_app_specific=False` to `UniversalCLIHandler`, removes the run-start
  scope save, and schedules any auto-start from the handler's
  `should_auto_start`. `utils/cli_args.py` adds `embed_size_given`, `purge_given`,
  `min_art_dimension_given`, `album_match_threshold_given` and
  `recursive_given`, takes its defaults and validation bounds from the specs,
  and keeps the last purge spelling; `cli.py` derives its defaults and help
  from the same specs; `config/settings.py` and `core/pipeline.py` take their
  remaining defaults from the specs instead of repeating them.
  `master_driver/ui/cards/art_card.py` rebuilds the card from the shared rows
  with the spec-owned scope label, canonical labels, purge `switch_button` and
  idempotent shared-store traces; `master_driver/state/app_state.py` seeds all
  five variables from the shared config and declares them external with
  aliases for the old nested keys. Album Art Sync joins the driven table in
  `tests/test_driver_handshake_contract.py`, with a real builder-to-parser
  round trip for all five options and the display mirrors.
  `tests/test_parameter_parity.py` adds `EXPECTED_ALBUM_ART_SYNC`,
  `TestAlbumArtSyncParity` and the `album_art_sync.core.parameters`
  external-card-setting entry, and makes Album Art Sync live. New tests:
  `album_art_sync/tests/` `test_parameters.py`, `test_config.py` and
  `test_app.py`; expanded app, CLI, CLI-args, setup-tab, card, AppState,
  recursive-default and handshake locks cover shared saved values, legacy
  migration, folder-only launches, CLI overrides that leave saved JSON
  unchanged through the deferred auto-start and user edits after launch.
  Guides, the Setup figure, buyer figures, the changed-in baseline and the
  plan decision log are updated.
- **Album Genre Tagger parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-3).** New
  `album_genre_tagger/core/parameters.py` holds the two ordered specs
  (`RECURSIVE`, `MIN_COVERAGE`), the shared saved keys,
  `STATE_VARIABLES`, `WINDOW_VARIABLES`, `EXTERNAL_CARD_SETTINGS`,
  `CARD_SETTING_ALIASES` and `normalize_min_coverage()`. The coverage label is
  the window wording `Minimum Coverage (%):`, with bounds 0-100 and default 50,
  and both surfaces save the settings under `album_genre_recursive` and
  `album_genre_coverage`. New `album_genre_tagger/utils/config.py` loads and
  saves the settings through `suite_config.load_shared_preference` with the old
  nested card keys as fallbacks and exposes `PREFERENCE_SAVERS`; new
  `album_genre_tagger/ui/rows.py` shares the write-trace helper. `app.py` loads
  both settings from the shared store, installs write traces after
  `_apply_cli_args` so user edits persist and CLI/driver overrides stay
  run-only, applies each value only when the parser records its given flag,
  passes `apply_app_specific=False` to `UniversalCLIHandler`, and removes the
  run-start scope save. `utils/cli_args.py` adds `min_coverage_given` and
  `recursive_given`, takes its defaults and validation from the specs;
  `cli.py` derives its default, range and help from the same specs. The
  standalone Setup tab uses `spec_slider_row()`. `master_driver/ui/cards/`
  `album_genre_card.py` rebuilds the card from the shared rows with the
  spec-owned scope label, the canonical coverage label and idempotent
  shared-store traces; `master_driver/state/app_state.py` seeds both variables
  from the shared config and declares them external with aliases for the old
  nested keys. Album Genre Tagger joins the driven table in
  `tests/test_driver_handshake_contract.py`, with a real builder-to-parser
  round trip for its coverage and scope options. `tests/test_parameter_parity.py`
  adds `EXPECTED_ALBUM_GENRE`, `TestAlbumGenreParity` and the
  `album_genre_tagger.core.parameters` external-card-setting entry, and makes
  Album Genre Tagger live. New tests: `album_genre_tagger/tests/`
  `test_parameters.py` and `test_config.py`; expanded app, CLI, CLI-args,
  setup-tab, card, AppState, recursive-default and handshake locks cover
  shared saved values, legacy migration, folder-only launches, CLI overrides
  that leave saved JSON unchanged through the deferred auto-start and user
  edits after launch. Guides, buyer figures, the changed-in baseline and the
  plan decision log are updated.
- **ReplayGain Analyzer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-2).** New
  `replaygain_analyzer/core/parameters.py` holds the four ordered specs
  (`RECURSIVE`, `TARGET_LUFS`, `TAG_MODE`, `APPLY_GAIN`), the shared saved
  keys, `TARGET_LUFS_CHOICES`, `TARGET_LUFS_RANGE_TEXT`,
  `TARGET_LUFS_DEFAULT_VALUE`, `STATE_VARIABLES`, `WINDOW_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`,
  `normalize_target_lufs()` and `normalize_tag_mode()`. New
  `replaygain_analyzer/utils/config.py` loads and saves the four settings
  through `suite_config.load_shared_preference` with the old nested card keys
  (`rg_recursive`, `rg_lufs`, `rg_tag_mode`, `rg_apply_gain`) as fallbacks and
  exposes `PREFERENCE_SAVERS`. New `replaygain_analyzer/ui/rows.py` adds
  `switch_button()` and `trace_preferences()`, used by the Setup tab and the
  card. `setup_tab.py` builds the Target LUFS Level slider, Tag format choice
  and lossless MP3 switch from the shared specs; `app.py` seeds all four
  variables from the shared store, installs write traces after
  `_apply_cli_args` so user edits persist and CLI/driver overrides stay
  run-only, applies each setting only when the parser records its given flag,
  passes `apply_app_specific=False` to `UniversalCLIHandler`, and removes the
  run-start scope save. `utils/cli_args.py` adds `target_lufs_given`,
  `recursive_given`, `apply_lossless_gain_given` and `tag_mode_given`, takes
  its defaults from the specs and reads the display-only Clear Logs and
  Parallel flags wherever they appear (the driver appends them after the
  card's options); `cli.py` derives its defaults, choices and help from the
  same specs. `master_driver/ui/cards/replaygain_card.py` rebuilds the card
  from the shared rows with the spec-owned scope label, the `Target LUFS
  Level:` label, the five stops and span, the lossless MP3 gain switch and
  idempotent shared-store traces; `master_driver/state/app_state.py` adds
  `rg_apply_gain`, seeds all four variables from the shared config and
  declares them external with aliases for the old nested keys;
  `master_driver/runner/arg_builder.py` emits `--apply-gain` or
  `--no-apply-gain`. ReplayGain Analyzer joins the driven table in
  `tests/test_driver_handshake_contract.py`, with a real builder-to-parser
  round trip for all four card settings and the display mirrors.
  `tests/test_parameter_parity.py`
  adds `EXPECTED_REPLAYGAIN`, `TestReplayGainParity` and the
  `replaygain_analyzer.core.parameters` external-card-setting entry, and makes
  ReplayGain Analyzer live. New tests: `replaygain_analyzer/tests/`
  `test_parameters.py` and `test_config.py`; expanded app, CLI, CLI-args,
  setup-tab, card, AppState, runner, recursive-default and handshake locks
  cover saved-value sharing, legacy migration, folder-only launches, CLI
  overrides that leave saved JSON unchanged through the deferred auto-start
  and user edits after launch. Guides, the Setup figure, buyer figures, the
  changed-in baseline and the plan decision log are updated.
- **Metadata Scrubber parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W3-1).** New
  `metadata_scrubber/core/parameters.py` holds the four ordered switch specs
  (`RECURSIVE`, `PRESERVE_LYRICS`, `PRESERVE_ALBUM_ARTIST`,
  `PRESERVE_EMBEDDED_ART`), `PRESERVE_SWITCHES`, `PARAMETERS`,
  `STATE_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES`, the
  four shared saved keys, `KEPT_TAGS_KEY`, `KEPT_TAGS_LABEL` and the
  window-only `CUSTOM_TAGS_CARD_NOTE`. New `metadata_scrubber/ui/rows.py` adds
  `switch_button()` and `trace_switch_preferences()`, used by the Setup tab and
  the card so both surfaces render the same labels, order and colours and save
  user edits through one table. New `metadata_scrubber/utils/config.py` loads
  and saves the four switches through `suite_config.load_shared_preference`
  with the old nested card keys as fallbacks and exposes `SWITCH_SAVERS`;
  `utils/tag_prefs.py` now reads its kept-tag key from
  `parameters.KEPT_TAGS_KEY`. `app.py` loads all four switches, installs write
  traces after `_apply_cli_args` so user edits persist and CLI/driver overrides
  stay run-only, applies each switch only when the parser records its given
  flag, passes `apply_app_specific=False` to `UniversalCLIHandler`, and
  removes the run-start scope save. `ScrubberArgs` and the Click preservation
  options take their defaults from the shared specs; `utils/cli_args.py` adds
  `preserve_lyrics_given`, `preserve_album_artist_given`,
  `preserve_embedded_art_given` and `recursive_given`, parsed from the last
  spelling of each token pair. `ui/setup_tab.py` builds its switches and
  checklist heading from the shared definitions.
  `master_driver/ui/cards/scrubber_card.py` uses the shared row builder, shows
  the window's lyric label, adds the custom-tag card note and traces all four
  switches to the shared store; `master_driver/state/app_state.py` seeds the
  four variables from the shared config and declares them external with
  aliases for the old nested `scrubber_*` keys.
  `tests/test_parameter_parity.py` gains `EXPECTED_METADATA_SCRUBBER`,
  `TestMetadataScrubberParity`, the custom-tag note lock and the
  `metadata_scrubber.core.parameters` external-card-setting entry, and makes
  Metadata Scrubber live. New tests: `metadata_scrubber/tests/test_parameters.py`
  and `test_config.py`; expanded app, CLI-args, card, AppState and
  recursive-default locks cover saved-value sharing, legacy migration,
  folder-only launches, CLI overrides that leave saved JSON unchanged through
  the deferred folder scan, user edits after launch and the card note. Guides,
  buyer figures, the changed-in baseline and the plan decision log are
  updated.
- **Audio Fingerprinter parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W2-6).** New
  `audio_fingerprinter/core/parameters.py` holds the fourteen ordered specs
  (`RECURSIVE`, `FPCALC`, `LOOKUP`, `API_KEY`, `WRITE_TAGS`, `WRITE_MBIDS`,
  `MBID_REGION`, `MUSICBRAINZ`, `WRITE_ISRC`, `SUBMIT_ISRC`, `MB_TOKEN`,
  `ALBUM_MATCH`, `MIN_SCORE`, `MAX_LENGTH`), `STATE_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the shared `FPCALC_*`
  Browse constants. New `audio_fingerprinter/ui/rows.py` adds `switch_row()`,
  `secret_row()` and `fpcalc_row()`, used by both the Setup tab and the card.
  `setup_tab.py` rebuilds its rows from the shared specs (labels `fpcalc Binary
  (auto-detected if empty):`, `Look up tracks in the AcoustID database`,
  `AcoustID API Key:`, `MBID Region:`, `Query MusicBrainz directly`, `Also
  write the retrieved ISRCs`, `Submit the files' own ISRCs to MusicBrainz`,
  `MusicBrainz Token (OAuth, scope submit_isrc):`, `Album Match`, `Min Score:`
  and `Max Length (sec):`), masks both credentials and steps Max Length by 1.
  `master_driver/ui/cards/fingerprinter_card.py` rebuilds the same rows, gains
  the `Include subfolders` scope, `Also write MusicBrainz identifiers...`,
  `MBID Region:`, `Submit the files' own ISRCs to MusicBrainz`, masked
  `AcoustID API Key:` / `MusicBrainz Token...` rows with Save, Clear and status
  captions and the fpcalc Browse button, and matches the window's slider bounds
  and step. `utils/prefs.py` adds `normalize_mbid_region()`,
  `load_recursive()` and `save_recursive()`, reads the region through
  `load_shared_preference` with the old nested card key fallback and the scope
  with the old window key fallback; `utils/api_key.py` adds
  `describe_source()` for both status captions and adds
  `adopt_legacy_card_key()`, which encrypts and removes an old nested
  `card_settings` AcoustID key once on `AppState` startup. `parameters.py`
  adds `write_mbids_allowed()`, `write_isrc_allowed()` and
  `submit_isrc_allowed()`; `rows.bind_dependency_rows()` greys out and clears
  the dependent switches on both surfaces, and `normalize_mbid_region()`
  rejects non-ASCII input. `app.py` loads and saves the
  shared scope, accepts `--album-mode` and uses the shared API-key caption and
  fpcalc dialog; `utils/cli_args.py` parses `--album-mode` / `--no-album-mode`
  into `FingerprintParams`; `master_driver/runner/arg_builder.py` emits
  `--submit-isrc` / `--no-submit-isrc` and `--album-mode` / `--no-album-mode`;
  `master_driver/state/app_state.py` gains `fingerprinter_submit_isrc`,
  `fingerprinter_album_mode`, the masked token and status variables, seeds the
  shared scope and region, declares both externally persisted, drops the
  plaintext API key from `card_settings` (it lives only in the encrypted
  store), and adds alias migration for the old nested region key.
    `utils/prefs.py` also adds `normalize_max_length()`,
  `adopt_legacy_card_max_length()`, `load_max_length()` and
  `save_max_length()` for the shared `fingerprinter_max_length` key; the
  migration treats the old step-5 card's nested `121` as the 120 default
  while keeping other legacy values and any new explicit 121. `app.py` loads
  and saves the shared length, `fingerprinter_card.py` traces it to the shared
  store, `app_state.py` seeds it on startup and declares the key external,
  and `_apply_typed_value()` keeps an integer string for whole values on a
  whole-step StringVar slider so typed Max Length input reaches the parser.
  `tests/test_parameter_parity.py` adds `EXPECTED_FINGERPRINTER`,
  `TestAudioFingerprinterParity` and makes Audio Fingerprinter `live`. New
  tests: `audio_fingerprinter/tests/test_parameters.py`, `test_prefs.py` and
  `test_rows.py`; expanded window, card, state, runner, UI-row and CLI locks.
  Guides, figures, buyer presentation and the plan decision log are updated.
- **Music Format Converter parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W2-5).** New
  `music_format_converter/core/parameters.py` holds the fourteen ordered specs
  (`OUTPUT_DIR`, `OUTPUT_FORMAT`, `OVERWRITE`, `COPY_STREAM`, `QUALITY`,
  `RATE_MODE`, `BITRATE`, `SAMPLE_RATE`, `RESAMPLER`, `BIT_DEPTH`,
  `DELETE_ORIGINALS`, `NORMALIZE_MP3`, `TARGET_LUFS`, `DITHER`),
  `CARD_OVERWRITE`, `PARAMETERS`, `OUTPUT_DIR_DIALOG_TITLE`, `DELETE_WARNING`,
  `OVERWRITE_CARD_NOTE`, the two range captions and
  `bit_depth_reset_caption()`. New `music_format_converter/ui/rows.py` adds
  `encoding_row()` (Rate Mode and Bitrate on one row in their own labelled
  cells), `bind_bit_depth_state()` (the shared enable, reset and amber-caption
  trace). `setup_tab.py` rebuilds its rows from the
  shared specs and `audio_suite_shared.ui_rows` builders, drops the
  non-dependency `Post-Conversion Options:` heading (D6), and points the dither
  guide link at the shared label;
  `master_driver/ui/cards/converter_card.py` rebuilds its rows the same way,
  gains the red delete warning and the card note for the batch overwrite
  rules, and keeps the host Browse callback; the standalone window and the
  Master Driver host Browse dialog both read the shared
  `Select Output Directory` title from `core/parameters.py`. The window keeps
  `Ask` and the card
  keeps `Replace`/`Skip`/`Rename` with a `Replace` default as the named parity
  exception (a batch cannot prompt). `tests/test_parameter_parity.py` gains
  `EXPECTED_MUSIC_FORMAT_CONVERTER`, `EXPECTED_MUSIC_FORMAT_CONVERTER_CARD`,
  `ParityException`/`PARITY_EXCEPTIONS`, `TestMusicFormatConverterParity` and
  makes Music Format Converter `live`. New tests:
  `music_format_converter/tests/test_parameters.py` and `test_rows.py`;
  expanded window/card locks in `test_setup_tab.py` and
  `master_driver/tests/test_ui_cards.py`; `tests/test_guide_links.py` keeps
  MFC-05 in `core/parameters.py`. Card settings, saved presets and CLI flags
  are unchanged. Guides, figures, buyer presentation and the plan decision
  log are updated.
- **Buyer-deck and sale-pack commit counts stay current after every commit.**
  `utilities/generate_buyer_presentation.py` reads the commit count from
  `git rev-list --count HEAD` and the day span from git history;
  `utilities/rebuild_sale_pdfs.py` rewrites every `<n> commits` mention in the
  sale sources before rebuilding the deck and PDFs; and
  `utilities/install_git_hooks.py` installs an opt-in `post-commit` hook that
  runs that refresh when `sale/` exists. New test coverage:
  `utilities/tests/test_rebuild_sale_pdfs.py` and `tests/test_git_hooks.py`.
- **Parameter consistency foundation and the Channel Tools pilot
  (PLAN_2026-12-26_parameter_consistency.md P0, CT).** New
  `audio_suite_shared/parameter_spec.py` adds frozen `Choice` and
  `ParameterSpec` records with validation and label/id conversion helpers.
  `audio_suite_shared/ui_rows.py` adds `spec_choice_row`,
  `spec_slider_row` and `bind_spec_choice`;
  `master_driver/ui/cards/_card_base.py` adds `add_spec_choice_row` and
  `add_spec_slider_row`. New `channel_tools/core/parameters.py` holds the
  ordered Channel Tools specs, label maps and `EXTERNAL_CARD_SETTINGS`;
  `channel_tools/utils/config.py` reads and writes the shared keys
  `channel_tools_operation`, `channel_tools_recursive`,
  `channel_tools_width`, `channel_tools_source_channel` and
  `channel_tools_invert`, with legacy nested-card fallback through
  `suite_config.load_shared_preference`. `suite_config` skips
  `external_card_setting_names` in card load/save, copies legacy nested
  external values to top-level keys on save, and `AppState` seeds the five
  Channel Tools variables from the tool config. Both surfaces use the
  shared specs; the window saves all five keys before a run and the card
  saves on change. New tests: `audio_suite_shared/tests/test_parameter_spec.py`,
  `channel_tools/tests/test_config.py`, `tests/test_parameter_parity.py`
  (33-surface registry; Channel Tools compared live, 32 deferred entries
  name their wave), plus Channel Tools card/window/app-state/suite-config
  coverage. `tests/test_recursive_scan_default.py` now checks
  `load_recursive` instead of the removed AppState literal, and
  `tests/test_release_notes.py` is re-baselined to `559c9e5` with
  `Changed in 4.1.0`. `documentation/docs/api.md` documents
  `parameter_spec`, `tests/data/changed_in_baseline.json` records the 4.1.0
  note ceiling (23 lines), and both guides and their `.docx` copies are
  updated.
- **Tag-Based File Reorganizer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W2-2).** New
  `file_reorganizer/core/parameters.py` holds the four ordered specs,
  `DESTINATION_REQUIRED`, `DESTINATION_DIR_DIALOG_TITLE`,
  `destination_caption()`, `action_label()`, `STATE_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS`, `LEGACY_CARD_KEYS` and
  `CARD_SETTING_ALIASES`. `audio_suite_shared/ui_rows.py` adds
  `spec_bound_choice_row` (read-only combobox showing labels and storing
  ids) and `spec_multiline_row` (multi-line `tk.Text` with shared
  Text<->StringVar sync); `_card_base.add_spec_choice_row` now delegates to
  the bound row. `suite_config.load_shared_preference` gains a `legacy_key`
  keyword, and `_copy_legacy_external_settings` maps old nested
  `card_settings` names through `external_card_setting_aliases`. Both
  surfaces build their rows from the specs (window stacked boxes replace
  the notebook and radio group; card adds the two multi-line boxes), keep
  saved keys `file_reorganizer_*` and state variables `file_reorg_*`, and
  share one config store. New tests: `file_reorganizer/tests/test_parameters.py`,
  `TestPerSettingPreferences` in `file_reorganizer/tests/test_config.py`,
  `file_reorganizer/tests/test_app.py::TestSetupParityAndSavedValues`,
  `TestExternalSettingAliases` in
  `audio_suite_shared/tests/test_suite_config.py`,
  `TestFileReorganizerSharedPreferences` in
  `master_driver/tests/test_app_state.py`, the expanded card locks in
  `master_driver/tests/test_ui_cards.py`, and `TestFileReorganizerParity`
  with the surface now `live` in `tests/test_parameter_parity.py`
  (live list: Channel Tools, Tag-Based File Reorganizer, Track Splitter).
  Guides, figures, buyer presentation and the plan decision log are
  updated.
- **CD Ripper parameter parity (PLAN_2026-12-26_parameter_consistency.md
  W2-3).** New `cd_ripper/core/parameters.py` holds the seven ordered specs
  (`OUTPUT_DIR`, `OUTPUT_FORMAT`, `CUE`, `VERIFY`, `TEST_AND_COPY`,
  `READ_MODE`, `READ_ATTEMPTS`), the card-only `TRACKS` spec,
  `OUTPUT_DIR_DIALOG_TITLE`, `TRACKS_LABEL`, `TRACKS_HINT`,
  `INTERACTIVE_NOTE`, `QUALITY_LABEL`/`QUALITY_KEY` with
  `quality_choices()`/`quality_range_text()`, `STATE_VARIABLES` and
  `EXTERNAL_CARD_SETTINGS`. `cd_ripper/core/cd_ripper_config.py` adds
  per-setting shared loaders/savers for all nine keys
  (`cd_ripper_output_dir`, `cd_ripper_format`, `cd_ripper_quality`,
  `cd_ripper_cue`, `cd_ripper_verify`, `cd_ripper_test_and_copy`,
  `cd_ripper_read_mode`, `cd_ripper_read_attempts`, `cd_ripper_tracks`)
  through `suite_config.load_shared_preference`; the keys keep the legacy
  nested `card_settings` names, so the fallback needs no aliases.
  `audio_suite_shared/ui_rows.py` adds `folder_entry_row`,
  `spec_text_row` and a `pady` keyword on `spec_choice_row`;
  `_card_base._add_browse_row` delegates to `folder_entry_row`.
  `FormatConfigPanel` and the card build their rows from the specs (one
  control per row; title-case format names bound to the stored ids; the
  quality slider updated in place from `quality_choices()`), load from and
  trace-save to the shared store, and `AppState` seeds the nine CD Ripper
  variables from it with `CD_RIPPER_EXTERNAL_CARD_SETTINGS` declared
  externally persisted. Setup padding is trimmed so the bottom Guide link
  still fits the 900x950 figure. New tests:
  `cd_ripper/tests/test_parameters.py`, `TestSharedPreferences` in
  `cd_ripper/tests/test_cd_ripper_config.py`, the W2-3 locks in
  `cd_ripper/tests/test_format_config_panel.py`,
  `TestCdRipperSharedPreferences` in `master_driver/tests/test_app_state.py`,
  the expanded card locks in `master_driver/tests/test_ui_cards.py`, and
  `TestCdRipperParity` with the surface now `live` in
  `tests/test_parameter_parity.py` (live list: CD Ripper, Channel Tools,
  Tag-Based File Reorganizer, Track Splitter). Guides, the CD Ripper setup
  figure (capture overrides `load_shared_preference`), buyer presentation
  and the plan decision log are updated.
- **Album Art Normalizer parameter parity
  (PLAN_2026-12-26_parameter_consistency.md W2-4).** New
  `album_art_normalizer/core/parameters.py` holds the two ordered specs
  (`RECURSIVE`, `RESOLUTION` of the new `choice_slider` kind),
  `RESOLUTION_DEFAULT`/`CHOICES`/`LABELS`/`STOPS`,
  `RESOLUTION_RANGE_TEXT` (`600 to 1200 px`), `RESOLUTION_LABEL`,
  `RESOLUTION_KEY`/`RECURSIVE_KEY`, `PARAMETERS`, `STATE_VARIABLES`,
  `EXTERNAL_CARD_SETTINGS` and `resolution_label()`/`resolution_stored()`;
  its stops derive from `ART_EMBED_SIZE_CHOICES`/`ART_RESOLUTION_LABELS`.
  New `album_art_normalizer/utils/config.py` adds `load_size`, `save_size`,
  `load_recursive` and `save_recursive` over the top-level keys
  `art_normalizer_size` and `art_normalizer_recursive` through
  `suite_config.load_shared_preference` and `save_value`, with legacy
  nested-card fallback and no aliases. `ParameterSpec` accepts the
  `choice_slider` kind; `audio_suite_shared/ui_rows.py` adds
  `spec_choice_slider_row`, which shows the choice labels while writing the
  stored ids and attaches the stored variable as `_bound_stored_variable`;
  `_card_base.add_spec_choice_slider_row` wraps it for cards. The Setup tab
  and `ArtNormalizerApp` read the shared label, labels, stops and span (the
  window still holds the display label, the card state holds the stored
  number, and both save on change or run start; `--size` still overrides),
  `art_processor` derives its allowed sizes and resolution map from the
  shared artwork constants, and the card is rebuilt with `build_card_shell`
  (scope switch, Overview Guide link, resolution row and write traces).
  `AppState` seeds both variables from the shared store and declares both
  externally persisted. `tests/test_parameter_parity.py` gains
  `Control.value_text` to compare a slider's shown value; Album Art Normalizer
  is now `live` (`TestAlbumArtNormalizerParity`). New tests:
  `album_art_normalizer/tests/test_parameters.py`, `test_config.py`,
  `TestSharedPreferences` in `album_art_normalizer/tests/test_app.py`, the
  scratch-config package fixture, `choice_slider` and
  `spec_choice_slider_row` cases in the shared test files,
  `TestAlbumArtNormalizerSharedPreferences` in
  `master_driver/tests/test_app_state.py`, the expanded card locks in
  `master_driver/tests/test_ui_cards.py`, and the loader check in
  `tests/test_recursive_scan_default.py` (live list: Album Art Normalizer,
  CD Ripper, Channel Tools, Tag-Based File Reorganizer, Track Splitter).
  Guides, the Album Art Normalizer figures, buyer presentation and the plan
  decision log are updated.
- **Parameter-consistency audit
  (PLAN_2026-12-26_parameter_consistency.md audit).** Shared
  `parameter_spec.py` now rejects a choice or slider default that is not one
  of its choices or its stepped range, and `ui_rows._apply_typed_value()` uses
  `Decimal` so typed whole numbers stay integer text without fractional float
  noise. New `music_format_converter/utils/config.py` owns all fourteen
  converter settings in the shared top-level keys with legacy nested-card
  fallback and canonical target-loudness/bitrate values; both surfaces load
  and trace-save them, the card maps a saved Ask to Replace, and the output
  format choices and CLI validation share `ALL_OUTPUT_FORMATS`.
  `master_driver/ui/utilities_window.py` mirrors the window's converter scan
  status, colour, fallback list and selection, and scans on startup when a
  saved folder is present. `audio_fingerprinter/utils/prefs.py` now owns all
  twelve non-credential settings with legacy fallback and normalisation;
  `core/parameters.py` gains an explicit `STATE_VARIABLES` map, real saved
  keys and the twelve-key `EXTERNAL_CARD_SETTINGS`, and the window, card and
  `AppState` load, trace and save every one. Fingerprinter CLI parsing tracks
  which flags were given, adds `--no-write-tags`, range-checks threshold and
  Max Length, and a folder-only launch preserves saved preferences; the
  window also migrates the old nested region and Max Length keys on startup.
  Track Splitter and Channel Tools normalise saved and typed slider text to
  whole steps and apply CLI flags only when given (including the mode flag);
  Channel Tools width saves through the shared normaliser; the Album Art
  Normaliser's recursive option is tri-state so an omitted flag keeps saved
  scope. CD Ripper commits canonical Read Attempts text on FocusOut/Return and
  before a run, traces and saves the window output directory, and aligns its
  Browse initial directory with the saved path. New and expanded tests cover
  converter config and startup/card traces, all twelve fingerprinter prefs and
  flag gating, channel/track canonical slider text, CD read-attempt commit and
  output-dir trace, external-card-setting parity for every live tool, and the
  shared default validation. Audit follow-up: `cli_helpers.mode_flag_given`
  and the folder-pattern app-specific opt-out stop generic defaults replacing
  saved values; Audio Fingerprinter and Music Format Converter attach their
  preference traces after CLI arguments apply and no longer bulk-save on run
  start, so explicit flags stay run-only. Music Format Converter CLI
  `--format` now reads the shared `mp3` parameter default and `--target-lufs`
  shares the slider bounds/step validator; Track Splitter canonicalises CLI
  slider text through the shared helper. Real-window regression tests build
  both windows with the real `UniversalCLIHandler`.

### Changed
- **Phase 4 parameter-consistency code review
  (PLAN_2026-12-26_parameter_consistency.md).** Removes duplication across the
  Restoration, Spectral Repair and Tag Field Updater surfaces without changing
  what a user sees or types. `audio_suite_shared.ui_rows` now owns the
  TclError-safe, destroy-detaching multi-line text binding
  (`bind_text_and_variable`), a shared `caption_label` helper and an object
  preference tracer (`trace_object_preferences`); the three tool `ui/rows.py`
  modules delegate their window and card traces to shared `preference_tracer`
  callables, and the duplicated `_persist_preferences` helpers are removed
  from the Spectral Repair and Tag Field Updater windows and all three Master
  Driver cards. `suite_config` gains `load_tool_preference` and
  `save_tool_preference`, which own the legacy card-key fallback and non-fatal
  warning used by the three Phase 4 config modules. The Tag Field Updater
  pattern editor uses the shared text binding, re-exports `split_pattern_lines`
  instead of wrapping it, and shares the caption helper with Spectral Repair.
  `parameter_spec` gains the shared `slider_normalizer` factory used by
  Restoration and Spectral Repair, and Restoration's `parameters.py` merges its
  repeated import blocks. Restoration's `ui/setup_tab.py` builds omitted Tk
  variables with plain `if` defaults. New shared tests lock the caption label,
  text binding and detach, preference tracer, slider normaliser and preference
  store helpers. No window, card, CLI text, guide or screen shot changes. Buyer
  figures, the changed-in baseline and the plan decision log are refreshed; the
  real `audio_suite_config.json` was not edited.
- **Coverage floor raised from 75% to 85%.** `[tool.coverage.report]
  fail_under` in `pyproject.toml` and CI's `--cov-fail-under` now enforce
  85%; the last full suite measured 92.00%, leaving a 7-point buffer.
  `tests/test_pyproject_config.py` holds the raised floor (the old lock
  asserted decision D3's 75) and `tests/test_ci_cost.py` reads the new CI flag.
  `AGENTS.md`, `README.md` and `CONTRIBUTING.md` state the floor. The buyer
  deck's coverage card now derives from `COVERAGE_FLOOR`, locked to
  `pyproject.toml` by `utilities/tests/test_generate_buyer_presentation.py`.
  Buyer figures and the changed-in baseline are refreshed. The per-package
  coverage table remains an information artefact, not a gate.

### Fixed
- **Audio Refinery standalone SELECT ALL, live Clear Logs and deterministic
  guide figures (PLAN_2026-12-26_parameter_consistency.md).**
  `audio_refinery/ui/setup_tab.py` adds `attach_select_all_control`, shared by
  the standalone Setup tab and `master_driver/ui/refinery_tab.py`. It returns
  `(var, checkbox, toggle)`, stored as `select_all_var`, `select_all_cb` and
  `select_all_toggle` in the setup state instead of attaching refinery
  attributes to `DriverControlsPanel`; clearing calls `on_clear_auto`, which
  runs `apply_auto_stages(())`, so Best Audio and all six Auto boxes clear
  with the seven stages. `refinery_tab._inject_select_all` and its tests are
  removed; `_apply_startup_select_state` drives the shared toggle (whose
  clearing path clears Best Audio) at REFINE startup, and the hidden REFINE
  toolbar select-all branch in `master_driver/app.py` delegates to that same
  toggle. `setup_tab.build` re-enables `clear_logs_btn` when `driver_locked`
  is false. `audio_refinery/app.py::start_processing`
  calls `_clear_run_log` after the live-write confirmation when
  `clear_logs_var` is ticked and `_launched_from_driver` is false, deleting
  only `refinery_log.txt` and logging `OSError` without raising.
  `audio_suite_shared/ui_driver_controls.py` updates its inert-option
  documentation while `set_driven` keeps its disabled default.
  `utilities/capture_guide_shots.py::_populate_refinery_setup` derives stage
  defaults from `StageConfig()` and calls `apply_auto_stages(())`, so the
  Setup and three stage close-up figures are recaptured with live manual
  controls; the Processing and Results figures are unchanged. Tests lock the
  shared checkbox and Auto clearing, both Clear Logs states, the start-time
  cleanup and the capture override in
  `audio_refinery/tests/test_setup_tab.py`,
  `audio_refinery/tests/test_app.py`,
  `master_driver/tests/test_refinery_tab.py`,
  `utilities/tests/test_capture_guide_shots.py` and
  `tests/test_parameter_parity.py`. Guides and DOCX, buyer figures, the
  changed-in baseline and the plan decision log are updated.
- **CI floor failure: Python 3.11 cannot subscript ``tk.Event`` at runtime
  (PLAN_2026-12-26_parameter_consistency.md W4-1, W4-4).** Every CI push on
  main from ``0b80d6b`` through ``c890351`` failed the Windows Python 3.11
  floor test job at ``tests/test_parameter_parity.py``'s
  ``TestRestorationParity::test_the_card_shows_the_canonical_controls``
  with ``TypeError: type 'Event' is not subscriptable``. The nested
  ``_cleanup`` handlers in ``master_driver/ui/cards/restoration_card.py`` and
  ``master_driver/ui/cards/audio_joiner_card.py`` used unquoted
  ``tk.Event[tk.Misc]`` annotations in modules without postponed annotation
  evaluation; Python 3.11 evaluates them when the card builds, while the 3.14
  development host accepts them. Both annotations are quoted and the cards'
  ``Changed in 4.1.0`` notes are updated. New ``TestFloorTkAnnotations`` in
  ``tests/test_parameter_parity.py`` statically refuses any unquoted
  ``tk.*[...]`` or ``ttk.*[...]`` annotation in a shipped module without
  ``from __future__ import annotations``, so the development host catches the
  class before a push. The other CI jobs (Change classification, Lint &
  Format, Docs locks, Type Check, Security Scan, Compile / Pre-flight gate,
  POSIX smoke and CLI schema conformance) passed on all four runs. Buyer
  figures, the sale pack, deck and PDFs are refreshed; the changed-in baseline
  and the plan decision log are updated; the real `audio_suite_config.json`
  was not edited.

## [4.0.0] - 2026-12-25

### Added
- **WP-12: CLI preference flag and strict snapshot-or-refuse undo safety;
  watch folder deferred (PLAN_2026-12-17_feature_roadmap.md, D56).** NEW
  `tests/test_cli_preference_lock.py` scans CLI modules by import for
  saved-preference readers (`utils.config`, `utils.prefs`, `utils.api_key`,
  `utils.tag_prefs`, `suite_config`) and maps each accessor to the required
  explicit flag groups in `PREFERENCE_FLAGS`; unmapped readers fail,
  `save_*`/`delete_*` are ignored, shared `_opt_recursive` counts as
  `--recursive`/`--no-recursive`, and `KNOWN_READERS` pins all 17 known
  readers so the lock cannot pass vacuously. Pre-fix it failed with
  `metadata_scrubber/cli.py: reads saved preference 'load_kept_tags' but
  declares no --keep-tags option`; `metadata_scrubber/cli.py` gains
  `--keep-tags` (empty keeps none; overrides the saved set for that call),
  `audio_suite_shared/cli_app.py` updates the scrub usage line, and
  `metadata_scrubber/tests/test_cli.py::TestKeepTagsOption` covers override,
  empty value and unchanged saved preferences. NEW in
  `audio_suite_shared/batch_undo.py`: `NO_ACTIVE_BATCH_REASON`,
  `UndoSnapshotError`, `require_active_batch()`,
  `record_file_delete_snapshot_strict`, `record_file_reorg_snapshot_strict`
  and `record_audio_overwrite_snapshot_strict` (strict helpers read the bytes
  through one reader and wrap a record failure; the overwrite helper verifies
  the record via `get_batch_records()` and reports whether this call inserted
  it); best-effort helpers stay unchanged.
  `discard_file_snapshot()` / `UndoRecordsMixin.discard_file_record()` roll
  back a strict record when the guarded action then fails without changing
  the file (Trash/unlink failure, stub second-snapshot failure, or a failed
  normalise encode/tag/replace).

  `duplicate_finder/core/file_processor.py` adds
  `STATUS_REFUSED = "[REFUSED]"`, records a strict delete for `delete` and
  strict delete plus strict stub `copy` for `asx-stub` before
  `move_to_trash`; `UndoSnapshotError` logs `[REFUSED] path | reason` and
  counts an action error.
  `asx_extractor/core/file_ops.py::remove_asx_file` returns `(ok, reason)`
  and snapshots the `.asx` strictly before trashing or unlinking;
  `discover_asx_files` and `extract_live_successes` are shared by the GUI and
  CLI; the latter runs copy and removal in one
  `active_batch("asx_extractor", "file_reorg")` and reports `AUDIO COPIED
  BUT ASX REMOVAL FAILED: <reason>`. The Audio Normaliser's `apply`
  (`audio_normalizer/core`) replaces its tag-only snapshot with the strict
  byte overwrite snapshot (`write_normalise`) whenever `record_snapshot=True`,
  even with `skip_tag_handling`; `record_snapshot=False` (Refinery pipeline)
  bypasses it and the album-gain tag snapshot stays. New real-temp-file tests
  use `revert_batch_by_id` and assert equal bytes/SHA-256, stub removal on
  undo, refusal with no active batch and unchanged files after a snapshot
  failure in `audio_suite_shared/tests/test_batch_undo.py`,
  `duplicate_finder/tests/test_file_processor.py`,
  `asx_extractor/tests/test_file_ops.py`/`test_asx_core.py`/`test_cli.py`/
  `test_app.py`, `audio_normalizer/tests/test_normalizer_core.py`, plus
  `tests/test_audio_writer_format.py` (`record_snapshot=False`). Part C spike
  (D56): every tool CLI takes a folder
  (`BaseFileProcessor.discover_audio_files` ->
  `file_discovery.find_audio_files(dir_path, ...)`; the Master Driver launches
  per-tool folder commands), so per-file dispatch would need every tool's
  discovery changed; a shared `suite_config` ledger and
  `audio_suite_shared/run_lock.py` (`FolderRunLock`/`single_instance`) exist,
  but the dispatch gap remains, so no `audiosuite watch` is shipped and the
  watcher is deferred in section 3. Docs: CLI reference, Duplicate Finder,
  ASX Playlist Extractor, Undo Tag Edits, Metadata Scrubber, Audio Refinery
  and Master Driver guides (rebuilt `.docx`), `CHANGELOG.md`, this file;
  README/platform matrix platform limits re-checked and unchanged.
- **WP-11: Opus R128 gain tags and one shared loudness measurement
  (PLAN_2026-12-17_feature_roadmap.md).** NEW
  `audio_suite_shared/replaygain_tags.py` owns the ASCII Q7.8 conversion
  `round((gain_dB - 5.0) * 256)` with int16 clamp, the reverse
  `value / 256 + 5.0` read-back, `TAG_MODES`, Opus extension routing, the
  named `R128 tag mode applies to Opus files only: <name>` refusal and the
  Opus tag-field rules. `audio_suite_shared/tag_helper_writer.py::write_replaygain`
  takes `tag_mode="auto"`; Auto writes `R128_TRACK_GAIN`/`R128_ALBUM_GAIN`
  for Opus and removes stale `REPLAYGAIN_TRACK_GAIN`/`REPLAYGAIN_ALBUM_GAIN`,
  keeps the two `REPLAYGAIN_*_PEAK` fields and leaves OpusHead gain untouched;
  ReplayGain mode writes the four ReplayGain fields and removes stale R128
  gains; non-Opus writing is unchanged. `write_replaygain_tags` takes
  `tag_mode` and pre-checks the R128 refusal so callers get the named message.
  `audio_suite_shared/tag_helper_vorbis.py::read_replaygain` reads Opus R128
  gains first, converts them to the -18 LUFS equivalent and falls back to
  `REPLAYGAIN_*` for old files, so Library Stats completeness and the Tag
  Editor show gains for R128-tagged Opus.
  `audio_refinery/core/measure.py::measure_loudness_metrics` replaces its
  private FFmpeg `loudnorm` call with
  `audio_suite_shared.audio_probe.measure_loudness` and maps the result to the
  existing `input_i`/`input_tp`/`input_lra`/`input_thresh` keys;
  `LoudnessMetrics.threshold_lufs` already carries `input_thresh` and is pinned
  by test. `replaygain_analyzer` adds `--tag-mode` in `utils/cli_args.py`,
  Click `cli.py`, the standalone GUI **Tag format** combobox in
  `ui/setup_tab.py`/`app.py`, `_WriteJob.tag_mode` and per-row refusal in
  `core/file_processor.py`, which counts refused/failed tag writes as errors;
  the Master Driver adds `rg_tag_mode` to `state/app_state.py`, `--tag-mode`
  to `runner/arg_builder.py` and the card combobox in
  `ui/cards/replaygain_card.py`; presets are unchanged. NEW
  `audio_suite_shared/tests/test_replaygain_tags.py` (formula, clamp, field
  routing, real FFmpeg libopus encode/tag/read round trips, legacy fallback,
  stale-tag replacement, FLAC refusal and a patched non-zero OpusHead output
  gain pinned test) and `replaygain_analyzer/tests/test_tag_writer.py`; updated
  shared tag helper/completeness/audio-probe tests, ReplayGain writer, file
  processor, CLI/parser, setup/app tests, Audio Refinery measure tests, Master
  Driver state/card/runner tests and `tests/test_loudness_agreement.py`, which
  now compares ReplayGain, the Audio Refinery adapter, Library Statistics QC
  and the shared probe within 0.1 dB for LUFS, LRA and true peak on steady and
  dynamic fixtures. `documentation/docs/api.md` documents the new shared
  module; ReplayGain Analyzer, Audio Refinery, Library Statistics, Master Driver
  guides, CLI reference, `CHANGELOG.md`, this file and the sale pack are
  updated.
- **WP-10: shared key notation, confidence tags, BPM evidence and Rekordbox XML
  export (PLAN_2026-12-17_feature_roadmap.md).** NEW
  `audio_suite_shared/music_keys.py` owns the Camelot table and
  `camelot_for_key`; `library_stats/core/playlist_export.py` imports it and
  its local copy is deleted; Key Detector imports the same mapping.
  `key_detector/core/file_processor.py` writes `CAMELOT` and the two-decimal
  `KEY_CONFIDENCE` custom field through `write_custom_field` when a known key
  is tagged, reports confidence and Camelot per file, and carries `results`
  records with `filename`, `key`, `camelot` and `key_confidence` in its JSON
  payload; `Unknown` writes nothing. `bpm_analyzer/core/bpm_detector.py` adds
  `BPMEvidence` and `detect_bpm_with_evidence` (BPM, onset periodicity and
  winning window) while `detect_bpm` keeps its int contract and delegates;
  `bpm_analyzer/core/file_processor.py` writes `BPM_CONFIDENCE` (periodicity to
  two decimals), reports the evidence and appends `results` records with
  `filename`, `bpm`, `onset_periodicity` and `window`; `skipped_files` is
  unchanged and a corpus success-floor test guards `tests/data/bpm_corpus`.
  `mood_analyzer/core/signal_mood_engine.py` adds `MOOD_MODEL =
  "russell-circumplex-heuristic-v1"`; the report header names the model,
  per-file report lines and JSON carry the confidence, success records carry
  mood, confidence, energy and model, and tags and thresholds are unchanged. NEW
  `library_stats/core/rekordbox_export.py` emits `DJ_PLAYLISTS` version
  `1.0.0`, `COLLECTION`/`TRACK` fields, a `PLAYLISTS` tree, escaped text and
  `Location` as `file://localhost/` plus the URL-quoted absolute forward-slash
  path; `library_stats` CLI (`--export rekordbox`), GUI export row and Master
  Driver card/state/argument builder are wired in parity, and columns,
  `--camelot` and `--qc` are refused for this export. `cli_schema.py` and
  `tests/data/cli_payloads.json` record the new `results`/`model` payload
  fields. Tests add `audio_suite_shared/tests/test_music_keys.py` (Camelot
  mapping and custom-field round trips for MP3, FLAC, OGG, Opus, M4A, WAV and
  AIFF), `library_stats/tests/test_rekordbox_export.py` and extend the Key,
  BPM, Mood, Library Stats, Master Driver, CLI parity and option parity
  suites. Guides
  (Key Detector, BPM Analyzer, Mood Analyzer, Library Statistics, Master
  Driver), CLI reference, `documentation/docs/api.md`, CHANGELOG, this file
  and the sale pack are updated. Manual import into Rekordbox or Engine DJ
  could not be run because neither app is installed on the host (D15); the XML
  is validated by parsing tests only.
- **WP-9: CD Ripper archival (PLAN_2026-12-17_feature_roadmap.md).** NEW
  `cd_ripper/core/toc_parser.py` parses READ TOC format `0x02` descriptors
  (A0/A1/A2 and track POINTs, two-second index-00 pregap for track 1) and
  format `0x05` R-W CD-TEXT packs (title `0x80` and performer `0x81`),
  joined per type/block as NUL-terminated streams into `CdText`/`CdTextTrack`. NEW
  `cd_ripper/core/ctdb.py` builds the relative TOC string, computes
  whole-disc and per-track zlib CRC-32 with the CTDB 5880-frame front trim
  and `laststride//2` back trim (offset window ±5879 frames), requests
  `https://db.cue.tools/lookup2.php?version=3&ctdb=1&fuzzy=1&toc=<toc>`,
  parses `<entry confidence trackcrcs crc32>` XML and returns typed
  `CtdbFound`/`CtdbNotFound`/`CtdbOffline` and per-track
  match/mismatch/not-found/offline outcomes; verification only, no
  submission. `drive_handler.py` adds `build_read_toc_cdb` (format `0x02`
  and `0x05`), `build_read_cd_cdb` (relative-address CDB bit and signed
  LBA), `read_full_toc`, `read_cdtext` and `read_htoa_pcm` (relative READ CD
  for the pre-track-1 pregap). `track_processor.py` adds `ReadMode`
  (`burst` one read, `secure` two agreeing reads, `paranoid` C2 check plus
  `read_attempts` clean agreeing reads, minimum 3), `ReadStatistics`,
  `extract_htoa` (`HTOA.wav`, silent none, refused unreadable) and CTDB
  evaluation in `verify_extracted_track` (CTDB match upgrades
  AccurateRip NO_ENTRY/OFFLINE, mismatch blocks, not-found/offline
  non-fatal). `audio_suite_shared/cue_generator.py` adds optional
  `pregap_ms`/`index00_ms` to `TrackSpec`/`CueFileSpec` and emits
  `PREGAP`/`INDEX 00` before `INDEX 01` without changing existing callers.
  `encoding_pipeline.py` supports staged PCM (`stage_only`,
  `staged_wav_path`) and read statistics; `ripper.py` wires
  `--test-and-copy` (stage all tracks, verify, encode only passes), HTOA,
  CUE REM HTOA lines, CTDB lookup in `_build_verification_plan` and session
  `rip.log`. `rip_log.py` adds `RipLogRecord`/`TrackLogEntry`/
  `format_eac_log`/`write_rip_log`. `disc.py` applies CD-TEXT before the
  MusicBrainz lookup and preserves user-edited fields. The Metadata panel
  adds a Discogs search button, a candidate combobox (never
  auto-selected), an apply action and inline edit tracking in
  `_user_edited_fields`. CLI
  `--read-mode`, `--read-attempts` and `--test-and-copy`, the Setup tab
  controls and state, and the Master Driver card/state/arg builder are
  wired in parity. Tests: new `test_toc_parser.py`, `test_ctdb.py`,
  `test_drive_handler.py`, `test_track_processor.py` plus additions to the
  existing CD Ripper, CLI, panel, setup, cue generator and master-driver
  suites cover fixtures, CDB builders, mocked retries, HTOA/CUE PCM, CTDB
  outcomes, test-and-copy ordering, Discogs candidate selection, CD-TEXT
  ordering and the EAC log. Live drive checks fixed the CD-TEXT multi-pack
  stream join (`parse_cdtext_packs`), the AccurateRip database track record
  layout (confidence byte, one primary v1-or-v2 CRC, Frame450CRC; local v1/v2
  both match the primary and Frame450CRC only grades offset candidates) and
  read-offset detection for v2-submitted entries via per-track Frame450CRC
  with bounded read retries (backoff, reopened handle) and confirmation skips
  for unreadable tracks; MusicBrainz network errors are now non-fatal warnings.
- **WP-8: shared Discogs/MusicBrainz provider layer, Tag Editor Lookup and
  Tag Field Updater conditions/rule templates
  (PLAN_2026-12-17_feature_roadmap.md).** NEW
  `audio_suite_shared/metadata_providers.py` adds `DiscogsClient.search` and
  `fetch_release` (one page, token via `KeyManager`/suite secret store under
  `discogs_token` with `DISCOGS_TOKEN` override, token only in the
  `Authorization` header), `MusicBrainzSearchClient.search` (WS/2 release text
  search), process-wide `musicbrainz_session()` and
  `musicbrainz_rate_limiter()` shared with `audio_fingerprinter`'s
  `musicbrainz_client.py` (which reuses `RateLimiter`, re-exported through
  `acoustid_client.py`), `normalize_match_text`/`match_confidence` with
  curly-quote folding (also delegated to by `mbid_writer.normalize_title`),
  and named `ProviderSearchResult`/`ProviderReleaseResult` outcomes. NEW
  `tag_editor/core/lookup.py`, `tag_editor/ui/lookup_panel.py`,
  `tag_editor/tests/test_lookup.py` and `test_lookup_panel.py` cover query
  prefill, candidate proposal (release results never overwrite track title
  with album name), schema-valid `tag-edit --lookup/--query/--candidate/--fields`
  JSON, dry-run byte identity and undo restoration through the real tag
  handlers. NEW `tag_field_updater/core/rule_templates.py` and
  `ui/rule_template_dialog.py`: ordered `FieldRule` operations
  (`set|replace|prefix|suffix|case|slash_rule`), `RuleCondition` kinds
  (`always|field_is_empty|field_is_not_empty|field_equals|field_contains|
  field_regex|filename_matches`), shared `plan_rules` for preview and live
  runs, and shared-config persistence
  under `tag_field_updater_rule_templates` beside the unchanged action groups.
  `tag_field_updater` processor/CLI/GUI (`--template`, `--preview`,
  `--save-template`/`--rule`, `--list-templates`, `--delete-template`;
  template mode defaults to dry run unless `--live`), `utils/cli_args.py`,
  Master Driver state/card/arg_builder (`--template`) and the pattern/option
  parity locks are extended; new tests cover rules, CLI, dialog and parity.
  Guides (Tag Editor, Tag Field Updater, Audio Fingerprinter, CLI reference),
  CHANGELOG and this file updated; sale-pack figures refreshed.
- **WP-7 stage 2: extended Tag Editor field list, custom/multi-value editing,
  lyrics/artwork UI and CSV extension (PLAN_2026-12-17_feature_roadmap.md).**
  `tag_helper_base.py` adds capability flags (`supports_plain_lyrics`,
  `supports_synced_lyrics`, `supports_multi_value`,
  `supports_custom_fields`), the private `_MULTI_VALUE_FIELDS` list, and base
  methods `read_custom_fields`, `write_custom_field`, `read_multi_values`,
  `write_multi_values`, `remove_artwork` plus `None` clearing for lyrics.
  Every convention implements them: MP3/IFF/DSF (TXXX custom frames, ID3v2.4
  null-separated text frames, ID3 SYLT/USLT clearing), Vorbis (comment lists,
  METADATA_BLOCK_PICTURE/FLAC pictures), MP4 (iTunes freeform atoms, multiple
  data atoms, `covr`), APEv2 (NUL-separated items, cover art) and ASF
  (discovered attributes, repeated attributes, `WM/Picture`).
  `tag_helper_writer.py`, `tag_helper_reader.py`, `tag_helper_art.py` and
  `tag_helper.py` add the facade helpers (`write_custom_field`,
  `read_custom_fields`, `remove_artwork`, `write_multi_values`).
  `tag_field_engine.py` adds `EDITOR_FIELD_LABELS`, `EXTENDED_EDITOR_FIELDS`,
  `canonical_editor_field`, `join_multi_values`/`split_multi_values`, artwork
  data-URI helpers, `read_editor_fields`, `write_editor_field`,
  `supports_editor_field`, `diff_template` and `write_template`; the locked
  nine-field `FIELD_RULES` and `EDITABLE_FIELDS` are untouched.
  `tag_templates.py` resolves extended/custom fields and multi-value cells for
  Copy Fields and saved templates. The Tag Editor gains the extended
  `FIELD_LABELS` plus `CORE_FIELD_LABELS`, editable Field combobox, extended
  grid columns and Custom Fields summary, processor dispatch through the shared
  engine with validation/dry-run/undo kept, CSV dynamic `custom:NAME` columns
  and artwork path containment, and a free-form `tag-edit --field` option.
  `asx_stub.py` schema v1 remains at nine fields; `test_tag_helper.py` still
  freezes `EDITABLE_FIELDS`. Tests add
  `tests/test_tag_editor_extended.py` covering real MP3/FLAC/OGG/Opus/M4A/WMA/
  APEv2 round trips with decoded PCM and FLAC frame-byte comparisons, custom
  and multi-value data, CSV, Copy Fields, CLI and the frozen contracts; the
  earlier tag-helper writer, processor, app and CLI patch seams are updated to
  the extended reader. Guides (Tag Editor, CLI reference), the new-user
  presentation, CHANGELOG and this file are updated; sale-pack figures are
  refreshed.
- **WP-7 stage 1: ASF/WMA tag handler and shared tag-field support
  (PLAN_2026-12-17_feature_roadmap.md).** NEW
  `audio_suite_shared/tag_helper_asf.py` implements `ASFHandler` (family
  `asf`, convention `asf`, key form = ASF attribute name) over
  `mutagen.asf.ASF` / `ASFTags`: the nine editable fields map to `Title`,
  `Author`, `WM/AlbumTitle`, `WM/AlbumArtist`, `WM/TrackNumber`,
  `WM/PartOfSet`, `WM/Year`, `WM/Genre` and `Description`; custom attributes
  are read/written case-insensitively; `WM/Picture` artwork uses ASF's
  type/length/MIME/description/image payload; BPM, key, tempo, mood, energy,
  mood confidence, ISRC, ReplayGain, plain/synced lyrics, the five custom
  genre fields (plain `TITLEGENRE`, `ARTISTGENRE`, `ALBUMGENRE`,
  `ALBUMARTISTGENRE`, `GENREDERIVED`) and `ALBUMDERIVED` are supported; load
  wraps non-ASF bytes in `AudioTagError` and refuses extensions other than
  `.wma`. `tag_handler_factory.py` registers the family for `.wma`;
  `audio_formats.py` sets only `.wma` `tag_writable = True`; `tag_helper*.py`
  re-exports and lazy-loader table include `ASFHandler`;
  `tag_field_engine.py` adds `ASF = "asf"` to `CONVENTIONS` and its five
  key-rule attributes (`ALBUMARTISTGENRE`, `ALBUMGENRE`, `ARTISTGENRE`,
  `WM/ContentGroupDescription`, `WM/Genre`);   `tag_helper_writer.py` writes
  ReplayGain, MusicBrainz IDs, ISRC (repeated attributes, removing prior
  `ISRC`/`WM/ISRC` case-insensitively) and AcoustID to ASF without calling
  `add_tags`; `metadata_scrubber/core/scrubber.py` adds the ASF loader,
  raw attribute collection and restore path (essentials plus preserve flags
  and list), and `metadata_scrubber/core/tag_scanner.py` offers custom WMA
  attributes through `discoverable_asf_attribute_names`;
  `tag_editor/ui/app.py` derives the Copy Fields picker from `FORMAT_MATRIX`
  so WMA is selectable. `tag_helper_mp4.py` fixes the `write_editable_tag`
  guard that rejected `disc` before its existing `disk` atom branch. Tests
  add a real FFmpeg `wmav2` WMA fixture covering the nine fields plus a
  custom attribute with decoded PCM compared before/after, artwork layout,
  lyrics, key-rule fields, scrub/preserve, custom-tag discovery and
  ISRC/ReplayGain, plus factory/engine/equality, import-isolation, logger,
  guide-claim and full-suite updates; the WMA tag-write paths tested here
  compare decoded PCM before and after. Guides (Tag Editor, Tag Field
  Updater, Album Genre Tagger, Metadata Scrubber, Album Art Sync, CLI
  reference), the new-user presentation, CHANGELOG and this file are
  updated. Stage 2 (extended Tag Editor field list, custom/multi-value UI,
  lyrics/artwork UI and CSV extension) remains open under WP-7.
- **WP-6 Stem Separator breadth (PLAN_2026-12-17_feature_roadmap.md).**
  `stem_separator/core/models.py` maps each model to its stems
  (`MODEL_CHOICES` adds `htdemucs_6s`; `STEM_NAMES` stays the four-stem list,
  `SIX_STEM_NAMES` adds `guitar` and `piano`), adds `TWO_STEM_NAMES`,
  `MODEL_STEMS`, `stems_for_model`, `selectable_stems`, `split_stem_list`,
  `output_suffix`, `mix_filename`, the output-choice tuples (`OUTPUT_FORMATS`,
  `BIT_DEPTH_CHOICES`, `SAMPLE_RATE_CHOICES`), model-aware
  `normalise_stems(stems, model=..., two_stem=...)`, the new
  `StemSeparationParams` fields (`two_stem`, `output_format`, `bit_depth`,
  `sample_rate`, empty `stems` default) with validation, and
  `SeparatedTrack.instrumental_gain_db`; the dead `STEM_SUFFIX` is removed.
  `demucs_engine.py` adds `output_subtype`, `source_bit_depth` (from the
  shared `audio_probe.probe_stream` stream info), `resample_audio` (SciPy
  `resample_poly`), `scale_to_peak`, `build_two_stem` (unclipped float sum,
  peak scaling and dB gain) and a `two_stem` argument to `separate`;
  `write_stem` writes 16/24-bit PCM WAV and FLAC and float WAV through
  `soundfile`. `pyproject.toml` declares `soundfile>=0.12.1` as a direct
  dependency (already resolved in `uv.lock`; no new wheel).
  `file_processor.py` writes the chosen format, depth and rate (probing the
  source only for the `source` options and never in a dry run), re-checks a
  two-stem instrumental's peak after resampling and reports the total gain,
  and puts the model and output choices in the run header. `cli.py`,
  `utils/cli_args.py`, `app.py`, `ui/setup_tab.py`,
  `master_driver/runner/arg_builder.py`, `master_driver/state/app_state.py`
  and `stem_separator_card.py` carry the new options, sharing
  `selectable_stems` and `split_stem_list`; Model and device sits above Stems
  in the Setup tab, the mix switch reads "Also write the mix" (the guide
  anchor and ledger follow), guitar and piano are disabled for four-stem
  models and every stem switch in two-stem mode.
  Tests cover six-stem stubs, 24-bit WAV/FLAC decoding, source depth and
  rate, two-stem scaling including a post-resample overshoot, dry-run
  non-writing, the Setup group order, the CLI/parser/GUI/driver paths and a
  deselected `real_ml` six-stem FLAC run; the recorded `stems` payload and
  `cli_schema.json` example headers and `--stems` default phrase are
  refreshed (the rest of `cli_schema.json` is unchanged).
- **The 4.0.0 installer is built from the release-cut tree.** No source line
  changed for the build: `pyproject.toml` already carried `version = "4.0.0"`
  from `b0832ac` (`release: cut 4.0.0`), and it stays the single source.
  `pwsh -File packaging/build_installer.ps1`, run from the repository root
  with its defaults, read that value, staged 39 packages and 35 user guides
  from the requirement allowlist, copied the uv-managed
  python-build-standalone runtime, installed the 21 runtime dependencies into
  it, and compiled `packaging/dist/AudioSuite-Pro-Setup-4.0.0.exe` with Inno
  Setup 6. The staged copy reports its own version -
  `runtime/python.exe -m audio_suite_shared.cli_app --version` prints
  `audiosuite, version 4.0.0` - which is the line Help > About shows, because
  both read `project_version.declared_version()`. Every lock that walks the
  repository already skips `packaging/build`, so `test_auto_end.py`,
  `test_filename_safety.py`, `test_guide_resolution.py`,
  `test_shared_code_reuse.py`, `test_tooling_targets.py` and
  `test_test_file_naming.py` pass with the staging tree present (56 passed).
  The staging tree is then removed, because it is gitignored build output.

### Changed
- **Shared Discogs token window (D50).** NEW
  `audio_suite_shared/discogs_token_window.py` provides one themed modal
  `DiscogsTokenWindow` (`open_discogs_token_window(parent, on_change=None)`)
  with a masked entry, free-token help, the current token-resolution caption,
  Save Token, Clear Saved Token and Cancel, a blank-save hint and inline
  errors; it calls `save_discogs_token` / `clear_discogs_token`, closes on
  success and notifies `on_change`. Clear Saved Token appears only when a
  saved token exists, result messages say when `DISCOGS_TOKEN` still wins,
  the entry is cleared on every close path, modal grab is deferred and its
  timer cancelled on destroy, and wrapped error hints refit the window; the
  static help labels stay under the 59-character prose limit.
  `metadata_providers` adds `discogs_token_env_active`,
  `has_stored_discogs_token` and `describe_discogs_token_state` so the window
  distinguishes environment and saved state, and its no-token and bad-token
  text now says "click Discogs token... to store one" instead of naming only a
  lookup panel. `ensure_discogs_token` owns the shared first-use check: when
  no token resolves it opens the window and calls `on_saved` only after a save
  makes a token available. The Tag Editor Lookup panel and the CD Ripper
  Metadata panel replace their private `simpledialog.askstring` prompts with
  the shared window. A Discogs search with no token opens the shared window
  first and continues after Save: `LookupPanel.start_search` and `search_now`
  for providers `both` and `discogs`, and `MetadataConfigPanel.search_discogs`;
  both panels' `Discogs token...` buttons still open it directly. Tests:
  `audio_suite_shared/tests/test_discogs_token_window.py`,
  `audio_suite_shared/tests/test_metadata_providers.py`,
  `tag_editor/tests/test_lookup_panel.py` and
  `cd_ripper/tests/test_metadata_config_panel.py`. The CD Ripper and Tag Editor
  guides are updated and rebuilt. No guide figure changed: the existing CD
  Ripper and Tag Editor panel figures are still accurate; the new modal is
  described in prose in both guides and in `documentation/docs/api.md`.
- **Standing UI order recorded for contributors (D49).** `AGENTS.md` gains
  *UI Simplicity, Logic and Intuition*: every UI element must be as simple,
  logical and intuitive as possible, with rules for one clear job per control,
  plain words and a visible next step, logical flow and consistency, and a
  review-lock-record step for every UI change. *Field Order Follows
  Dependencies* now applies that standing order, and new-tool checklist item 13
  becomes UI quality and field order. `CONTRIBUTING.md` gains the UI quality
  section and new-tool checklist item 11, and `README.md` names the standing
  order beside the normative rule files. `tests/test_agents_md.py` freezes the
  new section and five rule bullets and checks that `AGENTS.md`,
  `CONTRIBUTING.md` and `README.md` all state the order. No product code or
  product UI changed; the sale pack and deck figures are refreshed for the
  documentation and test-file line counts (59,276 Markdown, 16,465 tests).
- **Per-file change-note lock re-baselined to 3.7.0.**
  `tests/test_release_notes.py` now uses `BASE_COMMIT = "d5d2386"` (the
  v3.6.0 cut) and `NOTE_MARKER = "Changed in 3.7.0"`, so the WP-6 files
  carry the release that will ship them instead of the released 3.6.0.
- **D43 dependency-order pass across every setup tab, dialog and Master Driver
  card.** Audited the 25 setup-tab packages, the 12 tools with no setup tab
  and every Master Driver card and tab against AGENTS.md *Field Order Follows
  Dependencies* (D42). Fixed Music Format Converter (Output Directory first,
  Delete originals before the loudness settings, If Output Exists and Stream
  copy before encode settings, own Rate Mode and Bitrate rows, Rate Mode
  before Bitrate, Sample Rate before Resampler), Audio Fingerprinter (fpcalc
  Path first, Lookup switch before API Key, MBID-write switch before MBID
  Region), Duplicate Finder (Exact matching before Similarity), Stem
  Separator (Two stems before the Stems grid), Restoration (stage list before
  Repair mode), Tag Editor (Clear field switch before Value entry), Tag Field
  Updater (Action group selector before the filename switch, pattern box and
  blank-fill choice it fills), Audio Refinery (Trim by before silence and
  range sliders, EQ buttons below sliders, Normalise target selector before
  target fields, Safe mode before chain list), Audio Enhancer (Karaoke
  Strength after Karaoke switch), Waveform Editor (Fade curve before Fade
  buttons) and Library Statistics (Camelot tick inside the Export group).
  Master Driver cards reordered to mirror their windows (converter, duplicate
  finder, fingerprinter, audio joiner, tag field updater, stem separator,
  restoration, pitch/time, library statistics, track splitter, waveform
  editor, spectral viewer), with order tests in each package's test module
  (including `tag_field_updater/tests/test_app.py`), pack-order assertions in
  `master_driver/tests/test_ui_cards.py::TestDependencyOrderCards` and
  `library_stats/tests/test_app.py`, plus a `Changed in 3.7.0` note in every
  changed `.py` file. The guide Markdown was updated, `--force-dpi` recaptured
  the figures and `build_user_guides.py` rebuilt the guides. No tab-level
  field in the Master Driver tabs (settings, enrich, refinery, undo,
  utilities window) needed reordering; only the cards changed.
- **CD Ripper Setup dependency order (D48).**
  `cd_ripper/ui/format_config_panel.py` now lays out Output Directory,
  Output Format, Quality, the CUE sheet check, Verify Rips, Test and Copy,
  Read Mode and Read Attempts in workflow order (the WP-9 controls
  previously shared one row with the CUE sheet in the wrong dependency
  position). `VERIFY_MODES` is ordered `twice, accuraterip, off`.
  Traces keep dependent controls truthful: Read Attempts is disabled
  outside Paranoid mode, ticking Test and Copy while Verify Rips is Off
  changes Verify Rips to Twice, and choosing Off clears Test and Copy; the
  ripper's existing force-Twice rule stays as the CLI fallback. The Master
  Driver `cd_ripper_card.py` mirrors the same rows and state.
  `guide_links.py` adds `cd_ripper.setup.read_mode` for the new Guide:
  Read Mode link. Tests: `cd_ripper/tests/test_format_config_panel.py`,
  `cd_ripper/tests/test_setup_tab.py`, `cd_ripper/tests/test_ripper_core.py`
  and `master_driver/tests/test_ui_cards.py` lock the visible order, choice
  order, guide link and enabled states. `metadata_resolver.py` owns
  `TEST_AND_COPY_LABEL` and the dependency helpers
  (`verify_mode_for_test_and_copy`, `copy_enabled_for_verify_mode`,
  `read_attempts_enabled`), so the window and card share one rule and one
  label. `drive_config_panel.py` labels the MusicBrainz row as the automatic
  first choice, renames its button to Apply Match and points no-match status
  text to the Discogs fallback. `metadata_config_panel.py` labels the Discogs
  row as the fallback, its hint says it uses the album fields above, its
  candidate status messages name the next step, and its Discogs token button
  stores the free API token through `save_discogs_token`. The Master Driver
  card moves Tracks (optional) before the output rows to mirror the window
  and uses the shared label and helpers. `test_drive_config_panel.py` and
  `test_metadata_config_panel.py` lock the wording and token dialog. The CD
  Ripper guide adds a Discogs Lookup (Fallback) section and the CLI reference
  lists the new order; the Setup figure is recaptured and the guides rebuilt.
- **Tag Editor tag-request tick boxes and EXECUTE TAG REQUESTS (D52).**
  `tag_editor/ui/setup_tab.py` replaces the six immediate tag-action buttons
  with unchecked tick boxes (`Apply single field edit`, `Apply bulk
  operation`, `Copy fields`, `Apply template`, `Import CSV`, `Lookup`), sets
  the start button text to `EXECUTE TAG REQUESTS`, adds the `request_summary_var`
  line above the Library Grid, and removes the Apply to Selection / Apply
  Bulk / Copy Fields / Templates / Import CSV / Lookup buttons. Each request
  box appears only when the window supplies its variable and callback.
  `tag_editor/ui/app.py` adds `_TagRequestBatch`, the six request variables and
  pending request holders, `_short_name`, `_refresh_request_summary`, the
  toggle handlers, `_collect_tag_requests` and `_add_*_request` helpers;
  `start_processing` now runs one combined `_start_apply` batch from the ticked
  requests or falls back to `_start_full_scan` when none is ticked. Ticking a
  choice box opens the existing picker, template prompt, CSV chooser or
  `LookupPanel` and stores only that pending choice (cancel or failure unticks
  it); Lookup's panel callback `_queue_lookup_candidate` stores provider and
  field values, ticks Lookup and closes the panel. `_add_copy_request` reports
  absent reference fields as `Fields not in reference`, `_add_bulk_request`
  keeps the exact no-change notice, and the combined action label joins
  request labels with `"; "`. `tag_editor/ui/lookup_panel.py` renames its
  action button to `Add to Tag Requests` and retitles the fields frame.
  Tests update `tag_editor/tests/test_app.py` (shell defaults for the request
  variables, `TestTagRequestTickBoxes`, `TestExecuteTagRequests`, rewritten
  single/bulk/CSV/copy/template/lookup tests) and
  `tag_editor/tests/test_lookup_panel.py`; the Tag Editor guide, setup figure,
  `.docx`, new-user deck, CHANGELOG and this entry are refreshed.
- **Tag Editor in-place tag flow (D51).** The three-tab shell keeps its shared
  Run Controls strip and the shared Processing and Results builders.
  `tag_editor/core/processor.py` adds `SCAN_PAGE_SIZE = 25` and optional
  `on_page` / `page_size` to `run_scan`, streaming loaded `TagRow` pages before
  the unchanged completion payload. `audio_suite_shared/suite_app.py`
  `render_completion` / `_render_completion` gain `show_results=True`, so a
  scan refreshes the Results labels without selecting the tab while an apply
  run still selects Results. `tag_editor/ui/setup_tab.py` makes the Library
  Grid panel the tag panel: a status label bound to `grid_status`, a
  height-bounded Treeview and its own vertical/horizontal scroll area.
  `tag_editor/ui/app.py` starts a quick read on open and on a new folder,
  streams pages through `_on_scan_page`, serialises runs (`_run_in_flight`,
  `_queued_worker`, `_launch_or_queue`, `_start_queued_when_idle`), lets Stop
  cancel a queued run, removes every automatic tab switch from `_prepare_run`,
  and adds the click-only Back to Setup button on Results. Tests add
  `TestInPlaceFlow` (no automatic tab switch, tabs clickable during a scan,
  quick read paging and stop, scroll area, Back to Setup, serialised runs) and
  `TestScanPages`; the Tag Editor guide, Glossary entry (`quick read`, floor
  88), figures and `.docx` files are updated, as are the Tag Editor setup
  figure in `utilities/capture_guide_shots.py` and the CHANGELOG counts.

### Fixed
- **CD Ripper panels hand worker results through the shared event pump (D53).**
  NEW `cd_ripper/ui/worker.py` adds `PanelWorker`: one `queue.SimpleQueue`,
  daemon thread and `event_pump.pump_events` drain for a panel, with
  `run(target, *args)` posting `("ok", result)` or `("error", message)` and
  `watch(start, is_running)` for a thread the panel starts itself; both stop
  when the panel widget is gone. `cd_ripper/ui/drive_config_panel.py` moves
  the disc-read, C2 and read-offset workers off `frame.after` (the worker
  reads the captured drive, not `_drive_var`, and a raised read error reaches
  `_on_disc_read` as a `DiscInfo` error); `cd_ripper/ui/metadata_config_panel.py`
  moves `_run_discogs_search` onto `PanelWorker.run` and routes candidate and
  error text through `_show_discogs_message`; `cd_ripper/ui/rip_tab.py` queues
  session progress, track-done and session-done messages and runs the CUE
  split through `PanelWorker.run`, with `RipSession.is_running` in
  `cd_ripper/core/ripper.py` as the poller's liveness predicate. The overall
  label is set before the session starts so a fast session cannot be
  overwritten. `run` catches a `thread.start()` failure and posts
  `("error", message)` through the same pump; `watch` ignores a second start
  while active and turns a raised `start()` into `("error", message)` with the
  predicate cleared, so every panel restores its controls on a failed start.
  `MetadataConfigPanel.search_discogs` ignores a click while busy and disables
  Search Discogs until `_dispatch_discogs_message` re-enables it. `RipTab`
  guards `_start`/`_run_session` with `_running`, makes `prepare()` leave a live
  session's rows and disabled buttons alone, binds the watch predicate to the
  session object, and its `("error", ...)` dispatch resets the buttons and
  shows `Rip Failed`. `cd_ripper/tests/test_worker.py` covers the hand-off,
  error messages, thread-start failure, the single-flight `run` and `watch`
  guards, external-thread watching and a destroyed widget, and asserts dispatch
  runs on the calling thread id; real-Tk `root.update()` pump tests cover the
  drive disc read, Discogs search, rip session and CUE split. The drive,
  metadata, rip-tab and ripper-core suites otherwise drive the worker and
  dispatch instead of `frame.after`.

### Security
- **Three unpatched advisories are accepted in the dependency audit until
  2027-03-31.** docutils 0.22.4 has CVE-2026-144963 and CVE-2026-144966, and
  Sphinx 9.0.4/9.1.1 caps docutils below 0.23 on Python 3.11 and 3.12, so the
  0.23.1 fix cannot resolve; pillow 13.0.0 has CVE-2026-137940 with no fixed
  release on PyPI. Each entry in `security/pip_audit_allowlist.toml` records
  the reason and the unblock condition, and the audit passes with three
  allowlisted findings.

## [3.6.0] - 2026-12-21

### Added
- **WP-5 denoise engine picker and DPDFNet engine
  (PLAN_2026-12-17_feature_roadmap.md).**
  `noise_reduction/core/models.py` names `BROADBAND_ENGINES =
  ("spectral", "rnnoise", "dpdfnet")`, `RNNOISE_ENGINE`, `DPDFNET_ENGINE`,
  keeps `NEURAL_ENGINE` as the RNNoise alias, maps stored `"neural"` through
  `normalise_broadband_engine`, and adds `rnnoise_selected()` /
  `dpdfnet_selected()` / `neural_selected()` plus a `NoiseReductionParams`
  `__post_init__` normaliser. NEW `noise_reduction/core/dpdfnet_engine.py` is
  the lazy `dpdfnet` adapter: `DPDFNET_MODEL = "dpdfnet2_48khz_hr"`,
  `missing_dependency_reason`, `require_dpdfnet`, `denoise_samples` calling
  `dpdfnet.enhance` once per channel at the source rate with float32 length
  clamping, blend and `attn_limit_db=DPDFNET_ATTN_LIMIT_DB` (12.0 dB, changed
  2026-12-21 after the live music run; see Fixed), and `denoise_segment` keeping rate,
  channels, length and `sample_width`. `noise_reducer.py` routes `rnnoise` to
  `neural_gate` and `dpdfnet` to `dpdfnet_gate`; `neural_dependency_reason` refuses
  unknown engines and checks the selected package lazily; `check_neural_bit_depth` and
  the pipeline's 16-bit suffix/`_neural_output_is_16_bit` apply only to RNNoise,
  so DPDFNet preserves source bit depth and accepts 24-bit sources.
  `audio_suite_shared/optional_deps.py` adds `DPDFNET` (module `dpdfnet`,
  floor 0.6.0, 30 MB) and changes `TOOL_REQUIREMENTS` to tuples of
  requirements (`audio_refinery`: RNNoise + DPDFNet; `stem_separator`: Demucs);
  `doctor_cli.extra_statuses` probes every requirement and `pyproject.toml`
  `ml` adds `dpdfnet>=0.6.0` (`uv.lock` 166 -> 170 packages).
  `audio_refinery/cli.py`, `utils/cli_args.py`, `utils/settings.py`,
  `app.py`, `ui/setup_tab.py` and `master_driver/runner/arg_builder.py` carry
  `spectral|rnnoise|dpdfnet`; unknown values are kept and refused (including an
  `Invalid Engine` dialog in the GUI), legacy `"neural"` settings load as
  `rnnoise`, the setup panel has three radios with the blend shared and the
  16-bit opt-in/guide link shown only for RNNoise, and DPDFNet gets its own
  guide link; `arg_builder` emits the selected engine and blend and only sends
  `--allow-16bit-output` for RNNoise. `guide_links.py` re-anchors the neural
  target to `Engine - RNNoise` and adds `audio_refinery.noise.dpdfnet`.
  Guide, CLI reference, README, THIRD_PARTY_NOTICES, CLI schema/payload corpus,
  CHANGELOG and this file updated; `guide_text_moves.tsv` AR-10/AR-11 follow
  the renamed RNNoise heading. Follow-up with the desktop connected: the real
  DPDFNet test passed (`1 passed, 19 deselected` with `--no-cov`, with the model
  cached), the real Audio Refinery window was checked with Spectral gate,
  RNNoise and DPDFNet each selected, and `utilities/capture_guide_shots.py`
  captured the new Noise Reduction close-up (`images/noise_reduction.png`, with
  the stage and broadband noise reduction ticked and DPDFNet selected), refreshed
  the other Audio Refinery figures and `build_user_guides.py` rebuilt that guide.
  Spike evidence on
  the 3-minute 48 kHz stereo fixture (`dpdfnet2_48khz_hr`, per channel): 61.45 s
  wall, 0.34x real time, shape `(8640000, 2)` float32 finite, noise gaps
  -29.12 -> -67.10 dB (37.98 dB reduction), synthetic speech -20.18 -> -36.41 dB
  (-16.23 dB change); 44.1 kHz fixture: 61.67 s, 0.34x real time, gaps 38.07 dB
  reduction, synthetic speech -17.97 dB change. Native `enhance` downmixes
  stereo, so the adapter loops channels; the package downloads model weights
  from Hugging Face `main` without a checksum (residual risk); no music engine
  exists on PyPI, so the Decision Log records "none" for music. New
  `noise_reduction/tests/test_dpdfnet_engine.py` (fake package: availability,
  per-channel calls source rate, trim/pad, blend, refusal, rate/channel/width
  preservation; `real_ml` real-model test) plus DPDFNet/legacy/unknown-engine
  tests in `test_noise_reducer.py`, Audio Refinery CLI/args/app/settings/setup/
  pipeline tests, Master Driver runner tests, optional-deps and doctor tests.
- **Converter encoding options, stream copy, artwork mapping and overwrite
  rules (WP-4, PLAN_2026-12-17_feature_roadmap.md).** NEW
  `music_format_converter/core/encoding_options.py` owns `EncodingOptions`,
  the per-codec capability table (`CodecCapability`, `LOSSY_CAPABILITIES`),
  `RATE_MODES`, `RESAMPLERS`, `OVERWRITE_RULES`, `ARTWORK_FORMATS`,
  `parse_bitrate`, `rate_error`, `sample_rate_error`, `validation_errors`,
  `rate_control_args`, `copy_codec_allowed` (`COPY_COMPATIBILITY`) and
  `is_mp4_output`, shared by CLI, GUI and Master Driver. FFmpeg 8.0.1
  `aresample` accepts only `swr` and `soxr`, so the plan's `sox` option is
  not offered (D29). `ffmpeg_params.py` emits the preset or explicit
  bitrate/VBR/CBR arguments, the selected `aresample=resampler=<engine>`
  filter, a `-codec:a copy` branch with no filter, and a format-aware artwork
  map: MP3, M4A, MP4, ALAC, FLAC and WMA use
  `-c:v copy -map 0:a -map 0:v? -map -0:V? -map_metadata 0`; WAV, AIFF/AIF,
  OGG, Opus, SPX, AAC and WavPack use `-vn -map 0:a` with the same metadata
  maps because FFmpeg 8.0.1 rejects or drops a picture stream there (D30).
  The resampler default is re-exported from `encoding_options` and the CLI's
  sample-rate and bit-depth choices read the shared preset lists. Copy
  validation and the core run refuse a non-auto bit depth on every target,
  and `copy_codec_allowed` normalises the ALAC output name to its M4A
  container. `sample_rate_error` refuses an explicit sample rate for SPX
  (libspeex accepts only 8, 16 or 32 kHz); `get_ffmpeg_params` validates
  through `validation_errors` so the builder and every front end share one
  rule set, and `source` leaves `-ar` off and lets FFmpeg pick a supported
  rate. NEW `music_format_converter/core/copy_support.py` holds the ffprobe
  audio-codec lookup and the atomic output-path claim, release and
  next-free-name helpers; NEW `music_format_converter/core/m4a_tags.py` holds
  the format-tag probe and the M4A/MP4/alac custom-tag mutagen post-pass that
  restores freeform `----:com.apple.iTunes:<key>` atoms FFmpeg drops.
  `file_processor.py` adds copy-compatibility skips, `[COPIED]` and
  `Stream copy (no encode)` reporting, in-place temp swap for copy, and
  overwrite replace/skip/rename with dry-run previews. `cli_args.py`,
  `cli.py`, `app.py`, `ui/setup_tab.py`,
  `master_driver/state/app_state.py`, `ui/cards/converter_card.py` and
  `runner/arg_builder.py` carry the new fields and validate through
  `EncodingOptions`; the GUI's Ask overwrite value prompts on live collisions
  only. `guide_links.py` adds the encoding and overwrite targets; guide, CLI
  reference, presentation, figures and `.docx` guides are rebuilt. Tests:
  new `music_format_converter/tests/test_encoding_options.py` (unit table plus
  real-FFmpeg acceptance: decoded rate/depth/duration/measured bitrate, each
  VBR/CBR mode, resampler chain, packet-MD5 copy, artwork/standard/custom tag
  equality in MP3/M4A/FLAC, a cover-art source converting to every output
  format with the picture kept only where supported, video/subtitle drop,
  overwrite rules, SPX sample-rate refusals) and
  extended `test_file_processor.py`,
  `test_cli_args.py`, `test_cli.py`, `test_app.py`, `test_setup_tab.py`,
  Master Driver card/state/runner tests, preset trio and utility-card option
  parity locks. No new dependency.
- **Restoration ordered chains, pure diagnosis and chain presets (WP-3,
  PLAN_2026-12-17_feature_roadmap.md).** `restoration/core/chain.py` adds the
  ordered `Stage`, validated `apply_chain`, per-stage measured `StageReport`,
  `ChainReport` keeping the mode metrics, pure `diagnose()` reusing each mode's
  measurement code, and named presets under the
  `restoration_chain_presets` suite-config key. `DeclipMetrics` gives declip a
  uniform metric; `inplace_workflow.report_substage` names the current stage
  through a `ContextVar`; `run_restoration` routes single modes and chains
  through `run_chain`; `diagnose_directory` reads a folder without writing.
  The CLI adds `--stages` and `--diagnose` (text or `diagnosis` JSON list), the
  window adds stage add/remove/up/down editing, chain presets and a confirmed
  Diagnose action, and the Master Driver card adds `restore_stages` mapped to
  `--stages` (with `--diagnose` declared not offered).   The payload corpus and
  schema are recorded; the guide, CLI reference, presentation and figures are
  rebuilt. The diagnosis controller and renderer live in
  `restoration/ui/diagnosis.py`: the controller talks to the window through
  the typed `DiagnosisHost` protocol mypy checks, the scan runs through
  `SuiteApp._start_worker`, results return through `_ui_updates` and
  `_dispatch_ui_message`, and the Diagnose button disables while scanning.
  `RestorationApp._worker_busy` is the single busy guard for Start, Diagnose
  and close; tests cover the real-root scan, refusal during runs and scans,
  close confirmation, worker errors and start failure, button state and the
  `TclError` path.
- **Shared waveform edit engine and time-selection model (WP-1 stage 1,
  PLAN_2026-12-17_feature_roadmap.md).** `audio_suite_shared/waveform_edits.py`
  adds pure sample-domain crop, delete, copy, paste-insert, fade (linear and
  equal-power), gain and peak-normalise operations on `(channels, samples)`
  float buffers, each returning a new buffer with a measured `EditReport`,
  plus the bounded 50-step `EditHistory`. `audio_suite_shared/trace_selection.py`
  adds the shared frame-based `TimeSelection`, its clamp, expand, contract and
  validate operations, and the `SelectionError` and seconds-bound checker that
  `spectral_repair.core.selection.TimeFreqSelection` now uses. Tests measure
  the edited audio and `documentation/docs/api.md` lists both modules. The
  Waveform Editor tool package, GUI and Spectral Viewer integration follow in
  the next stage.
- **Waveform Editor tool package, CLI, card and registration (WP-1 stage 2,
  PLAN_2026-12-17_feature_roadmap.md).**   `waveform_editor/` adds
  `core/edit_script.py` (grammar, per-file clipboard and measured results),
  `core/audio_io.py` (soundfile WAV/FLAC I/O with subtype preservation and the
  shared loader for other containers), `core/file_processor.py` (batch
  outcomes, copy/in-place rules, shared option validation, atomic writes and
  undo snapshots through `active_batch`), `utils/cli_args.py` (launcher
  grammar, re-exporting the shared validation used by the card and argument
  builder), `cli.py` (`waveform`), `app.py` and tests;
  `Waveform_Editor.pyw` is the headless launcher and
  `master_driver/ui/cards/waveform_editor_card.py` builds the UTIL card. The
  manifest ships `standalone=False` in this stage, so the driver requires a
  directory and runs the headless step in Parallel mode too.
  Registered in the manifest, CLI app/schema, guide registry, Master Driver
  state/argument builder/batch orchestrator, `pyproject.toml`, tests and the
  `posix-smoke` selection (five new modules, passed floor 1870). Generated
  README and docs index tables, platform matrix, presentation and guide
  `.docx` files are rebuilt; the CLI payload corpus and schema are recorded.
  The Tk editing window, Spectral Viewer integration and completion parity
  remain for the next stage.

### Changed
- **Spectral Repair multiple regions, harmonic heal and looped preview (WP-2,
  PLAN_2026-12-17_feature_roadmap.md).** `spectral_repair/core/selection.py`
  adds `TimeFreqSelection.describe()` and `RegionList` (ordered regions with
  one valid active choice). `spectral_repair/core/ops.py` adds `harmonic` to
  `HEAL_METHODS`: `_harmonic_heal` estimates each partial's phase advance from
  the frames beside a selected run, rebuilds the partial across the run from
  its boundary magnitude and phase, and leaves bins without a coherent
  partial to time interpolation; the time and frequency
  interpolators now process contiguous runs so the gap between disjoint
  regions stays untouched. It also adds `RegionReport`,
  `RepairReport.regions` and `as_region_report()`. `core/file_processor.py`
  adds `apply_to_regions()` and `settings_for_region()`; overlapping list
  regions are refused, each region's rendered audio is measured and the window's
  Apply keeps the typed panel fields authoritative while Apply All uses the
  ordered list. The report pane scrolls for multi-region reports and the save
  status prints the aggregate fall with its sign. `audio_suite_shared/audio_playback.py`
  adds `loop` to `play_audio()` and `_play_wav()`. The window
  (`spectral_repair/app.py`, `ui/setup_tab.py`, `ui/canvas.py`,
  `ui/results_tab.py`) adds the Regions list with Add/Remove Region, Apply All,
  per-region report blocks, Play Before, Play After and Stop; previews write a
  temporary WAV in the system temp folder and are removed on Stop, open or close.
  On the 440/660/880 Hz steady-partial fixture with a noise burst, harmonic's
  relative coefficient error inside the selection was 0.0072 against 1.760 for
  interpolation; unselected bins and rendered audio outside the edited region
  were unchanged. Tests cover `RegionList`, disjoint interpolation, the
  harmonic fixture, multi-region reports, preview loop and source bytes/mtime,
  playback looping and the CLI `--method harmonic` dry run. The Spectral
  Repair guide, CLI reference, Master Driver guide, new-user presentation and
  guide screenshot are updated and rebuilt; the changed-in budget is
  re-recorded.
- **The documentation and sale-pack rule follows the suite (D22,
  PLAN_2026-12-17_feature_roadmap.md).** `AGENTS.md` (*Documentation Formats*)
  and section 1 of the governing plan require every document under
  `documentation/` and the seller-side `sale/` pack to be updated whenever a
  tool, option, count, gate result or release status changes. The ignored
  `sale/` pack was refreshed to the current suite facts, and its deck and
  metrics PDFs rebuilt with `utilities/rebuild_sale_pdfs.py`.
- **Tour-card, UTIL-bullet and Master Driver tab locks for the new-user
  presentation (D23, PLAN_2026-12-17_feature_roadmap.md).**
  `tests/test_suite_docs_tool_coverage.py` now requires every first-party tool
  to head a card or slide outside the format-matrix and task-chooser slides,
  requires every UTIL card to have its own bullet in the Master Driver guide,
  keeps a card titled with a tool the driver excludes from UTIL
  (`UTILITY_TAB_EXCLUDED_IDS`) on the UNDO tab slide only, requires the Master
  Driver slide to list all five tabs and not claim Auto-Start/Auto-End on each
  tab, subtracts excluded tools from the category-count lock, and checks the
  suite overview's UNDO row. The deck generator gained the ten missing utility
  cards and an UNDO tab slide; the presentation was rebuilt with 28 slides,
  and the Master Driver guide now describes all 20 UTIL cards (CUE Sheet
  Generator, Artwork Extractor and Pitch / Time had no bullet). Its UTIL and
  Safe Operating Practices sections were also corrected and its `.docx`
  rebuilt. The changed-in budget was re-recorded to 3,975 note lines across 41
  versions.
- **The sale buyer deck is generated from code (D24,
  PLAN_2026-12-17_feature_roadmap.md).** `utilities/generate_buyer_presentation.py`
  rebuilds the 15-slide buyer deck in `sale/` from 15 slide builders, keeping
  the existing layout and Undo Tag Edits callouts; `--output` writes a copy for
  tests. `utilities/tests/test_generate_buyer_presentation.py` locks the slide
  count, Undo callouts, footers, Markdown figure and CLI path. The generated
  deck matched the previous file on shape geometry, text, styles and spacing;
  `utilities/rebuild_sale_pdfs.py --only deck` now regenerates the .pptx from
  code before export, and both sale PDFs were rebuilt with that script.
- **Buyer-deck measured figures are locked to the tree and sale pack (D25,
  PLAN_2026-12-17_feature_roadmap.md).**
  `utilities/tests/test_generate_buyer_presentation.py` now derives production
  and test Python lines, test functions, test modules, Markdown lines and
  bare-pytest collection from the tracked tree, and checks the generator's
  measured constants, the rendered `226k` test-line figure, replacement-cost
  arithmetic and every affected sale-pack source, rejects superseded figures
  left elsewhere in the sale sources, and compares the built sale deck's slide
  text with the generator. A synthetic-pack test proves
  stale values fail. The stale commit-history figures in the deck and sale pack
  were refreshed, and both PDFs rebuilt with `utilities/rebuild_sale_pdfs.py`.

### Fixed
- **DPDFNet attenuation limit and Audio Refinery launch settings (found by the
  2026-12-21 desktop live run).** `noise_reduction/core/dpdfnet_engine.py` adds
  `DPDFNET_ATTN_LIMIT_DB = 12.0` and passes `attn_limit_db` to
  `dpdfnet.enhance`. Before the fix the live GUI run on
  `tests/data/bpm_corpus/blues_shuffle_152.ogg` reported `Attenuated 89.8 dB
  (hum=off, broadband=dpdfnet)` with RMS -15.1 -> -104.7 dB; after the fix it
  reported `Attenuated 12.0 dB` with RMS -27.1 dB, peak -11.3 dB and correlation
  0.995 with the source. `audio_refinery/utils/cli_args.py` adds
  `RefineryArgs.explicit`, the argparse destinations actually named in argv
  (empty on a bare launch); the parser sets `allow_abbrev=False`, so an
  abbreviated option is discarded like any other unknown token instead of
  being half-applied. `audio_refinery/app.py` replaces the single overwriting
  `_apply_cli_args` body with `_apply_cli_stage_args`,
  `_apply_cli_cleanup_params`, `_apply_cli_tone_params` and
  `_apply_cli_noise_params`, which touch only named destinations: the frozen
  compressor and limiter settings are rebuilt through `dataclasses.replace`,
  and `hum_frequency`, `noise_start_ms`, `noise_end_ms`, `target_mode` and
  `target_peak` are gated one by one so `--no-hum-auto`, `--noise-start` or
  `--target-mode` keep their unnamed saved neighbours. It adds
  `_sync_stage_toggles` and extends `_sync_noise_panel` so stage, hum and
  broadband widgets follow restored settings and CLI flags. Presets also sync
  the stage boxes. `audio_refinery/ui/setup_tab.py` exposes
  `noise_widgets["hum_enabled"]`. Regression tests:
  `noise_reduction/tests/test_dpdfnet_engine.py` (fake records
  `attn_limit_db`; real-model tone and 20 s music stay bounded), fake `enhance`
  stubs in `test_cli.py`, `test_pipeline_stages.py` and `test_noise_reducer.py`
  accept the keyword, `audio_refinery/tests/test_cli_args.py::TestExplicitOptions`
  (bare launch, `=` syntax, abbreviations not applied), and
  `audio_refinery/tests/test_app.py` (bare launch keeps restored stages and
  noise switches; named flags override only what they name and keep unnamed
  saved values; `--stages` clears saved EQ and dynamics; a dynamics or
  `--eq-band` flag implies its stage; launch flags reach the stage and
  broadband boxes).
- **Guide capture covers the new editor figures and stops cropping matplotlib
  canvases at 120 dpi.** `utilities/capture_guide_shots.py` adds `ToolPlan`s
  for Artwork Extractor, CUE Sheet Generator, Spectral Repair and Waveform
  Editor, sample runs for Artwork Extractor and CUE Sheet Generator, the
  CUE Sheet Setup override, and a fixed synthetic stereo WAV opened through
  each editor's `_open_path`. After the window is mapped,
  `_resync_scaled_canvases` sends a Configure event at the widget's real size
  to each mapped canvas, because a DPI-aware Tk process makes matplotlib's Tk
  backend back a pre-map canvas at 1.25x and crop it. Regression tests:
  `utilities/tests/test_capture_guide_shots.py`,
  `waveform_editor/tests/test_app.py`, `spectral_repair/tests/test_app.py`,
  `spectral_repair/tests/test_setup_tab.py`,
  `tests/test_user_guide_hygiene.py` (D20 figure lock).

## [3.5.1] - 2026-12-17

### Changed
- **Undo Tag Edits moves to its own UNDO tab
  (PLAN_2026-12-17_master_driver_undo_tag_edits_tab.md).**
  `master_driver/ui/undo_tab.py` builds the open card and its guide link.
  `audio_suite_shared/tool_plugin.py::utility_tab_manifests` excludes the
  on-demand tool from the UTIL grid, Select All, utility launch validation and
  utility argument building.
  `master_driver/app.py` and `master_driver/ui_panels.py` add the UNDO tab after
  UTIL, hide the shared controls there and preserve shared state across tab
  switches. `build_card_shell` gains `start_expanded`.
  `audio_suite_shared/guide_links.py` adds `master_driver.undo`; the Master
  Driver and Undo Tag Edits guides and their `.docx` files are updated; ledger
  rows MD-10 and MD-11 move their destination. Tests cover the tab, launcher,
  state preservation, manifest filtering, guide target and ledger.
- **Guide-link move closes with the complete ledger, keep-list and prose-creep
  guard (Phase 7).** `tests/data/guide_text_moves.tsv` adds AX-01 and FR-01,
  reaching 161 rows; `audio_suite_shared/guide_links.py` adds
  `file_reorganizer.setup.dry_run`; `file_reorganizer/app.py` replaces the
  action caption with a `Guide: Mode` link and `file_reorganizer/tests/test_app.py`
  locks it. `tests/test_guide_links.py` now locks all 161 rows, the 13-entry
  keep-list, the essential control labels and the prose-creep guard over the
  touched UI modules. Audit follow-ups move the five package Setup-link locks
  into each tool's `test_app.py` to satisfy the test-naming lock, drop stale
  line numbers from moved plan citations, and re-wrap one technical changelog
  line. `utilities/changed_in_budget.py --record` re-records the 3.5.1 note
  budget.
- **Master Driver shell and card explanations move into the guides (Phase 6).**
  `master_driver/ui/enrich_tab.py` removes the caption above the cards,
  `master_driver/ui/settings_tab.py` replaces the footer note with a
  `GuideLink`, and `master_driver/ui/utilities_window.py` adds one
  `Guide: Run order` link on the UTIL tab. `master_driver/ui/cards/*` replaces
  the card descriptions with one Guide link to the tool guide and removes the
  per-card run-order note hook from `_card_base.py`; `card_order.py` keeps
  `format_run_order`. `audio_suite_shared/guide_links.py` adds the
  `master_driver.settings` and `master_driver.run_order` targets. The Master
  Driver guide adds the CD Ripper own-mode note, the Plugins generic-card note
  and the 21-row Run Order Notes table; its `.docx` is regenerated. The
  Album Art Normalizer card drops its own-mode note because the tool follows
  the Master Driver Mode option; `master_driver/tests/test_runner.py` and
  `album_art_normalizer/tests/test_app.py` lock the control-strip mode reaching
  the child, and the Album Art Normalizer guide says the batch uses the selected
  mode.
  `tests/data/guide_text_moves.tsv` adds the 45 Phase 6 rows;
  `tests/test_guide_links.py` locks the Phase 6 ids and G13/G14 coverage;
  `master_driver/tests/test_ui_cards.py` and `test_utilities_window.py` lock
  the card links and tab link. `utilities/changed_in_budget.py --record`
  re-records the 3.5.1 note budget.
- **Repair, conversion, channel and file-handling explanations move into the
  guides (Phase 5).** `audio_suite_shared/guide_links.py` registers the 23
  Phase 5 targets. `restoration/ui/setup_tab.py`, `track_splitter/app.py`,
  `channel_tools/app.py`, `duplicate_finder/ui/setup_tab.py`,
  `music_format_converter/ui/setup_tab.py`, `cue_sheet/app.py`,
  `audio_joiner/app.py`, `pitch_time/app.py` and
  `stem_separator/ui/setup_tab.py` replace inline text with `GuideLink`
  widgets and shorten the compound labels that keep their control words. The
  Restoration, Track Splitter and Music Format Converter guides add their
  G11/G12/G09 wording, and their `.docx` files are regenerated.
  `tests/data/guide_text_moves.tsv` adds the 25 Phase 5 rows;
  `tests/test_guide_links.py` locks the Phase 5 ids and the G09/G11/G12 and
  kept-notice coverage; focused Setup-tab tests follow the links in each tool's
  `test_app.py` for Track Splitter, Channel Tools, CUE Sheet Generator,
  Audio Joiner and Pitch / Time. The review pass keeps one MP3
  loudness link, trims duplicated guide phrasing from the added Track Splitter
  sentence and the Restoration Setup bullet, and moves the repeated link
  lookup into `tests/quick_help.py`.
  `utilities/changed_in_budget.py --record` re-records the 3.5.1 note budget.
- **Quick Help reaches the remaining standalone windows.**
  `master_driver/app.py` adds Help > Quick Help; `spectral_repair/app.py`,
  `spectral_viewer/app.py` and `audio_suite_shared/undo_gui.py` add a Quick
  Help button beside Help and Glossary. `audio_suite_shared/guide_links.py`
  adds their section lists (33 guides with Quick Help). Their guides add
  Quick Help text and the `.docx` files are regenerated;
  `tests/test_guide_links.py`, `master_driver/tests/test_app.py`,
  `spectral_repair/tests/test_app.py`, `spectral_viewer/tests/test_app.py`
  and `audio_suite_shared/tests/test_undo_gui.py` lock the entries, buttons,
  button order, sections and guide wording; `tests/quick_help.py` holds their
  shared Tk checks. `audio_suite_shared/guide_viewer.py` rejects
  DTD-bearing document XML before parsing, `documentation/docs/api.md` lists
  `guide_links` and `guide_viewer`, and `tests/test_guide_viewer.py` locks the
  rejection. `audio_suite_shared/styles.py` adds `LINK`, refreshed by
  `set_theme_mode` for the active palette and theme, and
  `audio_suite_shared/ui_common.py` uses it for `GuideLink` text.
  `tests/test_docs_formats.py` and `.github/workflows/ci.yml` add
  the guide-link and Quick Help locks to the docs-locks job, and bare plan
  citations in `PLAN_2026-12-16_ui_explanations_to_guides.md` become
  repo-root-relative. `utilities/changed_in_budget.py --record` re-records the
  3.5.1 note budget.
- **CD Ripper gains Quick Help.** `audio_suite_shared/ui_common.py` adds
  `open_quick_help`, the shared section-index window that `SuiteApp` now
  delegates to; `audio_suite_shared/guide_links.py` adds the `cd_ripper`
  Quick Help sections and the `rip` label (29 guides with Quick Help).
  `cd_ripper/app.py` adds the Quick Help button. The CD Ripper guide adds
  `Quick Help` and its `.docx` is regenerated;
  `tests/test_guide_links.py` and `cd_ripper/tests/test_app.py` lock the
  sections, guide wording and button. `utilities/changed_in_budget.py --record`
  re-records the 3.5.1 note budget.
- **Analysis and inspection explanations move into the guides (Phase 4).**
  `audio_suite_shared/guide_links.py` registers the 13 Phase 4 targets.
  `audio_suite_shared/ui_common.py` adds `parallel_target`, `help_target` and
  `help_target_text` to `AnalysisSetupFrame`, removes its unused caption and
  help-paragraph parameters, and adds a target option to `add_parallel_row`.
  `bpm_analyzer/ui/setup_tab.py`,
  `key_detector/ui/setup_tab.py`, `mood_analyzer/ui/setup_tab.py`,
  `tempo_analyzer/ui/setup_tab.py`,
  `cd_ripper/ui/format_config_panel.py`, `metadata_config_panel.py`,
  `results_tab.py`, `setup_tab.py`, `drive_config_panel.py`,
  `library_stats/app.py` and `spectral_repair/ui/setup_tab.py` replace inline
  text with `GuideLink` widgets and shorten C2 summaries. The Mood Analyzer,
  Library Statistics, CD Ripper and Tempo Analyzer guides add their G04/G10
  and destination wording, and their `.docx` files are regenerated.
  `tests/data/guide_text_moves.tsv` adds the 15 Phase 4 rows;
  `tests/test_guide_links.py` locks the Phase 4 ids and G04/G10 coverage;
  focused tool tests follow the links and lock SP-01.
  `utilities/changed_in_budget.py --record` re-records the 3.5.1 note budget.
- **Audio Refinery explanations move into the guide (Phase 3).**
  `audio_suite_shared/guide_links.py` registers the 17 Phase 3 targets.
  `audio_refinery/ui/setup_tab.py`, `plugins_panel.py`, `results_tab.py`,
  `audio_enhancer/ui/setup_tab.py`, `audio_normalizer/ui/setup_tab.py` and
  `pop_click_remover/ui/setup_tab.py` replace inline explanations with
  `GuideLink` widgets and shorten compound checkbox labels. The Audio Refinery
  guide adds the G05–G08 coverage and its `.docx` is regenerated.
  `tests/data/guide_text_moves.tsv` adds the 20 Phase 3 rows;
  `tests/test_guide_links.py` locks the Phase 3 ids and G07 coverage;
  `audio_refinery/tests/test_setup_tab.py`, `test_plugins.py`,
  `test_results_tab.py`, `audio_enhancer/tests/test_setup_tab.py`,
  `audio_normalizer/tests/test_setup_tab.py` and
  `pop_click_remover/tests/test_setup_tab.py` follow the links.
  `utilities/changed_in_budget.py --record` re-records the 3.5.1 note budget.
- **The per-file change-note lock is re-baselined for 3.5.1.** BASE_COMMIT is
  now `94c740f` and NOTE_MARKER is `Changed in 3.5.1`, so the 3.5.0 notes stay
  as each file's own history; `utilities/changed_in_budget.py --record` adds
  the 3.5.1 window to the baseline.
- **Guide links share one target registry, one section reader and one moved-text
  ledger.** `audio_suite_shared/guide_links.py` derives stable section targets
  from `platform_utils.guide_to_program`; `audio_suite_shared/guide_viewer.py`
  reads a section from the shipped `.docx` with `zipfile` and
  `xml.etree.ElementTree` and never imports `python-docx`;
  `audio_suite_shared.ui_common.GuideLink` is the shared button;
  `platform_utils.locate_guide` and `resolve_guide_path` feed both Help and the
  reader. The 27 shell windows drop `run_summary` for one Overview link and
  Quick Help becomes a section index; the shared scope and analysis-duration
  captions are passed per-tool target keys. `tests/data/guide_text_moves.tsv`
  starts the moved-text ledger with the 31 Phase 1 rows, and
  `tests/test_guide_links.py` and `tests/test_guide_viewer.py` lock targets, UI
  keys, moved text, extraction, fallbacks and the Quick Help index.
  `tests/test_release_notes.py` declares `.tsv` as a comment-less test-data
  exception, and the Setup, shell and Mood Analyzer tests follow the link.
  `utilities/changed_in_budget.py --record` re-records the 3.5.1 note budget
  for the Phase 1 release lines.
- **Enrich and tagging tool explanations move into their guides (Phase 2).**
  `audio_suite_shared/guide_links.py` registers the 23 Phase 2 targets;
  `master_driver/ui/cards/_card_base.py` adds `CardGuideLink` and
  `album_art_normalizer_card.py` uses it. The eight Setup modules replace
  inline explanations with `GuideLink` targets.
  `tests/data/guide_text_moves.tsv` adds 23 rows and
  `tests/test_guide_links.py` locks Phase 2 ids, multi-source ledger rows,
  `CardGuideLink` keys and the Audio Fingerprinter G03 key guidance;
  `album_genre_tagger/tests/test_setup_tab.py`,
  `tag_field_updater/tests/test_app.py` and
  `master_driver/tests/test_ui_cards.py` follow the links. The eight guide
  `.docx` files are regenerated, and `utilities/changed_in_budget.py --record`
  re-records the 3.5.1 note budget for the six new release lines.
- **The 3.5.1 installer is built from the release-cut tree.** No source line
  changed for the build: `pyproject.toml` already carried `version = "3.5.1"`
  from `73a89c8` (`release: cut 3.5.1`), and it stays the single source.
  `pwsh -File packaging/build_installer.ps1`, run from the repository root
  with its defaults, read that value, staged 38 packages and 34 user guides
  from the requirement allowlist, copied the uv-managed
  python-build-standalone runtime, installed the 20 runtime dependencies into
  it, and compiled `packaging/dist/AudioSuite-Pro-Setup-3.5.1.exe` with Inno
  Setup 6. The staged copy reports its own version -
  `runtime/python.exe -m audio_suite_shared.cli_app --version` prints
  `audiosuite, version 3.5.1` - which is the line Help > About shows, because
  both read `project_version.declared_version()`. Every lock that walks the
  repository already skips `packaging/build`, so `test_auto_end.py`,
  `test_filename_safety.py`, `test_guide_resolution.py`,
  `test_shared_code_reuse.py`, `test_tooling_targets.py` and
  `test_test_file_naming.py` pass with the staging tree present (56 passed).
  The staging tree is then removed, because it is gitignored build output.

### Fixed
- **Undo Tag Edits applies the suite theme through the shared bootstrap.**
  `audio_suite_shared/undo_gui.py::UndoTagEditsApp` now calls
  `bootstrap_tool_app` instead of configuring the root and calling
  `setup_window` directly, so it loads the saved theme mode, palette,
  typography and ttk styles before building its widgets. New Tk tests lock
  the Teal/Dark state in the window and the repo theme-contrast sweep builds
  it in all four theme states.
- **Audio Refinery Quick Help and the tool and ENRICH *Include subfolders*
  links are wired.**
  `audio_suite_shared/guide_links.py` adds the Audio Refinery Quick Help
  headings (raising the linked shell guides from 27 to 28) and registers
  shared *Include subfolders* targets for `metadata_scrubber`,
  `album_art_sync`, `asx_extractor`, `channel_tools`, `key_detector` and
  `mood_analyzer`. `ui_common.BaseSetupFrame.add_recursive_row` labels the
  shared link `Guide: Include Subfolders`, and `AnalysisSetupFrame` accepts a
  `recursive_target` key. Metadata Scrubber, Album Art Sync, ASX Playlist
  Extractor, Channel Tools, Key Detector and Mood Analyzer pass or render
  their target; the Audio Refinery link uses the shared label.
  `master_driver/ui/enrich_tab.py` adds the shared link to the global ENRICH
  switch through the new `master_driver.enrich.include_subfolders` target.
  The Master Driver guide splits the ENRICH scope explanation into its own
  paragraph, and the Album Art Sync guide adds the Setup bullet; both `.docx`
  files are regenerated. `tests/test_guide_links.py` expects 28 Quick Help guides;
  `tests/test_setup_tab_order.py`, `master_driver/tests/test_enrich_tab.py` and
  the five affected tool Setup tests lock the links.
- **The guide reader's anchor highlight has an explicit foreground.**
  `audio_suite_shared/guide_viewer.py` configures the anchor tag with
  `ANCHOR_BACKGROUND` and `ANCHOR_FOREGROUND` and sets explicit selection
  colours on the text widget, so dark-mode text does not become white on the
  pale-yellow highlight. `tests/test_guide_viewer.py` locks the anchor tag
  colours with a white theme foreground.
- **The CD Ripper guide's `.docx` embeds its current screenshots.**
  Regenerating `CD_Ripper_User_Guide.docx` makes the guide's embedded Setup &
  Lookup and Rip pictures match the committed screenshot files again, so
  `tests/test_user_guide_hygiene.py::test_artefacts_match_their_sources` passes.
- **Path validation accepts every legal path name.**
  `InputValidator.validate_file_path` replaced the ASCII `SAFE_PATH_PATTERN`
  allowlist with the shared `ILLEGAL_FILENAME_PATTERN` checked on each path
  component except the drive/root anchor, so brackets, parentheses,
  apostrophes, commas, ampersands and accented letters pass while traversal,
  reserved device names, control characters and forbidden characters stay
  refused. `audio_suite_shared/tests/test_input_validator.py` and
  `tests/security/test_input_validator.py` cover the reported album folder and
  the legal and illegal cases; `master_driver/tests/test_app.py::TestBrowseValidation`
  and `master_driver/tests/test_refinery_tab.py::TestRefineBrowseActions` prove
  the Master Driver and Refinery pickers accept the reported path.
  `documentation/docs/user/security.md` now describes the rule without the old
  allowed-path-set wording. The old test that required a non-ASCII path to be
  rejected was replaced with positive contracts.
- **CD Ripper selects a multi-disc release's matching medium.**
  `cd_ripper/core/disc.py::_select_medium` picks the medium whose `disc-list`
  holds the drive's disc ID, then the medium whose track count matches the TOC
  (track durations break ties), instead of merging every medium by track
  position. `_apply_release` records `disc_number` and `disc_total` on each
  track, `MetadataConfigPanel` shows them in a read-only Disc field, and
  `TestMultiDiscSelection` covers disc 1 and disc 2 of a two-medium release.
  The CD Ripper guide and its Setup & Lookup figure are regenerated.
- **The writing-window sweep parses the source instead of searching text.**
  `tests/test_suite_app_contract.py::test_every_writing_window_asks_before_a_live_run`
  now uses `ast` to require a real `_live_write_confirmed` call and rejects a
  `start_processing` definition on the two inherited windows; its self-check
  proves a comment or string mention is ignored. It also asserts that
  `SuiteApp.start_processing` still calls the confirmation.
- **The Tag Editor scan keeps a stop requested before it starts.**
  `TagEditorProcessor.scan_directory` no longer clears the processor's stop
  flag; the window clears both signals at the start of each run.
  `test_a_stop_set_before_scan_directory_is_not_lost` covers it.
- **The Music Format Converter CLI refuses an empty `--quality` value.**
  `music_format_converter/cli.py` treated an empty string as highest; it now
  raises `click.UsageError` (exit 2) like any other unsupported value, locked
  by `test_an_empty_quality_is_refused`. This file also stops calling the
  `QUALITY_PRESETS` tuple a key set.
- **Review clean-ups in the Spectral Repair and Mood Analyzer tests.**
  `spectral_repair/tests/test_app.py` simplifies a single-item `with` block and
  adds `_save` success, missing-file and failure tests plus the two undo-save
  failure paths; `mood_analyzer/tests/test_app.py` drops a redundant local
  `tkinter` import and assertion; `tag_editor/ui/app.py` fixes the
  `unstoppped` comment spelling.

## [3.5.0] - 2026-12-15

### Changed
- **Card settings persistence shares one variable list and one config
  section.** `AppState` carries a `CARD_SETTING_NAMES` tuple beside
  `module_toggles`, and `suite_config.save_card_settings` and
  `load_card_settings` write and read those keys with type checks, keeping a
  missing key's default and embedding the same block in `save_app_state` /
  `load_app_state`. The driver loads the block after theme setup and saves on
  close. `TestCardSettingsPersistence` sets, saves, reloads into a fresh state
  and covers a missing key and a wrong-typed value.
- **A blocked utility builder carries its field reason with the empty list.**
  `BlockedArgs` subclasses `list` in `master_driver/runner/arg_builder.py`, so
  the File Reorganizer, Tag Field Updater and Stem Separator builders keep
  their field-specific sentence while still comparing equal to `[]`.
  `_build_utility_tool_args` preserves it, and the Settings Required dialog in
  `master_driver/tool_launcher.py` prints one `Name: reason` line per step;
  tests in `test_tool_launcher.py` and `test_runner.py`.
- **A sweep test now walks every utility parser option.**
  `tests/test_utility_card_option_parity.py` maps every long option in each
  utility's `utils/cli_args.py` to a card variable, a shared Run Controls
  variable or a declared not-offered reason, asserts each declared map is
  non-empty, rejects an unlisted option, and gives the two parser-less tools
  (`undo_tag_edits`, `example_tool`) a declared reason.
- **Cards import the tool's own option sets and share the in-place slider.**
  Converter quality presets live only in the converter's `ffmpeg_params.py`
  (`QUALITY_PRESETS`); CD Ripper formats come from
  `CD_RIPPER_FORMATS` in `metadata_resolver.py` with `FORMAT_DISPLAY` derived
  from it; Track Splitter imports `BOUNDARY_RULES`; Tempo imports
  `TEMPO_SCHEMES`; Spectral Viewer bounds come from `utils/cli_args.py`. The
  shared `update_choice_slider` in `audio_suite_shared/ui_rows.py` (re-exported
  by `ui_common.py`) moves an existing Scale without rebuilding it, and the
  Converter and CD Ripper panels follow their format variable through a write
  trace. Tests cover each card set and the no-event slider update.
- **Card rows return their caption and required lines share the wrapping
  caption.** `_add_browse_row` and `add_folder_row` return `(entry, button,
  label)`; the Duplicate Finder card uses the caption directly instead of
  searching labels. `add_card_message` and `add_required_caption` use
  `add_wrapping_caption` and `rewrap_caption`, so the File Reorganizer and Tag
  Field Updater required lines hide when filled and rewrap to the card's wider
  width. Tests cover the caption return, both hints and a 700-pixel resize.
- **Utility cells now track readiness and run-order notes.** `_CardCell` holds
  `card_step`, `card_ready`, `card_watchers` and `card_run_note`;
  `master_driver/ui/utilities_window.py` reads the builder's answer for the
  Ready/Blocked mark and traces every state variable plus module toggles to
  refresh it. `master_driver/ui/card_order.py` holds one `RUN_ORDER_NOTES`
  sentence per built-in utility and `format_run_order`, the cards render their
  sentence and the driver's run report prepends the `Order:` line. Tests in
  `test_utilities_window.py` and `test_app.py`.
- **Spectral Viewer batch export and typed validation are shared helpers.**
  `spectral_viewer/core/spectrogram.py` gains `render_folder` and
  `BatchImage`, used by both the CLI and `app.export_batch`; `main()` exports
  the folder only when `--output-dir` is set and the launch came from the
  driver, otherwise it opens the window. `window_error` in
  `spectral_viewer/utils/cli_args.py` holds the numeric bounds shared by the
  CLI validator, the card message and the builder; `pattern_error` in
  `track_splitter/core/naming.py` is shared by the card, builder and parser.
  `spectral_viewer/tests/test_app.py` covers PNG output, dry-run silence and
  the no-folder window; `test_runner.py` covers the low and high bounds.
- **Two existing parity fixtures now follow the new card rules.**
  `tests/test_driver_handshake_contract.py` gives the Spectral Viewer fixture
  zero window bounds so its builder emits argv, and
  `tests/test_tag_field_updater_patterns_parity.py` clears the pattern before
  the build so the required line is showing; both keep their original
  assertions.
- **The Start Menu notice catch is a named BLE001 boundary.** The best-effort
  `shower` call in `audio_suite_shared/venv_bootstrap.py` now carries
  `# noqa: BLE001 - the notice is best-effort`, because a missing display must
  never stop the wrong interpreter from exiting; `ruff check .` is clean.
- **The theme contrast lock covers the required captions in both palettes.**
  `tests/test_theme_contrast.py` builds a required caption under all four
  light/dark states, asserts at least 4.5:1 contrast, and includes a guard
  that a deliberately low-contrast pair fails the same measurement.
- **A change note now names the release that shipped it.** The commits after
  `v3.3.1` added 205 note lines that still read `Changed in 3.3.1`, although
  that work shipped in 3.4.0, so each line now reads `Changed in 3.4.0`. A
  note that really shipped in 3.3.1 keeps its marker. The baseline that
  `utilities/changed_in_budget.py --record` wrote follows: 3531 note lines
  across 38 versions.
- **The 3.4.0 installer is built from the release-cut tree, and the gate is
  green at that version.** No source line changed for the build: `pyproject.toml`
  already carried `version = "3.4.0"` from `ad18b39` (`release: cut 3.4.0`),
  and it stays the single source. `pwsh -File packaging/build_installer.ps1`,
  run from the repository root with its defaults, read that value, staged the
  payload from the requirement allowlist, copied the uv-managed
  python-build-standalone runtime, installed the runtime dependencies into
  it, and compiled `packaging/dist/AudioSuite-Pro-Setup-3.4.0.exe` with Inno
  Setup 6. The staged copy reports its own version -
  `runtime/python.exe -m audio_suite_shared.cli_app --version` prints
  `audiosuite, version 3.4.0` - which is the line Help > About shows, because
  both read `project_version.declared_version()`. The first run against that
  tree failed four tests, and all four were one defect: three locks walk the
  repository and did not skip the installer's gitignored `packaging/build`,
  whose staged copy of every module and bundled CPython `Lib/test` corpus made
  `test_auto_end.py` report the shell twice and made `test_filename_safety.py`
  and `test_guide_resolution.py` raise `UnicodeDecodeError` - the gap
  `test_e4_dead_code_lock.py` and `test_cli_helpers_ast_lock.py` closed in
  2.1.6, left open in the three locks that landed since. Every walk now skips
  `build`/`dist`; the two files that gained a note moved 3.4.0's count from
  208 to 210, so `utilities/changed_in_budget.py --record` is re-run and the
  baseline holds 3533 lines across 38 versions. The staging tree is then
  removed, because it is gitignored build output, so the gate runs on the tree
  the repository ships: `compileall` OK, `ruff check .` and
  `ruff format --check .` clean, `mypy .` clean (634 files), bandit 0 High /
  0 Medium (81 Low), and bare `pytest` 14637 passed, 2 skipped, 35 deselected,
  90.21 % coverage.
- **The guide-figure capture fills a finished run's report line and dry-run
  heading.** `utilities/capture_guide_shots.py` gains `SampleRun.report`, the
  Dry Run completion heading for the tools whose heading varies by mode, a
  Setup override for Library Statistics' own scan modes and for Pitch / Time's
  Live Update sample, and an invented Undo Tag Edits history, so a regenerated
  figure cannot show "No report was written for this run", an invalid scan
  mode, the wrong heading or the developer's own undo history. The added
  `Changed in 3.4.0` note line moves 3.4.0 from 261 to 262, and
  `tests/data/changed_in_baseline.json` is re-recorded at 3585 lines across 38
  versions. `documentation/user_guides/suite_overview/generate_presentation.py`
  carries its own `Changed in 3.4.0` note for the corrected deck.

- **Every writing window asks the live-write question through the shell's
  helper.** `SuiteApp._live_write_confirmed(*, is_live=None)` accepts an
  explicit live flag and checks a missing or hidden root safely; every writing
  shell window calls it before a live run, with Key Detector and Mood Analyzer
  using the base path.
  `tests/test_suite_app_contract.py::test_every_writing_window_asks_before_a_live_run`
  sweeps the writing windows, and `audio_suite_shared/tests/test_suite_app.py`
  covers the explicit live and dry flags.
- **Artwork Extractor's close handler answers the run-in-progress question.**
  While its worker thread is alive, `_on_close` asks `Run In Progress`, requests
  the shared stop on `Yes`, and defers `_close_now` until the run's completion
  or error handler runs; an idle window closes at once. `TestClosingDuringARun`
  in `artwork_extractor/tests/test_app.py` covers both answers and the idle
  close.
- **Mood Analyzer checks its own start input through a new shell hook.**
  `SuiteApp._validate_extra_start_inputs` is the hook a window overrides before
  the live-write question; `MoodAnalyzerApp` checks the typed duration against
  the shared 10-600 bounds and shows `Invalid Duration`. Tests in
  `mood_analyzer/tests/test_app.py`.
- **Converter quality tiers are explicit and invalid CLI values fail.**
  `music_format_converter/core/ffmpeg_params.py` routes the four named tiers
  through its preset table, with low mapped to 128 kbps MP3/AAC/M4A/MP4/WMA, Ogg
  quality 4, Opus 96 kbps and 16-bit AIFF; `music_format_converter/cli.py`
  accepts only the four `QUALITY_PRESETS` tiers and raises `click.UsageError`
  (exit 2) for unknown or numeric values. Tests in
  `music_format_converter/tests/test_cli.py` and `test_file_processor.py`.
- **Metadata Scrubber help names audio and video containers.** The `scrub`
  command help string now reads `Scrub metadata from the supported audio and
  video files.`;
  `metadata_scrubber/tests/test_cli.py::test_help_names_supported_audio_and_video_files`
  guards it.
- **InputValidator.validate_file_path is kept because it is already wired
  through the shared directory validator.** `validate_directory_path` calls
  `validate_file_path`; the Master Driver main folder picker and the Audio
  Refinery folder pickers use `validate_directory_path`, so the file-path check
  runs on those UI paths. Its docstring now states that contract, and
  `master_driver/tests/test_app.py::TestBrowseValidation` covers an unsafe pick
  and a valid folder. No broad UI enforcement was added because the pattern
  would reject valid non-ASCII folder names.
- **Channel Tools records one undo batch for each run.** The worker wraps
  `active_batch("channel_tools", UNDO_OPERATION)` and `_start_channels` records
  the baseline; `channel_tools/tests/test_app.py::TestUndoThisRun` checks the
  batch boundaries and baseline.
- **Restoration records one undo batch for each run.** `_run_batch` uses
  `active_batch(DRIVER_TOOL_ID, operation)` with the mode operation constants,
  and `start_processing` records the baseline;
  `restoration/tests/test_app.py::TestUndoThisRun` covers both.
- **Audio Refinery snapshots the audio bytes it overwrites.** All pipeline
  snapshot sites use `record_audio_overwrite_snapshot`, and `start_processing`
  records the baseline after the live-write confirmation; the refinery pipeline
  tests cover the byte-level in-place restore.
- **Pitch / Time records results and replaced result files for undo.** The
  engine snapshots an existing destination with
  `record_audio_overwrite_snapshot` or records a new result with
  `record_file_reorg_snapshot(source, dest, "copy")`; the GUI worker wraps
  `active_batch("pitch_time", UNDO_OPERATION)`, and `_start_run` clears the old
  batch id and records the undo baseline after the live-write confirmation.
  `pitch_time/tests/test_app.py::TestUndoThisRun` checks the batch boundaries
  and the baseline; `test_engine.py` covers the undo records.
- **Undo This Run reports the real `RevertResult` outcome.**
  `SuiteApp._undo_last_run` reads `reverted`, `failed`, `skipped` and `errors`
  instead of the nonexistent `restored` field. It reports restored and skipped
  counts, logs each error, shows the first errors in an `Undo Incomplete`
  warning, and keeps the button and batch id when a revert fails so the user
  can retry. `audio_suite_shared/tests/test_suite_app.py::TestUndoLastRun`
  covers success with skipped files and a failed partial restore.
- **Spectral Repair adds an Undo Save action beside Save.** `SpectralRepairApp`
  remembers the last save's batch id, adds `undo_save_button`, asks before
  `restore(batch_id)`, reloads the restored file and clears the button;
  `spectral_repair/ui/setup_tab.py` holds the button. `TestUndoSave` in
  `spectral_repair/tests/test_app.py` and `test_setup_tab.py` cover it.
- **Tag Editor's load walk shares the Processing tab's stop flag.**
  `TagEditorProcessor.clear_stop()` resets the shared flag, `_scan` checks
  `self._stop_requested or stop_requested()` and `scan_directory` clears it at
  entry; the app clears both flags on start and sets both on Stop, and
  `_prepare_run` enables the stop button. Tests in
  `tag_editor/tests/test_processor.py::TestSharedStopSignal` and
  `tag_editor/tests/test_app.py::TestStopButtons`.
- **The Spectral Viewer's control panel is wide enough for its range captions.**
  `PANEL_WIDTH` in `spectral_viewer/ui/controls.py` is 360 px so the `10 to 140`
  and `256 to 16384` rows request less than the panel width at 1200 x 800;
  `spectral_viewer/tests/test_app.py::TestPanelFit` checks both rows.
- **The CD Ripper drive status label is its own wrapped row.**
  `DriveConfigPanel` packs `_status_lbl` under the drive button row with
  `anchor="w"` and `wraplength=760` instead of beside the buttons;
  `cd_ripper/tests/test_drive_config_panel.py::TestStatusLayout` checks the row
  fits 840 px and the status wraps.
- **The affected guide figures and documents are rebuilt.**
  `utilities/capture_guide_shots.py --force-dpi` recaptured the Spectral Viewer
  window (1200 x 800) and CD Ripper Setup & Lookup (900 x 950) figures on this
  120 dpi host, and `utilities/build_user_guides.py` rebuilt the `.docx` files
  for the Audio Refinery, CD Ripper, Mood Analyzer, Music Format Converter,
  Pitch / Time, Restoration, Spectral Repair, Spectral Viewer and CLI reference;
  the full `--check` reports all 35 artefacts current.
- **The undo display map and Album Art Normalizer stub cover the new hooks.**
  `audio_suite_shared/undo_gui.py` adds `pitch_time` to `_TOOL_DISPLAY_NAMES`
  so the new Pitch / Time batch rows show "Pitch / Time", and
  `album_art_normalizer/tests/test_cli.py` answers `_live_write_confirmed` in
  its run-mode stub; both failures from the first full-suite run are gone.
- **Changed-in baseline re-recorded after the 3.4.0 notes.**
  `utilities/changed_in_budget.py --record` wrote 3661 note lines across 38
  versions for the files touched by these fixes.
- **The 3.5.0 installer is built from the release-cut tree.** No source line
  changed for the build: `pyproject.toml` already carried `version = "3.5.0"`
  from `da4856b` (`release: cut 3.5.0`), and it stays the single source.
  `pwsh -File packaging/build_installer.ps1`, run from the repository root
  with its defaults, read that value, staged 38 packages and 34 user guides
  from the requirement allowlist, copied the uv-managed
  python-build-standalone runtime, installed the 20 runtime dependencies into
  it, and compiled `packaging/dist/AudioSuite-Pro-Setup-3.5.0.exe` with Inno
  Setup 6. The staged copy reports its own version -
  `runtime/python.exe -m audio_suite_shared.cli_app --version` prints
  `audiosuite, version 3.5.0` - which is the line Help > About shows, because
  both read `project_version.declared_version()`. Every lock that walks the
  repository already skips `packaging/build`, so `test_auto_end.py`,
  `test_filename_safety.py`, `test_guide_resolution.py`,
  `test_shared_code_reuse.py`, `test_tooling_targets.py` and
  `test_test_file_naming.py` pass with the staging tree present (56 passed).
  The staging tree is then removed, because it is gitignored build output.

### Fixed
- **The glossary count lock reads the newest count the changelog states.**
  The 3.5.0 cut promoted the count bullet into `[3.4.0]` and reopened
  `[Unreleased]` with the placeholder, so the lock's newest-release-only search
  failed on the release commit. `TestChangelogCount` now checks the first
  `holds <n> definitions` sentence in `[Unreleased]` or the released sections,
  which is the newest count a reader is told. The note budget is re-recorded at
  3663 lines across 39 versions.

## [3.4.0] - 2026-12-14

### Added
- **Every rendered guide closes with the words it prints.** `render_guide`
  appends `Words in this guide`: up to `MAX_GUIDE_WORDS` (12) glossary entries
  found in that guide's own Markdown, one bold term and its definition each,
  alphabetical by the glossary key. `EVERYDAY_WORDS` keeps out the words nearly
  every guide prints (`level`, `track`, `format`), and a word printed more often
  wins a place when the cap bites. A word must also be printed
  `MIN_GUIDE_WORD_PRINTS` (2) times: one mention is a passing example, and
  `_visible_text` blanks code spans (`$eq(a, b)`) and file names (`hum.wav`,
  `duplicate_cache.db`) before counting, so an identifier or a path cannot send
  a reader after a word the tool never uses. That guard is one pattern for a
  name with an extension, and its test fails when the guard is removed.
  `BORROWED_WORDS` leaves a feature another guide owns to that guide: the
  Master Driver page names the Refinery stages because REFINE embeds that
  window, ASX Playlist Extractor's `stem` is a file name's stem, Key Detector
  uses `gain` as a verb, and Undo Tag Edits prints `bpm` and `tempo` only
  inside the tool names. Four sources were
  reworded so their lists name what the reader meets: File Reorganizer gives
  `%genre%` and `%bpm%` their own bullets, Mood Analyzer says why it decodes at
  a sample rate of 22.05 kHz, Track Splitter says cassette transfer, and
  Spectral Viewer says frequency limit. `Glossary.md` gets no section, because
  `render_guide` adds one at render time. Thirteen tests in
  `utilities/tests/test_build_user_guides.py`.
- **Four locks now hold the glossary to the product and to the guides.**
  `UI_REFERENCES` pins eleven entries to the control text they name (`Pop & Click
  Remover`, `Hum Removal`, `Silence Trimmer`, `Surround downmix`, `Stream copy`),
  so a rename fails instead of leaving a wrong pointer. A coverage lock requires
  every entry to be printed by a guide and each of `frame`, `offset` and `preset`
  to be printed and left out with a reason. A changelog lock requires the
  `holds 87 definitions` sentence to equal the table length. All in
  `tests/test_glossary.py`.
- **The rendered glossary is grouped by letter.** `Glossary.md` now opens a `##`
  heading per letter that has an entry (A-H, K-P, R-T, W), so Word's navigation
  pane and a scroll both reach a word. Each letter carries its own table; the
  drift check still reports 35 artefacts current.
- **The glossary grew from eight seed terms to 87 entries.** Slice 2 added
  ten words, six later slices added ten each, a count of the guide prose
  added the sixteen words printed most often without an entry, and a final
  count added `release group` with `surround` and `Nyquist`. Every entry
  explains the sense the guides print, was read against those guides, and
  stays inside the two-sentence, 25-word rule. `MINIMUM_ENTRIES` rose from 8
  to 87, and `Glossary.docx` was re-rendered after each slice. Each slice
  keeps its own heading in `PLAN_2026-12-11_definitions.md`.
- **The glossary has a route in every window, and ships.**
  `platform_utils.GLOSSARY_GUIDE` names the one filename, and `open_help` gives
  it an explicit branch that resolves
  `documentation/user_guides/reference/Glossary.docx`; the file is deliberately
  not in `guide_to_program`, because that map names a folder per tool and would
  send the resolver to a folder with no copy. A reader reaches it from the
  Master Driver's Help menu (beside User Guide), a Glossary button in the shared
  shell's Help row, and a Glossary control beside Help in the CD Ripper, Spectral
  Repair, Spectral Viewer and Undo Tag Edits windows - all through the mixin's
  single `_open_glossary_standard`. Quick Help gained one line. The installer's
  `PayloadGuideGlob` became `PayloadGuideGlobs`, with the glossary named on its
  own line so the CLI reference still stays out, and
  `Assert-PayloadIsExactlyRequired` refuses a staging tree without it.
  `tests/test_glossary_route.py` covers the opener, the missing-file warning,
  the unknown-name warning and the six-window wiring; `test_suite_app_contract`
  invokes the shell's button on every migrated tool, `master_driver`'s suite
  invokes the menu entry, and the CD Ripper and Spectral Viewer suites invoke
  their own buttons. Phase 4's wording check rewrote two of the eight seed
  entries: `gain` lost a second sentence that only restated the first (and the
  passive "a sound is made"), and `replay gain` lost a sentence carrying two
  ideas. British spelling, the single note at the top and `version: auto` are
  unchanged, and `Glossary.docx` was re-rendered.
- **The glossary passed its human review.** On 2026-12-11 Sandra, a reader with
  no audio experience, read the definitions; Terry read them too and signed the
  list off. Terry also checked the new Help > Glossary controls on screen, in the
  Master Driver and the tool windows, and reports that they work. The installer
  was then rebuilt and installed silently into a temp folder: the installed copy
  carries `documentation\user_guides\reference\Glossary.docx`, the CD Ripper's
  Glossary button and the Master Driver's Help > Glossary both open that
  installed file, and the payload assertion passed during the build.
- **Every guide carries the glossary pointer.** The sentence approved on
  2026-12-11 ("Some words in this guide may be new to you. The Glossary
  explains them. To open it, use Help > Glossary in the Master Driver.") is now
  the first body paragraph of all 33 per-tool guides and the CLI reference, as
  its own paragraph after the front matter, so Word renders it under the version
  line. The 34 artefacts were re-rendered and `--check` reports 35 current;
  only the glossary's own artefact stayed byte-identical. `tests/test_glossary.py`
  pins the sentence verbatim, requires exactly one occurrence per guide, requires
  the blank line after it, and freezes the guide set at 33 + 1, so a guide cannot
  lose the line and a new guide cannot ship without it. The route the sentence
  names - Help > Glossary - lands in Phase 3, so a build cut before that phase
  would print a menu item the Master Driver does not have yet.
- **One glossary of audio words, with the lock that keeps it plain.** New
  `documentation/user_guides/reference/Glossary.md` holds one A to Z list of the
  audio words the guides use, starting with the eight seed terms (BPM, clipping,
  gain, LUFS, normalisation, replay gain, spectral repair, stem); the shared
  renderer builds `Glossary.docx` beside it, so the Word copy is drift-checked
  like the CLI reference. `tests/test_glossary.py` refuses an out-of-order or
  duplicate entry, an entry longer than two sentences or with a sentence over
  25 words, a semicolon, a US spelling, a reference to a term with no entry, and
  a technical word with no entry of its own; its table is frozen at eight until
  the next slice raises the floor. Phase 1 of
  `PLAN_2026-12-11_definitions.md` only: the pointer in each guide and the app
  route are later phases, so nothing opens the page from a window yet.

### Fixed
- **A freed test window can no longer leave a timer that fires into a later
  test.** Tk's `destroy` does not cancel the `after` timers a window scheduled,
  and `tests/tk_cleanup.py` removes the Tcl command each timer names. The timer
  then named a freed command, and tkinter names those commands by Python object
  address, so a later window could register the same name and the old timer ran
  its callback. That is how a Library Statistics `messagebox.showinfo` opened
  inside the Lyrics Manager test that calls `update_idletasks` while building
  its window, and blocked the run until the 10-minute faulthandler timeout: the
  dialog was modal and nothing could answer it. `destroy_tk_tree` now cancels
  every pending timer whose script names a command of the tree it frees, and the
  lock `test_a_freed_window_leaves_no_pending_timer_armed` reads Tk's own
  `after info` before and after the destroy.
- **The root lock now fails the test that arms a timer its own window can no
  longer answer.** `_shared_root_keeps_nothing` reads Tk's own `after info` list
  before and after every display test. It cancels every timer the test left
  armed, so no callback can fire in a later test, and fails the test whose
  timer names a Tcl command that no longer exists - the shape that blocked the
  run for ten minutes, because tkinter names those commands by Python object
  address and a later window reused the name. Leftover widgets are freed with
  `destroy_tk_tree`, so the timers their own tree scheduled go with them, and
  `tests/test_conftest.py`'s `TestPendingAfterTimers` drives a child session
  both ways.
- **A bare pytest run no longer flashes the Tempo Analyzer Setup screen.**
  The suite-app refusal test and the orchestrator refused-step test launch the
  shipped `Tempo_Analyzer.pyw` in a subprocess to read the refusal status it
  exits with, so a real `tk.Tk()` window mapped on the developer's screen.
  `bootstrap_tool_app` now reads `AUDIOSUITE_HIDDEN_WINDOW` and withdraws the
  root before `setup_window` sets its geometry, and `tests/launcher_run.py`
  sets it for both children. The window still runs, refuses the held album and
  exits 75; only the mapping is skipped.
- **Help > Glossary says when Windows has no program for Word files.**
  `platform_utils.docx_handler_available()` reads `HKEY_CLASSES_ROOT\\.docx`
  and the ProgID's `shell\open\command`, answers `True` off Windows and on any
  registry error, and is asked before `os.startfile` runs for the glossary. On
  a computer with no handler the reader gets a `No Word Program` warning that
  names the path and opens the reference folder instead. Found on the dev host,
  where `assoc .docx` reports no association, so the glossary route had no
  program to rely on. Tests in `tests/test_glossary_route.py` cover the missing
  handler, the present one, and the four registry shapes.
- **An installed copy refuses a launcher started by another Python.**
  `venv_bootstrap.refuse_installed_launch` spots the installer's `runtime`
  folder and an interpreter outside it, shows the Start Menu notice through
  `launch_failure.show_error_dialog`, and exits 1 before the import that needs
  numpy. `ensure_venv_interpreter` calls it, so every launcher inherits the
  check without a launcher edit. Tests in
  `audio_suite_shared/tests/test_venv_bootstrap.py` cover the foreign
  interpreter, the bundled one, a source checkout, a dialog that cannot open
  and the exit itself.
- **The Auto End scan cannot be pointed at another folder.**
  `tests/test_auto_end.py` walked `Path(".")`, so a test that left the process
  in a temporary directory made it read that folder's fixtures; a full gate run
  then failed on a non-UTF-8 file that no shipped module contains. The walk now
  starts at the repository root and each file is read through its coding
  declaration (`tokenize.open`), so the lock always judges the shipped tree.
- **The installed CLI shim now sets `PYTHONPATH` to the install root.**
  `bin\audiosuite.cmd` ran `runtime\python.exe -m audio_suite_shared.cli_app`,
  and `-m` puts the *working directory* on `sys.path`, not the install folder,
  so the shim only imported the package when it was run from the install root
  and failed with `ModuleNotFoundError: No module named 'audio_suite_shared'`
  everywhere else. The shim now resolves the install root from its own path
  (`set "SUITE_ROOT=%~dp0.."`), prefixes it to any existing `PYTHONPATH`, and
  wraps the call in `setlocal` so a `cmd` session that runs the shim keeps its
  own environment. Present since `0349d06` (the first Route A installer, shipped
  in 2.1.5) and shipped in every release up to and including 3.3.1.
  `tests/test_packaging.py` pins the new shim lines in both the static contract
  and the dot-sourced PowerShell run, and `packaging/BUILD_INSTALLER.md`
  records the reason.
- **The uninstaller removes the PATH entry the install added.**
  `packaging/audiosuite.iss` writes `{app}\bin` into `HKCU\Environment\Path`
  under the `addtopath` task, and Inno never undoes that write by itself:
  `uninsdeletevalue` deletes the whole `Path` value, not the one entry. Every
  uninstall therefore left `…\AudioSuite-Pro\bin` behind, naming a folder that
  no longer existed, and each shell started afterwards inherited it - the dead
  entry found on this host on 2026-12-11. `CurUninstallStepChanged`
  (`usPostUninstall`) now removes exactly that token (case-insensitive, a
  trailing backslash ignored), returns the original string when it is not
  there, rewrites the value as `expandsz`, and broadcasts
  `WM_SETTINGCHANGE` so Explorer's copy of the environment is refreshed. The
  broadcast is best effort and can never fail an uninstall.
  `tests/test_packaging.py` pins the handler and the absence of
  `uninsdeletevalue`, and the built installer's silent install/uninstall
  round-trip leaves the user PATH byte for byte as it was.

## [3.3.1] - 2026-12-11

### Added
- **A lock now holds the teardown's detach, after the 3.3.0 tag.** 3.3.0's
  `destroy_tk_tree` cleared each freed widget's Tcl-command list, which is what
  ended the run that exited 1 while every test passed, but its detach looked
  the parent's `children` entry up by the widget's path - a key tkinter never
  uses - so it removed nothing. The helper's detach is now the one line
  `tkinter.BaseWidget.destroy` writes, `master.children.pop(widget._name,
  None)`, with behaviour otherwise unchanged. `tests/test_tk_cleanup.py` locks
  both halves: the freed window leaves the shared root's tree with its
  binding's Tcl command gone from the interpreter, and destroying its container
  never visits it, with the second test recording every
  `Misc.destroy` call so "not visited" is measured rather than inferred. Both
  tests fail on the helper `v3.3.0` shipped. The per-file note lock is
  re-baselined to `da9e2ae` with the `Changed in 3.3.1` marker, and the
  changed-in budget records the new notes.

### Changed
- **Three Utility cards carry the last controls their windows offered.**
  `tag_field_updater/utils/cli_args.py` reads repeated `--pattern` into
  `patterns: tuple[str, ...]` and `--action-group` into `action_group`; the
  window joins the patterns into its box and applies a named group without a
  modal warning and without forcing Dry Run, so a batch keeps its Mode. The
  card's box and its `AppState` variable stay equal in both directions on
  `<<Modified>>`, and a `<<ComboboxSelected>>` handler fills the box from
  `tag_field_updater.utils.config`. `library_stats/utils/cli_args.py` gains
  `--export-m3u`/`--export-html`, the Setup tab grows two rows, and
  `_write_exports` calls `export_m3u`/`export_html` with the report's scan path.
  `gpu_utils.DEVICE_CHOICES` and `gpu_utils.status_line` hold the device list
  and the caption sentence the window and the card both read;
  `stem_separator_card` adds a Re-check button, a status label bound to
  `stem_separator_device_status` and a write trace on the device variable.
  Three tests prove the values reach the run,
  `tests/test_tag_field_updater_patterns_parity.py`,
  `tests/test_library_stats_export_parity.py` and
  `tests/test_stem_separator_device_parity.py`, each building the card, the
  shipped argv builder and the tool's own parser, plus the window writer case
  in `library_stats/tests/test_app.py`.
- **Two argv builders stop emitting a setting the child ignores.**
  `_build_duplicate_finder_args` sends `--quarantine-dir` only when the
  disposition equals `duplicate_finder.core.disposition.DEFAULT_DISPOSITION`
  and the field holds a folder, which is the branch the window's
  `start_processing` takes; the disposition is also read once, so a blank value
  falls back to that constant for both the flag and the comparison. The File
  Reorganizer's `_build_file_reorganizer_args` returns an empty list for a blank
  field, which the launch gate reports as unconfigured, and its card marks the
  folder as required with the Stem Separator's `COLOR_ERROR` caption. Two cases
  in `master_driver/tests/test_runner.py`
  (`test_duplicate_finder_sends_the_quarantine_dir_only_for_quarantine`,
  `test_file_reorganizer_needs_an_output_dir`) drive `build_utility_args`, and
  `test_the_destination_is_marked_required` in
  `master_driver/tests/test_ui_cards.py` builds the card.
- **A filename-source step with a blank pattern returns an empty argv.**
  `_build_tag_field_updater_args` collects the box's non-blank lines first and
  returns `[]` when the mode is ticked and none remain, which
  `_build_utility_tool_args` passes through unchanged and
  `tool_launcher._unconfigured` reports. The card adds a `COLOR_ERROR` caption
  naming the requirement. Two locks:
  `test_tag_field_updater_needs_a_pattern_when_the_mode_is_ticked` in
  `master_driver/tests/test_runner.py` and
  `test_the_card_says_a_pattern_is_required` in
  `tests/test_tag_field_updater_patterns_parity.py`.
- **The Duplicate Finder card's quarantine row follows one write trace.**
  `duplicate_finder_card` keeps `_apply_disposition` as the single update
  function and calls it from a `trace_add("write")` on
  `state.duplicate_disposition` instead of the combobox's
  `<<ComboboxSelected>>`, so a pre-fill that writes the variable alone leaves
  the row right. The row takes `BG_READONLY` on the entry's fill and on the
  Browse button, and `FG_SUB` on the row's caption, because a disabled Tk entry
  keeps its white fill. `TestDuplicateFinderCard` asserts the colours and the
  trace by setting the variable with no event.
- **The one dialog can show a value it copies.**
  `audio_suite_shared.ui_dialogs.show_message` gained an optional
  `copy_text`: with it the action row carries a Copy button beside OK and a
  one-line confirmation, and the dialog sizes to its content instead of the
  fixed 400x240 so the value is not cut (it is measured at no more than
  640x480). Without `copy_text` every existing caller gets exactly the window
  it had. `master_driver.app._show_about` builds its version line from
  `audio_suite_shared.project_version.declared_version()`, the source
  `audiosuite --version` also reports, and `master_driver.app._version_line`
  reports `Version unknown` rather than raising when the manifest cannot be
  read. `TestAboutShowsTheVersion` (three cases, one a negative control on the
  version text) and `TestShowMessage::test_copy_text_is_copied_and_confirmed`
  lock the behaviour; the latter presses the real Copy button on a real
  dialog. The `Changed in 3.3.1` note budget is re-recorded.
- **The shared seams gained one process-wide stop flag, and nothing else.**
  `audio_suite_shared/run_stop.py` publishes `request_stop`, `stop_requested`
  and `clear_stop`; `BaseFileProcessor.process_batch`,
  `run_parallel_processing` and `run_cpu_bound_processing` consult it before
  they submit a file, so a stopped run finishes the file in flight and skips the
  rest. A flag per tool was rejected because a window runs one batch at a time
  (the folder claim enforces it) and twenty-seven tools share those loops. A
  tool whose own loop never calls `process_batch` is not covered yet, which the
  plan's decision log records. `audio_suite_shared/tests/test_run_stop.py`
  locks the flag and the pool's refusal to submit after a stop, and
  `test_suite_app.py` carries the shell's five new classes.
- **Fourteen tools with their own loop now honour the stop signal.**
  `run_stop.stopped_note(remaining, unit)` is the one report line, and each
  uncovered loop checks `stop_requested()` as the first statement of its body:
  `album_art_normalizer`, `album_art_sync/core/pipeline.py`,
  `album_genre_tagger/core/consolidator.py`, `artwork_extractor/core/extract.py`,
  `asx_extractor` (the window and the command), `cd_ripper/core/ripper.py`,
  `duplicate_finder/core/file_processor.py`, `file_reorganizer/core/engine.py`,
  `library_stats/core/artwork_gaps.py`, `pitch_time/core/engine.py`,
  `spectral_repair/core/file_processor.py`, `tag_editor/core/processor.py`,
  `tag_field_updater/core/processor.py` and `track_splitter/core/splitter.py`.
  The album-level loops report `folder(s)` and the ripper `track(s)`. Duplicate
  Finder is the one tool whose stop changes what a later phase does: a scan that
  stopped skips the action phase and moves nothing, so a stop cannot act on a
  file whose duplicate was never examined. Seventeen tests lock the behaviour,
  each setting the flag mid-run and asserting the second item was never
  started. The `Changed in 3.3.1` note budget is re-recorded.
- **A window's geometry save no longer raises into Tk.** The `<Configure>`
  handler wrote the developer's real `audio_suite_config.json` from the
  Refinery's real-window test, and the suite's guard raises `AssertionError`
  inside the callback; the exception storm left a dialog on the shared root and
  failed the teardown. The handler now logs any other failure, an
  `AssertionError` still propagates so the guard keeps its teeth, and the test's
  `real_app` fixture stubs the writer.
- **Every shared module the work added is in the API reference.** The new
  module has an `automodule` entry in `documentation/docs/api.md`, which
  `tests/test_api_reference.py` requires of every module under
  `audio_suite_shared/`. The `Changed in 3.3.1` note budget in
  `tests/data/changed_in_baseline.json` is re-recorded for the Python files the
  two user-experience commits changed.

### Fixed
- **The installer payload is an allowlist, checked file by file.** The build
  staged the working tree with an exclusion list, which cannot answer "only
  the required files": robocopy never reads `.gitignore`, so `sale/` - the
  diligence pack holding the buyer deck, valuation report, term sheet and
  mutual NDA - plus `.freebuff/`, `utilities/`, `typing_consumer/`,
  `documentation/docs/` and the guide screenshots reached the payload of
  every build. `Copy-SuiteTree` now copies only `PayloadFiles` (the
  launchers, `pyproject.toml`, `CHANGELOG.md`, `LICENSE`,
  `THIRD_PARTY_NOTICES.md`, `fpcalc.exe`, `discid.dll`), the packages it
  enumerates by `__init__.py`, `plugins`, and the per-tool guide `.docx`.
  `Assert-PayloadIsExactlyRequired` fails the build when a required entry is
  missing or the staged tree holds a top-level name the list does not have,
  and `Test-PayloadFileAllowed` checks every staged path against its folder's
  rule - Python modules and the declared data files in a package or `plugins`,
  the shim (and any bundled ffmpeg) in `bin`, the three LGPL texts in their
  own folder, the guide pattern in `documentation` - so a stray `notes.txt`, a
  live
  `album_art_config.json.tmp` or a leaked `.key` inside a package fails too.
  `Assert-BundledBinaries`, the three per-pattern throws in the copy step and
  the old rescan of the prune list are gone: one check decides, in both
  directions. First real build: 590 MB staged and a 133.8 MB setup program,
  silent install with no change to `PATH`, `Key_Detector.pyw` opened its
  window and wrote `logs/key_detector.log`, and no developer, private or
  runtime-state file was present before that first launch.
- **A Microsoft Store alias folder is no longer taken for a Python
  runtime.** `uv python find` returned the project's `.venv`, so the fallback
  took the first entry `uv python list` offered that was not a virtualenv -
  `%LOCALAPPDATA%\Microsoft\WindowsApps`, which holds the Store's
  `python.exe` and `pythonw.exe` *links* and no interpreter - and bundled
  that folder as `runtime\`. `_Is-FullRuntime` now requires `Lib\os.py` as
  well as both executables, `_Find-StandaloneRuntime` skips a folder that
  fails it and prefers a uv-managed build, and `Resolve-RuntimeSource` throws
  with the reason. `test_resolve_runtime_source_rejects_a_store_alias_folder`
  locks the rejection.
- **The bundled runtime takes its dependencies again.** A uv-managed
  python-build-standalone ships the PEP 668 `EXTERNALLY-MANAGED` marker, so
  `pip install` refused with "This environment is externally managed" and the
  first real build stopped there. `Install-RuntimeDependencies` passes
  `--break-system-packages`: the target is the installer's own copy of the
  interpreter, not the machine's Python.
- **The three console-window tests no longer depend on the shell that starts
  pytest.** `test_a_launchs_own_console_is_hidden`,
  `TestTheFolderGuardAndTheWindow::test_the_run_that_takes_the_folder_shows_its_window`
  and `test_a_refused_run_stays_hidden_while_it_reports` replaced
  `_attached_process_ids` but still read the real parent image, so a run
  started from a shell (Git Bash starts pytest from `bash.exe`) made
  `hide_launcher_console` refuse to hide the user's terminal - the rule's own
  verdict - and the three tests failed while the module was right. Each now
  states the parent as `audiosuite.exe`, the way
  `test_a_launcher_that_started_this_run_is_hidden` already did, so the verdict
  follows the rule and not the shell. All 17 tests in the module pass with the
  parent `bash.exe`, `cmd.exe` and `powershell.exe`, and the module is
  unchanged. The `Changed in 3.3.1` note budget is re-recorded at 3319 lines.
- **The strict type check reads three spectral arrays as float64.** numpy's
  stubs annotate `np.fft.rfftfreq`, `np.convolve` and `np.hanning` as
  returning `dtype[floating[Any]]`, so the declared and returned `float64`
  values were refused: `Spectrogram.frequencies` in
  `spectral_repair/core/stft.py`, the smoothed speed ratio in
  `restoration/core/wow_flutter.py` and the analysis window in
  `restoration/core/dereverb.py` left bare `mypy .` reporting three errors.
  Each value now states the dtype it already has - `.astype(np.float64,
  copy=False)`, which returns the same array - so nothing about the check was
  relaxed and no number moved; `python -m mypy .` is clean on 633 source
  files, and the changed-in budget records the new notes (3322 lines).
- **A collection view can no longer hold the suite for twelve minutes.**
  Two of three full gates stopped at `tests/test_pyproject_config.py` for about
  twelve minutes and then carried on, with the child idle and every bound in
  `tests/_collect_views.py` unexpired. The cause is the pipe, not the child:
  `subprocess.run(capture_output=True, timeout=…)` ends by reading the pipe to
  EOF, and EOF arrives only when the last process holding the write end exits,
  so a view child that left a process behind held the wait long past its bound
  - measured at 40.2 s for a 10 s bound - and the child's own faulthandler dump
  never got the chance to fire. Each view child now writes to a temporary file
  with no pipe of its own (`_run_view_child`), and the parent bounds the wait
  with `Popen.wait`, kills the child at `_CHILD_BOUND_SECONDS` (150 s, 30 s
  above the child's own deadline so its stack dump still arrives first), and
  reaps it within `_REAP_GRACE_SECONDS`; a child that will not be reaped is
  reported by name rather than waited for. `_timeout_payload` now takes the
  text the file held and the bound it overran, so the message names the real
  limit. `tests/test_pyproject_config.py` locks all of it: a wedged child is
  killed at its bound, a surviving grandchild cannot hold the bound (this one
  fails on the old shape, 1 failed after 34.89 s, and passes on the new, 1
  passed in 3.43 s), no call in the helper asks for a captured pipe, and the
  bounded runner waits on the process with the stack-dump margin intact. The
  `Changed in 3.3.1` note budget is re-recorded at 3324 lines.

## [3.3.0] - 2026-12-09

### Added
- **Album Art Sync's per-folder album grouping (Q-2's follow-up).**
  `resolve_and_apply` takes `recursive` (defaulting to
  `DEFAULT_RECURSIVE_SCAN`), scans through `discover_by_folder`, and reads each
  folder's identity, resolves and applies that folder's own album;
  `ArtSyncReport` gains `folders`, and `source` joins the distinct sources of a
  tree run. In a multi-folder run an unreadable identity or a failed
  lookup/apply is a `[SKIP FOLDER]` - files counted skipped, one error, the run
  continues - while a single-folder run keeps the whole-call failure contract
  its error tests pin. The window persists `album_art_sync_recursive`
  (Level B), snapshots `_run_recursive` before the worker, `utils/cli_args.py`
  parses the pair last-wins, the command takes `_opt_recursive`, the driver
  card appends the named pair, and `ALBUM_SCOPED_TOOLS` in
  `tests/test_recursive_scan_default.py` drops the tool. Tests:
  `TestPerFolderGrouping` in `test_pipeline.py` (per-folder resolve/apply, the
  flat root-only run, per-folder identity and lookup skips, joined sources),
  the args/CLI/Setup/window/card/argv-pair tests, and the lock's
  driver-variable and command entries.

### Changed
- **Test windows are torn down in one Tcl call, so the suite fits its CI
  deadline.** `tkinter.Misc.destroy` walks a window's children in Python and
  pays a Tcl round trip per widget, so the 2,450-widget Master Driver window
  cost ~2.7 s of teardown per test; the GUI-heavy band of the suite spent more
  time tearing windows down than running its tests. `tests/tk_cleanup.py`
  (`destroy_tk_tree`) empties the Python bookkeeping, frees the whole tree with
  Tk's own `destroy`, removes every Tcl callback command the old tree
  registered in one `eval`, and empties each freed widget's Tcl-command list so
  a later `destroy()` of the shared root cannot ask Tk to delete a command the
  helper has already removed. The window fixtures in 18 test modules use it,
  and the measured pair
  `test_app.py` + `test_utilities_window.py` fell from 102 s to 63 s (teardown
  67.6 s to 23.3 s) with every assertion unchanged. The root conftest's Tk
  garbage seam also collects the young generations after each display test and
  the whole heap once per module that built Tk objects, which keeps the
  main-thread finalizer guarantee at one full scan per module instead of one
  per test.
- **The last numeric drop-downs are choice sliders, and export fields browse.**
  `constants.py` owns `ART_EMBED_SIZE_CHOICES`, `ART_EMBED_SIZE_TEXT`,
  `ART_RESOLUTION_LABELS`, `ART_MIN_DIMENSION_CHOICES` and
  `ART_MATCH_THRESHOLD_CHOICES`; Album Art Sync's `VALID_EMBED_SIZES` derives
  from them, its tab gains `min_dim_var` / `threshold_var` sliders snapshotted
  in `start_thread`, and `_run_logic` reads the snapshot instead of the parsed
  argv. `_card_base` gains `add_choice_slider_row`,
  `add_discrete_slider_row`, `add_file_row` and the declarative
  `CardChoiceSliderRow`; `discrete_slider_row` takes `length`, and
  `add_folder_row` / `add_file_row` now build one `_add_browse_row` that takes
  the dialog as a callback. The cards for Album Art Normalizer and Album Art
  Sync use the sliders; the Library Stats card and its Setup tab use
  `add_file_row`'s Browse (`export_csv_var` / `export_json_var`, prefilled from
  argv), and `_write_exports` writes a relative name beside the scanned folder
  with the missing extension added. Locks: `_SLIDER_CARDS` and `_EXPORT_CARDS`
  in `test_ui_cards.py`, the Album Art Sync tab's three sliders and argv
  prefill, and library_stats' `TestSetupExportOptions`.
- **One slider layout, and no typed number left where a slider fits.**
  `ui_rows.slider_block` renders the value label above the track and the range
  caption beside it; `slider_row` and `discrete_slider_row` build on it, and
  `slider_row` now returns its `tk.Scale` so a caller can disable it.
  `_card_base.add_slider_row` uses the block, `add_slider_pair` prints both
  values above their tracks with one span at the row's right, and the new
  `add_check_slider_row` carries the switch-plus-slider row the BPM, Lyrics
  Manager and every `CardCheckSliderRow` card now share. ReplayGain's
  hand-rolled preset slider moves onto `discrete_slider_row`. The Refinery's
  Dynamics panel swaps its eight `tk.Entry` rows for sliders over parallel
  `DoubleVar`s kept in step with the `StringVar`s the panel still validates
  and the app re-syncs, and the normalise peak target and EQ band Hz/dB/Q
  become sliders, the frequency log-mapped through a guarded pair of traces;
  shelf and pass bands disable the gain and Q sliders where they used to
  disable entries. Tests: the shared layout in `test_ui_common.py`, the eight
  Dynamics and three EQ bindings with no typed field in `test_setup_tab.py`,
  and the card layout contract's value/range check. Every card slider reads the
  one `_SLIDER_LENGTH` (150 px) - `_SHORT_SLIDER_LENGTH` is gone - so the
  ReplayGain card's LUFS row no longer takes the shared row's 220 px default,
  and the contract's width check fails on any card slider using another width.
- **The standalone programs' numeric fields use the shared sliders.**
  `ui_rows.choice_slider_row` snaps a Scale over the indices of a fixed label
  list and writes the chosen string back to the same `StringVar`, dropping
  its write trace when the widget is rebuilt (the CD Ripper's per-format
  quality row rebuilds on every format change); `slider_pair_row` gains
  optional `low_to`/`high_from` so each end can carry its own validator bound.
  BPM Analyzer, Audio Fingerprinter, Album Genre Tagger, Lyrics Manager,
  Audio Joiner, Channel Tools, Pitch / Time, Track Splitter, Spectral Repair,
  Spectral Viewer, Music Format Converter, Silence Trimmer,
  Album Art Normalizer, Album Art Sync and CD Ripper swap their numeric
  entries and numeric drop-downs. Spectral repair's band pair and absolute
  time window, and the viewer's file-dependent window edges and max frequency,
  and the viewer's file-dependent window edges and max frequency, stay typed
  because no fixed span describes them. Tests cover each binding; the shared
  helpers are covered in `test_ui_common.py`. `choice_slider_row` now builds
  its block through `slider_block`, and `discrete_slider_row` is a thin
  formatter in front of it, so the suite has one index-slider implementation.
- **BPM bounds live in one place, and the card reads them.**
  `audio_suite_shared.constants` gains the minimum/maximum/analysis-window
  bounds; the window's validation, its Setup sliders and the Master Driver
  card all read them, and `add_slider_pair` gains `low_to`/`high_from` for a
  pair whose ends have different limits. `test_ui_cards.py` locks the card's
  two thumb bounds and its duration ceiling to those constants.
- **Master Driver cards share one scope, slider and folder control.**
  `_card_base.py` gains `SCOPE_TEXT`, `add_scope_row`, `scale_kwargs`,
  `add_slider_row`, `add_slider_pair` and `add_folder_row`, plus
  `CardSliderRow`, `CardCheckSliderRow` and a `SimpleCardSpec.scope_attr`
  rendered before the description. Every card binds its scope switch first and
  each numeric setting to a `tk.Scale` on the state `StringVar` (Tk accepts
  that; the type stubs do not, so `scale_kwargs` returns `dict[str, Any]`).
  The BPM range pair keeps its thumbs ordered through a re-entrancy guard.
  Stem Separator's hand-rolled dialog moves onto `add_folder_row`, so the five
  new Browse rows and its own are one implementation. The converter's
  dialogs stay host-owned. Tests:
  `test_ui_cards.py::TestCardLayoutContract` freezes 17 scope positions, 24
  slider bindings and six browsable folders, and `test_enrich_tab.py` reads
  all three ways a card can declare a scope.
- **Setup tabs render their shared options through one stage.**
  `BaseSetupFrame` gains `recursive_var` / `recursive_caption` and
  `_add_global_options()`, which packs the scope row and the preset row between
  the run controls and `_build_options()`. The eleven `_SetupFrame`s that
  rendered the switch themselves (Album Art Normalizer, Album Genre Tagger,
  Audio Fingerprinter, BPM Analyzer, Genre Sync, Lyrics Manager, Restoration,
  ReplayGain Analyzer, Stem Separator, Tempo Analyzer, and
  `AnalysisSetupFrame`) hand
  it to the skeleton instead; the Music Format Converter, Pop & Click Remover
  and Silence Trimmer `_layout` overrides - each only lifting the presets above
  the controls - are gone. The hand-built tabs follow the same order: Channel
  Tools, Metadata Scrubber, Audio Refinery and Album Art Sync pack the scope row
  under the control strip, and the ASX Playlist Extractor renders it through
  the shared row with its .asx caption. Locked by
  `tests/test_setup_tab_order.py`: the skeleton's pack order, plus a sweep that
  rejects an `add_recursive_row` call outside `ui_common.py` and a `_layout`
  that packs presets or globals before the run controls.
- **Music Format Converter packs its start button to the bottom edge.** The
  tab's `_layout` override reserved the start strip before the expanding
  `ScrolledBody`, but the tab also passed `start_side=None`, so the strip
  packed at the top of the cavity and the button rendered above the settings.
  Dropping the override restores the base default (`side="bottom"`): pack
  reserves the strip from the bottom edge, the column expands above it, and
  the button is the last thing read. `_build_options` also loses its info
  frame (supported formats, recursive subfolders, mixed inputs, output
  exclusions, lossy-to-lossless), whose content
  `documentation/user_guides/individual_programs/music_format_converter/`
  already carries. Tests: `TestSetupScrolls` in
  `music_format_converter/tests/test_setup_tab.py` asserts the button's pack
  side, that the column is top-packed and expanding, and that no info-box
  text is rendered.
- **Audio Fingerprinter packs its start button to the bottom edge.** Same
  override, same cause: the tab passed `start_side=None`, so the start strip
  reserved before the expanding `ScrolledBody` took a top parcel and the
  button rendered above the settings. Dropping the override restores the base
  default (`side="bottom"`); the *Include subfolders* row, packed on the tab
  after the column by `add_recursive_row`, is the last slave and sits
  directly above the button. Tests: `TestSetupScrolls` in
  `audio_fingerprinter/tests/test_setup_tab.py` asserts the button's pack
  side, the column's top-packed expanding parcel, and that the scope switch
  stays outside the column and last in pack order.
- **Every shipped Setup tab packs its launch button to the bottom.** Three
  shapes are covered. `BaseSetupFrame` adopters inherit
  `_add_start_button`'s `side="bottom"`, so the ASX Playlist Extractor's
  `start_side=None` was removed - it reserved a top parcel and rendered
  START EXTRACTION above the options. The six single-tab windows that build
  their own button (`artwork_extractor`, `audio_joiner`, `channel_tools`,
  `cue_sheet`, `pitch_time`, `track_splitter`) now pass
  `side=tk.BOTTOM`; the explanation label packed after the button call then
  renders above it rather than below, and the button pins to the tab's bottom
  edge. Channel Tools' *Include subfolders* switch was packed on the tab after
  the options frame, so it took the parcel below the button and the button
  still had a widget underneath it; the switch moves into the frame above the
  explanation, leaving the button the last thing on the tab. Its bottom strip
  is reserved before the options pack, so a short window clips an option
  rather than the button. Button rows were checked the same way:
  `cd_ripper/ui/rip_tab.py`'s
  row becomes bottom-packed (START RIPPING above the track grid before), while
  the Audio Refinery's launch row, the Metadata Scrubber's and the Album Art
  Sync's buttons were already bottom-packed and are unchanged; two more rows
  grouped launch buttons without naming one `*start_btn` and were top-packed
  until now - `file_reorganizer`'s Preview / Execute / Stop row and
  `library_stats`' Scan Library / Refresh / Export row - and both become
  bottom-packed too, so the frozen `EXPECTED_LAUNCH_ROWS` table covers four
  rows (Refinery, CD Ripper, Reorganizer, Library Statistics). Tests: new
  `tests/test_start_button_placement.py` parses (never imports) every shipped
  module, maps each `*start_btn` assignment to its parent, resolves the pack
  side of the button or of its bottom-packed parent row, refuses any
  `start_side` other than `"bottom"`, and asserts it saw all ten hand-built
  tabs, four launch rows and 20+ adopters so a renamed variable fails instead
  of passing over nothing. Break-tested: restoring the ASX override and the
  Track Splitter's unpinned pack fails both rules (exit 1), both files
  restored byte-identically (sha256 checked), and the launch-row rule failed
  on the Reorganizer's and Library Statistics' rows before they were fixed.
  Measured on the Artwork Extractor at its 850x950 shipped size: button side
  `bottom`, bottom edge at 914 of 950, no sibling below it.
- **Pop & Click Remover and Silence Trimmer end their layout overrides in the
  shared stage.** Both `_layout` overrides repeated the base tail, calling
  `_build_options()` and then `_add_start_button()` themselves; each now ends
  with `_add_options_and_start()`, the stage that owns that pair - and, once a
  tab sets `scrollable_options`, the start strip's before-the-column pack
  order. Nothing moves on screen: title, presets, run controls, then the
  configuration group and the button at the bottom edge.

### Fixed
- **`BaseSetupFrame` can scroll its options (`scrollable_options`).** A tab
  taller than the window sets the new keyword and the skeleton packs a
  `ScrolledBody` (canvas, auto-hiding vertical scrollbar, width-matched inner
  frame) between the preset row and the start button; `add_config_group` and
  `add_parallel_row` pack into its inner frame through `options_target`, while
  `add_recursive_row` and the start button stay on the tab itself so the scan
  scope and the run button cannot scroll away. `_layout` packs the start button
  before the expanding column because pack allocates in order, otherwise the
  column claims the space and pushes the button off the tab. One wheel binding
  sits on the window and scrolls only while the pointer is inside the column,
  so no other tab's wheel behaviour changes. Restoration opts in
  (`restoration/ui/setup_tab.py`): its tab's requested height falls from 1331
  to 668 pixels at this display's 1.33 scale, with 928 pixels of settings
  scrolling in a 547-pixel canvas at 850x950. Tests: `TestScrollableOptions` in
  `audio_suite_shared/tests/test_ui_common.py` and the new
  `restoration/tests/test_setup_tab.py`, whose height lock fails 4/4 on the
  flat tab and passes after the change (break-tested, file restored
  byte-identically).
- **The same scrolling fix reaches the five tabs that were at or over the
  window.** A probe of all 28 `SuiteApp` windows, each built for real and
  mapped transparently at its shipped size, measured every Setup tab's
  requested height against the 857 px the notebook gives a tab at 850x950:
  Music Format Converter 1013, Audio Refinery 950 and Audio Fingerprinter 949
  were over (the last two by a single pixel at the bottom edge, which is why
  the Refinery's BEGIN REFINERY button was packed but never mapped), and Stem
  Separator 822 and Duplicate Finder 797 were close enough that a shorter
  saved window clipped theirs. `_ScrolledBody` becomes the public
  `ScrolledBody` so the Refinery, whose tab is not built on the skeleton, can
  scroll its eight stage cards in the same column; `BaseSetupFrame` gains the
  `options_target` frame for a tool that parents a widget directly rather than
  through `add_config_group` - the Fingerprinter and Music Format Converter
  pack every option that way, so their `_build_options` now aims at it. The
  base `_layout` and the Music Format Converter's override both finish through
  one `_add_options_and_start`, which reserves the start strip before the
  column. The Refinery packs its Reset Progress / BEGIN REFINERY frame before
  the expanding column for the same reason, so its launch row keeps its 50 px
  at 800 px of window height. Measured after the
  change: 557, 563, 597, 603 and 774 px, all inside 857. Tests: a
  `TestSetupScrolls` class in each tool's Setup suite plus a new
  `duplicate_finder/tests/test_setup_tab.py`, and `TestStageScrolling` in
  `audio_refinery/tests/test_setup_tab.py`; breaking all five back fails 11 of
  them, and the five source files were restored byte-identically (sha256
  checked).

## [3.2.0] - 2026-12-06

### Added
- **One master scope switch on the ENRICH tab.** `AppState.enrich_recursive`
  (the shared default, never persisted) writes
  `enrich_tab.RECURSIVE_CARD_VARS` through one command, so the tab's ten card
  switches follow the same write-the-card-variable pattern as SELECT ALL. A
  source scan in `test_enrich_tab.py` derives the card-to-variable map from the
  card modules, so a new ENRICH card with a scope row cannot be omitted
  silently.
- **One folder-grouped scan for the album-level tools.**
  `file_discovery.discover_by_folder` returns `(folder, names)` pairs for the
  scope it is given, so Audio Fingerprinter's album cluster and ReplayGain's
  album gain no longer carry private `os.walk` loops that could disagree about
  recursion; both now take the shared `recursive` parameter, CLI pair and
  window switch. The two Master Driver sweep tests from `d1aa845` were
  strengthened in review: a stray *frame* beside a card is now reported too (it
  used to pass as "not a control"), and both scans plant a real second child in
  a built cell/stack rather than in a scratch frame, so the assertion they
  exercise is the one that runs.
- **A local lock for the floor leg's numpy stubs.** `tests/test_numpy_annotations.py`
  fails a bare `np.ndarray`/`np.floating` in an annotation, and a bare generic in
  a `cast()` target or a string forward reference - the forms the 3.11 leg's
  numpy 1.26.4 stubs reject and a development host's 2.5.4 stubs accept, which
  turned four consecutive pushes red before `4462eaa`. The scan reads the files
  `[tool.mypy]` checks and asserts it saw the tree, so it cannot pass over
  nothing; it caught 15 of the 22 locations on the pre-fix sources, and its
  docstring names the seven it cannot: two `astype` returns whose receiver is
  `Any` from an untyped `np.clip` chain, four `Any` values arriving from a numpy
  callable that 1.26 leaves untyped (`np.mean`, `np.clip`, an `astype`
  mid-chain) and one `.shape` whose `tuple[int, ...]` disagrees with a
  `tuple[int, int]` parameter. Two rules on `astype` were measured and refused:
  a bare `return x.astype(...)` was removed because 1.26 types `astype`, so it
  refused correct code, and a receiver-shaped rule refused three correct
  `stft.py` returns that the floor accepts.
- **What the annotation lock cannot decide is reproducible locally on demand.**
  A 3.11 environment synced from the committed lock (numpy 1.26.4) reports all
  22 of `c11a29d`'s Type Check errors - and none at `HEAD` - in 22 s cold, so
  the classes no AST rule can decide (a value that is `Any` because of an
  untyped `np.mean` argument, an `astype` buried mid-expression, and `.shape`'s
  `tuple[int, ...]` against a `tuple[int, int]`) no longer need a CI run to be
  seen. A 3.11 environment holding only numpy and mypy is not a substitute:
  without click, pytest and scipy it reported 420 errors, which buries the 22.
  The recipe is recorded in `tests/test_numpy_annotations.py`.
- **An opt-in pre-push hook for the numpy annotation lock.**
  `utilities/install_git_hooks.py` writes a `pre-push` hook that runs
  `tests/test_numpy_annotations.py` before the push leaves the machine, so the
  floor-stub mismatch that turned four pushes red is answered in about ten
  seconds instead of a CI run. The hook body is the installer's template and
  not a second tracked script: a suffix-less shell file would have to be
  declared an exception to the per-file change-note lock, while a `.py`
  template is gated by ruff, mypy and the suite like every other script here.
  The hook skips a push that carries no commit, refuses a repository with no
  `.venv` instead of reporting a check it never ran, and never replaces or
  removes a hook it did not generate without `--force`;
  `tests/test_git_hooks.py` drives all four behaviours, the real lock included.

### Changed
- **The Refinery keeps each discovered name beside its path and plans each
  folder as its own album (REC-3).** `run_pipeline(recursive=)` forwards the
  scope to `discover_audio_files`; `_relative_name(path, source_dir)` derives
  the scan name from the path a worker already holds, so `process_batch` still
  hands each worker one `Path`, the out-of-place join is
  `output_dir / relative_name`, and the parent is created before
  `pipeline.process_file` stages its temp file beside it. Progress, log,
  decision and best-audio rows read the same helper, so a flat run's lines are
  unchanged. `_album_folder` groups the discovered files by parent beneath the
  root (`"."` for loose files), `build_album_plan` runs once per group, and
  `_worker_process` takes the `album_plans` map and selects only its folder's
  plan; `album_csv_rows`/`write_album_csv` accept the labelled plans and add
  `folder` first only when more than one was planned, and the Results tab
  reconfigures its tree from `album_columns`. `refine` takes `_opt_recursive`,
  `RefineryArgs.recursive` defaults to `DEFAULT_RECURSIVE_SCAN`, and the window
  applies a parsed value only to a Driver launch, because an argparse default
  would otherwise overwrite the saved choice; `refinery_recursive` is the saved
  key, `_run_recursive` is the snapshot, and the driver's pair sits after
  `--source`.

- **Album Genre Tagger's scope is per-folder album grouping.**
  `consolidator.run_analysis` scans through `discover_by_folder`, so a
  recursive run reads, gates and writes each folder separately while flat mode
  still returns the root's names in its own listing order. The window
  loads/saves `album_genre_recursive`, snapshots it before the worker, the
  command takes `_opt_recursive`, the argv dataclass reads the pair through
  `consume_handshake_token`, and the driver card emits the named pair. The
  report adds `Sub-folders:` and one `folder: genres` line per album, and
  REC-6's album-scoped set drops the tool.

- **`filelock` moves to 4.3.0 past a 30-advisory batch.** The locked `4.2.4`
  carried 30 advisories published on 2026-12-06; `4.2.12` - the first version
  the audit names as a fix - still trips 29 of them, and `4.3.0` is the first
  release the exported-lock audit reports clean. The package arrives through
  the `ml` extra's torch chain, so the default install's graph does not move.

### Removed
- **Mood Analysis Batch Tagger retires after its parity proof (REC-5).** Its
  engine imports `mood_analyzer.core.file_processor._analyse_file` and writes the
  same three tags, so `tests/test_mood_recursion_parity.py` ran both shipped
  commands over one four-file tree and asserted identical tags per file before
  removal (D-28); it now locks the surviving analyser over the same tree. The
  manifest leaves `audio_suite_shared/tool_plugin.py`, the command leaves
  `cli_app`, `cli_schema` and its payload schema, the driver card and
  `arg_builder`'s builder go with the window's state variables, and the seven
  frozen counts drop by one — first-party manifests 33 → 32 (20 utilities), the
  tag-writing windows 14 → 13, the utility and standalone id sets, the CLI
  command set, the migrated shell table, the `*/main.pyw` stub census, the
  usage-error table and the exit-contract exemption all follow. The guide leaves
  the docs index (34 guides) and the configuration loses its window geometry and
  saved run choices.
- **One scope parameter reaches eleven tool surfaces (REC-2, REC-4, 3.2.0).**
  Each core
  forwards `recursive` into the shared seam it already used - `run_analysis`,
  `run_parallel_processing`, `run_inplace_dsp_batch`, or `discover_audio_files`
  directly for Genre Sync and Stem Separator - and never into a per-file
  worker's keyword arguments. Every command takes `_opt_recursive` or reads the
  two tokens through `consume_handshake_token`, and each hand-built parser's
  dataclass and accepted-token set gained the field. Each window keeps the
  choice under its own key (`bpm_recursive`, `key_recursive`, `tempo_recursive`,
  `mood_recursive`, `genre_sync_recursive`, `stem_recursive`,
  `art_normalizer_recursive`, `lyrics_recursive`, `restoration_recursive`,
  `channel_tools_recursive`, `metadata_scrubber_recursive`), snapshots it on
  the Tk thread where a worker reads no Tk variable, and writes `Sub-folders:`
  into the report it assembles. The Metadata Scrubber's core discovers through
  its own `MetadataScrubberProcessor.discover_audio_files` and its checklist
  samples the same scope through `find_audio_files`, so a recursive run offers
  the custom tags of the tree it will scrub. Every
  driver card reads `DEFAULT_RECURSIVE_SCAN`, is never persisted, and emits the
  named pair where its tool's parser expects it (after `--invert`, `--workers`,
  `--size`, `--dereverb-rt60`, or Genre Sync's display flags).
  `AnalysisSetupFrame` renders the switch only when a caller supplies one,
  `BaseSetupFrame` gained `add_recursive_row` for BPM, Key and Tempo, and
  `SimpleCardSpec` gained the plain `CardCheckRow` the cards use.
  `tests/test_recursive_scan_default.py` covers every command and driver
  variable.
- **One directory scan for the whole suite.** The new
  `audio_suite_shared.file_discovery.find_audio_files` is the single walker:
  flat mode is the same `os.scandir` of base names it has always been, and
  recursive mode returns paths **relative to the scanned root**, so no per-file
  worker or undo record changes. `FileDiscoveryMixin`, `_preflight_discover`
  and its four entry points take a keyword-only `recursive` that reaches
  discovery and never a worker's keyword arguments; `_opt_recursive` is the one
  `--recursive/--no-recursive` CLI option and its default is
  `DEFAULT_RECURSIVE_SCAN` (`False`). The converter's private
  `_discover_recursive` and the CUE generator's `os.walk` are gone, so there is
  one implementation instead of three; the pre-existing flat and recursive
  behaviour locks stay green, and the converter's `.alac` codec-name input is
  covered by a new test that the fold did not silently drop it.
- **One recursive default on every surface, with a test that keeps it that
  way.** `tests/test_recursive_scan_default.py` reads the shipped modules and
  refuses a literal: a `*recursive*` Tk variable built with `value=False`, a
  `--recursive` option with a literal default, a lone `--recursive` that cannot
  be turned off, and a flag-pair table whose third element is a bool. The two
  tools that already had a switch now read `DEFAULT_RECURSIVE_SCAN` in their
  window, argv dataclass, argparse table and click option - the `artwork`
  commands adopt the shared `_opt_recursive` pair, so they gain
  `--no-recursive` (named in `CLI_Commands_Reference.md`, which the reference
  hygiene lock requires) - and the Master Driver's `artwork_recursive` and
  `asx_recursive` cards do the same, which §4.2 of the plan requires because
  those variables are deliberately not persisted. At today's `False` all of it
  is behaviour-identical; flipping the constant is the one edit the lock exists
  to make safe. `cue_sheet`, `album_genre_tagger` and `album_art_sync` are
  frozen as album-scoped exceptions with the reason each stays flat, and the
  entry dies the day one of them grows a switch it never had.
- **The `ml` extra no longer resolves a yanked PyAV.** `uv.lock` moves the
  Python < 3.12 leg from `av` 18.1.0 to 18.1.1, whose deep copy of
  `AVChannelLayout` fixes the double free when decoding a custom-order channel
  layout (PyAV #2444); the 3.12+ leg stays on 19.0.2. No shipped module
  imports `av` - it arrives through `pyrnnoise` -> `audiolab` - so the suite's
  own decoding is untouched, and every pinned release in the extra was checked
  against PyPI's yank flags afterwards.

## [3.1.0] - 2026-12-03

### Added
- **`audio_suite_shared.channel_matrix`, the one documented surround fold
  (F-M3 phase 1).** `downmix_matrix` publishes the ITU-R BS.775 coefficients
  for the 5.0/5.1 family (centre and surrounds at 0.707, LFE excluded - no
  option keeps it), `describe` states the rows, the LFE policy and the headroom, and
  `apply_matrix` attenuates by the worst-case row sum so a source within full
  scale cannot clip. No upmix is offered. `channel_ops.downmix_bs775` delegates
  to it and is the only channel rule that accepts more than two channels.
- **`bs1770_weighting` publishes what a loudness figure was weighted by, and
  Library Statistics' QC report carries it per row (F-M3 phase 1).** The
  weights are FFmpeg's (D-15); what was missing was the sentence beside the
  number, so `audio_probe.bs1770_weighting(layout)` names the standard, the
  1.0/1.41/0 weights and the map, or says the container declares none.
  `QcMetrics` carries `channel_layout` and `loudness_weighting` into
  `--qc-csv` and `--qc-json`, and the pass prints the standard once. The
  caller-supplied `layout=` parameter - with its stream validation, the
  `LoudnessMetrics.channel_layout` field and the `weighting` property it
  filled - was removed: every figure the suite publishes comes from a file
  whose container declares its own map, so nothing read the declaration
  (plan D-19).
- **`StreamInfo.channel_layout` and per-channel RMS in `audio_probe` (F-S6).**
  `probe_stream` carries FFprobe's `channel_layout`, `None` when the container
  declares none; `measure_forensics` parses each `astats` block's RMS beside the
  peak and DC offset it already kept.
- **One channel-layout table and one target-capacity refusal in
  `audio_suite_shared.audio_formats`.** `CHANNEL_LAYOUTS` maps a layout name to
  FFmpeg's interleave order; `validate_channel_layout` refuses a name it does
  not know or a map whose length disagrees with the channel count;
  `ensure_target_channel_capacity` refuses a target whose
  `FormatCapability.max_channels` is below the source's, with `.mp3` and `.spx`
  declaring 2.

### Changed
- **The Refinery compares the written channel count with the source's before
  the export** (`_ensure_channel_count`), and Music Format Converter checks the
  target's declared channel capacity before starting FFmpeg
  (`_refuse_channel_loss`, which probes only for a target that declares a
  limit).

### Fixed
- **`numpy_to_segment` refused to reinterpret a mismatched channel count.** An
  array whose first dimension disagreed with `num_channels` was flattened into
  an `AudioSegment` of the declared width, re-pairing samples in silence; it now
  raises `AudioFormatError` naming both counts.
- **`QcMetrics` keeps the per-channel figures it measured.**
  `channel_peaks_dbfs` and `channel_rms_dbfs` were measured by the probe and
  dropped; they are now fields and appear in `as_dict()`.

## [3.0.0] - 2026-12-01

### Added
- **Restoration's de-reverb mode with rendered-audio decay, tilt and pre-echo
  metrics (F-M4 order #8).** New `restoration/core/dereverb.py`. The metric is
  the plan's own: attacks from a 2 ms envelope (fourfold rise over the prior
  40 ms, a fifth of the peak, 150 ms apart), then the late (150-400 ms) over
  early (0-80 ms) energy ratio around each, the octave-band tilt of the early
  windows as a least-squares slope in dB per octave, and the change in the
  50 ms of pre-onset energy. `dereverb_segment` subtracts a modelled tail in
  the STFT domain: an exponential energy smoother at the assumed RT60, shifted
  by a 50 ms protection delay and scaled by `alpha**delay_frames`, so the dry
  attack is never in the estimate and the tail is nearly all of it. The gain
  is `sqrt(clip(1 - tail/power, 0, 1))` floored at -20 dB, rebuilt by weighted
  overlap-add, so the sample count is unchanged and every channel is read
  through its own spectrum. Two guards keep the mode from inventing work: a
  file below -25 dB late/early is returned as the same object, and a file
  whose late window does not decay across its halves (a sustained pad) is
  skipped too. `DereverbMetrics` extends `RepairMetrics` with
  `ratio_reduction_db`, `tilt_change_db` and `meets_acceptance()` for the
  plan's (3 dB, 0.5 dB/oct, +3 dB) thresholds. Wiring: `run_dereverb`,
  `run_restoration(mode="dereverb")`, a `DereverbProcessor`, `--dereverb-rt60`
  on the command and its launcher parser, the window's fourth settings group,
  presets and the Master Driver card. The new locks include the gain-change
  negative control, the dry passthrough and the steady-pad skip.

- **Restoration's wow/flutter mode with rendered-audio pitch-drift metrics
  (F-M4 order #7).** New `restoration/core/wow_flutter.py`. `pitch_track` is an
  explicit estimator rather than a librosa call: a Hann-windowed STFT, the
  loudest in-band bin per frame, log-magnitude parabolic interpolation for the
  fractional offset (reads a 1 kHz tone 0.31 cents high), and a 40 dB voicing
  floor, so the metric runs without the analysis extra and measures the same
  thing the repair uses. `correct_wow` builds a per-frame speed curve from
  median/measured, smooths it over five frames, bounds it to +/-10 %, normalises
  it to a mean of 1 and integrates it, which keeps the sample count - and so the
  duration - exactly; every channel is read through the same curve, preserving
  stereo timing. `WowFlutterMetrics` extends the shared `RepairMetrics` with the
  mean pitch, both drift figures and both durations, and
  `meets_acceptance()` encodes the plan's (50 %, 1 cent, 1 ms) thresholds. A
  render whose drift did not fall is discarded. Wiring through
  `run_wow_correction`, `run_restoration(mode="wowflutter")`, a
  `WowFlutterProcessor`, `--wow-drift-cents` on the command, its launcher
  parser, the window's third settings group and the Master Driver card. The new
  locks include the gain-change negative control and the steady-tone passthrough.

- **Restoration's de-crackle mode with rendered-audio impulse metrics (F-M4
  order #6).** New `restoration/core/decrackle.py`: `find_impulses` detects a
  run against a 10 ms local median (ratio, default 4.0), a width limit (2 ms),
  a 99th-percentile context test (3x) and an edge test (8x) - the last two are
  what a drum fixture fails (0.8-1.2x context, 2-4x edge) while an injected
  click passes (4.6x, 24-30x). `_interpolate_run` rebuilds a click by cubic
  spline (narrow) or linear interpolation (wide), bounded to full scale;
  `decrackle_segment` discards a render whose impulse count did not fall.
  `metrics.py` holds the `RepairMetrics` base; `ImpulseMetrics` carries the
  counts, the peak residual in 1 ms windows and the control-region energy
  change, with `meets_acceptance()` encoding the plan's (90 %, 12 dB, 0.5 dB)
  thresholds. `core/file_processor.py` adds `run_decrackling`,
  `run_restoration(mode=...)`, a `DecrackleProcessor` and the metrics-quoting
  action line; `cli.py`, `utils/cli_args.py`, the window, its Setup tab and the
  Master Driver card carry `--mode`, `--crackle-ratio` and
  `--crackle-max-ms`. 43 new locks, including the negative control where a
  -6 dB gain change fails the acceptance and the drum fixture that must come
  back untouched.

- **The Spectral Repair editor, its byte-exact undo and the batch command (F-M2
  order #5).** `core/render.py` decimates a viewport to a canvas: each pixel
  column carries the peak and trough of the frames it covers, a row is a band
  of bins rather than an invented row, and a grid property that describes more
  bins than the data holds is clipped instead of raising. `core/undo.py` holds
  the bounded edit history and the file-level undo: a save snapshots the
  original bytes through `batch_undo`'s overwrite record, so one revert
  restores audio and tags exactly. `core/file_processor.py` owns the selection
  grammar (`parse_band`), the per-channel repair on one shared mask, the
  in-place save (`save_repair`, depth-pinned and tag-preserving) and the
  sequential folder batch on the shared in-place workflow; a file the
  selection cannot address is a skip, never an error. `app.py` and
  `ui/{canvas,setup_tab,results_tab}.py` are the window (drag selection, scroll
  zoom, before/after, undo/redo), `cli.py` registers `audiosuite spectral` and
  `Spectral_Repair.pyw` is the launcher. 100 new locks.

- **The spectral repair core: STFT, selection and repair operations (F-M2 order
  #4).** New `spectral_repair` package. `core/stft.py` is an explicit
  STFT/iSTFT: window, hop and centring are arguments, the grid travels with the
  result (`Spectrogram.times`/`.frequencies`), and synthesis is the weighted
  overlap-add form, which is exact for any window at any hop rather than only
  for one COLA pair. `core/selection.py` resolves a `TimeFreqSelection` in
  seconds and hertz against one grid and moves masks in bins and frames
  (`expand`, `contract`, `neighbours`, `cells`), with the array's own edge
  treated as an edge the selection cannot lose. `core/ops.py` holds
  `attenuate`, `heal` (`interpolate` across time, `spectral` across frequency)
  and `replace_from`, each returning a new spectrogram plus a `RepairReport`
  measured inside the selection and in the ring of cells beside it. The 46
  locks in `spectral_repair/tests/` include the plan's two acceptance
  measurements - click removal band-local in the rendered audio, and the
  negative control where a blind gain change moves the neighbouring band by
  the same amount - plus the hum case (each 50 Hz harmonic attenuated, a 1 kHz
  tone within 0.2 dB). `pyproject.toml` registers the suite and the package's
  coverage source. No user surface yet: the editor, undo and the batch command
  are order #5.

- **Audio Refinery's plugin stage, chain resolver, persistence and panel (F-M1
  order #3).** `audio_refinery/core/plugins.py` renders a chain through the
  plugin host's worker (`render_chain`, with the runner's `renderer=` test
  seam), keeps one thread-safe `PluginRunState` per batch so a failed plugin is
  bypassed for the remaining files, and resolves `--plugin` / `--plugin-state` /
  `--no-plugins` in one place (`chain_for_run`). `StageConfig.plugins` carries
  the chain and round-trips through `utils/settings.py` in
  `PluginChain.to_preset()`'s shape; an invalid stored chain is logged and
  dropped rather than making the settings unreadable. `ui/plugins_panel.py`
  builds the list, Safe mode, Scan and the generic parameter dialog; the Master
  Driver writes the chain as a preset and passes `--plugin-state` (or
  `--no-plugins` for an explicit empty chain) so overrides and saved state reach
  the child. `PluginStageFailure` is reported as its own sentence naming the
  plugin, and the run's album and plugin caveats are recorded together at the
  end so neither overwrites the other. 32 new locks in
  `audio_refinery/tests/test_plugins.py`; the note budget is re-recorded at
  2,672 lines across 33 versions (F-M1 D-13).

- **Every CLI command accepts `--end/--no-end` for its console window.** The
  option is injected by `_HoldAwareCommand`, the command class
  `_EchoHelpGroup.command_class` names, so all 32 first-party commands and
  every plugin entry command carry it without a decorator per command and no
  command signature changed (`expose_value=False`). The spelling is the one
  every tool's handshake already uses (`--start/--no-start`,
  `--end/--no-end`); `--noend` stays accepted through a separate hidden alias
  option, because a third spelling on the pair itself repeats `--end`, which
  Click reports as a duplicate-parameter warning. `spectrogram` takes
  `--no-end` alone because it already declares `--end` as a float. The hold runs in
  `GroupedHelpGroup.main`'s `finally`, so every exit status survives it and the
  folder lock is released first; it waits only when `sys.stdin` is a terminal
  and `console_window.window_is_hidden()` is false, so scripts and a burst's
  refused launches return at once, and its prompt goes to stderr so `--json`
  stdout stays one parseable document.
- **The plugin host discovers installed VST3 and Audio Unit bundles.**
  `audio_suite_shared.plugin_host` holds the scan, chain and state code the
  3.0.0 plugin subsystem is built on (F-M1 order-of-work #1). `scan` visits the
  standard Windows and macOS folders plus `AUDIOSUITE_AUDIO_PLUGIN_DIRS`,
  records a plugin's name, vendor, category, version and parameters through an
  injected loader, and caches the result in `audio_plugin_scan.json` keyed by
  folder, path, mtime and size. The default route reads the bundle's file name
  only, so discovery imports no plugin library and instantiates no third-party
  binary; `metadata_source` records which route each record took. A chain slot
  holds a versioned, base64 state blob, so a plugin update is reported at
  validation instead of being silently mis-loaded, and a missing plugin is
  named without its path. Rendering, worker isolation and the Refinery stage
  are later items.
- **The plugin host renders a chain in a worker process.** `plugin_host.render`
  applies the active slots in order and returns the caller's own array when
  every slot is bypassed; `plugin_host.worker` (run as
  `python -m audio_suite_shared.plugin_host.worker request.json`) renders one
  file through the chain and reports one JSON status line; `plugin_host.runner`
  runs one worker per file with a 120 s wall clock, so a plugin that refuses to
  load, hangs or dies costs one file rather than the batch. The worker writes a
  32-bit float WAV, which round-trips every sample, so bypass is proven
  bit-transparent through the process boundary and two workers write
  byte-identical output (F-M1 order-of-work #2). No real VST3/AU bundle may be
  shipped for tests, so determinism is locked with fake slot effects and
  bypassed chains; applying a saved state to a real bundle stays with #3.

### Changed
- **Spectral Repair joins the registry, the driver, the CLI and the guides.**
  A manifest in `tool_plugin.py` (repair block, alphabetical, so Stem Separator
  moves into the next ten), `master_driver/ui/cards/spectral_repair_card.py`,
  three `AppState` fields, an arg-builder entry, a dependency-graph leaf, the
  `spectral` command's `TOOL_IDS`/`EXTRA_TYPES` registration, its guide and CLI
  reference section, and the regenerated README/docs tool tables (33 rows).

- **Mood Analysis Batch Tagger's worker publishes on the shell's queue.** The
  window starts the run with `SuiteApp._start_worker` and renders its
  `folder`/`slot`/`progress`/`result`/`done` messages in `_dispatch_ui_message`,
  so `event_pump.pump_events` owns the drain and the window keeps no queue,
  100 ms poller or `_running` flag of its own. `run_batch` takes any queue with
  `put` (a new `MessageQueue` protocol), so the engine accepts the shell's
  `SimpleQueue` as it is. A run the engine's
  `handle_audio_errors(reraise=False)` boundary swallowed now queues an `error`
  message instead of leaving the window on "Processing..." with Start disabled,
  and `tests/test_tk_event_pump.py` no longer allowlists the window (D65).

- **Album Art Sync's worker no longer schedules on the Tk root.**
  `start_thread` starts the run with `SuiteApp._start_worker`, and the window's
  `_set_status`/`_set_progress`/`_set_stats`/`_show_result`/`_restore_controls`
  helpers and `_add_log` only put a message on the run's queue; the shell's
  poller renders it through the window's `_dispatch_ui_message`. The Auto End
  close rides that queue too, so `_maybe_auto_end` no longer calls `root.after`
  from the worker - the shell marks the report and schedules the destroy on the
  Tk thread. The blocking artwork picker cannot be a message the poller renders,
  so `PickerDialog.show_threadsafe` takes an optional `schedule` callable (the
  app passes its queue put) and sets its wait event in a `finally`, so a dialog
  that raises cannot strand the run's thread. Every widget in this window is
  written on the Tk thread only, as AGENTS.md's GUI Callback Contract requires
  (D63).

- **The ASCII output lock reads a module's own printer.** `emit` and
  `_append_log` are the names a tool gives the function that logs one session
  line, so a call to one is an output call - but only where the module defines
  it. `emit` is also the two-argument progress callback the Refinery and others
  receive, whose text is a Tk label; a name-only rule would have pulled its
  whole progress list (`Complete ✓`, `Applying DSP…`) into a console rule, so
  the local definition is the gate, the same distinction `_returns_text` draws
  for `outcome`. It found Album Art Normaliser's session log: three box-drawing
  rules, two `800×800` target sizes, the per-file arrow and three error crosses,
  in both the headless path and the window, which also writes those lines into
  `art_normalize_log.txt`. All are ASCII now.

- **The ASCII output lock reads the run report's own lines.** `report_line` -
  the field `AlbumResolution` carries the `[ALBUM]` summary in - joins
  `_DISPLAY_NAMES`, so the album-cluster formatter is followed like any display
  producer. A string appended (or inserted, or extended) into `log_entries` or
  `report_lines` is scanned too, because the run report is assembled there and
  never passes through `print` or a logger; the Fingerprinter's phase output is
  named `report_lines` for that reason (it was `lines`/`notes`). The rule reads
  those two containers by name and not the generic `lines`/`notes` locals
  around them - a Tk listbox fills one of those with bullets a console never
  renders, and reading it would classify GUI text as console output. Twelve em
  dashes fell out: three `[ALBUM]` lines, six `[ISRC]` lines and the Stem
  Separator's report header. All are `-` now.

- **The in-place tools' per-file line is inside the ASCII output lock.**
  `repaired_suffix` — the fragment a repair tool appends to its
  `[FIXED] file -> action` line — is scanned like `display`/`display_text`, so
  an adapter cannot put a character a cp1252 console cannot print into the line
  a user reads. The only non-ASCII repaired line in the tree was this suite's
  own fake adapter (`— Done`), which no shipped adapter built: Restoration
  writes `- Repaired` and the others append nothing. The fake is `- Done` now,
  and `test_the_repaired_line_is_printable_on_a_cp1252_console` pins the
  composed line the shared workflow emits.

- **The ASCII output lock reads the log line and the action fragment too.**
  `_DISPLAY_NAMES` now covers `log`/`log_line`/`log_text` — the three names a
  tool binds its run-report line to — and `action`, the verdict the display
  line and the log line both quote. That found eleven constants the
  display-only sweep could not see: the em dash in the error log line of the
  BPM tool (both the main-thread and the process-pool handler), Key Detector,
  the mood tool, Lyrics Manager (both error paths) and Album Art Normalizer,
  plus the Unicode arrow inside Music Format Converter's two log builders. They
  are `-`, `|` and `->` now.

- **The ASCII output lock follows a call-returned per-file fragment.** A tool
  that binds `outcome = processor(...)` or passes
  `display_text=_result_display(result)` prints text its own module does not
  contain, so a name-based sweep could not see it: Album Art Normalizer's skip
  line and the Fingerprinter's match detail both reached the console with an em
  dash. The scan resolves the call through the module's own functions, its
  imports (including a re-export) and a suffix table of processors, then reads
  the `return` statements of the function that builds the text, four hops deep
  and never the whole body, so a helper called for its side effects cannot drag
  unrelated strings in. `outcome` joins `_DISPLAY_NAMES`. It found Album Art
  Normaliser's six artwork outcomes and the Fingerprinter's display and match
  separators, the tag-write notes it appends and its album-ambiguous message;
  all are `-` now, and a size reads `800x800` instead of the multiplication
  sign. Reintroducing either glyph makes the lock name the file and line, and
  three tests pin the same-file, imported and table-selected producer.

- **All eight Auto End windows mark and close the same way.** The sentence, the
  delay it states and the close are the shell's (`auto_end_sentence`,
  `close_for_auto_end`), and the condition is the shell's
  `auto_end_requested`, so the driver's `--end` flag and the Setup tab's
  checkbox are honoured identically everywhere. A standalone launch with Auto
  End ticked now closes Genre Sync, Tempo Analyzer, ReplayGain Analyzer,
  Metadata Scrubber, Album Genre Tagger and Album Art Sync, which consulted
  only the driver flag; Album Genre Tagger's report also gains the marker it
  never wrote. A run that wrote no report (cancelled, or failed before the
  write) is marked nowhere rather than in the previous run's report, and Album
  Art Sync's 3-second close after a failure states that time in the shell's
  sentence. Album Art Sync snapshots the arming decision with the run's other
  Tk inputs, because its worker may not read the Setup checkbox itself.
  `tests/test_auto_end.py` freezes the one sentence, its exact bytes, both
  delays and the eight adopters (D60, D61, D62).

- **Every preset-carrying window uses the shell's preset trio.** The fifteen
  windows that still defined their own select/save/delete methods drop them, and
  `SuiteApp` keeps every stored key and store untouched through two declarations
  beside `PRESET_FIELDS`: `PRESET_ALIASES` for a window whose saved key is not
  its Tk variable's name, and `PRESET_KEY_PREFIX` for the older per-tool keys
  (`bpm`, `lyrics`, `duplicate_finder`, `restoration`), so a preset a user has
  already saved loads exactly as before. Nine windows also drop their
  `_collect_settings`/`_apply_preset`; six keep their own mapping and override
  only those two. The move fixes two combos that listed the shared store while
  saving to the legacy one (Duplicate Finder and Restoration), and Album Art
  Sync's legacy-preset import now runs when the window is built rather than
  inside a loader the shell no longer calls. `tests/test_preset_trio.py` freezes
  each adoption's store and stored keys (C1 follow-on, D58).

- **The shell owns the run controls the preset-carrying windows duplicate.**
  `SuiteApp` now writes `_setting_key`, the preset trio
  (`use_preset` / `store_preset` / `remove_preset`) and
  the settings snapshot they carry, the driver's argv mirror,
  `start_processing` and the Auto End marker, so Key Detector and
  Mood Analyzer keep only their parser, their `_run`, their per-tick stats
  line and (for Mood) the run note. Every literal is unchanged - the same
  five preset fields in the same order, the same two validation sentences,
  the same 1500 ms auto-start and 2000 ms close, and the marker byte for
  byte - so each report reads exactly as it did, and the other
  preset-carrying windows can drop their copies onto the same methods
  without a literal changing (C1 follow-on, D56).
- **The review of the Mood Analyzer port cuts three leftovers and fixes one
  stale reference.** The deleted base's `_record_run_note` hook had one
  caller left, so the note is recorded inline in `_on_complete` before the
  report rather than behind a hook no shared code reaches; `_preset_combo`,
  written by both `AnalysisAppBase` windows and read by nothing, goes from
  Key Detector and Mood Analyzer and takes the `ttk` import only it needed
  (the shell's Setup builder still builds the combo); and Mood Analyzer's own
  results-heading case goes, because the shell contract already asserts every
  adopter's pre-run heading and the identity case pins the mood wording. The
  module docstring no longer points at a base that is gone, and the plan's
  intro no longer calls the bases live. The pair's per-window glue - presets,
  CLI mirroring, `start_processing` and the Auto End marker with its close -
  is still two copies of what the base held, and the marker literal is now
  its sixth and seventh copy across the windows; that wants a shell
  capability the ten preset-carrying windows can share, so it is the next
  cut, not this one.

- **Mood Analyzer is the twenty-third window on `SuiteApp`, and the last
  one off `AnalysisAppBase`, which is deleted with it.** The shell builds
  the Help bar, the notebook and both tabs, so its two one-line tab
  delegates are deleted; the window keeps its settings panel, its run,
  the `record_caveats` run note the Master Driver reads, and three things
  the shell does not supply: the per-tick stats line, the Auto End
  marker, and the driver-issued Auto End flag beside the Setup-tab
  checkbox. The settings are snapshotted on the Tk thread, so the worker
  reads no Tk variable and no widget, and the three callbacks queue for
  the shell's poller instead of calling `root.after` from the base's own
  worker thread. The report is the shell's writer with this tool's own
  skipped word ("Skipped (undecodable/silent)"). Its Setup heading now names
  the window's title, `Mood Analyzer & Tagger`, like every other adopter's,
  which is what the contract's title-once lock reads. The base's suite goes
  with it, and the grid lock drops its row now that every typed worker
  count lives in a tool's own `app.py`. Two Key Detector vestiges are cut
  in the same pass: its copy of the shell's default `tab_labels`, and the
  pre-run Results heading, which returns to "Key Detection Complete!".

- **Key Detector is the twenty-second window on `SuiteApp`, and the first
  off `AnalysisAppBase`.** The shell builds the Help bar, the notebook and
  both tabs, so its two one-line tab delegates are deleted; the window keeps
  its settings panel, its run, and three things the shell does not supply:
  the per-tick stats line, the Auto End marker, and the driver-issued Auto
  End flag beside the Setup-tab checkbox. The run's settings are snapshotted
  on the Tk thread, so the worker reads no Tk variable and no widget, and the
  three callbacks queue for the shell's poller instead of calling
  `root.after` from the base's own worker thread. The report is the shell's
  writer, which gains `SKIPPED_LABEL` so a tool's own word for a skip
  ("Skipped (already tagged)") reaches the file rather than the shell's
  fallback.

- **Audio Refinery is the twenty-first window on `SuiteApp`.** The shell
  builds the Help bar, the notebook and the Processing and Results tabs, and
  the refinery's worker pool is built before `super().__init__` so the shell
  renders the Active Workers grid from it; `ui/processing_tab.py` is deleted.
  The album table is the one Results-tab widget the shell does not own, so the
  window adds it to the tab the shell built, and `ui/results_tab.py` keeps
  only that table. The run's three callbacks queue their payload for the
  shell's poller instead of calling `root.after` from the worker thread - the
  report-write failure included, which used to open a dialog off the Tk thread
  and read the run mode off it too. The report keeps its own header and footer
  and gains the `SUMMARY:` marker the suite's report lock reads.

- **The Album Genre Tagger migration's three leftovers are cut.** Its
  Processing list opens with the `PHASE 1` header the run report already
  wrote (the migration had dropped the space), the class no longer declares
  an unused `TOOL_ID` alias of the module constant, and the run's message
  queue is seeded only by the shell instead of by the window as well.

- **Album Genre Tagger is the twentieth window on `SuiteApp`.** Its two
  one-line tab delegates are gone and the shell builds the notebook, the
  Processing tab and the Results tab, with the consolidated genre string
  as the shell's `result_extra_labels`. The run's four callbacks queue
  their payload for the shell's poller instead of marshalling with
  `root.after`, and the coverage check's failure is a queued completion
  of its own that still leaves the run's report behind. The consolidator's
  summary marker is `SUMMARY:` like every other tool's, which is what the
  suite's run-report lock reads.

- **The run report's SUMMARY footer is one function, and the dead scaffold
  is gone.** `SuiteApp`'s writer, the analysis scaffold's `_on_complete`
  and the eight windows that still built the block themselves
  (`AnalysisAppBase`, BPM Analyzer, Lyrics Manager, Tempo Analyzer,
  ReplayGain Analyzer, Music Format Converter, Metadata Scrubber and the
  File Reorganizer) now call
  `audio_suite_shared.run_report.summary_lines`; the helper gained an
  optional `skipped_label` (Tempo Analyzer and the analysis bases word
  that line themselves) and accepts `None` for the one report that never
  prints a skip line (ReplayGain), so every report is byte-identical.
  `NoisePopToolApp` is deleted: Restoration was its last subclass, so the
  base, its slot pool and its `AuditionMixin` import leave
  `tool_app_base.py` along with the imports only it used, and
  `tests/test_slot_grid_consistency.py` drops its table row. The footer
  builders that print a different block (the Fingerprinter's outcome
  counters, Library Statistics, Genre Sync's log builder, the album-art
  trio and the core `log_entries` builders) are unchanged.
  `tests/test_run_report.py` pins the skipped-label rules and fails if
  any of the nine writers spells `SUMMARY:` by hand.

- **Restoration adopts the shared window shell, and the shell gains the
  audition row.** `RestorationApp` is a `SuiteApp` now: its two one-line tab
  delegates (`restoration/ui/processing_tab.py`, `results_tab.py`) are gone, the
  notebook, the worker hand-off and the run report are the shell's, and a
  completion writes `restoration_dry_run_log.txt`/`restoration_sync_log.txt`
  beside the repaired folder, so View Log opens a real report for the first time
  (the old `NoisePopToolApp` base left `_log_path` empty and never set
  `_out_dir`, which also left Open Folder always unavailable). The before/after
  audition row was reachable only through that base, so `SuiteApp` grows
  `audition_row`: when a window sets it the shared Results tab wires the two Play
  buttons and the shell binds `AuditionMixin`. The run snapshots its threshold,
  plateau width and mode on the Tk thread instead of reading Tk variables from
  the worker, and publishes progress, completion and errors through the shell's
  queue. `TAGGED_LABEL` is `Repaired`; the contract test drives the completion
  and reads `Repaired: 1` back out of the report, and the callback-payload lock
  gains `restoration/ui/app.py` now that the batch binds the three callbacks by
  keyword instead of local closures, and the completion-seam and
  published-payload tables gain its row (22 windows). The tool's processor is the named
  `DeclipProcessor` (default-constructible, `operation_type="declip"`) rather
  than a bare `BaseFileProcessor`, because a tool-owned worker grid is checked
  against a processor class in the tool's package.

- **One implementation for the helpers the review found duplicated.** A
  structural clone scan of the 618 shipped modules (146,602 lines) found the
  remaining verbatim copies, and each now has a single home:
  `UIHelperMixin._open_source_folder_standard()` (eight inline source-folder
  openers), `cli_dataclasses.validate_lufs_callback` (two Click callbacks),
  `suite_paths.find_upwards` (`find_pyproject`/`find_changelog`),
  `cache_store`'s key and bin classifiers (`core/file_processor` re-exports
  them, so both import paths still resolve),
  `sqlite_helpers.enable_auto_vacuum`/`BatchTransactionMixin`/`scope_prefix`
  (three SQLite caches), `secret_store.SecretStore` (the fingerprinter's two
  credentials), `event_pump.pump_events` (eight hand-written Tk pollers),
  `audio_formats.export_segment` (four segment writers, so the F-10 bit-depth
  pin cannot be dropped from one caller while the others keep it),
  `analysis_cli` (Key Detector's and Mood Analyzer's byte-identical parser and
  Click command) and `text_utils.one_line`. Behaviour is unchanged and every
  public name each module already exported still resolves.

- **The window bases share one progress tick and one folder opener.** The
  progress tick — the bar's range and position, the per-file line and its
  scroll — was written once per base; it is now
  `UIHelperMixin._render_progress_standard`, and `SuiteApp`, `AnalysisAppBase`,
  `AnalysisTagToolApp` and `NoisePopToolApp` keep only their own counters
  around it. `BaseSuiteApp._open_folder` calls `ui_helpers.open_folder_path`
  instead of a private copy of it. This is the first stage of C1: the legacy
  bases delegate their help/log/folder/progress seams. The per-tool migration
  onto `SuiteApp` stays a follow-on program (see the plan's D7).

- **The eight hand-written progress renderers are now the shared tick.**
  Tempo Analyzer, Genre Sync, Album Genre Tagger (both phases), Metadata
  Scrubber, Stem Separator, Album Art Normalizer, Audio Fingerprinter and Audio
  Refinery each repeated the bar-and-line writes; they call
  `UIHelperMixin._render_progress_standard`, which composes the new
  `_append_progress_line` and takes `None` for a tick that publishes no
  per-file line. Each tool keeps its own counters and passes its bar maximum
  explicitly where it differs from the file count (the genre tagger reserves a
  write-phase step, the separator floors at one). The refinery's window now
  exposes the mixin's `progress`/`file_listbox` names.

- **Stem Separator is the first tool migrated onto the shared shell (C1 stage
  2).** `StemSeparatorApp` composes `SuiteApp`: the class carries the tool's
  identity and its own tab labels, `_build_setup_tab` supplies the controls,
  and the shell builds the Help bar, the Processing tab and the Results tab.
  Its two one-line tab delegates (`ui/processing_tab.py`, `ui/results_tab.py`)
  are deleted, as WP-8's first migration deleted the converter's. The migration
  exposed a report gap: the written `stem_separation_log.txt` had no summary
  block, so `_on_complete` now writes the file itself and ends it with
  `SUMMARY:` plus the run's counters and time.
  `tests/test_suite_app_contract.py` gains the tool and its report drive. The
  slot-grid lock now covers the window as well, which caught two real drifts:
  the grid was sized from the processor's `MAX_WORKERS` (now the shared
  `DEFAULT_MAX_WORKERS`) and the package built `BaseFileProcessor` inline, so
  the lock had no processor to compare against — it is now a named
  `StemSeparationProcessor` with the same defaults.

- **The Album Art Normalizer follows it (C1 stage 2, wave 1).**
  `ArtNormalizerApp` composes `SuiteApp` as well: the class carries the tool's
  identity and its own tab labels, `_build_setup_tab` supplies the resolution
  panel, and the shell builds the Help bar and the Processing and Results tabs.
  Its two one-line tab delegates are deleted. Its report gained the `SUMMARY:`
  block the contract reads — `_on_complete` now writes
  `art_normalize_log.txt` on the worker thread instead of from the render.

- **The Metadata Scrubber closes wave 1 (C1 stage 2).** `MetadataScrubberApp`
  composes `SuiteApp` too: the class carries the tool's identity and its own
  tab labels, `_build_setup_tab` supplies the preset row, the preserve toggles
  and the discovered-tag canvas, and the shell builds the Help bar and the
  Processing and Results tabs. Its two one-line tab delegates are deleted.
  Because this window owns a worker grid, its pool is built before
  `super().__init__` — the shell renders the grid from it — and the slot-grid
  lock then required a named processor, so `scrubber.run_scrubbing` builds
  `MetadataScrubberProcessor` instead of the base inline. The progress tick and
  the completion now do their file I/O in the handler and hand the widget
  writes to the Tk thread; the report keeps its `SUMMARY:` block and a dry run
  keeps its own "Analysis Complete!" heading.

- **Album Art Sync opens wave 2 (C1 stage 2).** `AudioSuiteV6` composes
  `SuiteApp` too. Its Setup panel keeps its own builder, which now shows the
  tool's title; the Processing tab is the shell's, with the tool's Cancel
  button added to the panel the shared builder packs, and its log lines fill
  the shared file list; the Results tab is the shell's, showing this run's
  outcome, file count, source and time. View Log is the shell's report opener,
  so the run names `_log_path` at completion and the report ends with the
  `SUMMARY:` block the contract reads. `ui/main_tabs.py` loses the two tab
  builders the shell replaced.

- **Tempo Analyzer follows it in wave 2 (C1 stage 2).** `TempoAnalyzerApp`
  composes `SuiteApp` with the shell's tab labels and its own
  `Processed / Skipped / Errors` stats line. Its Setup panel keeps its builder,
  and the reference table it returns is still redrawn whenever the scheme
  changes. The worker pool is built before `super().__init__` so the shell can
  render the grid, and the shell's Results tab renders this run's per-mode
  heading by pointing `completion_text` at "Analysis Complete!" or "Tempo
  Tagging Complete!" before the completion. The window snapshots its folder,
  mode, scheme and markings on the Tk thread in `start_processing`, so neither
  the worker nor the completion reads a Tk variable off-thread; the bar reset
  moved to the same place. `_on_error`, Help and View Log are the shell's,
  `_open_folder` stays this tool's source-folder override, and
  `ui/processing_tab.py`/`ui/results_tab.py` are deleted with `tests/test_ui.py`.
  `tests/test_test_file_naming.py` drops that file's allowlist entry (30).

- **ReplayGain Analyzer follows it in wave 2 (C1 stage 2).** `ReplayGainAnalyzerApp`
  composes `SuiteApp` with its own `Processed / Errors` stats line. Its Setup
  panel keeps its builder and its five-stop LUFS slider, and the worker pool is
  built before `super().__init__` so the shell can render the grid. This window
  was the one wave-2 tool whose Processing tab was not the shared layout: it
  carried a five-column results table. The shell has one per-file display, so a
  finished folder now writes the same four values (LUFS, track gain, album gain,
  status) as one line per file into the shared file list, and a progress tick
  publishes no line because this processor sends none. The completion keeps its
  per-mode heading by pointing `completion_text` at "Analysis Complete!" or
  "ReplayGain Tagging Complete!" before the shell renders. The window snapshots
  its folder, mode, target LUFS and lossless-gain choice on the Tk thread in
  `start_processing`, so neither the worker nor the completion reads a Tk
  variable off-thread; the bar reset moved to the same place. `_on_error`, Help
  and View Log are the shell's, `_open_folder` stays this tool's source-folder
  override, and `ui/processing_tab.py`/`ui/results_tab.py` are deleted. The
  contract table gains the tool and its report drive, and the guide's Processing
  description now names the shared file list instead of the removed table.

- **BPM Analyzer follows it in wave 2 (C1 stage 2).** `BPMAnalyzerApp` composes
  `SuiteApp`. Its three tabs were already the shared builders, so the window's
  frame and its Processing and Results content are unchanged. What it loses is
  `AnalysisTagToolApp`, so the window now writes its own report
  (`bpm_dry_run_log.txt` / `bpm_sync_log.txt`, ending with the `SUMMARY:` block
  and the out-of-band row) and renders the shell's Results tab, keeping its own
  wording for the processed files and its per-mode completion label. The run's mode is
  snapshotted on the Tk thread in `start_processing`, and the bar and list reset
  moved there with it. `_on_error`, Help and View Log are the shell's,
  `_open_folder` stays this tool's source-folder override, and
  `ui/processing_tab.py`/`ui/results_tab.py` are deleted.

- **The per-tool preset store has one home.** `AnalysisTagToolApp`'s preset
  methods wrote `<prefix>_preset_<name>` and a JSON name list at
  `<prefix>_presets_list`; that logic now lives in
  `ui_presets.load_tool_preset` / `save_tool_preset` / `delete_tool_preset`, and
  the base delegates to it. A window that leaves the base (BPM Analyzer) reads
  and writes the same keys, so a preset saved before the migration still loads,
  and the four windows still on the base are unchanged.

- **Lyrics Manager follows it in wave 2 (C1 stage 2).** `LyricsManagerApp`
  composes `SuiteApp`, so the Help bar and the Processing and Results tabs are
  the shell's and `ui/processing_tab.py`/`ui/results_tab.py` are deleted. The
  window keeps its Setup panel, its `Tagged/Updated` summary wording and its
  per-mode completion heading, which it now writes itself along with its report
  (`lyrics_dry_run_log.txt`/`lyrics_sync_log.txt`, ending with the `SUMMARY:`
  block). The run's mode is snapshotted in `start_processing`, which also owns
  the bar and stats reset the worker used to schedule. `_on_error` and View Log
  are the shell's, `_open_folder` stays this tool's source-folder override, and
  the presets keep their keys through `ui_presets`, which now has a lock of its
  own rather than riding on this window's app tests.

- **ASX Playlist Extractor follows it in wave 2 (C1 stage 2).** `ASXExtractorTool`
  composes `SuiteApp`. Its Processing tab was a six-stage checklist of its own,
  so the shared progress bar, counters and per-file list replace it: the run
  publishes one line per playlist (`[OK] …` / `[FAILED] …`) and a counters line
  reading `Extracted: n | Failed: n`. `Extraction_Log.txt` is named as
  `_log_path` when the run starts, so View Log is the shell's report opener
  instead of a button this window enabled by hand, and Open Folder rides the
  completion's output target. The run's folder, mode and subfolder choice reach
  the worker as arguments, so it no longer reads a Tk variable off the Tk
  thread, and the checklist's fixed sleeps are gone. `SuiteApp` gained
  `window_size` and `apply_ttk_styles`, so this window keeps its 700 px height
  and its own ttk styling. `ui/processing_tab.py`/`ui/results_tab.py` are
  deleted, and the guide's Processing and Results sections describe the shared
  tabs.

- **Mood Analysis Batch Tagger follows it in wave 2 (C1 stage 2).**
  `MoodAnalysisBatchTaggerApp` composes `SuiteApp`. The window keeps its queue
  and its 100 ms poller — its engine publishes folders, files, worker slots and
  a `done` message — but the poller's widget writes go to the shell's Processing
  tab and its completion renders through `render_completion`, so View Log is the
  shell's report opener (it opens the path the engine reports for the run) and
  Open Folder opens the run's root. The tagger keeps its unnumbered tab labels,
  its `Folders/Tagged/Skipped/Errors` counters and its completion heading.
  `ui/processing_tab.py`/`ui/results_tab.py` are deleted. The batch log's footer
  now names itself `SUMMARY:`, the marker every other tool's run report carries,
  so the report lock reads this tool's report like the others'.

- **Audio Fingerprinter follows it in wave 2 (C1 stage 2).** `FingerprinterApp`
  composes `SuiteApp`, and it is the first adopter to keep a label of its own on
  the shared Results tab: the ISRC submission line is the shell's
  `result_extra_labels`, built by the shared results builder and published as
  `isrc_label`. The completion now runs on the Tk thread — the report is written
  on the worker, then the summary, the ISRC line, the sorted file list and the
  completion are marshalled with `root.after`, where the old handler wrote them
  straight from the processor's thread. The progress bar resets when the run
  starts rather than from the worker. View Log and Open Folder are the shell's.
  `ui/processing_tab.py`/`ui/results_tab.py` are deleted, along with a
  `_reset_ui` nothing called; the guide is unchanged because its Setup tab and
- **Duplicate Finder opens wave 3 on the shell (C1 stage 2).**
  `DuplicateFinderApp` composes `SuiteApp`: the shell owns the Help bar and
  the Processing and Results tabs, and the tool keeps its Setup panel, which
  already came from `BaseSetupFrame`. The scan report and the Results summary
  are written in the window again now that it no longer inherits
  `AnalysisTagToolApp`: the report is serialised on the run's thread — a
  log-write failure becomes a log line rather than a dialog raised off-thread
  — and the summary, the sorted file list and the completion are marshalled
  with `root.after`. `start_processing` snapshots the run's mode, disposition
  and folder on the Tk thread, so the completion reads no Tk variable. The
  presets keep their keys through `ui_presets`, View Log and Open Folder are
  the shell's, and `ui/processing_tab.py`/`ui/results_tab.py` are deleted.
  The guide is unchanged because the Setup tab and both shared tabs are.
  Noted, not changed: `_on_progress`, `_on_error` and the completion still
  marshal with `root.after` from the raw `_run_scan` thread — the shape fixed
  for the fingerprinter in `46f70e7` — which this migration leaves for a
  follow-up.

- **Tag Editor follows the Duplicate Finder in wave 3 (C1 stage 2).**
  `TagEditorApp` composes `SuiteApp`: the shell owns the Help bar and the
  Processing and Results tabs, and the tool keeps its Setup panel — the grid,
  the edit form and the Run Controls strip — which already came from
  `BaseSetupFrame`. Both run reports are written in the window again now that it
  no longer inherits `AnalysisTagToolApp`: a load walk and an apply run share
  one `_write_run_report`, so the `SUMMARY:` footer every peer writes cannot
  drift between the two, and a log-write failure is logged rather than raised
  off-thread. `start_processing` and `_start_apply` snapshot the run's mode and
  folder on the Tk thread, so the completion reads no Tk variable. Every
  callback the two run kinds publish rides one `SimpleQueue` the Tk poller
  drains — the progress tick, the run error, the completion, the grid fill, the
  apply run's row refresh and the CSV warnings — because both runs are raw
  `threading.Thread` workers; `_start_worker` builds the queue, starts the
  thread and starts the poller. The window keeps its `Files read`/`Files
  changed` summary wording, its `Apply Complete!`/`Tags Written!` captions and
  its `Ready` starting status; View Log and Open Folder are the shell's, and
  `ui/processing_tab.py`/`ui/results_tab.py` are deleted. The guide is
  unchanged because the Setup tab and both shared tabs are.
  `tests/test_suite_app_contract.py` gains the editor as its seventeenth adopter
  with a drive through its apply completion, and the window's suite gains
  `TestQueuedUiUpdates`.

- **Tag Field Updater closes wave 3's grid pair (C1 stage 2).**
  `TagFieldUpdaterApp` composes `SuiteApp`: the shell owns the Help bar and the
  Processing and Results tabs, and the tool keeps its Setup panel — the
  filename-source box, the field pointer and the Run Controls strip — which
  already came from `BaseSetupFrame`. The scan report and the Results summary
  are written in the window again now that it no longer inherits
  `AnalysisTagToolApp`, with the `SUMMARY:` footer every peer writes and a
  log-write failure logged rather than raised off-thread. `start_processing`
  reads the mode and the only-fill-blanks choice once, so the report header, the
  processor and the worker's snapshot cannot disagree, and the worker no longer
  calls `.get()` on either variable — the completion's "would update"/"updated"
  verb reads the snapshotted mode too. Every callback the scan publishes rides
  one `SimpleQueue` the Tk poller drains (the progress tick, the run error and
  the completion), with a final drain after the thread ends; `_start_worker`
  builds the queue, starts the thread and starts the poller. The window keeps
  its `Files read` summary wording, its `Scan Complete!`/`Tag Update Complete!`
  captions and its `Ready` starting status; View Log and Open Folder are the
  shell's, and `ui/processing_tab.py`/`ui/results_tab.py` are deleted. The guide
  is unchanged because the Setup tab and both shared tabs are.
  `tests/test_suite_app_contract.py` gains the updater as its eighteenth adopter
  with a drive through its scan completion, and the window's suite gains
  `TestQueuedUiUpdates`.

- **The four queue-driven SuiteApp windows drain through the shared pump (B2).**
  `audio_fingerprinter`, `duplicate_finder`, `tag_editor` and
  `tag_field_updater` wrote the Tk drain loop by hand — a local `_UI_POLL_MS`, a
  `_poll_ui_updates` that re-armed itself and drained twice, and a
  `_drain_ui_updates` holding the `while True`/`queue.Empty` skeleton around
  their own `if kind ==` chain. `audio_suite_shared.event_pump.pump_events`
  already owned exactly that loop for eight windows, so the four now call it:
  each keeps only `_dispatch_ui_message` (one message, its own rendering), the
  local interval is the module's `DEFAULT_POLL_MS`, and `_poll_id` stores the
  scheduled tick so a window can cancel it on close. The loop is now one
  implementation with one test file instead of four copies with none.

- **The shared Tk pump no longer strands a message queued as the run ended.**
  `pump_events` drained the queue, checked `is_running` and stopped, so a
  completion the worker queued between that drain and the check was never
  rendered and nothing was scheduled to pick it up. It now drains again once the
  run has finished and stops only when the queue is empty — safe because the
  worker is the queue's only writer. The new
  `audio_suite_shared/tests/test_event_pump.py` covers that race along with the
  drain order, the re-arm, the inactive window and the poll interval.

- **The four migrated windows keep no poll id nothing could cancel.** The eight
  windows that adopted the shared pump cancel a pending tick from `_on_close`,
  so they store the id `pump_events` returns. The four migrated in `51ae243`
  copied that line without the close handler: none of `audio_fingerprinter`,
  `duplicate_finder`, `tag_editor` or `tag_field_updater` has a
  `WM_DELETE_WINDOW` protocol, so `_poll_id` was written on every tick and never
  read. They now drop it, and the docstring says why - a destroyed root discards
  its pending `after` callbacks itself, so there is nothing to cancel.

- **A lock keeps the Tk drain loop in one place.** `tests/test_tk_event_pump.py`
  parses every first-party `.py`/`.pyw` and fails when a module that imports Tk
  takes a message off a queue itself - the `get_nowait` the four hand-written
  loops were built on. `audio_suite_shared/event_pump.py` is the excluded
  implementation, and the exclusion is proved live: the pump must still trip the
  rule. The two remaining copies are frozen in the lock's allowlist with their
  reasons (the mood tagger's engine-driven run ends on its own `done` message and
  keeps no thread handle for `is_running` to read; the example plugin delivers
  one result per run and is not part of the suite build), every entry must still
  trip the rule, and two controls prove the detector can fail.

- **The window shell owns the worker hand-off.** `SuiteApp._start_worker` builds
  the run's queue, starts its daemon thread and starts the poller, and
  `SuiteApp._poll_ui_updates` drains it through `event_pump.pump_events`; a tool
  supplies only `_dispatch_ui_message`, which the base refuses to guess. The
  four queue-driven adopters had written the first two byte for byte, and two of
  them built their thread inline instead of calling the helper, so all four now
  start a run the same way and the imports that only that code used left with
  it. Their suites patched their own module's `threading` to capture the worker;
  they patch `suite_app.threading` now, because that is where the thread is
  created. New `audio_suite_shared/tests/test_suite_app.py` locks the hand-off
  itself, and `tests/test_tk_event_pump.py` gains a rule that only the shell may
  define either method.
- **The run report is the shell's.** `SuiteApp._write_run_report_standard`
  serialises a run's header, its per-file lines and the `SUMMARY:` footer into
  `_log_path`, from the tool's `TAGGED_LABEL` and its own summary rows after the
  shared counters; a failed write is logged, never raised off the worker thread.
  `TagEditorApp` and `TagFieldUpdaterApp` had each carried the same method and
  `DuplicateFinderApp` the same block inline in `_finish_run`, so all three call
  the shell now and supply only their rows - and the editor's and updater's
  `map_to_audio_error` imports leave with the code. The writer is
  `_write_run_report_standard`, not `_write_run_report`, because four older
  adopters override that name with summary shapes of their own: a base method of
  the same name would make each of them a required `# type: ignore` (mypy's
  `[override]`), which this repository forbids. The shell declares
  `TAGGED_LABEL` (default `Tagged`) and logs through its own module, so the
  report's line no longer comes from the tool module. Three tests in
  `audio_suite_shared/tests/test_suite_app.py` cover the footer, the rows' order
  and the logged failure, and `tests/test_tk_event_pump.py`'s shell-owns-it rule
  now includes the writer, so a fifth copy fails the suite.
- **A shell-written report creates its folder and names its count.** The report
  writer now creates the folder it writes into, so a tool whose run produces a
  fresh output directory still ends with a report View Log can open instead of a
  logged failure; the three current adopters write beside the scanned folder, so
  their files are unchanged, and the writer's failure test now fails the way the
  new `mkdir` cannot repair (the report path is itself a directory).
  `TAGGED_LABEL` is locked rather than incidental: `tests/test_suite_app_contract.py`
  reads the label line back out of the report each shell writer produces -
  `Files changed: 1`, `Files read: 1`, `Files scanned: 1` - and freezes the set
  of adopters that must name one, so a fourth adopter leaving the shell's
  `Tagged` fallback in place fails the suite. Only the finder's own suite pinned
  its word before; the editor's and the updater's stopped at `SUMMARY:`. The
  fallback stays, because the label is interpolated outside the writer's `try`:
  requiring it by omission would raise off the worker thread and abort the
  completion (D112/D113), not fail the report.

- **Three review leftovers are cleaned up.** `ui_presets.py`'s note names
  the store's own history instead of pointing at the deleted `tool_app_base`,
  `tests/test_tk_event_pump.py`'s title names all three homes it locks (the
  drain, the worker hand-off and the run report) rather than only the drain
  loop, and the Duplicate Finder's queued completion has the blank line above
  it that its report write was missing. No behaviour changes.

- **Three more reports share the SUMMARY footer, and eight keep their own.**
  `summary_lines` gained `total_label`, because the remaining tools that print
  the same block word their first counter `Files` or `Files examined`. With it,
  Channel Tools, Pitch / Time and the Album Art Normalizer call the helper and
  their reports are byte-identical. The rest stay as they are for structural
  reasons, decided site by site: the Fingerprinter counts four outcomes
  (identified, no match, tags written, lookup skipped) around a free-text ISRC
  line, Library Statistics prints no tagged, skipped or error counter at all,
  Genre Sync and the Track Splitter put an extra row between the counters (and
  Genre Sync's rule has no leading blank line), the Stem Separator prints
  `Stem files written` between its handled and skipped counts, Audio Joiner and
  Album Art Sync print no counter pair, and the Album Genre Tagger's footer is
  `SUMMARY` with a `-` rule. `tests/test_run_report.py` lists twelve writers and
  pins the total-label wording.

- **The shared-root rule is written where the next suite will read it.**
  `AGENTS.md`'s *GUI (Tkinter) Testing* section now states that the
  session-scoped root outlives the test that built on it: a test destroys what it
  parents there, a module that deliberately builds there declares
  `pytestmark = pytest.mark.usefixtures("clean_shared_root")` once, and
  `conftest.py`'s lock fails the test that leaves anything — never a later one, so
  collection order cannot decide whether the defect is visible. The rule records
  the two details that cost a cycle each: the declaration is read at teardown
  (autouse fixtures are set up first), and the leftovers are described before
  they are destroyed (a destroyed widget has no Tcl path to name). The arbiter is
  named rather than restated: `tests/test_conftest.py::TestSharedRootCleanliness`.

- **A root declaration has to build something.** `clean_shared_root`
  pre-approves whatever a module leaves on the session-scoped root, so a module
  that declared it and never left a widget was dead weight that pre-approved
  the next leak — the stale-entry rule `tests/test_shared_code_reuse.py` applies
  to its allowlists. `conftest.py` now records the modules the lock sees
  building on the root and, at session end, fails the run naming every
  declaring module that built nothing; only modules whose tests actually ran
  are judged, so a suite skipped down to nothing on a host is not accused.
  `tests/test_conftest.py` drives all three verdicts in a child session — a
  declaration that builds nothing fails the run while its test passes, one that
  leaves a frame keeps the run clean, and one whose only test is skipped stays
  green because the fixture that records a declaration never ran — and
  `AGENTS.md` states the rule beside the others.

- **Five suites destroy what they build instead of declaring the root.**
  `tests/test_suite_app_contract.py`,
  `audio_suite_shared/tests/test_ui_driver_controls.py`,
  `audio_suite_shared/tests/test_undo_gui.py`,
  `master_driver/tests/test_refinery_tab.py` and
  `lyrics_manager/tests/test_setup_tab.py` drop
  `pytestmark = pytest.mark.usefixtures("clean_shared_root")` and own every
  widget they parent on the session root. The contract's teardown used to
  destroy the three tab frames — children of the notebook — and leave the two
  widgets actually on the root, the Help bar and the notebook itself; it now
  destroys both (`SuiteApp` keeps the bar's frame as `help_frame`), so each
  parametrised window leaves the root empty. The driver-controls `panel`
  fixture destroys its panel and the five direct builds destroy theirs, the
  undo GUI test destroys `build()`'s new `_container` handle, and the REFINE
  tab and Lyrics Manager build into a `parent`/`tab_parent` fixture that
  destroys its own frame — the pattern `metadata_scrubber` already uses. The
  declaration now covers the suites that build on the root inline, which is
  what it is for.

- **The Setup suites all build into one shared `parent` fixture.**
  `conftest.py` now provides `parent`: a fresh frame on the session root that
  the fixture destroys after the test. The fourteen Setup-tab suites, the
  REFINE tab and Lyrics Manager build into it instead of making their own
  `tk.Frame(root)`, so their declarations are gone - seventeen modules down to
  the three that still build on the root inline (`audio_refinery`, whose
  builder takes the caller's frame, `ui_common`'s dialog and row helpers, and
  `ui_audition`'s builder). One fixture is the point: nine copies of a
  destroy-the-containers fixture were the defect D41 removed, so its
  replacement is declared once rather than fifteen times. It is self-locking,
  too: a frame the fixture failed to destroy would be seen by
  `_shared_root_keeps_nothing` at that test's teardown, so the fixture needs
  no separate lock. The REFINE helper also stops returning the parent its
  caller just passed, which removes a redundant value from 34 call sites.

- **The last three root-declaring suites build into `parent`.**
  `test_ui_common`, `test_ui_audition` and the REFINE Setup suite each built
  their widgets on the session root and leaned on `clean_shared_root` to
  destroy them. Their builders really do parent everything under the frame
  they are handed - `add_audition_buttons` packs its row, caption and match
  switches on the parent, `show_message`/`save_preset_dialog` take a Toplevel
  of it or of its toplevel, and the DSP editor opens on the tab it was built
  in - so all three now build into the shared `parent` fixture and their
  declarations are gone. No shipped suite declares the root any more; the
  lock's child sessions in `tests/test_conftest.py` are the only declaration
  left, so the fixture is what a new suite copies. `test_ui_common` drops nine
  private `setup_tk` fixtures and two `_make_parent` helpers that returned a
  frame nobody could otherwise reach, and `save_preset_dialog`'s dialog is
  found through `winfo_toplevel()` because the shared helper parents it on the
  window, not on the combobox's frame. The thirteen Setup suites from 5f02378
  also stop `_build` returning the parent its caller passed: the third tuple
  value was never anything but the first argument, so 155 call sites read a
  two-value pair and walk `parent` where they used to walk the echoed
  `container`.

### Removed

- **`stft.level_db` leaves the spectral core.** Nothing read it: the renderer
  quantises dB to its own colour scale and the report measures energy, so the
  helper was a second definition of the same scale with no caller.

- **The analyse-and-tag scaffold is deleted.** `AnalysisTagToolApp` had no
  subclass left once BPM Analyzer, Lyrics Manager and the tag windows moved
  to `SuiteApp`, and the module exported nothing else, so
  `audio_suite_shared/tool_app_base.py` and its suite are gone.
  `documentation/docs/api.md` drops its entry, `test_run_report.py` lists
  nine footer writers instead of ten, and `test_logging_namespacing.py`
  keeps its audit-trail list to the modules that still ship.

### Fixed

- **The Spectral Repair report quoted the mask as the audio.** An 18 dB
  request was reported as an 18 dB drop while the rendered band fell 14.66 dB,
  because the report measured the operation's own cells: the frame straddling
  the selection's start lies outside its time window (so the mask never wrote
  it) and the band's leakage sits beside the selected cells. `RenderedBand`
  and `measure_rendered` (F-M2 order #5 follow-up) analyse the source and the
  rendered audio over the literal band, counting a frame when any of its
  samples reach the selection; `repair_segment` and `save_repair` measure it
  (`SavedRepair` carries it, `EditStep` keeps the settings a save measures
  with, and the batch line reads `band -18.0 dB in the mask / -14.7 dB in the
  audio`). The lock pins both figures and their gap: mask 18.0 dB, audio
  14.66 dB, difference 3.34 dB.

- **Safe mode's record is keyed to the slot, not to the row.**
  `ui/plugins_panel._ChainCard` kept `pre_safe` as a row-number-to-switch map
  filled once by `set_safe_mode(True)`, so any route that replaced
  `config.plugins` mid-session - a settings load or a preset - left the record
  describing rows that no longer matched: the reloaded chain was not bypassed,
  and turning Safe mode off wrote the old row switches onto whatever slots now
  sat at those positions. The map is keyed by `(plugin_path, ordinal)` and is
  reconciled from `refresh()`, which every edit and every reload ends in: an
  unseen slot has its own switch recorded before it is bypassed, a removed
  slot drops out, and a manual `toggle_bypass` is refused while the mode is on
  instead of being silently overwritten by the next redraw. Two new locks in
  `audio_refinery/tests/test_plugins.py` drive a stored chain back through
  `settings_text`/`_from_dict` while Safe mode is on and assert both the
  bypass and the restoration.

- **The Duplicate Finder's scan thread no longer touches Tk.** `_run_scan` is
  a raw `threading.Thread`, so its `root.after` calls were exactly the shape
  AGENTS.md forbids: on 3.14 a widget call from that thread raises
  `RuntimeError: main thread is not in main loop`, the thread dies, and the
  window waits for a completion that never comes. The progress tick, the run
  error and the completion now ride one `SimpleQueue` the Tk thread drains
  (`("progress", …)`, `("error", message)`, `("complete", …)`):
  `_drain_ui_updates` writes them, `_poll_ui_updates` re-schedules while the
  run's thread is alive and drains once more after it ends, so the completion
  — or the error that ended the run — is never left in the queue, and
  `_on_error` is a two-line override that queues because the shell's handler
  raises a dialog. The review of `72eece6` also cut what the migration left
  behind: an unused `RUN_MODES`, an unused `_preset_combo`, and
  `_summary_rows`/`_summary_extras` — a hook nothing called once the window
  wrote its own rows — with the rows now travelling in the completion
  message; the three near-identical report-write `except` branches became one
  that logs the mapped error; and `_apply_tool_cli_options` reads the
  dataclass's fields directly instead of `getattr` defaults it can never
  need. The contract's fingerprinter drive now builds the queue and drains
  the poller the way `start_processing` does, so its completion is rendered
  and asserted instead of being swallowed by `handle_audio_errors` after the
  report had already been written.

- **The Duplicate Finder's poller and run note lost two leftovers.** The review
  of `92aa6b5` found the drain rewriting the tick's line as
  `display_text or None`: every tick the scan publishes carries a line, and the
  fingerprinter's drain passes it straight through, so the rewrite only differed
  from the pre-migration renderer. `_record_run_note` also still fell back to
  `self.disposition.get()`, a Tk read from the scan's thread that `_finish_run`
  handing it the run's snapshot had made unreachable.

- **Genre Sync's worker no longer reads its Tk variables.** `start_processing`
  snapshots the folder and the run mode on the Tk thread, and both the worker
  and the completion read that snapshot; the completion's log builder was still
  calling `run_mode.get()` from the runner's pool.

- **Album Art Sync's stats line counts the run.** The Processing tab's
  `Processed: 0 | Skipped: 0 | Errors: 0` line never changed: the window wrote
  no counter, so a live run finished at zero. It now shows the file total as
  soon as the folder is read and advances with the applier's per-file ticks
  (`Processed: 3 / 12`); a dry run writes nothing and so ticks nothing, and
  reports the list it examined when the phase ends. The tool's Cancel button
  parents on the shell's new `processing_panel` handle instead of reaching
  through `progress.master`, which was an accident of the shared builder's
  layout.

- **Genre Sync follows the Album Art Sync onto the shell (C1 stage 2).**
  `GenreSetterApp` composes `SuiteApp` with its own tab labels and its
  `Processed / Updated / Skipped / Errors` stats line, which the shell now
  takes as `processing_stats_text`. The Setup panel keeps its builder and takes
  the window title from the shell, so the heading and the window title cannot
  drift apart. The runner publishes progress and completion from its worker
  pool, so both handlers now do their file I/O there and hand the widget writes
  to the Tk thread — the old code wrote the labels from the pool. The error
  handler and the Help and View Log buttons are the shell's; `ui/processing_tab.py`
  and `ui/results_tab.py` were one-line delegates and are deleted with the test
  file that covered them.

- **A dry run's stats line says what it examined.** The same line ended a dry
  run at `Processed: 2 / 2` while nothing had been written, which claims a
  write the run deliberately did not make. A dry run now reads
  `Examined: 2 / 2 (dry run, nothing written)` from the moment the folder is
  read, and a live run keeps `Processed: n / N`.

- **The Audio Fingerprinter's workers no longer call `root.after`.**
  `_on_slot_update` runs on the processor's pool, where a Tk call raises
  `RuntimeError: main thread is not in main loop` on 3.14 and leaves the run's
  status rows frozen — the shape AGENTS.md forbids for a raw worker thread. It
  now queues the line, and `_poll_slot_updates`, started by `start_processing`
  on the Tk thread, writes it and re-schedules until the run's thread ends (with
  a final drain for a worker that queued its last line as it finished). The
  queue is built per run, so no line from an earlier run can reach a row. The
  completion's ISRC note is read once and recorded for the Master Driver on the
  worker again, and the Results summary text is built there too, so the Tk
  thread only writes widgets.

- **The Fingerprinter's progress, completion and error callbacks ride that same
  queue.** `_on_progress` and `_on_complete` were still marshalling with
  `root.after` from the run's own `threading.Thread`, and `_on_error` raised its
  dialog from it — the same defect class as the slot lines. The poller now
  carries four message kinds (slot line, progress tick, run error, completion)
  and the run's threads only ever queue; the completion's report write and the
  driver note stay on the worker, and the error dialog is raised by the shell's
  handler on the Tk thread.

- **The shared Tk root is cleaned by one declaration and policed by one
  lock.** The Album Art Normalizer's and Music Format Converter's Setup suites
  each built their tab in a bare `tk.Frame` on the session-scoped root and never
  destroyed it, so every test left a whole Setup tab — its title label included
  — parented on the root the contract test walks. `pytest album_art_normalizer
  tests/test_suite_app_contract.py` therefore failed
  `test_the_tool_title_is_shown_once[ArtNormalizerApp]` with twelve labels, and
  the converter failed the same way, while the bare gate never looked: it
  collects root `tests/` before the packages. The pair was the class rather than
  the whole of it: turning the lock on found eleven more leaking modules, 390
  tests in all, and nine suites each carried their own copy of the same
  destroy-the-containers fixture.
  `conftest.py` now owns both halves: `clean_shared_root`, declared once per
  module with `pytestmark = pytest.mark.usefixtures("clean_shared_root")`, marks
  a module that builds on the root, and `_shared_root_keeps_nothing` destroys
  whatever a test leaves behind and fails the test that left it — so a leak
  fails where it is made, whatever order pytest collects in. The nine
  per-module fixtures are gone, and `tests/test_conftest.py` runs both outcomes
  in a child session: an undeclared leak errors, a declared one does not, and
  the next test still sees an empty root.

- **A container the tag layer cannot read costs one file, not the album.**
  `TagHandlerFactory` raises `AudioFormatError` for `.wma` and `.aac`, which
  have no handler, and that error escaped `read_titlegenre` into
  `run_analysis`'s `handle_audio_errors` decorator, whose bare `return` ended
  the run with no completion report — one stray `.aac` in a folder discarded
  the whole album's work. `read_titlegenre` now reports it as an unreadable
  file (`"… (no tag handler for this container)"`) and logs `[SKIP]`, so it
  counts as one read error in the report and the rest of the album continues.
  Such a file also leaves the coverage denominator, because it can never carry
  TITLEGENRE: counting it would hold a fully tagged album below the gate (2 of
  3 files, 66.7 percent), so two tagged tracks beside one `.wma` now measure
  100 percent and the run reaches Phase 2; a folder of nothing but such
  containers has no figure to measure at all, so it reports that no file could
  be read rather than failing the gate at 0 percent
  (`album_genre_tagger/tests/test_consolidator.py::TestUnreadableContainers`
  covers both extensions, the coverage denominator, the Phase 2 skip and the
  all-unreadable folder). The
  same missing handler is on the write side, so Phase 2 reports such a file as
  skipped rather than attempting a write that snapshotted it for undo and
  surfaced as a write error. The guides and the overview presentation follow
  the code: the Album Genre Tagger reads fourteen taggable formats, not
  sixteen; the Album Art Normalizer's embedded-art pipeline maps
  nine, with the folder's other formats reported `[SKIPPED]`; the converter's
  row states fourteen output formats with APE, MPC and DSF input-only; and the
  tag field updater no longer claims WMA. `tests/test_guide_claims.py` pins the
  two subset counts as deliberate with their reasons.

- **The Album Genre Tagger's CLI no longer reports a run it could not
  measure as clean.** An empty folder, and a folder of nothing but
  `.wma`/`.aac` containers, reach `run_analysis`'s `on_error`; `_run_tool`
  echoed the line to stderr but recorded nothing in the result, so
  `audiosuite album-genre` printed `Summary: 0 files, 0 processed, 0
  errors`, exited 0 and published no reason in its `--json` document - while
  the CLI reference promises status 1 for a run that stops early and says
  the payload's `errors` count matches. The command now collects `on_error`
  the way `audio_join` does, counts the aborted run as the one failed item
  and carries the reason in the document's `error` field, so a scheduler
  sees the failure the window already shows in its dialog. The same pass
  gave `--coverage` the 0-100 range its help text and the CLI reference
  already documented: `--coverage 999` was accepted and simply failed every
  gate, and is now a usage error. `TestAlbumGenreAbortedRun` locks both
  output modes, and the empty-folder cases now expect 1.

- **A CLI run that stopped before it could start no longer reports a clean
  zero.** `_run_tool` printed an aborted run's reason to stderr and recorded
  nothing in the result, so sixteen commands that rely on the shared
  collector answered an empty folder with `errors: 0`, exit 0 and no
  `error`, against the CLI reference's status-1 rule. The runner now marks an
  `on_error` that no completion followed as the one failed item and carries
  the reason in the document; a run that reports worker errors and then
  completes keeps the completion's count, so per-file errors are unchanged.
  The three commands that already collect their own `on_error` (`join`,
  `pitchtime` and `album-genre`) are unaffected. `tests/test_cli_exit_status.py`
  drives all sixteen and freezes the census.

- **The three commands that finished an empty folder silently now report
  it.** ASX Playlist Extractor, File Reorganizer and Stem Separator
  completed a zero-file run instead of aborting, so `asx-extract`,
  `reorganize` and `stems` exited 0 with `errors: 0` and no message at all
  - not even the `ERROR:` line their peers printed. Each now reports the
  empty input through `on_error` at its own discovery seam (no playlist
  found, nothing to reorganise, nothing to separate), so the runner's rule
  turns it into status 1 and the document's `error`. The census in
  `tests/test_cli_exit_status.py` now drives nineteen commands, and the
  empty-folder cases in both engines assert the abort.

## [2.9.0] - 2026-11-20

### Added

- **`audio_refinery/core/best_audio.py`: a per-file decision layer over the
  detectors the suite already has.** `SourceProfile` holds measurements only
  (`None` means "not measured", never zero); `StageDecision` carries the
  evidence and the parameters; `BestAudioPlan.config` is a copy of the run's
  config with only the Auto stages' parameters replaced, which is how contract
  rules A1-A5 are expressed mechanically rather than by convention. `decide()`
  measures nothing it was not asked for, and a measurement that raises disables
  that stage's Auto for the file with a reason instead of aborting the batch. A
  new test module (`audio_refinery/tests/test_best_audio.py`) pins each rule
  both ways, the laziness table, the CSV, the guardrail's ability to fail, and
  the additive contract.

- **`pop_click_remover.core.declicker.detect_clicks()`**, the measurement half
  of the click stage. `declick_audio()` now calls the same private
  `_detect_channel_regions`/`_region_is_repairable` helpers, so the count a
  decision is made on and the count the repair reports cannot drift (plan
  D-07); its own behaviour and return type are unchanged, and its existing
  suite is the control.

- **`StageConfig.auto_stages`** as the single stored representation of the
  Best Audio selection, validated and ordered by `AUTO_STAGES` through
  `normalise_auto_stages()`. Unknown names are dropped with a warning. There is
  deliberately no stored `best_audio` boolean (plan D-02), so the bulk checkbox,
  both CLIs and the Driver cannot describe a run the pipeline would read
  differently.

- **`refinery_decisions.csv`**, written by `run_pipeline` in discovery order,
  keyed by source path so a parallel run cannot reorder it between two
  identical runs. A write failure is a warning: the audio work is already done.

- **Post-write guardrails** in `pipeline._verify_best_audio()`, called from each
  of the three write paths and never from a path that wrote nothing.

### Changed

- **`process_file`'s "nothing changed" branch moved into `_finish_unchanged()`**
  and the Best Audio step into `_apply_best_audio()`, so the function stays
  inside the statement budget it had before the decision layer was added.
- **The setup panel's Best Audio state is computed from `config.auto_stages` on
  every change.** Every programmatic route (CLI flags, Driver argv, a restored
  settings file, a loaded preset) ends in one `_apply_auto_stages()` function,
  per the pre-fill rule. The per-stage caption is packed below the header, and
  the saved control states are restored on untick, so a control the panel had
  deliberately disabled does not come back live.
- **Driver argv emits `--auto-stage` in `AUTO_STAGES` order** from the selected
  set, so a hand-built config cannot send them in a different order from the
  pipeline's.

## [2.8.0] - 2026-11-18

### Added

- **The Noise Reduction panel measures before a run, read-only.**
  `analyse_noise(audio, *, hum_harmonics)` returns a `NoiseAnalysis` built from
  the batch's own `detect_hum` (first 30 s) and `detect_noise_profile` (whole
  file), plus the file's RMS; `describe(file_name)` renders the report the panel
  shows (hum line, noise floor and window, recommended region), and nothing is
  exported, registered or written. `setup_tab.build` takes `on_analyse_noise`
  and the panel exposes `analyse`/`analyse_result` widgets (the label is the
  output), wired to `AudioRefineryApp._analyse_noise`, which decodes the
  folder's first supported file via the shared `FileDiscoveryMixin` (now a
  base of the app) and reports missing-folder, no-audio and decode failures in
  the same label rather than a dialog. Tests: 3 in `TestNoiseAnalysis`, the
  panel's callback-invocation lock, and 3 in `TestAnalyseNoise` - the report
  content, the empty-folder and no-source messages, and a folder snapshot
  (name + mtime) unchanged after the action. Defect found by the first of those
  tests and fixed in the same change: `detect_hum` accepted a candidate whose
  lowest measured partial was the 6th harmonic (seeded white noise measured
  60 Hz orders 6/7 at 9.3/7.6 dB), so it now requires a partial at the
  fundamental or its octave - the octave because a source high-passed above
  50/60 Hz keeps order 2. The regression is locked by
  `test_a_clean_file_reports_no_hum`, which failed before the guard.

- **The noise stage reports its own measurements per file.** `_spectral_gate_channel`
  now returns the share of its time-frequency bins it suppressed
  (`1 - mean(mag >= gate)`, saved before the mask is applied), and
  `spectral_gate` aggregates it across channels and reports its own attenuation
  (`energy_before - energy_after`) as `NoiseReductionResult.gate_attenuation_db`
  and `.gated_bin_share`.  `reduce_noise` carries both onto the stage result, so
  the gate's figure is measured where only the gate ran and stays separate from
  the hum-inclusive totals.  The stage line now reads
  `Attenuated 7.0 dB (hum=on 60 Hz auto, 1 harmonic, 39 dB above floor,
  broadband=spectral, profile=auto ..., gate=3.9 dB, bins=79%)`; a detecting run
  that measured no hum says `hum=on none detected`, a fixed cascade says
  `60 Hz manual`, and `HumProfile.describe()` names its level as `dB above floor`.
  `MIN_MEANINGFUL_ATTENUATION_DB` (0.5) adds
  `WARNING: removed under 0.5 dB, so this run changed almost nothing` when the
  stage wrote a file having removed next to nothing - a no-op that used to look
  like a result, distinct from the untouched clean file's `No noise detected`.
  Tests: 3 in `TestGateMeasurement` (measured share and attenuation, silence at
  zero, gate/hum separation), the stage-line gate/hum-label/warning locks, and
  two `refinery_log.txt` locks - one asserting all three measurements reach the
  written report, one asserting the warning does.

- **The spectral gate measures its profile window per file.** `detect_noise_profile`
  cuts the source into 100 ms frames, measures each frame's power and spectral
  flatness, and keeps every 400 ms window within 12 dB of the quietest as a
  candidate - anything louder is content, not a floor. The flattest 12 are the
  shortlist, and the order is trial (pass or drop), then flatness, then
  quietness: each shortlisted profile gates the file's *loudest* stretch, a
  candidate that would remove more than `_PROFILE_TRIAL_MAX_DB` (1.0 dB) there
  is dropped as content-derived - a window of the music itself removes 22.9 dB
  - and the survivors are ranked by flatness, with `window_db` breaking an
  exact flatness tie. The trial is pass/fail, not a ranking, measured: on a
  music/rest/hiss fixture the rest's profile and the hiss's profile each remove
  0.00 dB from the loudest stretch, so the tie at zero falls to flatness (the
  hiss reads 0.85 against a tonal rest far below it); the rest's 23 dB shows up
  on the rest itself, and its profile removes 0.04 dB from the hiss beside it.
  When every candidate is content-derived the flattest of a bad set wins, with
  its reading reported. The guard does bite where it was meant to - a window
  10 dB under a noise bed removes 1.0-2.2 dB from that bed and is dropped
  (measured) - and a loud hiss 40 dB above the floor is outside the candidate
  range anyway. `_spectral_gate_channel` builds its profile and hands a
  per-bin gate to `_gate_channel`, so the trial applies the run's own gate (and
  its `gate_threshold_db`) to one window instead of approximating it.
  `NoiseWindow` carries the result and the measurement
  (`describe()` -> `auto 12.4-12.8 s at -62 dBFS, trial 0.0 dB`),
  `NoiseReductionResult.noise_window`
  carries it to the stage, and the stage line and `refinery_log.txt` now name the
  window (`profile=auto ...`) or the configured region (`profile=manual 0-500 ms`).
  `NoiseReductionParams.profile_auto` defaults to True; a settings file without
  the key measures, a named `--noise-start`/`--noise-end` turns it off, and the
  panel checkbox, `--profile-auto/--no-profile-auto`, the click CLI and the
  Driver argv all carry the mode. Files under 300 ms keep the configured region.
  Tests: 9 in `TestNoiseProfileDetection` plus the rewritten spectral lock (the
  gate's output still equals `spectral_gate` at the reported window) and a
  manual-region lock; the stage-line and `refinery_log.txt` locks, the settings
  round-trip and legacy default, the CLI-argument and panel locks, the panel
  sync lock, and the Driver's auto/manual argv pair.

- **Hum removal measures the file before it notches it.** `detect_hum` scores
  each candidate mains frequency (50/60 Hz) by how far its harmonics stand
  above the median of their own neighbourhood (`_prominence_at`), with a 40 dB
  relative-power gate so a pure tone's leakage cannot read as hum, and a
  fundamental-first tie-break for the 300 Hz partial 50 and 60 share.
  `HumProfile`/`HumLine` carry the measurement, `remove_hum_lines` notches
  exactly those orders (the one cascade `remove_hum` still uses for the manual
  path), and `NoiseReductionResult.hum_profile` carries it to the stage, whose
  line now reads `hum=on 50 Hz auto, 4 harmonics, 21 dB`, so `refinery_log.txt`
  records what was found instead of only that hum was on.
  `NoiseReductionParams.hum_auto` defaults to True - a settings file without the
  key detects, and `--hum-frequency` turns detection off - and the panel's
  Auto/50/60 radios, `--hum-auto/--no-hum-auto`, the click CLI and the Driver
  argv all carry the mode. Tests: 7 in `TestHumDetection` (both frequencies,
  the clean file measuring nothing,   the selective cascade measured on the
  decoded file, the byte-identical clean case, the manual override and the
  reported profile), plus the stage-line and `refinery_log.txt` locks, the
  settings round-trip and default, the CLI-argument and panel locks, and the
  Driver's auto/manual argv pair.  The SOS claim itself is locked twice: the
  builder's matrix by `test_the_cascade_is_built_as_second_order_sections`, and
  its application - the half a per-section `lfilter` chain satisfies
  numerically - by `test_the_matrix_reaches_sosfilt_once_per_channel`, which
  spies on `noise_reducer.sosfilt` (wrapping it, not replacing it) and requires
  one call per channel per path with an `(n, 6)` float64 matrix whose rows have
  `a0 == 1`.

- **`noise_reduction` carries two broadband engines behind one parameter set.**
  `NoiseReductionParams.broadband_engine` (`"spectral"` | `"neural"`) and
  `neural_amount` (defaulted from `noise_reduction.core.models.DEFAULT_AMOUNT`, so
  one value is declared in one place); the engine list is `BROADBAND_ENGINES` in
  that module. `noise_reducer.neural_gate` lazily
  imports `noise_reduction.core.rnnoise_engine.denoise_segment` and re-shapes
  `DenoiseResult` as `NoiseReductionResult`, so a base install never imports
  `pyrnnoise`, and `neural_dependency_reason` is the run-level question both
  entry points ask before the batch (`file_processor.run_pipeline` and
  `cli.refine`) rather than a per-file error. `check_neural_bit_depth` refuses a
  source wider than the model's 16-bit output unless
  `NoiseReductionParams.allow_16bit_output` is set - the opt-in this stage's
  panel offers as **Allow 16-bit output** - and returns the source's declared
  depth when it lets one through, so the stage line can name it. The file's own
  depth is what the refusal names (`audio_formats.source_bit_depth`), and
  `pipeline._write_output` takes `preserve_source_depth` so an opted-in neural
  run does not re-pin a 24-bit container around the model's 16-bit samples;
  `_neural_output_is_16_bit` is the one predicate that decides it, and every
  caller asks `NoiseReductionParams.neural_selected()` rather than re-deriving
  the engine pair. Settings and
  both parsers round-trip the field (`--allow-16bit-output`), and the Driver's
  `arg_builder` emits it beside the engine and blend.
  `_run_noise_reduction_stage` takes the source path so that refusal names the
  file, and its message names the engine (`broadband=neural`) instead of `on`;
  both call sites (live and dry run) pass it. Settings round-trip the two fields
  and an unknown stored engine reads as spectral; the setup panel registers
  `state["noise_widgets"]` and writes through
  one `_apply_engine` update function that both an edit and a pre-fill reach.
  `_sync_noise_panel` reads both fields before setting either, because that one
  function writes *both* fields from the widgets: setting the engine first fed
  the panel's stale amount back into the run, so a Driver `--denoise-amount 55`
  showed and ran 100 % and a restored neural setup came back as spectral.
  `refinery_settings.default.json` is regenerated from `settings_text`.
  `master_driver/runner/arg_builder.py` emits `--broadband-engine neural` and
  `--denoise-amount` when the run is neural (and neither for a spectral run, so
  existing argument lists are unchanged): before that the Driver's child ran
  the spectral default while the Driver's config said neural, so the chosen
  denoise silently did not happen.
   Tests: 10 in
  `noise_reduction/tests/test_noise_reducer.py` (the fake model measured on real
  audio, the missing extra, an unknown engine, the bit-depth refusal, the
  spectral default importing nothing, the shared `DEFAULT_AMOUNT`, the spectral
  path compared sample for sample with `spectral_gate`, and the SOS cascade
  matrix), 8 in
  `audio_refinery/tests/test_pipeline_stages.py` (the stage's engine message, a
  missing model, the batch refusing with the source untouched, a 24-bit
  refusal, a dry run that measures and writes nothing, a 16-bit source's
  written depth read back off the file, and the written file's per-channel RMS
  measured from its decoded samples), plus CLI-argument,
  settings round-trip and setup-panel locks. `audio_refinery/tests/test_app.py`
  locks the start-time install offer, the Driver pre-fill through
  `_sync_noise_panel`, and the `refinery_log.txt` line the Results tab opens;
  `audio_refinery/tests/test_cli.py` locks the two click flags to the run
  config and the missing-model refusal to exit 2 with the source untouched.
  The hum cascade is applied as the second-order sections its docstring always
  described - ``remove_hum`` used to
  chain ``lfilter`` over ``(b, a)`` pairs while claiming SOS - and a test pins
  the matrix shape, so the promise cannot drift from the code again.

### Changed

- **The per-file change-note lock is re-baselined to the 2.8.0 window.** Its base
  commit sat at `02785ea` (the `v2.6.0` tag) while the cut had moved to 2.7.1, so
  the lock still demanded a `Changed in 2.7.0` note from work landing after that
  release - the misfiling its own history warns against. `BASE_COMMIT` is now
  `a94c43d` (the 2.7.1 cut) and `NOTE_MARKER` is `Changed in 2.8.0`; the closed
  window's notes stay as each file's own history, and every code file in this
  change set carries the new one.

### Removed

- **The standalone ML Denoiser program is retired.** `ml_denoiser/`,
  `ML_Denoiser.pyw`, its `master_driver` card and its guide are deleted; so are
  the `audiosuite denoise` command, its manifest entry (with the `denoise` CLI
  table and schema rows), its `TOOL_REQUIREMENTS` entry, the Driver's amount
  variable and argv builder, and its doc/coverage registrations - the registry
  is one tool shorter and the `ml` extra is probed for `audio_refinery` alone.
  The RNNoise adapter and its measured quirks moved unchanged to
  `noise_reduction/core/rnnoise_engine.py`, with `FRAME_SIZE`,
  `DEFAULT_AMOUNT`, `MIN_CHANGE_DB`, `SILENCE_FLOOR_DBFS` and `DenoiseResult`
  beside it in `noise_reduction/core/models.py` (the stage's single
  declaration); its tests moved to `noise_reduction/tests/test_rnnoise_engine.py`
  with their assertions intact, and the reducer's lazy imports now name the new
  module. `cli_schema.json` and `tests/data/cli_payloads.json` were re-recorded
  from the smaller registry.

## [2.7.1] - 2026-11-15

### Added

- **`audio_probe.decode_samples` decodes a whole file to float32 frames.**
  `library_stats.core.qc` counted clipped samples, silence runs and phase
  correlation with `soundfile`, so a container libsndfile cannot open (`.m4a`,
  `.wma`, WavPack) lost those three figures while `measure_forensics` still
  reported its own - 187 of 405 tracks in one real library. `_read_samples` now
  falls back to `decode_samples`, which runs one `ffmpeg -f f32le` decode
  through `run_secure_subprocess` at the stream's own rate and channel count
  (no resample, downmix or normalisation) and unpacks the interleaved samples
  into `(frames, channels)`. It lives in `audio_probe` because that module owns
  the suite's FFmpeg invocations; `library_stats.core.qc` keeps its
  `test_the_module_runs_no_process_of_its_own` lock, which asserts it imports no
  `subprocess`. Samples above full scale are returned as measured rather than
  clamped: a lossy decoder overshoots, and clamping would hide the over-full
  output the pass is looking for - the guide says so where the columns are
  explained. `MAX_DECODED_BYTES` (1 GiB, about 1h45 of 44.1 kHz stereo) refuses
  a decode that would not fit rather than exhausting the machine, and both
  decoders failing keeps the probe's own figures with `PHASE_UNAVAILABLE`
  instead of losing the row. Tests: 5 in `test_audio_probe.py` (peak and channel
  layout against a real PCM WAV, an over-full sample surviving unclamped, the
  memory budget, a file FFmpeg cannot decode) and 4 in `test_qc.py` - a
  WavPack file, which round-trips the samples, reporting exactly the 5 clipped
  frames, the 1 silence run and the +1.0 correlation it was built with; an M4A
  reporting all three; a readable WAV never reaching the fallback; and a refused
  container keeping its loudness. The two substantive tests fail with the
  fallback removed (verified by break-and-restore, SHA-256 checked). Measured
  after the fix: 13 of 13 M4A tracks in the real library now report all three
  figures, in 2.8 s each.

### Changed

- **A cut refuses to tag a commit whose CI has not passed.** The procedure
  could tag a red commit, and it did: `v2.7.0` was cut while CI had been
  failing since 2026-11-12, because nothing in `utilities/release.py` shaped
  or read that verdict. `publish_version` now asks `gh run list --commit`
  before anything is tagged. A failed run, or one still going, prints the
  next step and returns with no tag; the suite's own `CI` workflow is the
  judge when it has a run, so a failing documentation or dependency job does
  not block a green suite. A commit with no run (a local repository, an
  unpushed cut) says so and continues, and `--offline` prints that CI was
  not checked rather than implying it passed. `gh` is resolved before the
  tag now, so a missing CLI can no longer leave one behind it. Six tests
  drive the recorded `gh` stand-in: red, still running, green, a failing
  sibling workflow, no run, and offline.

### Fixed

- **The two modules the Python 3.11 type-check leg rejected now pass it.**
  CI's `Type Check` job runs bare `mypy .` on 3.11 with the analysis and
  cd-ripping extras, and it had been red since 2026-11-12 while the 3.14 dev
  host was clean. `library_stats/core/qc.py` annotated `_read_samples` and the
  three sample helpers with a bare `np.ndarray`, which the 3.11 graph's numpy
  stubs report as `type-arg` under `disallow_any_generics`, and
  `pitch_time/core/engine.py::_pcm_bytes` returned numpy's `Any` straight from
  a `bytes` function (`no-any-return`). Both are fixed at the cause: the four
  annotations are `npt.NDArray[np.float32]`, and the packed arrays are bound
  to `bytes` locals before returning. Verified by syncing a throwaway 3.11
  environment with the CI's three extras and running `mypy .` in it - 650
  files, no issues - so the dev host and the gating interpreter agree.

- **`tag_editor`'s drive-relative containment case is in the skip budget.**
  A drive-relative path (`C:folder`, with no separator) exists only on
  Windows, so the case skips on the POSIX smoke leg, and `conftest.py` ended
  that run with "Skip budget exceeded" because the reason was not listed. The
  budget now admits one skip of "Windows drive-relative paths" with the
  prerequisite named. The case still runs on every Windows host, including the
  Windows job where the containment behaviour is asserted.

## [2.7.0] - 2026-11-15

### Added

- **`AuditionMixin` gains a level-matched and blind A/B, wired through the
  shared Results tab.** `prepare_matched_audition(original, result, blind=False)`
  measures both files with `audio_probe.measure_loudness` (integrated LUFS), and
  `match_gains` attenuates the louder side only - both gains are `<= 0`, so the
  0 dBFS cap the plan expected has no case to report, and a `-inf` measurement
  is refused rather than producing an infinite gain. Each half is rendered to a
  WAV in `audition_snapshot_dir()` (pydub, already a playback dependency), so
  neither source is touched; the existing `clear_snapshots()` cleans them.
  `blind=True` hands the previews over as A/B in a random order, relabels the
  buttons, keeps the mapping out of the caption, and exposes it only through
  `reveal_blind()`. The mixin keeps the *source* pair separately from the
  displayed pair, because preparing a match replaces the displayed paths, and
  caches the matched pair so a blind run is not re-randomised between clicks.
  `ui_tabs.build_results_tab` passes `with_match_options=True`, so every DSP tool
  composing the shared builder gains the two switches without per-tool wiring;
  `add_audition_buttons` always returns `level_match_var`/`blind_var`. Tests: 12
  new cases - the gain arithmetic (attenuate the louder, equal pair untouched,
  no positive gain, `-inf` refused), previews decoded and measured within 0.1 LU
  of each other, sources unchanged by size and `st_mtime_ns`, a refusal caption,
  blind labels that name neither role, one preparation per pair, and the
  untouched default of playing the source file.

- **`measure_forensics` reads the per-channel figures one FFmpeg pass already
  produces.** `audio_suite_shared/audio_probe.py` gains `ForensicMetrics`
  (integrated LUFS, LRA, true peak, sample peak, crest, per-channel DC offset and
  per-channel peaks) and `measure_forensics`, which parses the `Channel:` blocks
  of a single `ebur128`+`astats` pass. The overall block's DC offset is the first
  channel's figure, so the per-channel blocks are parsed in order rather than
  taking the summary line. `loudness_range_lu` keeps FFmpeg's `0.0`, including
  for a stream too short to gate; interpreting that value is the caller's job.

- **`library_stats/core/qc.py` is the sample-domain half of a QC report.**
  `measure_file` returns `QcMetrics` with clipped-sample counts (`|sample| >=
  0.999`), dropout runs (5 ms or longer below -120 dBFS), phase correlation
  (`np.corrcoef`, `None` for mono with a note) and the probe's figures. A refusal
  is returned as `qc_error`, never raised, so a QC pass over a library does not
  stop on one unreadable file; the module imports neither `subprocess` nor
  `secure_subprocess`, so it cannot become a second FFmpeg caller. A loudness
  range is reported as `None` when the file is shorter than one 3 s gated window
  (EBU Tech 3342) and as measured - `0.0` included - when it is not.
  `worst_offenders` ranks clipping first, then dropouts, then the most negative
  phase, so the CSV, JSON and HTML report cannot disagree about what "worst"
  means.

- **`qc_summary` is the value all three QC reports read.** `QcSummary` counts a
  pass (total, measured, unmeasured, clips, dropouts) and carries the ranked
  offenders from `worst_offenders`, with `as_dict()` for the JSON payload. The
  HTML section prints the counts above its table and the CLI prints one line
  before writing the tables, so "3 clipped" cannot sit beside a table of two
  files. The JSON payload keeps `worst_offenders` (file names) and gains the
  count keys beside `files`. `clean` reports whether the pass was both fully
  measurable and undamaged, since a refusal is not a clean result.

- **The QC pass sizes itself to the machine instead of running serially.**
  `qc.default_qc_workers()` returns half the cores, at least one and never more
  than `QC_MAX_WORKERS` (8); the old default of 1 made every QC export serial on
  every host. Eight is the knee measured on a 20-core machine (51 real files:
  151 ms/file serial, 46 ms at four workers, 31 ms at eight, 27 ms at sixteen),
  because the cost is FFmpeg subprocess latency rather than CPU. `qc_workers`
  is now `int | None` through `collect_export_rows`, `export_csv` and
  `export_html`, and the CLI resolves the default once so the table, the export
  and the printed message cannot disagree. Tests: a parametrised core-count
  table (1/1, 2/1, 4/2, 8/4, 16/8, 64/8), the unknown-core fallback, the cap,
  and a recording `ThreadPoolExecutor` proving `collect_export_rows(qc=True)`
  builds a pool rather than measuring serially.

- **The QC columns reach the export, measured only when asked for.**
  `playlist_export` gains `QC_COLUMNS`, an `ExportRow.qc` field and `_qc_value`;
  `collect_export_rows`, `export_csv` and `export_html` take `qc`/`qc_workers`
  and measure through a `ThreadPoolExecutor` only when the flag is set, because
  the export re-reads the tree rather than the scan's cache and a playlist must
  not pay for a decode per file. The HTML page renders a QC section (refusals
  listed first, then the offenders). CLI: `--qc`, `--qc-csv`, `--qc-json`,
  `--qc-workers`; `--qc` with no `--export-columns` starts from the default set
  so the switch adds the group to something, and `--qc` without a CSV/HTML export
  is a usage error pointing at `--qc-csv`/`--qc-json`. Tests: 13 in
  `library_stats/tests/test_qc.py`, 5 forensics cases in
  `audio_suite_shared/tests/test_audio_probe.py`, 7 in `test_playlist_export.py`
  and 6 in `test_cli.py`.

- **The album table reaches the Results tab through the completion payload.**
  `run_pipeline` publishes `album_rows` (the plan's `album_csv_rows`, empty for a
  per-file run) alongside `log_entries`, so the window tabulates what the plan
  decided rather than re-reading `refinery_album.csv`.
  `audio_refinery/ui/results_tab.py` builds a `ttk.Treeview` under the shared
  results widgets (its own, not the shared builder's: no other tool plans an
  album) and returns `album_frame`/`album_tree`; `app.py::_show_album_rows`
  clears it, fills it and packs the panel only when there are rows. `album_rows`
  joins the handler's required fields, so a publisher that stopped sending it
  fails the seam lock instead of leaving the table silently empty. Tests: two in
  `audio_refinery/tests/test_file_processor.py` (the payload carries the plan's
  rows; a per-file run publishes none) and two in `test_app.py::TestAlbumTable`
  driving the real handler on a real window and reading the rows back off the
  tree.

- **The album plan carries a per-track report, and the Refinery writes it out.**
  `audio_normalizer/core/album.py` gains `AlbumTrack` rows on
  `AlbumPlan.tracks`, `_track_measurement` (integrated LUFS and true peak from
  the one FFmpeg pass the ceiling check already ran, so the report costs no
  extra decode), `album_deviation_note` (worded through
  `run_outcome.shortfall`), and `album_csv_rows`/`write_album_csv`.
  `audio_refinery/core/file_processor.py` writes `refinery_album.csv` beside the
  run report and records the caveat through
  `run_outcome.record_caveats("audio_refinery", ...)`; a failed report write is
  logged, never raised. `NormaliseParams.album_deviation_lu` (3.0) round-trips
  through `utils/settings.py` and the shipped default, and
  `audiosuite refine --album-deviation-lu` sets it. Tests: six in
  `audio_normalizer/tests/test_album.py` (one row per track, deviation measured
  after that track's own gain, a limited track's own gain, the caveat and its
  silence inside the window, and the CSV parsed with `csv.DictReader`) and two
  in `audio_refinery/tests/test_file_processor.py` (the table beside the
  report, the caveat reaching the run outcome).

- **The pitch/time tool ships with one transform implementation and one tag-copy
  helper.** `audio_suite_shared/dsp_time_pitch.py` holds `time_stretch` and
  `pitch_shift` (librosa's phase vocoder), and both were measured on the
  acceptance fixture rather than asserted from the request: `rate=1.25` on a
  1.000 s 440 Hz tone returned 0.800 s at 440.0 Hz (0.0 cents) and `+12`
  semitones returned 1.000 s at 880.0 Hz (0.0 cents); pedalboard's
  `time_stretch` measures the same, so it is not kept as a second
  implementation. `audio_suite_shared/tag_copy.py` is the easy-tag copy moved
  out of `audio_joiner/core/join.py`, so the joiner and the new tool import one
  helper instead of each keeping a copy. Registration: manifest entry (33
  first-party tools, utilities 20 -> 21, the repair block renumbered from 160 so
  `pitch_time` sits alphabetically), CLI command and JSON-schema variant, Master
  Driver card / argv builder / dependency entry, launcher, guide plus rendered
  DOCX, CLI reference section, regenerated README and docs tables, re-recorded
  CLI corpus and schema examples, and the changed-in note budget re-recorded at
  2022 lines. `tests/cli_payloads.argv_for` gained the command's recording argv
  (a dry run at `--rate 1.25`), which the recorder needs because the command
  refuses a run that names neither mode.

- **The key corpus holds 34 Bach clips covering all 24 keys, with a declared
  split.** `tests/data/key_corpus/` grew from 11 preludes to 23 preludes and 11
  fugues: the twelve missing preludes (minus B-flat major, which still moves
  under the q6 encode - `Bb` on the source excerpt, `Dm` on the encode - exactly
  as D147 recorded at q4) plus eleven fugues, No. 8 skipped because its source
  title is D-sharp minor and the engine spells that key `Ebm`. Measured:
  **20 of 34 named correctly**, 15 of 23 preludes and 5 of 11 fugues; the
  fourteen misses are eight dominants, two relative minors, one relative major,
  one mediant, one enharmonic twin (F-sharp major read as `C#`, the same seven
  pitch classes) and one tritone. Every clip is named at the shipped gate - the
  weakest clarity is 0.055 against the 0.035 floor - so the corpus measures which
  key wins rather than coverage; at a 0.070 floor 25 clips are named and 17 are
  correct. `ATTRIBUTION.md` gained a `## Split` section (white-key tonics: 22
  clips, 12 correct; black-key tonics: 12 clips, 8 correct) so a variant can be
  fitted on one half and scored on the other, and `TestRealMusicKeyCorpus` pins
  the 20/34 count, the extended outcome vocabulary (relative major, enharmonic
  twin, tritone), the coverage lock and both split scores.

- **The second analysis window is one shared implementation.**
  `file_duration_seconds` and `second_window_offset` moved out of
  `bpm_analyzer/core/bpm_detector.py` into `audio_suite_shared/analysis_loader.py`
  (with `SECOND_WINDOW_MIN_WINDOWS`), so BPM Analyzer and Key Detector re-sample
  a refused file through the same arithmetic rather than two copies; BPM's
  behaviour is unchanged. Key Detector's two decode sites now share one seam,
  `detect_key_for_file`, so the worker thread and the process pool honour the
  retry identically. This supersedes D145, which declined the change on a
  37-track sample where the two rescued keys measured 0.037-0.038 clarity (the
  bottom of the engine's measured real-music band); the trade is recorded in
  `PLAN_feature_expansion.md` D156. Locks:
  `TestRefusedHeadIsMeasuredFromTheMiddle` - a real 20 s-noise + 40 s-labelled-
  C-major WAV is tagged `C`, the fixture asserts the head window really is
  refused, a named head window is decoded once, a file below two windows is
  decoded once, two refusals tag nothing, a failed second decode keeps the
  verdict, and the CPU worker returns the same key - plus `TestSecondWindow` in
  the shared loader's suite for the offset arithmetic and the header duration.

- **Key detection has a percussion-removed second pass.** `_analyse` now scores
  through one `_score_profile` helper and, when the full-spectrum pass refuses,
  measures the same signal again after `librosa.effects.harmonic`. `KeyAnalysis`
  gained `analysis_path` (`"chroma"` or `"harmonic"`), and
  `HARMONIC_CLARITY_FLOOR` (0.065) is that pass's own gate, calibrated above the
  measured noise ceiling under percussion removal (white 0.012, pink 0.026,
  brown 0.044, band-limited 0.055 over ten seeds each) instead of at the first
  pass's 0.035. Because the retry runs only behind a refusal, no key the first
  pass names can change: the labelled corpus still scores 7/11, and the two
  reported dense mixes measure 0.0578 and 0.0402 on the harmonic path, so they
  stay refused - naming them would need a floor inside the measured noise band.
  Locked by `TestHarmonicSecondPass` (a chord-under-noise fixture the first pass
  refuses and the second names, coloured noise surviving both passes, the
  band-limited ceiling, and the pinned constant).

- **The key corpus has dense electronic material with a source-stated key.**
  `tests/data/key_corpus/` gained four 20 s sections of two CC0 electronic works
  by Johnathon M. Horner (Beat Mekanik), whose Free Music Archive pages state the
  key in the artist's cue info ("Key: G Sharp Minor", "Key: F Major"), and
  `ATTRIBUTION.md` gained a `## Dense clips` table beside the Bach one. Both
  sections of each work are committed (0 s and 90 s) so one section cannot carry
  a verdict, and every row records both passes: `Measured ...` from `analyze_key`
  and `Harmonic ...` from `_harmonic_pass` measured directly. The measurement is
  that a dense master is not the retry's population - all four sections are named
  on the first pass at clarity 0.060-0.166, the harmonic pass agrees with the
  first pass on 4 of 4, and the one wrong work (F major read as its relative
  minor `Dm`) stays wrong after percussion removal, so that miss is chroma
  content rather than drum masking. Locked by `TestDenseElectronicCorpus`, which
  parses the table, checks licence/source/author/offset/duration/size per row,
  re-measures both passes, and pins 2 of 4 sections correct with `{"F": "Dm"}`
  as the recorded miss.

- **Brown and band-limited noise are pinned under the key clarity floor.**
  `key_detector/tests/test_key_engine.py` gained `_brown_noise` (the same
  detrended-`cumsum` generator the BPM suite uses, so one noise colour means one
  signal across both analysis suites), `_band_limited_noise`, and
  `TestAtonalNoiseFloor`, which measures ten brown seeds and nine band-limited
  cases (60-6000, 300-3000, 2000-6000 Hz) and requires every one to report
  `Unknown` with clarity below `CLARITY_FLOOR`. The worst measured values are
  pinned (brown 0.0265, bands 0.0229, both at a 20 s window) so a statistic
  change that moves the coloured-noise floor fails before a threshold has to
  absorb it, and a vacuity guard rejects a silent fixture. The class docstring
  records the two corners a constant cannot cover: at a 3 s window brown noise's
  clarity is seed-dependent enough that one seed in ten crosses the floor, and a
  400 Hz-wide band at 800-1200 Hz is named `Am`/`Bm` because a band that narrow
  is a pitched hiss. Both are recorded rather than asserted, so a false tag is
  never encoded as the expected contract (D149).
- **The key detector has a labelled real-music corpus and a measured
  accuracy.** `tests/data/key_corpus/` holds eleven excerpts of CC0 Bach
  Well-Tempered Clavier preludes performed by Kimiko Ishizaka (20 s, 1.6 MB
  total), declared by an `ATTRIBUTION.md` `## Clips` table in the same shape as
  `tests/data/bpm_corpus`, so a clip cannot drift from its annotation. The new
  `TestRealMusicKeyCorpus` parses that table, checks licence, source, size and
  duration per row, re-measures every clip's key, clarity, margin and
  confidence against it, and pins the engine at 7 of 11 correct with the misses
  on the dominant, the mediant and the relative minor. It then asserts that
  re-running the engine's own gate at clarity floors 0.035 to 0.070 and margin
  thresholds 0.05 to 0.60 gives the same number of correct keys, which is the
  evidence D147 used to leave both constants alone. The clips are encoded at
  Vorbis quality 6 rather than the BPM corpus's quality 4 because a quality-4
  copy of one clip changed its own verdict; that clip was dropped instead of
  shipped as a knife-edge. The Markdown pipe-table parser moved out of
  `test_bpm_detector.py` into `tests/corpus_table.py` so both corpora read
  their declarations with one implementation.
- **The Sphinx pages are checked for British spelling as well.** The pages
  under `documentation/docs` are prose too, and they were the one corpus no
  lock read: `TestDocsSpelling` now walks the eight pages, drops fenced blocks
  and blanks inline code spans exactly as the guide lock does, and fails on a
  short walk or a page left with almost no prose. It reuses `tests/spelling.py`,
  so the table and the shipped-text allowances are the ones
  `TestGuideSpelling` already asserts load-bearing, and it is registered in the
  docs-locks job - whose classification walk would otherwise leave a new
  `test_docs*` module unclassified and therefore unrunnable at that point in CI.
  The first run measured 965 prose lines across the eight pages and no offence,
  so this adds no wording change: it is the gate that keeps the next one from
  landing.

- **The shipped guides are checked for British spelling too.** `AGENTS.md`
  applies the rule to guide prose as well as the change-history files, and only
  the latter were read. The table, the allowances and the scanner moved to
  `tests/spelling.py` so the new `TestGuideSpelling` and the existing
  `TestChangelogSpelling` share one implementation; the guide lock walks
  `documentation/user_guides/**/*.md`, drops fenced blocks and blanks inline
  code spans, and checks what remains, so the MP3 flag and a colormap value
  keep the spelling the program accepts. Its allowances cover only shipped text
  (seven tool names, a button caption, a bulk-operation caption, the registered
  command name, the installed licences folder and the MP3 flag), each is
  asserted to still match a line, and the lock fails on a short file walk or
  a collapsed prose count. It joins the docs-locks job, whose classification
  walk would otherwise leave a new ``test_guide*`` module unclassified (and
  therefore unrunnable at that point in CI). The first run found 77 American
  forms across 18 of
  the 35 guides, including two section headings; they are corrected and every
  affected word file re-rendered.

- **Both change-history files are checked for British spelling.**
  `TestChangelogSpelling` scans `CHANGELOG.md` and `TECHNICAL_CHANGELOG.md`
  against a table of American forms with the British replacement for each, and
  prints every offence with its line number. A product name, a shipped option, a
  file name or a quoted message keeps its spelling, so those are
  `(snippet, reason)` allowances; the lock fails when one matches no line, which
  keeps an allowance from pre-approving the next real offence, and it asserts a
  floor on the table, the allowances and the scanned lines so a collapsed scan
  cannot report both files clean. The 2026-11-13 wording pass rewrote
  `CHANGELOG.md` in plain English and brought this file's artefact, analyse and
  normalise spellings into line; `AGENTS.md` gained the audience rule and the
  spelling rule, the first of which no gate can decide.

- **A dry run's Normalise preview measures the processed audio.** It used to
  measure the source file, which with any stage ahead of Normalise quoted a
  level the live run never used (`-15.9` against `-20.8` LUFS on the guide's
  reference track). `_preview_normalise` now receives the in-memory segment,
  exports it to a system-temp WAV through `_processed_audio_file`, measures that
  and unlinks it, so the preview matches the staged copy a live run measures
  while the dry run still writes nothing into the run's folders. The peak-target
  preview takes the same path. `source_path` is still what the skip decision and
  the lossless MP3 path refer to, because those are properties of the file being
  written. The D-23 lock was rewritten with it: it now records the measured path
  and asserts it is a `.wav` that is not the source, existed at call time, is
  gone afterwards, and that the source folder holds nothing else.

- **A guide figure can be a close-up of one panel.** `ToolPlan.panel_shots`
  photographs a single collapsible stage panel on its own: the panel is opened
  through its own Settings button, filled through the entries the panel already
  publishes in its state, and grabbed by its bounds with the same DPI scaling,
  colour census and sidecar as a tab figure. The panel is isolated up to the
  notebook page first, because the Refinery's seven-panel column squeezes a panel
  opened in place until the EQ curve canvas maps 13 px tall and matplotlib
  resizes the figure to match, after which the panel never grows back; the
  siblings' own pack options are restored after the grab. The Refinery's
  Parametric EQ and Dynamics panels are captured this way.

- **The Audio Refinery's Setup figure is captured from the seven-panel
  window.** The capture plan pinned 675 px and its setup override filled six
  stage switches, so the committed figure predated the Dynamics panel while the
  guide described it. The window is now 725 px tall, the override fills all
  seven switches, and the tool's own pipeline subtitle names Dynamics between EQ
  and Enhance; a lock keeps that subtitle in step with the panel order.

- **The dynamics engine: a compressor and a true brickwall limiter.**
  `audio_suite_shared/dsp_dynamics.py` is the one controllable-dynamics
  implementation (F-S2): `CompressorSettings`, `LimiterSettings`,
  `apply_dynamics()` and a `GainReductionReport` measured from the rendered
  audio — block level difference for the reduction, and the shared probe reading
  the rendered WAV for loudness and true peak. The limiter is Pedalboard's
  `BrickwallLimiter` rather than `Limiter`, because the latter applies automatic
  makeup gain and hard-clips at 0 dBFS instead of enforcing a ceiling;
  `knee_db` is refused rather than accepted-and-ignored because the installed
  compressor's knee is fixed.

- **The EQ panel is one editor over one rack.** `_EqEditor` owns the band list,
  writes `config.eq_params` on every edit, and draws its curve through
  `dsp_eq.response_curve`; the `state["eq_refresh"]` hook lets a preset load or
  a `--eq-band` launch repaint the table and curve instead of rebuilding the
  widgets, and `_sync_eq_panel` is the one repaint entry point. A table edit
  parses through `dsp_eq.parse_band`, the same validator the flag uses, so a
  refused band names its reason in the panel rather than disappearing.
  `settings.eq_settings_to_dict` / `eq_settings_from_dict` are the one
  serialiser pair, shared by the settings file and a Refinery preset, and the
  Refine tab's select-all now iterates the stage.

- **The EQ stage's rack reaches the Refinery through one validated model.**
  `StageConfig` carries `eq` and an `EqSettings` rack, `refine --eq-band`
  parses each band through `dsp_eq.parse_band` (an invalid kind or a ninth band
  is a usage error, not a silently dropped filter), `build_refinery_args`
  emits the rack as repeatable `--eq-band` flags only when the stage is on and
  not bypassed, and `REFINERY_STAGES` grows to six - the field/name set in
  `master_driver/tests/test_runner.py` is the drift lock. `_run_tone_stages`
  owns the EQ-then-Enhance pair so `process_file` stays inside its statement
  budget, and the pipeline's numbered step comments stay unique. The shipped
  `refinery_settings.default.json` is regenerated from
  `settings_text(StageConfig())`, which `TestShippedDefault` holds to byte
  equality, and a settings file carrying one unreadable band loses that band
  with a warning instead of the whole configuration.

### Changed

- **The guide-claim lock knows the run report's stage prefixes are built from
  the stage name.** A quoted report line carries `[EQ]`, which
  `file_processor.run_pipeline` prints through `f"[{stage}]"`, so the token
  sweep finds no literal to match. `DYNAMIC_STAGE_PREFIXES` exempts it with that
  reason; the report's own shape is still held by
  `audio_refinery/tests/test_app.py`.

- **A capture figure no longer photographs the previous operator's panel
  state.** The refinery's Setup tab restores its six stage switches from the
  saved settings file, so the 2.7.0 figure shipped with Parametric EQ as the
  only active stage while the guide described the four defaults. The capture
  harness now takes a per-tool setup override (`_SETUP_OVERRIDES`) and fills the
  refinery's switches with the pipeline defaults, and the shared setup filler
  also fills `source_path`, so a Setup figure is the window a first launch shows
  rather than one person's last run.
- **The Refine tab's SELECT ALL reads the model's `REFINERY_STAGES`.**
  `master_driver/ui/refinery_tab.py` carried its own six-name tuple beside the
  one in `audio_refinery/core/models.py` and the args builder, so a seventh
  stage would have had to be added to the tab as well. The tuple is gone and
  both the toggle callback and the startup sync iterate the model's list.

- **The CLI JSON contract gains a `licences` variant.** `audiosuite licences`
  publishes `licence_dir` and a `documents` inventory through `build_payload`,
  declared in `cli_schema.EXTRA_TYPES`, and its recorded payload and fatal-error
  document were taken from a real run, so the command joins the committed
  `tests/data/cli_payloads.json` / `cli_schema.json` pair like every other
  command. `tests/cli_payloads.py` drives it with no argument and records its
  failure from an unknown option, because it has no input path to reject.

- **A skip is a pass, so the suite holds it to a budget.**
  `tests/skip_budget.py` and `tests/data/skip_budget.json` record the four skip
  reasons a run may report - a broken Tk scale, an unavailable symlink, a
  Unix-only permission check and an ffmpeg build without libsoxr - each with a
  count and a reason, plus a run total of five. `conftest.py` collects every
  skip and fails the session on a reason outside the list, an entry over its
  count, or a run over the total. The 2.6.0 floor leg's eleven skips included
  six that nothing had recorded, and a green run cannot show that on its own.
- **`setuptools` is a declared dev dependency, so the wheel locks run in CI.**
  `tests/test_py_typed.py` imports `setuptools` to build a wheel and check that
  the package data, the `py.typed` marker and the CLI schema actually ship, and
  it guards itself with `pytest.importorskip`. CI installs `dev`, `analysis`
  and `cd-ripping` and no `ml` extra, so `setuptools` - which reached a
  developer's venv only incidentally, through torch - was absent on every
  runner: all six locks skipped on the 2.6.0 floor leg (run 43001489559), and
  a green CI never certified the wheel's contents. The `dev` extra now declares
  it, so the same run proves them.
- **Every blind `except` in production code names the boundary it is.** The
  BLE001 triage WP-7 opened is finished for production code: every site ruff
  still reports carries a `# noqa: BLE001 - <reason>` naming what degrades -- a
  skipped unreadable file, an absent measurement, a best-effort log rewrite, or
  a snapshot that must never block a write. The reason sits on the `except` line
  itself, so a reader does not have to search for it, and the test trees keep
  their per-file exemption because they exercise failure paths deliberately.
  `tests/test_ble_baseline.py` keeps the rule selected and refuses an
  annotation without a reason. The notes are dated 2.7.0, not 2.6.0: the work
  landed after the `v2.6.0` tag, so `tests/test_release_notes.py` re-baselined
  its window to the 2.6.0 release commit rather than let the notes claim a
  released version.
- **A plan citation cannot rot silently.** `tests/test_plan_citations.py`
  resolves every `path:line` citation in a plan dated on or after 2026-11-11 and
  fails on a bare `app.py`, a module that has moved, or a line past the end of
  the file. The window is read from the filename, so a new plan cannot escape
  the scan by being newer than the constant, and the historical plans stay
  untouched because their citations record the tree they shipped against.

- **The pre-sale diligence pack is a repository artefact, not a side folder.**
  `.mailmap` reconciles the two identities the history carries for one author
  (the GitHub noreply address and the account email), so `git shortlog`
  reports a single author across all 494 commits without rewriting hashes
  that the PLAN and AUDIT records cite. `THIRD_PARTY_NOTICES.md` states every
  runtime, optional and bundled component's licence in one place - including
  the `mutagen` GPL-2.0-or-later and `pedalboard` GPL-3.0 obligation that
  makes this distribution GPL-3 - and the buyer-facing deck, metrics sheet
  and valuation report live in `sale/`.

### Fixed

- **`validate_arguments` applies the metacharacter rule only in `shell_mode`.**
  Every first-party call passes a list to `subprocess`, where `;`, `|`, `<`,
  `>`, a backtick, `"`, `&&`, `$(`, `${`, `>>`, `<<` and `2>` are literal
  text - the rule was written for a string handed to a shell and had no shell
  to protect. It rejected real library files ("boy george &amp; culture club
  - victims.mp3", "Wait For Me ～ Sara Smile (2002) - Hall &amp; Oates.mp3"),
  and because `Library Stats` treats a refused path as an unmeasurable one, the
  export reported them with null loudness and peak. `shell_mode` defaults to
  `False`, so the same arguments now reach FFmpeg intact; the strict set is
  unchanged and still enforced when a caller passes `shell_mode=True`.
  `UNSAFE_ARGUMENT_CHARS` (a NUL alone) is refused in both modes - argv cannot
  carry it - while a newline is accepted, since `-c` code and FFmpeg filter
  graphs need it. `run_secure_subprocess` and `run_secure_popen` now pass
  `shell=False` explicitly and raise `SubprocessSecurityError` for a `shell`
  keyword instead of forwarding it, so the assumption the rule rests on is
  structural rather than a convention. Tests: the six metacharacters plus `&`
  pass through as literal arguments, `&amp;` in a title is accepted, the
  sequence list and the error message still hold under `shell_mode=True`, a
  NUL is refused in both modes, a newline is accepted, a real `python -c` run
  receives a path containing `;` and `&amp;`, and a `shell=True` call is
  refused. Measured after the fix: the five previously refused files in the
  405-track library now report loudness (e.g. -13.9 LUFS) and true peak.

## [2.6.0] - 2026-11-11

### Added

- **The library cache carries artwork coverage, so an incremental scan can
  report it.** `library_stats` schema version 4 adds `has_art` to `files`,
  `temp._scope_files` and both populate statements, with a one-time
  `ALTER TABLE` in `migrate`; `upsert_file` takes a `has_art` argument and
  `get_cached_art` reads the scoped map back through the same plan rule as
  `get_cached_stamps`. The cached scan reads the fact once per changed file,
  counts `missing_data["no_art"]` from `has_art == 0`, and treats a NULL as a
  miss so a pre-4 cache heals instead of undercounting - the rule a NULL
  `size` already follows. The full scanner reads the same fact with
  `_read_file_tags(art_fields=True)` and publishes the same key, so the two
  report shapes stay identical. Locks: `TestCachedArt` (round trip, NULL is
  "unknown" not "absent", `query_aggregate` counts only measured absences,
  migration leaves NULL), the cached scan's reuse-without-a-tag-read test,
  the legacy-row re-read test, and the full scan's counter. The recorded CLI
  corpus and schema examples are re-recorded, because the payload gained a
  field.
- **A finished cover pass updates the list and the figure in place.**
  `_on_covers_complete` calls `_apply_cover_run`, which drops every album whose
  *every* folder produced `extracted`/`kept` (an album spanning several folders
  is resolved only when the last one is), accumulates those files in
  `_covered_files`, and calls `_refresh_charts`. The scan's own counts are left
  untouched — a sidecar is a folder cover, not embedded artwork, so the scan
  never changes because of it — and the figure reads them net of the adjustment
  through `_chart_report`, which rebuilds the `StatsReport` with
  `dataclasses.replace` rather than mutating the scan's report. A dry run never
  applies; `_update_artwork_gaps` resets both `_covered_files` and
  `_art_scanned` when a new scan measures the library, so the adjustment cannot
  outlive the counts it was derived from. History is kept in `_chart_history`
  so the redraw does not need the cache. Locked by four app tests (live pass
  drops the album and halves the figure's `no_art`, dry run changes neither,
  a partly-covered multi-folder album stays, and a rescan clears the
  adjustment).
- **The Artwork Coverage panel is a route to the album list.**
  `build_summary_figure` publishes the panel's axis on the figure as
  `artwork_axes` (a `setattr`, because `Figure` is not ours to extend), and
  `_update_charts` binds `button_press_event` on the new Tk canvas — binding
  before the canvas exists would lose the callback, since matplotlib stores
  them per canvas instance — then compares `event.inaxes` by identity and
  selects `_artwork_frame` in the notebook. A click elsewhere, or an event
  with no axis, does nothing; the panel's x-label only advertises the route
  when some file is actually missing a cover. Locked by two app tests (a click
  on the panel lands on "8. Artwork Gaps"; clicks on another panel or outside
  any axis stay on Charts) and by the chart tests that pin `artwork_axes` and
  the label.
- **The Charts tab's summary figure gains an Artwork Coverage panel**
  (`library_stats/ui/charts.py::_add_artwork_panel`), drawn from
  `StatsReport.missing_data["no_art"]` against `total_files` — the fact the
  F-E10 scan already measured — so it re-reads nothing. Two bars (with /
  without artwork) and a percentage label; an empty scan draws the
  explanatory panel instead of an empty axis, like the trend. The trend moves
  from the spanning `(2, 3, (5, 6))` slot to `(2, 3, 6)`, so the figure is six
  equal panels and the axis index locks in `test_charts.py` and `test_app.py`
  move with it.
- **The dashboard's Artwork Gaps view is its fifth dashboard tab and the one
  write it offers.** `library_stats/core/artwork_gaps.py` selects the albums
  from `CompletenessReport.album_results` (no second library walk),
  `AlbumCompleteness` gains the `folders` its files live in so an album label
  can be turned into a place to write, and `run_cover_extraction` writes one
  sidecar per folder through
  `audio_suite_shared.tag_helper_art.extract_artwork`/`write_artwork_sidecar` —
  the same functions the Artwork Extractor and `audiosuite artwork extract` use
  — with dry-run, keep/force semantics and its own run report
  (`library_stats_artwork_log.txt`). The pass runs on the app's worker thread
  and publishes through the existing `SimpleQueue`; `_poll_events` gained the
  `covers`/`covers_error` kinds and the scan-complete handler refreshes the
  listing. Locked on real FLACs by `library_stats/tests/test_artwork_gaps.py`
  (selection, folder routing, a byte-equal sidecar, dry run, keep/force, report
  text) and `library_stats/tests/test_app.py::TestArtworkGapsView` (listing,
  guard, rendered outcomes).
- **The Artwork Extractor is a driver-schedulable window over F-E10's read
  side.** `artwork_extractor/` adds `utils/cli_args.py` (the shared handshake
  plus the tool's own `--name`, `--force|--no-force` and
  `--recursive|--no-recursive` pairs, last spelling wins),
  `core/extract.py` (one run through
  `tag_helper_art.extract_artwork`/`write_artwork_sidecar` and
  `cue_generator.scan_audio_files(recursive=...)`, with the dry run deciding the
  keep/replace outcome without writing) and `app.py` (a `SuiteApp` whose worker
  thread publishes through a `SimpleQueue`). The manifest id is `artwork` with
  `cli_command=None` — `artwork extract` belongs to the shared group — and the
  utility orders shift by ten from Tag Editor (70) through Track Splitter (200)
  so the new tool sits second in the `tags` block and the block stays
  contiguous. `arg_builder`, the driver state, `DEPENDENCY_GRAPH`,
  `HANDSHAKE_TOOLS`, `EXPECTED_TOOLS`, the utilities window order, the
  README/docs/CLI-reference/deck count claims and the regenerated guide are
  updated in the same change.
- **F-E10's read side is one artwork module, and both directions share it.**
  `audio_suite_shared/tag_helper_art.py` gains `sniff_image_format` (JPEG/PNG
  magic bytes), `image_dimensions` (PNG IHDR, first JPEG SOF marker),
  `extract_artwork` (through `TagHandlerFactory`, never a second mutagen read)
  and `write_artwork_sidecar`. The extension and mime come from the bytes
  because containers do claim `image/jpeg` over PNG data; an unnamed format
  raises rather than being mislabelled, a name carrying a path is refused so a
  write cannot leave the album folder, and `force=False` returns `None` after
  leaving an existing file's bytes and mtime untouched.
  `audio_suite_shared/artwork_cli.py` registers the `artwork` group (`extract`,
  `report`) and publishes under tool id `artwork` — a suite utility like `cue`,
  with no manifest entry, window or card. Its `--json` output is the payload
  alone, so the per-file `[NO ART]`/`[KEPT]`/`[EXTRACTED]` lines are text-mode
  only; `build_payload` derives `succeeded`, so a kept sidecar counts as handled
  and no `succeeded` extra is passed. `cue_generator.scan_audio_files` gains
  `recursive` so the extractor reuses the suite's one audio scan (album folders
  in name order, tracks naturally ordered inside each) instead of declaring a
  second extension table. In `library_stats`, `_read_file_tags` gains
  `art_fields` (presence, then size and pixel size) and `collect_export_rows`
  passes it; the default CSV appends the four art columns after every earlier
  one, and `EXPORT_COLUMNS` admits them for `--export-columns`. An incremental
  cached scan still reports no art — the cache carries no picture — while the
  export columns re-read each file at export time.
- **F-E9 answers equality, not similarity, and keeps the two claims apart.**
  `duplicate_finder/core/exact.py` owns `file_sha256`, `pcm_sha256` (an FFmpeg
  decode to `s32le` at the source's own rate and channels, hashed from a scratch
  file in 1 MiB chunks so an hour-long track costs the same memory as a short
  one), `attach_hashes` and `build_exact_groups`, which unions records sharing
  either digest — `clustering.UnionFind` became public for that second caller
  rather than being copied. `ScanSettings.exact_mode` is validated at
  construction; `fingerprinting.build_properties_record` gives `only` a record
  with no fpcalc call; the cache schema moves to version 2 and
  `FingerprintCache._migrate` adds the two columns to an existing file in place
  (literal DDL, never interpolated SQL), keeping every row. A fingerprint row
  with no words is never trusted as cached — `only` writes properties rows — and
  `also` removes exact-covered members from the perceptual groups so one file is
  named and counted once. Registration: `--exact` on the CLI and the window
  handshake, `duplicate_exact_mode` in the driver state and card, the arg builder
  emits it, and the regenerated `cli_schema.json`/`tests/data/cli_payloads.json`
  carry the new payload keys.
- **The CUE Sheet Generator is a Master Driver batch step.** `arg_builder`
  emits the four-flag handshake for `cue_sheet`, `DEPENDENCY_GRAPH` carries it as
  a dependency-free leaf, and the handshake contract now drives its `parse()`;
  no `cli_command` was added, because the sheet is still `cue generate`'s
  builder. The window's auto-start follows `--start` rather than "the driver
  launched me", so Auto Start means the same thing here as in every other tool
  and an unchecked Auto Start is respected (D-19).

- **Folder CUE export is one shared builder with a window in front of it.**
  `audio_suite_shared/cue_generator.py` gains `scan_audio_files`, `folder_specs`
  and `build_folder_cue`; `cue_cli.cue_generate_cli` and the new `cue_sheet`
  package (`core/export.py`, `utils/cli_args.py`, `app.py`) both call them, so
  the folder scan, the `NN - Title` fallback, the per-format `FILE` token and the
  duplicate-number `ValueError` exist once. The manifest entry carries no
  `cli_command`: `cue generate` is registered by the shared `cue` group, so a
  per-tool command would duplicate that registration, and the reference's
  existing `### cue generate` section stays its documentation. Utility orders
  shift by ten from Music Format Converter (40) through Track Splitter (190) to
  keep `cue_sheet` at 30 inside the `convert` block; `HANDSHAKE_TOOLS`,
  `EXPECTED_TOOLS`, the utilities window order and the README / CLI-reference /
  deck count claims are updated in the same change.
- **`audio_suite_shared/tag_templates.py` — templates and copy-from-reference.**
  `TagTemplate` (name, canonical field map, source file) is stored in
  `audio_suite_config.json` under `tag_templates`; `parse_fields` resolves every
  name through `rule_for`, so `FIELD_RULES` stays the only field table and a
  template cannot name a key no handler writes. `apply_template` diffs every
  target through `TagFieldEngine` before anything is written, runs the apply
  inside one undo batch (reusing a caller's batch when one is already open), and
  reports a failed file as that file's result. `tag-edit --copy-from/--fields`
  is the CLI surface; the Tag Editor converts a template into `FieldEdit`s so the
  window's existing dry-run diff and undo path do the work. The same change fixes
  `TagFieldEngine.write_fields`, which recorded its undo snapshot only on the
  key-rule branch: a handler's editable-field write saves immediately, so an
  editable-only write persisted with no undo entry.
- **The Utilities tab's grouping is manifest data with two locks.**
  `ToolManifest` gains `group` (a `UTILITY_GROUPS` key) and
  `tool_plugin.utility_sections()` turns the registry's utility population into
  captioned sections, falling back to a trailing "Other Tools" section rather
  than dropping a card whose group is undeclared; plugins always take the last
  section. The grid places captions and cells from one item list, so a caption
  cannot drift out of step with the cards it introduces. `tests/test_tool_plugin.py`
  locks the manifest side — every first-party utility names a declared group,
  every declared group has cards, `order` values are contiguous blocks of ten
  and the names are alphabetical inside a block — and
  `tests/test_utilities_window.py` freezes the rendered order, the caption
  geometry and the plugin section's position. The README tool index and the
  docs index were regenerated from the new order.

### Changed

- **A container the Normalise stage cannot write is a skipped stage, not a
  failed file.** `process_file` asks `_normalise_skip_reason` before any stage
  work, records `Normalise: SKIPPED` with the reason, and runs the in-memory
  stages on `dataclasses.replace(config, normalise=False)` so Enhancement's
  output gain is not suppressed for a normalisation that will not happen. The
  dry run reports the same reason through `_preview_normalise`, so it cannot
  promise a write the live run skips. The progress line now shows a skip reason
  verbatim: `reason.lower()` had mangled every acronym and format name in it
  while the run report kept the original. Locked by
  `test_convert_and_pipeline.py::TestUnencodableContainerIsSkipped` and
  `TestRunPipeline::test_the_skip_line_keeps_the_reason_verbatim`.
- **The Normalise stage's encoder set covers integer PCM.** `.wav`/`.aiff`/`.aif`
  resolve through `audio_formats.ffmpeg_encoder_args` instead of a tuned
  `_FORMAT_CODEC` entry, and `_depth_args` re-pins the source's depth with
  `preserve_depth_params` before the encode, because FFmpeg's WAV/AIFF muxers
  write 16-bit PCM whatever came in. `NORMALISE_EXTENSIONS` and
  `normalise_format_display()` derive the refusal's format list, so a stale list
  cannot ship; `apply_static_gain` pins depth for any integer-PCM destination,
  which is what lets album mode inherit the fix. Locked on decoded files
  (`test_normalizer_core.py::TestPcmContainers`, the WAV album test, and
  `test_convert_and_pipeline.py::TestPcmNormaliseThroughThePipeline`).
- **The static-gain write has one implementation and two callers.**
  `apply_static_gain` was split out of `apply_album_gain` in
  `audio_normalizer/core/album.py`: the limiter chain, the tag rewrite, the
  snapshot and the depth pin stay in one place, and the Refinery's peak target
  is the second caller rather than a second applier.
  `audio_suite_shared.audio_formats.ffmpeg_encoder_args` (new) resolves a
  container's own encoder from `FORMAT_MATRIX`, so a peak run can write WAV/AIFF
  through the normaliser's codec set — which deliberately refuses those
  containers — without a hand-written second table; the opt-in
  `lossless_output` flag keeps album mode's refusal and encoders unchanged, and
  `preserve_depth_params` pins the source depth on the rewrite. Git had no
  branch here: the peak stage is a new field pair
  (`NormaliseParams.target_mode`, `target_peak_dbtp`) and a new stage branch, and
  `audio_refinery/tests/test_peak_normalise.py` decodes the written file to
  measure sample peak, true peak, full-scale sample share and crest factor.

- **The Enrich tab's grouping reuses the Utilities splitter, not a copy.**
  `tool_plugin.grouped_sections()` is the one implementation behind both tabs;
  `utility_sections()` and `enrich_sections()` are its two call sites, differing
  only in the `UTILITY_GROUPS` / `ENRICH_GROUPS` declarations they pass. The
  plugin-last and undeclared-group rules live in the shared function, so the
  tabs cannot disagree about them. `master_driver/ui/group_caption.py` holds the
  caption widget for the same reason: `GroupCaption` is a `tk.Label` (so the
  Utilities grid can never mistake a caption for a card), and both tabs import
  it. ENRICH keeps its dependency-vetted order inside each group — the
  renumbering into blocks of ten changes no run — and
  `master_driver/tests/test_enrich_tab.py` freezes the rendered order, the
  captions with their card runs, the LAUNCH button's position after the last
  group, and the caption dropped for a group that built no card.
  `tests/test_tool_plugin.py::TestEnrichGrouping` locks the manifest side,
  including that grouping did not reorder the run. The new `Changed in 2.5.0`
  notes took 2.5.0's count from 234 to 240, so `tests/data/changed_in_baseline.json`
  was re-recorded with `utilities/changed_in_budget.py --record` (1680 lines,
  28 versions); the budget gate passes at the new ceiling.

- **Tests: the reflow locks are relative to the first card's row.** Adding a
  caption row per group shifted every absolute row index, so the four reflow
  tests now derive their expected rows from the first card instead of assuming
  row 0 — the assertion they exist for (the pair behind an open card starts a
  fresh row) is unchanged.

- **The release-note lock names 2.6.0.** `tests/test_release_notes.py`
  re-baselines `BASE_COMMIT` to `be17c9d` (the commit `v2.5.0` points at) and
  `NOTE_MARKER` to `Changed in 2.6.0`, so the Utilities/Enrich grouping's six
  notes name the release that will carry them rather than the tagged one that
  does not (`PLAN_2026-11-08_enrich_card_grouping.md` D-08). The changed-in
  baseline was re-recorded with it: 2.6.0 holds 24 note lines of the 1,683.

- **The change history is categorised again, and the categories are a lock.**
  The five sections from 2.4.1 forward - `[Unreleased]`, 2.5.0, 2.4.3, 2.4.2
  and 2.4.1 - had been promoted as flat bullet lists: `promote_changelog`
  copies the `[Unreleased]` body verbatim and nothing required a category, so
  70 bullets (20 user-facing, 50 technical) reached the files without one. They
  are now grouped under `### Added`/`### Changed`/`### Removed`/`### Fixed` by
  an explicit per-bullet map, with the bullet text byte-identical before and
  after (206 and 133 bullet texts compared, only whole blocks moved); the
  category is decided by the bold lead-in, the rule the audience lock already
  uses. `tests/test_changelog_format.py::TestChangelogCategories` closes the
  gap: a section with bullets must carry a category, every bullet must sit
  under one, the six Keep a Changelog names are the only legal headings, no
  category may be empty, an empty section must be `[Unreleased]`, and a
  non-vacuity floor plus a proof-it-fails case keep the scan honest. The
  mapping rule is in `AGENTS.md` (*Change History Follows Its Audience*),
  `documentation/docs/release.md` and both file headers; the changed-in
  baseline was re-recorded with it (2.6.0 now holds 25 note lines). The four
  release pages whose bodies had gone flat - 2.4.1, 2.4.2, 2.4.3 and 2.5.0 -
  were then republished from the grouped sections and read back equal from the
  API; the eight pages from 2.4.0 back already matched, so the check measured
  the drift instead of assuming it (`PLAN_2026-11-08_changelog_categories.md`
  D-07).

## [2.5.0] - 2026-11-08

### Added

- **The suite finds its own files from one root.** It was derived nine times -
  `Path(__file__).parent.parent` in the config and logging modules,
  `parents[2]` in the plugin loader and the Fingerprinter,
  `dirname(__file__)/..` twice in the Master Driver - and the Help button did
  not derive it at all: `open_help` walked up from `Path.cwd()` until a folder
  was named `AudioSuite-Pro`, so a renamed checkout, a shortcut started
  elsewhere or any packaged build reported "Help File Not Found" while the
  guide sat exactly where it had been installed. `suite_paths.suite_root()`
  now answers for an `AUDIOSUITE_ROOT` override, a one-file bundle's
  `_MEIPASS`, a frozen executable's directory, or the source checkout, and it
  never reads the working directory. `discid.dll` and the committed
  `fpcalc.exe` are located through it too, and the reuse lock fails on a
  module that goes back to matching a directory name.

- **One FFmpeg resolver for the suite.** `audio_suite_shared/ffmpeg.py` now
  owns the binary lookup: `FFMPEG_PATH`/`FFPROBE_PATH` for callers that need
  an argv[0], `find_ffmpeg()`/`find_ffprobe()` answering None so a caller that
  can degrade asks a question instead of parsing the bare-name sentinel, and
  `require_ffmpeg()`/`require_ffprobe()` raising `AudioMissingDependencyError`
  with a `dependency` context. The resolver moved out of the
  Audio Normalizer's package, which three tools imported from, and replaced the
  four hand-rolled lookups in the Audio Enhancer, Audio Refinery, shared
  analysis loader and the refiner's test helper - including the one that
  resolved a path and then handed the wrapper the literal `"ffmpeg"`. The
  reuse lock's allowlist shrinks to that single module, so a fifth copy
  cannot appear quietly, and `audio_suite_shared/tests/test_ffmpeg.py` (moved
  with the resolver) keeps the three discovery sources, the executable-file
  gate and the patch-leak lock, plus new FFprobe coverage.

- **One implementation per capability, and a lock that keeps it that way.**
  `tests/test_shared_code_reuse.py` reads the shipped runtime and fails when a
  module declares its own audio-extension list, looks the FFmpeg binary up via
  `shutil.which` instead of importing `FFMPEG_PATH`, or writes
  `audio_suite_config.json` itself. Today's legitimate subsets are frozen in
  the lock's allowlist with a reason each, so the set cannot grow while the
  remaining FFmpeg lookups are converged; the detectors are self-checked so a
  broken scan fails instead of passing vacuously. The filename character set is
  now declared once in `InputValidator` and imported by the Track Splitter, the
  CUE splitter and the Audio Joiner, and `validate_filename` rejects only what
  the filesystem actually refuses instead of an ASCII allowlist that called
  legal names unsafe. The rule itself is recorded in `AGENTS.md` under *Shared
  Implementations First*, with the table of where each capability lives.

- **The Track Splitter's engine is a pure parser beside one FFmpeg call.**
  `track_splitter/core/detector.py` splits into `detect_gaps` (one
  `silencedetect` run through `run_secure_subprocess`) and `parse_gaps`, a pure
  parser over the filter's report, so the boundary arithmetic is tested without
  spawning FFmpeg; `plan_tracks` in `core/models.py` is pure as well. The locks
  measure decoded audio: a tone/gap/tone fixture is split, the written tracks are
  decoded, and the test asserts the per-track head is the tone and the tail is
  the silence it should have cut, that the durations sum to the source, and that
  the written CUE re-parses to the plan's offsets within one CD frame (13 ms) -
  the format's own quantisation, not a tolerance chosen to pass.

- **Guide figures: one capture step, one renderer block, two locks.** A guide can
  embed `![caption](images/x.png)`. `utilities/build_user_guides.py` renders it
  at 6 in with the caption centred beneath, resolves the reference against the
  guide source's own folder (refusing a drive letter or `..`), and `--check` now
  compares the embedded `word/media/` entries as well as `word/document.xml`, so
  a re-captured screenshot that was not re-rendered is reported instead of
  surfacing as unexplained container drift. `utilities/capture_guide_shots.py`
  is the only writer of those PNGs: it builds the real tool window, fills it
  through the tool's own `_update_progress_ui`/`_update_ui_on_complete` with the
  sample run declared for that tool (`SAMPLE_RUNS`: the per-file status
  vocabulary, worker-slot text and counters its own processor publishes, so no
  Processing figure shows another tool's run, and a tool that declares no run
  fails the capture rather than inheriting one), answers the shared config in
  memory (palette, theme,
  typography, geometry, last directory), neutralises `sys.argv` and the What's
  New panel, and photographs the **decorated** window the tool really shows, at a
  size pinned per tool. The origin is calibrated rather than computed: a
  decorated window's requested position is never its painted one, and a
  requested `+120+120` paints lower and further right once the frame offset is
  counted. A 40 px marker block at the client's top-left is
  located in a screen grab and supplies the origin, and a window that still lands
  past the screen edge is corrected by the measured delta and re-calibrated - which
  is how the 1007 px Fingerprinter window fits above the taskbar. The declared
  size is load-bearing too: the shared run-controls panel positions part of itself
  with `place()`, so no request/extent walk can see the controls a 776 px window
  clips. The process also asks to be DPI aware before Tk starts, because a
  DPI-unaware Tk reports logical sizes while `ImageGrab` copies physical pixels:
  on a 125% display every figure was silently cropped to the window's top 80%,
  which emptied the band where the BPM Setup tab's bottom-docked start button
  sits. Each plan's window is now requested at `dpi/96` times its pinned size and
  the grab is scaled back to the pinned size, so the layout is the 100% one at
  any scaling. The capture still refuses a blank frame and a rectangle that runs
  off-screen. A tool's figures are its notebook's tabs, enumerated at
  runtime (``notebook``, or the hand-built windows' ``_notebook``); a tab the tool
  disables until a disc is present is enabled for its own figure, and a
  single-pane window is captured as ``window.png``. Each capture writes a sidecar
  with the PNG's SHA-256. `tests/test_docs_formats.py` admits `.png` deliberately, and
  `tests/test_user_guide_hygiene.py::TestGuideScreenshots` holds every committed
  PNG to its sidecar and to the guide that shows it, with a tampered copy and an
  unreferenced copy proving the lock fails rather than passing vacuously.

- **Exact-trim locks and the second write path (F-E3).** The engine is
  `audio_refinery/core/trim.py` — `resolve_range`, `slice_segment`, `copy_trim`,
  the two message builders and `check_copy_mode` — locked by
  `audio_refinery/tests/test_trim.py`, the mirrored name the plan's
  `test_exact_trim.py` could not keep without moving the frozen naming allowlist.
  The re-encode lock compares the sliced PCM with the source's own samples at the
  same offset; the copy lock measures the written file with `ffprobe` and decodes
  it again, so a copy that began at the wrong offset fails on the audio rather
  than on a flag. `process_file` gained a second write path for copy mode,
  extracted to `_run_exact_copy_trim` because the inline version pushed it past
  the 110-statement lint ceiling, and an `AudioConfigurationError` now reaches the
  user as its own message instead of `user_message_for`'s generic "A configuration
  error occurred". The driver's argument builder emits the exact-trim flags only
  when the mode is exact, so a silence-trim run's argument list is byte-identical
  to before, and the panel is re-synced after a CLI or preset load so a driven
  launch cannot display silence beside a range trim.

### Changed

- **The hand-built-path rule covers every binary the suite ships.** It named
  only `ffmpeg` and `ffprobe`, so a module could join its own path to
  `fpcalc.exe` or `discid.dll` and pass the sweep that catches exactly that
  shape one binary over. `BINARY_FILE_NAMES` gains `fpcalc`, `fpcalc.exe` and
  `discid.dll`; the two sites that legitimately name a shipped copy carry a
  reason instead of a workaround - the Fingerprinter's committed
  `fpcalc.exe` (its last resort after the shared search) and `CD_Ripper.pyw`'s
  `discid.dll` (`ctypes` needs a DLL path, which `search_binary`, answering
  executables by name, cannot supply).

- **The reuse lock reads the launchers, and the launchers lost their third
  dialog copy.** The sweep walked `*.py`, so all 31 `.pyw` launchers were
  outside every rule - as they are outside ruff, mypy and bandit, which take
  `*.py` only. It now walks `*.pyw` too, and a new rule fails on a module that
  builds a Tk root, hides it and calls `showerror`, which is how three copies
  of the launcher error dialog had accumulated. `File_Reorganizer.pyw` and
  `Tag_Field_Updater.pyw` call
  `audio_suite_shared.launch_failure.show_error_dialog` instead: it destroys
  the root it created, returns the exception when Tk itself fails so the
  caller can log the traceback, and leaves the original failure reportable.
  The existing launcher behaviour lock (dialog failure logged with a
  traceback, working dialog silent) is unchanged and still passes.

- **The other packaged binary uses the shared search, and the third reuse rule
  closed the gap that let a dead lookup survive.** `audio_suite_shared`'s
  resolver now exposes `search_binary(name)`, and the Fingerprinter's
  `resolve_fpcalc` calls it instead of asking `PATH` itself: the precedence
  (explicit path, `FPCALC`, then the search, then the committed
  `fpcalc.exe`) is unchanged, but a one-file build now finds the copy
  unpacked into `sys._MEIPASS` rather than the one beside the checkout.
  FFmpeg's own `C:\ffmpeg\bin` became a parameter, so it can never answer for
  a binary that is not FFmpeg. The ReplayGain Analyzer's
  `get_resource_path` — a bundle-aware helper whose last caller converged on
  D-39 — is gone, with the test that asserted it returned a string, and the
  reuse lock now fails on any shipped module outside the resolver that reads
  `sys._MEIPASS`.

- **The reuse lock sees the second way a module can pick FFmpeg.** It only
  recognised `shutil.which("ffmpeg")`, so the ReplayGain Analyzer's
  `get_resource_path("ffmpeg.exe")` plus `os.path.exists` passed the sweep that
  found every other copy. `_joins_a_binary_path` now flags a spelled-out
  binary name handed to a path builder - `os.path.join`, `Path`, a
  `get_resource_path`-style helper, `exists`/`isfile` - including the `Path /`
  division form, while deliberately leaving `run_secure_subprocess("ffmpeg",
  args)` alone: naming the binary the wrapper runs is not a lookup. The
  self-check drives the exact shape that slipped through, so the lock cannot
  pass by only knowing the form it already caught.

- **The ReplayGain Analyzer runs the shared FFmpeg.** Its
  `core/ffmpeg_metrics.py` had the last hand-rolled lookup in the tree: a
  Windows-only `ffmpeg.exe` beside `core/`, the bare name everywhere else. It
  now returns `FFMPEG_PATH`, and the frozen-bundle directory that branch was
  really for (`sys._MEIPASS`) joined the shared search order instead, so a
  one-file build finds its bundled binary and every other tool gains the
  source. The platform matrix loses that branch - it no longer exists - and
  drops from 33 rows to 32.

- **`AppState.__init__` grew past ruff's statement budget (PLR0915, 116 > 110),**
  so the three tools that own option variables (Track Splitter, ASX extractor,
  restoration) moved into `_init_tool_option_vars`; behaviour is unchanged and
  nothing was suppressed.

- **Album-mode locks, and the 2.5.0 note window (F-E1).** The plan named its
  Refinery lock `test_album_mode.py`, which `tests/test_test_file_naming.py` would
  reject against its frozen allowlist; the locks therefore live in
  `audio_normalizer/tests/test_album.py` (the engine),
  `audio_refinery/tests/test_pipeline.py` (the stage, mirroring `core/pipeline.py`)
  and `audio_refinery/tests/test_file_processor.py` (the run-level pre-pass),
  mirroring the arbitration 2.4.2 D-8 recorded. `tests/test_release_notes.py` is
  re-baselined to the 2.4.3 release commit with the `Changed in 2.5.0` marker, and
  `tests/data/changed_in_baseline.json` records the window's note ceiling.

### Fixed

- **The plan no longer writes leading or trailing silence as a track.** A file
  that opens with room tone produced a first track of pure silence; the plan now
  clips to the first and last interior gap and refuses a wholly silent source
  with `AudioConfigValueError`. `SplitOutcome.discarded_ms` carries the
  difference into the run report.

## [2.4.3] - 2026-11-06

### Added

- **The per-file change notes have a recorded ceiling (WP-10 C-I2).** Every
  changed code file carries a `Changed in <version>:` note, and with the cleanup
  deferred that prose grew one line per change with nothing measuring it.
  `utilities/changed_in_budget.py` counts the notes and compares them with
  `tests/data/changed_in_baseline.json`: a version over its recorded count
  fails, and so does a version carrying notes with no recorded ceiling, so a
  release window starts from a number rather than an implied infinity.
  `--record` writes today's counts exactly, so recording still refuses the next
  line of growth. It runs in the `compile` CI job, which installs nothing.

- **The suite publishes a per-package coverage table (WP-10 C-I9).** The
  coverage verdict is a single number, so nothing said where the cold code was.
  `utilities/coverage_table.py` reads the JSON report the suite already writes,
  groups each file under its top-level package, sorts the coldest first, and
  renders a Markdown table whose total row is summed from the groups; the
  `test` job uploads it as the `coverage-table` artefact. It is not a gate - no
  threshold, and it exits `2` only when a payload cannot produce a table, so a
  missing or malformed report can never publish an empty table that reads like
  a healthy one.

- **The package-data declaration is checked against the package and the wheel
  in both directions (WP-10 C-I6a).** The wheel test hard-coded two file names,
  so a declaration naming a file that had since been renamed would ship nothing
  while every test stayed green, and a data file added to the package root
  without a declaration would never reach an install. The new lock reads
  `[tool.setuptools.package-data]`, expands each pattern against the package
  root (`fnmatch`, so a glob is not misread as a literal), fails on a stale
  entry as well as on an undeclared data file, and builds one wheel to prove
  the resolved names really ship. Subpackages are out of scope and say so: a
  data file there needs its own declaration key.

- **A suggestions list holds the ideas that are not in a plan.**
  `PLAN_suggestions.md` records the follow-ups the WP-10 tail raised (`S-1`..
  `S-5`, all from the wheel build's measurements): a declared-vs-shipped
  `package-data` check, a consumer type-checked against the installed wheel, a
  documented `typing_consumer/`, an sdist assertion, and an "assert the build's
  exclusions from the outcome" lock. Each row names the commit that produced it,
  the failure class it closes, its cost and what would own it if promoted; an
  entry is promoted or dropped explicitly and never deleted. The `2.4.3` plan
  points at the file so it is discoverable, and it adds no gate and no
  file-list entry.

- **`audio_suite_shared` ships a PEP 561 marker (WP-10 C-I6).** `py.typed` is
  declared in `[tool.setuptools.package-data]`, and `tests/test_py_typed.py`
  builds a wheel from a staging copy of the packaging inputs, asserts the file
  is inside it, and reads the shipped `cli_schema.json` back out byte for byte,
  so a wheel install no longer looks like an untyped package that a downstream
  checker skips and treats as `Any`. The
  declaration states intent rather than mechanism: setuptools already copies
  `py.typed` on its own (measured - a build with the entry removed still
  carried it), and the build test is what fails if the marker stops shipping.
  A consumer fixture outside `tests/` (`typing_consumer/consumer.py`)
  asserts the public signatures with `assert_type`, which the bare `mypy .`
  gate checks; its negative control in `tests/test_py_typed.py` mutates one
  assertion and requires mypy to reject it, so the lock cannot pass with `Any`
  standing in for the annotations. `py.typed` joins the release-note lock's
  declared exception categories: the marker has no comment syntax.

- **The run-report contract is a rule with an artefact lock.** `AGENTS.md` gains
  *Run Reports vs Program Logs* — which file View Log opens, the report's shape
  and location, why `_log_path` is empty until a run names its report, and that
  a program log is never the target — plus three bug-hunt rules drawn from the
  same defect: read the working sibling before designing a fix, a fallback that
  silences a symptom is not a fix, and a test that passes on the unfixed tree
  locks nothing. `tests/test_suite_app_contract.py` now drives each shell
  adopter's completion and reads the report back from disk, so a tool that only
  assigns `_log_path` fails instead of passing.

- **One batch-window shell.** `audio_suite_shared/suite_app.py` adds
  `SuiteApp`, which composes the window every batch transformer built by hand:
  the Help bar, the notebook, the shared Processing tab
  (`ui_common.build_processing_tab`, worker grid included) and Results tab
  (`build_results_tab`), and the progress/complete/error handlers, all obeying
  the callback contract. A tool supplies its identity (`title`, `window_key`,
  `program_name`, `guide_name`, `completion_text`), its worker slots and
  `_build_setup_tab(parent)`; it overrides a payload handler only where the
  payload is its own and calls `super()` for the shell's tail.
  `music_format_converter` is the first adopter: its own `_build_ui`, Help bar,
  notebook, three tab frames, Processing/Results wiring and its
  `_open_log`/`_open_output_folder`/`_on_error` copies and its now-unreferenced
  `ui/processing_tab.py`/`ui/results_tab.py` wrappers are gone (the shared
  builders render those tabs, so the wrappers lost every importer), while its
  report, presets, CLI handling, validation and run note are unchanged.
  `tests/test_suite_app_contract.py` builds each adopter's real window and
  locks the declared tabs, the shared Processing/Results widgets, the
  Help/View Log/Open Folder wiring (invoked, not read from `cget("command")`),
  the Mode/Auto Start/Auto End controls, the single title and the identity the
  shell receives; its `MIGRATED` table is frozen and a tool that reintroduces
  its own `_build_ui` fails it.

### Changed

- **Complexity ceiling adopted and the four worst functions restructured (WP-9
  §3.3).** `PLR0912`/`PLR0915` are selected with limits set just above the
  post-restructure maxima (37 branches, 110 statements), so a new function
  larger than today's worst fails review while the restructured four sit far
  below it. `_collect_tags_to_preserve` is now a per-container dispatcher over
  four collectors (the ID3 one shared by MP3 and WAV/AIFF/DSF);
  `audio_refinery::_apply_preset` copies preset keys from five declarative
  tables; `library_stats/cli.py::stats` is split into cache selection,
  scan/history execution and report rendering with its JSON schema and output
  order unchanged; and `asx_stub::parse_stub_bytes` accumulates one payload per
  metadata group, preserving the PARAM validation order. The restructure also
  fixed the scripted-edit trap that dropped `stats`' click decorators: the AST
  span of a decorated function begins at its first decorator, so a replacement
  must re-emit that block.

- **`library_cache` split into three modules (WP-9 #5, the last of the five).**
  1,038 lines are now 237 plus `cache_schema` (DDL, schema version, the path
  normalisers, every scope SQL string and the two connection hooks),
  `cache_store` (file rows, scope selection, aggregate queries and the key/
  decade classifiers) and `cache_prune` (whole-cache clearing and the
  completeness trend). The store and prune halves are mixins, so bodies are
  byte-identical; `LibraryCache._connect` calls the schema helpers under the
  same lock in the same order. All moved SQL names stay re-exported because the
  cache tests import them from the old path — no test or patch target changed.

- **The fingerprinter's `file_processor` split into three modules (WP-9 #4).**
  1,232 lines are now 673 plus `fingerprint_messages` (the status formatters and
  `_MESSAGE_STATUSES`), `fingerprint_tags` (the single tag-write tail) and
  `fingerprint_phases` (the album phase and the ISRC submission pair), arranged
  as a DAG so the album phase can use the tag-write tail without a cycle.
  Bodies are byte-identical and all twelve names stay re-exported. Three patch
  targets followed their call sites, and the two source locks now scan all four
  modules — the same assertions, applied to the whole pipeline.

- **`batch_undo` split into three modules (WP-9 #3).** The 1,264-line module is
  now 472 lines plus `undo_schema` (the DDL string, the `auto_vacuum` flag and
  the delete-payload migration), `undo_records` (the three record types, batch
  lifecycle, record writing and pruning) and `undo_revert` (the four revert
  paths). The schema helpers became module functions taking a connection; the
  record and revert halves are mixins, so every remaining body is byte-identical
  and `BatchUndoLog._connect` calls the helpers under the same lock in the same
  order. The thread-local API and snapshot functions never moved, so none of the
  28 test patch targets changed; moved names are re-exported and added to
  `tests/test_public_api_paths.py`.

- **`file_processor_base` split into four modules (WP-9 #2).** The 1,132-line
  module kept a 790-line class holding discovery, two executor loops, the
  in-place DSP batch and the reporting helpers. Each group is now a mixin in its
  own module — `file_discovery`, `parallel_pool`, `inplace_workflow`,
  `reporting` — cut by AST line range with decorators included, so every method
  body is byte-identical and no call site changed; `BaseFileProcessor` composes
  the four and keeps `__init__`, `process_batch` and `run_analysis_workflow`
  (314 lines). Each mixin declares the host attributes it reads, which is what
  keeps bare `mypy .` strict-clean. Six test patch targets followed the code
  (`cleanup_expired_resources` to `reporting`; `ProcessPoolExecutor`,
  `as_completed`, `WORKER_TIMEOUT_SECS`, `retry_with_backoff` to
  `parallel_pool`; `record_audio_overwrite_snapshot` and `get_active_batch_id`
  to `inplace_workflow`; `os.scandir` to `file_discovery`), with no assertion
  changed, and `tests/test_public_api_paths.py` now freezes the
  `file_processor_base` facade too.

- **`ui_common` split into four modules (WP-9 #1).** `audio_suite_shared.ui_common`
  (1,363 lines) now holds `BaseSetupFrame`, `AnalysisSetupFrame`,
  `cap_typed_workers` and `install_optional_dependency`; the Results/Processing
  tab builders moved to `ui_tabs`, the row builders to `ui_rows`, `show_message`
  and its three section builders to `ui_dialogs`, and the preset helpers to
  `ui_presets`. Every moved name is re-exported from `ui_common` in the
  redundant-alias form, so the 200-odd existing importers are unchanged, and
  `tests/test_public_api_paths.py` freezes the old paths and asserts each facade
  name *is* the new module's object (a copy would drift). Three test patch
  targets followed the code they patch (`ui_tabs.run_secure_subprocess`,
  `ui_dialogs._log`); no assertion changed. API docs gained the four modules.

- **`library_stats` adopts the shell (WP-8 order #3).** `LibraryStatsApp` now
  extends `SuiteApp`: the toolbar, status bar and hand-built four-tab notebook
  are gone, the shell supplies Help, Setup/Processing/Results and both callback
  tails, and the dashboard's four tabs arrive through a `_tab_specs` override
  (the shell documents that extension point). The Cache checkbox and Refresh
  button folded into the strip's Mode — Incremental / Full / Direct — because
  they were two controls for one decision; `_use_cache` and `_refresh_cache` are
  derived from it, and `--incremental`/`--refresh` seed it. The scan worker now
  posts `(kind, payload)` on a `queue.SimpleQueue` drained by a Tk-thread poller
  instead of calling `root.after` from the worker (the AGENTS.md D136 class), and
  a finished scan writes `library_stats_scan_log.txt` through
  `_begin_run`/`_write_run_log`. The contract test is parametrised over three
  adopters and asserts each one's completed run leaves a report on disk.

- **One implementation of the "no log yet" branch, and the checklist names it.**
  `mood_analysis_batch_tagger` kept its own copy of the View Log branch (its own
  dialog title, its own wording) beside `ui_helpers.open_log_file`, so the one
  GUI tool outside the shared handler could drift unnoticed; `_on_open_log` now
  delegates, and its two tests patch the shared helper's namespace.
  `tests/test_log_button_contract.py` scans first-party Python and fails if the
  message appears anywhere but `audio_suite_shared/ui_helpers.py`.
  *Registering a New Tool* gains item 12: write the run report, name it in
  `_log_path` when a run starts, and lock it with a test that reads the file.

- **The reorganiser adopts the shell, and its scan thread stops touching Tk.**
  `file_reorganizer/app.py` is now a `SuiteApp` adopter: the single-pane
  composer is gone, the Setup tab carries the run-controls strip, presets,
  destination, action and pattern editors, and the Processing/Results tabs come
  from `ui_common`. Its engine progress callback ran on the scan thread and
  called `root.after` from there — the `threading.Thread` + `after` defect class
  recorded in AGENTS.md (D136, which raises `main thread is not in main loop` on
  3.14) — so workers now post `_RunEvent`s to a `queue.SimpleQueue` and a
  Tk-thread poller drains them; the tests assert a worker never calls
  `root.after`. The Dry Run checkbox became the strip's Mode, with `dry_run`
  derived from it in one direction only and the legacy `dry_run` preset key
  still honoured, and the driver's `--live`/`--start`/`--end` flags — parsed
  but previously dropped — now reach the panel. The shared contract test gains
  the second adopter plus a per-tool process-edge stub table (`_STUB_EDGES`).

### Removed

- **The conversion re-export shim and two ignored `config_path` parameters are
  gone (WP-10 C-I7).** `audio_refinery/core/convert.py` re-exported
  `audio_suite_shared.audio_conversion` for backward compatibility, and
  `pipeline.py` was its only importer; the shim and its two-test lock
  (`TestConvertReExports`) are deleted together, and the pipeline imports the
  helpers from their canonical module. `tempo_analyzer.utils.config`
  (`load_scheme`/`save_scheme`) and
  `mood_analysis_batch_tagger.utils.config` (`load_run_mode`/`save_run_mode`)
  accepted a `config_path` argument they never read, so a caller could pass one
  path and have the shared suite config written instead; both signatures are
  now free of it, with every call site updated.

### Fixed

- **The reorganiser writes a run report; View Log never opens the debug log.**
  `file_reorganizer/app.py` now builds the suite's report shape —
  `FILE REORGANIZER REPORT`, `Mode: DRY RUN|LIVE UPDATE`, the run's settings, a
  60-`=` rule, the per-file lines and a `SUMMARY:` block with the counters and
  `Time: MM:SS` — into `<source>/reorganizer_{dry_run,sync}_log.txt`, and sets
  `_log_path` when a run starts. That is the convention BPM Analyzer and
  `AnalysisAppBase`/`ToolAppBase` follow, where the path is empty until the run
  names its report; the per-program log stays diagnostic. `SuiteApp` therefore
  keeps `_log_path` empty instead of seeding the debug log, and
  `logging_setup.program_log_path` is not introduced. `TestRunReport` reads the
  written file (header, per-file lines, summary), so a writer that sets fields
  without serialising them fails.

- **A refused launch explains itself (D-22).** `audio_suite_shared.launch_failure`
  now records why a launcher exited 1, keyed by the launcher's script name — the
  one name the tool and the driver both hold, so no tool must learn a manifest
  id. `parse_cli_args` captures the parse-time stderr, logs it beside the exit
  code and records it; `BatchOrchestrator` clears the record before each step,
  so a stale reason cannot explain a later failure; and
  `module_runner._failure_message` quotes it under the exit code. Locks:
  `tests/test_launch_failure.py`, `tests/test_launcher.py`
  (`TestRefusedLaunchIsExplained`, which runs the real `library_stats` parser)
  and `test_runner.py::TestRunModulesProgress`.

## [2.4.2] - 2026-11-04

### Changed

- **One tag layer.** `audio_suite_shared/tag_field_engine.py` is the
  suite's single field table — `FieldRule` + `FIELD_RULES` (the nine
  editable fields, plus the five key rules for the `TXXX`/Vorbis/
  MP4-freeform genre keys and `TCON`/`GENRE`/`©gen`/`Genre`) — and
  `TagFieldEngine`, whose `read_fields`, `diff`, `raw_updates`,
  `write_fields(dry_run)`, `delete_fields` and `has_tags` save once per
  file. `tag_helper_mp3`/`vorbis`/`mp4`/`apev2` gained `convention` and
  `read_field_key`/`set_field_key`, so container knowledge stays with the
  handler that owns it. `tag_field_updater` is a consumer:
  `mapping_engine.TAG_MAPPINGS` and the eight `process_*_file` rules
  collapse to `SLASH_FIELDS` and one `process_file`, and `tag_editor`'s
  cross-tool import became `split_slash_genre`. The mapping rules are
  locked by `tests/test_tag_equality_across_tools.py` (the same edit
  through both tools on `.mp3`/`.flac`/`.m4a`/`.wav`, compared decoded
  and atom by atom), by
  `tag_field_updater/tests/test_transformation_rules.py` (the dry-run
  gate, measured on disk) and by `metadata_scrubber`'s raw-frame lock.
  The per-format mock suites were deleted with the per-format rules they
  tested; `.wma` is refused, a user-visible change recorded in
  `CHANGELOG.md`.

- **One measurement path.** `audio_suite_shared/audio_probe.py` now owns the
  suite's FFmpeg measurement — `probe_stream`, `measure_levels`,
  `measure_loudness`, `measure_album_loudness` and `decoded_duration` — with the
  decode policy in one place: every call goes through the secure subprocess
  wrapper, `ffprobe` describes the stream, `ffmpeg -f null -` decodes it, no
  pydub sits in the path, and a non-finite reading is reported as absent rather
  than as a plausible `0.0`. ReplayGain's `ffmpeg_metrics.get_metrics` and
  `measure_album_loudness` are now thin adapters that keep their return shapes
  and failure contract. `replaygain_analyzer/tests/_legacy_metrics.py` freezes
  the 2.4.1 implementation and `test_ffmpeg_metrics.py` measures nine files
  twice — generated tones, three CC0 recordings and one read-only `.ape` —
  asserting agreement within 0.05 dB loudness, 0.05 dB peak and 1 ms duration,
  with the album rule locked the same way;
  `tests/test_loudness_agreement.py` holds the cross-tool criterion that
  `ebur128` and `loudnorm` agree within 0.1 dB on the same file. Thirteen mocks
  that patched ReplayGain's `run_secure_subprocess` were retargeted to the
  probe, because that seam moved with the implementation.

- **One loudnorm parser.** The Audio Normalizer's analysis pass now runs
  through the same probe: `audio_normalizer/core/loudness.measure` maps
  `loudnorm_inputs` onto its published five-key dict (same keys, same `-70.0`
  floor for a silent file) and `parse_output_true_peak` delegates to
  `achieved_true_peak`. The probe gained `loudnorm_inputs` — the raw input
  figures with absence reported as `None`, which is what the normaliser's
  second pass needs — and now reads `target_offset` as well, since dropping it
  would have silently removed `offset=` from the filtergraph.
  `audio_normalizer/tests/_legacy_loudness.py` freezes the 2.4.2 implementation
  and `test_normalizer_core.py` measures two tone levels, digital silence, two
  CC0 recordings and one read-only `.ape` twice, requiring the same values
  within 0.01 dB; a one-digit change to the silence floor fails that lock. Three
  mocks that patched the normaliser's `run_secure_subprocess` were retargeted to
  the probe, because that seam moved with the implementation.

## [2.4.1] - 2026-11-04

### Added

- **One driver handshake.** `audio_suite_shared/cli_helpers.py` now owns the
  grammar every child tool reads the Master Driver's argv with: a frozen
  `DriverHandshake`, one `scan_value_options` scanner, one
  `parse_driver_handshake` reader and one `looks_like_driver_argv`;
  `BaseCLIArgs` gains `apply_handshake` and `parse_driver_handshake`, and
  `apply_str_options` writes a scanned option table onto an args record. The
  nine tools that each carried a private copy (`cd_ripper`,
  `file_reorganizer`, `library_stats`, `spectral_viewer`, `album_art_sync`,
  `duplicate_finder`, `restoration`, `tag_editor`, `tag_field_updater`) now
  delegate. `looks_like_driver_argv` requires a mode flag plus an
  orchestration token, so a bare `--dry` is no longer read as a handshake.
  `tests/test_driver_handshake_contract.py` covers the first-party registry
  exactly, round-trips the real `arg_builder` argv through nine real parsers,
  runs two real `.pyw` launchers, and locks the finding that four builders
  launched no mode flag at all — fixed in the same release: every utility
  builder now emits the mode and the pair, except the ASX Extractor, whose
  argv carries it as the label its own dropdown displays.

- **One format capability matrix.** `audio_suite_shared/audio_formats.py`
  now holds a frozen `FormatCapability` row per container in
  `FORMAT_MATRIX`, and `SUPPORTED_EXTENSIONS`, `READ_ONLY_EXTENSIONS`,
  `LOSSLESS_EXTENSIONS`, `COMPRESSED_EXTENSIONS`, `PYDUB_FORMAT` and
  `_DEPTH_CODECS` are projections of it; the converter's
  `LOSSY_FORMATS`/`LOSSLESS_FORMATS`/`ALL_FORMATS`/
  `UNSUPPORTED_OUTPUT_FORMATS`/`OUTPUT_EXTENSIONS` derive from the same
  table through `CODEC_TO_EXTENSION`. ALAC is classified by
  `LOSSLESS_CODECS`, because it is a lossless codec in a lossy-capable
  container.

- **A release cut now tags the version and publishes its GitHub release page.**
  `utilities/release.py` re-run on a clean tree whose `HEAD` declares the
  version creates the annotated tag, pushes it and creates the release from the
  `CHANGELOG.md` section; `--backfill-releases` publishes the tags that already
  exist, `--no-publish` opts out and `--offline` stops at the local tag. 2.3.1
  shipped with no tag at all, and no release in this repository had ever had a
  Releases-page entry, because that step lived only in the release checklist.
  The process is also described in the docs site for the first time - nothing
  under `documentation/` had ever mentioned it.

### Changed

- **Broad catches are a triaged baseline.** Ruff's `BLE` rules are enabled, with
  test trees the only `per-file-ignores` exemption. The rule flagged 55
  production handlers that swallowed a failure with no traceback anywhere: five
  now name the exceptions their call actually raises (`source_bit_depth` in
  `audio_formats`, the mutagen source read in `audio_normalizer`, the stream
  info read in `duplicate_finder`, the AccurateRip payload parse, and the
  run-mode preference save) and the other fifty name the boundary they are.
  `tests/test_ble_baseline.py` fails if the rule is unselected, if an exemption
  ever matches a production path, or if an annotation loses its reason. Three
  fault-injection locks prove outcomes rather than handler shape: a failed
  in-place write is that file's error and the batch continues, a refused tag
  write leaves no undo snapshot, and a narrowed tuple no longer swallows an
  unexpected exception.

- **The tag-handler factory is a leaf module.** `TagHandlerFactory`
  moved out of `tag_helper_base` into
  `audio_suite_shared/tag_handler_factory.py`, which imports its six
  handler modules inside the builder that fills the table;
  `tag_helper_base` resolves the factory and the handler classes through a
  module-level `__getattr__` (PEP 562), so the cycle that made a handler
  module an invalid *first* import is gone. `tests/test_import_isolation.py`
  imports each handler module first in a fresh interpreter subprocess and
  asserts the factory alone loads no handler module; both fail on the old
  layout (the handler case dies with `ImportError: cannot import name
  'MP3Handler' from partially initialized module`).

- **The per-file change-note lock is re-baselined to the 2.4.1 window.**
  `tests/test_release_notes.py` pins `BASE_COMMIT` to `c124142` - the 2.4.0
  release commit the `v2.4.0` tag points at - and `NOTE_MARKER` to
  `Changed in 2.4.1`, following the per-release procedure its own
  docstring records, so 2.4.0's notes remain as each file's history.

- **One DSP model behind the enhancement presets.** `audio_enhancer/core/models.py`
  is now a re-export of `audio_suite_shared/dsp_models.py` instead of a second
  definition: the two copies had drifted on the class default (`output_gain_db`
  0.0 against 4.0) and on the enum base. `PresetName` is a `StrEnum` - the only
  base whose f-string, `str()`, `format()` and `json.dumps()` all render the label on
  3.11-3.14 - and `preset_text()` is the single display accessor, used by both
  preset combos, so an enum-base change cannot rewrite a label again.

- **The preset model is locked by measured audio, not field read-back.**
  `audio_enhancer/tests/test_models.py` asserts `PRESETS is` the shared table,
  compares every preset field by field, and measures the Moderate preset's
  declared 4.0 dB gain from a decoded WAV (a 0.0 dB twin differs by a measured
  4.000 dB); 22 rendering/default locks join
  `audio_suite_shared/tests/test_dsp_models.py`.

### Removed

- **Dead code removed and the last slot-var clone retired.** WP-3 deletes
  `noise_reduction/ui/setup_tab.py` (173 lines no shipped module imported
  once the tool became a Refinery stage), the root `Tag_Field_Updater.py`
  legacy shim (no `[project.scripts]` entry, no test, and only the `.pyw`
  launcher is documented), and `JobStatus`/`AudioFileInfo`/
  `ProcessingResult` from `audio_enhancer/core/models.py` (zero importers
  once the enhancer became a stage). Both remaining local
  `_ThreadSafeSlotVar` clones are retired behind `make_safe_slot_vars`.
  `tests/test_ui_module_usage.py` is the new lock: it resolves every
  import in every shipped `.py` and `.pyw` module, so a `*/ui/` module
  nothing imports fails instead of sitting dead.

### Fixed

- **`get_export_args` raises instead of writing MP3.** The MP3 fallback for
  an unknown or read-only extension encoded the source stream as MP3 into a
  file named for another container. It now raises `AudioFormatError`, and
  `audio_suite_shared/tests/test_audio_formats.py` holds the refusal, a
  measured round trip for every writable row (`ffprobe` reads the codec
  back), and the ``tag_writable``/factory agreement.

## [2.4.0] - 2026-11-02

### Added

- **`send2trash` is a declared runtime dependency.** Delete and ASX-stub route
  every removal through `duplicate_finder/core/trash.py`; the seam has no
  `unlink` fallback, and a missing backend refuses the run before fingerprinting
  starts.
- **The ASX stub schema lives in `audio_suite_shared/asx_stub.py`.** One
  versioned implementation writes and reads the nine canonical fields, MBIDs,
  ISRCs, base64 lyrics and JPEG artwork; a literal XML fixture pins the writer's
  element order, and the reader rejects an unknown version instead of guessing.

### Changed

- **The completion contract for Duplicate Finder gained `deleted` and
  `stubbed`.** `tests/test_completion_seam.py`, the publisher lock, the CLI
  schema corpus (`tests/data/cli_payloads.json`, `audio_suite_shared/
  cli_schema.json`), the driver argument expectations and the AppState/UI-card
  locks move with the CLI surface.
- **The ASX extractor's parser and restore path carry their own regression
  tests.** `asx_extractor/tests/test_file_ops.py` measures the recreated audio,
  name and tags on disk, exercises the tag-write failure and missing-keeper
  paths, and covers recursive discovery.
- **`tests/test_release_notes.py` is re-baselined to the 2.4.0 window.**
  `BASE_COMMIT` is `a9afe78` and `NOTE_MARKER` is `Changed in 2.4.0`.

## [2.3.1] - 2026-11-02

### Changed

- **The POSIX leg's test floor is re-measured at 1740 passed / 1 skipped.** The
  five retired DSP tools removed the per-subcommand cases the CLI-surface
  parametrisations generated, so `posix-smoke` refused its first run on the 2.3.1
  cut at the old 1756 floor with 1740 passing and nothing failing; the lock now
  holds the leg's own numbers (`PLAN_restoration_2026-10-31.md` D20).
- **The five retired tools are gone from the documentation too, not only from the
  code.** The manifest registers 27 first-party tools, so the CLI reference lost
  their five sections and five *All Commands* rows, the new-user deck lost their
  two slides, five format rows, three chooser rows and four pipeline labels (and
  was regenerated: 24 slides), and README, docs index and suite overview now say
  27 tools and 15 UTIL. `AGENTS.md`'s completion-seam citation points at
  `audio_refinery`, and the stale guide artefacts are deleted from the index so
  the locks that walk `git ls-files` see the tree.
- **The same pass fixed two reference errors the dead sections had masked.**
  `refine`'s `--target-lufs` claimed `-16.0` against click's `-14.0`, and
  `--true-peak`, `--lra` and `--normalise-mode` - the Audio Normalizer's controls
  REFINE absorbed - were documented nowhere. `test_cli_reference_hygiene`'s
  vacuity floors now follow the measured 27-tool surface (33 commands, 31
  sections, 29 families, 103 default claims, 159 options), so they still fail on
  a parser break or a gutted document.
- **A tool can ship without a Master Driver card, and the driver's own launch
  gate is now the tab's population.** `ToolManifest` gains `driver_card`
  (default `True`) and `is_driver_tool` requires it, so `driver_manifests`,
  `driver_by_category`, the generated toggles and the arg builder all drop a
  tool the driver does not offer. Setting it `False` on the five DSP tools
  retired under U-03 exposed a real defect: `launch_utility` classified against
  `by_category("utility")` and read `module_toggles[m.id]` for every manifest,
  which raised `KeyError` for any tool without a toggle - it now reads
  `driver_by_category`. The same population change moved
  `_BuildUtilityArgs`' graph-coverage lock, `TestUtilSelectAll` and the
  Utilities-window grid tests onto the driver's population rather than the
  registry's, and `test_tool_plugin.py` gained a lock that the driver names no
  retired id in its own source while the tool keeps its launcher, command and
  package.

- **The recorded CLI failure example no longer pins the installed Click's
  wording.** A fatal document's `error` is `ClickException.format_message()`, so
  `TestFatalErrorExamples` was comparing Click's sentence rather than the
  contract - and it went red in both directions as the floating
  `click>=8.0.0` moved (`PLAN_feature_expansion.md` D10,
  `PLAN_restoration_2026-10-31.md` D15/D16). The document is now compared field
  by field with only the reason excluded, and the reason is still checked for
  presence and for naming the value the run rejected. Two guards keep the
  exclusion honest: one asserts no other field is dropped and that a drifted
  counter still fails, the other patches Click to a wording no release prints
  and asserts the comparison still holds - both fail with the exclusion removed.

- **Theme conformance is now checked against the colour the display paints, not
  the constant the code passed.** `test_ui_cards.py`'s contrast lock builds the
  BPM Analyzer and Lyrics Manager cards in four theme states (System patched
  through `styles._get_system_theme`, never `os.name`) and asserts ≥ 4.5:1 for
  every text-bearing widget's effective pair; `test_ui_driver_controls.py` does
  the same for `DriverControlsPanel` in its driven state, including the
  `TCombobox` disabled style entries, and adds the symbolic-colour check that no
  locked surface is still `SystemButtonFace`/`SystemDisabledText`. Both were
  written before their fixes and failed against them (1.26:1; 2.04:1 and
  1.13:1), so neither can pass vacuously.

- **A documentation-only push no longer runs the full suite.** A new `changes`
  job classifies the pushed change set and the floor leg is gated on its answer,
  so a commit that touches only Markdown or the `documentation/` tree runs the
  seven cheap jobs - Docs locks included, because a guide commit is exactly when
  a stale artefact needs catching - and skips the ~61 billable minutes the suite
  costs. Any code, test, configuration, workflow or fixture path runs it, and so
  does a range git cannot diff or a classifier that fails. The 2.3.0 record
  commit `d753c6e`, six lines of a PLAN file, billed 30 m 56 s before this;
  `tests/test_ci_changed_paths.py` holds the rule and the gate.

### Fixed

- **The published CLI failure example matches the click version in use again.**
  `tests/test_cli_json_schema.py::TestFatalErrorExamples` compares a real failing
  run against the schema's published example, and the committed corpus carried
  click 8.5's `No such option '--no-such-option'.` while the suite installs click
  8.3.2, which writes `No such option: --no-such-option` - so the `doctor` case
  was red. The three occurrences in `tests/data/cli_payloads.json` and
  `audio_suite_shared/cli_schema.json` were corrected from the recorder's own
  output; `--record` was run first but also rewrites every payload's duration,
  `_generated`, and doctor's `editable`/`interpreter` fields, which describe the
  recording host rather than the contract (the same call
  `PLAN_feature_expansion.md` D10 made for these files). `click>=8.0.0` is
  floating, so the example tracks the installed version.

- **The user-guide freshness lock no longer fails on a month boundary.**
  `version: auto` renders `Version <declared> - <Month YYYY>` from
  `date.today()`, so the generation month is ambient rather than derived from the
  Markdown source - and `check_guide()` compared `word/document.xml` verbatim,
  which reported all seven such guides stale on 2026-11-01 with no unrendered
  edit in the tree (`--check` and
  `test_user_guide_hygiene.py::test_artefacts_match_their_sources` both red).
  `stable_document_xml()` masks the month on both sides before comparing and
  keeps the version number, so a real bump or a body-text edit still fails;
  `test_a_month_boundary_is_not_guide_drift` renders under a future month and
  asserts the current artefact passes, with an edited copy as the counter-case.
  No artefact changed: the seven committed October guides are current again.

- **Theme conformance is locked by a static walk and a four-state build.**
  `tests/test_theme_contrast.py` adds both halves. The AST pass asserts every
  first-party widget constructor that sets a themed `bg` also states the
  foreground, the `selectcolor` (toggles) and the `disabledforeground`
  (anything built `state="disabled"`) for a state it can be seen in, with the
  scanned-file set, the inspected-constructor count and a deliberately broken
  snippet all asserted so the scan cannot pass vacuously; the runtime pass
  builds the real `AudioSuiteDriver` window and the shared `BaseSetupFrame`
  in Light, Dark, System->Light and System->Dark and measures every text
  widget's effective pair through `winfo_rgb()`. What they locked is 48
  constructors in 27 files: ten buttons built `state="disabled"` with no
  disabled foreground, five toggles with no `selectcolor`, two labels, and 31
  toggles with no `activeforeground`. `styles.text_colors(kind,
  background=...)` is the new contract helper - one call per widget family
  returning only the keys that family accepts - and call sites write its keys
  out explicitly, because bare `mypy` rejects a `**dict` spread into a tk
  widget with eleven `arg-type` errors per call. The runtime half also
  surfaced three pre-existing contrast defects, fixed with it:
  `SETTINGS_TAB_INACTIVE` #888888 -> #666666 (3.54:1 -> 5.74:1 under white),
  `styles.AMBER` made theme-refreshed (#9a4a08 light / #d97706 dark, 3.19:1 ->
  6.2:1 on the light card) and the settings footer note moved from a hardcoded
  #999999 (2.50:1) to `FG_SUB`.

- **Two test modules regained the imports their surviving helpers use.** The
  standalone batch processor's removal (U-04) took `MagicMock` and `Queue`
  (and, in the silence trimmer's suite, `threading`) with it while helpers
  stayed behind, which left `ruff check` red on the working tree.
  The Audio Normalizer's suite imports them again; the trimmer's suite drops
  the orphaned `_make_slot_deps` helper instead, so no dead scaffold remains.

## [2.3.0] - 2026-10-31

### Changed

- **The two new tools are locked by measurement, not by shape.**
  `duplicate_finder/tests` drives the real `fpcalc` path over a declared fixture
  set and asserts the recorded distances (0.0000–0.0002 inside one recording,
  0.1580 for the nearest pair that must stay apart) and that quarantine leaves
  the keeper's SHA-256 unchanged; `restoration/tests` decodes the written file
  and measures harmonic distortion and peak against a known-clipped reference
  (25.45 dB improvement, peak within 0.05 of the original), and asserts a clean
  file's bytes and mtime are untouched. 240 tests between them.

- **`duplicates` and `declip` joined the locked CLI schema**
  (`cli_schema.TOOL_IDS`/`EXTRA_TYPES`), so their `--json` payloads are part of
  the suite's contract rather than an ad-hoc dict, and both commands refuse an
  out-of-range option with Click's exit-2 usage message instead of a traceback
  from the settings object.

- **`restoration.core.file_processor` builds a headless slot pool** when no
  window supplies one. The shared in-place workflow takes its worker index from
  a queue and blocks until one is free, so an empty pool hung every caller that
  passed none instead of failing; `_resolve_pool` sizes the pool from the
  processor, and a regression test runs the batch with neither argument.

- **`duplicate_finder`'s status tokens are bracketed constants** (`"[CACHED]"`,
  `"[KEEP]"`, …) interpolated without extra brackets, because the guide-claims
  lock searches the source text for the literal a guide quotes and an f-string
  that adds the brackets itself never matches.

- **The new-user deck takes its tool count from the manifest** (the closing
  slide used a literal "30 tools"), and its format table names both new tools,
  so a new manifest entry cannot leave the deck behind.

- **The generated documentation indexes were regenerated** from the manifest:
  `documentation/docs/index.md` (32 rows) and the README tool index, plus the
  hand-written counts they sit beside in `README.md`, `suite-overview.md` and
  the CLI reference.

## [2.2.1] - 2026-10-30

### Changed

- **The Tag Field Updater runs on the shared analysis/tag scaffold.** Its window
  is an `AnalysisTagToolApp` with `ui/setup_tab.py`, `ui/processing_tab.py` and
  `ui/results_tab.py`, and its scan now starts through
  `tag_field_updater.core.processor.run_scan`, the `run_*` entry point taking
  `on_progress` / `on_complete` / `on_error` that every other GUI tool's
  processor exposes. The window therefore gains the shared progress and
  completion handlers (including Auto End) instead of its own
  `finish_scanning`, and the tool joins `EXPECTED_TOOLS` in
  `tests/test_callback_payload_contract.py`, `EXPECTED_REQUIRED` in
  `tests/test_completion_seam.py` and `EXPECTED_PUBLISHERS` in
  `tests/test_completion_payload_published.py`. The launcher argv is read
  through `read_positional_handshake` (the mode / start / end slots
  `album_genre_tagger` uses) instead of a per-token scan. Behaviour-neutral for
  the audio: no tag rule, format or write path changed.

- **The Tag Editor runs on the shared analysis/tag scaffold.** Its window is an
  `AnalysisTagToolApp` with `ui/setup_tab.py`, `ui/processing_tab.py` and
  `ui/results_tab.py`; the load walk starts through
  `tag_editor.core.processor.run_scan` and every apply through
  `run_apply`, so the window uses the shared progress/completion handlers
  (including Auto End) instead of reading return values and driving widgets
  itself. Both entry points publish the shared counters plus their own fields
  (`rows` for the walk; `results`, `changed` and `written` for an apply), and
  the tool joins `EXPECTED_TOOLS`, `EXPECTED_REQUIRED` and `EXPECTED_PUBLISHERS`
  in the three cross-tool callback locks. The launcher argv is read through
  `read_positional_handshake` at the slots `tag_field_updater` reads, and
  `arg_builder` now emits the mode / start / end triple for this utility so the
  strip's Auto Start and Auto End are not inert. The scan gained a cooperative
  `TagEditorProcessor.stop()`, honoured between files. Behaviour-neutral for the
  audio: `apply_edits`, the undo batch and the tag API are untouched, and the
  apply payload is counted per file so the shared summary keeps its unit.

## [2.2.0] - 2026-10-30

### Changed

- **The release gate reports its progress while it runs.** A cut is normally
  launched from a background shell with its output redirected to a log, where
  Python block-buffers: each step then arrives in 8 KiB bursts, so the 2.1.7
  run read as stuck at 14% for most of its 21 minutes and its `[START]` lines
  surfaced *after* the output they announced. Every progress line is flushed
  now and every gate child runs unbuffered, so the log names the step that is
  running while it runs. Developer tooling only: no analysis, tag write or
  audio output changed.

## [2.1.7] - 2026-10-29

### Changed

- **The documentation has one home: `documentation/`.** The Sphinx site and the
  shipped guides moved under it from `docs/` and `user_guides/`, so "which
  documents does this change touch?" is answered by a directory walk rather than
  a remembered list of roots. The Help button resolves the new location
  internally, so a tool run is unaffected; only a script that named the old
  paths has to be updated.
- `AGENTS.md`'s Bandit rule quoted `exclude_dirs = ["tests"]`; it now quotes the
  real value, `["tests", "packaging"]`, so the rule a reader greps matches
  `pyproject.toml`.

### Fixed

- **Two Refinery tests are gated on a measured capability, not on `CI`.**
  `test_normalise_reaches_target_lufs` and `test_full_chain_all_stages` were
  skipped whenever the `CI` variable was set, with a reason claiming pydub needs
  ffmpeg - a fact nothing checked, so a runner that had ffmpeg skipped them
  anyway. They now skip only when a real pydub FLAC round trip fails, which
  means they execute on a runner that can. Un-skipping them immediately found
  the 192 kHz normalise defect recorded in `CHANGELOG.md` for this release: it
  had been invisible to CI precisely because that test never ran there.

## [2.1.6] - 2026-10-28

### Added

- **A POSIX smoke leg, and a platform caveat that matches it.** Every
  `ubuntu-latest` job until now linted, compiled, scanned or validated
  committed files; none of them executed a tool package, so the platform
  matrix's "Portable core" tier rested entirely on unit tests that simulate a
  platform value. A new `posix-smoke` job installs from `uv.lock`, installs
  ffmpeg, smoke-checks `audiosuite --help` and `audiosuite doctor`, and runs a
  **declared** selection of the suite - the CLI surface plus the shared layer's
  non-GUI modules - on a real Ubuntu host with no display, so a Tk-dependent
  test would skip with an attributable reason and the run states what the
  missing display cost (this selection, measured on a Linux host: 1757
  collected, 1756 passed, 1 skipped - none of them for display reasons). The
  selection is pinned by a lock so a module cannot be dropped from the leg
  silently, and the verdict is non-vacuous: the job must report a passed count
  and stay under a skip ceiling, because a leg that collected nothing would
  otherwise read as green.
  The README no longer cites a "Linux CI leg" that was in fact the ffmpeg
  install, and it now states exactly what the new leg does and does not prove.

### Changed

- **The dependency audit now blocks, with a dated allowlist and a weekly run.**
  The security job's audit had been "on probation for two sprints" since 1.4.1 -
  seven release cuts ago - so a newly published advisory against `uv.lock`, the
  graph users actually install, turned one step orange and shipped anyway. The
  step no longer carries `continue-on-error`, and its verdict is a new
  stdlib-only `utilities/check_dependency_audit.py` rather than pip-audit's exit
  status: pip-audit exits 1 for any finding, which cannot express "accepted
  until a date, with a reason". The checker reads pip-audit's JSON payload and
  the committed `security/pip_audit_allowlist.toml` - empty today, because the
  exported graph audits clean - and fails on an unlisted finding, an expired
  entry, a stale entry, an entry naming a different package, and on any payload
  it cannot judge: a verdict that cannot be computed must never read as a pass.
  No `--ignore-vuln` is passed anywhere, so the allowlist is the only place an
  acceptance can live. A new `dependency-audit.yml` runs the same checker
  weekly and on demand against `main`, so an advisory published between commits
  - or an entry passing its expiry date on a week nobody commits - surfaces
  without one.
- **The lint and type gates now target the interpreter the project declares.**
  Ruff was configured for 3.10 and mypy for 3.12 while `requires-python` promised
  3.11, so `ruff check .` passed only because 3.11's `tomllib` was classified as
  third-party: correcting the target reported 12 mis-sorted import blocks, and
  the type gate certified syntax and standard-library members the oldest
  supported interpreter cannot run. Both now name the 3.11 floor, the
  `typecheck` job installs 3.11, the `lint` job takes Ruff from `uv.lock`
  instead of an unpinned `pip install ruff`, and the one real error the 3.12 pin
  hid is fixed (`ndarray.max()` with no argument has no valid overload under the
  3.11 stubs, in the spectral viewer's peak calculation). A new lock holds the
  three declarations, and the two CI jobs, to the floor.
- **A wedged test now fails the Python 3.14 CI leg instead of hanging it.** The
  first run of the new workflow stopped at 6% for forty minutes and had to be
  cancelled with no output: the tests in that stretch of the collection order
  run subprocesses with no deadline - three nested pytest runs
  (`runpytest_subprocess` defaults to `timeout=None`) and the PowerShell
  staging harness. They now carry timeouts, so a wedged child fails the test
  with its captured output. The test job also declares `timeout-minutes: 60`,
  so a stuck leg fails in the run list rather than holding a runner until
  GitHub's six-hour cap. The suite takes about 25 minutes; a leg still going at
  60 is stuck.
- **The suite now runs once, on the floor, so a push costs 64 minutes instead of
  168.** The `test` job ran the full suite on 3.11, 3.12 and 3.14; measured from
  the jobs' own start and completion times at GitHub's billing multipliers
  (Linux 1x, Windows 2x), those three legs were 160.9 of a run's 168.0 billable
  minutes while every other job cost 7.1 together - which is what exhausted this
  account's monthly Actions minutes mid-session. The matrix is now one leg, on
  3.11: the floor `requires-python` declares, and the only leg whose `uv.lock`
  resolution below 3.12 installs numpy 1.26 / scipy 1.17 / sphinx 9.0.4, i.e.
  the graph nobody develops on. 3.12 keeps running in every Ubuntu job and the
  development host runs 3.14 for the mandatory local gate. The recorded CLI
  payloads and the documentation site moved to that leg with it - their own
  comment already said the files are identical on every interpreter - and a new
  `tests/test_ci_cost.py` prices every job against a 100-minute budget, so
  widening the matrix again is a red suite rather than a bill.

### Fixed

- **A shared-config save could raise where it promised to swallow the failure.**
  `suite_config._save` is best-effort by contract: a failed write is logged and
  the caller carries on. Two sites escaped that promise when the config
  directory is unreadable, a state only POSIX reaches. The stale-temp cleanup
  globbed the directory outside any handler, so a `PermissionError` from the
  glob itself propagated; and the `finally` block probed `tmp.exists()` before
  unlinking, which re-raises `EACCES` because `exists()` only ignores
  `ENOENT`/`ENOTDIR`. `_try_unlink` already swallows every `OSError`, so the
  probe was redundant. The new POSIX smoke leg found both, and the test that
  covers them now has teeth on Linux instead of passing vacuously on Windows.
  Four tests the same leg exposed were Windows-only assumptions rather than
  code defects: a path that is absolute only on Windows, a read-only-file
  cleanup that assumes Windows refuses the unlink, and two launcher tests whose
  Windows-shaped launch read the real `sys.platform` (the module now takes the
  same tests-only `platform` override its interpreter lookup already had).
- **The gate no longer reads the installer's build output as source.**
  `packaging/build` (gitignored, written by `packaging/build_installer.ps1`)
  stages a copy of the app *and* a bundled CPython, and both were treated as
  first-party: five tree-walking locks and mypy read it, so
  `test_e4_dead_code_lock`, `test_undo_gui`, `test_test_file_naming` and
  `test_external_records` died on CPython's deliberately non-UTF-8 `Lib/test`
  corpus (26 failures and errors between them) and mypy aborted on the bundled
  `typing.py`; `bandit -r . -x ./.venv` was worse than red, reporting 3690 HIGH
  findings drawn from that same stdlib. CI checks out a clean tree, so none of it
  was visible there - but a developer who had run the installer could not run the
  documented gate at all. The walks now skip `build`/`dist`, mypy excludes the
  tree, and bandit's `exclude_dirs` names `packaging`; the last of those is
  asserted by what it can match, because each entry is a path substring and
  `build` on its own would silently have deselected `utilities/build_user_guides.py`.
  Side effect worth keeping: skipping the tree takes the security gate from
  minutes to seconds.
- **The whole-tree collection helper can no longer hang the suite, and each
  view runs in its own process.** `tests/_collect_views.py` collected every
  marker view through one in-process `pytest.main`, and it wedged there three
  times: the Python 3.14 CI leg sat at 6% for forty minutes and had to be
  cancelled, a local 3.14 run parked in the same place, and a third occurrence
  - caught by the deadline below - came back with the stack inside pytest's own
  `_do_configure` hook chain. A wedged in-process collection prints nothing at
  all, which is what made it so expensive. Each view now runs in a child
  process (the shape that never wedged) with a `faulthandler` deadline: a child
  that stalls dumps every thread's stack and exits non-zero, so the caller
  reports that view by name instead of holding a runner until GitHub's
  six-hour cap. It costs ~20 seconds of suite time to buy that. An AST lock
  keeps the deadline in place, and the caller's failure message now quotes the
  head of the child's stderr, where `faulthandler` prints the innermost frame.
- **The rate-limiter test measures a spacing the platform clock can see.**
  `test_requests_are_rate_limited_in_time` enforced 20 ms spacing over three
  requests and asserted at least 40 ms, but Windows' `time.monotonic` ticks
  every ~15.6 ms, so a loaded 3.11 runner measured 31 ms and went red while the
  3.12 and 3.14 legs read the same commit as clean. The end-to-end check now
  uses 100 ms spacing with margin, and the limiter's per-call arithmetic - the
  first request not waiting, each later one sleeping the remainder of the
  interval - is pinned by new tests against a clock the test drives, which is
  both deterministic and stronger than the timing assertion it backs.
- **The release-note lock no longer reads a line-ending conversion as a
  change.** It ran `git diff` with `core.autocrlf=false` forced, so on a
  checkout that converts line endings - GitHub's Windows runners do - every
  LF-stored file looked modified. The 3.11 and 3.12 legs therefore reported
  hundreds of files "without a `Changed in 2.1.5` note" that nobody had
  touched, while a 3.14 host read the same commit as clean. The override is
  gone, so the lock sees what `git status` reports on the machine it runs on.
- **Two tests used APIs the 3.11 floor does not have.** The CD Ripper's
  failed-open test called `os.listdrives()` (3.12+) and now probes drive
  letters with `os.path.exists`; the `os.name` trap lock accepts 3.11's louder
  outcome, where patching `os.name` raises `NotImplementedError` instead of
  building the hybrid `PosixPath` that 3.12+ builds.
- **The reference-and-deck coverage lock now runs in the quick documentation
  job.** `tests/test_suite_docs_tool_coverage.py` was not in the `docs-locks`
  CI job, so its failures surfaced only 15-20 minutes into the three-interpreter
  suite matrix. It joins the job's list, and the classification walk that keeps
  that list honest recognises its name family (`test_suite_docs*`) - the file
  was previously invisible to the walk, which is exactly how a document lock
  could sit outside the job while every listed module passed.
- **The coverage lock no longer reads the generated documentation build as
  shipped prose.** It walked `docs/` on disk, so once
  `utilities/build_docs_site.py` had staged its copies of the root documents
  under `docs/_build/` - the historical `CHANGELOG.md` among them - the lock
  reported that changelog's frozen counts ("26 separate windows", "27
  registered tools") as stale and went red against files the author had not
  touched, for anyone who had run the documented build step. The walk now
  follows tracked documents. A regression test plants an untracked file where
  the build puts them and asserts the walk ignores it.

## [2.1.5] - 2026-10-27

### Fixed

- **The reference's flag lock reads every flag a bullet names, not just the
  first.** A bullet documenting both halves of a toggle (`--dry` / `--live`) or
  a short and long form (`-o, --output`) was validated only against the flag it
  opened with, so a renamed or invented second flag passed the gate. The lock
  now checks every backticked flag in a bullet and every bracketed flag in a
  usage line against the owning command's click params, naming the line, the
  command and the flags it does accept when one does not exist.
- **Every documented default in the reference is checked against click, not
  only `--dry`/`--live` and `--stages`.** Those two were the claims that had
  bitten before, so they were the only ones locked while 120 others went
  unchecked: `--threshold` could say `0.5` with click defaulting to `0.6`, or
  `--purge` could claim `no-purge` and the gate stayed green. The lock now reads
  each `(default: …)` claim from the bullet, resolves the owning option, and
  compares - numbers numerically (`-16` against `-16.0`, `60` against the `'60'`
  a `Choice` stores), choice names as text, and a switch's prose by its
  polarity, taken from the option's own flags (`--fade`/`--no-fade`,
  `--delete-originals`/`--keep-originals`), so naming the wrong side fails. A
  phrase the lock cannot read fails too, naming the phrase and the real default,
  rather than being skipped. `--scheme`'s `(default: Italian)` is compared with
  the Tempo Analyzer's own `DEFAULT_SCHEME`, because click stores `None` there.
  The four bullets under *Options every command accepts* (a pre-command option
  included) are checked against every command that defines the flag, and any
  command that disagrees fails the run.
- **A command option the reference never documents now fails the gate.** Every
  check ran document-to-code, so a flag added to a click command and never
  written down kept the suite green - the shape that had shipped
  `--no-write-mbids` on `audiosuite fingerprint`, named by no bullet and absent
  from its usage grammar, so a reader could not learn the switch existed. The
  lock now walks every first-party command's click params and requires each flag
  (both halves of every switch pair included) to be named by that command's own
  section: in a bullet or in the fenced block that shows its grammar. Shared
  flags are exempt because *Options every command accepts* documents them once
  for the whole suite, the root group's own options must appear there, and
  plugin-provided commands are excluded because their contract lives in
  `docs/plugins.md`. The fingerprinter's syntax block gained the missing
  `[--write-mbids/--no-write-mbids]` pair.
- **A command documented only inside another tool's section now fails the
  gate.** Every command check asked whether its *flags* were documented, so a
  grammar block pasted into another tool's section satisfied it, and a command
  accepting only the shared flags was fully covered by *Options every command
  accepts* while having no section at all. A lock now reads which tool each
  section documents and requires every first-party command - a group's
  sub-commands counted under their group - to own a section that documents
  nothing else; the failure names the command and the section it is buried in.
  Command presence therefore has one owner: the option lock checks the flags of
  commands the reference documents and leaves "is it documented at all" here.
- **A section headed with the wrong tool's name now fails the gate.** One lock
  required each tool's name to appear in *some* heading, another required each
  command to own a section, but nothing paired the two: two sections could trade
  headings - every flag still documented, every command still owning a section -
  and the reference named one tool above another tool's grammar. A lock now ties
  each section's heading to what that section documents, reading the expected
  name from the tool manifest itself (`scrub` → `Metadata Scrubber`), so a
  heading copied from a sibling section, a near-miss such as `CD Rippers`, or a
  name the manifest no longer uses all fail; a compound heading that opens with
  the right name but also names a second tool fails naming it. A command with no
  manifest of its own - `doctor`, `plugins`, the three `cue` sub-commands - is
  checked against its own command name, which is what stops `cue split`'s
  section from being titled `cue parse`.
- **A tool documented under the wrong stage now fails the gate.** The reference
  files each tool's section into a stage group (`## ENRICH commands`,
  `## REFINERY command`, `## UTIL commands`) and the manifest gives every tool a
  `category`, but nothing compared the two, so a section moved into the wrong
  group - or a tool whose category changed in the manifest - stayed green. A
  lock now requires each tool's section to sit inside a stage whose heading names
  that tool's own category; `UTIL` is accepted for `utility` because either word
  may truncate the other, so the check needs no hand-listed alias table. A
  category split across two stage groups, and a tool section above every stage
  group, fail as well, while a group holding no manifest tool (`## Suite
  commands`, `## CUE sheet commands`) is left alone.

## [2.1.1] - 2026-10-24

### Changed

- **Every user guide is rendered from one shared Markdown source.** Each of the
  31 guides now has a `.md` source beside its `.docx`, rendered by
  `utilities/build_user_guides.py`, so the prose is reviewable as text and the
  Word file cannot drift from it. `--check` compares zip-entry data to prove
  every artefact is what the renderer produces today.
- **The reference is one Sphinx site built from Markdown pages.** `docs/` now
  holds the front door, the API reference generated from `audio_suite_shared`'s
  docstrings, the plugin guide, the resilience and user pages, all Markdown
  rendered by MyST from the configuration the build gate reads. A shared module
  the API page does not render fails the suite.
- **The documentation artefact no longer ships `AGENTS.md`.** The copy existed
  only because `docs/index.md` linked the repository's instruction file, and
  that link is gone: the artefact now carries what its pages reference and
  nothing else. The file is guidance for people working in the checkout, not an
  end-user document, and the zip is handed to whoever opens it. A lock fails if
  it returns to the staging list or the publish root.
- **The document locks run before the test matrix, not inside it.** A
  `docs-locks` CI job runs the seven modules whose subject is a committed
  document in a couple of minutes, so a stale guide, an unclassified binary, a
  reintroduced prose format or a hand-edited table fails early instead of
  fifteen minutes into a three-interpreter run. A lock keeps the job's file list
  honest in both directions.

### Removed

- **The documentation duplicates with no owner.** `AudioSuite_Message_Guide.docx`,
  `suite_overview/TECHNICAL_USER_GUIDE.docx` and
  `suite_overview/AudioSuite-Pro_Overview_Guide.docx` are gone; their subjects
  became `docs/user/messages.md`, `docs/resilience.md` and
  `docs/user/suite-overview.md`, each written from the code and locked against
  it rather than copied, because each file described behaviour the code does not
  have. The 31 per-tool `generate_guide.py` scripts and
  `docs/requirements.txt` went with them, and the last `.rst` page became
  Markdown.

### Fixed

- **The CLI's recorded usage-error examples match what the locked Click
  prints.** Click 8.5 says `No such option '--x'.` where the committed payload
  corpus and the published schema examples still said `No such option: --x`, so
  the test that compares a real run against the published example failed. Both
  files now carry the message the CLI actually emits.
- **The stem-separator fatal-run test exercises the branch it names.** It
  patched `file_processor.run_stem_separation` while `app.py` binds the function
  by name at import, so the real processor ran against an empty folder, returned
  normally, and the test asserted an error path nothing had entered. It now
  patches the name `app.py` reads, which also proves the handler is marshalled
  to the Tk thread rather than called from the worker.
- **The licence lock no longer depends on the checkout's line endings.** It
  hashed the bytes on disk, and `LICENSE` has no `.gitattributes` entry, so this
  host's CRLF copy passed while a clone that keeps the stored LF — every Linux
  CI leg — failed the same unedited licence with the message reserved for a
  corrupted file. The digest is now taken over the text with LF endings, the
  form the repository stores, and a bare carriage return, which no line-ending
  conversion produces, still fails.

## [2.0.0] - 2026-10-23

### Added

- **The BPM regression corpus now contains the slow ambient pulse it was
  missing.** The suite's "ambient with a slow pulse" evidence was a 92 BPM
  track, because no verified CC0 recording at 50-60 BPM had been found. One has
  now been sourced: a 60 BPM drone by John Bartmann, whose pulse holds for its
  first two minutes (score 0.746 at 60 BPM against 0.423 at 120, so the slow
  pulse is the musical one). It is also the corpus's only recording whose tempo
  falls below the default 75 BPM floor, and it is the regression evidence for
  the slow-tempo fix recorded in `CHANGELOG.md` for this release: the clip stays
  60 BPM instead of being doubled to 120.
- **The API reference now documents every shared module, and building it is a
  test.** `docs/api.rst` covered 11 of the 62 modules in `audio_suite_shared`,
  so the log handlers, the tag-helper tiers and the Tk helpers that a tool
  author actually imports were undocumented, and 51 modules were never parsed
  by a docs build at all. All 61 modules are rendered now, in 14 sections, and
  `tests/test_api_reference.py` fails when a module ships without an entry or
  when the page lists one that no longer exists. A second test builds the page
  with Sphinx and fails on any parser warning, which it immediately used to
  catch four malformed docstrings and an ambiguous cross-reference; Sphinx is
  therefore part of the `dev` extras now.

### Changed

- **The ML suite's real-model paths are opt-in tests, and CI does not install
  the extra.** `ml` is absent from CI, so the default run deselects the new
  `real_ml` marker alongside `hardware`; a real model run is `pytest -m
  real_ml` on a machine with the extra.
- **The real-music BPM corpus can no longer be made green by relaxing its own
  calibration.** The suite promises that real recordings clear the noise floor
  by 1.2x, and its hardest clip (a rubato nocturne) now has only 0.024 of
  absolute headroom — the obvious fix for a red corpus after a dependency
  upgrade is to lower the floor or the promise, which would quietly accept the
  fabricated tempos the gate exists to reject. Both numbers are now pinned: a
  test fails if either is edited and names the re-derivation procedure instead.
  A second test requires the corpus to keep a clip near the boundary, so
  dropping the hard recording cannot leave a green suite that no longer tests
  the promise.

## [1.4.1] - 2026-10-21

### Added

- **The BPM calibration corpus covers free-time, ambient, rubato and shuffle
  material.** Five more CC0 excerpts join the seven already committed, and the
  corpus's `ATTRIBUTION.md` table is now the tests' source of truth: a clip
  cannot exist without provenance and an annotated pulse, and two recordings
  the gate correctly refuses (a free-jazz passage with no sustained pulse and a
  beatless ambient piece) are recorded as `refused` rows instead of being
  deleted. Re-measuring moved the weakest accepted clip from 1.54x to 1.24x the
  onset-periodicity floor, which is the honest margin for rubato playing; the
  floor itself did not move.
- **The shared package's API reference is generated from its docstrings.**
  Every public module, class and function in `audio_suite_shared` now carries a
  docstring, audited by `utilities/docstring_report.py` and locked by
  `tests/test_docstring_coverage.py` (which also proves the audit can fail).
  `docs/` renders that surface with Sphinx for tool authors who import the
  package, and the requirements stay out of the `dev` extra so the test suite
  does not need a docs toolchain.

## [1.4.0] - 2026-10-19

### Changed

- **A new GUI tool cannot omit the typed-worker cap.** The slot-grid lock
  now finds every GUI that creates a worker-named Tk variable and requires
  the shared cap — on the main thread and before the workers setting is
  saved — so registering a tool covers it without editing the test. A worker
  field created in a UI submodule instead of the entry module is rejected, so
  it cannot escape the scan.
- **Every worker cap call now declares whether the launch is unattended.**
  The slot-grid lock requires `unattended=` on each `cap_typed_workers`
  call, so a new GUI tool cannot reintroduce a dialog that blocks a
  driver-launched batch.
- **Batch conversion stays per-file after measurement.** One FFmpeg process
  with many inputs/outputs was measured against the converter's existing
  per-file workers: 0.14 s versus 0.13 s for 8 × 20 s WAV→FLAC, and a single
  corrupt input produced 0/6 outputs instead of 5/6. Batching would have
  traded error isolation, retries and per-file undo for no speed gain, so the
  converter keeps its per-file path.

## [1.2.0] - 2026-10-17

### Added

- **Instruction locks now cover files this repository cannot version.** The
  precedence verdict `AGENTS.md` defers to lives in a user-global instruction
  file that is not in this repository, so a CI runner had no copy of it and the
  in-repo half of that contract could not be checked there. Committed *records*
  under `tests/data/external/` (one JSON per external file) now capture what the
  repository asserts about such a file — its path template, its twin, the
  provenance of the recorded bytes, and the headings and markers the claims
  rest on — and `tests/external_records.py` materialises a baseline fixture from
  the record, so the live-file checks (headings, verdict markers, the
  hardlinked twin) run on every host instead of skipping for a missing file.
  The record is the contract: a heading or marker that disappears without a
  deliberate re-record is drift, and a change to the record belongs in review.
  CI runs those locks against an empty home directory and fails if any of them
  skips, so the runner proves the materialised-fixture path itself rather than
  inheriting a developer host's real file. The count of locks each module
  collects is generated from a passing run into `tests/data/lock_counts.json`
  by `python -m tests.lock_counts --write` rather than typed into the workflow,
  and the same file is checked by the suite and the runner, so a lock file
  cannot shrink or double without a deliberate regeneration.

## [1.0.1] - 2026-10-14

Everything below landed after `1.0.0`. The items are grouped Keep-a-Changelog
style and worded against the behaviour actually shipped; the per-item evidence
lives in `PLAN_iteration5_remediation.md` through `PLAN_iteration9_golive.md`
and in `PLAN_bughunt_remediation.md`.

### Changed

- **User-guide tree is generator-only.** Every shipped
  `*_User_Guide.docx` is now reproducible from a committed `generate_guide.py`,
  and the superseded per-tool logging guides (with their generator) are gone —
  the per-tool "Log Files" section of each user guide and the in-app log files
  replace them. `README.md` gains an "Engineering standards" section.
- **Shared GUI and CLI scaffolding.** The analysis setup frame, the tag-tool
  application base, the Master Driver card shell and the CLI argument ladder are
  single shared implementations, so eight analysis/tag tools and eight driver
  cards are now shell-identical and their option labels, help text and button
  captions are generated from one declaration each. No user-facing option,
  caption or shortcut changed.
- **README verification metric reworded.** The "over 452 files" phrasing
  was replaced with non-numeric wording so the statement cannot drift as
  modules are added or removed.

### Removed

- Per-tool `*_Logging_Guide.docx` files and `generate_logging_guide.py`
  (superseded — see *Changed*).
- The tracked `*.bak` guide backups (regenerate from the generator instead).
- The production-dead argparse subsystem in
  `audio_suite_shared/cli_helpers.py` (~300 lines) and its tests — every tool
  parses its live arguments through `UniversalCLIHandler` and the per-tool
  `utils/cli_args.py` modules.
- Dead code confirmed by AST scan and removed (E4 M15): `_ENHANCE_PRESETS`
  (47-line unused preset dict in `audio_refinery/ui/setup_tab.py`),
  `check_integrity_batch` (zero callers in `audio_refinery/core/file_processor.py`),
  `_FingerprintJob.processor` field (the worker re-derives the slot from the
  queue), the legacy str-spec path in `master_driver/runner/module_runner.py`
  (35 lines — no production caller passes str specs), the dead
  `hasattr(self.app, "scheme")` branch in `cli_helpers.py` (`TempoAnalyzerApp`
  uses `tempo_scheme`), and the write-only `_output_dir_final` and `_reset_ui`
  in `music_format_converter/app.py`.

### Fixed

- The portable-core CLI test reads its JSON payload from stdout only, so the
  `audiosuite --json` contract (payload on stdout, diagnostics on stderr) is now
  pinned by the suite.
- **Audio Fingerprinter status strings are now a typed enum, and the tag-write
  step is written once.** The eight per-file outcomes (`ERROR`,
  `LOOKUP SKIPPED`, `ANALYSED`, `NO MATCH`, `MATCHED`, `TAGGED`,
  `TAG WRITE FAILED`, `ALBUM AMBIGUOUS`) are declared once as
  `FingerprintStatus` instead of being retyped as loose literals across the
  display, worker, summary, album-phase and log code, and the duplicated
  "write AcoustID tags → write MBIDs → build the result" tail shared by
  per-file and album matching is now a single helper. **No displayed byte
  changes** — the progress lines, the log file and the CLI summary are
  unchanged, which the existing display-pinning tests and the real-file
  tag-writing tests verify.
- **Dead code removed from `audio_suite_shared/cli_helpers.py`.** The unused
  argparse-based argument-parsing subsystem (source/output paths, stage
  toggles, auto-start) had no production caller; it is deleted along with the
  orphaned type aliases and its tests. Every tool's live CLI handling
  (`UniversalCLIHandler` and the per-tool handlers) is untouched.
- **Noise Reduction and Pop & Click Remover share a common GUI scaffold.**
  `NoisePopToolApp` in `tool_app_base.py` inherits from `UIHelperMixin` and
  `AuditionMixin` and carries the constructor skeleton, the notebook/tab
  layout, preset CRUD, the progress/complete/error plumbing, the CLI
  handshake, and the browse/help/log/folder actions. Each tool's `app.py`
  subclasses it with tool-specific Tk variables, setup controls, validation,
  engine call, CLI flags, and the `RESULTS_LABEL` / `COMPLETION_LABEL`
  class attributes. **No displayed byte or user-visible behaviour change** —
  every pre-existing app test passes unedited through the extraction, and
  the shared-line count between the two `app.py` files dropped from 345 to
  96 (acceptance threshold < 100).
- **`show_message` decomposed** (`audio_suite_shared/ui_common.py`). The
  107-line god function is now three focused helpers (`_build_header`,
  `_build_content`, `_build_action_row`) plus a thin orchestrator. The
  `threading` import is hoisted to module level, the commented-out
  `overrideredirect` line is removed, the "Could not restore dialog geometry"
  log message is corrected to "Could not centre dialog", and the function has
  a full Google-style docstring. **No user-visible behaviour change** — all
  68 existing `show_message` tests pass unedited.
- **Dead `self.style` attribute removed from 16 tool apps and 2 base
  classes.** The `ttk.Style` object returned by `bootstrap_tool_app()` was
  only read by `master_driver/app.py`; all other apps stored it on `self`
  but never read it. The assignment is now `self.error_logger, _ = ...`.

## [1.0.0] - 2026-09-26

First recorded baseline. Package metadata, releases, and this changelog start
here; this section also records the notable changes *contained* in the
baseline, which were delivered by the pre-release plan set —
`PLAN_audit_remediation.md`, `PLAN_audit_priority_actions.md`,
`PLAN_iteration2_remediation.md` … `PLAN_iteration4_remediation.md`,
`PLAN_dsp_normalization.md`, `PLAN_basesetupframe_refactor.md`,
`PLAN_format_support_expansion.md`, `PLAN_graceful_dir_validation.md`,
`PLAN_quality_baselines.md`, `PLAN_phase3_implementation.md` and
`PLAN_gap_analysis.md` — with per-item evidence and gate records in those
files.

### Added

- Baseline commit audited on 2026-09-26: 6,978 tests passing / 5 skipped,
  coverage 78.26%, `ruff` clean, `mypy --strict` clean, bandit 0 High /
  0 Medium. That audit is recorded in `PLAN_iteration5_remediation.md`, and
  its findings were remediated across that plan's staged, evidence-recorded
  work, recorded in `CHANGELOG.md` as each item landed.

### Changed

- **All DSP converts at the boundary through one clipping-protected
  normalised-float path** (`audio_suite_shared/audio_conversion.py`), with
  clip-event warnings logged and a post-chain peak warning in the Refinery
  Enhance stage.
- **Suite-wide engineering gates established:** `mypy --strict` clean,
  coverage with `fail_under = 75` enforced, measured golden-vector tests for
  the Key, BPM, Tempo and Mood tools, and contract locks on CLI/launcher/
  guide/card registration.

### Removed

- Legacy tool-local config files (`tempo_config.json`,
  `reorganizer_config.json`), consumed by the shared-config migration.
- Six hand-rolled thread-pool batch loops, six duplicate
  `subprocess`/`STARTUPINFO` helpers, and assorted dead constants — all
  consolidated onto the shared `process_batch` /
  `run_secure_subprocess` / `get_startupinfo` scaffolds.
