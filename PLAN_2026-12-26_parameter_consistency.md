# PLAN_2026-12-26 — Identical parameters in the Master Driver and the standalone programs

Status: **Draft — not started.** Written on 2026-12-26 from
`AUDIT_2026-12-26_parameter_consistency.md`. No code, test, guide or configuration
file has been changed by this plan.
Owner: Terry. Reviewer: Buffy.
Base state: `main` at `559c9e5`, with the audit report in the working tree
(untracked, not committed).

## Why this plan exists

The audit found that 29 of the 33 comparable surfaces show at least one static
difference in parameter name, position, input value or presence between a
standalone program and its Master Driver card. It also found that both surfaces
save their own copy of a setting, so the same control can open with a different
value after use. The Channel Tools example is real: the card shows raw ids and a
combined row where the window shows rule names and separate rows.

The user asked for one set of parameter names, positions and input values
across every program, starting with Channel Tools. The audit report is the
evidence base. This plan is the governing plan for that work.

## Goal

Every parameter shows the same name, sits in the same place in the control
order, offers the same displayed choices, and has the same range, step, default
and saved start-up value on both surfaces: the standalone window (its Setup tab)
and the Master Driver card.

"Same" means what the user sees and picks. Stored ids, CLI flags, saved key
names, audio processing and file output stay as they are, except where a step
says otherwise.

## Scope

In scope: the 33 surfaces of audit §2 (31 batch cards, Undo Tag Edits, and the
Audio Refinery embedded tab), plus the saved-value class in audit §2.1.

Out of scope:

- Shared-shell differences listed in audit finding 6: source folder row, run
  controls, `Presets:` row, per-control Guide links, header toggle and the
  card shell. They stay different by design.
- Palette, theme and typography cards.
- Third-party plugin cards.
- New tools, new audio features, DSP changes, CLI contract changes.
- A redesign of the guide-link wording or of the guide anchors, unless a label
  change moves an anchor.

## Done criteria

The work is done when all of these hold:

1. The parity lock (`tests/test_parameter_parity.py`) is green for all 33
   surfaces. Each entry either matches or is a named exception with a reason
   and an audit reference.
2. No card or window shows a raw internal id where the other surface shows a
   user-facing choice label.
3. For every shared parameter, the displayed label (word for word, including its
   colon rule), the control order, the grouping, the displayed choices and
   their order, the range, step and default are the same on both surfaces.
4. Every one-sided control has a recorded verdict: added to the missing surface,
   or declared interactive-only on the card and in the guide.
5. Every saved setting has one shared store. A value saved on either surface is
   the value the other surface opens with.
6. User guides, the Master Driver guide, captured figures and the presentation
   slides follow every changed label or layout. No guide still quotes a changed
   label.
7. The gate is green for each landing commit: `python -m compileall -q -f .`,
   `ruff check .`, `ruff format --check .`, bare `python -m mypy .`, `bandit -r .
   -x ./.venv -c pyproject.toml` (0 High / 0 Medium), and bare `pytest`.
8. Every landing commit has `Changed in <version>` notes in the changed `.py`
   files, the CHANGELOG entry and a decision-log entry here.

## Rules for every item

1. **Write the lock first.** Add the failing test (including the parity entry)
   and run it against the current tree. Record the red result. Then make the
   change and show the same test green.
2. **Shared implementation first.** A label/choice set used by both surfaces
   lives in one place, not two copies. Extend the shared helper; do not fork it.
3. **Stored values do not change.** State variables, argv, CLI flags, saved
   config key names and check names stay stable unless a step names them. A
   display mapping sits between the stored id and the widget.
4. **One tool per commit group.** Keep a tool's labels, choices, saved store,
   tests and guide changes in the same reviewable change set.
5. **Every `.py` file touched gets a `Changed in <version>` note** and the
   release notes follow the guide rule.
6. **UI standing order.** Every item ends with a read-through against UI
   Simplicity, Logic and Intuition and Field Order Follows Dependencies, and
   the outcome is recorded in the decision log.
7. **Do not weaken a lock to pass.** If an existing test pins an old label or
   an old combined row, update it in lockstep with the new canonical label and
   say why in the decision log.

## Decisions to confirm before Phase 1

These choices shape every wave. Each has a recommended default so the work is
not blocked.

| ID | Decision | Recommended default |
|---|---|---|
| D1 | Which surface supplies the canonical wording? | Adopt the standalone window's wording (audit §3.2), unless it is ambiguous or wrong (for example, the Stem Separator caption that names four of six stems). Each exception goes in the decision log. |
| D2 | What happens where one surface shows a bounded slider and the other a free-text Entry? | Both use the same control and the same bounds. Take the bounds from the tool's validator or a shared constant, not from one widget. |
| D3 | Which saved values are kept? | One shared store per setting: every parameter that either surface saves today is saved once in `suite_config` (top-level key) and restored by both surfaces. Parameters that neither surface saves stay at the fixed default on both. |
| D4 | What does "same position" mean? | Same control order, same label column, same row grouping and the same grouping headings. Pixel sizes (window width, card width) and the shared shell are outside the comparison. |
| D5 | How are one-sided controls resolved? | Use the presence table below. A control that changes the batch is added to the missing surface; an interactive-only action is declared on the card and in the guide. |
| D6 | What happens to window group headings? | Where a heading marks a dependency boundary, show the same heading on both surfaces. Otherwise remove it from the window. Record the choice per tool. |

Alternative to D3, if the maintainer wants less persistence: keep only the
values the window already saves (audit §2.1), and let the card stop remembering
its private extras. Choose this instead of the recommended default only if
restoring the Channel Tools width/source/invert in the window is unwanted.

## Presence decisions (recommended)

Each row is confirmed when its phase starts. "Add to card" means the card gains
the same control with the same displayed values; "interactive-only" means a
short card note and a guide sentence replace the control.

| Tool | One-sided control(s) | Recommended decision | Audit |
|---|---|---|---|
| Metadata Scrubber | Per-tag kept custom-tag list (window only) | Add the same tag list to the card if the batch accepts kept tags; otherwise declare it interactive-only with a card note. | §4.1 |
| Audio Fingerprinter | Write MusicBrainz ids, MBID region, submit ISRCs, MusicBrainz token, Album Match, `fpcalc` Browse, API key Save/Clear/status (window only) | Add the batch-changing controls to the card: MBID ids switch, MBID region, submit ISRCs, Album Match, `fpcalc` Browse. Mask the API key and add Save/Clear/status on the card. Add the token field (masked) if the batch can submit ISRCs; otherwise declare submitting interactive-only and say so on both surfaces. | §4.2 |
| ReplayGain Analyzer | Lossless MP3 switch (window only) | Add to the card. | §4.3 |
| Audio Refinery | Three stage-mode selectors hidden when embedded | Show them in the embedded tab from the same builder so the Refinery tab and the standalone window match. | §6.2 |
| CD Ripper | Window: CD drive, MusicBrainz match, album metadata, Discogs fallback, editable track tree. Card: `Tracks (optional)` only. | Add the CD drive choice and the track selection to the card if the batch arguments accept them; replace `Tracks (optional)` with the same track-selection control. Treat MusicBrainz/Discogs lookups and album metadata editing as interactive-only: card note and guide sentence. | §5.4 |
| Restoration (Declip) | Stages listbox, `Add Stage`, `Remove`, `Up`, `Down`, `Diagnose`, `Chain presets:` (window) vs free-text Entry (card) | Use one ordered stage-list editor on both surfaces. Keep `Chain presets:` on both or on neither (D4); `Diagnose` stays interactive-only with a note if it needs the window. | §5.11 |
| Spectral Repair | `Regions` listbox, `Add Region`, `Remove Region` (window only) | Add the Regions list to the card if the batch accepts a region list; otherwise declare regions interactive-only on the card and in the guide. | §5.12 |
| Spectral Viewer | `Export folder (optional)` (card only) | Add the export folder to the window so both surfaces offer it (the window already exports images), with the same label and optional hint. | §5.9 |
| Waveform Editor | Card: in-place switch, output folder, output format. Window: edit buttons, selection, fade, gain, peak target, playback, save actions. | Add the three batch fields (in-place, output folder, output format) to the window; they already exist as launcher arguments. Declare the editor tools interactive-only on the card and in the guide. Align the edit-script field. | §5.20 |
| Tag Editor | Window has every control; card has none | The card keeps no parameter rows and adds one clear sentence: Tag Editor has no batch settings and opens for interactive editing. The guide repeats it. | §5.14 |
| Tag Field Updater | `Load`, `Save as...`, `Edit...` (window only) | Add the same group/template management row to the card; if that is not possible, declare those actions interactive-only with a card note. | §5.15 |
| Audio Joiner | Ordered Listbox with `Move up` / `Move down` / `Reload` and `Segments: N` (window) vs comma Entry (card) | Use one ordered segment-list editor on both surfaces. | §5.17 |
| Track Splitter | Required/inline validation caption on `Naming pattern:` (card only) | Show the same caption on the window. Align the Browse dialog title. | §5.16 |
| Stem Separator | Required caption naming four of six stems (card) vs Start messages (window) | Build one caption from the stem list (all six stems) and show it on both surfaces. | §5.19 |
| Audio Joiner | Output Browse dialog filters and added `.wav` extension | Use the same dialog options on both surfaces. | §5.17 |
| Audio Joiner / Track Splitter / Tag Field Updater | Guide links and extra labels | Shell only; leave as they are. | §5.15, §5.16, §5.17 |

## Waves at a glance

| Wave | Phase | Tools | Audit sections |
|---|---|---|---|
| 1 | Phase 1 | Channel Tools (pilot) | §5.7 |
| 2 | Phase 2 | Track Splitter, Tag-Based File Reorganizer, CD Ripper, Album Art Normalizer, Music Format Converter, Audio Fingerprinter | §5.16, §5.13, §5.4, §5.1, §5.5, §4.2 |
| 3 | Phase 3 | Remaining ENRICH tools: Metadata Scrubber, ReplayGain Analyzer, Album Genre Tagger, Album Art Sync, BPM Analyzer, Key Detector, Mood Analyzer, Lyrics Manager, Tempo Analyzer, Genre Sync | §4.1, §4.3, §4.4, §4.6, §4.7, §4.9, §4.10, §4.11, §4.8, §4.5 |
| 4 | Phase 4 | Remaining UTILITIES tools: Restoration (Declip), Spectral Repair, Tag Field Updater, Audio Joiner, Stem Separator, Waveform Editor, Spectral Viewer, Duplicate Finder, Library Statistics Dashboard, Artwork Extractor, CUE Sheet Generator, Pitch / Time, Tag Editor, ASX Playlist Extractor | §5.11, §5.12, §5.15, §5.17, §5.19, §5.20, §5.9, §5.10, §5.8, §5.2, §5.6, §5.18, §5.14, §5.3 |
| 5 | Phase 5 | Audio Refinery (embedded tab), Undo Tag Edits | §6.2, §6.1 |
| 6 | Phase 6 | Saved start-up values across the suite | §2.1 |
| 7 | Phase 7 | Close-out: full sweep, guides, changelogs, release | All |

Order rule: work goes easiest to hardest within a wave, and each wave ends
with the gate and a guide review. Wave 2 starts with the raw-id cards, as the
audit's §8 recommends.

---

## Phase 0 — Shared foundation

No user-facing change in this phase.

- **P0-1 — Confirm decisions.** Review D1–D6 and the presence table with the
  maintainer. Record each answer in the decision log.
- **P0-2 — Define the canonical parameter contract.** Add
  `audio_suite_shared/parameter_spec.py` (name is a proposal) with frozen
  dataclasses for one parameter: stored key, display label, control kind
  (switch, choice, slider, number, text, folder, multi-line, ordered list),
  default, choices (display label <-> stored id), minimum, maximum, step,
  required hint, visibility condition and saved key. The module holds data only
  and has unit tests in `audio_suite_shared/tests/test_parameter_spec.py`.
- **P0-3 — Add spec-driven display helpers.** Extend the shared row builders
  (`audio_suite_shared/ui_rows.py`, the card's `_card_base` helpers) with
  functions that render a `ParameterSpec` on each surface with the same label
  text, colon rule, label column and choice order. Keep the existing helpers
  working so each tool can migrate on its own.
- **P0-4 — Build the parity lock.** Add `tests/test_parameter_parity.py`. It
  builds the standalone control list and the card inside the shared `parent`
  frame, removes the documented shell rows, and compares, per tool: the ordered
  labels, the displayed choice strings and order, the widget kind, the
  range/step/default and the saved key behind each control. It must:
  - assert its registry covers all 33 surfaces (count asserted, so a skipped
    tool fails);
  - carry a frozen exception list, each entry with a reason and an audit
    reference, following the allowlist style of `tests/test_shared_code_reuse.py`;
  - fail on the pre-fix tree for Channel Tools, and record that red result in
    the decision log;
  - leave the shared root empty (`parent` fixture; no `pytestmark` escape).
- **P0-5 — One shared preference helper for tool settings.** Design the
  mechanism for D3 so the first tool can use it. Proposed shape: a parameter's
  spec names its shared key; the tool's own config module owns `load_*` /
  `save_*`; `suite_config._card_var_values` / `_apply_card_var_values` skip
  card variables that are declared externally persisted; `AppState` seeds those
  variables from the tool config at construction; the card's update path calls
  the tool's `save_*`. Migration reads the old nested `card_settings` value once
  if the top-level key is missing. Tests live in
  `audio_suite_shared/tests/test_suite_config.py` and
  `master_driver/tests/test_app_state.py`.
- **P0-6 — Naming and safety.** New test files follow the naming table
  (`channel_tools/core/parameters.py` -> `channel_tools/tests/test_parameters.py`).
  New helpers stay in `audio_suite_shared`; no private copies.

---

## Phase 1 — Channel Tools (pilot)

**Audit reference:** §5.7. **Surfaces:** standalone `channel_tools/app.py` and
its Setup tab; card `master_driver/ui/cards/channel_tools_card.py`; shared rules
in `audio_suite_shared/channel_ops.py`; saved preferences in
`channel_tools/utils/config.py`.

### Target standard for Channel Tools

Both surfaces show these controls, in this order, under the shared scope row.
There are no group headings. Labels include the colon the shared helpers show.

| Order | Label | Control | Displayed values (stored id) | Bounds / default | Shared saved key |
|---|---|---|---|---|---|
| 1 | `Include subfolders` | Checkbutton | on / off | default off | `channel_tools_recursive` |
| 2 | `Operation:` | readonly Combobox | the eight rule labels in `channel_ops.OPERATIONS` order: `Mono, arithmetic mean (0.5 x (L + R))`, `Mono, sum attenuated 3 dB ((L + R) / sqrt(2))`, `Dual mono (one channel copied to both)`, `Invert phase (negate a channel or both)`, `Mid/side encode (left = M, right = S)`, `Mid/side decode (L = M + S, R = M - S)`, `Stereo width (scale the side signal, then decode)`, `Surround downmix (5.1 to stereo, ITU-R BS.775)` | default first label -> `mono_mean` | `channel_tools_operation` |
| 3 | `Width (percent):` | slider | number shown | 0–400, step 5, default 100 | `channel_tools_width` |
| 4 | `Dual-mono source:` | readonly Combobox | `Left` -> `left`, `Right` -> `right` | default `Left` | `channel_tools_source_channel` |
| 5 | `Invert target:` | readonly Combobox | `Both sides` -> `both`, `Left only` -> `left`, `Right only` -> `right` (this order) | default `Both sides` | `channel_tools_invert` |
| — | live rule caption | text line below the rows | the sentence from `ChannelSettings.rule` | — | — |

Layout: one control per row; label column width 22 on both; comboboxes and the
slider sit to the right of their label. Control pixel widths may follow each
surface's column width (D4), but the row order, label column and grouping are
the same.

Stored values: `mono_mean`, `left`, `right`, `both`, the width number, and the
scope flag stay exactly as they are in config, argv and the CLI.

### Steps

- **CT-1 — Write the failing locks.**
  - Window test in `channel_tools/tests/test_app.py`: row texts and order,
    displayed choices, defaults, ids sent to the run path.
  - Card test in `master_driver/tests/test_ui_cards.py`
    (`TestChannelToolsCardExecuted`): row labels, two separate source and
    invert rows, displayed labels not ids, choice order, stored state values
    still ids, rule caption.
  - Parity entry for Channel Tools in `tests/test_parameter_parity.py`.
  - Saved-value test (P0-5 shape) in `channel_tools/tests/test_config.py` and
    the card/app-state test.
  - Run all of them on the current tree and record the failures.
- **CT-2 — Add the shared definitions.** Add
  `channel_tools/core/parameters.py` (single ordered definition of the five
  parameters and the rule caption, plus the display label <-> id maps). It reads
  labels, ids, orders and bounds from `channel_ops`; no new copy of the
  operation list. Remove the window's private `OPERATION_LABELS`,
  `CHANNEL_LABELS` and `INVERT_LABELS` maps from `channel_tools/app.py`; the
  card imports the same definitions.
- **CT-3 — Rebuild the window rows from the definitions.**
  - Build the scope row, operation, width, dual-mono source and invert rows in
    the shared order with the canonical labels and displayed choices.
  - Keep the stored ids in the values that reach the run and CLI path. Use the
    shared label <-> id binding so the widget shows labels while run arguments
    receive ids.
  - Keep the live rule caption, Guide links and their anchors as they are.
  - Restore all saved parameters through `channel_tools/utils/config.py`.
- **CT-4 — Rebuild the card rows from the definitions.**
  - Replace `Channel rule:` with `Operation:` and show the eight rule labels,
    not raw ids.
  - Replace `Width % (stereo width):` with `Width (percent):`; use the shared
    slider range 0–400, step 5, default 100 and label width 22.
  - Replace the combined `Source / invert side:` row with two rows:
    `Dual-mono source:` (`Left`, `Right`) and `Invert target:` (`Both sides`,
    `Left only`, `Right only`).
  - Keep the five card state variables as stored ids (the argv builder and
    `tests/test_driver_handshake_contract.py` rely on them). Bind each combobox
    through the shared label <-> id binding; a widget selection writes the id
    to the state variable; an external change (saved restore, test that sets
    the id) shows the matching label.
  - Refresh the rule caption on every choice change and on width changes; use
    the same width validation message as the window.
- **CT-5 — Unify the saved values (D3).**
  - Extend `channel_tools/utils/config.py` with load/save for width, source
    and invert under the key names above (the operation and scope keys already
    exist). Keep stored values as ids and the width as text.
  - Make the Master Driver stop saving its own copy of these five settings in
    `card_settings` (P0-5 mechanism). Seed the card variables from the tool
    config at start-up.
  - Add the one-time migration fallback from old nested `card_settings` values
    to the shared keys.
  - Prove both directions: set a value in the window, save, build a fresh card
    state and read the same value; set a value on the card, save, build a
    fresh window and read the same value.
- **CT-6 — Update the existing locks that pin the old card layout.**
  `master_driver/tests/test_ui_cards.py` (the Channel Tools fixture at around
  line 359 and the card class), `master_driver/tests/test_app_state.py` (card
  settings round-trip), `tests/test_driver_handshake_contract.py` (state values
  stay ids), `channel_tools/tests/test_app.py`. Confirm
  `tests/test_cli_preference_lock.py` still passes: the CLI still reads
  `load_operation` and still takes ids.
- **CT-7 — Update the guides.**
  `documentation/user_guides/individual_programs/channel_tools/Channel_Tools_User_Guide.md`
  already names `Operation:`, `Width (percent):`, `Dual-mono source:` and
  `Invert target:`; check the rule table and the default wording. Update the
  Master Driver guide if any sentence names the card's old `Channel rule:` row
  or its combined row. Regenerate the guide's `.docx` copy if the guide build
  produces it. Check the guide anchors used by `tests/test_guide_links.py`.
- **CT-8 — Gate and review.** Run the full gate; read both surfaces against the
  UI standing order; record the outcome, the tests added and any exception in
  the decision log. Commit the Channel Tools change set as the pilot.

**Done when:** the Channel Tools parity entry is green with no exception; both
surfaces show the five rows in the target table; the caption matches; saved
values round-trip across surfaces; the guides follow; the gate is green.

---

## Phase 2 — Wave 2: raw-id and high-value tools

Apply the Channel Tools pattern (definition module -> shared rows -> saved
store -> parity entry -> guides) to each tool. Each row is one work package and
one reviewable commit group.

| Item | Tool (audit) | Key work | Locks and tests |
|---|---|---|---|
| W2-1 | Track Splitter (§5.16) | Pick one output label for both (`Tracks go to:` is the window wording; state optionality in the same hint on both). Show friendly boundary labels (`Midpoint (half either side)`, `Cut at silence start`, `Cut at silence end`) in order, ids stored. Align the CUE checkbox wording. Add the required caption on the window (presence table). Align the Browse dialog title. | `track_splitter/tests/test_app.py`, `master_driver/tests/test_ui_cards.py`, parity entry |
| W2-2 | Tag-Based File Reorganizer (§5.13) | One destination label (`Destination Directory:` vs `Output Directory:`; use the canonical wording with a shared optional hint). Replace the raw `copy`/`move` combobox with the window's displayed `Copy`/`Move` values. Use the same multi-line pattern editor on both surfaces (card gains the multi-line box). Same grouping and order: destination -> action -> specific pattern -> various pattern; record the notebook-versus-stacked decision under D6/D4. Share pattern defaults. | `file_reorganizer/tests/test_app.py`, card lock, parity entry |
| W2-3 | CD Ripper (§5.4) | Format labels: `Output Format:` and title-case `FLAC`, `MP3`, `OGG`, `M4A`, `WAV`, `Opus` on both; stored ids unchanged. Align `Generate CUE sheet` vs `Write CUE sheet alongside ripped tracks` to one label. Same row grouping for Verify Rips / Test and Copy and for Read Mode / Read Attempts. Make `Output Directory:` one shared saved value and one layout. Decide the drive/track/metadata/Discogs controls per the presence table. Keep icon-prefixed action labels identical where they exist. | `cd_ripper/tests/test_app.py` (or the relevant UI test), `master_driver/tests/test_ui_cards.py`, parity entry |
| W2-4 | Album Art Normalizer (§5.1) | Show the same resolution stops on both: `600×600`, `800×800`, `1000×1000`, `1200×1200` (stored numbers unchanged), same default 800 and range caption. Share the scope preference. | `album_art_normalizer/tests/test_app.py`, parity entry |
| W2-5 | Music Format Converter (§5.5) | One label per row from the canonical window wording (`Output Directory:`, `Quality Preset:`, `Delete original files after successful conversion`, `Normalize MP3 output to target loudness`, `Target Loudness (LUFS):`, `Apply TPDF dither when reducing bit depth`), or the agreed exception. Resolve `If Output Exists:` under D5: either add `ask` to the card with a clear batch note or declare the GUI-only `ask` rule a named parity exception (reason: a batch cannot prompt); the card default must follow the decision. Put Rate Mode and Bitrate on one row on both. Add the bit-depth reset caption on both. | `music_format_converter/tests/`, converter card lock, parity entry |
| W2-6 | Audio Fingerprinter (§4.2) | Seven labels aligned to one wording (`fpcalc Binary (auto-detected if empty):`, `Look up tracks in the AcoustID database`, `Write AcoustID tags to matched files`, `Query MusicBrainz directly`, `Also write the retrieved ISRCs`, `Album Match`, `Min Score:`, `Max Length (sec):` — or the agreed canonical set). Set the max-length step to 1 on both. Mask the API key on the card and add Save/Clear/status; add a Browse button for `fpcalc`. Resolve the missing controls per the presence table; share scope and MBID region saved values. | `audio_fingerprinter/tests/`, card lock, parity entry |

---

## Phase 3 — Wave 3: remaining ENRICH tools

| Item | Tool (audit) | Key work |
|---|---|---|
| W3-1 | Metadata Scrubber (§4.1) | Align the lyrics switch wording. Resolve the custom-tag list per the presence table. Share scope and kept custom-tag saved values (one key each). |
| W3-2 | ReplayGain Analyzer (§4.3) | Align `Target LUFS Level` vs `Reference LUFS` to one label. Add the lossless MP3 switch to the card. Share the scope preference. |
| W3-3 | Album Genre Tagger (§4.4) | Align `Minimum Coverage (%)` vs `Min. Coverage %:` to one label. Share the scope preference. |
| W3-4 | Album Art Sync (§4.6) | Align `Embedded Res:` vs `Max Resolution:` and `Purge Hidden System Art` vs `Purge existing artwork first`. Resolve the window `Configuration` group (D6). Share the scope preference. |
| W3-5 | BPM Analyzer (§4.7) | Align the range label. Use the same control and bounds for workers on both surfaces (D2); keep the ProcessPoolExecutor caption on both or on neither. Share saved range, duration, parallel mode, workers and scope. |
| W3-6 | Key Detector (§4.9) | Align the duration label. Use the same control and bounds for analysis duration and workers on both. Share saved parallel mode, workers and scope. |
| W3-7 | Mood Analyzer (§4.10) | Same drift and fix as Key Detector, with the Mood wording. Share the same saved settings. |
| W3-8 | Lyrics Manager (§4.11) | Align the plain/unsynced checkbox wording. Use the provider combobox on both surfaces (card gains the list, window keeps it) instead of a free-text Entry. Use the same workers control and bounds. Share saved source, timeout, skip-existing, plain fallback, scope, parallel mode and workers. |
| W3-9 | Tempo Analyzer (§4.8) | Static parameters already match; add the parity entry and share the saved naming scheme and scope. |
| W3-10 | Genre Sync (§4.5) | Static parameters already match; add the parity entry and share the saved scope. |

---

## Phase 4 — Wave 4: remaining UTILITIES tools

| Item | Tool (audit) | Key work |
|---|---|---|
| W4-1 | Restoration (Declip) (§5.11) | Align the mode and six slider labels (sentence case, window wording): `Mode:`, `Clipping threshold:`, `Max plateau width (ms):`, `Click ratio over median:`, `Max click width (ms):`, `Minimum drift (cents):`, `Reverb time (s):`. Use one ordered stage-list editor on both surfaces (presence table), same stage caption and empty default. Resolve group headings under D6. Share the scope preference. |
| W4-2 | Spectral Repair (§5.12) | Align the time-range row (`Time (s):` with start/end, or one agreed row shape) and the `0 = to end` rule on both. Resolve the Regions list per the presence table. Resolve the `Selection and operation` heading under D6. |
| W4-3 | Tag Field Updater (§5.15) | Align the semantic pairs: `Saved group:` vs `Action group:`, `Rule template:` vs `Template:`, `Tag from filenames` switch wording, pattern-box label, blank-fill switch. Put the same order on both surfaces (Rule template -> Saved group -> Tag from filenames -> required hint -> pattern box -> Only fill blank tags, following the dependency rule after checking which control controls which). Use the same multi-line pattern editor and the same default pattern set on both. Show the same required hint and dry-run note on both. Resolve the `Load`/`Save as...`/`Edit...` row per the presence table. Share saved values. |
| W4-4 | Audio Joiner (§5.17) | Align `Join into:` vs `Output file (optional):` and the stream-copy wording. Use one ordered segment-list editor on both surfaces (presence table). Align the output Browse dialog title, filters and `.wav` handling. Gap and crossfade labels already match; keep them identical. |
| W4-5 | Stem Separator (§5.19) | Align the three labels that differ and remove leading spaces (`  Mix stem  ` and the related rows). Use the same grouping (`Output`, `Model and device`, `Stems`) on both or remove the headings from the window under D6. Keep the dependency order: output -> model and device -> stems -> mix. Replace the four-stem required caption with one caption built from the six-stem list and show it on both. Share the saved output folder and scope. |
| W4-6 | Waveform Editor (§5.20) | Align the edit-script field label and its position (`Edit script` vs `Edits (comma-separated):`). Add the three batch fields (in-place, output folder, output format) to the window (presence table). Declare the interactive editor controls on the card and in the guide. |
| W4-7 | Spectral Viewer (§5.9) | Align the time-window row: one `Time (s):` row with start/end on the card, matching the window. Fix the two colon-only labels (`Max frequency (Hz):`, `Colour map:`) by using the same colon rule on both. Resolve `Export folder (optional)` per the presence table. |
| W4-8 | Duplicate Finder (§5.10) | Align `Similarity threshold:` vs `Similarity (0.02–0.40):` (one label and one range hint on both) and `Quarantine folder:` vs `Quarantine folder (blank: default):`. Put captions in the same place (above or beside) and use the same grouping. Align `Browse...` vs `Browse`. |
| W4-9 | Library Statistics Dashboard (§5.8) | Align `Mode:` vs `Scan Mode:`, the five export labels (keep or drop `(optional)` on both), the Camelot label, and the group heading/position. |
| W4-10 | Artwork Extractor (§5.2) | Change `Also read sub-folders` to `Include subfolders` and move the scope switch to the same first position as the card (and the other tools). |
| W4-11 | CUE Sheet Generator (§5.6) | Align `Sheet file:` vs `Sheet file (optional):` to one label, with the optionality hint on both if the field is optional. |
| W4-12 | Pitch / Time (§5.18) | Align the radio option text (`Tempo`/`Pitch` vs `Tempo (rate)`/`Pitch (semitones)`) to one wording (D1). Decide whether the live `Setting:` caption belongs on both or neither; it is feedback, not an input. Slider labels already match. |
| W4-13 | Tag Editor (§5.14) | Add the card note from the presence table; add the guide sentence. The parity entry asserts no parameter rows on the card. |
| W4-14 | ASX Playlist Extractor (§5.3) | Static parameters already match; add the parity entry and confirm the scope default wording. |

---

## Phase 5 — Wave 5: UNDO and REFINE tabs

| Item | Tool (audit) | Key work |
|---|---|---|
| W5-1 | Audio Refinery (§6.2) | Show the three stage-mode selectors in the embedded tab from the same builder as the standalone Setup tab (presence table). Add a parity entry that builds the embedded tab and compares it with the standalone tab. |
| W5-2 | Undo Tag Edits (§6.1) | No parameters on either surface. Add a parity guard that fails if a parameter row appears on only one surface. |

---

## Phase 6 — Saved start-up values across the suite

Apply D3 to every tool. This phase also confirms the wave-level work in one
sweep. Each row needs one shared key per setting, read and written by both
surfaces through the tool's config module, with the old card copy migrated once.

| Tool (audit §2.1) | Settings to share |
|---|---|
| BPM Analyzer | Range min/max, analysis duration, parallel mode, workers, scope |
| Tempo Analyzer | Naming scheme, scope |
| Key Detector, Mood Analyzer | Parallel mode, workers, scope |
| Lyrics Manager | Lyric source, timeout, skip-existing, plain fallback, scope, parallel mode, workers |
| Metadata Scrubber | Scope; kept custom-tag list |
| ReplayGain Analyzer, Album Genre Tagger, Album Art Sync, Genre Sync, Restoration, Album Art Normalizer | Scope |
| Audio Fingerprinter | Scope; MBID region |
| Channel Tools | Operation, scope, width, source channel, invert target (done in Phase 1) |
| Stem Separator | Output folder, scope |
| CD Ripper | Output directory |

Steps:

- **SV-1 — Inventory.** Walk every card variable in `CARD_SETTING_NAMES` and
  every `suite_config.load_value` / `save_value` call in the tool packages.
  Produce the list of shared keys and owners. Record it in the decision log.
- **SV-2 — Move the remaining tools onto the P0-5 mechanism.** One commit
  group per tool; keep the key names stable; add the one-time fallback read
  from the old nested `card_settings` value.
- **SV-3 — Extend `CARD_SETTING_NAMES` / `suite_config` tests.**
  `master_driver/tests/test_app_state.py` and
  `audio_suite_shared/tests/test_suite_config.py`: a card variable declared
  external is not written into `card_settings`; a missing key falls back to the
  product default; migration copies the old value once.
- **SV-4 — Round-trip lock for every tool.** For each tool in the table, set a
  value on one surface, save, build the other surface fresh and assert the
  same displayed value. Add a sweep that fails if a shared key has two
  writers.

---

## Phase 7 — Guides, close-out and release

- **CL-1 — Full parity sweep.** Run `tests/test_parameter_parity.py` for all 33
  surfaces. Every entry is green or a named exception with a reason and audit
  reference. Re-read the audit matrix and mark each row resolved in this plan's
  decision log; do not edit the audit findings without the maintainer's
  approval (add a resolution appendix only if asked).
- **CL-2 — Guides and figures.** For every changed label, option word or
  layout, update the tool's user guide, the Master Driver user guide, the
  Suite Overview, the CLI reference where it quotes UI wording, and any guide
  figure or presentation slide that shows the old label (Field Order Follows
  Dependencies, "Lock the order and the pictures"). Regenerate the guide
  `.docx` copies if the documentation build produces them. Run the documentation
  locks (`tests/test_suite_docs_tool_coverage.py`, `tests/test_guide_links.py`
  and the docs build).
- **CL-3 — Records.** Update `CHANGELOG.md` and the guides' changelogs; add
  `Changed in <version>` notes to every touched `.py` file; check the release
  versions at cut time and record them in the decision log.
- **CL-4 — Gate and release.** Run the full gate. Record the final results and
  the release decision in the decision log. The audit report and this plan
  stay untracked until the maintainer asks for them to be committed.

---

## Tests and locks

New:

- `tests/test_parameter_parity.py` — the parity lock and its exception list.
- `audio_suite_shared/tests/test_parameter_spec.py` — the contract dataclasses.
- Per tool: `test_parameters.py` where a tool gains a `parameters.py` module;
  saved-value tests as named in each phase.

Existing locks to update in lockstep where a change touches them:

- `master_driver/tests/test_ui_cards.py` — card labels, rows and order.
- `master_driver/tests/test_app_state.py` — card settings save/load.
- `tests/test_driver_handshake_contract.py` — state values remain stored ids.
- `tests/test_cli_preference_lock.py` — CLI preference readers stay the same.
- `tests/test_guide_links.py` — guide anchors after label changes.
- `tests/test_recursive_scan_default.py` — shared scope defaults.
- `tests/test_shared_code_reuse.py` — if a helper moves into shared code.
- `tests/test_test_file_naming.py` — new test file names follow the naming
  table.
- `tests/test_suite_docs_tool_coverage.py` and the docs build — guide text and
  counts.

GUI test rules: build into the shared `parent` fixture, destroy what a test
builds, never leave widgets on the session root, and use `object.__new__` +
`MagicMock` for app methods that do not need real widgets (AGENTS.md, GUI
(Tkinter) Testing).

## Decision log

Record each confirmed decision, each exception added to the parity allowlist
(with its reason and audit reference), each red-then-green lock result, and each
guide/layout review outcome here as work lands.

- 2026-12-26: maintainer accepted D1–D6 with their recommended defaults and
  the presence table; work started on Phase 0 and the Channel Tools pilot
  only. Version marker for all touched files: `4.1.0`.
- D1 (standalone wording): Channel Tools uses the window's labels
  `Operation:`, `Width (percent):`, `Dual-mono source:` and
  `Invert target:`. The window's guide rule table keeps its short rule
  names; the control labels carry the full operation names.
- D2 (one control and bounds): the width entry in `ChannelToolsApp` and
  the card slider both use the window slider's 0–400, step 5 bounds from
  `channel_tools.core.parameters.WIDTH` (shared step constant in
  `audio_suite_shared.channel_ops.WIDTH_STEP_PERCENT`).
- D3 (one shared store): all five values Channel Tools either surface
  saved are top-level keys `channel_tools_operation`,
  `channel_tools_recursive`, `channel_tools_width`,
  `channel_tools_source_channel` and `channel_tools_invert`. The card
  declares `external_card_setting_names` so `suite_config` stops
  writing its own nested copy. Read fallback to the old nested
  `card_settings` value does not write on read; `save_card_settings` and
  `save_app_state` copy a legacy nested external value to its top-level
  key before rewriting the nested block. This avoids a write during
  import or a read-only open.
- D4 (same position): both surfaces show the five rows in order —
  `Include subfolders`, `Operation:`, `Width (percent):`,
  `Dual-mono source:`, `Invert target:` — with label width 22 and the
  rule caption last. Shared shell rows stay different.
- D5 (one-sided controls): no Channel Tools control is one-sided;
  the card's old combined `Source / invert side:` row was split into
  the two window rows.
- D6 (headings): Channel Tools has no group heading in either surface;
  the card keeps its existing sub-folder switch inside the card.
- CT-1 red-then-green: new parity/spec/config/window/card/app-state tests
  first failed with `ModuleNotFoundError: audio_suite_shared.parameter_spec`
  and `ImportError: cannot import name 'parameters' from
  'channel_tools.core'`; after implementation the focused set (89 tests)
  passes. Existing locks updated: Channel Tools card class and state
  fixture, `test_recursive_scan_default.py` loader check,
  `tests/test_release_notes.py` baseline `559c9e5` marker
  `Changed in 4.1.0`.
- Parity registry: Channel Tools (`§5.7`) is compared live and matches
  the five-row canonical contract with no exception. The other 32
  surfaces remain named `deferred` entries with their audit section and
  the phase that will migrate them; no allowlist exception was added.
- Guide/layout review: both guides name the five shared rows and say the
  choices are saved and shared between the window and the card; guide
  anchors used by `test_guide_links.py` are unchanged. No visual
  screenshot review was taken; the layout is checked by widget-order and
  label/bounds tests on both surfaces.
- CT-8 gate and commit result: `python -m compileall -q -f .`, `ruff check .`,
  `ruff format --check .` and `python -m mypy .` pass. Bandit reports 0 High, 0
  Medium (90 Low; its exit status is 1 for the Low findings only). Full `pytest`
  ran 16,749 passed, 2 skipped, 5 failed. Two failures were fixed after the run
  and their focused tests re-run green: `tests/test_api_reference.py` now sees
  `audio_suite_shared.parameter_spec` in `documentation/docs/api.md`, and
  `utilities/tests/test_changed_in_budget.py` passes after a deliberate
  `--record` of the 4.1.0 note ceiling (`tests/data/changed_in_baseline.json`).
  The remaining three failures are in `utilities/tests/test_generate_buyer_presentation.py`
  and are outside this pilot: the generated buyer deck and ignored local
  `sale/` pack carry the 893-commit figure while HEAD is 894, the ignored sale
  pack was already stale against the untracked audit and plan Markdown files,
  and the new shared code moves production lines from 193k to 194k. The sale
  pack and presentation generator were not edited; this was recorded as a
  pre-existing/out-of-scope gate failure. The Channel Tools change set is
  committed as the pilot; the audit and this plan stay untracked.

- W2-1 red-then-green: the new parity, window, card and shared-preference
  locks first failed collection on the missing `track_splitter.utils.config`
  and failed 17 assertions across `tests/test_parameter_parity.py`,
  `track_splitter/tests/test_app.py`, `master_driver/tests/test_ui_cards.py`
  and `master_driver/tests/test_app_state.py`; after the shared definitions,
  config store, window/card alignment and app-state seed, the focused set
  (102 tests) passes.
- W2-1 decisions: both surfaces show seven rows in order - `Tracks go to:` with
  the same optional hint, the three existing sliders, `Boundary:` with
  `Midpoint (half either side)`, `Cut at silence start` and `Cut at silence
  end` while keeping stored ids `midpoint`, `start` and `end`, `Naming
  pattern:` with `Required — enter a naming pattern.` and the tool's invalid
  reason, and `Write a CUE sheet describing the source's track starts`; both
  Browse dialogs use `Select Track Splitter Output Folder`. All seven values
  use the shared top-level `track_splitter_*` keys with nested `card_settings`
  fallback; the card traces save changes and the window saves on run start.
  Track Splitter becomes a live parity entry; no allowlist exception added.
- W2-1 guide/layout review: Track Splitter guide names the exact boundary
  choices (and matches the planner's silence ownership), the optional output
  hint, the required naming caption and the shared store; Master Driver guide
  names the seven card rows and shared saved values. Guide anchors are
  unchanged; both `.docx` files were regenerated and Track Splitter's three tab
  figures were recaptured and the Setup figure was inspected. Widget-order,
  label/bounds, caption and round-trip tests cover both surfaces.
- W2-1 gate and commit result: committed as `1b60307` on `main`. Full
  `pytest` ran 16,786 passed, 2 skipped and 38 deselected (coverage 91.61%);
  `compileall`, `ruff check`, `ruff format --check`, bare `mypy`, guide hygiene
  and buyer locks pass. Bandit reports 0 High, 0 Medium (94 Low). Audit fixes
  and figure refresh are included; audit and plan files stay untracked.
- W2-1 review follow-up: removed the unused `BOUNDARY_DISPLAY` copy and
  derived `STATE_VARIABLES` and `EXTERNAL_CARD_SETTINGS` from `PARAMETERS`;
  collapsed the slider config wrappers and card trace blocks into shared
  helpers, and made the guides' shared-settings wording plainer.
- W2-2 red-then-green: the new `file_reorganizer/tests/test_parameters.py`
  failed collection with `ImportError: cannot import name 'parameters' from
  'file_reorganizer.core'`; in the same red run 9 assertions failed across
  `tests/test_parameter_parity.py` (3), `master_driver/tests/test_app_state.py`
  (4) and `audio_suite_shared/tests/test_suite_config.py` (2), with 5 passing.
  After the shared definitions, config store, window/card alignment and
  app-state seed, the focused sets pass: 77 window/card/per-setting locks,
  35 parity/state/shared-store locks, 21 utility card option-parity locks, the
  full parity file (12 tests), and 328 guide-link and changelog checks.
- W2-2 decisions: both surfaces show four rows in order - `Destination
  Directory:`, `Action:`, `Specific Artists Pattern:` and `Various Artists
  Pattern:` - with no group headings (notebook and radio group removed under
  D6/D4). The destination is required, so its shared hint is the required
  caption (not an optional hint): the card's existing sentence shows in red
  only while the folder is blank, and the blank launch message is
  `Destination Directory is required — choose a destination folder.` Both
  Browse dialogs use `Select Destination Directory`. `Action:` is a read-only
  combobox showing `Copy` and `Move` while storing `copy` and `move`; both
  pattern boxes are stacked multi-line `tk.Text` editors using the same
  `DEFAULT_SPECIFIC` and `DEFAULT_VARIOUS` templates on both surfaces. The
  four saved keys stay `file_reorganizer_dest_dir`, `file_reorganizer_action`,
  `file_reorganizer_specific_pattern` and
  `file_reorganizer_various_pattern`, shared top-level with `legacy_key` /
  `external_card_setting_aliases` fallback to old nested `card_settings`
  values; card state variables stay `file_reorg_*`. Tag-Based File
  Reorganizer is a live parity entry alongside Channel Tools and Track
  Splitter; no allowlist exception was added.
- W2-2 guide/layout review: the File Reorganizer guide names the Action
  drop-down, the two stacked multi-line pattern boxes, shared defaults and
  shared saved store, the card rows, the shared Browse title, the required
  caption and the new blank message; the Master Driver guide names the four
  card rows and shared saved values. Both `.docx` files were regenerated.
  File Reorganizer's three figures were recaptured and the Setup figure was
  inspected: Destination Directory row, Action combobox showing Copy with
  Guide: Mode beside it, and Specific Artists Pattern / Various Artists
  Pattern stacked multi-line boxes, with no headings and the canonical labels.
  Widget-order, caption, Browse-title and round-trip tests cover both surfaces.
- W2-2 gate and commit result: compileall exited 0; ruff check and ruff format --check passed (1,309 files formatted); bare mypy passed (679 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 16,814 passed, 2 skipped, 38 deselected (coverage 91.61%); guide-links, changelog, changed-in budget, release-note and buyer locks passed, with sale-pack deck and PDFs rebuilt; committed locally as `62acd5f` on `main` (not pushed); audit follow-up fixed the sale-pack dates and exact figures, corrected the guide Mode wording, derived config keys from the shared specs and used the shared destination caption predicate on the card, rechecked with the focused locks, compileall, ruff and mypy, and committed locally as `1b952a5`. Cleanup follow-up extracted the shared choice-row frame builder, reduced load_settings to one legacy migration check before reading the values, refreshed the buyer figures (194,775 production lines, 443,937 total) and sale-pack PDFs, with focused locks, compileall, ruff and mypy passing; committed locally as `1b1dca5`. Cleanup review shortened the choice-row helper docstring, folded action validation into the shared text loader by removing the separate action loader, refreshed the buyer figures (194,757 production lines, 443,919 total) and sale-pack PDFs, verified LF endings and focused checks, and committed locally as `f78b2c6`; the review also corrected the `config_path` docstring to say `load_settings` passes it to the legacy migration, committed locally as `8649265`. - W2-3 decisions: batch args (`_build_cd_ripper_args` / `_VALUE_OPTIONS`) take no drive argument, so the CD drive choice stays interactive-only (card note plus guide sentence); the window track tree needs a read disc and stays interactive-only, while the card keeps its batch `--tracks` filter as `Tracks:` with an optional hint. MusicBrainz/Discogs lookups and album metadata editing are interactive-only (card note plus guide sentence). Labels and order: `Tracks:` (card only), `Output Directory:`, `Output Format:` with title-case `FLAC`, `MP3`, `OGG`, `M4A`, `WAV`, `Opus` bound to the stored lowercase ids, `Quality:` (format-dependent slider, so `QUALITY_LABEL`/`QUALITY_KEY` plus `quality_choices()`/`quality_range_text()` rather than a fixed `ParameterSpec`), `Write CUE sheet alongside ripped tracks`, `Verify Rips:`, `Test and copy (verify all tracks first)`, `Read Mode:`, `Read Attempts (Paranoid only):`, one control per row on both surfaces. All nine settings move to shared top-level keys that keep the old nested card variable names (`cd_ripper_output_dir`, `cd_ripper_format`, `cd_ripper_quality`, `cd_ripper_cue`, `cd_ripper_verify`, `cd_ripper_test_and_copy`, `cd_ripper_read_mode`, `cd_ripper_read_attempts`, `cd_ripper_tracks`), so legacy nested fallback needs no aliases; both surfaces load and trace-save them. Both Browse dialogs use `Select CD Ripper Output Directory`. CD Ripper is a live parity entry alongside Channel Tools, Tag-Based File Reorganizer and Track Splitter; no allowlist exception was added. - W2-3 guide/layout review: the CD Ripper guide names the shared saved folder, the card note rule, the shared labels and own rows for Test and copy and Read Attempts; the Master Driver guide describes the card rows, labels, shared saved values and the card note. Both `.docx` files were regenerated. CD Ripper's three figures were recaptured (capture overrides `load_shared_preference` so the figure shows defaults) and the Setup figure was inspected; Setup top padding and format-row padding are trimmed so the bottom Guide link still fits the 900x950 figure after the two extra rows. Widget-order, label, caption, Browse-title, dependency and round-trip tests cover both surfaces. - W2-3 focused tests: the new `cd_ripper/tests/test_parameters.py`, `TestSharedPreferences` in `cd_ripper/tests/test_cd_ripper_config.py`, the W2-3 window/card locks, `TestCdRipperSharedPreferences`, the full parity file (CD Ripper now live) and the guide, CLI-lock and shared-row locks pass (1,807 focused tests plus 419 guide/changelog/budget checks). - W2-3 gate and commit result: no separate red run was captured before implementation. compileall exited 0; ruff check and ruff format --check passed (1,312 files formatted); bare mypy passed (681 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 16,841 passed, 2 skipped, 38 deselected (coverage 91.63%); focused parameter-parity, guide, changelog, changed-in budget, release-note and buyer locks passed, with sale-pack deck and PDFs rebuilt; the work was committed locally as `76fe331` on `main` (not pushed). The single audit follow-up moved the shared quality-slider and dependency-row builders into `cd_ripper/ui/rows.py`, redirected the CD Ripper test lock path, added read-attempts normalisation with a test, removed a redundant format-change call and refreshed the buyer figures and sale pack, rechecked with the focused locks, compileall, ruff, mypy and bandit, and committed locally as `3ea36d5`. - W2-4 decisions: `album_art_normalizer/core/parameters.py` holds the two ordered specs: `RECURSIVE` (switch `Include subfolders`, saved key `art_normalizer_recursive`) and `RESOLUTION` (new `choice_slider` kind, label `Embedded Image Resolution:`, stops 600×600, 800×800, 1000×1000, 1200×1200 built from `ART_EMBED_SIZE_CHOICES`/`ART_RESOLUTION_LABELS`, stored ids 600/800/1000/1200, default 800, range caption `600 to 1200 px`, saved key `art_normalizer_size`). The window keeps the display label and `--size` while the card state and `--size` keep the stored number; `spec_choice_slider_row` shows choice labels and writes stored ids (stored var exposed as `_bound_stored_variable`), `_card_base.add_spec_choice_slider_row` wraps it, and the card is rebuilt with `build_card_shell` (scope row first, Overview Guide link, resolution row, write traces). The two shared values use top-level keys equal to the card variable names, so no aliases are needed; both surfaces load them, the card trace-saves and the window saves on run start, and the old nested `card_settings` fallback migrates on the next save. `AppState` seeds both variables and declares both externally persisted; an unknown saved size falls back to 800 and `--size` overrides the saved value. Album Art Normalizer is a live parity entry alongside CD Ripper, Channel Tools, Tag-Based File Reorganizer and Track Splitter, and the parity `Control` gained `value_text` so the shown resolution label is compared; no allowlist exception was added. - W2-4 guide/layout review: the Album Art Normalizer guide says the resolution and scope are saved as shared values when a run starts, and the Master Driver guide describes the card rows in window order (**Include subfolders** first, then **Embedded Image Resolution:** over 600×600 to 1200×1200, opening at 800×800 with the 600 to 1200 px span, storing the pixel number for `--size`). Both `.docx` files were regenerated. All three figures were recaptured and the Setup figure was inspected: Include subfolders leads the body, the resolution row shows 800×800 above its slider and 600 to 1200 px at its right, and the labels match the card. - W2-4 honest red note: no separate red run was captured before implementation; the new parity, card and saved-value locks were written beside the shared definitions and passed when first run. - W2-4 gate and commit result: compileall exited 0; ruff check and ruff format --check passed (1,316 files formatted); bare mypy passed (683 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 16,883 passed, 2 skipped, 38 deselected (coverage 91.64%); the changed-in baseline recorded 4.1.0 at 97 note lines (total 4,523); focused locks passed (1,325 tests, plus the buyer suite), with buyer figures refreshed (195,596 production lines, 250,557 test lines, 446,153 total; 16,923 collected tests; 591 modules; 61,802 markdown lines; replacement range £287k - 837k, central ~446k) and sale-pack deck and PDFs rebuilt; committed locally as `d8e5dea` on `main` (not pushed). The single audit follow-up corrected the guide's save timing, extracted `_bind_spec_choice_variables` shared by the combobox and slider rows, derived the resolution lookups from the shared spec, reused the package scratch-config fixture, rechecked compileall, ruff, mypy and bandit, passed 944 focused tests, refreshed the buyer figures and sale pack, and committed locally as `88037a7`. - W2-5 decisions: `music_format_converter/core/parameters.py` holds the fourteen ordered specs (`OUTPUT_DIR`, `OUTPUT_FORMAT`, `OVERWRITE`, `COPY_STREAM`, `QUALITY`, `RATE_MODE`, `BITRATE`, `SAMPLE_RATE`, `RESAMPLER`, `BIT_DEPTH`, `DELETE_ORIGINALS`, `NORMALIZE_MP3`, `TARGET_LUFS`, `DITHER`), `CARD_OVERWRITE`, `PARAMETERS`, `OUTPUT_DIR_DIALOG_TITLE`, `DELETE_WARNING`, `OVERWRITE_CARD_NOTE`, the two range captions and `bit_depth_reset_caption()`; both surfaces show the canonical labels `Output Directory:`, `Quality Preset:`, `Delete original files after successful conversion`, `Normalize MP3 output to target loudness`, `Target Loudness (LUFS):` and `Apply TPDF dither when reducing bit depth`, with no `Post-Conversion Options:` heading (D6), no `Include subfolders` and the red delete warning drawn with theme-aware `styles.COLOR_ERROR`. `music_format_converter/ui/rows.py` adds `encoding_row()` (Rate Mode and Bitrate side by side in labelled cells) and `bind_bit_depth_state()` (shared enable, reset to auto and amber `bit_depth_reset_caption(chosen, fmt)`); both surfaces build from the shared specs and `audio_suite_shared.ui_rows` builders, with the Sample Rate, Resampler and Bit Depth label columns at 22 and Target Loudness at 24. `If Output Exists:` is the named GUI-only parity exception (`ParityException`/`PARITY_EXCEPTIONS`, reason: a batch cannot prompt, audit §5.5): the window offers Ask/Replace/Skip/Rename with Ask as default, the card offers Replace/Skip/Rename with Replace as default and `OVERWRITE_CARD_NOTE`, and both save `converter_overwrite`. The standalone window and the Master Driver host Browse dialog both read the shared `Select Output Directory` title; the card keeps its `converter_*` state variables and host `on_browse_output` callback, so no shared store is required; the dither guide link is `Guide: Dither`; `audio_suite_shared/guide_links.py` anchors and labels follow the canonical wording. - W2-5 guide/layout review: the Music Format Converter guide and the Master Driver guide describe the canonical labels, the card overwrite note and the amber bit-depth caption, and both `.docx` files were regenerated. All three converter figures were recaptured and the Setup figure was inspected: Output Directory first, Quality Preset, Rate Mode and Bitrate on one row, labels on the 22-character column, the red delete warning, the canonical labels and no heading, with no clipping. The parity entry is live, guide-link anchors and labels were updated, and the MFC-05 keep-list path follows `parameters.DELETE_WARNING`. - W2-5 honest red note: no separate red run was captured before implementation; the new parity, row, parameter and card locks were written beside the shared definitions and passed when first run. - W2-5 gate and commit result: compileall exited 0; ruff check and ruff format --check passed (1,320 files formatted); bare mypy passed (685 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 16,909 passed, 2 skipped, 38 deselected (coverage 91.64%); the changed-in baseline recorded 4.1.0 at 118 note lines (total 4,535); focused locks passed (1,548 tests, including the buyer suite), buyer figures are current (195,758 production lines, 251,448 test lines, 447,206 total; 16,949 collected tests; 13,582 test functions; 593 modules; 61,852 markdown lines; 1,757 files; replacement range £287k - 839k, central ~447k) and the sale-pack deck and PDFs were rebuilt; committed locally as `0668504` on `main` (not pushed). The single audit follow-up pointed the two delete-warning test assertions at `styles.COLOR_ERROR`, added the §5.5 audit reference to the parity exception reason, aligned the window Sample Rate and Bit Depth slider label columns to the card's 22 (Setup figure recaptured and guide `.docx` rebuilt), removed the stale `DELETE_WARNING_COLOR` mention from `TECHNICAL_CHANGELOG.md`, and rechecked the gate. - W2-6 red-then-green: the new `audio_fingerprinter/tests/test_parameters.py` and `test_rows.py` failed collection with `ImportError: cannot import name 'parameters' from 'audio_fingerprinter.core'`; the UI/state/runner red run had 14 failed and 51 passed. After implementation the Audio Fingerprinter window/card/state/runner/CLI suites passed, followed by the full focused set (1,727 passed) and, after the audit fixes below, the reshaped focused set (1,683 passed) plus the buyer suite (11 passed). - W2-6 decisions: `audio_fingerprinter/core/parameters.py` holds the fourteen ordered specs (`RECURSIVE`, `FPCALC`, `LOOKUP`, `API_KEY`, `WRITE_TAGS`, `WRITE_MBIDS`, `MBID_REGION`, `MUSICBRAINZ`, `WRITE_ISRC`, `SUBMIT_ISRC`, `MB_TOKEN`, `ALBUM_MATCH`, `MIN_SCORE`, `MAX_LENGTH`), `STATE_VARIABLES`, `EXTERNAL_CARD_SETTINGS`, `CARD_SETTING_ALIASES` and the shared `FPCALC_DIALOG_TITLE`/`FPCALC_FILETYPES`; `audio_fingerprinter/ui/rows.py` holds the one `switch_row`, `secret_row`, `fpcalc_row` and `bind_dependency_rows` used by both surfaces. Both surfaces show the same fourteen rows in the audit's order with the canonical labels, Max Length stepping by 1 second, masked API key and MusicBrainz token fields with Save/Clear/status (the captions come from `describe_source()`), the shared `Select fpcalc Executable` Browse dialog and the card's new MusicBrainz identifier, MBID Region, ISRC submission, token and Album Match controls. Dependencies are enforced on both surfaces: Write MBIDs greys out without Write AcoustID tags; Write ISRCs greys out without both Write AcoustID tags and Query MusicBrainz directly; Submit ISRCs greys out without Query MusicBrainz directly; turning a prerequisite off clears the dependent switch. The scan scope (`fingerprinter_recursive`, legacy window `fingerprint_recursive` and nested card key) and MBID region (`mbid_region`, legacy nested `fingerprinter_mbid_region` via `CARD_SETTING_ALIASES`) are shared saved values seeded into `AppState` and written on card traces; the card's old plaintext `fingerprinter_api_key` setting is no longer in `CARD_SETTING_NAMES`, and `api_key.adopt_legacy_card_key()` on `AppState` startup encrypts any legacy nested plaintext key unless an encrypted key already exists and then removes the plaintext copy. Existing stored ids, argv and CLI flags are unchanged; `--album-mode`/`--no-album-mode` is parsed and passed through, and the card's runner emits `--submit-isrc`/`--no-submit-isrc` and `--album-mode`/`--no-album-mode`. `normalize_mbid_region()` accepts only two ASCII letters. `add_scope_row` keeps the literal `fingerprinter_recursive` name because the enrich-tab AST lock reads that spelling. - W2-6 guide/layout review: the Audio Fingerprinter guide lists the GUI controls in the window's order (Include subfolders first), names the masked credential rows, Save/Clear/status, greyed dependent switches, shared scope/region, shared fpcalc Browse dialog and plaintext-key migration; the Master Driver guide names the same card rows and shared values. Both `.docx` guides were regenerated. All three Audio Fingerprinter figures were recaptured and the Setup figure was inspected: the canonical labels, masked API-key and token rows with status captions, MBID Region, Album Match, one-second Max Length slider and the greyed Write MBIDs/Write ISRCs/Submit ISRCs switches are visible with no clipping. Widget order, dependency states, caption, Browse-title and round-trip tests cover both surfaces; the parity entry is live. - W2-6 audit and buyer refresh: the single audit pass found four useful fixes, all made: legacy plaintext card API-key migration; greyed dependent switches with clear-on-prerequisite-off and shared rules/tests; ASCII-only MBID region validation; and the new row tests moved to the shared Tk `parent` fixture. Guide bullet order and the `PLAN_2026-12-16` Audio Fingerprinter line citations were also corrected. The buyer presentation and sale pack sources, deck and PDFs were refreshed with the measured tree: 196,332 production lines, 252,715 test lines, 449,047 total Python lines, 17,026 collected tests, 13,659 test functions, 596 test modules, 61,920 Markdown lines, 1,762 project files and replacement range £289k - 842k (central ~449k); `SUPERSEDED_FIGURES` gains the W2-5 values. - W2-6 gate and commit result: compileall exited 0; ruff check and ruff format --check passed (1,325 files formatted); bare mypy passed (687 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 16,984 passed, 2 skipped and 38 deselected (coverage threshold met). That run exposed two documentation hygiene failures: four rotated `setup_tab.py` line citations in `PLAN_2026-12-16_ui_explanations_to_guides.md` and the Audio Fingerprinter `.docx` still holding the pre-audit figures; both were fixed and their focused check reran 30 passed. The changed-in baseline recorded 4.1.0 at 139 note lines (total 4,554). Committed locally as `669882f` on `main` (not pushed); audit and plan files stay untracked apart from this plan's committed decision log. - W2-6 follow-up — Audio Fingerprinter Max Length (121 vs 120): the old Master Driver card's step-5 slider could not hold the 120-second default and saved 121 in nested card_settings; the card restored that saved 121 while the standalone window ignored the saved value and opened at its 120 default. Fix: fingerprinter_max_length is now a shared top-level preference in EXTERNAL_CARD_SETTINGS, with load/save/normalize and a once-only legacy migration in utils/prefs.py; AppState seeds the card and migrates an old nested 121 to 120 (a deliberate old-card 121 cannot be distinguished and opens as 120; other legacy values are preserved and a new explicit 121 survives), the window opens on the saved value and saves it on run start, and the card traces changes. Typed whole numbers on whole-step StringVar sliders now stay integer text (ui_rows.py), fixing typed Max Length input, and _parse_max_length delegates to the shared normalizer. Tests cover preferences, migration, both startup paths, card/window parity and typed entry; both guides, changelogs, guide DOCX files, changed-in baseline (4.1.0 at 141 note lines, total 4,556) and the buyer deck/sale pack (196,452 production lines, 252,917 test lines, 449,369 total Python lines, 17,040 collected tests, 13,673 test functions, 596 test modules, 61,932 Markdown lines, replacement range £289k - 843k, central ~449k) are updated and the sale PDFs were rebuilt. The single audit pass found the lone carriage returns in the two changelogs, a stale card docstring, duplicated legacy lookup, duplicated window parsing and missing window-startup tests; all were fixed. Gate: compileall exited 0; ruff check and ruff format --check passed (1,325 files formatted); bare mypy passed (687 source files); bandit reported 0 High, 0 Medium (94 Low); bare pytest ran 17,000 passed, 2 skipped and 38 deselected (coverage 91.69%); focused guide, changelog, buyer, changed-in and plan-citation locks passed.

## Not in this plan

- Rewording the shared shell (presets row, run controls, guide links, card
  header).
- Changing which operations exist, their audio maths, or their CLI flags.
- Redesigning the palette, theme or typography.
- Auditing plugin cards.
- Committing or editing `AUDIT_2026-12-26_parameter_consistency.md` (unless
  the maintainer asks for a resolution appendix). - Audit decisions: the Max Length 121/120 mismatch prompted a full audit of the six paired live tools and the shared parameter helpers. The converter now has one shared store for all fourteen settings (music_format_converter/utils/config.py) with legacy nested-card fallback, canonical target-loudness/bitrate values, both surfaces loading and trace-saving them, a card Ask-to-Replace mapping, output-format choices and CLI validation sharing ALL_OUTPUT_FORMATS, and a card folder scan mirroring the window warning, colour, fallback list and selection plus startup scanning. Audio Fingerprinter now owns all twelve non-credential settings in utils/prefs.py with legacy fallback and normalization, explicit STATE_VARIABLES and EXTERNAL_CARD_SETTINGS, shared load/trace/save across window, card and AppState, startup migration of old nested region and Max Length keys, CLI given-flag tracking, --no-write-tags, Click-range threshold/Max Length checks and folder-only launches that preserve saved preferences. Track Splitter and Channel Tools normalize saved and typed slider text to whole steps and apply CLI flags only when given (mode included); Album Art Normalizer recursive is tri-state so an omitted flag keeps saved scope; CD Ripper commits canonical Read Attempts text on FocusOut/Return/_proceed, traces and saves the window output folder and aligns Browse initialdir with the saved path. Shared ParameterSpec now rejects a choice or slider default outside its choices/stepped range and ui_rows Decimal snapping keeps typed whole numbers integer text. New and expanded tests cover converter config and card/window parity, all twelve fingerprinter prefs and flag gating, canonical slider text, CD read-attempt commit/output-dir tracing, external-card-setting parity for every live tool and shared default validation. Guides for the seven changed surfaces and Master Driver were updated and their DOCX files rebuilt; both changelogs, the changed-in baseline (4.1.0 at 183 note lines, total 4,598), buyer figures (197,426 production lines, 254,479 test lines, 451,905 total, 17,121 collected tests, 597 test modules, 62,063 Markdown lines, replacement range £291k - 847k, central ~452k) and the sale-pack deck/PDFs were refreshed. Audit follow-up fixed the reproduced lifecycle gaps: startup traces now install after CLI apply, run-start bulk saves are removed, converter deferred folder scans keep saved or explicit formats and suppress their fallback saves, CD Ripper launcher pre-fill suspends trace writes, and fingerprinter/converter CLI defaults and validation derive from shared ParameterSpecs including off-step rejection. Root-cause prevention rules for the remaining plan work: use one ParameterSpec source for defaults, choices, bounds and validators; track explicit given flags and launch mode so overrides are run-only; install persistence only after CLI apply and never bulk-save at run start; suspend saves around launcher pre-fill; and test with real windows that pump idle and assert saved JSON stays unchanged, plus lifecycle tests that user edits still persist. These rules are now recorded in AGENTS.md (Shared Config Pattern) and CONTRIBUTING.md so later plan waves read them before touching parameters. Final gate: compileall, ruff check, ruff format --check, bare mypy and bandit 0 High/0 Medium passed; bare pytest 17,081 passed, 2 skipped, 38 deselected. The real audio_suite_config.json was not edited; migration is code-only.  - W3-1 decisions: Metadata Scrubber's window and Master Driver card use one ordered four-switch set from metadata_scrubber/core/parameters.py: Include subfolders (default DEFAULT_RECURSIVE_SCAN), Preserve Lyrics (USLT/SYLT), Preserve Album Artist (TPE2) and Preserve Embedded Art (APIC) (all default True). The four saved keys are metadata_scrubber_recursive, metadata_scrubber_preserve_lyrics, metadata_scrubber_preserve_album_artist and metadata_scrubber_preserve_embedded_art, alongside the existing metadata_scrubber_kept_tags checklist key; metadata_scrubber/utils/config.py loads and saves them through suite_config.load_shared_preference with the old nested card_settings keys as legacy fallbacks, and the card's old lyric wording is gone. The custom-tag checklist stays interactive-only in the window because the batch handshake has no kept-tag flag; the card carries CUSTOM_TAGS_CARD_NOTE naming the window checklist, both guides say custom tags are chosen in the window and the batch still uses the checklist's saved selection, and --keep-tags remains a run-only override. Explicit CLI/driver overrides are run-only: ScrubberArgs and the Click preservation options derive defaults from the shared specs; cli_args.py records recursive_given and preserve_*_given with last spelling winning; app.py applies only given switches before installing write traces, passes apply_app_specific=False, and no longer saves scope at run start, so folder-only launches keep saved values and user edits persist. UI/guide review: both surfaces show the same switch rows, order and labels and the wrapped card note; the window's labels and Setup figure were already canonical so no image recapture was needed, and the card is not in a guide figure. New metadata_scrubber/tests/test_parameters.py and test_config.py plus expanded app, CLI, card, AppState, parity, recursive-default and guide locks cover shared values, legacy fallback, given flags, positive and negative/mixed overrides, deferred-scan no-write, user edits, CLI defaults, card note and order; the red run before implementation was 3 collection errors. Guides and their DOCX files were rebuilt; CHANGELOG.md and TECHNICAL_CHANGELOG.md were updated; the stale setup_tab citation in PLAN_2026-12-16_ui_explanations_to_guides.md was corrected; buyer figures and the sale pack (197,757 production lines, 255,287 test lines, 453,044 total, 17,154 collected tests, 13,770 test functions, 599 modules, 62,118 Markdown lines, 1,769 project files, replacement range £291k - 849k, central ~453k) were refreshed and the deck and PDFs rebuilt; the changed-in baseline records 4.1.0 at 205 note lines (total 4,619). The first bare run exposed the enrich-tab frozen scope-map lock after scrubber_card switched to the shared mapping; the card now names scrubber_recursive for that AST lock, and the single audit pass also derived CLI defaults from the specs, shared the SWITCH_SAVERS/trace helper and recursive loader, narrowed the rows docstring, added positive and mixed override locks, repaired the test_ui_cards docstring, removed dead scaffolding and added the batch kept-tag sentence to the Master Driver guide. Gate: compileall exited 0; ruff check and ruff format --check passed (1,332 files formatted); bare mypy passed (691 source files); bandit reported 0 High, 0 Medium (95 Low); bare pytest ran 17,114 passed, 2 skipped, 38 deselected (coverage 91.74%). The real audio_suite_config.json was not edited; migration is code-only. Plan stays 617 CRLF lines. - W3-2 decisions: one parameter definition in replaygain_analyzer/core/parameters.py owns the four ordered controls (RECURSIVE, TARGET_LUFS, TAG_MODE, APPLY_GAIN), the shared saved keys, the window/card variable maps, legacy card aliases and normalizers; the standalone window and the Master Driver card share all four values through replaygain_analyzer/utils/config.py (suite_config.load_shared_preference with the old nested card keys as fallback) and install write traces after CLI handling so user edits save while CLI and launcher flags stay run-only. The canonical label is Target LUFS Level: with the five stops -12, -14, -16, -18 and -23, the -23 to -12 span caption and the Auto/ReplayGain/R128 Tag format choices; the card gains Apply track gain losslessly to MP3 files and the driver emits --apply-gain or --no-apply-gain. The window parser records target_lufs_given, recursive_given, apply_lossless_gain_given and tag_mode_given, reads the display-only Clear Logs and Parallel flags wherever they appear (the driver appends them after the card options), and passes apply_app_specific=False so folder-only launches keep saved values; start_processing no longer saves at run start, and the deferred auto-start keeps explicit CLI values without writing the store. ReplayGain Analyzer joins the driven handshake table with a real builder-to-parser round-trip lock; the card scope label comes from the shared spec and rebuilding the card does not stack preference traces. Guides for ReplayGain Analyzer and Master Driver, the Setup figure, both changelogs, buyer figures, sale PDFs and the changed-in baseline are refreshed; the single audit pass found and the follow-up fixed the display-flag parse order, added the round-trip lock, the spec-owned scope label and idempotent card traces. Gate: compileall exited 0; ruff check and ruff format --check passed (1,337 files formatted); bare mypy passed (694 source files); bandit reported 0 High, 0 Medium (95 Low); bare pytest ran 17,166 passed, 2 skipped, 38 deselected (coverage 91.76%). The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-3 decisions: one parameter definition in album_genre_tagger/core/parameters.py owns the two ordered controls (RECURSIVE, MIN_COVERAGE), the shared saved keys, the window/card variable maps, legacy card aliases and the coverage normalizer; both the standalone window and the Master Driver card share every value through album_genre_tagger/utils/config.py (suite_config.load_shared_preference with the old nested card keys as fallback) and install write traces after CLI handling so user edits save while CLI and launcher flags stay run-only. The canonical label is the window wording Minimum Coverage (%): (the card's old Min. Coverage %: label is gone), with bounds 0-100 and default 50; both surfaces save album_genre_recursive and album_genre_coverage. The window parser records coverage_given and recursive_given with last spelling winning, applies only given switches, passes apply_app_specific=False so folder-only launches keep saved values, no longer saves scope at run start, and validates coverage in start_processing through slider_value_error from the same spec; the deferred auto-start keeps explicit CLI values without writing the store. Album Genre Tagger joins the driven handshake table with a real builder-to-parser round-trip lock; the card scope label comes from the shared spec and rebuilding the card does not stack preference traces. UI/guide review: both surfaces show the same switch and slider rows, order and wording; the standalone layout keeps the same row geometry, so the existing Setup figure stays valid and the card is not in a guide figure. New album_genre_tagger/tests/test_parameters.py and test_config.py plus expanded app, CLI, CLI-args, setup-tab, card, AppState, parity, recursive-default and handshake locks cover shared saved values, legacy fallback read-only JSON, single-setting and mixed overrides, folder-only launches, deferred no-write, user edits and builder-to-parser round trips. Guides for Album Genre Tagger and Master Driver and their DOCX files were updated and rebuilt; both changelogs, buyer figures (198,472 production lines, 257,218 test lines, 455,690 total, 17,246 collected tests, 13,853 test functions, 603 modules, 62,226 Markdown lines, 1,779 project files, replacement range £293k - 854k, central ~456k), the sale-pack deck/PDFs and the changed-in baseline (4.1.0 at 257 note lines, total 4,670) were refreshed. The single audit pass found and the follow-up fixed the duplicated GUI coverage bounds by using the shared slider validator, added single-flag and read-only legacy JSON locks, removed the duplicated Album Genre card catalog entries, corrected stale docstrings, and converted the new Python files to CRLF; the new files stay CRLF while touched files keep their original line endings. Gate: compileall exited 0; ruff check and ruff format --check passed (1,342 files formatted); bare mypy passed (697 source files); bandit reported 0 High, 0 Medium (95 Low); bare pytest ran 17,205 passed, 2 skipped, 38 deselected (coverage 91.77%) with 1 failure in the changelog audience lock, fixed by rewording the Album Genre bullet and rerunning tests/test_changelog_format.py (41 passed). The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-4 decisions: one parameter definition in album_art_sync/core/parameters.py owns the five ordered controls (RECURSIVE, EMBED_SIZE, MIN_DIMENSION, MATCH_THRESHOLD, PURGE), shared saved keys, window/card state-variable maps, canonical labels (Include subfolders, Embedded Res:, Min Image Dimension (px):, Album Match Threshold:, Purge Hidden System Art), slider stop/label maps, normalizers and explicit-text helpers; the standalone window and Master Driver card share every value through album_art_sync/utils/config.py (suite_config.load_shared_preference with the legacy nested Configuration keys as fallback) and install write traces after CLI handling so user edits save while CLI and launcher overrides stay run-only. The canonical labels replace Max Resolution: and Purge existing artwork first; the window is rebuilt on BaseSetupFrame with flat rows, spec-backed choice sliders and the purge switch, and the Configuration group is removed (D6); both surfaces save album_art_sync_recursive, album_art_sync_embed_size, album_art_sync_min_dimension, album_art_sync_match_threshold and album_art_sync_purge. The window parser records embed_size_given, purge_given, min_art_dimension_given, album_match_threshold_given and recursive_given with last spelling winning, takes defaults and validation bounds from the specs, applies only given switches, passes apply_app_specific=False so folder-only launches keep saved values, no longer saves scope at run start, keeps valid minimum-dimension and threshold flags between or beyond the slider stops for the run via min_dimension_text() / match_threshold_text(), and schedules any auto-start from the handler's should_auto_start; the deferred auto-start keeps explicit CLI values without writing the store. The Master Driver card uses the shared row builders, spec labels and purge switch, and rebuilding the card does not stack preference traces because rows.trace_preferences() owns the per-owner idempotence flag. Album Art Sync moves to the live parity table with EXPECTED_ALBUM_ART_SYNC and joins the driven handshake table with a real builder-to-parser round-trip lock including non-stop valid values. UI/guide review: both surfaces show the same controls, order and wording; the Album Art Sync Setup, processing and results figures were recaptured, the Setup figure was inspected, and the Album Art Sync and Master Driver guides and DOCX files were rebuilt. New album_art_sync/tests/test_parameters.py, test_config.py and test_app.py plus expanded album/CLI/setup-tab/card/AppState/parity/recursive-default/CLI-preference-lock/handshake locks cover shared saved values, legacy fallback read-only JSON, single-setting and mixed overrides, folder-only launches, deferred no-write, boundary and non-stop CLI values, user edits and builder-to-parser round trips. Guides, both changelogs, buyer figures (198,941 production lines, 258,459 test lines, 457,400 total, 17,286 collected tests, 13,892 test functions, 606 modules, 62,292 Markdown lines, 1,785 project files, replacement range £294k - 858k, central ~457k), the sale-pack deck/PDFs and the changed-in baseline (4.1.0 at 288 note lines, total 4,694) were refreshed. The single audit pass found and the follow-up fixed that explicit non-stop min-dimension/threshold flags were normalized to defaults (now kept for the run), centralized trace idempotence in rows.trace_preferences(), removed dead EMBED_SIZE_FLOOR/CEILING, the no-op refresh_preset_list override and the unused switch_button font default, made settings/pipeline take remaining defaults from the specs, added non-stop/boundary/CLI locks, and converted the new Python files to CRLF; the new files stay CRLF while touched files keep their original line endings. Gate: compileall exited 0; ruff check and ruff format --check passed (1,348 files formatted); bare mypy passed (700 source files); bandit reported 0 High, 0 Medium (97 Low); bare pytest ran 17,245 passed, 2 skipped, 38 deselected (coverage 91.78%) with 1 failure in the naming lock for test_app_window.py, fixed by renaming the file to test_app.py and rerunning tests/test_test_file_naming.py with album_art_sync/tests/test_app.py (16 passed). BPM Analyzer parameter parity (W3-5): new bpm_analyzer/core/parameters.py defines the six ordered specs (RECURSIVE, BPM_MIN, BPM_MAX, DURATION, PARALLEL, WORKERS), the canonical labels (Include subfolders, BPM Range (Min - Max):, Analysis Duration (s):, Parallel Processing, Workers:), slider bounds and defaults (False, 75, 175, 30, False, machine-capped 8 workers), STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS, CARD_SETTING_ALIASES, normalizers and RANGE_LABEL; the standalone window and Master Driver card share every value through bpm_analyzer/utils/config.py (suite_config.load_shared_preference with the legacy nested card keys as fallback) and install write traces after CLI handling so user edits save while CLI and launcher overrides stay run-only. bpm_analyzer/ui/rows.py shares the range pair, parallel row and idempotent preference traces; the window replaces its Workers Entry with the card's 1-8 slider, both surfaces use the canonical labels/order, and the window's ProcessPoolExecutor caption is removed (neither surface shows it). Both surfaces save bpm_recursive, bpm_min, bpm_max, bpm_duration, bpm_parallel_mode and bpm_max_workers; the window parser records recursive_given, bpm_min_given, bpm_max_given, duration_given, parallel_mode_given and max_workers_given, takes defaults from the specs, applies only given settings, passes apply_app_specific=False so folder-only launches keep saved values, removes the run-start bulk save and schedules any auto-start from the handler's should_auto_start; workers cap and persistence live in _cap_workers(save=...), which caps on the Tk thread and saves canonical text on user edits while run start passes save=False so launcher/CLI overrides stay run-only, and cap_typed_workers gained write_back. The Master Driver card uses the shared rows/spec labels with literal bpm_recursive in add_scope_row so the enrichment scope lock sees it, and rebuilding the card does not stack preference traces because rows.trace_preferences() owns the per-owner idempotence flag. BPM Analyzer moves to the live parity table with EXPECTED_BPM and joins the driven handshake table with a real builder-to-parser round-trip lock (33 tools: 20 driven, 13 excluded). UI/guide review: both surfaces show the same controls, order and wording; the BPM Analyzer Setup, processing and results figures were recaptured, the Setup figure was inspected, and the BPM Analyzer and Master Driver guides and DOCX files were rebuilt. New bpm_analyzer/tests/test_parameters.py and test_config.py plus expanded setup-tab/CLI/CLI-args/app/card/AppState/parity/recursive-default/handshake locks cover shared saved values, legacy fallback read-only JSON, single-setting and mixed overrides, folder-only launches, deferred no-write, user edits and builder-to-parser round trips. Guides, both changelogs, buyer figures (199,582 production lines, 259,599 test lines, 459,181 total, 17,323 collected tests, 13,927 test functions, 608 modules, 62,357 Markdown lines, 1,790 project files, replacement range £295k - 861k, central ~459k), the sale-pack deck/PDFs and the changed-in baseline (4.1.0 at 316 note lines, total 4,722) were refreshed. The first full gate surfaced two locks: the worker cap lock now passes via _cap_workers(save=...) and the enrichment scope map lock via the literal bpm_recursive scope call; the full rerun is green. Gate: compileall exited 0; ruff check and ruff format --check passed (1,353 files formatted); bare mypy passed (703 source files); bandit reported 0 High, 0 Medium (97 Low); bare pytest ran 17,283 passed, 2 skipped, 38 deselected (coverage 91.78%). The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-6 decisions: one shared Key Detector parameter definition replaces the window/card drift. Canonical labels and order on both surfaces: Include subfolders, Analysis Duration (s):, Parallel Processing, Workers:; the card's shorter duration wording is kept and the window's old Analysis Duration (seconds): label is removed, recorded as D1 wording choice matching W3-5. Duration is a 10-600 second slider in 10-second steps with default 90; workers is a 1-8 slider in whole steps with default default_max_workers(); parallel defaults False and scope defaults DEFAULT_RECURSIVE_SCAN. All four settings are saved once under key_recursive, key_duration, key_parallel_mode and key_max_workers, with legacy nested card_settings fallback from key_recursive, key_duration, key_parallel and key_workers; key_duration is shared because the card already persisted it in CARD_SETTING_NAMES, satisfying D3's rule that every setting either surface saves today is shared once. key_detector/core/parameters.py owns PARAMETERS (RECURSIVE, DURATION, PARALLEL, WORKERS), STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS, CARD_SETTING_ALIASES and normalize_duration/normalize_workers; key_detector/utils/config.py loads/saves through suite_config.load_shared_preference and exposes PREFERENCE_SAVERS; key_detector/ui/rows.py shares parallel_row() and idempotent trace_preferences(). key_detector/ui/setup_tab.py is rebuilt on BaseSetupFrame with spec_slider_row, the shared parallel row and a duration Guide link; the window's free-text entries and old caption are gone. master_driver/ui/cards/key_card.py uses build_card_shell, add_scope_row with the spec label, add_spec_slider_row, the shared parallel row and one idempotent preference trace per state, so rebuilding the card cannot stack traces. master_driver/state/app_state.py seeds key_duration, key_parallel, key_workers and key_recursive from the shared store and declares them external with nested-card aliases. key_detector/app.py seeds the four Tk variables from the shared store, applies only CLI flags marked given, mirrors the run controls, schedules deferred auto-start, installs write traces after CLI handling (folder-only launches keep saved values; user edits save; deferred auto-start and run start change no saved value), removes the run-start recursive save, and sets SAVE_RUN_SETTINGS_ON_START=False so SuiteApp.start_processing caps workers with write_back=False and writes no preference at run start; _start_run snapshots recursive without saving. audio_suite_shared/analysis_cli.py adds given fields (mode_given, duration_given, parallel_mode_given, max_workers_given, recursive_given) and optional duration_spec/workers_spec, with defaults, bounds, step checks via slider_value_error and Click callbacks from the specs; key_detector/cli.py and key_detector/utils/cli_args.py pass the Key specs and derive KeyDetectorArgs defaults from them; Mood Analyzer's validation is unchanged. Key Detector moves to live in tests/test_parameter_parity.py with EXPECTED_KEY and the external-card-setting entry, and key moves from unchanged to driven in tests/test_driver_handshake_contract.py with a real builder-to-parser round trip for the four options and display mirrors; the handshake table holds 33 tools (21 driven, 12 excluded). New key_detector/tests/test_parameters.py and test_config.py plus expanded setup-tab, CLI, CLI-args, app, card, AppState, parity, analysis-duration, recursive-default and handshake locks cover shared saved values, legacy fallback, isolated-config real-window lifecycles, folder-only launches, single-setting and mixed run-only overrides, deferred auto-start, user edits and cache-free JSON checks. UI/guide review: the Setup figure was recaptured and inspected (Include subfolders, Analysis Duration (s) slider 10 to 600 with value 90 and Guide link, Parallel Processing / Workers slider 1 to 8, no ProcessPoolExecutor caption); Key Detector and Master Driver guides and DOCX files were rebuilt. Guides, both changelogs, buyer figures (200,222 production lines, 260,576 test lines, 460,798 total, 17,366 collected tests, 13,964 test functions, 610 modules, 62,420 Markdown lines, 1,795 project files, replacement range £296k - 864k, central ~461k), the sale-pack deck/PDFs and the changed-in baseline (4.1.0 at 345 note lines, total 4,751) were refreshed. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. Gate: compileall exited 0; ruff check and ruff format --check passed (1,358 files formatted); bare mypy passed (706 source files); bandit reported 0 High, 0 Medium (97 Low); bare pytest ran 17,326 passed, 2 skipped, 38 deselected (coverage 91.80%). The first full run surfaced two locks: the Key Detector guide's worker sentence needed a ceiling qualifier and the Key dry-run CLI smoke needed a valid 10-second duration; both were fixed and their focused locks passed, and the full pytest rerun is green. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-6 audit follow-up (2026-12-29): the maintainer set a standing rule that one freebuff-auditor audit runs by default after each step; the rule is recorded in AGENTS.md under "Audit after each step". The W3-6 audit found and this change set fixed: the AGENTS.md addition raised the tracked Markdown line count from 62,420 to 62,430, so the buyer figures were refreshed across the generator, its test, the sale-pack Markdown, the deck and the PDFs (200,255 production lines, 260,601 test lines, 460,856 total, 17,366 collected tests, 610 modules, 62,430 Markdown lines, replacement range unchanged at £296k - 864k, central ~461k); the Key Detector real-window saved-state snapshot now compares the whole shared config except geometry and last directory; the scope switch takes its label from the shared parameter spec on both the window and the card; the parallel-processing row and preference write trace moved to audio_suite_shared.ui_rows, with BPM Analyzer and Key Detector delegating to them; the Key setup tab packs every option on self.options_target; and the run mode applies only when the handshake gave it. The package-level shared-contract test and the concise config docstrings were kept. The audit's new Changed in 4.1.0 notes grew the changed-in budget to 348 note lines and 4,754 total, recorded in tests/data/changed_in_baseline.json. Focused checks passed (861 window/card/parameter/parity/order/reuse tests, 11 buyer tests, and the changed-in budget lock after re-recording). Full gate: compileall exited 0; ruff check and ruff format --check passed (1,358 files formatted); bare mypy passed (706 source files); bandit reported 0 High, 0 Medium (97 Low); bare pytest ran 17,325 passed, 2 skipped, 38 deselected (coverage 91.80%) with one failure in the changed-in budget lock, which passed when re-run after the baseline was re-recorded. - W3-7 decisions: one shared Mood Analyzer parameter definition replaces the window/card drift. Canonical labels and order on both surfaces: Include subfolders, Analysis Duration (s):, Parallel Processing, Workers:; the window's old Analysis Duration (seconds): label is removed, and the old typed-duration validation class is retired because the field is now a bounded slider (bounds locked by the setup-tab and parity tests). Duration is a 10-600 second slider in 10-second steps with default 90; workers is a 1-8 slider in whole steps with default default_max_workers(); parallel defaults False and scope defaults DEFAULT_RECURSIVE_SCAN. All four settings are saved once under mood_recursive, mood_duration, mood_parallel_mode and mood_max_workers, with legacy nested card_settings fallback from mood_recursive, mood_duration, mood_parallel and mood_workers; mood_duration is shared because the card already persisted it in CARD_SETTING_NAMES, satisfying D3's rule that every setting either surface saves today is shared once. mood_analyzer/core/parameters.py owns PARAMETERS (RECURSIVE, DURATION, PARALLEL, WORKERS), STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS, CARD_SETTING_ALIASES and normalize_duration/normalize_workers; mood_analyzer/utils/config.py loads/saves through suite_config.load_shared_preference and exposes PREFERENCE_SAVERS; mood_analyzer/ui/rows.py delegates parallel_row() to audio_suite_shared.ui_rows and shares idempotent trace_preferences(). mood_analyzer/ui/setup_tab.py is rebuilt on BaseSetupFrame with spec_slider_row, the shared parallel row, a duration Guide link and the Mood Model Guide link; the window's free-text entries are gone. master_driver/ui/cards/mood_analyzer_card.py uses build_card_shell, add_scope_row with the spec label, add_spec_slider_row, the shared parallel row and one idempotent preference trace per state. master_driver/state/app_state.py seeds mood_duration, mood_parallel, mood_workers and mood_recursive from the shared store and declares them external with nested-card aliases. mood_analyzer/app.py seeds the four Tk variables from the shared store, applies only CLI flags marked given, mirrors the run controls, schedules deferred auto-start, installs write traces after CLI handling (folder-only launches keep saved values; user edits save; deferred auto-start and run start change no saved value), removes the run-start recursive save, removes _validate_extra_start_inputs and sets SAVE_RUN_SETTINGS_ON_START=False; _start_run snapshots recursive without saving. mood_analyzer/cli.py and mood_analyzer/utils/cli_args.py pass the Mood specs to analysis_cli so defaults, bounds, step checks via slider_value_error and Click callbacks come from the shared definitions. Mood Analyzer moves to live in tests/test_parameter_parity.py with EXPECTED_MOOD and the external-card-setting entry, and mood_analyzer moves from unchanged to driven in tests/test_driver_handshake_contract.py with a real builder-to-parser round trip for the four options and display mirrors; the handshake table holds 33 tools (22 driven, 11 excluded). New mood_analyzer/tests/test_parameters.py and test_config.py plus expanded setup-tab, CLI, CLI-args, app, card, AppState, parity, analysis-duration, recursive-default and handshake locks cover shared saved values, legacy fallback, isolated-config real-window lifecycles, folder-only launches, run-only overrides through deferred auto-start, user edits and cache-free JSON checks. UI/guide review: the Setup figure was recaptured and inspected (Include subfolders with Guide link, Analysis Duration (s) slider 10 to 600 with value 90 and Guide links, Parallel Processing / Workers slider 1 to 8, Guide: Mood Model); Mood Analyzer and Master Driver guides and DOCX files were rebuilt. Guides, both changelogs, buyer figures (200,720 production lines, 261,530 test lines, 462,250 total, 17,402 collected tests, 13,998 test functions, 612 modules, 62,490 Markdown lines, 1,800 project files, replacement range £297k - 867k, central ~462k), the sale-pack Markdown, deck/PDFs and the changed-in baseline (4.1.0 at 374 note lines, total 4,778) were refreshed. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. Gate: compileall exited 0; ruff check and ruff format --check passed (1,363 files formatted); bare mypy passed (709 source files); bandit reported 0 High, 0 Medium (97 Low); bare pytest ran 17,360 passed, 2 skipped, 38 deselected (coverage 91.77%). The full run surfaced two documentation locks: a TECHNICAL_CHANGELOG.md line over 88 columns and a stale Mood Analyzer DOCX after the figure recapture; both were fixed and the 62 tests in tests/test_changelog_format.py and tests/test_user_guide_hygiene.py passed on re-run. - W3-7 audit follow-up (2026-12-29): the single W3-7 audit found no functional defect and scored spec 9/10, design 8/10, correctness 9/10, quality 6/10. Fixed in this change set: removed the now-unused audio_suite_shared.ui_common.AnalysisSetupFrame and its guide_links comment reference, so no shared code renders the old free-text Analysis Duration (seconds): field, with Changed in 4.1.0 notes on both shared modules; added a real-window zero-argument standalone launch lifecycle test that restores all four saved values and pumps Tk idle with update(), and the lifecycle helper now pumps idle after construction; removed the duplicate Mood scope wiring test; corrected the stale setup-tab parallel comment and the old-caption wording for Mood; updated TECHNICAL_CHANGELOG to record the shared-frame removal. The audit's suggestion to merge the Key Detector and Mood Analyzer parameter/config modules into one shared factory was not taken in this wave: the per-tool pattern is the one W3-6 sets and changing it would rewrite the live Key Detector wave. Refreshed buyer figures after the cleanup (200,617 production lines, 261,556 test lines, 462,173 total, 17,402 collected tests, 13,998 test functions, 612 modules, 62,492 Markdown lines, 1,800 project files, replacement range £297k - 867k, central ~462k), the sale-pack Markdown, deck and PDFs. Changed-in baseline re-recorded: 4.1.0 at 376 note lines, total 4,780. Focused checks passed: 995 shared/ui/mood/card/guide/changelog tests, 13 buyer presentation and sale PDF tests, 62 changelog/user-guide hygiene tests, and the changed-in budget lock. Full gate after the audit fixes: compileall exited 0; ruff check and ruff format --check passed (1,363 files formatted); bare mypy passed (709 source files); bandit reported 0 High, 0 Medium (97 Low); focused pytest files covering the changed code and documentation passed, while the earlier full bare pytest run of 17,360 passed, 2 skipped, 38 deselected (coverage 91.77%) had its two documentation failures fixed and their locks re-passed. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-8 (2026-12-29): Lyrics Manager now defines its seven settings once in lyrics_manager/core/parameters.py, in the shared order Include subfolders, Lyric Source:, Request Timeout (s):, Skip files that already have lyrics, Store unsynced lyrics when no synced lyrics are available, Parallel Processing and Workers:. The shared saved keys are lyrics_recursive, lyrics_provider, lyrics_request_timeout, lyrics_skip_existing, lyrics_plain_fallback, lyrics_parallel_mode and lyrics_max_workers, with the old nested card keys as legacy fallbacks in utils/config.py; STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS and CARD_SETTING_ALIASES map the card and window variables. Both surfaces show the read-only lrclib/sidecar combobox (the card free-text box is gone), the 1-60 step-1 timeout slider starting at 10, the 1-8 step-1 workers slider starting at the machine default capped at 8, and the canonical switch wording; the card's old plain-lyrics wording and the window's ThreadPoolExecutor caption are gone. audio_suite_shared/ui_rows.py gives spec choice comboboxes the theme foreground and background so the new card control passes the WCAG contrast lock. lyrics_manager/ui/rows.py shares parallel_row and trace_preferences. app.py seeds saved values, applies only given CLI flags before installing traces, sets SAVE_RUN_SETTINGS_ON_START = False, caps workers on run start with write_back=False in _cap_workers, saves capped worker edits through _on_workers_changed, and adds recursive to presets. cli.py derives option defaults and validation from the specs, falls back to saved parallel and worker values when flags are omitted, and refuses out-of-range or off-step timeout/worker values through slider_value_error; utils/cli_args.py sets the seven given flags and mode_given with the shared mode_flag_given helper, and LyricsArgs carries the given fields. AppState seeds all seven card variables from the shared store with external settings and aliases. Tests add test_parameters.py and test_config.py, isolated-config real-window lifecycle and deferred-start tests, card and AppState locks, moved Lyrics Manager to live in test_parameter_parity.py with EXPECTED_LYRICS, and made lyrics_manager driven in test_driver_handshake_contract.py with a builder-to-parser round trip (33 tools, 23 driven, 10 excluded). Guides and DOCX files, the Setup figure and JSON sidecars, both changelogs, buyer figures (201,199 production lines, 263,031 test lines, 464,230 total Python lines, 17,481 collected tests, 14,051 test functions, 614 modules, 62,576 Markdown lines, 1,804 project files, engineering hours 6,632 / 8,441 / 11,606, replacement costs £298,434 / £464,230 / £870,431, rounded replacement range £298k - 870k, central ~464k), the sale pack Markdown/PPTX/PDFs (rebuilt: 15-slide deck and 1-page metrics sheet) and the changed-in baseline (4.1.0 at 405 note lines, total 4,809) were refreshed; the plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. Gate before the audit: compileall exited 0; ruff check and ruff format --check passed (1,367 files formatted); bare mypy passed (711 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,434 passed, 2 skipped, 38 deselected and found three locks (missing W3-8 note on test_setup_tab, worker persistence cap location and the cli_args handshake mode comparison); all three were fixed with _cap_workers and mode_flag_given, and the 1,655 focused tests plus the 11 buyer tests pass. Audit outcome: the single independent audit scored spec 7/10, design 6/10, correctness 6/10 and quality 6/10; its provider-combobox regression was fixed by making the choices registry-backed through parameters.provider_choices and get_provider_names, with provider_spec keeping an unregistered saved provider visible, four new registry and stored-id tests were added to test_parameters.py, test_setup_tab.py and test_ui_cards.py, the CLI reference gained the registry wording plus --parallel/--workers grammar and validation rules, and both changelogs were corrected. Final gate: compileall exited 0; ruff check and ruff format --check passed (1,367 files formatted); bare mypy passed (711 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,439 passed, 2 skipped, 38 deselected, with two doc-lock failures (fixed-worker wording in CLI_Commands_Reference.md and its stale DOCX) fixed by stating up to 8 worker slots and rebuilding the reference and both locks pass on recheck (41 focused doc tests pass), the 13 buyer tests pass, and changed_in_budget --check passes at 4,809 note lines across 44 versions. - W3-9 (2026-12-30): Tempo Analyzer now defines its two settings once in tempo_analyzer/core/parameters.py, in the shared order Include subfolders then Tempo Naming Scheme:. The shared saved keys are tempo_recursive and tempo_scheme; STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS, CARD_SETTING_ALIASES and normalize_scheme() (unknown values fall back to Italian) map the window and card variables. Both surfaces show the same read-only combobox of the seven schemes and the same scope label, and the scheme list and recursive default come from the specs. New tempo_analyzer/ui/rows.py shares the idempotent trace_preferences() helper; utils/config.py reads both settings through suite_config.load_shared_preference with the old nested card keys as legacy fallbacks, writes a boolean scope and normalised scheme, keeps failed writes non-fatal, and exposes PREFERENCE_SAVERS. utils/cli_args.py adds mode_given, scheme_given and recursive_given, validates schemes from the shared spec and records explicit scope and mode tokens. cli.py derives its help choices and recursive default from the specs, offers the --recursive/--no-recursive pair, reads the saved scheme and scope when those flags are omitted, and keeps the existing Unknown scheme usage error. app.py seeds both variables from the shared store once, sets SAVE_RUN_SETTINGS_ON_START = False, applies only CLI-given scheme, scope and mode values without saving, installs write traces after _apply_cli_args through _persist_preferences, removes the direct scheme save from _on_scheme_change and the run-start scope save, and drops the UniversalCLIHandler path. setup_tab.py builds the scheme row from spec_choice_row with the shared recursive label. master_driver/ui/cards/tempo_card.py rebuilds on build_card_shell, add_scope_row and add_spec_choice_row with the shared label and choices and idempotent traces. AppState seeds tempo_scheme and tempo_recursive from the shared store and declares them external with aliases for the legacy nested card keys. The parity entry adds EXPECTED_TEMPO, TestTempoParity and the tempo_analyzer.core.parameters external-card-setting entry, and makes Tempo Analyzer live; the handshake contract makes tempo_analyzer.utils.cli_args driven with a card-to-parser round trip (33 tools, 24 driven, 9 excluded). test_cli_preference_lock.py adds load_recursive and test_recursive_scan_default.py reads Tempo's scope through the loader. New tempo_analyzer/tests/test_parameters.py and rewritten test_config.py; expanded CLI, CLI-args, setup-tab, app (including isolated-config real-window lifecycle, folder-only, user-edit and deferred auto-start tests), card, AppState, parity, recursive-default, preference-lock and handshake tests cover the shared store, legacy fallback, run-only overrides and user edits. Guides, DOCX files, Tempo's Setup figure and sidecars, buyer figures (201,447 production lines, 263,740 test lines, 465,187 total Python lines, 17,523 collected tests, 14,085 test functions, 615 test modules, 1,807 project files, 62,635 Markdown lines, engineering hours 6,646 / 8,458 / 11,630, replacement costs 299,049 / 465,187 / 872,226, rounded range £299k - 872k, central ~465k) and the ignored sale-pack Markdown, PPTX and PDFs were refreshed; the changed-in baseline was re-recorded at 4,836 note lines across 44 versions (2.4.3 restored to 68 and 3.4.0 to 323). UI review against UI Simplicity, Logic and Intuition and Field Order Follows Dependencies found no violation: scope comes before scheme, both surfaces use the shared rows, labels and choice order, and the refreshed Setup figure matches. Red result: test_parameters.py and test_config.py failed collection with ImportError for tempo_analyzer.core.parameters and four Tempo parity tests failed. Gate before the audit: compileall exited 0; ruff check and format passed (1,370 files); bare mypy passed (713 source files); bandit reported 0 High, 0 Medium (99 Low); the first full bare pytest run reached 17,481 passed, 2 skipped, 38 deselected with two failures (the unwrapped Tempo Analyzer line broke the CLI reference spelling allowance and the tempo card scope argument hid its literal from the frozen enrich lock), both fixed with focused locks re-passing. Audit outcome: the single independent audit scored spec 6/10, design 8/10, correctness 8/10 and quality 7/10 and found no behavioural defect; its findings were fixed by restoring the 2.4.3 and 3.4.0 historical notes, removing the duplicate saved-scheme load and the getattr guards in app.py, rebuilding the sale-pack PDFs, and recording this log. Final gate: compileall exited 0; ruff check and format passed (1,370 files); bare mypy passed (713 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,483 passed, 2 skipped, 38 deselected (coverage 91.80% in 23:17); the 1,267 focused post-audit tests and 11 buyer tests passed; changed_in_budget --check passes at 4,836 note lines across 44 versions. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W3-10 (2026-12-30): Genre Sync now defines its scope once in genre_sync/core/parameters.py as ParameterSpec RECURSIVE (Include subfolders, switch, DEFAULT_RECURSIVE_SCAN, saved key genre_sync_recursive), with PARAMETERS, STATE_VARIABLES, WINDOW_VARIABLES, EXTERNAL_CARD_SETTINGS and CARD_SETTING_ALIASES mapping the window and card variables. New genre_sync/ui/rows.py shares the idempotent trace_preferences() helper, and new genre_sync/utils/config.py reads and saves genre_sync_recursive through suite_config.load_shared_preference with the old nested card key as fallback, keeps failed writes non-fatal and exposes PREFERENCE_SAVERS. The CLI --recursive/--no-recursive option defaults from the spec and uses the saved scope when the user did not give the flag; utils/cli_args.py records mode_given and recursive_given. The window and card show the spec label; the card uses the shared card shell and scope row plus the Resolution rules guide link, and seed/trace user edits idempotently. AppState seeds genre_sync_recursive from the shared store and declares it externally saved with its legacy alias. Window CLI handling applies only given flags over saved values for that run, installs traces after CLI parsing, keeps folder-only launches on saved settings, schedules deferred auto-start, and SAVE_RUN_SETTINGS_ON_START = False removes the run-start scope save. Tests cover the parameter spec, config store and legacy fallback, CLI default/given flags, real-window isolated-config lifecycle (window and card, folder-only, CLI override, deferred auto-start, user edit), AppState seeding, parity (Genre Sync now registered), handshake counts (33 tools, 25 driven, 8 excluded), recursive default and preference lock. Guides and DOCX for Genre Sync, Master Driver and CLI reference, the changelogs, buyer figures (201,689 production lines, 264,415 test lines, 466,104 total Python lines, 17,565 collected tests, 14,123 test functions, 617 test modules, 1,812 project files, 62,684 Markdown lines, engineering hours 6,659 / 8,475 / 11,653, replacement costs 299,638 / 466,104 / 873,945, rounded range £300k - 874k, central ~466k) and the ignored sale-pack Markdown, PPTX and PDFs were refreshed; the changed-in baseline was re-recorded at 4,864 note lines across 44 versions (2.7.0 restored to 180). UI review found no layout change: the scope switch precedes the Guide link on both surfaces and takes its label from the shared spec, and the existing Setup figure remains accurate. Red result: new test_parameters.py and test_config.py failed collection with ImportError for genre_sync.core.parameters and seven parity/AppState tests failed before production code existed. Gate before the audit: compileall exited 0; ruff check and format passed (1,375 files); bare mypy passed (716 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,525 passed, 2 skipped, 38 deselected (coverage 91.81% in 23:47); build_user_guides.py --check passed. Audit outcome: the single independent audit scored spec 7/10, design 9/10, correctness 8/10 and quality 8/10 and found no behavioural defect; its findings were fixed by removing the copied 2.7.0 note from new genre_sync/utils/config.py (restoring the historical count 2.7.0 to 180 and the baseline to 4,864 note lines), fixing the app_state.py docstring indentation, refreshing buyer figures and rebuilding the sale-pack PDFs, and recording this log. Final gate: compileall exited 0; ruff check and format passed (1,375 files); bare mypy passed (716 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,525 passed, 2 skipped, 38 deselected (coverage 91.81% in 23:06); the 494 focused post-audit tests and 13 buyer tests passed; build_user_guides.py --check genre_sync master_driver reference and changed_in_budget --check (4,864 note lines across 44 versions) pass. The plan stays 617 CRLF lines and the real audio_suite_config.json was not edited. - W4-1 (2026-12-30): Restoration (Declip) now defines its nine settings once in restoration/core/parameters.py as ParameterSpec records: RECURSIVE (Include subfolders, switch, saved key restoration_recursive), STAGES (Stages:, ordered list, empty default, saved key restore_stages), MODE (Mode:, saved key restore_mode), THRESHOLD (Clipping threshold:, saved key restore_threshold), MAX_RUN (Max plateau width (ms):, saved key restore_max_run), CRACKLE_RATIO (Click ratio over median:, saved key restore_crackle_ratio), CRACKLE_MAX_MS (Max click width (ms):, saved key restore_crackle_max_ms), WOW_DRIFT (Minimum drift (cents):, saved key restore_wow_drift) and DEREVERB_RT60 (Reverb time (s):, saved key restore_dereverb_rt60), with shared hints, choices, normalisers and variable maps. The window Setup tab, the Master Driver card, the launcher parser dataclass and the audiosuite declip command derive every label, default, bound, step and choice from those records, and CLI and window start validation refuse out-of-range or off-step values through the shared slider_value_error helper. New restoration/utils/config.py reads and saves the nine values through suite_config.load_shared_preference on those top-level keys with the old nested card_settings keys as fallback, keeps failed writes non-fatal and exposes PREFERENCE_SAVERS; new restoration/ui/rows.py shares the ordered stage-list editor, name helpers and idempotent preference traces, and audio_suite_shared/ui_rows.py gains ordered_list_row. D4 decision: the window's Chain presets row is removed and the now-unused named chain-preset helpers are deleted from restoration/core/chain.py; the ordinary Presets row saves the mode, every mode's settings, the run mode and the stage chain. D6 decision: the five non-dependency group headings are removed from the window Setup tab for a flat layout with one shared stage hint, because the headings added noise and the Mode selector plus its dependent settings read top to bottom; Diagnose stays window-only with the card note 'Note: Diagnose is available in the Restoration window or with audiosuite declip --diagnose.' and a matching guide sentence. Both surfaces use the same ordered stage editor (Add Stage, Remove, Up, Down, last-row fallback on the card, empty default meaning Mode only, Remove allows an empty list) and Mode edits rename the selected stage at once, redrawing the list and saving restore_stages. Run-only overrides: cli_args.RestorationArgs defaults from the specs and records *_given flags; the window builds from saved values, applies only given flags, installs traces after CLI parsing, schedules deferred auto-start without saving, keeps folder-only launches on saved settings and sets SAVE_RUN_SETTINGS_ON_START = False; an omitted CLI option uses the saved preference, and an explicit --mode without --stages ignores any saved chain for that run in both the window and CLI (audit fix). AppState seeds the nine shared variables, declares them externally saved and carries the legacy aliases. Tests cover the specs, config store and legacy fallback, CLI defaults/bounds/steps/given flags, real-window isolated-config lifecycle (window and card, saved restore, CLI override, explicit mode vs saved chain, deferred auto-start, user edits, Mode edit sync, card rebuild trace idempotence), AppState seeding, parity (Restoration registered live), preference lock and recursive default. Guides and DOCX for Restoration, Master Driver and the CLI reference were updated (flat Setup, shared labels, card note, strict bounds, saved fallback, run-only overrides, explicit-mode precedence); the Restoration Setup figure was recaptured for the flat layout and its JSON; the overview presentation slide now names the ordered Stages list and no named chain presets. Buyer figures refreshed: 202,455 production lines, 266,085 test lines, 468,540 total Python lines, 17,656 collected tests, 14,168 test functions, 619 test modules, 62,759 Markdown lines, 36 guides, engineering hours 6,693 / 8,519 / 11,714, replacement costs 301,204 / 468,540 / 878,512, rounded range GBP 301k - 879k (central ~469k); sale-pack Markdown, PPTX and PDFs rebuilt and changed_in_budget --record now holds 4,884 note lines across 44 versions. Pre-audit full gate found one failure in tests/test_cli_reference_hygiene.py (default-claims wording in the CLI reference), fixed by restoring the lock-compatible wording and rebuilding the CLI reference DOCX. Audit outcome: the single independent audit scored spec 8/10, design 7/10, correctness 7/10 and quality 6/10; its findings were fixed by correcting explicit --mode vs saved-chain precedence in the window and CLI with regression tests, updating the stale Restoration guide Command Line paragraph, removing the dead chain-preset helpers and the legacy single-mode validation branch (the window start check now validates through slider_value_error), syncing Mode edits to the stage list and saved stages, matching the card stage caption font to the window, and cleaning the parameters.py imports/comment and the removed populate_listbox alias. Final gate: compileall exited 0; ruff check and format passed (1,380 files); bare mypy passed (719 source files); bandit reported 0 High, 0 Medium (99 Low); the full bare pytest run reached 17,616 passed, 2 skipped, 38 deselected (coverage 91.82% in 23:21); the 1,345 focused post-audit tests and 11 buyer tests passed; build_user_guides.py --check passed (36 current) and changed_in_budget --check passes (4,884 note lines across 44 versions). The plan stays 617 CRLF lines. The real audio_suite_config.json was not edited by this change set; the audit noted it currently carries the nine top-level restore_* keys at default values with a 15:47 timestamp, but tests redirect CONFIG_PATH and the session guard blocks live writes.
